"""Situation test (Cowork Panel Table B9): play each row of a Block's situation table and compare the step's state and
line with what the table expects. Read only: every situation is built in a temporary folder; nothing in the study
is changed.

    python common\\checks\\panel_states_check.py --config pipeline\\site.json [--block F4]

The workflow supplies its situations (Workflow.situations(cfg) -> list of dicts):
    id       the row (e.g. "F4-6")
    block    the Block id; step: the step id
    set      callable(sandbox_dir) -> a function that undoes the set-up (it patches where the step reads)
    state    the expected state: todo / done / redo / running
    has      a text the step's line must contain (optional)
    defn     callable(block dict) -> (ok, why), for rows about the step's definition (optional; then no check is run)

2026-12-10, first version: the state level (the step's own check, as the panel shows it). The panel level (which
buttons are active and framed, the locks between Blocks, the Approve step, the overview) is the next version: it needs
the panel built off-screen on a copy of the step's folders.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import cowork_paths  # noqa: E402

OUT = os.path.join(cowork_paths.ROOT, "docs", "situations_{wf}.json")


def run(cfg, cfg_path, only=None):
    cowork_paths.setup(dsm=False)
    import status_db
    wfk = cowork_paths.workflow_key(cfg)          # rows KIT_split_rows.md SP2
    cowork_paths.load_workflow(cfg)              # sets it on the shared engine (or COWORK_WORKFLOW's variant)
    from cowork_ui import workflow as wf
    from cowork_ui import step_panel
    sit = getattr(wf.DEF, "situations", None)
    rows = sit(cfg) if sit else []
    res = []
    for r in rows:
        if only and r["block"] != only:
            continue
        sb = tempfile.mkdtemp(prefix="situation_")
        undo = None
        try:
            undo = r["set"](sb) if r.get("set") else None
            D = wf.DEF.step_def(cfg, cfg_path, r["block"])
            bl = {b["id"]: b for b in step_panel.headless_blocks(cfg, D, cfg_path)}
            b = bl.get(r["step"])
            if b is None:
                res.append((r, "FAIL", f"no step {r['step']}"))
                continue
            if r.get("defn"):
                ok, why = r["defn"](b)
                res.append((r, "PASS" if ok else "FAIL", why))
                continue
            st, line = b["check"]({})
            ok = st == r["state"] and (not r.get("has") or r["has"].lower() in str(line).lower())
            res.append((r, "PASS" if ok else "FAIL", f"{st}: {str(line)[:140]}"))
        except Exception as ex:  # noqa: BLE001
            res.append((r, "FAIL", f"error: {ex}"))
        finally:
            if undo:
                undo()
            shutil.rmtree(sb, ignore_errors=True)
    return wfk, res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--block")
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding="utf-8"))
    name, res = run(cfg, a.config, a.block)
    out = OUT.format(wf=name)
    old = {}
    try:
        old = json.load(open(out, encoding="utf-8"))
    except (OSError, ValueError):
        pass
    for r, v, why in res:
        old[r["id"]] = {"block": r["block"], "step": r["step"], "what": r.get("what", ""), "result": v, "found": why,
                        "date": time.strftime("%Y-%m-%d %H:%M")}
        print(f"  {v}  {r['id']:7} {r['block']} {r['step']}  {r.get('what', '')[:60]}  -> {why[:90]}")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(old, f, indent=1, ensure_ascii=False)
    fails = sum(1 for _r, v, _w in res if v != "PASS")
    print(f"{len(res)} situations, {fails} failed -> {out}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
