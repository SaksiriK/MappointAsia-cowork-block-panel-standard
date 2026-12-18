r"""Opens the block panel of an example Block.

    python example\ex_panel.py --config example\site\site.json --step X1 [--mode work|reference]
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ex_steps  # noqa: E402
from cowork_ui import step_panel  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--step", required=True, choices=sorted(ex_steps.STEPS))
    ap.add_argument("--mode", choices=("work", "reference"))
    a = ap.parse_args()
    cp = os.path.abspath(a.config)
    step_panel.panel(cp, ex_steps.STEPS[a.step](json.load(open(cp, encoding="utf-8")), cp), a.mode)


if __name__ == "__main__":
    main()
