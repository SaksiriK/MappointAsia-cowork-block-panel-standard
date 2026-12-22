"""The rules engine (rows docs\\block_rows\\KIT_rules_engine_rows.md, agreed by the operator 2026-12-10 14:00).

Operator: "use the table of blocks and steps status to control color and activation of the buttons and not
modify each panel separately. The table is the key to keeping everything consistent and in sequence." Then: "you
must allow for exceptions for each decision. In the absence of exception the rule is the source of decision."

One place decides, for every step of every panel: its state and line, its sequence, the panel's one target (step,
button, level, Next line) and the optional second target. The panels (StepBlocks) gather the inputs, ask here and
draw the answer.

How the table drives it:
- `panel_table.json` key `decide` lists the rules by group, in the order they are taken. Each rule id has its code
  here (`@rule`); the engine runs a group's rules in the table's order ("first": the first that applies decides;
  "each": every one that applies, in turn). A rule the table does not list is not run; a table rule with no code (and
  not 'planned'), or code with no table row, is a gap (`coverage()`, the panel-table audit).
- `exceptions` are rows: a rule id, the places it applies to, the decision instead (its handler), why, who agreed,
  until when. No exception for the place: the rule decides. Several: the most specific place wins; two at the same
  level are a conflict (the rule decides, the audit FAILs). A proposed or expired one is not used.
- Every decision returns the ids of the rules and exceptions that made it (O8).

Pure: no window, no file writes. Inputs that need the register or files come in as values or callables.
"""
import datetime as _dt
import json
import os
import re

TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "panel_table.json")
CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩"
_cache = {"mtime": None, "T": None}
_RULES = {}          # rule id -> function
_HANDLERS = {}       # exception handler id -> function
LEVELS = ("button", "build", "step", "block", "site", "workflow", "all")   # most specific first (X3)


# the project's part of the table (SP6, 2026-12-18): cowork_panel_table.json in the project folder (beside common/)
PROJECT_TABLE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                             "cowork_panel_table.json")
PROJECT_KEYS = ("rows_code", "exceptions", "legacy_bare_runs")


def kit_table():
    """The standard alone (common/cowork_ui/panel_table.json)."""
    with open(TABLE, encoding="utf-8") as fh:
        return json.load(fh)


def table():
    """The kit's table with the project's rows over it (exceptions and lists added, rows_code merged). A test may set
    its own with use_table(T) (and use_table(None) to go back)."""
    if _cache.get("override") is not None:
        return _cache["override"]
    try:
        m = (os.path.getmtime(TABLE), os.path.getmtime(PROJECT_TABLE) if os.path.exists(PROJECT_TABLE) else None)
    except OSError:
        m = None
    if _cache["T"] is None or m != _cache["mtime"]:
        T = kit_table()
        if os.path.exists(PROJECT_TABLE):
            with open(PROJECT_TABLE, encoding="utf-8") as fh:
                P = json.load(fh)
            for k in PROJECT_KEYS:
                if isinstance(P.get(k), dict):
                    T[k] = {**(T.get(k) or {}), **P[k]}
                elif isinstance(P.get(k), list):
                    T[k] = list(T.get(k) or []) + P[k]
            for role, labels in (P.get("role_labels") or {}).items():   # SP11: a study's own button labels
                for r in T.get("roles") or []:
                    if r.get("id") == role:
                        r["match"] = list(r.get("match") or []) + [x for x in labels if x not in (r.get("match") or [])]
        _cache["T"] = T
        _cache["mtime"] = m
    return _cache["T"]


def use_table(T):
    """A test's own table (the kit's checks use neutral fixtures, SP6); None: the real one again."""
    _cache["override"] = T


def rule(rid):
    def deco(fn):
        _RULES[rid] = fn
        return fn
    return deco


def handler(hid):
    def deco(fn):
        _HANDLERS[hid] = fn
        return fn
    return deco


def group(gid):
    return next((g for g in table().get("decide", []) if g["group"] == gid), {"rules": [], "pick": "each"})


# ------------------------------------------------------------------ exceptions (X1-X8)
def _level(scope, place):
    """The level at which `scope` (one entry of an exception's scope) covers `place`, or None."""
    s = scope.strip()
    if s == "all":
        return "all"
    if place.get("workflow") and s == place["workflow"]:
        return "workflow"
    if s.startswith("site "):
        return "site" if s[5:].strip() == f"{place.get('block', '')} {place.get('step', '')}".strip() else None
    parts = s.split()
    if len(parts) == 1 and parts[0] == place.get("block"):
        return "block"
    if len(parts) >= 2 and parts[0] == place.get("block") and parts[1] == place.get("step"):
        if len(parts) == 2:
            return "step"
        if place.get("build") and parts[2] == place["build"]:
            return "build"
        if place.get("button") and " ".join(parts[2:]) == place["button"]:
            return "button"
    return None


def _usable(x, today=None):
    """(usable, why not): agreed and not past its 'until' date (X5, X6)."""
    ag = str(x.get("agreed", "")).lower()
    if not ag or ag.startswith("proposed"):
        return False, "proposed: waiting for the operator"
    m = re.match(r"(\d{4}-\d\d-\d\d)", str(x.get("until", "")))
    if m and m.group(1) < (today or _dt.date.today().isoformat()):
        return False, f"expired {m.group(1)}"
    return True, ""


def exception(rule_id, place):
    """The exception that decides `rule_id` at `place` ({workflow, block, step, build, button}), or None (X1-X4)."""
    found = []
    for x in table().get("exceptions", []):
        if x.get("overrides") != rule_id or not _usable(x)[0]:
            continue
        lv = [_level(s, place) for s in x.get("scope", [])]
        lv = [v for v in lv if v]
        if lv:
            found.append((min(LEVELS.index(v) for v in lv), x))
    if not found:
        return None
    found.sort(key=lambda t: t[0])
    if len(found) > 1 and found[0][0] == found[1][0] and found[0][1].get("instead") != found[1][1].get("instead"):
        return None                                  # X4: a conflict - the rule decides; the audit reports it
    return found[0][1]


def exception_problems(today=None):
    """X4-X6, X8 for the audit: [(level 'FAIL' | 'WARN' | 'INFO', text)]."""
    T, out = table(), []
    xs = T.get("exceptions", [])
    for x in xs:
        ok, why = _usable(x, today)
        if not ok:
            out.append(("WARN", f"{x['id']} not used: {why}"))
        if x.get("handler") and x["handler"] not in _HANDLERS:
            out.append(("FAIL", f"{x['id']}: handler '{x['handler']}' has no code"))
    for i, a in enumerate(xs):
        for b in xs[i + 1:]:
            if a.get("overrides") == b.get("overrides") and set(a.get("scope", [])) & set(b.get("scope", [])) \
                    and a.get("instead") != b.get("instead"):
                out.append(("FAIL", f"{a['id']} and {b['id']} decide {a['overrides']} differently at the same place"))
    by = {}
    for x in xs:
        by.setdefault((x.get("overrides"), x.get("instead")), []).extend(x.get("scope", []))
    for (rid, _), places in by.items():
        if len(places) >= 3 and rid != "S11":
            out.append(("INFO", f"the same exception to {rid} in {len(places)} places: a candidate rule change"))
    return out


def coverage():
    """Gaps between the table and the code: (rules in the table with no code, code with no table row)."""
    ids = [r["id"] for g in table().get("decide", []) for r in g["rules"] if r.get("status") != "planned"]
    return [i for i in ids if i not in _RULES], [i for i in _RULES if i not in ids]


def _run(gid, ctx, *a):
    """Run a group's rules in the table's order. Each rule returns None (does not apply) or a value; 'first' stops
    at the first value. Returns the list of (rule id, value)."""
    g, out = group(gid), []
    for r in g["rules"]:
        fn = _RULES.get(r["id"])
        if fn is None or r.get("status") == "planned":
            continue
        v = fn(ctx, *a)
        if v is not None:
            out.append((r["id"], v))
            if g.get("pick") == "first":
                break
    return out


class Ctx(dict):
    """The inputs of one step (E1-E9) and its working state (st, line, rules, exceptions)."""
    __getattr__ = dict.get

    def note(self, rid):
        self.setdefault("rules", []).append(rid)

    def exc(self, rid):
        x = exception(rid, self["place"])
        if x is not None:
            self.setdefault("exceptions", []).append(x["id"])
        return x


# ------------------------------------------------------------------ the step's state (O1)
def step_state(ctx):
    """ctx keys (inputs): place {workflow, block, step}; title; is_approve; manual; check (st, line) or an error
    text; entry (the stored record); has_reg; reg_current() -> bool; job_what; job_since; live (requests queued /
    working); connected; me, ai (ticks); reg_state() -> (state, why) | None; seq_of(st) -> the sequence or None;
    results (bool); approval_stale() -> why; prev_done; gated (list); strict; provisional() -> n | None.
    Returns ctx with st, line, seq, prov, ask_disagreement, rules, exceptions."""
    ctx.setdefault("rules", [])
    ctx.setdefault("exceptions", [])
    for gid in ("state.check", "state.activity", "state.register"):
        for rid, v in _run(gid, ctx):
            ctx.note(rid)
    ctx["seq"] = None
    try:
        ctx["seq"] = ctx["seq_of"](ctx["st"]) if ctx.get("seq_of") else None
    except Exception:  # noqa: BLE001 - never stops the panel
        ctx["seq"] = None
    for gid in ("state.results", "state.approve", "state.order", "state.show"):
        for rid, v in _run(gid, ctx):
            ctx.note(rid)
    return ctx


@rule("R-S0")
def _s0(c):
    ch = c.get("check")
    c["st"], c["line"] = ch if isinstance(ch, tuple) else ("todo", f"(could not check: {ch})")
    c["disagree"] = ""
    return True


@rule("R-S4")
def _s4(c):
    if (c["st"] == "redo" and c.get("has_reg") and not str(c["line"]).startswith("The last run failed")
            and not c.get("is_approve")):
        try:
            cur = c["reg_current"]()
        except Exception:  # noqa: BLE001
            cur = False
        if cur:
            c["disagree"] = c["line"]
            c["st"], c["line"] = "waiting", (f"The block's check says: {c['disagree']}  ·  The status register says "
                                             "its results are current: the AI agent is asked to look.")
            return True
    return None


@rule("R-S1")
def _s1(c):
    if c.get("job_what"):
        c["st"], c["line"] = "running", f"running: {c['job_what']} since {c.get('job_since', '')}"
        return True
    return None


@rule("R-S2")
def _s2(c):
    live = c.get("live") or []
    if not live:
        return None
    q = live[-1]
    if q["status"] == "working":
        c["st"], c["line"] = "running", f"AI agent working since {q.get('status_date', q['date'])[11:16]}"
    elif c["st"] == "done":                         # done meanwhile (you ran it): the request is stale
        c["line"] += (f"  ·  an AI request of {q['date'][5:16]} is still waiting: 'Stop the AI agent on this' "
                      "withdraws it")
    else:
        c["st"] = "ai_wait"
        c["line"] = (f"Sent to the AI agent {q['date'][5:16]}; waiting for it" +
                     ("" if c.get("connected") else " - AI agent NOT connected: do it yourself (untick 'AI may do "
                                                    "it') or start a Claude Code session on this project"))
    return True


@rule("R-S3")
def _s3(c):
    e = c.get("entry") or {}
    if e.get("state") == "review" and c["st"] != "redo":
        c["st"] = "review"
        c["line"] = f"AI agent {e.get('date', '')[5:]}: {e.get('result', '')}" + (
            f"  ·  (the block's own check says: {c['disagree']})" if c.get("disagree") else "")
        return True
    return None


@rule("R-S4b")
def _s4b(c):
    if c.get("disagree") and c["st"] == "waiting":
        c["ask_disagreement"] = c["disagree"]
        return True
    return None


@rule("R-S5")
def _s5(c):
    if c.get("manual") and c["st"] not in ("running", "redo"):
        c["st"] = "done" if (c.get("entry") or {}).get("state") == "done" else "todo"
        return True
    return None


@rule("R-S6")
def _s6(c):
    e = c.get("entry") or {}
    if e.get("state") == "done" and e.get("by") == "agent" and c["st"] == "todo":
        c["st"] = "done"
        return True
    return None


@rule("R-S7")
def _s7(c):
    if not c.get("has_reg") or c["st"] == "running":
        return None
    try:
        cst, cwhy = c["reg_state"]()
    except Exception:  # noqa: BLE001
        return None
    if cst == "todo" or (cst == "redo" and c["st"] in ("done", "review")):
        c["st"], c["line"], c["reg_changed"] = cst, cwhy, True
        return True
    return None


@rule("R-S16")
def _s16(c):
    """AA1-AA5 (2026-12-20, rows KIT_accept_rows.md AD3): a block done by its check, whose last action (the newest
    build of its artifacts) is newer than its Accept and than the step's approval, waits for an Accept: 'to accept'
    (the panel's 'review'), flagged as the operator's own (own_accept), not the AI agent's result."""
    aa = c.get("accept_after") or {}
    if c.get("st") != "done" or not aa or aa.get("exempt") or not aa.get("last"):
        return None
    last, slack = float(aa["last"]), 5.0
    if last <= max(float(aa.get("accepted") or 0), float(aa.get("approved") or 0)) + slack:
        return None
    import time as _t
    c["st"], c["own_accept"] = "review", True
    c["line"] = (f"done {_t.strftime('%m-%d %H:%M', _t.localtime(last))}: look at the result, then press Accept  ·  "
                 + str(c.get("line") or ""))
    return True


@rule("R-S12a")
def _s12a(c):
    sq = c.get("seq")
    if not (sq and c.get("results") and c["st"] != "running"):
        return None
    if sq["phase"] == "results" and sq["accepted"] and not sq["press_stale"]:
        if c.get("reg_changed") and not c.exc("R-S7"):
            return None                              # the register decides unless an exception says otherwise
        c["st"], c["line"] = "done", "results accepted for this report  ·  " + c["line"]
        return True
    return None


@rule("R-S12b")
def _s12b(c):
    sq = c.get("seq")
    if sq and c.get("results") and c["st"] == "done" and not sq["accepted"]:
        c["st"], c["line"] = "waiting", sq["text"] + "  ·  " + c["line"]
        return True
    return None


@rule("R-S8")
def _s8(c):
    if c.get("is_approve") and c["st"] in ("done", "redo") and c.get("has_reg"):
        stale = c["approval_stale"]() if c.get("approval_stale") else ""
        if stale:
            c["st"], c["line"] = "redo", f"Approve again: {stale}"
            return True
    return None


@rule("R-S9")
def _s9(c):
    if c["st"] == "todo" and c.get("prev_done"):
        c["st"] = "waiting" if (c.get("me") or not c.get("ai")) else "ready_ai"
        return True
    return None


@rule("R-S10")
def _s10(c):
    if c["st"] == "done" and (c.get("gated") or (c.get("strict") and not c.get("prev_done"))):
        c["st"] = "todo"
        c["line"] = "done before, counts again when everything before it is green · " + c["line"]
        return True
    return None


@rule("R-S13")
def _s13(c):
    e = c.get("entry") or {}
    if c["st"] == "done" and e.get("state") == "done" and e.get("by"):
        who = "AI agent, accepted by you" if e["by"] == "agent" else "marked done by you"
        if str(e.get("accepted_by") or "").startswith("AI agent acting"):     # AD7: say who pressed it
            who = "accepted by the AI agent as the operator, on your word"
        when = e.get("accepted") or e.get("date", "")
        c["line"] = (c["line"] + " · " if c["line"] else "") + f"{who} {when[5:]}"
        return True
    return None


@rule("R-S14")
def _s14(c):
    e = c.get("entry") or {}
    if e.get("note") and c["st"] in ("waiting", "todo", "ready_ai", "running"):
        c["line"] += f"  ·  your note: {e['note']}"
        return True
    return None


@rule("R-S11")
def _s11(c):
    c["prov"] = 0
    if c["st"] != "done" or not c.get("provisional"):
        return None
    try:
        n_ = c["provisional"]()
    except Exception:  # noqa: BLE001
        n_ = None
    if n_:
        c["prov"] = n_
        c["line"] = (c["line"] + " · " if c["line"] else "") + (f"{n_} decision(s) are still the rule's or the AI "
                                                                "agent's: mark them to make this block fully yours")
        return True
    return None


@rule("R-S15")
def _s15(c):
    g = c.get("gated") or []
    if g:
        c["line_shown"] = c["line"] + f"  ·  locked until {', '.join(g)} " + ("is" if len(g) == 1 else "are") + " green"
        return True
    return None


# ------------------------------------------------------------------ the sequence (O3)
def sequence(build_states, build_items, build_titles, build_runs, results, sid, st):
    """R-Q1-Q3. build_states: the state of each build with a run button ('done' | 'running' | other); results: None
    or the report_review sequence answer {cur, wanted, text, accepted, skipped}. Returns None for no press, else
    {items, cur, wanted, text, phase, accepted, press_stale, skipped_i, rules}."""
    if not build_items and results is None:
        return None
    items = list(build_items)
    out = dict(items=items, cur=None, wanted=None, text="", phase="build", accepted=False, press_stale=False,
               skipped_i=[], rules=["R-Q1", "R-Q2", "R-Q3"])
    for i, bst in enumerate(build_states):
        if bst != "done":
            out["press_stale"] = True
            if out["cur"] is None:
                busy = bst == "running" or st == "running"
                out.update(cur=i, wanted=None if busy else build_runs[i],
                           text=(f"{CIRCLED[i]} {build_titles[i]}: building, wait" if busy else
                                 f"{CIRCLED[i]} {build_titles[i]}"))
    n = len(items)
    if results is not None:
        from cowork_ui import report_review as _rr
        items += list(_rr.SEQ[:3]) + [f"Approve {sid}"]
        q = results
        out["accepted"] = q["accepted"]
        if q["skipped"]:
            out["skipped_i"] = [n + 1]
        if out["cur"] is None:
            out.update(cur=n + q["cur"], wanted=q["wanted"], phase="results" if q["cur"] < 4 else "done",
                       text=(CIRCLED[n + q["cur"]] + " " + q["text"]) if q["cur"] < 4 else q["text"])
    elif out["cur"] is None:
        # 2026-12-15 (N1b a: built by the AI agent, no report): the builds done and the block waiting for the Accept,
        # the Accept is the next press. Before, 'wanted' stayed None and R-A9 kept Accept grey ("open the report and
        # its review first") on a block that has no report: it could never be accepted.
        if st == "review":
            out.update(cur=n, phase="done", wanted="Accept", text="every build is done: Accept")
        else:
            out.update(cur=n, phase="done", text="every build is done")
    return out


for _q in ("R-Q1", "R-Q2", "R-Q3", "R-Q4"):          # the sequence rules are one function (above) and the row's
    _RULES.setdefault(_q, lambda c, *a: None)         # drawing (R-Q4, StepBlocks._footer); listed for coverage


# ------------------------------------------------------------------ the target (O4, O5)
def target(pctx):
    """pctx: sid, place {workflow}, pointer (hint or None), ref (reference mode), steps: [{bid, title, st, gated,
    seq, ai_on, next, how() -> the register's rebuild label, line}]. Returns {block, level, wanted, text,
    seq_target, rules, exceptions}."""
    pctx.setdefault("rules", [])
    pctx.setdefault("exceptions", [])
    for rid, v in _run("target.pointer", pctx):
        pctx["rules"].append(rid)
        return dict(v, rules=pctx["rules"], exceptions=pctx["exceptions"])
    for s in pctx["steps"]:
        if s["st"] == "done":
            continue
        for rid, v in _run("target.step", pctx, s):
            pctx["rules"].append(rid)
            return dict(v, rules=pctx["rules"], exceptions=pctx["exceptions"])
    return dict(block=None, level=None, wanted=None, text="All blocks are done.", seq_target=False,
                rules=pctx["rules"], exceptions=pctx["exceptions"])


def _t(block, level, wanted, text, seq_target=False):
    return dict(block=block, level=level, wanted=wanted, text=text, seq_target=seq_target)


@rule("R-T1")
def _t1(p):
    h = p.get("pointer")
    if not h or p.get("skip_pointer"):
        return None
    by = {s["bid"]: s for s in p["steps"]}
    sq = (by.get(h.get("block")) or {}).get("seq")
    if sq and sq["wanted"] and sq["wanted"] != h.get("button"):
        x = exception("R-T1", p["place"])           # X-kit-1: the step's sequence wins over an early pointer
        if x is not None:
            p["exceptions"].append(x["id"])
            return None
    if h.get("block") in by and by[h["block"]]["st"] != "done":
        return _t(h["block"], "ai", h.get("button"),
                  f"The AI agent ({h.get('date', '')[5:]}): press '{h.get('button')}' in block {h['block']} - "
                  f"{h.get('why', '')}")
    return None


@rule("R-T2")
def _t2(p, s):
    if s["st"] == "running":
        return _t(s["bid"], None, None, f"Wait: block {s['bid']} ({s['title']}) is running - the console shows it.")
    if s["st"] == "ai_wait":
        return _t(s["bid"], None, None, (f"Wait: block {s['bid']} ({s['title']}) is with the AI agent. When it has "
                                         "finished, its result shows in the block: then press 'Accept' there "
                                         "(or 'Send back with a note')."))
    return None


@rule("R-T3")
def _t3(p, s):
    if s.get("gated"):
        return _t(None, None, None, f"Locked: {', '.join(s['gated'])} must be green first (open it from the overview).")
    return None


@rule("R-T3b")
def _t3b(p, s):
    # 2026-12-15 (rows KIT_activation_rows.md W1-W3): an approved Block with the AI agent's result waiting is not a
    # "Redo this step": the panel opens for work and the target is that step's Accept, before R-T4
    if p.get("ref") and s["st"] == "review":
        return _t(s["bid"], "next", "Accept", (f"Waiting for you: block {s['bid']} ({s['title']}) - the AI agent's "
                                               "result to accept. Press 'Accept' there (the approval stays)."))
    return None


@rule("R-T4")
def _t4(p, s):
    if p.get("ref"):
        return _t("__redo__", "now", None,
                  f"Must do now: this step was approved, but block {s['bid']} ({s['title']}) "
                  + {"redo": "is out of date", "review": "has a new result from the AI agent to accept"}.get(
                      s["st"], "is not done") + f". Press 'Redo this step' (top right), then block {s['bid']}.")
    return None


@rule("R-T5")
def _t5(p, s):
    sq = s.get("seq")
    if sq and sq["cur"] < len(sq["items"]) and s["st"] in ("waiting", "review", "ready_ai", "redo", "todo"):
        lv = None if not sq["wanted"] else ("now" if s["st"] == "redo" else "next")
        return _t(s["bid"], lv, sq["wanted"], f"{'Must do now' if s['st'] == 'redo' else 'Next'}: block {s['bid']} - "
                  f"{sq['text']}" + (f": press '{sq['wanted']}'" if sq["wanted"] else ""), bool(sq["wanted"]))
    return None


@rule("R-T6")
def _t6(p, s):
    if s["st"] == "review" and s.get("own"):          # R-S16 (2026-12-20): the operator's own action
        return _t(s["bid"], "next", "Accept", (f"Next: block {s['bid']} is done - look at the result, then press "
                                               "'Accept'."))
    if s["st"] == "review":
        return _t(s["bid"], "next", "Accept", (f"Next: block {s['bid']} - the AI agent finished. Read its result, then "
                                               "press 'Accept' (or send it back)."))
    return None


@rule("R-T7")
def _t7(p, s):
    if s["st"] == "ready_ai":
        return _t(s["bid"], "next", "Ask the AI agent", (f"Next: block {s['bid']} ({s['title']}) - press 'Ask the AI "
                                                         "agent to do it', or do it yourself."))
    if s.get("ai_on") and s["st"] in ("waiting", "redo") and not s["title"].lower().startswith("approve"):
        return _t(s["bid"], "now" if s["st"] == "redo" else "next", "Ask the AI agent to do it",
                  f"{'Must do now' if s['st'] == 'redo' else 'Next'}: block {s['bid']} ({s['title']}) - press 'Ask the "
                  "AI agent to do it' (you ticked 'AI may do it'); then wait for its result and press 'Accept'. "
                  "Or do it yourself with the block's own button.")
    return None


@rule("R-T8")
def _t8(p, s):
    if s["title"].lower().startswith("approve"):
        return _t(s["bid"], "now", "Approve", (f"Must do now: {s['title']} - every block above is done; the next steps "
                                               "wait for your approval."))
    return None


@rule("R-T9")
def _t9(p, s):
    if s["st"] == "redo":
        return _t(s["bid"], "now", s.get("next") or _how(s), (f"Must do now: block {s['bid']} ({s['title']}) is out "
                                                              f"of date - {(s.get('line') or '')[:150]}"))
    return None


@rule("R-T10")
def _t10(p, s):
    return _t(s["bid"], "next", s.get("next") or _how(s), f"Next: block {s['bid']} ({s['title']})")


def _how(s):
    try:
        return s["how"]() if s.get("how") else None
    except Exception:  # noqa: BLE001
        return None


def second(pctx, first):
    """R-T11: (block, level, wanted, text) or None."""
    for rid, v in _run("target.second", pctx, first):
        return v
    return None


@rule("R-T11")
def _t11(p, first):
    for s in p["steps"]:
        if s["bid"] == first or not s.get("prov") or s["st"] != "done":
            continue
        n_ = s["prov"]
        if p.get("ref"):
            return (s["bid"], None, None,
                    f"Approved as it is: block {s['bid']} (purple) has {n_} decisions that are still the AI agent's "
                    "suggestions; they count in the approval. To make them yours: 'Redo this step', then block "
                    f"{s['bid']}.")
        ai = s.get("ai_on")
        return (s["bid"], "next", "Ask the AI agent to go through" if ai else "Mark all shown",
                f"Optional: block {s['bid']} is done (purple) - {n_} of its decisions are still the AI agent's "
                "suggestions and count as they are. To make them yours: "
                + ("press 'Ask the AI agent to go through...' (it reviews each), then " if ai else "")
                + "'Mark all shown' > 'Agree with the suggestion...', then write the result again.")
    return None


# ------------------------------------------------------------------ activation by role (O6; rows KIT_activation_rows.md)
def role_of(label, T=None, declared=None):
    """R-A1: a button's role - a specific role its label names (ask-ai, accept, decide ...) first, then the job the
    author declared (`declared`: run / look), then 'look' / 'run' by the label."""
    T = T or table()
    t = " ".join(str(label).lower().replace("…", "").replace("...", "").split())
    for r in T["roles"]:
        if r["id"] in ("run", "look"):
            continue
        if any(t.startswith(m.strip()) or (len(m.strip()) > 6 and m.strip() in t) for m in r["match"]):
            return r["id"]
    if declared:
        return declared
    for rid in ("look", "run"):
        r = next(x for x in T["roles"] if x["id"] == rid)
        if any(t.startswith(m.strip()) or (len(m.strip()) > 5 and m.strip() in t) for m in r["match"]):
            return rid
    return None


KIND_ROLE = {"run": "run", "look": "look", "qgis": "look"}     # a button's declared job (kbutton kind) -> its role
#                                                                 (other kinds - colours of a decision - by the label)


def declared_role(w):
    """R-A1: the role the author declared for a widget (its kbutton kind), or None."""
    return KIND_ROLE.get(getattr(getattr(w, "button", w), "_kind", None))


def table_state(s):
    """The table's step state for a step answer s = {st, gated, prov, line, disagree, set_aside}."""
    st = s.get("st")
    if s.get("gated"):
        return "locked"
    m = {"running": "running", "ai_wait": "with the AI agent", "review": "to accept", "redo": "out of date",
         "ready_ai": "ready for AI"}
    if st in m:
        return m[st]
    if st == "waiting":
        return "check disagrees" if s.get("disagree") else "waiting"
    if st == "done":
        ln = str(s.get("line") or "").lower()
        return ("done, provisional" if s.get("prov") else "not needed" if ln.startswith("not needed") else
                "filled from an existing result" if "filled from" in ln else "done")
    return "set aside" if s.get("set_aside") else "locked"


def activation(s, ref=False):
    """O6: the step's answer for every role. s = {bid, st, gated, prov, line, disagree, set_aside, before (the first
    earlier step not done), seq, results}. Returns {state, roles: {role: (active, reason, rule)}}."""
    T = table()
    ts = table_state(s)
    row = next((x for x in T["step_states"] if x["state"] == ts), {"active": ["look"]})
    act = set(row["active"])
    own_accept = bool(s.get("operator_only")) and ts in ("waiting", "out of date", "set aside", "check disagrees")
    if own_accept:                                    # R-A11 (2026-12-20): an operator-only block's own Accept
        act.add("accept")
    roles = {}
    for r in [x["id"] for x in T["roles"]]:
        if ref and r not in ("look", "earlier", "redo-block"):
            roles[r] = (False, "Approved: press 'Redo this step' to change it", "R-A3")
        elif ts == "locked" and r not in ("look", "earlier"):
            why = (f"Locked: {', '.join(s['gated'])} must be green first" if s.get("gated") else
                   f"Not yet: step {s.get('before') or 'before it'} is not done")
            roles[r] = (False, why, "R-A5")
        elif ts in ("running", "with the AI agent") and r not in ("look", "stop-ai", "earlier"):
            roles[r] = (False, "Wait: " + ("running" if ts == "running" else "with the AI agent"), "R-A6")
        elif r in act:
            roles[r] = (True, "", "R-A11" if (own_accept and r == "accept") else "R-A2")
        else:
            roles[r] = (False, f"Not now: the step is '{ts}'", "R-A2")
    return {"state": ts, "roles": roles}


RESULTS_LABELS = {"ask the ai agent to review": "ask-ai", "skip the review": "mark-done"}
RESULTS_LINE = {"open the report (english)", "เปิดรายงาน (ภาษาไทย)", "show in qgis", "open the review (english)",
                "เปิดการทบทวน (ภาษาไทย)", "ask the ai agent to review", "skip the review"}


def in_results_line(label):
    t = " ".join(str(label).lower().replace("…", "").replace("...", "").split())
    return t in RESULTS_LINE or t.startswith("earlier reviews")


def button_state(ans, label, role=None, run_perm=None, results_line=False, seq=None, owner_off=False, owner_why=""):
    """(active, reason, rule) for one button, or None when the engine leaves it alone (R-A8: Approve)."""
    t = " ".join(str(label).lower().replace("…", "").replace("...", "").split())
    if results_line:                                           # R-A9: the results line follows its sequence
        rl = RESULTS_LABELS.get(t) or role_of(label, declared=role)
        if rl == "look":
            return True, "", "R-A9"
        ready = bool(seq) and seq.get("phase") in ("results", "done")
        if rl in ("ask-ai", "mark-done"):
            return (ready, "" if ready else "Not yet: build the step's results first", "R-A9")
        if rl == "accept":
            ok = bool(seq) and seq.get("wanted") == "Accept"
            return ok, "" if ok else "Not yet: open the report and its review first", "R-A9"
    role = role_of(label, declared=role) if role != "run" or run_perm is None else "run"
    if role == "look" and owner_off:                           # R-A10: nothing to show yet (no data, tool missing):
        return False, owner_why or "nothing to show yet", "R-A10"   # the owner's grey stays
    if role is None:
        return False, "This button has no role in the panel table: tell the AI agent", "R-A7"
    if role in ("approve", "redo-block"):
        return None
    a, why, rid = ans["roles"].get(role, (False, "unknown role", "R-A7"))
    # 2026-12-10 (operator: F5 d, report and review opened, Accept stayed grey): a block with a results sequence is
    # 'waiting' (not 'to accept') once its builds are done, so the role table alone left Accept off. The sequence
    # decides: Accept is on exactly when it is the sequence's next press (locked / running states still win).
    if role == "accept" and seq and seq.get("items") and ans.get("state") in ("waiting", "to accept", "out of date"):
        ok = seq.get("wanted") == "Accept"
        return ok, "" if ok else "Not yet: open the report and its review first", "R-A9"
    if a and role == "run" and run_perm is not None and not run_perm[0]:
        return False, f"waits for: {run_perm[1]}", "R-A4"
    return a, why, rid


for _a in ("R-A1", "R-A2", "R-A3", "R-A4", "R-A5", "R-A6", "R-A7", "R-A8", "R-A9", "R-A10", "R-A11"):
    _RULES.setdefault(_a, lambda c, *a: None)          # one function (activation / button_state); listed for coverage


# ------------------------------------------------------------------ handlers named by exception rows
@handler("results_accepted")
def _h_results(c):                     # X-F4-d-1: used in R-S12a (accepted for this report counts over R-S7)
    return True


@handler("sequence_over_pointer")
def _h_seq(p):                          # X-kit-1: used in R-T1 (the sequence's button wins over the pointer)
    return True


# the workflows whose panels take every button's state from the table (B15, §6g): the project declares them
# (cowork_project.json 'activation': workflow keys or variant module names; rows KIT_split_rows.md SP1)
def activation_on(cfg):
    """B15 / standard §6g: does this workflow's panel set every button from the table (rules engine activation)?"""
    try:
        import cowork_paths
        on = set(cowork_paths.project().get("activation") or [])
        w = cowork_paths.workflow(cfg)
    except Exception:  # noqa: BLE001
        return False
    if w.get("key") in on:
        return True
    try:
        from . import workflow as _wf
        return getattr(type(_wf.DEF), "__module__", "") in on & set(w.get("variants") or {})
    except Exception:  # noqa: BLE001
        return False


def workflow_of(cfg):
    try:
        import cowork_paths
        return cowork_paths.workflow_key(cfg)
    except Exception:  # noqa: BLE001
        return ""


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    a, b = coverage()
    print("table rules with no code:", a or "none")
    print("code with no table row:", b or "none")
    for lv, t in exception_problems():
        print(lv, t)
