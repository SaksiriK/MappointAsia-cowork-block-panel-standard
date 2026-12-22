"""BS9 (rows docs/block_rows/KIT_status_script_rows.md): the status script is the one calculation.

    python common/checks/block_status_check.py --config <site.json | dsm_site.json>

Checks:
  BS9a  every step with blocks evaluates without a window, with no error;
  BS9b  the panel code has no second calculation: StepBlocks.refresh calls block_status.evaluate and does not call
        the rules engine's step_state itself; the Approve check reads the states of the same evaluation (states=);
  BS9c  a stale approval upstream comes first in the owed presses (synthetic chain, no files);
  BS9d  each open panel's last drawing agrees with the script (sync); a difference is reported (WARN: the panel may
        not have redrawn yet), never written over.
Exit 1 on a FAIL.
"""
import ast
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
COMMON = os.path.dirname(HERE)
sys.path.insert(0, COMMON)


def _calls(fn_node):
    out = set()
    for n in ast.walk(fn_node):
        if isinstance(n, ast.Call):
            f = n.func
            out.add(f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", ""))
    return out


def check_code():
    """BS9b."""
    fails = []
    src = open(os.path.join(COMMON, "cowork_ui", "panel_common.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    ref = None
    for n in ast.walk(tree):
        if isinstance(n, ast.ClassDef) and n.name == "StepBlocks":
            for m in n.body:
                if isinstance(m, ast.FunctionDef) and m.name == "refresh":
                    ref = m
    if ref is None:
        return ["StepBlocks.refresh not found"]
    calls = _calls(ref)
    if "evaluate" not in calls:
        fails.append("StepBlocks.refresh does not call block_status.evaluate")
    if "step_state" in calls:
        fails.append("StepBlocks.refresh calls the rules engine's step_state itself (a second calculation)")
    import builtins                         # BS9e: no name used in refresh that is never defined (2026-12-20: a
    known = set(dir(builtins))              # leftover 'con' stopped every panel after its first drawing)
    for n in tree.body:
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            known |= {(a.asname or a.name).split(".")[0] for a in n.names}
        elif isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            known.add(n.name)
        elif isinstance(n, ast.Assign):
            known |= {t.id for t in n.targets if isinstance(t, ast.Name)}
    for n in ast.walk(ref):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            known.add(n.id)
        elif isinstance(n, ast.arg):
            known.add(n.arg)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            known |= {(a.asname or a.name).split(".")[0] for a in n.names}
        elif isinstance(n, ast.ExceptHandler) and n.name:
            known.add(n.name)
        elif isinstance(n, ast.comprehension):
            for t in ast.walk(n.target):
                if isinstance(t, ast.Name):
                    known.add(t.id)
    undef = sorted({n.id for n in ast.walk(ref) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
                    and n.id not in known})
    if undef:
        fails.append("StepBlocks.refresh uses names never defined: " + ", ".join(undef))
    seg = ast.get_source_segment(src, ref) or ""
    if "states=self.states" not in seg:
        fails.append("StepBlocks.refresh does not pass states= (the Approve check would read the last refresh)")
    return fails


def check_owed_order():
    """BS9c: synthetic - a stale earlier step's owed press comes before a later step's."""
    from cowork_ui import block_status as bs
    ch = {"steps": [], "owed": []}
    a = [dict(bid="a", title="Run", st="review", own_accept=True, gated=[], line="", live=[], events=[]),
         dict(bid="b", title="Approve Z1", st="todo", own_accept=False, gated=["a"], line="", live=[])]
    b = [dict(bid="a", title="Run", st="review", own_accept=False, gated=["Z1"], line="", live=[])]
    o1 = [("Z1",) + o for o in bs.owed_of("Z1", a, None)]
    o2 = [("Z2",) + o for o in bs.owed_of("Z2", b, None)]
    ch["owed"] = o1 + o2
    ready = [o for o in ch["owed"] if not o[5]]
    first = ready[0] if ready else None
    if not first or first[0] != "Z1" or first[3] != "Accept":
        return [f"owed order: expected Z1 a Accept first, got {first}"]
    if any(o[3].startswith("Approve") for o in o1):
        return ["owed: an Approve was offered while a block before it is not done"]
    return []


def check_seq_press(ch=None):
    """BS11 / BS9f: an owed press on a block with a results sequence is the press the activation has on (R-A9):
    synthetic (sequence at 'Open the report') and on every real step of the chain."""
    from cowork_ui import block_status as bs, rules_engine as re_
    out = []
    q = {"items": ["Read", "Open the report", "Accept"], "wanted": "Open the report (English)", "text": "open it",
         "phase": "results"}
    o = bs.owed_of("Z1", [dict(bid="d", title="Results", st="review", own_accept=False, gated=[], line="",
                               live=[], events=[], seq=q)], None)
    if not o or o[0][2] != "Open the report (English)":
        out.append(f"synthetic: a review block at 'Open the report' owes {o[0][2] if o else None!r}, not the report")
    for s in (ch or {}).get("steps", []):
        seqs = {b_["bid"]: b_.get("seq") for b_ in s.get("blocks", []) if isinstance(b_, dict)}
        for o_ in [x for x in (ch or {}).get("owed", []) if x[0] == s["id"]]:
            q_ = seqs.get(o_[2])
            if o_[3] == "Accept" and q_ and q_.get("items"):
                on = re_.button_state({}, "Accept", role="accept", results_line=True, seq=q_)
                if not (on and on[0]):
                    out.append(f"{s['id']} {o_[2]}: the NEXT PRESS names Accept, which R-A9 keeps grey ({on[1]})")
    return out


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    o = ap.parse_args(argv)
    import cowork_paths
    cowork_paths.setup(dsm=False)
    cfg = json.load(open(o.config, encoding="utf-8"))
    cowork_paths.load_workflow(cfg)
    from cowork_ui import block_status as bs
    fails, warns = [], []
    fails += [f"BS9b {x}" for x in check_code()]
    fails += [f"BS9c {x}" for x in check_owed_order()]
    ch = bs.chain(cfg, os.path.abspath(o.config))
    n = 0
    fails += [f"BS11 {x}" for x in check_seq_press(ch)]
    for s in ch["steps"]:
        if s.get("error"):
            fails.append(f"BS9a {s['id']}: {s['error']}")
        n += len(s["blocks"])
    for sid, bid, d, s_ in bs.sync(cfg, os.path.abspath(o.config), ch):
        warns.append(f"BS9d {sid} {bid}: the open panel drew '{d}', the script says '{s_}'")
    print(f"block status check: {len(ch['steps'])} steps, {n} blocks evaluated; {len(fails)} FAIL, {len(warns)} WARN")
    for x in fails:
        print("  FAIL", x)
    for x in warns:
        print("  WARN", x)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
