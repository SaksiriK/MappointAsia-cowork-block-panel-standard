"""The shared palette (palette.json): one set of colours for QGIS and the 3D viewer (2026-12-06)."""
import json
import os

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "palette.json")
_P = None


def load():
    global _P
    if _P is None:
        _P = json.load(open(PATH, encoding="utf-8"))
    return _P


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
