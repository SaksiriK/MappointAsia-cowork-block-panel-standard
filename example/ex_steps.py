r"""
The example's Blocks as StepDefs (common\cowork_ui\step_panel.py): each block is a dict - id, title, check (the
block's state from the record), body (its text), builds (the engine runs, with the artifacts each makes), views (what
it shows in each viewer, or "n/a: why"), why / gives (the reason and the product), who may do it.
Every block's behaviour is first a row (docs\block_rows\), then a situation test, then this code.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ex_workflow  # noqa: E402,F401  (sets the example workflow on the shared engine)
from cowork_ui.step_panel import StepDef, approve_block  # noqa: E402
import ex_x1_read  # noqa: E402
import ex_x2_summary  # noqa: E402


class X(StepDef):
    folder_name = ""

    def __init__(self, cfg, cfg_path):
        super().__init__(cfg, cfg_path)
        self.folder = os.path.join(cfg["out_dir"], self.folder_name)
        os.makedirs(self.folder, exist_ok=True)
        self.doc = self.folder_name

    def _j(self, p):
        import json
        try:
            return json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            return {}


class X1(X):
    sid, title = "X1", "X1 - read the points (example workflow)"
    folder_name = "X1_points"
    intro = "Read the source points and check their count and extent; you approve them for X2."

    def draw(self, ax, P):
        pts = self._j(ex_x1_read.paths(self.cfg)["out"]).get("points") or []
        if not pts:
            ax.text(0.5, 0.5, "Read the points (block a)", ha="center", transform=ax.transAxes)
            return
        ax.scatter([p["x"] for p in pts], [p["y"] for p in pts], c=[p["height"] for p in pts], s=18)
        ax.set_aspect("equal")
        ax.set_title(f"X1 - {len(pts)} points (colour = height: dark low, yellow high)", fontsize=9)

    def blocks(self, P):
        Pt = ex_x1_read.paths(self.cfg)
        eng = os.path.join(HERE, "ex_x1_read.py")
        j = lambda: self._j(Pt["out"])  # noqa: E731
        return [dict(id="a", title="Read the points", default=(False, True),
                     check=lambda e: P.file_check(Pt["out"], "Read the points.", after=[Pt["src"]], log="x1_read.log",
                                                  line=lambda: f"{j().get('count')} points" if j() else ""),
                     views="n/a: the points are drawn in the panel's map (an example with no GIS layer)",
                     body=lambda f: P.note(f, "Reads x, y and height of every point of the site's source file."),
                     builds=[dict(id="a1", seq="Make the points list", title="The points", artifacts=["x1_points"],
                                  run=[("Make the points list", lambda: P.run(eng, ["--config", self.cfg_path],
                                                                         "x1_read.log", "X1 a: read"))])],
                     why="X2 is built on these points.", gives="points.json: the points, their count and extent.",
                     ai_action="read the points and report the count", ai_recommended="The AI agent reads; you accept."),
                approve_block(P, "b", "b")]


class X2(X):
    sid, title = "X2", "X2 - summary (example workflow)"
    folder_name = "X2_summary"
    intro = "The mean and highest height of X1's points and how many stand above the threshold; you approve."

    def draw(self, ax, P):
        s = self._j(ex_x2_summary.paths(self.cfg)["out"])
        ax.axis("off")
        if not s:
            ax.text(0.5, 0.5, "Make the summary (block a)", ha="center", transform=ax.transAxes)
            return
        for k, (n, v) in enumerate([("points", s["count"]), ("mean height", s["mean"]), ("highest", s["max"]),
                                    (f"above {s['above']} m", s["n_above"])]):
            ax.text(0.05, 0.85 - 0.1 * k, f"{n:14} {v}", family="monospace", transform=ax.transAxes)

    def blocks(self, P):
        Pt = ex_x2_summary.paths(self.cfg)
        eng = os.path.join(HERE, "ex_x2_summary.py")
        appr = os.path.join(self.cfg["out_dir"], "X1_points", "approval.json")
        return [dict(id="a", title="Make the summary", default=(False, True),
                     check=lambda e: P.file_check(Pt["out"], "Make the summary after X1 is approved.",
                                                  after=[Pt["src"], appr], log="x2_summary.log",
                                                  line=lambda: (f"mean {self._j(Pt['out']).get('mean')} m"
                                                                if os.path.exists(Pt["out"]) else "")),
                     views="n/a: a table, drawn in the panel",
                     body=lambda f: P.note(f, "Mean and highest height of X1's points; how many above 20 m."),
                     builds=[dict(id="a1", seq="Make the summary", title="The summary", artifacts=["x2_summary"],
                                  run=[("Make the summary", lambda: P.run(eng, ["--config", self.cfg_path],
                                                                          "x2_summary.log", "X2 a: summary"))])],
                     why="The product of the example.", gives="summary.json.",
                     ai_action="make the summary and report it", ai_recommended="The AI agent builds; you accept."),
                approve_block(P, "b", "b")]


STEPS = {"X1": X1, "X2": X2}
