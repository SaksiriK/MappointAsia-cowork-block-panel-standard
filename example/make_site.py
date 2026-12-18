r"""Writes example\site\site.json for this clone (absolute paths), the example's site file.

    python example\make_site.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
site = os.path.join(HERE, "site")
os.makedirs(site, exist_ok=True)
cfg = {"example": True, "name": "Example site", "out_dir": site, "source": os.path.join(HERE, "data", "points.csv")}
json.dump(cfg, open(os.path.join(site, "site.json"), "w", encoding="utf-8"), indent=1)
print("written", os.path.join(site, "site.json"))
