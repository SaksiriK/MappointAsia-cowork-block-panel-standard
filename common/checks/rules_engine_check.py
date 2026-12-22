"""Situation rows for the rules engine (rows KIT_rules_engine_rows.md section 7, A1/A5/A6): one case or more per rule
of the panel table's `decide` and per exception, run on the engine directly (no window, no project data).

    python common\\checks\\rules_engine_check.py          exit 1 when a case fails or a rule has no case

Each case: (id, the rule or exception it tests, what, the inputs, the expected answer)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from cowork_ui import rules_engine as E  # noqa: E402

FLOOD = {"workflow": "wf", "block": "T4", "step": "d"}       # neutral ids (rows KIT_split_rows.md SP6): the kit's test
F1A = {"workflow": "wf", "block": "T1", "step": "a"}         # runs in the standard's repository alone
# the kit's own exception fixtures, one per exception handler of the engine (the project's exceptions are in its
# cowork_panel_table.json; their handlers are checked by rules_engine.exception_problems on the real table)
FIXTURE_EXCEPTIONS = [
    {"id": "X-T-results", "scope": ["T4 d"], "overrides": "R-S7",
     "instead": "results accepted for this report, every press current: done, even when the review is out of date",
     "why": "fixture", "handler": "results_accepted", "used_by": "engine", "agreed": "kit test, 2026-12-18",
     "until": "permanent"},
    {"id": "X-T-sequence", "scope": ["wf"], "overrides": "R-T1",
     "instead": "the step's sequence wins over the AI agent's pointer at another button of the same step",
     "why": "fixture", "handler": "sequence_over_pointer", "used_by": "engine", "agreed": "kit test, 2026-12-18",
     "until": "permanent"}]


def S(**k):
    """One step's inputs, with quiet defaults (a step whose check says done, no register)."""
    c = dict(place=F1A, title="Do something", check=("done", "ok"), entry={}, has_reg=False, live=[], connected=True,
             me=True, ai=False, prev_done=True, gated=[], strict=False)
    c.update(k)
    return E.step_state(E.Ctx(c))


def SEQ(phase="results", accepted=True, stale=False, wanted=None, text="x"):
    return dict(items=["a", "b"], cur=1, wanted=wanted, text=text, phase=phase, accepted=accepted, press_stale=stale,
                skipped_i=[])


def P(steps, **k):
    base = dict(sid="T4", place={"workflow": "wf", "block": "T4"}, pointer=None, ref=False, steps=steps)
    base.update(k)
    return E.target(E.Ctx(base))


def st(bid="a", s="waiting", **k):
    d = dict(bid=bid, title="Step " + bid, st=s, gated=[], seq=None, ai_on=False, next=None, how=None, line="",
             prov=0)
    d.update(k)
    return d


CASES = [
    ("E-T6b", "R-T6", "the operator's own action to accept: 'is done ... press Accept', no 'AI agent finished'",
     lambda: P([st("a", "review", own=True)]),
     lambda t: t["wanted"] == "Accept" and "is done" in t["text"] and "AI agent" not in t["text"]),
    ("E-S16", "R-S16", "done by the check, built after the last Accept: to accept, own",
     lambda: S(accept_after=dict(last=2000.0, accepted=1000.0, approved=0, exempt="")),
     lambda c: c["st"] == "review" and c.get("own_accept") and "press Accept" in c["line"]),
    ("E-S16b", "R-S16", "accepted after the build: done",
     lambda: S(accept_after=dict(last=2000.0, accepted=2003.0, approved=0, exempt="")),
     lambda c: c["st"] == "done" and not c.get("own_accept")),
    ("E-S16c", "R-S16", "approved after the build (AA5): done",
     lambda: S(accept_after=dict(last=2000.0, accepted=0, approved=2100.0, exempt="")),
     lambda c: c["st"] == "done"),
    ("E-S16d", "R-S16", "exempt (its own Accept): done",
     lambda: S(accept_after=dict(last=2000.0, accepted=0, approved=0, exempt="its own Accept")),
     lambda c: c["st"] == "done"),
    ("E-S16e", "R-S16", "not done by its check: unchanged",
     lambda: S(check=("redo", "old"), accept_after=dict(last=2000.0, accepted=0, approved=0, exempt="")),
     lambda c: c["st"] == "redo"),
    ("E-S16f", "R-S16", "the AI agent's result: its own review, not flagged own",
     lambda: S(entry={"state": "review", "result": "r"}, accept_after=dict(last=2000.0, accepted=0, approved=0,
                                                                          exempt="")),
     lambda c: c["st"] == "review" and not c.get("own_accept")),
    ("E-S0", "R-S0", "the check gives the first state", lambda: S(check=("todo", "nothing yet"), prev_done=False),
     lambda c: c["st"] == "todo" and c["line"] == "nothing yet"),
    ("E-S0b", "R-S0", "a check that failed: not started, with the error", lambda: S(check="boom", prev_done=False),
     lambda c: c["st"] == "todo" and "could not check: boom" in c["line"]),
    ("E-S4", "R-S4", "check redo, register current: waiting, both views, the AI agent asked",
     lambda: S(check=("redo", "file old"), has_reg=True, reg_current=lambda: True, reg_state=lambda: ("done", "")),
     lambda c: c["st"] == "waiting" and "status register says" in c["line"] and c.get("ask_disagreement")),
    ("E-S4b", "R-S4b", "the disagreement on a waiting step asks the AI agent once (no other change)",
     lambda: S(check=("redo", "file old"), has_reg=True, reg_current=lambda: True, reg_state=lambda: ("done", "")),
     lambda c: "R-S4b" in c["rules"] and c["ask_disagreement"] == "file old"),
    ("E-S1", "R-S1", "a job runs: running", lambda: S(job_what="T1 a: build", job_since="14:00"),
     lambda c: c["st"] == "running" and "since 14:00" in c["line"]),
    ("E-S2a", "R-S2", "a request worked on: running",
     lambda: S(check=("todo", ""), live=[{"status": "working", "date": "2026-12-10 14:00:00"}]),
     lambda c: c["st"] == "running"),
    ("E-S2b", "R-S2", "a request queued: with the AI agent; not connected said",
     lambda: S(check=("todo", ""), connected=False, live=[{"status": "queued", "date": "2026-12-10 14:00:00"}]),
     lambda c: c["st"] == "ai_wait" and "NOT connected" in c["line"]),
    ("E-S3", "R-S3", "the AI agent posted a result: to accept",
     lambda: S(check=("todo", ""), entry={"state": "review", "result": "made it", "date": "2026-12-10 14:00"}),
     lambda c: c["st"] == "review" and "made it" in c["line"]),
    ("E-S5", "R-S5", "a manual step not marked: not started -> waiting (first)",
     lambda: S(manual=True, check=("done", "")), lambda c: c["st"] == "waiting"),
    ("E-S6", "R-S6", "an accepted AI result with no file check: done",
     lambda: S(check=("todo", ""), entry={"state": "done", "by": "agent", "accepted": "2026-12-10 14:00"}),
     lambda c: c["st"] == "done" and "accepted by you" in c["line"]),
    ("E-S7a", "R-S7", "the register: out of date makes a done step redo",
     lambda: S(has_reg=True, reg_state=lambda: ("redo", "input changed")),
     lambda c: c["st"] == "redo" and c["line"] == "input changed"),
    ("E-S7b", "R-S7", "the register never makes a step more done",
     lambda: S(check=("todo", ""), prev_done=False, has_reg=True, reg_state=lambda: ("done", "")),
     lambda c: c["st"] == "todo"),
    ("E-S12a", "X-T-results", "T4 d: accepted for this report, presses current, review out of date: done (exception)",
     lambda: S(place=FLOOD, results=True, has_reg=True, reg_state=lambda: ("redo", "review old"),
               seq_of=lambda s_: SEQ()),
     lambda c: c["st"] == "done" and "X-T-results" in c["exceptions"]),
    ("E-S12a2", "R-S12a", "another results step, no exception: the register decides (redo)",
     lambda: S(place=F1A, results=True, has_reg=True, reg_state=lambda: ("redo", "review old"),
               seq_of=lambda s_: SEQ()),
     lambda c: c["st"] == "redo" and not c["exceptions"]),
    ("E-S12a3", "R-S12a", "accepted and the register agrees: done, 'results accepted'",
     lambda: S(place=F1A, results=True, seq_of=lambda s_: SEQ()),
     lambda c: c["st"] == "done" and c["line"].startswith("results accepted")),
    ("E-S12b", "R-S12b", "done but not accepted for this report: waiting, the sequence's text first",
     lambda: S(place=FLOOD, results=True, seq_of=lambda s_: SEQ(accepted=False, text="(3) Open the report")),
     lambda c: c["st"] == "waiting" and c["line"].startswith("(3) Open the report")),
    ("E-S8", "R-S8", "Approve with a result newer than the approval: Approve again",
     lambda: S(is_approve=True, title="Approve T4", has_reg=True, reg_state=lambda: ("done", ""),
               approval_stale=lambda: "plan rebuilt"),
     lambda c: c["st"] == "redo" and c["line"] == "Approve again: plan rebuilt"),
    ("E-S9a", "R-S9", "not started, everything before done, 'I do it': waiting",
     lambda: S(check=("todo", "")), lambda c: c["st"] == "waiting"),
    ("E-S9b", "R-S9", "only 'AI may do it' ticked: ready for the AI agent",
     lambda: S(check=("todo", ""), me=False, ai=True), lambda c: c["st"] == "ready_ai"),
    ("E-S10", "R-S10", "done, but an earlier Block is not green: not started",
     lambda: S(gated=["T3"]), lambda c: c["st"] == "todo" and "counts again" in c["line"]),
    ("E-S13", "R-S13", "done by the operator: the line says so",
     lambda: S(entry={"state": "done", "by": "operator", "date": "2026-12-10 14:00"}),
     lambda c: "marked done by you" in c["line"]),
    ("E-S14", "R-S14", "the operator's note on a waiting step",
     lambda: S(check=("todo", ""), entry={"note": "use the new DEM"}), lambda c: "your note: use the new DEM" in c["line"]),
    ("E-S11", "R-S11", "done with provisional decisions: purple count",
     lambda: S(provisional=lambda: 3), lambda c: c["prov"] == 3 and "3 decision(s)" in c["line"]),
    ("E-S15", "R-S15", "locked by an earlier Block: the line says until when",
     lambda: S(check=("todo", ""), prev_done=False, gated=["T3"]),
     lambda c: "locked until T3 is green" in (c.get("line_shown") or "")),
    # ---- the sequence
    ("E-Q1", "R-Q1", "builds then the results presses",
     lambda: E.sequence(["done", "todo"], ["Read", "Make"], ["t1", "t2"], ["Read", "Make"], None, "T4", "waiting"),
     lambda q: q["items"] == ["Read", "Make"] and q["cur"] == 1 and q["wanted"] == "Make"),
    ("E-Q2", "R-Q2", "a build running: no button, 'building, wait'",
     lambda: E.sequence(["running"], ["Read"], ["t1"], ["Read"], None, "T4", "running"),
     lambda q: q["cur"] == 0 and q["wanted"] is None and "building, wait" in q["text"]),
    ("E-Q3", "R-Q3", "no press at all: no sequence",
     lambda: E.sequence([], [], [], [], None, "T4", "waiting"), lambda q: q is None),
    ("E-Q4", "R-Q4", "every build done, no results: done",
     lambda: E.sequence(["done", "done"], ["A", "B"], ["a", "b"], ["A", "B"], None, "T1", "done"),
     lambda q: q["phase"] == "done"),
    ("E-Q4b", "R-Q1", "every build done, no results, the block waiting for the Accept: Accept is the next press (T1b a)",
     lambda: E.sequence(["done"], ["The route"], ["The route"], ["The route"], None, "T1b", "review"),
     lambda q: q["wanted"] == "Accept" and q["phase"] == "done"),
    ("E-Q4c", "R-A9", "... and the Accept button is active from it",
     lambda: E.button_state(E.activation(dict(bid="T1b", st="review", gated=None, prov=None, line="", disagree=False,
                                                set_aside=False, before=None,
                                                seq=E.sequence(["done"], ["R"], ["R"], ["R"], None, "T1b", "review"),
                                                results=False)), "Accept",
                            seq=E.sequence(["done"], ["R"], ["R"], ["R"], None, "T1b", "review")),
     lambda v: v[0] is True),
    # ---- the target
    ("E-T1", "R-T1", "the AI agent points at a step that is not done: purple",
     lambda: P([st("a"), st("b")], pointer={"block": "b", "button": "Accept", "why": "w", "date": "2026-12-10 14:00"}),
     lambda t: t["block"] == "b" and t["level"] == "ai"),
    ("E-T1x", "X-T-sequence", "wf: the sequence's button wins over a pointer at another button",
     lambda: P([st("d", seq=SEQ(wanted="Open the report (English)"))],
               pointer={"block": "d", "button": "Accept", "why": "w", "date": "2026-12-10 14:00"}),
     lambda t: t["wanted"] == "Open the report (English)" and "X-T-sequence" in t["exceptions"]),
    ("E-T1y", "R-T1", "no exception (another workflow): the pointer decides",
     lambda: P([st("d", seq=SEQ(wanted="Open the report (English)"))], place={"workflow": "wf2"},
               pointer={"block": "d", "button": "Accept", "why": "w", "date": "2026-12-10 14:00"}),
     lambda t: t["wanted"] == "Accept" and t["level"] == "ai"),
    ("E-T2", "R-T2", "the first step not done is running: wait, no button",
     lambda: P([st("a", "done"), st("b", "running")]), lambda t: t["block"] == "b" and t["level"] is None),
    ("E-T3", "R-T3", "locked by an earlier Block", lambda: P([st("a", gated=["T3"])]),
     lambda t: t["block"] is None and t["text"].startswith("Locked: T3")),
    ("E-T3b", "R-T3b", "approved, a step waiting for Accept: its Accept, not Redo this step",
     lambda: P([st("a", "review")], ref=True), lambda t: t["block"] == "a" and t["wanted"] == "Accept"),
    ("E-T4", "R-T4", "reference mode, a step not done: Redo this step, red",
     lambda: P([st("a", "redo")], ref=True), lambda t: t["block"] == "__redo__" and t["level"] == "now"),
    ("E-T5", "R-T5", "a sequence out of date: its button, red",
     lambda: P([st("d", "redo", seq=SEQ(wanted="Read the run"))]),
     lambda t: t["wanted"] == "Read the run" and t["level"] == "now" and t["seq_target"]),
    ("E-T5b", "R-T5", "a sequence that waits (building): no button, no other",
     lambda: P([st("d", "waiting", seq=SEQ(wanted=None))]),
     lambda t: t["block"] == "d" and t["level"] is None and t["wanted"] is None),
    ("E-T6", "R-T6", "to accept: Accept", lambda: P([st("a", "review")]), lambda t: t["wanted"] == "Accept"),
    ("E-T7", "R-T7", "'AI may do it' ticked and out of date: Ask the AI agent, red",
     lambda: P([st("a", "redo", ai_on=True)]), lambda t: t["wanted"] == "Ask the AI agent to do it" and t["level"] == "now"),
    ("E-T8", "R-T8", "the Approve step: Approve", lambda: P([st("a", "done"), st("e", "waiting", title="Approve T4")]),
     lambda t: t["wanted"] == "Approve"),
    ("E-T9", "R-T9", "out of date: the register's rebuild button, red",
     lambda: P([st("a", "redo", how=lambda: "Read the run")]), lambda t: t["wanted"] == "Read the run" and t["level"] == "now"),
    ("E-T10", "R-T10", "otherwise: the declared next button", lambda: P([st("a", next="Build")]),
     lambda t: t["wanted"] == "Build" and t["level"] == "next"),
    ("E-T10b", "R-T10", "every step done: nothing", lambda: P([st("a", "done")]),
     lambda t: t["block"] is None and t["text"] == "All blocks are done."),
    ("E-T11", "R-T11", "a purple step: the optional second target",
     lambda: E.second(E.Ctx(steps=[st("a", "done", prov=2)], ref=False), None),
     lambda v: v and v[2] == "Mark all shown"),
]


# ---- activation by role (rows KIT_activation_rows.md, AC1): every state x role, then the special rules
STATE_INPUT = {"locked": dict(st="todo"), "waiting": dict(st="waiting"), "ready for AI": dict(st="ready_ai"),
               "running": dict(st="running"), "with the AI agent": dict(st="ai_wait"), "to accept": dict(st="review"),
               "check disagrees": dict(st="waiting", disagree="x"), "out of date": dict(st="redo"),
               "set aside": dict(st="todo", set_aside=True), "done": dict(st="done"),
               "not needed": dict(st="done", line="Not needed: x"),
               "filled from an existing result": dict(st="done", line="p12 filled from p12"),
               "done, provisional": dict(st="done", prov=2)}


def _state_role_cases():
    out = []
    T = E.table()
    for row in T["step_states"]:
        ts = row["state"]
        if ts not in STATE_INPUT:
            continue
        for r in [x["id"] for x in T["roles"]]:
            want = r in row["active"]
            if ts == "locked":
                want = r in ("look", "earlier")
            elif ts in ("running", "with the AI agent"):
                want = want and r in ("look", "stop-ai", "earlier")
            out.append((f"E-A-{ts[:10]}-{r}", "R-A2" if ts not in ("locked", "running", "with the AI agent") else
                        ("R-A5" if ts == "locked" else "R-A6"), f"{ts}: {r} {'active' if want else 'grey'}",
                        (lambda ts=ts: E.activation(dict(STATE_INPUT[ts], bid="b", before="a"))),
                        (lambda a, r=r, want=want, ts=ts: a["state"] == ts and a["roles"][r][0] == want)))
    return out


CASES += _state_role_cases() + [
    ("E-A3", "R-A3", "reference mode: run grey, look on",
     lambda: E.activation(dict(st="waiting"), ref=True),
     lambda a: not a["roles"]["run"][0] and a["roles"]["look"][0] and "Redo this step" in a["roles"]["run"][1]),
    ("E-A4", "R-A4", "a run button whose inputs are not current: grey, waits for",
     lambda: E.button_state(E.activation(dict(st="waiting")), "Read the run", role="run", run_perm=(False, "f4 plan")),
     lambda v: v[0] is False and v[1] == "waits for: f4 plan"),
    ("E-A1", "R-A1", "roles from labels",
     lambda: [E.role_of(x) for x in ("Show in QGIS", "Build the routing ground", "Ask the AI agent to do it...", "Reopen")],
     lambda v: v == ["look", "run", "ask-ai", "reopen"]),
    ("E-A7", "R-A7", "a button with no role: grey with the reason",
     lambda: E.button_state(E.activation(dict(st="waiting")), "Frobnicate"),
     lambda v: v[0] is False and "no role" in v[1]),
    ("E-A11", "R-A11", "an operator-only block waiting: its own Accept active; an ordinary waiting block: grey",
     lambda: (E.button_state(E.activation(dict(st="waiting", operator_only=True)), "Accept (clip the terrain)"),
              E.button_state(E.activation(dict(st="waiting")), "Accept (clip the terrain)")),
     lambda v: v[0][0] is True and v[0][2] == "R-A11" and v[1][0] is False),
    ("E-A8", "R-A8", "the Approve button is left to the Approve box",
     lambda: E.button_state(E.activation(dict(st="waiting")), "Approve T4"), lambda v: v is None),
    ("E-A10", "R-A10", "a look button with nothing to show stays grey",
     lambda: E.button_state(E.activation(dict(st="redo")), "Picture", owner_off=True, owner_why="no data until it is built"),
     lambda v: v[0] is False and v[2] == "R-A10"),
    ("E-A9a", "R-A9", "results line: Ask the AI agent to review grey while a build is not done",
     lambda: E.button_state(None, "Ask the AI agent to review", results_line=True, seq={"phase": "build"}),
     lambda v: v[0] is False),
    ("E-A9b", "R-A9", "results line: Skip the review active in the results part; the report always",
     lambda: (E.button_state(None, "Skip the review", results_line=True, seq={"phase": "results"}),
              E.button_state(None, "Open the report (English)", results_line=True, seq={"phase": "build"})),
     lambda v: v[0][0] is True and v[1][0] is True),
]


def run():
    res = []
    T = dict(E.kit_table(), exceptions=FIXTURE_EXCEPTIONS)        # the standard + the fixtures, no project rows
    E.use_table(T)
    try:
        return _run(res, T)
    finally:
        E.use_table(None)


def _run(res, T):
    for cid, rid, what, make, ok in CASES:
        try:
            v = make()
            good = bool(ok(v))
            res.append((cid, rid, what, "PASS" if good else "FAIL", "" if good else str(v)[:200]))
        except Exception as ex:  # noqa: BLE001
            res.append((cid, rid, what, "FAIL", f"error: {ex}"))
    tested = {r[1] for r in res}
    rules = [r["id"] for g in T.get("decide", []) for r in g["rules"] if r.get("status") != "planned"]
    untested = [r for r in rules if r not in tested]
    xs = [x["id"] for x in T.get("exceptions", []) if x.get("handler")]
    untested_x = [x for x in xs if x not in tested]
    return res, untested, untested_x


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    res, untested, untested_x = run()
    for cid, rid, what, verdict, why in res:
        print(f"  {verdict}  {cid:8} {rid:8} {what[:70]}" + (f"  -> {why}" if why else ""))
    a, b = E.coverage()
    n_fail = sum(r[3] == "FAIL" for r in res)
    print(f"{len(res)} cases, {n_fail} failed; rules with no case: {untested or 'none'}; exceptions (engine) with no "
          f"case: {untested_x or 'none'}; table rules with no code: {a or 'none'}; code with no table row: {b or 'none'}")
    probs = E.exception_problems()
    for lv, t in probs:
        print(f"  {lv}  {t}")
    return 1 if (n_fail or untested or untested_x or a or b or any(lv == "FAIL" for lv, _ in probs)) else 0


if __name__ == "__main__":
    sys.exit(main())
