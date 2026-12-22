"""The activation dry run (rows KIT_activation_rows.md, AC2): every step panel of the workflow built hidden, every
step opened, every button found; its role, whether it is on today, and whether the rules engine would have it on.
Nothing is changed, nothing is applied: the list is for the operator to look at before activation by role is
switched on.

    python common\\checks\\activation_dry_run.py --config pipeline\\site.json [--md docs\\audits\\...md] [--mode work]

--mode: the mode each panel opens in (default: as the operator would open it; 'work' / 'reference' for every one).
"""
import argparse
import json
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import cowork_paths  # noqa: E402

RESULTS = {"open the report (english)", "เปิดรายงาน (ภาษาไทย)", "show in qgis", "open the review (english)",
           "เปิดการทบทวน (ภาษาไทย)", "ask the ai agent to review", "skip the review"}


def walk(w, part, out):
    for c in w.winfo_children():
        cls = c.winfo_class()
        if cls in ("Button", "TButton", "Menubutton", "TMenubutton"):
            try:
                out.append((c, part, str(c.cget("text")).strip(), str(c.cget("state"))))
            except Exception:  # noqa: BLE001
                pass
        walk(c, part, out)


def run(cfg_path, mode=None):
    cfg0 = json.load(open(cfg_path, encoding="utf-8"))
    W = cowork_paths.workflow(cfg0)                                  # rows KIT_split_rows.md SP2
    cowork_paths.setup()
    import importlib
    import tkinter as tk
    if W.get("steps_module"):                                        # a module with STEPS {id: step class}
        _steps = importlib.import_module(W["steps_module"]).STEPS
    else:
        cowork_paths.load_workflow(cfg0)
        _steps = None
    from cowork_ui import workflow as wf, step_panel, panel_common as pc, rules_engine as E
    import viewer_actions as va
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    _init = tk.Tk.__init__

    def init(self, *a, **k):
        _init(self, *a, **k)
        self.withdraw()
    tk.Tk.__init__ = init

    class Done(Exception):
        pass

    def ml(self, *a):
        raise Done()
    tk.Tk.mainloop = ml
    tk.Misc.mainloop = ml
    cap = []
    _sb = pc.StepBlocks.__init__

    def sbinit(self, *a, **k):
        _sb(self, *a, **k)
        cap.append(self)
    pc.StepBlocks.__init__ = sbinit
    pc.StepBlocks._tick = lambda self: None
    rows, errors = [], []
    steps, _ = wf.steps(cfg)
    for s in steps:
        sid = s["id"]
        try:
            if _steps is not None:
                if sid not in _steps:
                    continue                           # a step that keeps its old panel (KEPT_OLD)
                D = _steps[sid](cfg, cfg_path)
            else:
                D = wf.DEF.step_def(cfg, cfg_path, sid)
        except Exception:  # noqa: BLE001
            continue                                   # not a flood step panel (F6a = the DSM)
        cap.clear()
        try:
            step_panel.panel(cfg_path, D, mode)
        except Done:
            pass
        except Exception:  # noqa: BLE001
            errors.append((sid, traceback.format_exc()[-300:]))
        if not cap:
            continue
        sb = cap[-1]
        try:
            ref = sb.header is not None and sb.header.mode == "reference"
            for b in sb.defs:
                r = sb.rows[b["id"]]
                if not r["open"]:
                    sb.toggle(b["id"], refresh=False)
            sb.refresh(force=True)
            reg = sb.register()
            prev_open = None
            locked = [str(x) for x in (sb.header.locked if sb.header is not None else [])]

            def by_lock(w, locked=locked, sb=sb):
                """grey today because of the header lock / the step's gate (what the engine replaces)."""
                n = str(w)
                in_lock = any(n == x or n.startswith(x + ".") for x in locked)
                return in_lock and (sb.header.mode == "reference" or bool(sb.rows[bid_of(w, sb)].get("gated")))

            def bid_of(w, sb=sb):
                n = str(w)
                for k, rr in sb.rows.items():
                    if n.startswith(str(rr["frame"]) + "."):
                        return k
                return next(iter(sb.rows))
            for b in sb.defs:
                bid = b["id"]
                r = sb.rows[bid]
                dec = (r.get("decided") or ([], []))[0]
                ans_in = dict(bid=bid, st=sb.states.get(bid), gated=r.get("gated"), prov=r.get("prov"),
                              line=r["line"].cget("text"), disagree="R-S4" in dec,
                              set_aside="R-S7" in dec and sb.states.get(bid) == "todo", before=prev_open,
                              seq=r.get("seq"), results=bool(b.get("results_seq")))
                ans = E.activation(ans_in, ref=ref)
                runs = {}
                for x in (b.get("builds") or []):
                    for lab, _fn in (x.get("run") or []):
                        try:
                            runs[lab] = va.run_permission(x, reg, sb.cfg)
                        except Exception:  # noqa: BLE001
                            runs[lab] = (True, "")
                found = []
                walk(r["frame"], "step", found)
                for w, part, label, state in found:
                    if not label or label[0] in "▸▾" or label.startswith(("I do it", "AI may do it")):
                        continue
                    low = " ".join(label.lower().replace("…", "").replace("...", "").split())
                    in_results = bool(b.get("results_seq")) and (low in RESULTS or low.startswith("earlier reviews"))
                    role = "run" if label in runs else E.declared_role(w)
                    today = state != "disabled"
                    v = E.button_state(ans, label, role=role, run_perm=runs.get(label), results_line=in_results,
                                       seq=r.get("seq"),
                                       owner_off=(getattr(w, "_owner_state", state) == "disabled") if hasattr(w, "_owner_state")
                                       else (not today and not by_lock(w)))
                    if v is not None and hasattr(w, "_owner_state"):
                        v = (v[0] and w._owner_state != "disabled", v[1], v[2])
                    rows.append(dict(block=sid, step=bid, state=ans["state"], label=label,
                                     role=E.role_of(label, declared=role) or "-", today=today,
                                     engine=None if v is None else v[0], why="" if v is None else v[1],
                                     rule="" if v is None else v[2], ref=ref))
                # AD10c (2026-12-21): every acting block draws an Accept (F5 d drew none and the audit passed)
                t_ = str(b.get("title", "")).lower()
                if not (t_.startswith("approve") or b.get("manual") or str(b.get("makes") or "").lower().startswith(
                        "n/a: a link")) and not any(str(lab or "").startswith("Accept") for _w, _p, lab, _s in found):
                    try:
                        acts = sb._ctl().block_artifacts(r.get("reg_rows") or {}, sb.sid, bid)
                    except Exception:  # noqa: BLE001
                        acts = True
                    if acts:
                        errors.append((f"{sid} {bid}", f"no Accept drawn (state {sb.states.get(bid)}; rows "
                                                        "KIT_accept_rows.md AD10b/AD10c)"))
                if sb.states.get(bid) != "done" and prev_open is None:
                    prev_open = bid
        except Exception:  # noqa: BLE001
            errors.append((sid, traceback.format_exc()[-300:]))
        try:
            sb.winfo_toplevel().destroy()
        except Exception:  # noqa: BLE001
            pass
    return rows, errors


def to_md(rows, errors, cfg_path):
    ch = [x for x in rows if x["engine"] is not None and x["engine"] != x["today"]]
    nr = [x for x in rows if x["rule"] == "R-A7"]
    L = [f"# Activation dry run - {time.strftime('%Y-%m-%d %H:%M')}", "",
         f"Config `{cfg_path}`. Rows `docs\\block_rows\\KIT_activation_rows.md` (AC2). Every block panel built "
         "hidden in the mode it opens in, every step opened, every button compared: on today vs on by the rules "
         "engine. **Nothing was changed or applied.**", "",
         f"- Buttons found: {len(rows)}; would change: **{len(ch)}** "
         f"({sum(1 for x in ch if not x['engine'])} would turn grey, {sum(1 for x in ch if x['engine'])} would turn on);"
         f" with no role: **{len(set((x['label']) for x in nr))}** distinct labels.", ""]
    L += ["## Buttons with no role (R-A7: grey until named)", "", "| Label | Where |", "|---|---|"]
    by = {}
    for x in nr:
        by.setdefault(x["label"], []).append(f"{x['block']} {x['step']}")
    L += [f"| {k} | {', '.join(sorted(set(v)))} |" for k, v in sorted(by.items())]
    L += ["", "## Buttons that would change", "", "| Where | Step state | Button | Role | Today | Engine | Why | Rule |",
          "|---|---|---|---|---|---|---|---|"]
    for x in ch:
        if x["rule"] == "R-A7":
            continue
        L.append(f"| {x['block']} {x['step']}{' (ref)' if x['ref'] else ''} | {x['state']} | {x['label']} | "
                 f"{x['role']} | {'on' if x['today'] else 'grey'} | {'on' if x['engine'] else 'grey'} | {x['why']} | "
                 f"{x['rule']} |")
    L += ["", "## Every button", "", "| Where | Step state | Button | Role | Today | Engine | Rule |",
          "|---|---|---|---|---|---|---|"]
    for x in rows:
        L.append(f"| {x['block']} {x['step']}{' (ref)' if x['ref'] else ''} | {x['state']} | {x['label']} | "
                 f"{x['role']} | {'on' if x['today'] else 'grey'} | "
                 f"{'-' if x['engine'] is None else 'on' if x['engine'] else 'grey'} | {x['rule'] or 'R-A8'} |")
    if errors:
        L += ["", "## Errors", ""] + [f"- {s}: `{e}`" for s, e in errors]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--md")
    ap.add_argument("--mode", choices=("work", "reference"))
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    rows, errors = run(os.path.abspath(a.config), a.mode)
    out = a.md or os.path.join(cowork_paths.ROOT, "docs", "audits",
                               f"activation_dry_run_{time.strftime('%Y-%m-%d')}" + (f"_{a.mode}" if a.mode else "")
                               + ".md")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    open(out, "w", encoding="utf-8", newline="\r\n").write(to_md(rows, errors, a.config))
    ch = [x for x in rows if x["engine"] is not None and x["engine"] != x["today"]]
    print(f"{len(rows)} buttons, {len(ch)} would change, "
          f"{len(set(x['label'] for x in rows if x['rule'] == 'R-A7'))} labels with no role, {len(errors)} errors -> {out}")
    for s, e in errors:
        print("ERROR", s, e[-200:])


if __name__ == "__main__":
    main()
