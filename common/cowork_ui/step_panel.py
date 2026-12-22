r"""
The generic block step panel (Phase 2 shared base, 2026-12-06): one panel engine for any cowork step that is a list
of blocks a, b, c ... in the city DSM's format (StepHeader, StepBlocks with "I do it" / "AI may do it" / "Ask the AI
agent", strict order, the console that follows the AI agent, the remarks box, a map on the left). A workflow describes
each step as a StepDef; the blocks are built from a few kinds that every step shares:

    run      buttons that start the step's engines in the background (console, log, .running marker)
    card     an instruction card for work the operator does in another program (HEC-RAS / RAS Mapper / QGIS), with
             "Open in HEC-RAS editor" (common\viewers\hecras_open.py: never while a model computes) and Mark done
    link     a product of another workflow used here (e.g. D7's perimeter): its file, time and whether it changed
             since this step took it; "Use it" records the link
    review   a review list of items (cowork_ui.review_step.ReviewStep): the same list in QGIS (review_layer), marks,
             the AI agent's provisional marks, "agree with the suggestion", order box
    approve  the last block, always the operator's: writes approval.json

The flood workflow's F1-F7 panels are StepDefs on this (flood\f_steps.py); the city DSM's D3-D9 keep their own
review panel (dsm\tools\review_panel.py) on the same parts.

    panel(cfg_path, step_def, mode=None)
"""
import json
import os
import sys
import time

COMMON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if COMMON not in sys.path:
    sys.path.insert(0, COMMON)
import cowork_paths  # noqa: E402

cowork_paths.setup(dsm=False)


def _read(p, default=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(tmp, p)


def mtime(p):
    try:
        return os.path.getmtime(p)
    except OSError:
        return 0


def when(t):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(t)) if t else ""


class StepDef:
    """One step of a workflow, described for the generic panel. Subclass and fill in."""
    sid = ""                 # "F1"
    title = ""               # window title "F1 - watershed (flood study)"
    intro = ""               # the bold line at the top right
    doc = ""                 # docs\steps\<doc>.md ("What is this step?")
    folder = ""              # the step folder (absolute), set in __init__
    size = "1750x1000"

    def __init__(self, cfg, cfg_path):
        self.cfg, self.cfg_path = cfg, cfg_path

    def blocks(self, P):
        """[block dicts for StepBlocks], built with P's helpers (P.run_check, P.card_body, P.review_body ...)."""
        return []

    def draw(self, ax, P):
        """The map on the left (matplotlib axes); P.sel is the selected review item or None."""
        ax.text(0.5, 0.5, "no map for this step yet", ha="center", transform=ax.transAxes)

    def layers(self):
        """The step's layers for 'Show in QGIS' (each with a named style from the palette)."""
        return []

    def live(self, lang):
        """This site's current results, appended to 'What is this step?'."""
        return ""


def headless_blocks(cfg, D, cfg_path="site.json", blocks=None):
    """A StepDef's blocks without a window (the real check helpers - file_check, approve_check ... - and no widgets):
    for the checks and the dependency audit (Workflow.block_defs)."""
    class _Job:
        what, block, t0 = "", None, 0

        def busy(self):
            return False

    class _P(Panel):
        def __init__(self):
            self.root, self.cfg, self.cfg_path, self.D, self.hdr = None, cfg, cfg_path, D, None
            self.place, self.viewers, self.blocks, self.sel, self.reviews = None, None, None, None, {}
            self.job, self.console, self.status, self.redraw = _Job(), None, None, (lambda *a, **k: None)

        def __getattr__(self, k):                  # widget helpers the bodies use: nothing to draw here
            return lambda *a, **kw: None
    from cowork_ui import panel_common as pc
    P_ = _P()
    P_.blocks = blocks          # BS2: block_status's stand-in (defs, states as worked out, ticks, approval_stale)
    defs = pc.operator_only(D.blocks(P_))      # AN1: as the panel sees them
    if blocks is not None:
        blocks.defs = defs
    return defs


class Panel:
    """The helpers a StepDef's blocks use (P)."""

    def __init__(self, root, cfg, cfg_path, D, hdr, job, console, status, redraw):
        import viewer_actions as va
        self.root, self.cfg, self.cfg_path, self.D, self.hdr = root, cfg, cfg_path, D, hdr
        self.place = None                                     # (x, y) clicked on the map (standard §1)
        self.viewers = va.Viewers(cfg, D.sid, cfg_path, place=lambda: self.place)   # standard §3
        self.job, self.console, self.status, self.redraw = job, console, status, redraw
        self.blocks = None
        self.active_block = None     # the block opened last (2026-12-14): a StepDef.draw may show a picture for it
        self.sel = None              # the selected review item (for the map)
        self.reviews = {}            # block id -> ReviewStep

    # ------------------------------------------------------------ general
    def refresh(self):
        if self.blocks:
            self.blocks.refresh(force=True)

    def note(self, f, text, fg="#555"):
        from tkinter import ttk
        ttk.Label(f, text=text, foreground=fg, wraplength=640, justify="left").pack(anchor="w", pady=(0, 4))

    def button(self, f, text, kind, cmd, lock=True, side=None):
        from cowork_ui import panel_common as pc
        b = pc.kbutton(f, text, kind, cmd)
        b.pack(side=side, anchor="w", padx=2 if side else 0, pady=2)
        if lock:
            self.hdr.lock(b)
        return b

    def grid_button(self, f, text, kind, cmd, lock=True, **grid):
        """A kind-coloured button placed with grid (a row of whole-class buttons); button() always packs
        (2026-12-12: packing then gridding in one frame is a Tk error)."""
        from cowork_ui import panel_common as pc
        b = pc.kbutton(f, text, kind, cmd)
        b.grid(padx=2, pady=2, sticky="w", **grid)
        if lock:
            self.hdr.lock(b)
        return b

    def open_file(self, p):
        from tkinter import messagebox
        if p and os.path.exists(p):
            os.startfile(p)
        else:
            messagebox.showinfo(self.D.sid, f"Not there yet: {p}", parent=self.root)

    # ------------------------------------------------------------ run
    def run(self, script, args, log, what, on_done=None, report=None):
        """Start an engine (python <script> <args>) in the background; one at a time.
        report: the report the job writes (a path, a list of paths or a function giving them; the first is the one to
        read). When the job ends well the panel says where each one is (console + a message) and opens the first for
        the operator to read and close (2026-12-08, operator: "It should tell me where to find it and pop it up")."""
        from tkinter import messagebox
        if self.job.busy():
            messagebox.showinfo(self.D.sid, f"Wait: {self.job.what} is still running.", parent=self.root)
            return False
        os.makedirs(self.D.folder, exist_ok=True)

        def done(ok):
            try:                                      # 2026-12-08: the status, process and permission controller
                import cowork_paths                   # records what this job built, by whom
                cowork_paths.setup(dsm=False)
                import status_db
                status_db.status(self.cfg, sync_by=f"operator ({what})" if ok else None)
            except Exception as e:  # noqa: BLE001 - recording never stops the panel
                self.console.write(f"(status register: {e})\n")
            if on_done:
                try:
                    on_done(ok)
                except Exception as e:  # noqa: BLE001
                    self.console.write(f"after the run: {e}\n")
            if ok and report:
                self.show_report(report, what)
            self.redraw()
            self.refresh()
        ok_ = self.job.start(script, list(args), os.path.join(self.D.folder, log), what, done)
        if ok_ and self.blocks:                        # 2026-12-08: the block's bar turns blue at once
            self.blocks.refresh(force=True)
        return ok_

    def show_report(self, report, what=""):
        """Say where the report(s) are and open the first one (standard: a report button shows its report)."""
        from tkinter import messagebox
        try:
            ps = report() if callable(report) else report
            ps = [ps] if isinstance(ps, str) else list(ps or [])
            ps = [os.path.normpath(p) for p in ps if p and os.path.exists(p)]
        except Exception as e:  # noqa: BLE001
            self.console.write(f"(report: {e})\n")
            return
        if not ps:
            self.console.write("(the report was not found after the run)\n")
            return
        for p in ps:
            self.console.write(f"Report: {p}\n")
        try:
            os.startfile(ps[0])
        except Exception as e:  # noqa: BLE001
            self.console.write(f"(could not open it: {e})\n")
        messagebox.showinfo(what or self.D.sid, "The report is written and opened in your browser:\n\n" + ps[0] +
                            ("\n\nAlso:\n" + "\n".join(ps[1:]) if len(ps) > 1 else "") +
                            "\n\nThe report buttons in this block open it again.", parent=self.root)

    def run_body(self, f, runs, note=None):
        """runs: [(button text, script path, args, log name, what[, report])] - report: what the job writes for the
        operator to read (shown and opened when it ends; see run())"""
        if note:
            self.note(f, note)
        for text, script, args, log, what, *rep in runs:
            self.button(f, text, "run", lambda s=script, a=args, l_=log, w=what, r=(rep or [None])[0]:
                        self.run(s, a, l_, w, report=r))

    def file_check(self, path, todo="Not run yet.", line=None, after=(), log=None):
        """(state, line) from one output file: todo when missing; redo when one of `after` (files) is newer.
        log = the block's run log (name in the step folder): running while its job runs; a failed run newer than the
        output -> redo with the log's last line (Cowork Panel Standard §5)."""
        lp = os.path.join(self.D.folder, log) if log else None
        if self.job.busy() and (os.path.normcase(self.job.log_path) == os.path.normcase(lp) if lp
                                else self.job.log_path.startswith(self.D.folder)):
            return "running", f"{self.job.what} is running (console below)"
        if lp and os.path.exists(lp) and mtime(lp) > mtime(path) - 2 and not os.path.exists(lp + ".running"):
            try:
                tail = [x.strip() for x in open(lp, encoding="utf-8", errors="replace").read().splitlines()[-8:]
                        if x.strip()]
            except OSError:
                tail = []
            if any("Traceback" in x or "Error" in x or "FAILED" in x for x in tail):
                return "redo", "The last run failed: " + (tail[-1][:150] if tail else "see its log")
        if not os.path.exists(path):
            return "todo", todo
        late = [a for a in after if mtime(a) > mtime(path) + 5]
        if late:
            return "redo", ("Built before " + ", ".join(os.path.basename(a) for a in late[:2]) +
                            " changed: run it again.")
        return "done", (line() if callable(line) else line) or f"Built {when(mtime(path))[5:]}"

    # ------------------------------------------------------------ card (another program; the operator's)
    def card_body(self, f, text, hecras=None, files=(), extra=None):
        """An instruction card; hecras = (prj_of, plan_of, action[, button text]) for 'Open in HEC-RAS editor'."""
        import tkinter as tk
        from tkinter import ttk
        box = tk.Frame(f, bg="#f7f9fc", highlightthickness=1, highlightbackground="#c6d6ee")
        box.pack(fill="x", pady=(0, 4))
        tk.Label(box, text="Instruction card", bg="#f7f9fc", font=("Segoe UI", 9, "bold"),
                 fg="#0C447C").pack(anchor="w", padx=6, pady=(4, 0))
        tk.Label(box, text=text, bg="#f7f9fc", justify="left", anchor="w", wraplength=630,
                 font=("Segoe UI", 9)).pack(anchor="w", padx=6, pady=(0, 6))
        row = ttk.Frame(f)
        row.pack(anchor="w")
        if hecras:
            import hecras_open
            prj_of, plan_of, action = hecras[:3]
            b = hecras_open.button(row, prj_of, plan_of, action,
                                   hecras[3] if len(hecras) > 3 else "Open in HEC-RAS editor")
            b.pack(side="left", padx=(0, 4))
        for lab, p in files:
            self.button(row, lab, "look", lambda p_=p: self.open_file(p_() if callable(p_) else p_), lock=False,
                        side="left")
        if extra:
            extra(f)

    def manual_check(self, e, todo, after=None):
        """A block the operator marks done (StepBlocks 'Mark done'); `after` = a file whose change undoes it."""
        if e.get("state") == "done":
            if after and mtime(after) and e.get("date", "") < when(mtime(after)):
                return "redo", f"Marked done {e.get('date', '')[5:]}, but {os.path.basename(after)} changed since."
            return "done", f"Marked done by you {e.get('date', '')[5:]}"
        return "todo", todo

    # ------------------------------------------------------------ link (another workflow's product)
    def link_path(self, bid):
        return os.path.join(self.D.folder, f"link_{bid}.json")

    def link_check(self, bid, src, what, ok_if=None):
        """src: the other workflow's file. done when this step recorded it and it has not changed since."""
        if not src or not os.path.exists(src):
            return "todo", f"{what} is not there yet ({src or 'no path'}): finish it in its own workflow first."
        if ok_if:
            why = ok_if()
            if why:
                return "todo", why
        r = _read(self.link_path(bid))
        if not r:
            return "todo", f"{what}: {os.path.basename(src)} ({when(mtime(src))[5:]}) - press 'Use it'."
        if os.path.normcase(r.get("path", "")) != os.path.normcase(src) or abs(mtime(src) - r.get("mtime", 0)) > 2:
            return "redo", (f"{what} changed after this step took it ({when(r.get('mtime'))[5:]} -> "
                            f"{when(mtime(src))[5:]}): use it again (the blocks after this one follow).")
        return "done", f"{what}: {os.path.basename(src)} of {when(mtime(src))[5:]}"

    def link_body(self, f, bid, src_of, what, note=None, show=None):
        if note:
            self.note(f, note)

        def use():
            src = src_of()
            if not src or not os.path.exists(src):
                from tkinter import messagebox
                messagebox.showinfo(self.D.sid, f"{what} is not there yet.", parent=self.root)
                return
            _write(self.link_path(bid), {"path": src, "mtime": mtime(src), "date": time.strftime("%Y-%m-%d %H:%M"),
                                         "what": what, "by": "operator"})
            self.redraw()
            self.refresh()
        row = __import__("tkinter").ttk.Frame(f)
        row.pack(anchor="w")
        self.button(row, "Use it", "keep", use, side="left")
        if show:
            self.button(row, "in QGIS", "look", show, lock=False, side="left")

    # ------------------------------------------------------------ review list
    def review_check(self, S, need_run=None):
        """done when every doubtful item has a mark (yours, or the AI agent's provisional one)."""
        if need_run and not os.path.exists(need_run):
            return "todo", "After the run before it."
        try:
            its = S.items()
        except Exception as e:  # noqa: BLE001
            return "todo", f"The list cannot be read yet ({e})."
        if not its:
            return "todo", "No items yet."
        marks, aim = S.get_marks(), S.get_ai_marks()
        doubt = [i for i in its if i.get("doubt", True)]
        mine = [i for i in doubt if S.mark_of(i, marks)]
        ai = [i for i in doubt if not S.mark_of(i, marks) and i["key"] in aim]
        left = len(doubt) - len(mine) - len(ai)
        line = (f"{len(doubt)} to decide; {len(mine)} by you" + (f", {len(ai)} by the AI agent (provisional)" if ai
                                                                 else "") + f", {left} left")
        return ("done" if doubt and not left else "todo"), line

    def review_body(self, f, bid, S, views=None):
        """The list, the decision buttons, the standard item row (in QGIS · in 3D · in QT Modeler · copy x,y · copy
        lat,lon), QGIS round trip, mark-all. views = the block's declaration (its 3D preset, its QT Modeler clip)."""
        import tkinter as tk
        from tkinter import messagebox, ttk
        from cowork_ui import panel_common as pc
        import review_layer as rl
        self.reviews[bid] = S
        ui = {}
        names = dict(S.marks)

        def items():
            try:
                return S.items()
            except Exception as e:  # noqa: BLE001
                self.status.config(text=f"{S.sid} list: {e}")
                return []

        def visible():
            its, marks = items(), S.get_marks()
            v = ui["filter"].get()
            if v == "To decide, not marked":
                its = [i for i in its if i.get("doubt", True) and not S.mark_of(i, marks)]
            elif v == "Marked by you":
                its = [i for i in its if S.mark_of(i, marks)]
            elif v == "AI marks (provisional)":
                aim = S.get_ai_marks()
                its = [i for i in its if not S.mark_of(i, marks) and i["key"] in aim]
            return its

        def fill():
            tv = ui["tv"]
            tv.delete(*tv.get_children())
            marks, aim = S.get_marks(), S.get_ai_marks()
            its, pos = rl.arrange(S, visible())
            for it in its:
                m = S.mark_of(it, marks)
                a_ = aim.get(it["key"], {}).get("mark") if not m else None
                tv.insert("", "end", iid=it["key"], values=(pos.get(it["key"], ""), it["num"], it["why"][:70],
                                                            "★ " + str(names.get(it["sugg"], it["sugg"])),
                                                            names.get(m, m or "") or (f"AI: {names.get(a_, a_)}"
                                                                                      if a_ else "")))
            ui["count"].config(text=f"{len(its)} shown")
            ui["keys"] = {i["key"] for i in items()}

        def cur():
            s_ = ui["tv"].selection()
            its_ = items()
            it_ = next((i for i in its_ if s_ and i["key"] == s_[0]), None)
            if s_ and it_ is None:
                # 2026-12-08 (F1 d: a rerun rewrote the list while the panel was open; "in 3D" then said "select an
                # item first"): the list on screen is older than its file - reload it and say so
                fill()
                messagebox.showinfo(S.sid, "The list was rebuilt by a newer run and has been reloaded; select the "
                                           "item again.", parent=self.root)
            return it_

        def watch():
            """Reload the list when its items change on disk (a rerun while the panel is open)."""
            try:
                if not ui["tv"].winfo_exists():
                    return
                if {i["key"] for i in items()} != ui.get("keys"):
                    fill()
                    self.status.config(text=f"{S.sid}: the list was rebuilt by a newer run and reloaded.")
            except Exception:  # noqa: BLE001
                pass
            ui["tv"].after(5000, watch)

        def select(_e=None):
            self.sel = cur()
            self.redraw()
            if self.sel:
                self.status.config(text=f"{self.sel['label']}  ·  suggested: {names.get(self.sel['sugg'], self.sel['sugg'])}"
                                        f"  ·  " + "  ·  ".join(self.sel.get("details", [])[:3]))

        def step(d):
            ch = ui["tv"].get_children()
            if not ch:
                return
            s_ = ui["tv"].selection()
            i = (ch.index(s_[0]) + d) if s_ and s_[0] in ch else 0
            i = max(0, min(len(ch) - 1, i))
            ui["tv"].selection_set(ch[i])
            ui["tv"].see(ch[i])

        def mark(m):
            if self.hdr.mode == "reference":
                return
            it = cur()
            if not it:
                messagebox.showinfo(S.sid, "Select an item in the list first.", parent=self.root)
                return
            S.set_mark(it, m)
            k = it["key"]
            fill()
            ch = ui["tv"].get_children()
            if k in ch:
                ui["tv"].selection_set(k)
                step(1 if m else 0)
            self.refresh()

        def agree_all():
            marks = S.get_marks()
            its = [i for i in visible() if not S.mark_of(i, marks) and i["sugg"] in names]
            if not its or not messagebox.askyesno(S.sid, f"Mark {len(its)} items shown with their suggestion? You "
                                                          "can change any of them afterwards.", parent=self.root):
                return
            for i in its:
                S.set_mark(i, i["sugg"])
            fill()
            self.refresh()

        def ai_all():
            marks, aim = S.get_marks(), S.get_ai_marks()
            its = [i for i in items() if i.get("doubt", True) and not S.mark_of(i, marks) and i["sugg"] in names]
            if not its or not messagebox.askyesno(S.sid, f"The AI agent marks {len(its)} item(s) you have not marked "
                                                          "with their suggestion - provisional (purple): your own mark "
                                                          "replaces them. Go?", parent=self.root):
                return
            now = time.strftime("%Y-%m-%d %H:%M")
            for i in its:
                aim[i["key"]] = {"mark": i["sugg"], "why": i["why"][:300], "date": now, "by": "AI (provisional)"}
            S.set_ai_marks(aim)
            fill()
            self.refresh()

        def review_qgis():
            try:
                rl.sync(S, items(), log=self.console.write)
                it = cur()
                rl.request_qgis(S, self.cfg, it["key"] if it else None)
                self.status.config(text="QGIS opens the list: right-click an item to decide, then 'Take in my QGIS "
                                        "decisions'.")
            except Exception as e:  # noqa: BLE001
                messagebox.showerror("QGIS", f"Could not send the list to QGIS: {e}", parent=self.root)

        def take_in():
            try:
                r_ = rl.sync(S, items(), log=self.console.write)
                messagebox.showinfo(S.sid, f"From QGIS: {len(r_['applied'])} decision(s) taken in; "
                                           f"{r_['undecided']} of {r_['items']} still undecided.", parent=self.root)
            except Exception as e:  # noqa: BLE001
                messagebox.showerror("QGIS", f"Could not read the QGIS list: {e}", parent=self.root)
            fill()
            self.refresh()

        top = ttk.Frame(f)
        top.pack(fill="x")
        ttk.Label(top, text="Show:").pack(side="left")
        ui["filter"] = ttk.Combobox(top, state="readonly", width=24, values=["To decide, not marked", "Marked by you",
                                                                             "AI marks (provisional)", "All"])
        ui["filter"].set("All")
        ui["filter"].pack(side="left", padx=4)
        ui["filter"].bind("<<ComboboxSelected>>", lambda e: fill())
        ui["count"] = ttk.Label(top, text="")
        ui["count"].pack(side="left", padx=6)
        rl.order_box(f, lambda: S, fill).pack(anchor="w", pady=(2, 0))
        tv = ttk.Treeview(f, columns=("pos", "num", "why", "sugg", "mark"), show="headings", height=9,
                          selectmode="browse")
        for c, w, t in (("pos", 36, "#"), ("num", 90, "Item"), ("why", 300, "Why listed"), ("sugg", 100, "Suggested"),
                        ("mark", 110, "Yours")):
            tv.heading(c, text=t)
            tv.column(c, width=w, anchor="w")
        tv.pack(fill="x", pady=4)
        tv.bind("<<TreeviewSelect>>", select)
        ui["tv"] = tv
        mb = ttk.Frame(f)
        mb.pack(fill="x")
        for i, (m, t) in enumerate(S.marks):
            b = pc.kbutton(mb, t, pc.MARK_KIND.get(m, "change"), lambda m_=m: mark(m_))
            b.grid(row=i // 3, column=i % 3, sticky="we", padx=2, pady=2)
            self.hdr.lock(b)
        nb = ttk.Frame(f)
        nb.pack(fill="x", pady=(4, 2))
        for t, k, cmd in (("◄ Previous", "move", lambda: step(-1)), ("Next ►", "move", lambda: step(1)),
                          ("Clear my mark", "move", lambda: mark(None))):
            b = pc.kbutton(nb, t, k, cmd)
            b.pack(side="left", padx=2)
        import viewer_actions as va
        vw = views if isinstance(views, dict) else {}

        def at_qgis(it):                       # the review layer, opened at this item (right-click decides there)
            rl.sync(S, items(), log=self.console.write)
            rl.request_qgis(S, self.cfg, it["key"])
            return True, ""
        d3 = vw.get("d3")
        qtm = vw.get("qtm")
        va.item_row(f, self.cfg, cur, at_qgis,
                    (lambda it: self.viewers.run("d3", d3, it)) if d3 and not va.is_na(d3) else None,
                    (lambda it: self.viewers.run("qtm", qtm, it)) if qtm and not va.is_na(qtm) else None,
                    status=lambda m: self.status.config(text=m)).pack(fill="x", pady=(2, 0))
        rf = ttk.Frame(f)
        rf.pack(fill="x", pady=(2, 0))
        self.button(rf, "Review in QGIS (right-click = decide)", "qgis", review_qgis, side="left")
        self.button(rf, "Take in my QGIS decisions", "qgis", take_in, side="left")
        def agree_ai():
            """Standard §4: the AI agent's provisional marks become yours (purple -> green)."""
            marks, aim = S.get_marks(), S.get_ai_marks()
            its = [i for i in items() if not S.mark_of(i, marks) and i["key"] in aim]
            if not its or not messagebox.askyesno(S.sid, f"Make the AI agent's {len(its)} provisional mark(s) yours?",
                                                  parent=self.root):
                return
            for i in its:
                S.set_mark(i, aim[i["key"]]["mark"])
            fill()
            self.refresh()
        bm = pc.kmenu(rf, "Mark all shown", "bulk", [
            ("Agree with the AI: its provisional marks become yours...", agree_ai),
            ("AI: mark every item you have not marked, with its suggestion (provisional)...", ai_all),
            ("Agree with the suggestion for every item shown (not marked yet)...", agree_all)])
        bm.pack(side="left", padx=2)
        self.hdr.lock(bm)
        # keys 1-9 = the choices, Left / Right = previous / next (standard §4); only while the list has the focus
        for i_, (m_, _t) in enumerate(S.marks[:9]):
            tv.bind(str(i_ + 1), lambda e, m__=m_: mark(m__))
        tv.bind("<Left>", lambda e: step(-1))
        tv.bind("<Right>", lambda e: step(1))
        ttk.Label(f, text="Keys (click the list first): " + "  ".join(f"{i_ + 1} = {t_}" for i_, (_m, t_) in
                                                                     enumerate(S.marks[:9])) + "  ·  ◄ ► = previous / next",
                  foreground="#666", wraplength=640).pack(anchor="w")
        fill()
        tv.after(5000, watch)

    # ------------------------------------------------------------ approve (always the operator's)
    def approve_facts(self, upto):
        """The recorded facts the Approve state is a function of (rules R-S2 to R-S4, approval_state.py): the events
        (approval.json, approval_pending.json by their times), the state of every block before `upto`, the stale
        reason (a newer event or dataset of the step), the reference view. Nothing is decided here."""
        ap_ = os.path.join(self.D.folder, "approval.json")
        pend_p = os.path.join(self.D.folder, "approval_pending.json")
        a = _read(ap_)
        t = lambda p: os.path.getmtime(p) if os.path.exists(p) else None          # noqa: E731
        if self.blocks is None:         # headless, or the panel's first drawing (before P.blocks is linked): the
            stale = ""                  # recorded facts - BS1 (2026-12-20): the stale reason from the record too, so
            if a and not a.get("imported"):     # the first drawing and the status script give the same state
                try:
                    import controller
                    stale = controller.approval_stale(controller.status(self.cfg), self.D.sid, ap_)
                except Exception:  # noqa: BLE001
                    stale = ""
            return dict(approved_at=t(ap_) if a else None, approved_imported=bool((a or {}).get("imported")),
                        pending_at=t(pend_p), left=[], stale_why=stale, reference=False)
        stale = self.blocks.approval_stale() if a and not a.get("imported") else ""   # may switch to work mode
        left = []
        for b_ in self.blocks.defs:
            if b_["id"] == upto:
                break
            st_ = self.blocks.states.get(b_["id"])
            if st_ != "done":
                r_ = self.blocks.rows[b_["id"]]
                left.append((b_["id"], st_, bool(b_.get("ai", True) and r_["ai"].get() and not r_["me"].get())))
        h = self.blocks.header
        return dict(approved_at=t(ap_) if a else None, approved_imported=bool((a or {}).get("imported")),
                    pending_at=t(pend_p), left=left, stale_why=stale,
                    reference=bool(h is not None and getattr(h, "mode", "") == "reference"))

    def approve_check(self, e, upto):  # noqa: D401
        from cowork_ui import approval_state as _as       # R-S4: the state is ONE function of the events
        a = _read(os.path.join(self.D.folder, "approval.json"))
        pend_p = os.path.join(self.D.folder, "approval_pending.json")
        pend = _read(pend_p)
        _st = _as.approve_state(**self.approve_facts(upto))
        if _st["state"].startswith("approved ahead"):   # approved by you ahead (2026-12-09); newer than any older approval
            if _st["write"]:
                from cowork_ui import panel_common as pc
                a = pc.write_approval(self.D.folder, pend.get("settings") or {}, {"values": pend.get("recommended")
                                                                                   or {}},
                                      **(pend.get("extra") or {}), approved_on=pend.get("date"),
                                      finished_by_ai=pend.get("blocks"))
                try:
                    os.replace(pend_p, pend_p.replace(".json", "_done.json"))
                except OSError:
                    pass
                if getattr(self, "_approve_after", None):
                    try:
                        self._approve_after(a)
                    except Exception:  # noqa: BLE001
                        pass
                return "done", f"Approved {pend.get('date', '')[5:]} by you; counted when the AI agent finished " \
                               f"{', '.join(pend.get('blocks', []))}"
            return "todo", f"{_st['text'].replace('Approved by you', 'Approved by you ' + pend.get('date', '')[5:], 1)}"
        if _st["state"] == "approved":
            return "done", f"Approved {a.get('date', '')[5:]} by you"
        if _st["state"] == "approval stale":
            return "todo", f"Approved {a.get('date', '')[5:]}, but " + _st["text"].replace("Approve again: ", "", 1)
        if _st["state"] == "reference":
            return "done", f"Approved {(a or {}).get('date', '')[5:]} by you"
        if a and a.get("imported"):
            return "todo", (f"Imported approval ({a.get('date', '')[:10]}, from the earlier workflow): approve again "
                            "on this panel when the blocks above are green.")
        return "todo", f"Opens when every block before {upto} is done. Always yours."

    def approve_body(self, f, upto, settings=None, rec=None, extra=None, after=None, text=None):
        from tkinter import messagebox
        from cowork_ui import panel_common as pc
        self._approve_after = after

        def can():                                # R-S4: the button is on when the state function says so
            from cowork_ui import approval_state as _as
            _st = _as.approve_state(**self.approve_facts(upto))
            return _st["on"], _st["text"]

        def approve():
            from cowork_ui import approval_state as _as       # R-S4: the same function as the button and the line
            _st = _as.approve_state(**self.approve_facts(upto))
            ok, why = _st["on"], _st["text"]
            ids_ = [b for b, _s, _a in self.approve_facts(upto)["left"]]
            ai_left = [b for b in self.blocks.defs if b["id"] in ids_]
            if not ok:
                messagebox.showwarning("Approve", why, parent=self.root)
                return
            if _st["state"] == "approve ahead":
                names = ", ".join(f"{b['id']}) {b['title']}" for b in ai_left)
                if not messagebox.askyesno("Approve", f"Approve {self.D.sid} now?\n\nLeft to the AI agent: {names}."
                                           "\n\nThe approval counts once it has finished them (the block turns "
                                           "green by itself); until then the next steps wait.", parent=self.root):
                    return
                for b in ai_left:                     # make sure each one is asked
                    if not [q for q in self.blocks.wf.block_requests(self.cfg, self.D.sid, b["id"])
                            if q["status"] in ("queued", "working")]:
                        self.blocks.wf.request_agent(self.cfg, self.D.sid,
                                              f"Block {b['id']}) {b['title']}: " + b.get("ai_action", "do this block"),
                                              "this block only", "The operator approved the step on condition that "
                                              "this block is finished.", block=b["id"])
                r = rec or {"values": {}}
                json.dump({"date": time.strftime("%Y-%m-%d %H:%M"), "by": "operator",
                           "blocks": [b["id"] for b in ai_left],
                           "settings": (settings() if callable(settings) else settings) or {},
                           "recommended": r["values"], "extra": (extra() if callable(extra) else extra) or {}},
                          open(os.path.join(self.D.folder, "approval_pending.json"), "w", encoding="utf-8"),
                          indent=1, ensure_ascii=False)
                self.refresh()
                messagebox.showinfo("Approve", f"{self.D.sid}: approved by you; it counts once the AI agent has "
                                               "finished " + ", ".join(b["id"] for b in ai_left) + ".",
                                    parent=self.root)
                return
            if not messagebox.askyesno("Approve", f"Approve {self.D.sid}? The steps after it build on it; a later "
                                                   "change marks them 'needs redo'.", parent=self.root):
                return
            r = rec or {"values": {}}
            a = pc.write_approval(self.D.folder, (settings() if callable(settings) else settings) or {}, r,
                                  **((extra() if callable(extra) else extra) or {}))
            if after:
                after(a)
            try:                                  # SP5a: every approved step gets its QGIS package
                make_package(self.D, self.cfg_path)
            except Exception:  # noqa: BLE001
                pass
            self.refresh()
            self.hdr.apply()
            messagebox.showinfo("Approved", f"{self.D.sid} approved. Its QGIS package ({self.D.sid}.qgz) is being "
                                            "made; the overview's 'Step packages (QGIS)' lists it.", parent=self.root)
        self.note(f, text or "Your decision that this step is good enough to build on. It records the result and "
                             "whether it follows the recommendation.")
        pc.approve_button(f, f"Approve {self.D.sid}", approve, can=can).pack(anchor="w", pady=4)


def make_package(D, cfg_path, wf_def=None):
    """KIT step package (rows KIT_step_package_rows.md SP5): <step id>.gpkg + .qgz and the index page, in the
    background (never holds up the panel or the approval)."""
    import subprocess
    env = dict(os.environ)
    try:
        from cowork_ui import workflow as _wf
        mod = type(wf_def or _wf.DEF).__module__.split(".")[-1]
        if mod not in ("workflow", "__main__"):
            env["COWORK_WORKFLOW"] = mod
    except Exception:  # noqa: BLE001
        pass
    sp_ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "viewers", "step_package.py")
    log = os.path.join(D.folder, f"{D.sid}_package.log")
    ctl = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "status", "controller.py")
    env["COWORK_NO_AFTER_RUN"] = "1"
    return subprocess.Popen([sys.executable, ctl, "--config", os.path.abspath(cfg_path), "run", "--by", "operator",
                             "--", sp_, "--config", os.path.abspath(cfg_path), "--step", D.sid],   # SP6: lineage
                            env=env, stdout=open(log, "w", encoding="utf-8"), stderr=subprocess.STDOUT,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def approve_block(P, bid, upto, **kw):
    return dict(id=bid, title=f"Approve {P.D.sid}", check=lambda e: P.approve_check(e, bid),
                body=lambda f: P.approve_body(f, bid, **kw), default=(True, False), ai=False, me=False,
                views="n/a: the approval (the blocks above show the result)",
                why="Your decision that this step is good enough to build on.",
                gives="The next steps use it; a later change marks them 'needs redo'.")


def panel(cfg_path, D, mode=None):
    import tkinter as tk
    from tkinter import ttk
    import matplotlib
    matplotlib.use("TkAgg")
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
    from matplotlib.figure import Figure
    from cowork_ui import panel_common as pc
    from cowork_ui import workflow as wf

    cfg = D.cfg
    os.makedirs(D.folder, exist_ok=True)
    root = tk.Tk()
    root.geometry(D.size)
    hdr = pc.StepHeader(root, cfg, cfg_path, D.sid, mode or wf.step_mode(cfg, D.sid), D.title)
    left = ttk.Frame(root)
    left.pack(side="left", fill="both", expand=True)
    fig = Figure(figsize=(9.5, 8.5))
    ax = fig.add_subplot(1, 1, 1)
    canvas = FigureCanvasTkAgg(fig, master=left)
    NavigationToolbar2Tk(canvas, left).update()
    canvas.get_tk_widget().pack(fill="both", expand=True)
    rightcol = ttk.Frame(root)
    rightcol.pack(side="right", fill="y")
    dock = ttk.Frame(rightcol, padding=(8, 2, 8, 6))
    dock.pack(side="bottom", fill="x")
    status = ttk.Label(dock, text="", wraplength=680, justify="left")
    status.pack(anchor="w")
    console = pc.ConsoleBox(dock, height=6)
    try:                                   # the AI agent's work for this step, live (as in the DSM panels)
        console.follow_agent(cfg, D.sid)
    except Exception:  # noqa: BLE001
        pass
    console.pack(fill="x")
    side = pc.scrollable(rightcol, width=700)
    side.pack(side="top", fill="both", expand=True)
    right = side.inner
    tk.Label(right, text=D.intro, font=("Segoe UI", 10, "bold"), fg="#08519c", wraplength=660,
             justify="left").pack(anchor="w", pady=(0, 6))
    top = ttk.Frame(right)
    top.pack(fill="x")
    pc.explain_buttons(top, D.doc or D.sid, D.live)

    def _pkg():                                   # SP5b: the QGIS package any time (a working copy)
        try:
            make_package(D, cfg_path)
            status.config(text=f"{D.sid}: the QGIS package ({D.sid}.gpkg + {D.sid}.qgz) is being made in the "
                               "background; the overview's 'Step packages (QGIS)' page lists it when done.")
        except Exception as e:  # noqa: BLE001
            status.config(text=f"QGIS package not started: {e}")
    ttk.Button(top, text="QGIS package", command=_pkg).pack(side="left", padx=(8, 0))

    def redraw():
        ax.clear()
        try:
            # 2026-12-15 (§3c, rows KIT_standard_audit_rows.md P2): the open block's own picture; none open, or a block
            # without one: the step's draw (the overview)
            pic = None
            if P.blocks is not None:
                pics = {d["id"]: d.get("picture") for d in getattr(P.blocks, "defs", [])}
                if not P.blocks.rows.get(P.active_block, {}).get("open") or not callable(pics.get(P.active_block)):
                    # the block opened last that has a picture (a block the panel opened itself, e.g. the next one and
                    # the Approve block, counts too; the Approve block has none)
                    _o = [x for x in P.blocks.rows if P.blocks.rows[x]["open"] and callable(pics.get(x))]
                    if _o:
                        P.active_block = _o[-1]
                pic = pics.get(P.active_block) if P.blocks.rows.get(P.active_block, {}).get("open") else None
            if callable(pic):
                pic(ax, P)
            else:
                D.draw(ax, P)
            if P.place and not P.sel:
                ax.plot(*P.place, marker="+", color="#ffd54f", ms=18, mew=3)
                ax.plot(*P.place, marker="+", color="#000000", ms=18, mew=1)
        except Exception as e:  # noqa: BLE001 - the map never stops the panel
            ax.text(0.5, 0.5, f"map: {e}", ha="center", transform=ax.transAxes, wrap=True)
        ax.tick_params(labelsize=7)
        fig.tight_layout()
        canvas.draw_idle()

    job = pc.BackgroundJob(root, status, [], console, track=cfg)
    P = Panel(root, cfg, cfg_path, D, hdr, job, console, status, redraw)

    def on_click(ev):                     # standard §1: a click on the map chooses a place for the viewers
        if ev.inaxes is not ax or ev.xdata is None or str(canvas.toolbar.mode):   # not while zooming / panning
            return
        P.place = (float(ev.xdata), float(ev.ydata))
        P.sel = None
        redraw()
        status.config(text=f"Place chosen: {P.place[0]:.0f}, {P.place[1]:.0f} - the blocks' Show in 3D / Open in QT "
                           "Modeler go here (select an item to use the item instead).")
    canvas.mpl_connect("button_press_event", on_click)

    blocks = pc.StepBlocks(right, cfg, D.sid, D.blocks(P), width=670, strict_order=True, header=hdr,
                           viewers=P.viewers,      # each block draws its own viewers (standard §3)
                           step_sequence=bool(getattr(D, "step_sequence", False)))
    P.blocks = blocks
    blocks.job = job                                # 2026-12-08: a job started from a block shows it running (blue)
    blocks.on_rerun = redraw                        # 2026-12-08: a rerun redraws the picture

    P.chosen = False                                # KIT rows OP3: has the operator opened or pressed in a block yet?

    def on_toggle(bid, now_open, by="operator"):    # 2026-12-14: the picture follows the block the operator opened last
        if by == "panel" and P.chosen:              # OP3: the panel opening the next block keeps the operator's picture
            return
        if by == "operator":
            P.chosen = True
        if now_open:
            P.active_block = bid
        elif P.active_block == bid:
            still = [b for b in blocks.rows if blocks.rows[b]["open"]]
            P.active_block = still[-1] if still else None
        redraw()
    blocks.on_toggle = on_toggle

    def on_worked(bid):                             # OP3: Accept / Send back / a run in a block: its picture stays
        P.chosen = True
        P.active_block = bid
        redraw()
    blocks.on_worked = on_worked
    _open0 = [b for b in blocks.rows if blocks.rows[b]["open"]]     # 2026-12-15 (§3c, found operating D2): a block the
    if _open0:                                                       # panel opens by itself gets its picture too
        P.active_block = _open0[-1]
        root.after(50, redraw)
    try:
        import view_bridge as vb
        vb.set_block_source(lambda: " ".join([D.sid] + [b for b in blocks.rows if blocks.rows[b]["open"]][-1:]))
    except Exception:  # noqa: BLE001
        pass
    blocks.pack(fill="x", pady=(6, 4))
    remarks = pc.RemarksBox(right, cfg, D.sid)
    remarks.pack(fill="x", pady=(6, 0))
    hdr.lock(blocks, remarks)
    pc.watch_running(root, job, D.folder, lambda ok: (redraw(), blocks.refresh(force=True)))
    # the bottom strip (standard §1): Rebuild and return, Changes, Owed actions, Close - same place in every panel
    strip = tk.Frame(dock, bg="#f1efe8")
    strip.pack(fill="x", pady=(4, 0), before=status)
    reb = getattr(wf.DEF, "rebuild_click", None)
    rb = pc.kbutton(strip, "Rebuild and return", "run", (lambda: wf.DEF.rebuild_click(cfg, cfg_path, D.sid, root))
                    if reb else None)
    rb.pack(side="left", padx=4, pady=3)
    if not reb:
        rb.config(state="disabled")
        tk.Label(strip, text="n/a: no rebuild chain in this workflow yet", bg="#f1efe8", fg="#777",
                 font=("Segoe UI", 8)).pack(side="left", padx=4)
    pc.kbutton(strip, "Changes", "look", lambda: wf.DEF.changes_window(root, cfg, cfg_path, D.sid)).pack(
        side="left", padx=4)
    if getattr(wf.DEF, "owed_window", None):
        pc.kbutton(strip, "Owed actions", "look", lambda: wf.DEF.owed_window(root, cfg)).pack(side="left", padx=4)

    def record():                         # 2026-12-07: the cowork process record of this step (who, what, when)
        import subprocess
        subprocess.Popen([pc.console_python(), os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                             "process_record.py"),
                          "--config", cfg_path, "--step", D.sid, "--open"],
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        status.config(text="The process record opens in the browser (reports / cowork_records).")
    pc.kbutton(strip, "Process record", "look", record).pack(side="left", padx=4)
    ttk.Button(strip, text="Close", command=root.destroy).pack(side="right", padx=4)
    logs = sorted((os.path.join(D.folder, x) for x in os.listdir(D.folder) if x.endswith(".log")), key=mtime)
    if logs:
        console.show_log(logs[-1])
    root.after(100, redraw)
    root.after(1500, lambda: blocks.open_results())     # T6: a step with results opens on them
    root.mainloop()
