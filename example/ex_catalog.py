r"""The example's artifact catalog (the relationship table): every file the workflow makes, the step and block that
make it, its inputs, its users and how to rebuild it. The status register (common\status\status_db.py) reads it
through cowork_project.json; the dependency audit checks it (no loops, no input from a later step).

    row: (id, title, step, block, folder, path, inputs, users, how to rebuild)
"""
import os

HOOKED = {"x1_points", "x2_summary"}      # builders that record each build themselves (audit L)


def catalog(cfg):
    out = cfg["out_dir"]
    return [
        ("x0_source", "The source points (x, y, height)", "X1", "a", "data", cfg["source"], [], "X1 a",
         "the operator's file"),
        ("x1_points", "X1 the points read", "X1", "a", "X1_points", os.path.join(out, "X1_points", "points.json"),
         ["x0_source"], "X2 a", "X1 a: Read the points"),
        ("x2_summary", "X2 the summary", "X2", "a", "X2_summary", os.path.join(out, "X2_summary", "summary.json"),
         ["x1_points"], "-", "X2 a: Make the summary"),
    ]
