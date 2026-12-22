r"""
The status, process and permission controller (2026-12-08, operator: "file time does not give the overall picture,
but a table does with time and can be used to infer and understand the overall status ... implement it as the
status, process, and permission controller").

It sits on the central status register (status_db.py, <out_dir>\status.db) and adds one table, `event`: every
build, failure, set-aside, acceptance and approval, with its time, who did it and - for a build - WHICH version
(event id) of each input it was built from. From that table it answers:

    status      an artifact is CURRENT when its last event is a build and every input's latest build is the one it
                was built from (lineage, not file dates); OUT OF DATE when an input was rebuilt since, or an input
                is itself not current; SET ASIDE when it was set aside and not built again; NOT BUILT / MISSING
                when its file is not there (status_db's rule).
    process     the step's artifacts in order, each with its state, and the NEXT action: the first one not current
                whose inputs are current.
    permission  may(cfg, "run" | "accept", ...): a build may run when its inputs are current; an Accept when the
                artifacts it needs are current (and so were built from each other's latest versions).

Events are written by the panels (after a job: who and what; set-aside; Accept) and by the engines; a file whose
time moved with no event gets one, "seen by the register" (the safety net: an AI agent's or a command-line run),
so the history is complete. File times are used only for that safety net and for existence.

    python controller.py --config pipeline\site.json status [F1]        the step's process + the next action
    python controller.py --config ... may run f1_extent                 may this build run?
    python controller.py --config ... history f1_extent                 its events
    python controller.py --config ... run --by "AI agent" -- <script.py> <args>
                                                                        a tracked run: the builds it makes are
                                                                        recorded with the inputs it started from
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import status_db  # noqa: E402

SLACK_S = status_db.SLACK_S
BUILT = ("built", "seen")
# inputs used when they exist (an artifact can be built without them; once they exist, they count)
# inputs used when they exist: declared by the workflow (its catalog's OPTIONAL), never named here (Cowork Standard:
# no project ids in the kit; 2026-12-09)
def optional(cfg):
    return status_db.relations(cfg)["optional"]


def accepted(cfg):
    return status_db.relations(cfg).get("accepted", {})


def _con(cfg):
    con = status_db._db(cfg)
    con.executescript("""
        CREATE TABLE IF NOT EXISTS event (id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL, at_txt TEXT, step TEXT,
            block TEXT, artifact TEXT, action TEXT, by TEXT, inputs TEXT, note TEXT);
        CREATE INDEX IF NOT EXISTS event_art ON event (artifact, id);
    """)
    return con


def _txt(t):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t))


def _last(con, aid, actions=None, before=None):
    q, a = "SELECT id, at, action, by, inputs, note FROM event WHERE artifact=?", [aid]
    if actions:
        q += " AND action IN (%s)" % ",".join("?" * len(actions))
        a += list(actions)
    if before is not None:
        q += " AND at <= ?"
        a.append(before)
    r = con.execute(q + " ORDER BY at DESC, id DESC LIMIT 1", a).fetchone()
    return None if r is None else dict(zip(("id", "at", "action", "by", "inputs", "note"), r))


def _lineage(con, inputs, at):
    """{input: the id of its latest build at time `at`}."""
    out = {}
    for i in inputs:
        e = _last(con, i, BUILT, before=at + SLACK_S)
        out[i] = e["id"] if e else None
    return out


def _add(con, at, step, block, aid, action, by, inputs=None, note=""):
    con.execute("INSERT INTO event (at, at_txt, step, block, artifact, action, by, inputs, note) "
                "VALUES (?,?,?,?,?,?,?,?,?)", (at, _txt(at), step, block, aid, action, by,
                                              json.dumps(inputs or {}), note))


def sync(con, rows, by=None):
    """The safety net: a file built (time moved) with no build event after its last event gets one now, with its
    lineage at that time. by = who ran it when the caller knows (a panel job), else 'seen by the register'."""
    n = 0
    for r in sorted(rows, key=lambda r_: r_["built"] or 0):          # oldest first: inputs before their users
        t = r["built"]
        if not t:
            continue
        last = _last(con, r["id"])
        if last and last["action"] == "restored":
            last = _last(con, r["id"], BUILT) or last
        if last and (last["action"] in BUILT and t <= last["at"] + SLACK_S
                     or last["action"] not in BUILT and t <= last["at"]):
            continue
        _add(con, t, r["step"], r["block"], r["id"], "built" if by else "seen", by or "seen by the register",
             _lineage(con, r["inputs"], t), "" if by else "file time changed; no builder record")
        n += 1
    return n


def overlay(cfg, rows, by=None):
    """status_db.status's rows, with the state worked out from the event table (lineage) instead of file times.
    The DSM chain's own verdict (decisions) and 'not built' / 'missing' (no file) are kept."""
    con = _con(cfg)
    try:
        sync(con, rows, by)
        con.commit()
        res = {}
        by_id = {r["id"]: r for r in rows}
        order, seen = [], set()

        def visit(a):
            if a in seen or a not in by_id:
                return
            seen.add(a)
            for i in by_id[a]["inputs"]:
                visit(i)
            order.append(a)
        for r in rows:
            visit(r["id"])
        for aid in order:
            r = by_id[aid]
            res[aid] = r
            if r["built"] is None or str(r.get("why", "")).startswith("DSM chain"):
                continue
            ev = _last(con, aid)
            if ev is None:
                continue
            if ev["action"] == "restored":                 # an undone rerun: the build before it counts again
                ev = _last(con, aid, BUILT) or ev
            if ev["action"] == "set_aside":
                r["state"], r["why"] = "set aside", f"set aside {ev['by']} ({_txt(ev['at'])[5:16]}): build it again"
                continue
            if ev["action"] not in BUILT:                  # accepted / approved / failed after the build
                ev = _last(con, aid, BUILT) or ev
            lin = json.loads(ev["inputs"] or "{}")
            opt = optional(cfg).get(aid, set())
            why, state = [], "current"
            for i in r["inputs"]:
                ri = res.get(i)
                li = _last(con, i, BUILT)
                if ri is None or ri["built"] is None:
                    if i in opt or ri is None:
                        continue
                    state = "out of date"
                    why.append(f"{ri['title']} is {ri['state']}")
                    continue
                if li and lin.get(i) != li["id"] and li["at"] > ev["at"] - SLACK_S:
                    state = "out of date"
                    why.append(f"{ri['title']} was built again ({_txt(li['at'])[5:16]}) after this "
                               f"({_txt(ev['at'])[5:16]})")
                elif ri["state"] in ("out of date", "missing", "set aside") and (aid, i) not in accepted(cfg):
                    state = "out of date"
                    why.append(f"built from {ri['title']}, which is {ri['state']}")
            r["state"], r["why"] = state, "; ".join(why)
            r["event"] = ev
        for r in rows:
            r["owed"] = r["state"] in ("out of date", "missing") or bool(r.get("owed") and r["state"] != "current")
        return rows
    finally:
        con.close()


def status(cfg, by=None):
    """{artifact id: row} - the register's rows with the event-based state."""
    return {r["id"]: r for r in status_db.status(cfg, sync_by=by)}


def record(cfg, action, artifacts, by, note="", step=None, block=None):
    """An event for each artifact: 'set_aside', 'accepted', 'approved', 'failed', 'withdrawn' (or 'built' by a
    builder that knows it, with its lineage)."""
    try:
        cat = {c[0]: c for c in status_db.catalog(cfg)}
        con = _con(cfg)
        try:
            now = time.time()
            for a in artifacts:
                c = cat.get(a)
                ins = _lineage(con, c[6], now) if (c and action == "built") else {}
                _add(con, now, step or (c[2] if c else ""), block or (c[3] if c else ""), a, action, by, ins, note)
            con.commit()
        finally:
            con.close()
    except Exception as e:  # noqa: BLE001 - recording never stops the work
        print(f"(the status register could not record {action}: {e})")


# ---------------------------------------------------------------- tracked runs (audit fix, 2026-12-09)
# The safety net records a build only when it notices the file, with the input versions of THAT moment. A tracked
# run captures the input versions at its START (what the engine actually read) and records every artifact it wrote
# as 'built' by whoever ran it: the panels' jobs (BackgroundJob.track) and the AI agent
# (controller.py --config <cfg> run --by "AI agent" -- <script> <args>).
def begin(cfg):
    """A snapshot before a run: each artifact's file time and its latest build event id."""
    rows = status_db.status(cfg, events=False)
    con = _con(cfg)
    try:
        sync(con, rows)                              # anything changed before this run is not this run's
        con.commit()
        lin = {r["id"]: (_last(con, r["id"], BUILT) or {}).get("id") for r in rows}
    finally:
        con.close()
    return {"t0": time.time(), "mt": {r["id"]: r["built"] for r in rows}, "lin": lin}


def finish(cfg, snap, by, note=""):
    """After a run: record 'built' for every artifact whose file the run wrote (time moved since begin), inputs =
    the versions at the start, or the new build when the same run built the input first. Returns the ids."""
    if not snap:
        return []
    rows = status_db.status(cfg, events=False)
    by_id = {r["id"]: r for r in rows}
    order, seen = [], set()

    def visit(a):
        if a in seen or a not in by_id:
            return
        seen.add(a)
        for i in by_id[a]["inputs"]:
            visit(i)
        order.append(a)
    for r in rows:
        visit(r["id"])
    con = _con(cfg)
    done = []
    try:
        new_ev = {}
        for aid in order:
            r = by_id[aid]
            t, t_before = r["built"], snap["mt"].get(aid)
            if not t or (t_before and t <= t_before + 1) or t < snap["t0"] - SLACK_S:
                continue
            ev = _last(con, aid, BUILT)
            if (ev and ev["id"] != snap["lin"].get(aid) and ev["at"] >= snap["t0"] - 1
                    and ev["by"] != "seen by the register"):  # a NEW build event since begin: the engine recorded it
                new_ev[aid] = ev["id"]
                continue
            ins = {i: new_ev.get(i, snap["lin"].get(i)) for i in r["inputs"]}
            _add(con, t, r["step"], r["block"], aid, "built", by, ins, note or "tracked run")
            new_ev[aid] = con.execute("SELECT last_insert_rowid()").fetchone()[0]
            done.append(aid)
        con.commit()
    finally:
        con.close()
    return done


def run_tracked(cfg, cmd, by, note=""):
    """Run a command (an engine) as a tracked run; returns (exit code, recorded ids)."""
    import subprocess
    snap = begin(cfg)
    rc = subprocess.call(cmd, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    done = finish(cfg, snap, by, note or " ".join(os.path.basename(str(c)) for c in cmd[:3])) if rc == 0 else []
    return rc, done


def may(cfg, action, artifacts, needs=None, reg=None):
    """(ok, why). action 'run': the inputs of `artifacts` (outside them) are current - optional ones only when they
    exist. action 'accept': every artifact in `needs` (default: `artifacts`) is current."""
    reg = reg or status(cfg)
    own = set(artifacts)
    if action == "run":
        need = []
        for a in artifacts:
            r = reg.get(a)
            for i in (r or {}).get("inputs", []):
                if i in own or i in need:
                    continue
                ri = reg.get(i)
                if ri is None or (ri["built"] is None and i in optional(cfg).get(a, set())):
                    continue
                if (a, i) in accepted(cfg) and ri["built"] is not None:
                    continue                  # built on it as it is (declared, with its reason)
                need.append(i)
    else:
        need = list(needs or artifacts)
    bad = [reg[i] for i in need if i in reg and reg[i]["state"] != "current"]
    if bad:
        return False, "; ".join(f"{r['title']}: {r['state']}" + (f" ({r['why']})" if r.get("why") else "")
                                for r in bad)
    return True, ""


def state_of(cfg, artifacts, reg=None):
    """(state 'done'|'redo'|'todo', line) of a build's artifacts, for the panel."""
    reg = reg or status(cfg)
    rows = [reg.get(a) for a in artifacts]
    if any(r is None for r in rows):
        return "todo", "not in the status register: " + ", ".join(a for a, r in zip(artifacts, rows) if r is None)
    if all(r["state"] == "current" for r in rows):
        evs = [r.get("event") for r in rows if r.get("event")]
        return "done", "built " + ", ".join(f"{_txt(e['at'])[5:16]} by {e['by']}" for e in evs)
    aside = [r for r in rows if r["state"] == "set aside"]          # a rerun: simply "not built yet" again
    if aside and not any(r["state"] == "out of date" for r in rows):  # (operator 2026-12-08: "out of date" confused)
        return "todo", "set aside by the rerun of " + _txt(max(r["event"]["at"] for r in aside if r.get("event")))[5:16]             + ": build it again" if any(r.get("event") for r in aside) else "set aside: build it again"
    bad = [r for r in rows if r["state"] in ("out of date", "set aside")]
    if bad:
        return "redo", "; ".join(f"{r['title']}: {r['state']}" + (f" - {r['why']}" if r.get("why") else "")
                                 for r in bad)
    return "todo", "; ".join(f"{r['title']}: {r['state']}" for r in rows if r["state"] != "current")


def process(cfg, step, reg=None):
    """The step's artifacts in catalog order with their state, and the next action (the first not current whose
    inputs are current)."""
    reg = reg or status(cfg)
    rows = [r for r in reg.values() if r["step"] == step]
    nxt = None
    for r in rows:
        if r["state"] != "current" and nxt is None and may(cfg, "run", [r["id"]], reg=reg)[0]:
            nxt = r
    return rows, nxt


def is_view_copy(r):
    """A viewer's copy (3D, a QGIS layer made when shown, the step's QGIS package made from its approval - rows
    KIT_step_package SP14): never decides a block's state or an approval, never set aside. (The package is made
    after the Approve: counted as a result, it made every approval stale at once, 2026-12-22.)"""
    a = str(r.get("action") or "")
    return str(r.get("path") or "").startswith("potree:") or "made when shown" in a or "step_package.py" in a


def approval_stale(reg, step, approval_path, slack_s=5):
    """'' when a step's approval still holds; else why not (2026-12-09, operator: "Redo should be only if the panel
    has been approved"): a result of the step (not a viewer's copy, not the approval itself) was built after the
    approval, or is out of date. Then the step is not approved any more: its panel opens in work mode and its
    Approve block asks for the approval again."""
    import os as _os
    try:
        t_ap = _os.path.getmtime(approval_path)
    except OSError:
        return ""
    rows = [r for r in (reg or {}).values()
            if r.get("step") == step and not is_view_copy(r)
            and _os.path.basename(str(r.get("path") or "")) != "approval.json"]
    import sys as _sys
    _ui = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "cowork_ui")
    if _ui not in _sys.path:
        _sys.path.insert(0, _ui)
    import approval_state                       # R-S2: the one definition of 'newer'
    why = approval_state.newer_than(t_ap, rows, slack_s)
    if why and "was built again after" in why:
        r = next(x for x in rows if x.get("title") in why)
        return (f"{r['title']} was built again ({time.strftime('%m-%d %H:%M', time.localtime(r['built']))}) "
                f"after the approval ({time.strftime('%m-%d %H:%M', time.localtime(t_ap))})")
    return why


def block_artifacts(reg, step, block):
    return [r for r in reg.values() if r["step"] == step and r["block"] == block and not is_view_copy(r)]


def block_state(reg, step, block):
    """(state or None, why): what the register says about a block - 'todo' when one of its artifacts is set aside,
    'redo' when one is out of date, None when it has nothing to say (all current, or not in the register). The panel
    may only make a block LESS done with it (2026-12-08: a rerun turns the bars grey)."""
    rows = block_artifacts(reg, step, block)
    aside = [r for r in rows if r["state"] == "set aside"]
    if aside:
        return "todo", "set aside for a rerun: " + ", ".join(r["title"] for r in aside)
    old = [r for r in rows if r["state"] == "out of date"]
    if old:
        return "redo", "; ".join(f"{r['title']}: {r['why']}" for r in old)
    return None, ""


def block_current(reg, step, block):
    """True when the block has artifacts in the register and every one is current (2026-12-10: the register decides
    the colour; a block's own check may not make such a block red - Cowork Panel Standard §5)."""
    rows = block_artifacts(reg, step, block)
    return bool(rows) and all(r["state"] == "current" for r in rows)


def downstream(reg, artifacts, step=None):
    """The artifacts built (directly or not) from `artifacts`, in the same step when `step` is given - a rerun stays
    inside its step; later steps turn 'out of date' by lineage until they are built again."""
    users, out = {}, []
    for r in reg.values():
        for i in r["inputs"]:
            users.setdefault(i, []).append(r["id"])
    todo, seen = list(artifacts), set(artifacts)
    while todo:
        a = todo.pop()
        for u in users.get(a, []):
            if u not in seen and (step is None or reg[u]["step"] == step):
                seen.add(u)
                todo.append(u)
    return [a for a in reg if a in seen]                      # catalog order


def rerun_plan(cfg, step, block, reg=None):
    """What 'Rerun from here' would set aside: this block's artifacts that are built, and everything built from them
    in the step (viewer copies excluded: they follow their source)."""
    reg = reg or status(cfg)
    start = [r["id"] for r in block_artifacts(reg, step, block)]
    return [reg[a] for a in downstream(reg, start, step)
            if reg[a]["built"] is not None and reg[a]["state"] != "set aside" and not is_view_copy(reg[a])]


def rerun(cfg, step, block, by, reg=None):
    """Set aside this block and what was built from it (events only: no file is moved or deleted; each file is
    overwritten when built again). Returns the batch name, for undo_rerun."""
    plan = rerun_plan(cfg, step, block, reg)
    batch = f"rerun {step} {block} {time.strftime('%Y-%m-%d %H:%M:%S')}"
    record(cfg, "set_aside", [r["id"] for r in plan], by, batch, step=step)
    return batch, plan


def last_rerun(cfg, step):
    """(batch, [artifact ids still set aside by it]) of the step's latest rerun, or (None, [])."""
    con = _con(cfg)
    try:
        x = con.execute("SELECT note FROM event WHERE step=? AND action='set_aside' AND note LIKE 'rerun %' "
                        "ORDER BY at DESC, id DESC LIMIT 1", (step,)).fetchone()
        if not x:
            return None, []
        ids = [a for (a,) in con.execute("SELECT DISTINCT artifact FROM event WHERE note=?", (x[0],))]
        still = [a for a in ids if (_last(con, a) or {}).get("note") == x[0]]
        return x[0], still
    finally:
        con.close()


def undo_rerun(cfg, step, by):
    """Put back what the latest rerun set aside and that has not been built again since ('restored')."""
    batch, still = last_rerun(cfg, step)
    if still:
        record(cfg, "restored", still, by, f"undo of {batch}", step=step)
    return batch, still


def history(cfg, aid, n=20):
    con = _con(cfg)
    try:
        return [dict(zip(("at", "action", "by", "inputs", "note"), x)) for x in con.execute(
            "SELECT at_txt, action, by, inputs, note FROM event WHERE artifact=? ORDER BY at DESC, id DESC LIMIT ?",
            (aid, n)).fetchall()]
    finally:
        con.close()


def after_run_report(cfg_path, cfg, changed):
    """BS6: the status script's chain report after a run (block_status.after_run), between two marker lines."""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if here not in sys.path:
        sys.path.insert(0, here)
    import cowork_paths
    cowork_paths.load_workflow(cfg)
    from cowork_ui import block_status
    print("== after the run: the status script (block_status.py) ==")
    print(block_status.after_run(cfg, os.path.abspath(cfg_path), changed=changed))
    print("== end of the status report ==")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("what", choices=("status", "may", "history", "run"))
    ap.add_argument("args", nargs="*")
    ap.add_argument("--by", default="AI agent", help="run: who runs it (recorded with the build)")
    argv = sys.argv[1:]
    cmd = []
    if "--" in argv:                                   # run: everything after -- is the command
        cmd, argv = argv[argv.index("--") + 1:], argv[:argv.index("--")]
    a = ap.parse_args(argv)
    cfg = json.load(open(a.config, encoding="utf-8"))
    if a.what == "run":
        if not cmd:
            ap.error("run needs the command after --, e.g. run --by \"AI agent\" -- <workflow>\\<engine>.py --config ...")
        if cmd[0].lower().endswith(".py"):
            cmd = [sys.executable, "-u"] + cmd
        rc, done = run_tracked(cfg, cmd, a.by)
        print(f"(status register: {'recorded as built by ' + a.by + ': ' + ', '.join(done) if done else 'no artifact changed'}"
              f"{'' if rc == 0 else f'; the run FAILED (exit {rc}), nothing recorded'})")
        if not os.environ.get("COWORK_NO_AFTER_RUN"):   # BS6 (rows KIT_status_script_rows.md): every run ends with
            try:                                         # the status script's report - stale approvals, the next press
                after_run_report(a.config, cfg, done)
            except Exception as ex:  # noqa: BLE001 - the report never changes the run's exit code
                print(f"(after-run status report not available: {ex})")
        sys.exit(rc)
    if a.what == "status":
        reg = status(cfg)
        steps = a.args or sorted({r["step"] for r in reg.values()})
        for s in steps:
            rows, nxt = process(cfg, s, reg)
            print(f"== {s}")
            for r in rows:
                print(f"  {r['id']:<18} {r['state']:<12} {r.get('why', '')[:110]}")
            print(f"  next: {nxt['id']} - {nxt['action']}" if nxt else "  next: -")
    elif a.what == "may":
        print(may(cfg, a.args[0], a.args[1:]))
    else:
        for e in history(cfg, a.args[0]):
            print(e)


if __name__ == "__main__":
    main()
