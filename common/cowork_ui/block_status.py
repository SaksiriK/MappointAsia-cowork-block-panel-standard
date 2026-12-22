"""One status script (rows docs/block_rows/KIT_status_script_rows.md BS1-BS9, 2026-12-20).

The ONLY place a block's state is worked out. The panels (StepBlocks.refresh) call `evaluate` and draw its answer;
the command line, the after-run report (controller.py run) and the checks call `step` / `chain`, which use the same
`evaluate` without a window. It reads the record (blocks.json, the status register, the approvals, the requests, a
running job) through the rules engine, and never changes it (BS8).

    python common/cowork_ui/block_status.py --config <site.json> [chain | step <id> | sync] [--json]
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.dirname(HERE) not in sys.path:
    sys.path.insert(0, os.path.dirname(HERE))

LABEL = {"todo": "not started", "waiting": "waiting for you", "ready_ai": "ready: ask the AI agent",
         "running": "running", "review": "AI agent finished: accept?", "ai_wait": "waiting for the AI agent",
         "done": "done", "redo": "redo"}


def _engine():
    from cowork_ui import rules_engine
    return rules_engine


def _ctl():
    import cowork_paths
    cowork_paths.setup(dsm=False)
    import controller
    return controller


# ------------------------------------------------------------------ inputs of the rules (moved from StepBlocks)
def accept_after(wf, cfg, sid, b, e, reg):
    """AD1-AD2 (rows KIT_accept_rows.md): the inputs of rule R-S16 - the block's last action (the newest build of its
    artifacts in the register), its Accept (blocks.json accepted_t, else the minute text + 59 s) and the step's
    approval (approval.json's time); exempt = why it owes no Accept."""
    from cowork_ui import panel_common as pc
    ex = pc.accept_exempt(b)
    if ex or not reg:
        return {"exempt": ex or "no register", "last": None}
    try:
        rows = _ctl().block_artifacts(reg, sid, b["id"])
    except Exception:  # noqa: BLE001
        rows = []
    last = max([float(x["built"]) for x in rows if x.get("built")] or [0.0]) or None
    acc = e.get("accepted_t")
    if not acc and e.get("accepted"):
        try:
            acc = time.mktime(time.strptime(str(e["accepted"])[:16], "%Y-%m-%d %H:%M")) + 59
        except ValueError:
            acc = 0
    try:
        ap = os.path.getmtime(os.path.join(os.path.dirname(wf.blocks_path(cfg, sid)), "approval.json"))
    except OSError:
        ap = 0
    return {"exempt": "", "last": last, "accepted": float(acc or 0), "approved": ap}


def sequence(cfg, sid, b, st, live, reg, approved):
    """The step's presses in order (R-Q1-Q3; rows F4 section 13, standard §6c): None for a block with no press."""
    import viewer_actions as va
    from cowork_ui import report_review as _rr
    E = _engine()
    presses = [x for x in (b.get("builds") or []) if x.get("run")]
    rs = b.get("results_seq")
    if not presses and not rs:
        return None
    states = []
    for x in presses:
        try:
            states.append(va.build_state(x, reg, cfg)[0])
        except Exception:  # noqa: BLE001
            states.append("todo")
    q = _rr.sequence(rs["review"], rs["stamp"](), "done", live, approved) if rs else None
    return E.sequence(states, [x.get("seq") or x["run"][0][0] for x in presses],
                      [x["title"] for x in presses], [x["run"][0][0] for x in presses], q, sid, st)


def blockers_of(wf, cfg, sid):
    """Strict order: the earlier steps that are not approved (a provisional acceptance and a planned step pass)."""
    try:
        all_, _ = wf.steps(cfg)
        ids_ = [x["id"] for x in all_]
        return [x["id"] for x in all_[:ids_.index(sid)]
                if x["status"] not in ("approved", "accepted (provisional)", "not built")]
    except Exception:  # noqa: BLE001
        return []


# ------------------------------------------------------------------ BS1: the one calculation
def evaluate(wf, cfg, sid, defs, stored, reg, *, ticks, strict=True, job=None, approved=False,
             approval_stale=None, workflow_id=None, connected=None, blockers=None, states=None):
    """Every block's state, in order: [{bid, st, line, line_shown, label, own_accept, not_connected, prov, seq,
    decided, gated, ask_disagreement, live, entry}]. ticks: {bid: (me, ai)}; job: the panel's job (what, block, t0,
    busy()) or None; approval_stale(reg) -> why; blockers: the earlier steps not approved (strict; worked out when
    None); states: the dict the blocks' checks read (StepBlocks.states / the stand-in's), filled here in block order,
    so the Approve block's check sees the states of THIS evaluation (BS1: no lag of one refresh, no second reading)."""
    E = _engine()
    states = states if states is not None else {}
    ctl = _ctl()
    con = wf.agent_connected(cfg) if connected is None else connected
    wid = workflow_id or E.workflow_of(cfg)
    if strict and blockers is None:
        blockers = blockers_of(wf, cfg, sid)
    blockers = list(blockers or []) if strict else []
    prev_done = not blockers
    if approval_stale is None:
        p_ = os.path.join(os.path.dirname(wf.blocks_path(cfg, sid)), "approval.json")
        approval_stale = lambda reg_: ctl.approval_stale(reg_, sid, p_)  # noqa: E731
    pal = getattr(wf.DEF, "PALETTE", None) if strict else None
    out = []
    for b in defs:
        bid = b["id"]
        gated = list(blockers) if strict else []
        e = stored.get(bid, {})
        live = [q for q in wf.block_requests(cfg, sid, bid) if q["status"] in ("queued", "working")]
        j_what = ""
        if job is not None and job.busy():
            j_what = getattr(job, "what", "") or ""
            if not (j_what and (getattr(job, "block", None) == bid or j_what.startswith(f"{sid} {bid}:"))):
                j_what = ""
        try:
            chk = b["check"](e)
        except Exception as ex:                       # a check must never take the panel down
            chk = str(ex)
        me, ai = ticks.get(bid, (True, True))
        c = E.Ctx(
            place={"workflow": wid, "block": sid, "step": bid}, title=b["title"],
            is_approve=b["title"].lower().startswith("approve"), manual=b.get("manual"), check=chk, entry=e,
            has_reg=bool(reg), reg_current=lambda bid=bid: ctl.block_current(reg, sid, bid),
            job_what=j_what, job_since=(time.strftime("%H:%M", time.localtime(getattr(job, "t0", time.time())))
                                        if j_what else ""),
            live=live, connected=con, me=me, ai=ai,
            reg_state=lambda bid=bid: ctl.block_state(reg, sid, bid),
            seq_of=lambda st_, b=b, live=live: sequence(cfg, sid, b, st_, bool(live), reg, approved),
            results=bool(b.get("results_seq")), approval_stale=lambda: approval_stale(reg),
            prev_done=prev_done, gated=list(gated), strict=strict,
            provisional=(lambda bid=bid: (wf.DEF.provisional(cfg, sid) or {}).get(bid)) if pal else None,
            accept_after=accept_after(wf, cfg, sid, b, e, reg))
        E.step_state(c)
        st, line = c["st"], c["line"]
        own = bool(c.get("own_accept"))
        label = "done: accept?" if own else LABEL[st]
        prov = c.get("prov") or 0
        if pal and st == "done":
            label = f"~ done, {prov} provisional" if prov else "✓ done"
        nc = False
        if st in ("ai_wait", "ready_ai") and (st == "ai_wait" or ai) and not con:
            nc = True
            label = ("waiting for the AI agent: NOT CONNECTED" if st == "ai_wait"
                     else "needs the AI agent: NOT CONNECTED")
            line = ("The AI agent is not connected, so nothing will happen. Open Claude in this folder and say 'do "
                    "the AI agent's to-do'; or do it yourself ('I do it' / Skip).  " + (line or ""))
        out.append(dict(bid=bid, title=b["title"], st=st, line=line, line_shown=c.get("line_shown"), label=label,
                        own_accept=own, not_connected=nc, prov=prov, seq=c.get("seq"),
                        decided=(c["rules"], c["exceptions"]), gated=gated,
                        ask_disagreement=c.get("ask_disagreement"), live=live, entry=e, ticks=(me, ai)))
        states[bid] = st
        prev_done = prev_done and st == "done"
        if st != "done":
            blockers.append(bid)
    return out


# ------------------------------------------------------------------ BS2: one step without a window
def ticks_of(defs, stored):
    """The ticks as the panel starts them (StepBlocks._row): blocks.json, else the block's default."""
    t = {}
    for b in defs:
        e = stored.get(b["id"], {})
        dm, da = b.get("default", (False, True) if b.get("ai_recommended") else (True, True))
        t[b["id"]] = (bool(e.get("me", dm)), bool(e.get("ai", da)) if b.get("ai", True) else False)
    return t


class _Var:
    def __init__(self, v):
        self.v = v

    def get(self):
        return self.v


class _Stand:
    """What a step's block bodies and checks read of the panel's StepBlocks, without a window (BS2)."""

    def __init__(self, wf, cfg, sid, reg):
        self.wf, self.cfg, self.sid, self.reg = wf, cfg, sid, reg
        self.defs, self.states, self.rows, self.header = [], {}, {}, None

    def approval_stale(self, reg=None):
        p = os.path.join(os.path.dirname(self.wf.blocks_path(self.cfg, self.sid)), "approval.json")
        try:
            return _ctl().approval_stale(reg if reg is not None else self.reg, self.sid, p)
        except Exception:  # noqa: BLE001
            return ""

    def refresh(self, force=False):
        pass


def step(cfg, cfg_path, sid, reg=None, blockers=None):
    """BS2: one step's blocks evaluated without a window - the same evaluate, the same facts as the panel."""
    from cowork_ui import workflow as wf
    from cowork_ui import step_panel
    reg = reg if reg is not None else _ctl().status(cfg)
    D = wf.DEF.step_def(cfg, cfg_path, sid)
    stand = _Stand(wf, cfg, sid, reg)
    defs = step_panel.headless_blocks(cfg, D, cfg_path, blocks=stand)
    stored = wf.blocks(cfg, sid)
    ticks = ticks_of(defs, stored)
    stand.rows = {b: {"me": _Var(m), "ai": _Var(a)} for b, (m, a) in ticks.items()}
    approved = False        # the Approve block's own state decides; 'approved' only feeds a results sequence
    ap = os.path.join(os.path.dirname(wf.blocks_path(cfg, sid)), "approval.json")
    try:
        approved = os.path.exists(ap) and not stand.approval_stale(reg)
    except Exception:  # noqa: BLE001
        pass
    return evaluate(wf, cfg, sid, defs, stored, reg, ticks=ticks, strict=True, job=None, approved=approved,
                    blockers=blockers, approval_stale=stand.approval_stale, states=stand.states)


# ------------------------------------------------------------------ BS3 / BS4: the chain, owed presses, who and when
def _who(e):
    try:
        return f"{e['by']} {time.strftime('%m-%d %H:%M', time.localtime(e['at']))}"
    except Exception:  # noqa: BLE001
        return ""


def owed_of(sid, blocks, defs_by_id):
    """The presses a step owes, in block order: (who, block, button, why, after)."""
    out = []
    for x in blocks:
        st, bid = x["st"], x["bid"]
        if st == "done":
            continue
        after = [g for g in x["gated"] if g != bid]
        line = str(x.get("line") or "")[:140]
        if x["title"].lower().startswith("approve"):
            if not [y for y in blocks if y["bid"] != bid and y["st"] != "done"]:
                out.append(("operator", bid, f"Approve {sid}", line or "every block is done", after))
            continue
        q = x.get("seq") or {}
        if st in ("review", "waiting", "ready_ai") and q.get("items") and q.get("wanted") and q.get("wanted") != "Accept" \
                and q.get("phase") in ("results", "done"):
            # BS11 (2026-12-20, F4 d): the results sequence decides the press (R-A9 keeps Accept grey until then)
            out.append(("operator", bid, q["wanted"], str(q.get("text") or "")[:140], after))
            continue
        if st == "review" and q.get("items") and not q.get("wanted"):
            out.append(("operator", bid, "", str(q.get("text") or line)[:140], after))
            continue
        if st == "review":
            out.append(("operator (or the AI agent on your word)", bid, "Accept",
                        (("built " + (sorted([w for _a, act, w, _s in x.get("events", []) if act == "built" and w],
                                             key=lambda w: w[-11:]) or ["again"])[-1])
                         + " - look at the result, then Accept") if x["own_accept"] else
                        "the AI agent's result - Accept or send it back", after))
        elif st == "ai_wait" or (st == "running" and x["live"]):
            out.append(("AI agent", bid, "(the request)", line, after))
        elif st == "running":
            out.append(("(running)", bid, "", line, after))
        elif st in ("waiting", "redo", "ready_ai"):
            me, ai = x.get("ticks", (True, True))
            who = "AI agent" if (st == "ready_ai" or (ai and not me)) else "operator"
            out.append((who, bid, "", line, after))
        elif st == "todo" and not after:
            out.append(("operator", bid, "", line, after))
    return out


def chain(cfg, cfg_path, reg=None, only=None):
    """BS3: every step in order - status, approval (date, by, stale why), blocks with their state and their artifacts'
    last event (BS4), and the owed presses; 'owed' (all steps, earliest first) and 'next' (the first one)."""
    from cowork_ui import workflow as wf
    ctl = _ctl()
    reg = reg if reg is not None else ctl.status(cfg)
    steps_, _n = wf.steps(cfg)
    res, owed = [], []
    not_ok = []
    for s in steps_:
        sid = s["id"]
        if s["status"] == "not built" or (only and sid not in only):
            if s["status"] not in ("approved", "accepted (provisional)", "not built"):
                not_ok.append(sid)
            continue
        folder = os.path.dirname(wf.blocks_path(cfg, sid))
        try:
            ap = json.load(open(os.path.join(folder, "approval.json"), encoding="utf-8"))
        except (OSError, ValueError):
            ap = None
        stale = ctl.approval_stale(reg, sid, os.path.join(folder, "approval.json")) if ap else ""
        try:
            bl = step(cfg, cfg_path, sid, reg=reg, blockers=list(not_ok))
        except KeyError:            # a step whose panel has no blocks (an older panel): its step status only
            bl = []
        except Exception as ex:  # noqa: BLE001 - one step never stops the report
            res.append(dict(id=sid, name=s["name"], status=s["status"], error=str(ex)[:200], blocks=[]))
            continue
        stored = wf.blocks(cfg, sid)
        for x in bl:
            e = stored.get(x["bid"], {})
            x["events"] = [(r["id"], (r.get("event") or {}).get("action", ""), _who(r.get("event") or {}),
                            r["state"]) for r in ctl.block_artifacts(reg, sid, x["bid"])]
            x["accepted"] = (e.get("accepted"), e.get("accepted_by") or e.get("by"))
        ow = [(sid,) + o for o in owed_of(sid, bl, None)]
        if s["status"] == "approved" and not stale:
            ow = []
        owed += ow
        res.append(dict(id=sid, name=s["name"], status=s["status"],
                        approval=(ap or {}).get("date"), approved_by=(ap or {}).get("approved_by"),
                        stale=stale, blocks=bl, owed=ow))
        if s["status"] not in ("approved", "accepted (provisional)"):
            not_ok.append(sid)
    ready = [o for o in owed if not o[5]]
    return dict(date=time.strftime("%Y-%m-%d %H:%M:%S"), steps=res, owed=owed,
                next=(ready[0] if ready else (owed[0] if owed else None)))


# ------------------------------------------------------------------ BS5: sync with the open panels
def sync(cfg, cfg_path, ch=None, fresh_s=120):
    """[(step, block, drawn, script)] for the open panels whose last drawing differs from the script."""
    from cowork_ui import workflow as wf
    ch = ch or chain(cfg, cfg_path)
    diff = []
    for s in ch["steps"]:
        folder = os.path.dirname(wf.blocks_path(cfg, s["id"]))
        alive = os.path.join(folder, "panel.alive")
        try:
            if time.time() - os.path.getmtime(alive) > fresh_s:
                continue
            shown = json.load(open(os.path.join(folder, "blocks_shown.json"), encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for x in s["blocks"]:
            d = (shown.get("states") or {}).get(x["bid"])
            if d is not None and d != x["st"]:
                diff.append((s["id"], x["bid"], d, x["st"]))
    return diff


# ------------------------------------------------------------------ plain words
def report(ch, changed=None, diffs=None, full=False):
    L = []
    if changed:
        L.append("Changed by this run: " + ", ".join(changed))
    stale = [s for s in ch["steps"] if s.get("stale")]
    for s in stale:
        L.append(f"APPROVAL STALE: {s['id']} (approved {s.get('approval')} by {s.get('approved_by')}): {s['stale']}"
                 f" - its Accept / Approve come before anything after it")
    if ch["next"]:
        sid, who, bid, btn, why, after = ch["next"]
        L.append(f"NEXT PRESS: {sid} {bid}" + (f" '{btn}'" if btn else "") + f" - {who}: {why}")
    else:
        L.append("NEXT PRESS: none - every built step is approved and current")
    if ch["owed"]:
        L.append("Owed, in chain order:")
        for sid, who, bid, btn, why, after in ch["owed"][:25]:
            L.append(f"  {sid:<4} {bid} {('['+btn+'] ') if btn else ''}{who}" +
                     (f" (after {', '.join(after)})" if after else "") + f": {why[:110]}")
    if diffs:
        L.append("PANEL OUT OF SYNC (it redraws within 3 s; a lasting difference is a fault):")
        for sid, bid, d, s_ in diffs:
            L.append(f"  {sid} {bid}: drawn '{d}', the record says '{s_}'")
    try:                                               # CS8 (rows KIT_code_sync): programs on older code
        import sys as _sys
        _sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        import code_sync as _cs
        old = _cs.old_lines()
        if old:
            L.append("Reopen these before trusting them (their code is older than the files):")
            L += ["  " + x for x in old]
    except Exception:  # noqa: BLE001
        pass
    if full:
        for s in ch["steps"]:
            L.append(f"{s['id']:<4} {s['status']:<18} approved {s.get('approval') or '-'}" +
                     (f"  STALE: {s['stale'][:90]}" if s.get("stale") else "") +
                     (f"  ERROR {s['error']}" if s.get("error") else ""))
            for x in s["blocks"]:
                ev = "; ".join(f"{a} {act} {who}" for a, act, who, _st in x.get("events", [])[:3])
                L.append(f"   {x['bid']} {x['label']:<26} {str(x['line'])[:70]}" + (f"  [{ev}]" if ev else ""))
    return "\n".join(L)


def after_run(cfg, cfg_path, changed=None):
    """BS6: the after-run report (controller.py run ends with it)."""
    ch = chain(cfg, cfg_path)
    return report(ch, changed=changed, diffs=sync(cfg, cfg_path, ch))


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("what", nargs="?", default="chain", choices=("chain", "step", "sync", "full"))
    ap.add_argument("sid", nargs="?")
    ap.add_argument("--json", action="store_true")
    o = ap.parse_args(argv)
    import cowork_paths
    cowork_paths.setup(dsm=False)
    cfg = json.load(open(o.config, encoding="utf-8"))
    cowork_paths.load_workflow(cfg)
    cp = os.path.abspath(o.config)
    if o.what == "step":
        bl = step(cfg, cp, o.sid)
        if o.json:
            print(json.dumps([{k: v for k, v in x.items() if k in ("bid", "st", "label", "line", "own_accept",
                                                                     "gated")} for x in bl], indent=1,
                             ensure_ascii=False))
        else:
            for x in bl:
                print(f"{o.sid} {x['bid']} {x['label']:<26} {str(x['line_shown'] or x['line'])[:110]}")
        return 0
    ch = chain(cfg, cp)
    if o.json:
        print(json.dumps({"next": ch["next"], "owed": ch["owed"], "sync": sync(cfg, cp, ch),
                          "steps": [{k: v for k, v in s.items() if k != "blocks"} | {"blocks": [
                              {k: v for k, v in x.items() if k in ("bid", "st", "label", "own_accept", "gated",
                                                                    "events", "accepted")} for x in s["blocks"]]}
                              for s in ch["steps"]]}, indent=1, ensure_ascii=False, default=str))
        return 0
    if o.what == "sync":
        d = sync(cfg, cp, ch)
        print("\n".join(f"{a} {b}: drawn '{c}', the record says '{e}'" for a, b, c, e in d) or "in sync")
        return 1 if d else 0
    print(report(ch, diffs=sync(cfg, cp, ch), full=(o.what == "full")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
