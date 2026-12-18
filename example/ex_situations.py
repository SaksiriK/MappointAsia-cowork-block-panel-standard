r"""The example's situation rows (Cowork Panel Table B9): a state of the record, set up in a sandbox, and the state the
block's check must give. common\checks\panel_states_check.py plays them; nothing in the site is changed.

    python common\checks\panel_states_check.py --config example\site\site.json
"""
import json
import os
import time

import ex_x1_read
import ex_x2_summary


def _patch(mod, P):
    real = mod.paths
    mod.paths = lambda cfg: P
    return lambda: setattr(mod, "paths", real)


def _file(p, obj, age=0.0):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(obj, open(p, "w", encoding="utf-8"))
    t = time.time() - age
    os.utime(p, (t, t))


def rows(cfg):
    def x1(sb, out=None, src_age=100.0, out_age=None):
        P = {"dir": sb, "out": os.path.join(sb, "points.json"), "src": os.path.join(sb, "points.csv")}
        _file(P["src"], {}, src_age)
        if out_age is not None:
            _file(P["out"], {"count": 3, "points": []}, out_age)
        return _patch(ex_x1_read, P)

    def x2_x1_approved_later(sb):
        P = {"dir": sb, "out": os.path.join(sb, "summary.json"), "src": os.path.join(sb, "points.json")}
        _file(P["src"], {}, 300)
        _file(P["out"], {"mean": 10}, 200)
        appr = os.path.join(cfg["out_dir"], "X1_points", "approval.json")
        had = os.path.exists(appr)
        old = open(appr, encoding="utf-8").read() if had else None
        _file(appr, {"by": "situation test"}, 0)              # X1 approved after the summary was made

        def undo():
            if had:
                open(appr, "w", encoding="utf-8").write(old)
            else:
                os.remove(appr)
        u = _patch(ex_x2_summary, P)
        return lambda: (u(), undo())

    return [
        dict(id="EX-1", block="X1", step="a", what="nothing read yet: not started",
             set=lambda sb: x1(sb), state="todo"),
        dict(id="EX-2", block="X1", step="a", what="read after the source changed: done, with the count",
             set=lambda sb: x1(sb, src_age=100, out_age=10), state="done", has="3 points"),
        dict(id="EX-3", block="X1", step="a", what="the source changed after the read: redo",
             set=lambda sb: x1(sb, src_age=5, out_age=100), state="redo"),
        dict(id="EX-4", block="X2", step="a", what="X1 approved again after the summary: redo",
             set=x2_x1_approved_later, state="redo"),
        dict(id="EX-5", block="X2", step="b", what="Approve is the operator's alone",
             defn=lambda b: (b.get("ai") is False and b.get("me") is False and b.get("default") == (True, False),
                             f"ai {b.get('ai')}, default {b.get('default')}")),
    ]
