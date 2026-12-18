r"""X2 a, the example's second engine: summarises X1's points (mean and highest height, how many above a
threshold) into X2_summary\summary.json. Its input is X1's output: when X1 is rebuilt, this goes out of date
(the status register, by lineage).

    python example\ex_x2_summary.py --config example\site\site.json [--above 20]
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "common"))
import cowork_paths  # noqa: E402
cowork_paths.setup()
import ex_x1_read  # noqa: E402


def paths(cfg):
    d = os.path.join(cfg["out_dir"], "X2_summary")
    return {"dir": d, "out": os.path.join(d, "summary.json"), "src": ex_x1_read.paths(cfg)["out"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--above", type=float, default=20.0)
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding="utf-8"))
    P = paths(cfg)
    if not os.path.exists(P["src"]):
        raise SystemExit("X1's points are not there yet: run X1 a first")
    pts = json.load(open(P["src"], encoding="utf-8"))["points"]
    h = [p["height"] for p in pts]
    out = {"count": len(h), "mean": round(sum(h) / len(h), 2), "max": max(h), "above": a.above,
           "n_above": sum(1 for v in h if v > a.above)}
    os.makedirs(P["dir"], exist_ok=True)
    json.dump(out, open(P["out"], "w", encoding="utf-8"), indent=1)
    import status_db
    status_db.record(cfg, "x2_summary", "ex_x2_summary", f"mean {out['mean']}")
    print(out)


if __name__ == "__main__":
    main()
