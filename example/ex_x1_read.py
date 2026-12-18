r"""X1 a, the example's first engine: reads the points (x, y, height) of the site's source file and writes
X1_points\points.json (the points, their count and extent). An engine is a plain command line: the panel runs it
in the background, the AI agent runs it through the controller (common\status\controller.py run ...).

    python example\ex_x1_read.py --config example\site\site.json
"""
import argparse
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "common"))
import cowork_paths  # noqa: E402
cowork_paths.setup()


def paths(cfg):
    d = os.path.join(cfg["out_dir"], "X1_points")
    return {"dir": d, "out": os.path.join(d, "points.json"), "src": cfg["source"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding="utf-8"))
    P = paths(cfg)
    os.makedirs(P["dir"], exist_ok=True)
    pts = [{k: float(v) for k, v in r.items()} for r in csv.DictReader(open(P["src"], encoding="utf-8"))]
    xs, ys = [p["x"] for p in pts], [p["y"] for p in pts]
    out = {"count": len(pts), "extent": [min(xs), min(ys), max(xs), max(ys)], "points": pts}
    json.dump(out, open(P["out"], "w", encoding="utf-8"), indent=1)
    import status_db                          # the build, recorded by the code that made it (audit L)
    status_db.record(cfg, "x1_points", "ex_x1_read", f"{len(pts)} points")
    print(f"{len(pts)} points -> {P['out']}")


if __name__ == "__main__":
    main()
