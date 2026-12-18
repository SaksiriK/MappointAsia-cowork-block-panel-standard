r"""
Walk a step panel as the operator does (S12 screen check; operator 2026-12-15: "you need to be able to operate the panels
like an operator so you can visually check it").

Opens the step's real panel in a visible window, closes every block, grabs the window (the overview), then opens each
block in turn the way its "open" button does, grabs the window, and closes it again. No other button is pressed and
nothing is written. The pictures go to --out as <step>_overview.png, <step>_<block>.png, and a contact sheet
<step>_sheet.png.

    python common\checks\panel_walk.py --config dsm\sites\<city>\dsm_site.json --step D2 --out <folder>
    python common\checks\panel_walk.py --config pipeline\site.json --step F1 --out <folder>

With the DSM network-first workflow set COWORK_WORKFLOW=nf_workflow. The AI agent looks at every picture, then records
the check with panel_table.py screen. For clicking the open panel itself (look buttons, QGIS, 3D), start the panel with
the console Python (flood1_env\Scripts\python.exe), whose window the AI agent's screen control can reach.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import cowork_paths  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--step", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--size", default="1800x1000")
    ap.add_argument("--wait", type=int, default=7000, help="ms before the walk starts (the panel draws first)")
    a = ap.parse_args()
    cp = os.path.abspath(a.config)
    cfg = json.load(open(cp, encoding="utf-8"))
    W = cowork_paths.workflow(cfg)                                   # rows KIT_split_rows.md SP2
    cowork_paths.setup()
    import importlib
    if not W.get("steps_module"):
        cowork_paths.load_workflow(cfg)
    S = importlib.import_module(W.get("steps_module") or W.get("panel_steps") or "")
    import tkinter as tk
    from PIL import Image, ImageGrab
    from cowork_ui import panel_common as pc, step_panel
    os.makedirs(a.out, exist_ok=True)
    shots = []
    orig = tk.Tk.mainloop

    def ml(self, n=0):
        self.geometry(a.size + "+0+0")

        def find(w):
            if isinstance(w, pc.StepBlocks):
                return w
            for c in w.winfo_children():
                r = find(c)
                if r:
                    return r

        def shot(name):
            self.update()
            time.sleep(0.8)
            self.update()
            x, y = self.winfo_rootx(), self.winfo_rooty()
            p = os.path.join(a.out, f"{a.step}_{name}.png")
            ImageGrab.grab((x, y, x + self.winfo_width(), y + self.winfo_height()), all_screens=True).save(p)
            shots.append((name, p))

        def run():
            sb = find(self)
            for b in list(sb.rows):
                if sb.rows[b]["open"]:
                    sb.toggle(b)
            shot("overview")
            def to_top(b):                                 # 2026-12-15: scroll the right side to the opened block
                w = sb.rows[b]["body"]
                cv = w.master
                while cv is not None and not isinstance(cv, tk.Canvas):
                    cv = cv.master
                if cv is None:
                    return
                self.update()
                inner = cv.nametowidget(cv.itemcget(cv.find_all()[0], "window")) if cv.find_all() else None
                if inner is None or inner.winfo_height() <= 1:
                    return
                y = w.winfo_rooty() - inner.winfo_rooty() - 40
                cv.yview_moveto(max(0.0, y / inner.winfo_height()))

            for b in list(sb.rows):
                for o in list(sb.rows):                    # only this block open (a refresh may open the waiting one)
                    if o != b and sb.rows[o]["open"]:
                        sb.toggle(o, refresh=False)
                sb.toggle(b)
                to_top(b)
                shot(b)
                sb.toggle(b)
            self.destroy()
        self.after(a.wait, run)
        self.lift()
        self.attributes("-topmost", True)
        orig(self, n)
    tk.Tk.mainloop = ml
    step_panel.panel(cp, S.STEPS[a.step](cfg, cp), None)
    if shots:                                              # a contact sheet: the map half of every picture
        ims = [Image.open(p) for _, p in shots]
        w, h = ims[0].size
        cw, ch = min(w, 1000) // 2, h // 2
        cols = 5
        sheet = Image.new("RGB", (cw * cols, ch * ((len(ims) + cols - 1) // cols)), "white")
        for i, im in enumerate(ims):
            sheet.paste(im.crop((0, 0, min(w, 1000), h)).resize((cw, ch)), ((i % cols) * cw, (i // cols) * ch))
        sheet.save(os.path.join(a.out, f"{a.step}_sheet.png"))
    print(f"{len(shots)} pictures -> {a.out}: " + ", ".join(n for n, _ in shots))


if __name__ == "__main__":
    main()
