r"""
The review-list item model shared by every cowork step with item decisions (lifted from dsm	oolseview_panel.py,
Phase 2 shared base 2026-12-06): a step's items, the operator's marks (marks.json) and the AI agent's provisional
marks (ai_marks.json). review_layer.py turns the same items into the QGIS review list; the DSM's D3-D9 and the flood
steps' review blocks subclass it.

    class F1e(ReviewStep):
        sid, folder, title = "F1", "F1_watershed", "F1 - canal split points"
        marks = [("reaches", "Reaches the town"), ("misses", "Misses the town")]
        def items(self): return [{"key", "num", "label", "why", "sugg", "doubt", "x", "y", "details", "geom"}, ...]
"""
import json
import os


def _read(p, default=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write(p, obj):
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(tmp, p)


class ReviewStep:
    sid = folder = title = intro = ""
    marks = []                     # (mark, button text)
    runs = []                      # (button text, script, args, log name, what)
    run_why = run_gives = review_why = review_gives = ""

    marks_file = "marks.json"     # a second list in the same step folder uses its own file

    def __init__(self, cfg):
        self.cfg = cfg
        self.out = self.step_dir(cfg)
        os.makedirs(self.out, exist_ok=True)

    # marks in marks.json by item key
    def marks_path(self):
        return os.path.join(self.out, self.marks_file)

    def get_marks(self):
        return _read(self.marks_path(), {}) or {}

    def set_mark(self, it, mark):
        m = self.get_marks()
        if mark:
            m[it["key"]] = mark
        else:
            m.pop(it["key"], None)
        _write(self.marks_path(), m)

    def mark_of(self, it, marks):
        return marks.get(it["key"])

    # the AI's provisional marks (2026-12-04, operator: "ask AI to do it and approve it provisionally, the items
    # marked for QField check and future operator check"): {key: {mark, why, date}} - not yours: get_marks() does
    # not return them, the field survey still lists the items, your own mark replaces them
    def ai_path(self):
        return os.path.join(self.out, "ai_" + self.marks_file)

    def get_ai_marks(self):
        return _read(self.ai_path(), {}) or {}

    def set_ai_marks(self, d):
        _write(self.ai_path(), d)

    def items(self):
        return []

    def result_line(self):
        return ""

    def done_file(self):
        return None

    def step_dir(self, cfg):
        return os.path.join(cfg["out_dir"], self.folder)

    def neighbours(self):
        """A GeoDataFrame drawn grey around the item (or None)."""
        return None

    def qgis_layers(self):
        return []
