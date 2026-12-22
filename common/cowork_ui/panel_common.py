r"""
Shared parts of the cowork step panels: the flood study's Steps 1-7 (flood\) and the city DSM's D0-D9
(dsm\tools\). The workflow (workflow.use(...)) must be set before a panel is built.

    recommend(defaults, out_dir)          built-in rule + <out_dir>\recommendation.json {"values", "reason"}
    banner(parent, on_reset)              the yellow "Recommended" banner -> (frame, reason label)
    BackgroundJob(root, status, buttons, console)  run an engine command in the background, elapsed time,
                                          its output live in a ConsoleBox (the operator sees what runs)
    write_approval(out_dir, settings, rec, **extra)   approval.json with followed_recommendation
    ShowBox(parent, cfg, step_dir)        "Show the result": tick layers for QGIS / QT Modeler / the AI agent
    ExplainWindow(root, row, on_map, on_qgis)   a check row in full (checked / found / why / impact / action,
                                          EN + TH), with Show on the map / in QGIS for the affected area
    tree_tips(tree, text_of)              hover a row -> its full text;  scrollable(parent) a scrolling side
    StepHeader(root, cfg, cfg_path, sid, mode, title)   the band at the top: D0-D9 position, work / reference
                                          mode (lock() widgets that change the step), ← Overview, Previous step,
                                          Report, Redo this step, the AI agent's state
    RemarksBox(parent, cfg, sid)          the step's remarks: Done / Not now / Let the AI agent do it
    StepBlocks(parent, cfg, sid, blocks)  the step as blocks a, b, c...: colour per state, I do it / AI may do
                                          it ticks, tools when opened, Ask the AI agent / Accept / Send back
    explain_buttons(parent, step, live)   "What is this step?": docs\steps\<step>.md (and _th.md) as a page,
                                          with live() markdown (this site's current results) added at the end

Every panel follows the pipeline's rules (flood\CLAUDE.md, "Roles"): it opens with the recommendation
applied and its reason in the banner, the operator approves or changes it, "Reset settings to
recommendation" restores it, and whether the recommendation was followed is recorded.
"""
import json
import os
import subprocess
import sys
import time
import tkinter as tk
from tkinter import messagebox, ttk

from . import workflow as wf
from . import rules_engine as _engine

YELLOW = "#fff4c2"
HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.dirname(HERE) not in sys.path:          # flood\ (report_html)
    sys.path.insert(0, os.path.dirname(HERE))



def _attention():
    """attention.py, whether this module was imported as cowork_ui.<name> or on its own (older panels)."""
    try:
        from cowork_ui import attention
    except ImportError:
        import attention
    return attention

def _vb():
    """The QGIS / QT Modeler bridge (the city DSM's view_bridge; only panels that show layers need it)."""
    import view_bridge
    return view_bridge


def explainer_path(step, lang="en"):
    return os.path.join(wf.DEF.docs_dir, f"{step}{'_th' if lang == 'th' else ''}.md")


def open_explainer(step, lang="en", live=None):
    """Write the step's explanation (+ this site's current results) as one HTML page and open it."""
    import html as html_
    import tempfile
    import report_html
    p = explainer_path(step, lang)
    if not os.path.exists(p):
        messagebox.showinfo("Explanation", f"No explanation written yet: {p}")
        return
    text = open(p, encoding="utf-8").read()
    if live:
        try:
            extra = live(lang)
        except Exception as e:  # noqa: BLE001 - the explanation must open even if the results cannot be read
            extra = f"\n\n(Current results could not be read: {e})"
        if extra:
            text += "\n\n" + extra
    title = next((s[2:] for s in text.splitlines() if s.startswith("# ")), step)
    body = report_html.convert(text, os.path.dirname(p))
    out = os.path.join(tempfile.gettempdir(), f"cowork_explain_{step}{'_th' if lang == 'th' else ''}.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(f"<!doctype html><html lang='{lang}'><head><meta charset='utf-8'><title>{html_.escape(title)}</title>"
                f"<style>{report_html.CSS}</style></head><body>{body}</body></html>")
    os.startfile(out)


def explain_buttons(parent, step, live=None):
    """'What is this step?' (English) and the Thai version if it exists; live(lang) -> markdown to append."""
    f = ttk.Frame(parent)
    f.pack(fill="x", pady=(0, 6))
    ttk.Button(f, text="What is this step? (explanation)",
               command=lambda: open_explainer(step, "en", live)).pack(side="left")
    if os.path.exists(explainer_path(step, "th")):
        ttk.Button(f, text="อธิบายขั้นตอนนี้ (ภาษาไทย)",
                   command=lambda: open_explainer(step, "th", live)).pack(side="left", padx=6)
    return f


def recommend(defaults, out_dir):
    """defaults: {"values": {...}, "reason": "..."}; recommendation.json in out_dir overrides it."""
    rec = {"values": dict(defaults.get("values", {})), "reason": defaults.get("reason", "")}
    p = os.path.join(out_dir, "recommendation.json")
    if os.path.exists(p):
        r = json.load(open(p, encoding="utf-8"))
        rec["values"].update(r.get("values", {}))
        rec["reason"] = r.get("reason", rec["reason"])
        if r.get("reason_th"):
            rec["reason_th"] = r["reason_th"]
        rec["from_agent"] = True
    return rec


def banner(parent, on_reset=None, width=620):
    f = tk.Frame(parent, bg=YELLOW, bd=1, relief="solid")
    f.pack(fill="x", pady=(0, 6))
    tk.Label(f, text="Recommended", bg=YELLOW, font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=6)
    lbl = tk.Label(f, text="", bg=YELLOW, wraplength=width, justify="left")
    lbl.pack(anchor="w", padx=6)
    if on_reset:
        tk.Button(f, text="Reset settings to recommendation", command=on_reset).pack(anchor="e", padx=6, pady=4)
    return f, lbl


def banner_text(frame, lbl, rec, short=None):
    """Show the recommendation's reason, with an English / Thai switch when it has a Thai text (Thai is
    given for the recommendations only; the panels stay in English). short: show only the first `short`
    characters, with a 'more' / 'less' button for the rest."""
    st = {"th": False, "full": short is None}

    def text():
        t = rec.get("reason_th") if st["th"] and rec.get("reason_th") else rec.get("reason", "")
        if st["full"] or len(t) <= (short or 0):
            return t
        cut = t[:short]
        return cut[:cut.rfind(" ")] + " ..."
    lbl.config(text=text())
    row = tk.Frame(frame, bg=YELLOW)
    row.pack(anchor="e", padx=6, pady=(0, 4))
    if short is not None and max(len(rec.get("reason", "")), len(rec.get("reason_th", ""))) > short:
        mb = tk.Button(row, text="more", bg=YELLOW)

        def more():
            st["full"] = not st["full"]
            lbl.config(text=text())
            mb.config(text="less" if st["full"] else "more")
        mb.config(command=more)
        mb.pack(side="left", padx=2)
    if not rec.get("reason_th"):
        return
    b = tk.Button(row, text="ภาษาไทย", bg=YELLOW)

    def flip():
        st["th"] = not st["th"]
        lbl.config(text=text())
        b.config(text="English" if st["th"] else "ภาษาไทย")
    b.config(command=flip)
    b.pack(side="left", padx=2)


def norm(values):
    """Comparable form of a settings dict (numbers as rounded floats)."""
    out = {}
    for k, v in sorted(values.items()):
        try:
            out[k] = round(float(v), 4)
        except (TypeError, ValueError):
            out[k] = v
    return out


def write_approval(out_dir, settings, rec, **extra):
    a = {"settings": settings, "recommended": rec["values"],
         "followed_recommendation": norm(settings) == norm(rec["values"]),
         "changed_from_recommendation": sorted(k for k in rec["values"]
                                               if norm({k: settings.get(k)}) != norm({k: rec["values"][k]})),
         **extra, "approved_by": "operator", "date": time.strftime("%Y-%m-%d %H:%M")}
    with open(os.path.join(out_dir, "approval.json"), "w", encoding="utf-8") as f:
        json.dump(a, f, indent=1, ensure_ascii=False)
    return a


SECTIONS = [("checked", "What was checked", "ตรวจอะไร"), ("found", "What was found", "พบอะไร"),
            ("why", "Why this status", "ทำไมจึงได้สถานะนี้"), ("impact", "What it means for the next steps",
                                                             "มีผลต่อขั้นตอนถัดไปอย่างไร"),
            ("action", "Accept, or what fixes it", "ยอมรับได้หรือไม่ และแก้อย่างไร")]
STATUS_BG = {"OK": "#e5f5e0", "WARN": "#fff4c2", "MISSING": "#fcbba1", "INFO": "#eef3fb"}
# the sequence row (Cowork Panel Standard §6c, rows F4 section 13 Q7): the presses of a step in order
SEQ_COL = {"row": "#f6f0fb", "border": "#d9c3ea", "title": "#4a148c", "arrow": "#777777", "now": "#fff4c2",
           "frame": "#111111", "todo": "#111111", "done": "#888888", "skipped": "#888888", "waiting": "#eeeeee"}
CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩"


def sequence_row(parent, seq, title="Steps, in this order:", per_line=None):
    """The sequence row: seq = {items: [labels], cur: index of the current press (len(items) = all done), skipped:
    [indexes]}. The current one yellow with a black frame, the ones before ticked, a skipped one grey with a dash."""
    import tkinter as tk
    C = SEQ_COL
    cur, items, skipped = seq["cur"], seq["items"], set(seq.get("skipped_i") or [])
    row = tk.Frame(parent, bg=C["row"], highlightthickness=1, highlightbackground=C["border"])
    row.pack(fill="x", pady=(0, 4))
    tk.Label(row, text=title, bg=C["row"], fg=C["title"], font=("Segoe UI", 8, "bold"), anchor="w"
             ).pack(fill="x", padx=6, pady=(2, 0))
    line = tk.Frame(row, bg=C["row"])
    line.pack(side="top" if per_line else "left", anchor="w", fill="x", padx=4, pady=(0, 3))
    for i, t in enumerate(items):
        if per_line and i and i % per_line == 0:      # a long step wraps onto the next line (2026-12-12)
            line = tk.Frame(row, bg=C["row"])
            line.pack(side="top", anchor="w", fill="x", padx=4, pady=(0, 3))
        elif i:
            tk.Label(line, text="→", bg=C["row"], fg=C["arrow"], padx=0).pack(side="left")
        sk, done_, now_ = i in skipped and i < cur, i < cur and i not in skipped, i == cur
        mark = "✓ " if done_ else ("– " if sk else CIRCLED[i] + " ")
        tk.Label(line, text=mark + t + (" (skipped)" if sk else ""), padx=3, pady=1,
                 bg=C["now"] if now_ else C["row"], fg=C["done"] if (done_ or sk) else C["todo"],
                 font=("Segoe UI", 9, "bold" if now_ else "normal"),
                 highlightthickness=2 if now_ else 0, highlightbackground=C["frame"]).pack(side="left", padx=1)
    return row
STATUS_TH = {"OK": "ผ่าน", "WARN": "คำเตือน", "MISSING": "ขาด", "INFO": "ข้อมูล"}


class ExplainWindow(tk.Toplevel):
    """A check row in full: what was checked, what was found (measured), why this status, what it means
    for the next steps, and whether to accept it. on_map(layer_id) / on_qgis(layer_id) show the affected
    area, when the row names one."""

    def __init__(self, root, row, on_map=None, on_qgis=None, lang="en"):
        super().__init__(root)
        self.row, self.lang, self.on_map, self.on_qgis = row, lang, on_map, on_qgis
        self.title(f"{row['status']}: {row['item']}")
        self.geometry("760x620")
        self.head = tk.Label(self, font=("Segoe UI", 11, "bold"), bg=STATUS_BG.get(row["status"], "#fff"),
                             anchor="w", justify="left", wraplength=720, padx=8, pady=6)
        self.head.pack(fill="x")
        fr = ttk.Frame(self)
        fr.pack(fill="both", expand=True, padx=8, pady=6)
        self.text = tk.Text(fr, wrap="word", font=("Segoe UI", 10), padx=6, pady=6, relief="flat")
        sb = ttk.Scrollbar(fr, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=sb.set)
        self.text.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.text.tag_configure("h", font=("Segoe UI", 10, "bold"), foreground="#08519c", spacing1=8)
        bf = ttk.Frame(self, padding=6)
        bf.pack(fill="x")
        self.lang_btn = ttk.Button(bf, command=self.toggle)
        self.lang_btn.pack(side="left")
        layer = (row.get("explain") or {}).get("layer")
        if layer and on_map:
            ttk.Button(bf, text="Show on the map", command=lambda: on_map(layer)).pack(side="left", padx=6)
        if layer and on_qgis:
            ttk.Button(bf, text="Show in QGIS", command=lambda: on_qgis(layer)).pack(side="left")
        ttk.Button(bf, text="Close", command=self.destroy).pack(side="right")
        self.fill()

    def toggle(self):
        self.lang = "th" if self.lang == "en" else "en"
        self.fill()

    def fill(self):
        r, th = self.row, self.lang == "th"
        ex = r.get("explain") or {}
        self.head.config(text=f"{STATUS_TH.get(r['status'], r['status']) if th else r['status']}: {r['item']}"
                              f"   ({'ขั้นตอน' if th else 'step'} {r['step']})")
        self.lang_btn.config(text="English" if th else "ภาษาไทย")
        t = self.text
        t.configure(state="normal")
        t.delete("1.0", "end")
        got = False
        for key, en, thai in SECTIONS:
            part = ex.get(key)
            if part:
                t.insert("end", (thai if th else en) + "\n", "h")
                t.insert("end", (part.get("th" if th else "en") or part.get("en", "")) + "\n")
                t.insert("end", "\n")
                got = True
        if not got:                       # rows without a written explanation: the detail and the fix
            t.insert("end", ("รายละเอียด" if th else "Detail") + "\n", "h")
            t.insert("end", (r.get("detail") or "-") + "\n\n")
            if r.get("fix"):
                t.insert("end", ("วิธีแก้" if th else "Fix") + "\n", "h")
                t.insert("end", r["fix"] + "\n")
        t.configure(state="disabled")


def tree_tips(tree, text_of):
    """Hovering over a Treeview row shows text_of(iid) (the full detail) in a small tooltip."""
    tip = {"w": None, "iid": None}

    def hide(_e=None):
        if tip["w"] is not None:
            tip["w"].destroy()
        tip["w"], tip["iid"] = None, None

    def move(e):
        iid = tree.identify_row(e.y)
        if iid == tip["iid"]:
            return
        hide()
        if not iid:
            return
        txt = text_of(iid)
        if not txt:
            return
        w = tk.Toplevel(tree)
        w.wm_overrideredirect(True)
        w.wm_geometry(f"+{e.x_root + 16}+{e.y_root + 12}")
        tk.Label(w, text=txt, bg="#ffffe0", relief="solid", bd=1, wraplength=560, justify="left",
                 font=("Segoe UI", 9), padx=6, pady=4).pack()
        tip["w"], tip["iid"] = w, iid

    tree.bind("<Motion>", move)
    tree.bind("<Leave>", hide)


def scrollable(parent, width=700):
    """A vertically scrolling frame (for a panel's right side); returns the inner frame to pack into."""
    outer = ttk.Frame(parent)
    cv = tk.Canvas(outer, width=width, highlightthickness=0)
    sb = ttk.Scrollbar(outer, orient="vertical", command=cv.yview)
    inner = ttk.Frame(cv, padding=8)
    inner.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
    win = cv.create_window((0, 0), window=inner, anchor="nw")
    cv.bind("<Configure>", lambda e: cv.itemconfigure(win, width=e.width))
    cv.configure(yscrollcommand=sb.set)
    cv.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")

    def wheel(e):
        # scroll the side panel unless the pointer is over a widget that scrolls itself
        w = e.widget
        if isinstance(w, (tk.Text, ttk.Treeview)) or str(w).endswith("listbox"):
            return
        cv.yview_scroll(int(-e.delta / 120), "units")
    inner.bind_all("<MouseWheel>", wheel, add="+")
    outer.inner = inner
    return outer


GREY = "#d9d9d9"


CONNECT_MESSAGE = ("Turn the AI agent watcher on (section 8 of the latest session handover) and do the queued "
                   "requests of the panels.")


def connect_window(parent, cfg):
    """Rows KIT activation 11.1 C1 (operator, 2026-12-15: "there should be a way in the panel to make the connection if
    it is not connected"). The AI agent is a Claude session the operator opens, so the panel cannot connect by
    itself: it says what 'not connected' means, how many requests wait, and copies the message to paste in Claude."""
    w = tk.Toplevel(parent)
    w.title("Connect the AI agent")
    w.transient(parent.winfo_toplevel())
    try:
        n = sum(1 for r in wf.agent_requests(cfg) if r.get("status") == "queued")
    except Exception:  # noqa: BLE001
        n = 0
    txt = ("The AI agent is a Claude session on this PC. 'Not connected' means no session is watching the panels now.\n\n"
           "Nothing is lost and no button depends on it: what you ask the AI agent waits in its queue "
           f"({n} request{'s' if n != 1 else ''} waiting now) and starts when it connects. You can always do a block "
           "yourself ('I do it').\n\n"
           "To connect: open the Claude app on this folder (or the session you were working in), paste the message "
           "below and send it. The header turns green ('AI agent connected') within a minute.")
    tk.Label(w, text=txt, wraplength=520, justify="left", anchor="w").pack(fill="x", padx=12, pady=(12, 6))
    msg = tk.Text(w, height=3, width=70, wrap="word", font=("Segoe UI", 9))
    msg.insert("1.0", CONNECT_MESSAGE)
    msg.config(state="disabled")
    msg.pack(padx=12, pady=4)
    row = tk.Frame(w)
    row.pack(pady=(4, 12))
    done = tk.Label(w, text="", fg="#1a7f37")

    def copy():
        w.clipboard_clear()
        w.clipboard_append(CONNECT_MESSAGE)
        done.config(text="Copied: paste it in Claude (Ctrl+V) and send.")
        done.pack(pady=(0, 8))
    kbutton(row, "Copy the message", "move", copy).pack(side="left", padx=4)
    ttk.Button(row, text="Close", command=w.destroy).pack(side="left", padx=4)
    return w


def _has_list(w):
    """Does this frame hold an item list (a review block's Treeview)?"""
    try:
        for c in w.winfo_children():
            if isinstance(c, ttk.Treeview) or _has_list(c):
                return True
    except tk.TclError:
        pass
    return False


def _has_inputs(w):
    """W12 (2026-12-21): does this frame hold an edit box (Entry, Text, Spinbox, Combobox)? Then the block is tall and
    its Accept, drawn at the top, goes out of sight: it is drawn again at the foot."""
    try:
        for c in w.winfo_children():
            if isinstance(c, (tk.Entry, ttk.Entry, tk.Text, tk.Spinbox, ttk.Spinbox, ttk.Combobox)) or _has_inputs(c):
                return True
    except tk.TclError:
        pass
    return False


def code_sync_bar(root, kind, before=None):
    """CS5 (rows KIT_code_sync): an orange line, hidden while this window runs the code on disk; when a file it loaded
    changed: "This window runs older code than the files (<file>): Reopen", with a Reopen button that starts the same
    program with the same arguments and closes this one. Registers the window (CS2) once its imports are done."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import code_sync
    bar = tk.Frame(root, bg="#fd8d3c")
    lbl = tk.Label(bar, bg="#fd8d3c", fg="#3d1f00", font=("Segoe UI", 10, "bold"), anchor="w", padx=10, pady=3)
    lbl.pack(side="left", fill="x", expand=True)
    start = {"cwd": os.getcwd(), "argv": list(sys.argv), "shown": False}

    def reopen():
        try:
            subprocess.Popen([sys.executable] + start["argv"], cwd=start["cwd"],
                             creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
        finally:
            code_sync.unregister()
            root.winfo_toplevel().destroy()
    tk.Button(bar, text="Reopen", command=reopen, bg="#ffffff", relief="raised", padx=8).pack(side="right", padx=6, pady=2)

    def tick():
        try:
            ch = code_sync.changed()
            if ch and not start["shown"]:
                lbl.config(text=f"This window runs older code than the files ({ch} changed): press Reopen "
                                "before you trust what it shows")
                bar.pack(fill="x", side="top", before=before) if before is not None else bar.pack(fill="x", side="top")
                start["shown"] = True
        except Exception:  # noqa: BLE001
            pass
        root.after(5000, tick)
    root.after(1500, lambda: (code_sync.register(kind), root.after(5000, tick)))
    root.winfo_toplevel().bind("<Destroy>", lambda e: code_sync.unregister() if e.widget is root.winfo_toplevel()
                               else None, add="+")
    return bar


class StepHeader(tk.Frame):
    """The slim band at the top of every step panel: where the step sits in D0-D9, its mode, the AI agent's
    state, and the navigation (← Overview, Previous step (reference), Report, Redo this step).

    mode 'work': everything enabled.  mode 'reference' (an approved step, opened to look back): grey band,
    the widgets registered with lock() are disabled; 'Redo this step' switches to work after a warning."""

    def __init__(self, root, cfg, cfg_path, sid, mode, title):
        self.wf, self.root, self.cfg, self.cfg_path, self.sid, self.title_ = wf, root, cfg, cfg_path, sid, title
        self.mode, self.locked = mode, []
        self.note = ""                       # 2026-12-09: why an approved step opened in work mode
        super().__init__(root, bd=0)
        self.pack(fill="x", side="top")
        self.line = tk.Label(self, anchor="w", font=("Segoe UI", 10, "bold"), padx=10, pady=5)
        self.line.pack(side="left", fill="x", expand=True)
        self.agent = tk.Label(self, font=("Segoe UI", 9), padx=8)
        self.agent.pack(side="right")
        self.btns = tk.Frame(self)
        self.btns.pack(side="right")
        ttk.Button(self.btns, text="← Overview", command=lambda: wf.open_overview(cfg_path)).pack(side="left", padx=2)
        prev = wf.prev_step(sid)
        if prev and prev[4]:
            ttk.Button(self.btns, text=f"Previous step ({prev[0]}, reference)",
                       command=lambda: wf.open_panel(cfg_path, prev[0], "reference")).pack(side="left", padx=2)
        self.report_btn = ttk.Button(self.btns, text="Report", command=self.open_report)
        self.redo_btn = kbutton(self.btns, "Redo this step", "move", self.redo)   # tk: the attention layer marks it
        self.apply()
        self.after(500, self.tick)
        self.code_bar = code_sync_bar(root, "panel", before=self)          # CS5

    def lock(self, *widgets):
        """Widgets that change the step (run, settings, approve, permissions): disabled in reference mode."""
        self.locked.extend(widgets)
        self.apply()

    def _set_state(self, w, state):
        if isinstance(w, RemarksBox):            # the to-do box keeps its own buttons in step with the selection
            w.locked = state == "disabled"
            w.on_sel()
            return
        if isinstance(w, StepBlocks):            # the blocks rebuild their buttons; ticks follow the lock
            w.locked = state == "disabled"
            for r in w.rows.values():
                for cb in (r["cb_me"], r["cb_ai"]):
                    cb.config(state=state)
            w.refresh(force=True)
            return
        own = getattr(self, "engine_owner", None)      # 2026-12-10 (activation by role, flood): a widget inside the
        if own is not None and str(w).startswith(str(own) + "."):   # steps is switched by the rules engine (R-A3)
            return
        if isinstance(w, ttk.Combobox) and state == "normal":
            state = "readonly"
        try:
            w.configure(state=state)
        except tk.TclError:
            for c in w.winfo_children():
                self._set_state(c, state)

    @staticmethod
    def _alive(w):
        try:
            return bool(w.winfo_exists())
        except tk.TclError:
            return False

    def apply(self):
        ref = self.mode == "reference"
        # a block that redraws its buttons (a class table, a row of whole-class actions) destroys the widgets it
        # locked earlier: drop them, or the next apply() fails on a bad window path (2026-12-12, N1 d)
        self.locked = [w for w in self.locked if self._alive(w)]
        for w in self.locked:
            self._set_state(w, "disabled" if ref else "normal")
        st, _ = self.wf.steps(self.cfg)
        s = next(x for x in st if x["id"] == self.sid)
        appr = f", approved {s['approved'][5:16]}" if s.get("approved") else ""
        suffix = f" (reference{appr})" if ref else ""
        self.root.title(f"{self.title_}{suffix} - opened {time.strftime('%H:%M')}")
        ids = self.wf.ids()
        where = f"{self.sid} of {ids[0]}–{ids[-1]}"
        self.line.config(text=(f"{where}  ·  REFERENCE: looking back at an approved step; changes are disabled "
                               f"(Redo this step to change it)" if ref else
                               f"{where}  ·  " + (self.note or (s['status'] + (f"  ·  needs redo: {s['redo']}"
                                                                                 if s.get("redo") else "")))))
        bg = GREY if ref else ("#fdae6b" if s.get("redo") else "#dbe9f6")
        for w in (self, self.line, self.agent, self.btns):
            w.config(bg=bg)
        self.redo_btn.pack_forget()
        self.report_btn.pack_forget()
        if self.wf.report_path(self.cfg, self.sid):
            self.report_btn.pack(side="left", padx=2)
        if ref:
            self.redo_btn.pack(side="left", padx=2)

    def open_report(self):
        p = self.wf.report_path(self.cfg, self.sid)
        if p:
            os.startfile(p)

    def redo(self):
        st, _ = self.wf.steps(self.cfg)
        later = [x["id"] for x in st if self.wf.after(x["id"], self.sid) and x["status"] in ("approved", "needs redo")]
        if not messagebox.askyesno(
                "Redo this step",
                f"Work on {self.sid} again? Its approval stays until you approve it again."
                + (f"\n\nWhen you approve it again, {', '.join(later)} will be marked 'needs redo'." if later else "")):
            return
        self.mode = "work"
        self.apply()

    def tick(self):
        try:
            con = self.wf.agent_connected(self.cfg)
            work = [a for a in self.wf.activity(self.cfg, 20) if a.get("status") == "running"]
            if work:
                txt, fg = f"AI agent working: {work[-1].get('step')}: {work[-1].get('what')}", "#08519c"
            else:
                txt, fg = ("AI agent connected" if con else "AI agent not connected - connect..."), \
                    ("#1a7f37" if con else "#a33")
                try:                               # AW7: the watchdog's own words (since when / last beat)
                    from . import agent_watch as _aw
                    txt = _aw.label(self.wf.agent_dir(self.cfg))[1]
                except Exception:  # noqa: BLE001
                    pass
            self.agent.config(text=txt, fg=fg, cursor="" if con else "hand2",
                              font=("Segoe UI", 9) if con else ("Segoe UI", 9, "underline"))
            if not getattr(self, "_connect_bound", False):   # rows KIT activation 11.1 C1: the way to connect
                self.agent.bind("<Button-1>", lambda e_: (None if self.wf.agent_connected(self.cfg)
                                                          else connect_window(self, self.cfg)))
                self._connect_bound = True
        finally:
            self.after(5000, self.tick)


class RemarksBox(ttk.LabelFrame):
    """The step's to-do list from the AI agent (sites\\<city>\\dsm_remarks.json): what is waiting for the
    operator, done items greyed. For an open item: I've done this / Not needed (with an optional note), or
    Ask the AI agent to do this (scope and instructions in a small window). Locked in reference mode."""

    SCOPES = [("this action only", "only what the item says"),
              ("this step, until it is ready for approval",
               "also run this step's checks and update its recommendation; stop at 'Waiting for you'")]

    def __init__(self, parent, cfg, sid, height=4):
        super().__init__(parent, text="To-do from the AI agent for this step", padding=6)
        self.wf, self.cfg, self.sid, self.lang = wf, cfg, sid, "en"
        top = ttk.Frame(self)
        top.pack(fill="x")
        self.state_lbl = ttk.Label(top, text="", font=("Segoe UI", 9, "bold"))
        self.state_lbl.pack(side="left")
        self.lang_btn = ttk.Button(top, text="ภาษาไทย", command=self.toggle)
        self.lang_btn.pack(side="right")
        self.tree = ttk.Treeview(self, columns=("text", "status"), height=height, selectmode="browse")
        for c, t_, w_ in (("#0", "", 26), ("text", "Item", 470), ("status", "Status", 170)):
            self.tree.heading(c, text=t_)
            self.tree.column(c, width=w_, stretch=c == "text")
        self.tree.tag_configure("closed", foreground="#999")
        self.tree.pack(fill="x", pady=(2, 0))
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.on_sel())
        self.detail = ttk.Label(self, text="", wraplength=640, justify="left", foreground="#333")
        self.detail.pack(anchor="w", pady=4)
        self.actions = ttk.Frame(self)
        self.actions.pack(fill="x")
        self.locked = False
        self.b_done = ttk.Button(self.actions, text="I've done this", command=lambda: self.close("done"))
        self.b_not = ttk.Button(self.actions, text="Not needed", command=lambda: self.close("not needed"))
        self.b_ai = ttk.Button(self.actions, text="Ask the AI agent to do this...", command=self.agent)
        for b_ in (self.b_done, self.b_not, self.b_ai):
            b_.pack(side="left", padx=(0, 6))
        self.refresh()
        self.after(5000, self._tick)

    def _tick(self):
        try:
            self.refresh()
        finally:
            self.after(5000, self._tick)

    def toggle(self):
        self.lang = "th" if self.lang == "en" else "en"
        self.lang_btn.config(text="English" if self.lang == "th" else "ภาษาไทย")
        self.refresh()

    def _text(self, r):
        return (r.get("th") if self.lang == "th" and r.get("th") else r.get("en", "")).replace("\n", " ")

    def refresh(self):
        keep = self.tree.selection()
        self.items = [r for r in self.wf.remarks(self.cfg) if r.get("step") == self.sid]
        self.tree.delete(*self.tree.get_children())
        order = {"open": 0, "logged": 2}
        for r in sorted(self.items, key=lambda r: order.get(r.get("status"), 1)):
            closed = r.get("status") != "open"
            stt = {"open": "waiting for you"}.get(r.get("status"), r.get("status", ""))
            if r.get("closed"):
                stt += f" {r['closed'][5:16]}"
            self.tree.insert("", "end", iid=r["id"], text="●" if not closed else ("✓" if r.get("status") == "done"
                                                                                   else "·"),
                             values=(self._text(r), stt), tags=("closed",) if closed else ())
        n_open = sum(1 for r in self.items if r.get("status") == "open")
        self.state_lbl.config(text=(f"{n_open} item(s) waiting for you: select one (●), then choose below." if n_open
                                    else "Nothing to do here: all items are done."),
                              foreground="#7f2704" if n_open else "#1a7f37")
        if keep and self.tree.exists(keep[0]):
            self.tree.selection_set(keep)
        self.on_sel()

    def _sel(self):
        s = self.tree.selection()
        return next((r for r in self.items if r["id"] == s[0]), None) if s else None

    def on_sel(self):
        r = self._sel()
        open_ = bool(r and r.get("status") == "open" and not r.get("readonly")) and not self.locked
        for b_ in (self.b_done, self.b_not, self.b_ai):
            b_.config(state="normal" if open_ else "disabled")
        if r:
            t = self._text(r)
            if r.get("status") != "open":
                t += (f"   [{r.get('status')}" + (f" {r['closed'][5:16]}" if r.get("closed") else "")
                      + (f": {r['comment']}" if r.get("comment") else "") + "]")
            self.detail.config(text=t)
        else:
            self.detail.config(text="")

    def close(self, status):
        from tkinter import simpledialog
        r = self._sel()
        if not r or r.get("status") != "open":
            return
        note = simpledialog.askstring("Note to attach (optional)",
                                      f"Marking as '{status}':\n{self._text(r)}\n\nNote to attach (optional):",
                                      parent=self)
        if note is None:
            return
        self.wf.close_remark(self.cfg, r["id"], status, note)
        self.refresh()

    def agent(self):
        r = self._sel()
        if not r or r.get("status") != "open":
            return
        w = tk.Toplevel(self)
        w.title("Ask the AI agent to do this")
        w.grab_set()
        ttk.Label(w, text=self._text(r), wraplength=520, justify="left", font=("Segoe UI", 10, "bold")).pack(
            anchor="w", padx=10, pady=(10, 6))
        ttk.Label(w, text="How far may it go?").pack(anchor="w", padx=10)
        sc = tk.StringVar(value=self.SCOPES[0][0])
        for v, expl in self.SCOPES:
            ttk.Radiobutton(w, text=f"{v}: {expl}", value=v, variable=sc).pack(anchor="w", padx=20)
        ttk.Label(w, text="Instructions for the AI agent (optional):").pack(anchor="w", padx=10, pady=(8, 0))
        note = tk.StringVar()
        ttk.Entry(w, textvariable=note, width=70).pack(anchor="w", padx=10)
        con = self.wf.agent_connected(self.cfg)
        ttk.Label(w, foreground="#555", wraplength=520, justify="left",
                  text="It shows what it runs in this panel's header and in the overview's activity list. "
                       "Approving the step stays yours." + ("" if con else "\nThe AI agent is NOT connected now: "
                                                                          "this waits until a session is open.")
                  ).pack(anchor="w", padx=10, pady=6)
        bf = ttk.Frame(w)
        bf.pack(pady=(0, 10))

        def ok():
            self.wf.request_agent(self.cfg, self.sid, r["en"], sc.get(), note.get(), r["id"])
            w.destroy()
            messagebox.showinfo("Ask the AI agent", "Sent. You can stop it in the overview (Stop all AI agent "
                                                    "work).", parent=self)
        ttk.Button(bf, text="Send to the AI agent", command=ok).pack(side="left", padx=4)
        ttk.Button(bf, text="Cancel", command=w.destroy).pack(side="left", padx=4)


class ReviewWindow(tk.Toplevel):
    """Judge items one by one: a picture, facts, and one button (or key 1-n) per answer; the answer is saved
    at once and the next item shows. Back, Skip, stop any time (answers kept, it resumes where it stopped).

    items: [{"id", "img", "facts"}];  answers: [(code, label)];  path: answers.json;  on_result(): text."""

    def __init__(self, root, title, items, answers, path, on_result=None, on_show3d=None, on_qgis=None, epsg=None,
                 on_potree=None):
        super().__init__(root)
        self.items, self.answers_def, self.path, self.on_result, self.on_show3d = items, answers, path, on_result, on_show3d
        self.ans = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
        self.title(title)
        self.geometry("1100x620")
        self.head = ttk.Label(self, font=("Segoe UI", 11, "bold"))
        self.head.pack(anchor="w", padx=8, pady=4)
        self.pic = tk.Label(self)
        self.pic.pack()
        self.facts = ttk.Label(self, font=("Segoe UI", 10))
        self.facts.pack(pady=4)
        self.epsg, self.on_qgis = epsg, on_qgis
        cf = ttk.Frame(self)
        cf.pack(pady=2)
        self.coord = tk.StringVar()
        ttk.Entry(cf, textvariable=self.coord, width=95, state="readonly").pack(side="left")
        for t_, k in (("Copy UTM", "utm"), ("Copy lat/lon", "ll"), ("Copy for QT Modeler", "qtm")):
            ttk.Button(cf, text=t_, command=lambda k=k: self.copy(k)).pack(side="left", padx=2)
        vf = ttk.Frame(self)
        vf.pack(pady=2)
        if on_qgis:
            ttk.Button(vf, text="Show in QGIS (ortho, Google Satellite, maps, marker)",
                       command=lambda: on_qgis(self.items[self.i])).pack(side="left", padx=3)
        if on_show3d:
            ttk.Button(vf, text="Show this spot in QT Modeler (40 x 40 m)",
                       command=lambda: on_show3d(self.items[self.i])).pack(side="left", padx=3)
        if on_potree:              # 2026-12-05: the 3D viewer beside every QT Modeler button
            ttk.Button(vf, text="Show this spot in 3D (Potree)",
                       command=lambda: on_potree(self.items[self.i])).pack(side="left", padx=3)
        ttk.Button(vf, text="Open in Google Maps (browser)", command=self.web).pack(side="left", padx=3)
        ttk.Label(self, text="What is it?", font=("Segoe UI", 10, "bold")).pack()
        bf = ttk.Frame(self)
        bf.pack(pady=4)
        for k, (code, lab) in enumerate(answers, 1):
            ttk.Button(bf, text=f"[{k}] {lab}", command=lambda c=code: self.answer(c)).pack(side="left", padx=3)
            self.bind(str(k), lambda e, c=code: self.answer(c))
        nf = ttk.Frame(self)
        nf.pack(fill="x", padx=8, pady=6)
        ttk.Button(nf, text="◀ Back", command=lambda: self.go(-1)).pack(side="left")
        ttk.Button(nf, text="Skip ▶", command=lambda: self.go(1)).pack(side="left", padx=6)
        ttk.Button(nf, text="Show result", command=self.result).pack(side="right")
        self.prog = ttk.Progressbar(nf, length=260, maximum=len(items))
        self.prog.pack(side="right", padx=8)
        first = next((k for k, it in enumerate(items) if str(it["id"]) not in self.ans), 0)
        self.i = first
        self.show()

    def show(self):
        it = self.items[self.i]
        self.photo = tk.PhotoImage(file=it["img"])
        self.pic.config(image=self.photo)
        done = len(self.ans)
        prev = self.ans.get(str(it["id"]))
        self.head.config(text=f"Item {self.i + 1} of {len(self.items)}   ({done} answered)"
                              + (f"   your answer: {dict(self.answers_def).get(prev, prev)}" if prev else ""))
        self.facts.config(text=it.get("facts", ""))
        self.prog.config(value=done)
        self.ll = None
        if "x" in it and self.epsg:
            from pyproj import Transformer
            lon, lat = Transformer.from_crs(self.epsg, 4326, always_xy=True).transform(it["x"], it["y"])
            self.ll = (lat, lon)
            z = f"   Z {it['z']:.2f} m" if it.get("z") is not None else ""
            self.coord.set(f"UTM (EPSG:{self.epsg}): E {it['x']:.2f}  N {it['y']:.2f}{z}    WGS 84: {lat:.6f} N, "
                           f"{lon:.6f} E")

    def copy(self, k):
        it = self.items[self.i]
        z = f" {it['z']:.2f}" if it.get("z") is not None else ""
        txt = {"utm": f"{it['x']:.2f}, {it['y']:.2f}", "ll": f"{self.ll[0]:.6f}, {self.ll[1]:.6f}" if self.ll else "",
               "qtm": f"{it['x']:.2f} {it['y']:.2f}{z}"}[k]
        self.clipboard_clear()
        self.clipboard_append(txt)

    def web(self):
        if self.ll:
            import webbrowser
            webbrowser.open(f"https://www.google.com/maps/search/?api=1&query={self.ll[0]:.6f},{self.ll[1]:.6f}")

    def answer(self, code):
        self.ans[str(self.items[self.i]["id"])] = code
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.ans, f, indent=1)
        if len(self.ans) >= len(self.items):
            self.show()
            self.result()
        else:
            self.go(1)

    def go(self, step):
        self.i = (self.i + step) % len(self.items)
        self.show()

    def result(self):
        if self.on_result:
            messagebox.showinfo("Result", self.on_result(), parent=self)


class ConsoleBox(ttk.LabelFrame):
    """The engine's output, live, under the panel's buttons (no black box: the operator sees the command
    and every line the engine prints while it runs; the same text is kept in the step's .log file)."""

    def __init__(self, parent, height=9):
        super().__init__(parent, text="Console (what is running now)", padding=4)
        self.text = tk.Text(self, height=height, wrap="none", font=("Consolas", 9), bg="#111", fg="#ddd",
                            insertbackground="#ddd")
        ys = ttk.Scrollbar(self, orient="vertical", command=self.text.yview)
        xs = ttk.Scrollbar(self, orient="horizontal", command=self.text.xview)
        self.text.configure(yscrollcommand=ys.set, xscrollcommand=xs.set, state="disabled")
        self.text.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        xs.grid(row=1, column=0, sticky="ew")
        self.columnconfigure(0, weight=1)
        self.text.tag_configure("cmd", foreground="#7fd4ff")
        self.text.tag_configure("bad", foreground="#ff8080")
        self.text.tag_configure("good", foreground="#9be59b")

    def clear(self):
        self._prog = False
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")

    PROGRESS = __import__("re").compile(r"^(.*?)\((\d+)% done\)")     # e.g. "Untwine progress (42% done): ..."

    def write(self, s, tag=None):
        """Append text; consecutive progress lines ("... (N% done) ...") are folded into one updating line,
        with the estimated time left when eta_from (the job's start, epoch s) is set."""
        self.text.configure(state="normal")
        for line in s.splitlines(True):
            m = self.PROGRESS.match(line)
            if m:
                if getattr(self, "_prog", False):          # replace the previous progress line
                    self.text.delete("end-1c linestart -1l", "end-1c")
                pct = int(m.group(2))
                line = f"{m.group(1).strip()} {pct}% done{eta_text(getattr(self, 'eta_from', None), pct)}  " \
                       f"(updated {time.strftime('%H:%M:%S')})\n"
                self.text.insert("end", line, tag or "good")
                self._prog = True
            else:
                self.text.insert("end", line, tag)
                self._prog = False
        self.text.see("end")
        self.text.configure(state="disabled")

    def follow_agent(self, cfg, sid, every_ms=2000):
        """2026-12-05 (operator: "nothing is showing in the terminal window" while the AI agent worked): the AI
        agent's work for this step, live - its requests (sent / taken / answered) and each command it runs, with
        that command's log as it grows. Earlier history is not replayed."""
        st = {"cfg": cfg, "sid": sid, "seen": {}, "tail": {}}
        try:
            for e in wf.activity(cfg, 200):
                if e.get("step") == sid:
                    st["seen"][e["id"]] = e.get("status")
            for r in wf.agent_requests(cfg):
                if r.get("step") == sid:
                    st["seen"]["R" + r["id"]] = r.get("status")
        except Exception:  # noqa: BLE001
            pass
        self._agent = st
        self.after(every_ms, lambda: self._agent_tick(every_ms))

    def _agent_tick(self, every_ms):
        st = getattr(self, "_agent", None)
        if not st or not self.winfo_exists():
            return
        try:
            now = time.strftime("%H:%M:%S")
            for r in wf.agent_requests(st["cfg"]):
                if r.get("step") != st["sid"]:
                    continue
                k, s = "R" + r["id"], r.get("status")
                if st["seen"].get(k) != s:
                    st["seen"][k] = s
                    blk = f" block {r['block']}" if r.get("block") else ""
                    txt = {"queued": f"sent to the AI agent: {r.get('action', '')}",
                           "working": "the AI agent took it and is working on it",
                           "done": f"the AI agent answered: {r.get('result', '') or 'see the block'}",
                           "failed": f"the AI agent could not do it: {r.get('result', '')}",
                           "revoked": "stopped by you"}.get(s, s)
                    self.write(f"[AI agent {now}] {st['sid']}{blk}: {txt}\n",
                               "bad" if s in ("failed", "revoked") else "cmd")
            for e in wf.activity(st["cfg"], 50):
                if e.get("step") != st["sid"]:
                    continue
                s = e.get("status")
                if st["seen"].get(e["id"]) != s:
                    first = e["id"] not in st["seen"]
                    st["seen"][e["id"]] = s
                    if first or s == "running":
                        self.write(f"[AI agent {now}] running: {e.get('what', '')}\n", "cmd")
                        if e.get("cmd"):
                            self.write(f"  $ {e['cmd']}\n", "cmd")
                    if s and s != "running":
                        lg_ = e.get("log")
                        if lg_ and os.path.exists(lg_) and e["id"] not in st["tail"]:    # finished between two
                            with open(lg_, encoding="utf-8", errors="replace") as f:     # looks: its log's end
                                self.write("".join(f.readlines()[-15:]))
                        self.write(f"[AI agent {now}] {s}: {e.get('result', '')}\n", "good" if s == "done" else "bad")
                lg = e.get("log")
                if lg and os.path.exists(lg) and (s == "running" or e["id"] in st["tail"]):
                    pos = st["tail"].get(e["id"], 0)
                    sz = os.path.getsize(lg)
                    if sz > pos:
                        with open(lg, encoding="utf-8", errors="replace") as f:
                            f.seek(pos)
                            self.write(f.read())
                        st["tail"][e["id"]] = sz
                    elif e["id"] not in st["tail"]:
                        st["tail"][e["id"]] = sz
                    if s != "running":
                        st["tail"].pop(e["id"], None)
        except Exception:  # noqa: BLE001 - the console never stops a panel
            pass
        self.after(every_ms, lambda: self._agent_tick(every_ms))

    def show_log(self, path):
        """Show a finished run's log (e.g. when the panel opens)."""
        if os.path.exists(path):
            self.clear()
            self.write(open(path, encoding="utf-8", errors="replace").read())


def eta_text(start, pct):
    """', about N min left (estimate)' from the average rate since start (epoch seconds); '' if unknown."""
    if not start or pct <= 0 or pct >= 100:
        return ""
    el = time.time() - start
    left = el * (100 - pct) / pct
    if el < 60:
        return ""
    finish = time.strftime("%H:%M", time.localtime(time.time() + left))
    return f", about {left / 60:.0f} min left (ready ~{finish}, estimate)"


def attach_running(job, folder, on_done=None):
    """If a job of this step is still running (a '<log>.running' marker with a live process, left by a panel
    that was closed), follow it in this panel's console. Returns True if one was found."""
    import glob
    workflow = wf
    for m in glob.glob(os.path.join(folder, "*.log.running")):
        try:
            j = json.load(open(m, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if j.get("pid") and workflow.pid_alive(j["pid"]):
            return job.attach(m[:-len(".running")], j.get("what", "a job"), j["pid"], j.get("since", ""), on_done)
        try:                       # 2026-12-07 (standard §5): the process is gone - the marker goes; the block's
            os.remove(m)           # state comes from its files and the log's end (never left "running")
        except OSError:
            pass
        if on_done and not job.busy():
            try:
                tail = open(m[:-len(".running")], encoding="utf-8", errors="replace").read()[-2000:]
            except OSError:
                tail = ""
            on_done("Traceback" not in tail)
    return False


def watch_running(root, job, folder, on_done=None, every_ms=5000):
    """Keep looking for a job of this step started elsewhere (another panel, or the AI agent) and follow it in
    the console as soon as it appears, not only when the panel opens."""
    def tick():
        try:
            if not job.busy():
                attach_running(job, folder, on_done)
        finally:
            root.after(every_ms, tick)
    root.after(300, tick)


def console_python():
    """python.exe next to the running interpreter (panels run under pythonw.exe, which prints nothing)."""
    exe = sys.executable
    alt = os.path.join(os.path.dirname(exe), "python.exe")
    return alt if os.path.basename(exe).lower() == "pythonw.exe" and os.path.exists(alt) else exe


class BackgroundJob:
    """Run `python <script> <args>` in the background, one at a time per panel; its output goes to the log
    file and, live, to the panel's ConsoleBox."""

    def __init__(self, root, status_label, buttons=(), console=None, track=None):
        self.root, self.status, self.buttons, self.proc = root, status_label, list(buttons), None
        self.console, self._pos = console, 0
        self.track, self._snap = track, None   # track = the workflow cfg: builds are recorded with their lineage
        #                                        (controller.begin / finish, audit fix 2026-12-09)

    def busy(self):
        return self.proc is not None

    def start(self, script, args, log_path, what, on_done=None):
        if self.proc is not None:
            return False
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        cmd = [console_python(), "-u", script, *args]
        with open(log_path, "w", encoding="utf-8") as f:
            f.write(f"> {subprocess.list2cmdline(cmd)}\n")
        lg = open(log_path, "a", encoding="utf-8")
        self._snap = None
        if self.track:
            try:
                import cowork_paths
                cowork_paths.setup(dsm=False)
                import controller
                self._snap = controller.begin(self.track)
            except Exception as e:  # noqa: BLE001 - recording never stops the job
                print(f"(status register: {e})")
        self.t0, self.what, self.log_path, self.on_done = time.time(), what, log_path, on_done
        self._pos, self.start_epoch = 0, time.time()
        if self.console:
            self.console.clear()
            self.console.eta_from = self.start_epoch
            self.console.write(f"{time.strftime('%H:%M:%S')}  {what}\n", "cmd")
        self.proc = subprocess.Popen(cmd, stdout=lg, stderr=subprocess.STDOUT,
                                     env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1"),
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        # marker for the overview panel: this step has a job running (process id, what, since)
        with open(log_path + ".running", "w", encoding="utf-8") as f:
            json.dump({"pid": self.proc.pid, "what": what, "since": time.strftime("%Y-%m-%d %H:%M:%S")}, f)
        for b in self.buttons:
            b.config(state="disabled")
        self._poll()
        return True

    def attach(self, log_path, what, pid, since="", on_done=None):
        """Follow a job that is already running (started by a panel that was closed since): its log goes
        to the console live and the buttons stay disabled until its process ends."""
        if self.proc is not None:
            return False

        class _P:                      # the part of Popen that _poll uses
            returncode = 0

            def poll(self_):
                if wf.pid_alive(pid):
                    return None
                try:                   # no exit code for a process we did not start: read the log's end
                    tail = open(log_path, encoding="utf-8", errors="replace").read()[-2000:]
                except OSError:
                    tail = ""
                self_.returncode = 1 if "Traceback" in tail else 0
                return self_.returncode
        self.proc, self.log_path, self.what, self.on_done, self._pos = _P(), log_path, what, on_done, 0
        self.t0 = time.time()
        try:
            self.start_epoch = time.mktime(time.strptime(since, "%Y-%m-%d %H:%M:%S"))
        except (TypeError, ValueError):
            self.start_epoch = None
        if self.console:
            self.console.clear()
            self.console.eta_from = self.start_epoch
            self.console.write(f"{time.strftime('%H:%M:%S')}  following a job already running: {what}"
                               + (f" (since {since[11:16]})" if since else "") + "\n", "cmd")
        for b in self.buttons:
            b.config(state="disabled")
        self._poll()
        return True

    def _pump(self):
        """New lines of the log -> the console."""
        if not self.console:
            return
        try:
            with open(self.log_path, encoding="utf-8", errors="replace") as f:
                f.seek(self._pos)
                new = f.read()
                self._pos = f.tell()
        except OSError:
            return
        for line in new.splitlines(True):
            tag = "cmd" if line.startswith("> ") else ("bad" if ("Traceback" in line or "Error" in line
                                                                   or "[MISSING" in line) else None)
            self.console.write(line, tag)

    def _last_line(self):
        try:
            with open(self.log_path, encoding="utf-8", errors="replace") as f:
                lines = [s.strip() for s in f.readlines()[-5:] if s.strip()]
            return lines[-1][:120] if lines else ""
        except OSError:
            return ""

    def _poll(self):
        p = self.proc
        el = time.time() - self.t0
        self._pump()
        if p.poll() is None:
            last = self._last_line()
            m = ConsoleBox.PROGRESS.match(last)
            el_all = time.time() - (getattr(self, "start_epoch", None) or self.t0)
            self.status.config(text=f"{self.what}... {el_all / 60:.0f} min so far" +
                               (f", {m.group(2)}% done{eta_text(getattr(self, 'start_epoch', None), int(m.group(2)))}"
                                if m else f"  {last}"))
            self.root.after(1000, self._poll)
            return
        self.proc = None
        try:
            os.remove(self.log_path + ".running")
        except OSError:
            pass
        for b in self.buttons:
            b.config(state="normal")
        ok = p.returncode == 0
        self._pump()
        if self.console:
            self.console.write(f"{time.strftime('%H:%M:%S')}  {'finished' if ok else 'FAILED'} "
                               f"(exit code {p.returncode}) after {el / 60:.1f} min\n", "good" if ok else "bad")
        locked = False
        if not ok:                         # 2026-12-09 (F2 a): a file open in QGIS cannot be rewritten on Windows
            try:
                with open(self.log_path, encoding="utf-8", errors="replace") as fh:
                    tail_ = fh.read()[-4000:]
                locked = "WinError 32" in tail_ or "being used by another process" in tail_
            except OSError:
                pass
        if locked and self.console:
            self.console.write("A file this run writes is open in another program (usually a layer in QGIS). "
                               "Remove that layer in QGIS (right-click > Remove Layer), then run again." + chr(10), "bad")
        self.status.config(text=f"{self.what} done in {el / 60:.1f} min." if ok else
                           (f"{self.what} failed: a file it writes is open in QGIS (or another program) - remove "
                            "that layer in QGIS, then run again." if locked else
                            f"{self.what} failed (code {p.returncode}); see {self.log_path}"))
        if ok and self.track and self._snap:
            try:
                import controller
                done_ = controller.finish(self.track, self._snap, f"operator ({self.what})")
                if done_ and self.console:
                    self.console.write(f"(recorded as built: {', '.join(done_)})\n")
            except Exception as e:  # noqa: BLE001
                if self.console:
                    self.console.write(f"(status register: {e})\n")
        self._snap = None
        if self.on_done:
            self.on_done(ok)


class ShowBox(ttk.LabelFrame):
    """'Show the result': the step's layers (view.json) with a QGIS and a QT Modeler tick each, a note,
    and buttons to show them or to ask the AI agent. Request statuses are shown under the buttons."""

    def __init__(self, parent, cfg, step_dir, height=6):
        super().__init__(parent, text="Show the result in QGIS / QT Modeler", padding=6)
        self.cfg, self.step_dir, self.vars, self.qtm_pids = cfg, step_dir, {}, []
        self.tree = ttk.Treeview(self, columns=("qgis", "qtm", "kind"), height=height, selectmode="browse")
        self.tree.heading("#0", text="Layer")
        for c, w, t in (("qgis", 50, "QGIS"), ("qtm", 50, "QTM"), ("kind", 80, "kind")):
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="center")
        self.tree.column("#0", width=330)
        self.tree.pack(fill="x")
        self.tree.bind("<Button-1>", self._click)
        r = ttk.Frame(self)
        r.pack(fill="x", pady=(4, 0))
        ttk.Label(r, text="Note for the AI agent:").pack(side="left")
        self.note = tk.StringVar()
        ttk.Entry(r, textvariable=self.note, width=38).pack(side="left", padx=4, fill="x", expand=True)
        b = ttk.Frame(self)
        b.pack(fill="x", pady=4)
        ttk.Button(b, text="Show ticked", command=self.show).pack(side="left")
        ttk.Button(b, text="Ask the AI agent to show", command=self.ask_agent).pack(side="left", padx=6)
        ttk.Button(b, text="Close my QT Modeler windows", command=self.close_qtm).pack(side="left")
        ttk.Button(b, text="Open the 3D viewer", command=self.open_3d).pack(side="left", padx=6)   # 2026-12-05
        self.msg = ttk.Label(self, text="", wraplength=600, justify="left", foreground="#555")
        self.msg.pack(anchor="w")
        self.refresh()
        self.after(2000, self._watch)

    def refresh(self):
        """Reload view.json (call after the step's engine has run)."""
        m = _vb().read_manifest(self.step_dir)
        self.layers = {x["id"]: dict(x, viewers=_vb().allowed_viewers(self.cfg, x)) for x in m["layers"]
                       if _vb().allowed_viewers(self.cfg, x)}
        old = self.vars
        self.vars = {i: {v: old.get(i, {}).get(v, False) for v in ("qgis", "qtm")} for i in self.layers}
        self.tree.delete(*self.tree.get_children())
        for i, x in self.layers.items():
            self.tree.insert("", "end", iid=i, text=x["name"], values=self._marks(i))
        if not self.layers:
            self.msg.config(text="No results to show yet: run the step first.")

    def _marks(self, i):
        x = self.layers[i]
        mk = lambda v: ("☑" if self.vars[i][v] else "☐") if v in x.get("viewers", ["qgis"]) else "—"
        return mk("qgis"), mk("qtm"), x["kind"]

    def _click(self, e):
        i, col = self.tree.identify_row(e.y), self.tree.identify_column(e.x)
        v = {"#1": "qgis", "#2": "qtm"}.get(col)
        if i and v and v in self.layers[i].get("viewers", ["qgis"]):
            self.vars[i][v] = not self.vars[i][v]
            self.tree.item(i, values=self._marks(i))

    def _ticked(self, v):
        return [i for i in self.layers if self.vars[i][v]]

    def show(self):
        done = []
        for v in ("qgis", "qtm"):
            ids = self._ticked(v)
            if ids:
                r = _vb().request(self.cfg, self.step_dir, ids, v, self.note.get())
                if r.get("qtm_pid"):
                    self.qtm_pids.append(r["qtm_pid"])
                done.append(f"{'QGIS' if v == 'qgis' else 'QT Modeler'}: {len(ids)} layer(s)")
        if not done:
            messagebox.showinfo("Show", "Tick a layer in the QGIS or QTM column first.")
            return
        self.msg.config(text="Requested " + "; ".join(done) + ". QGIS adds them to its window in a few "
                             "seconds (the first time it opens); QT Modeler opens a new window.")

    def ask_agent(self):
        ids = self._ticked("qgis") + [i for i in self._ticked("qtm") if i not in self._ticked("qgis")]
        if not ids and not self.note.get().strip():
            messagebox.showinfo("Ask the AI agent", "Tick the layers and/or write what you want to see in the note.")
            return
        _vb().request(self.cfg, self.step_dir, ids, "agent", self.note.get())
        self.msg.config(text="Sent to the AI agent. It loads this by screen control while a session is open "
                             "(it takes a few minutes; leave the mouse while it works). Without a session the "
                             "request waits for the next one.")

    def open_3d(self):
        """The 3D viewer (Potree): the partner of the QT Modeler tick (2026-12-05)."""
        try:
            ok_, msg_ = _vb().show_3d(self.cfg)
        except Exception as e:  # noqa: BLE001
            ok_, msg_ = False, str(e)
        self.msg.config(text=msg_)

    def close_qtm(self):
        for pid in self.qtm_pids:
            _vb().close_qtm(pid)
        n, self.qtm_pids = len(self.qtm_pids), []
        self.msg.config(text=f"Closed {n} QT Modeler window(s) opened from this panel.")

    def _watch(self):
        rs = _vb().requests(self.cfg, (_vb().read_manifest(self.step_dir).get("step")))[-3:]
        if rs:
            self.msg.config(text="\n".join(
                f"{r['date'][11:16]} {r['viewer']}: {r['status']}"
                + (f" - {r['status_note']}" if r.get("status_note") else "") for r in rs))
        self.after(3000, self._watch)


# ---------------------------------------------------------------- one button look for every panel (2026-12-04,
# operator: "minimise and standardise the buttons between panels; use colour so the same functions can be seen
# from panel to panel"). Opt-in: panels that call kbutton / kmenu, and StepBlocks(strict_order=True).
BTN = {  # kind: (background, text, border) - the job of the button
    "keep": ("#e3f1df", "#1b5e20", "#2e7d32"),        # a decision: keep as it is
    "change": ("#fde3cc", "#8a3b00", "#e65100"),      # a decision: change the DSM (fill, burn, accept the fix)
    "structure": ("#dbe8f8", "#0d3c78", "#1565c0"),   # a decision: a structure in HEC-RAS / open under a roof
    "notreal": ("#eeeeee", "#424242", "#9e9e9e"),     # a decision: not real / not needed
    "field": ("#efe0f5", "#4a148c", "#7b1fa2"),       # a decision: the field survey settles it
    "move": ("#f3f3f3", "#333333", "#bdbdbd"),        # previous / next / clear
    "look": ("#dff2ef", "#004d40", "#00897b"),        # in QGIS / in 3D / in QT Modeler / more views
    "qgis": ("#cfe8e4", "#00382f", "#00695c"),        # the QGIS round trip (review there, take the decisions in)
    "bulk": ("#fff3c4", "#6d4c00", "#f9a825"),        # many items at once (always asks)
    "ai": ("#ede0f7", "#4a148c", "#8e24aa"),          # the AI agent / the AI's provisional marks
    "run": ("#dbe8f8", "#0d3c78", "#1565c0"),         # run / prepare / rebuild
    "approve": ("#dcefd5", "#1b5e20", "#388e3c"),     # mark done / accept / approve
    "features": ("#e8eaf6", "#1a237e", "#3949ab"),    # the HEC-RAS feature list
}
MARK_KIND = {  # a mark code -> what it does (the colour of its button), the same in every step
    **{k: "keep" for k in ("keep", "real", "ok", "none", "solid", "explained")},
    **{k: "change" for k in ("accept", "fill", "burn", "use", "cut")},
    **{k: "structure" for k in ("add", "culvert2d", "open")},
    **{k: "notreal" for k in ("reject", "drop", "ignore", "skip")},
    **{k: "field" for k in ("field", "survey", "check")},
}
BTN_KEY = [("keep", "keep as it is"), ("change", "changes the DSM"), ("structure", "structure in HEC-RAS"),
           ("notreal", "not real / not needed"), ("field", "field survey"), ("look", "look"), ("bulk", "many at once"),
           ("ai", "AI"), ("run", "run"), ("approve", "approve")]


class KButton(tk.Button):
    """A kbutton: grey when disabled (2026-12-09, operator: "Mark all shown is not active, but is framed. Very
    confusing") - a disabled button never keeps the colour of its job; it gets it back when enabled."""
    OFF = ("#ececec", "#d6d6d6")                  # background, border of a disabled button
    PRESS_HOOK = None                             # R-W1 (watchdog): called with the label of every pressed button

    def __init__(self, parent=None, **kw):
        cmd, txt = kw.get("command"), kw.get("text", "")
        if cmd:
            def pressed():
                try:
                    if KButton.PRESS_HOOK:
                        KButton.PRESS_HOOK(str(txt))
                except Exception:  # noqa: BLE001 - a log never stops a button
                    pass
                return cmd()
            kw["command"] = pressed
        super().__init__(parent, **kw)

    def configure(self, cnf=None, **kw):
        r = super().configure(cnf, **kw)
        if "state" in kw or (isinstance(cnf, dict) and "state" in cnf):
            self._grey()
        return r
    config = configure

    def _grey(self):
        dis = str(self.cget("state")) == "disabled"
        if dis and not hasattr(self, "_live"):
            self._live = (self.cget("bg"), self.cget("highlightbackground"))
            super().configure(bg=self.OFF[0], highlightbackground=self.OFF[1])
        elif not dis and hasattr(self, "_live"):
            bg, hb = self._live
            del self._live
            super().configure(bg=bg, highlightbackground=hb)


def _all_buttons(frame):
    """Every button under a frame (on or grey), in screen order."""
    out = []

    def walk(w):
        for c in w.winfo_children():
            if c.winfo_class() in ("Button", "TButton", "Menubutton", "TMenubutton"):
                out.append(c)
            walk(c)
    try:
        walk(frame)
    except tk.TclError:
        pass
    return out


def _own_state(w):
    """Remember what the panel's own code asks for a button (its owner's state), whatever the engine set since:
    every later config(state=...) by the owner is recorded (activation by role, R-A10)."""
    if hasattr(w, "_owner_state"):
        return
    w._owner_state = str(w.cget("state"))
    w._engine_setting = False
    cls_conf = type(w).configure

    def configure(cnf=None, **kw):
        stv = kw.get("state", (cnf or {}).get("state") if isinstance(cnf, dict) else None)
        if stv is not None and not w._engine_setting:
            w._owner_state = str(stv)
            if str(stv) != "disabled" and getattr(w, "_engine_why", ""):
                kw = dict(kw, state="disabled")      # the engine's grey stays until its next answer
        return cls_conf(w, cnf, **kw)
    w.configure = w.config = configure


def _tip(w, text):
    """The reason a button is grey, on hover (activation by role, A-G2)."""
    w._tip_text = text
    if getattr(w, "_tip_bound", False):
        return
    w._tip_bound = True

    def show(_ev):
        t = getattr(w, "_tip_text", "")
        if not t:
            return
        tw = tk.Toplevel(w)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{w.winfo_rootx() + 10}+{w.winfo_rooty() + w.winfo_height() + 2}")
        tk.Label(tw, text=t, bg="#ffffe0", fg="#333", relief="solid", bd=1, font=("Segoe UI", 8), padx=4,
                 pady=1).pack()
        w._tip_win = tw

    def hide(_ev):
        tw = getattr(w, "_tip_win", None)
        if tw is not None:
            try:
                tw.destroy()
            except tk.TclError:
                pass
            w._tip_win = None
    w.bind("<Enter>", show, add="+")
    w.bind("<Leave>", hide, add="+")


def kbutton(parent, text, kind, command=None, **kw):
    """A button in the colour of its job (BTN); grey while disabled (KButton)."""
    bg, fg, bd = BTN.get(kind, BTN["move"])
    b = _kbutton(parent, text, bg, fg, bd, command, **kw)
    b._kind = kind                 # 2026-12-10 (rules engine R-A1): the job the author declared gives the button's role
    if str(b.cget("state")) == "disabled":
        b._grey()
    return b


def _kbutton(parent, text, bg, fg, bd, command, **kw):
    return KButton(parent, text=text, command=command, bg=bg, fg=fg, activebackground=bd, activeforeground="#fff",
                     relief="flat", bd=0, highlightthickness=1, highlightbackground=bd, highlightcolor=bd,
                     disabledforeground="#a0a0a0", padx=8, pady=2, cursor="hand2", font=("Segoe UI", 9), **kw)


# 2026-12-09 (operator: "make Approve button stand out with brighter color for all panels. Make it active only if it
# can be clicked on, OTW gray out. If possible to be clicked on with AI finishing up prior steps, then make it
# active"): the one Approve button of every panel. Bright green with white bold text when it can be pressed; grey,
# with the reason beside it, when it cannot. can() -> (ok, why): ok True (press it), "ai" (press it: the blocks left
# are the AI agent's; the approval counts once it has finished them) or False (grey; why = what is missing).
from .approve_widget import APPROVE_AI, APPROVE_OFF, APPROVE_ON  # noqa: E402,F401  (the colours)


def approve_can(blocks, upto, folder=None):
    """The standard gate of an Approve block: (ok, why) - approved already / approved, waiting for the AI agent /
    StepBlocks.approvable."""
    if blocks.states.get(upto) == "done":            # the Approve block's own check (an approval of this result)
        return False, "Approved. 'Redo this step' to change it."
    if folder and os.path.exists(os.path.join(folder, "approval_pending.json")):
        return False, "Approved by you; waiting for the AI agent to finish the blocks before (then it counts)."
    ok, why, _ai = blocks.approvable(upto)
    return ok, why


def approve_later(blocks, upto, folder, command):
    """Approve now, the AI agent finishing the blocks before: asks the agent for each (if not asked yet), writes
    approval_pending.json and lets the blocks run command() (the panel's own approve) when they are all done."""
    from tkinter import messagebox
    ok, why, ai_left = blocks.approvable(upto)
    if ok != "ai":
        return False
    names = ", ".join(f"{b['id']}) {b['title']}" for b in ai_left)
    if not messagebox.askyesno("Approve", f"Approve now?\n\nLeft to the AI agent: {names}.\n\nThe approval counts "
                               "once it has finished them; until then the next steps wait.", parent=blocks):
        return True
    for b in ai_left:
        if not [q for q in blocks.wf.block_requests(blocks.cfg, blocks.sid, b["id"])
                if q["status"] in ("queued", "working")]:
            blocks.wf.request_agent(blocks.cfg, blocks.sid, f"Block {b['id']}) {b['title']}: " +
                                    b.get("ai_action", "do this block"), "this block only",
                                    "The operator approved the step on condition that this block is finished.",
                                    block=b["id"])
    json.dump({"date": time.strftime("%Y-%m-%d %H:%M"), "by": "operator", "upto": upto,
               "blocks": [b["id"] for b in ai_left]},
              open(os.path.join(folder, "approval_pending.json"), "w", encoding="utf-8"), indent=1)
    blocks.pending_approval[upto] = (folder, command)
    blocks.refresh(force=True)
    return True


def approve_button(parent, text, command, can=None, every_ms=1500, side=None, blocks=None, upto=None,
                   folder=None):
    """The Approve button (the standard above), in its own frame with the reason line under it; returns the frame
    (.button = the button). command() runs only when can() allows it at the moment of the click. With blocks / upto
    / folder: the standard gate (approve_can) and 'approve now, the AI agent finishes' (approve_later)."""
    if blocks is not None:
        if can is None:
            can = lambda: approve_can(blocks, upto, folder)  # noqa: E731
        if folder and os.path.exists(os.path.join(folder, "approval_pending.json")):
            blocks.pending_approval[upto] = (folder, command)     # reopened: finish it when the blocks are done
    from . import approve_widget

    def run(ok):
        if ok == "ai" and blocks is not None and folder:
            approve_later(blocks, upto, folder, command)
        else:
            command()
    return approve_widget.button(parent, text, run, can=can, every_ms=every_ms, side=side)


def kmenu(parent, text, kind, items):
    """A drop-down button (▾) in the colour of its job; items: [(label, command)] (None = a separator)."""
    bg, fg, bd = BTN.get(kind, BTN["move"])
    mb = tk.Menubutton(parent, text=text + "  ▾", bg=bg, fg=fg, activebackground=bd, activeforeground="#fff",
                       relief="flat", bd=0, highlightthickness=1, highlightbackground=bd, padx=8, pady=3,
                       disabledforeground="#a0a0a0", cursor="hand2", font=("Segoe UI", 9))
    m = tk.Menu(mb, tearoff=0)
    for it in items:
        if it is None:
            m.add_separator()
        else:
            m.add_command(label=it[0], command=it[1])
    mb["menu"] = m
    return mb


_KIND_WORDS = [  # the first match wins (lower case)
    ("bulk", ("agree with", "clear my marks", "every item shown")),
    ("ai", ("ai look", "ai:", "ask the ai", "ai agent")),
    ("approve", ("approve", "accept", "mark done", "confirm")),
    ("run", ("bed profiles", "start from", "customer report", "draw it again", "split into")),
    ("change", ("add clicked", "add your own")),
    ("look", ("humps left",)),
    ("qgis", ("review in qgis", "take in my qgis")),
    ("look", ("qgis", "qt modeler", "picture", "profile", "show", "in 3d", "notepad", "look at", "map", "report",
              "markers", "what to look for")),
    ("move", ("previous", "next", "close", "reload", "copy", "choose file", "lat, lon", "x, y")),
    ("change", ("remove", "add line", "add missing", "apply rule", "edit")),
    ("run", ("run", "build", "process", "write", "find", "check", "reclassify", "count", "start", "walk", "make",
             "bed profiles", "decks vs", "corrections table", "humps left")),
]


def kind_of(text):
    t = (text or "").lower()
    for k, words in _KIND_WORDS:
        if any(w in t for w in words):
            return k
    return "move"


def abutton(parent, text="", command=None, kind=None, **kw):
    """A drop-in for ttk.Button in the DSM panels: kbutton in the colour its wording implies (kind_of)."""
    kw.pop("style", None)
    return kbutton(parent, text, kind or kind_of(text), command, **kw)


def colour_key(parent, kinds=None):
    """One line: the colours and their jobs (the guide's key)."""
    f = tk.Frame(parent)
    tk.Label(f, text="Colours:", fg="#555", font=("Segoe UI", 8)).pack(side="left")
    for k, t in BTN_KEY:
        if kinds and k not in kinds:
            continue
        bg, fg, bd = BTN[k]
        tk.Label(f, text=t, bg=bg, fg=fg, font=("Segoe UI", 8), padx=4, highlightthickness=1,
                 highlightbackground=bd).pack(side="left", padx=2)
    return f


def body_has_accept(fn):
    """AD5 / S16 (2026-12-20): does a block's body draw a button of its own whose label starts with 'Accept' (read from
    its code, nested functions and lambdas too)?"""
    code = getattr(fn, "__code__", None)
    stack = [code] if code is not None else []
    while stack:
        c = stack.pop()
        if "button" in set(c.co_names) and any(isinstance(k, str) and k.startswith("Accept") for k in c.co_consts):
            return True
        stack += [k for k in c.co_consts if hasattr(k, "co_code")]
    return False


def accept_exempt(b):
    """AD5 (rows KIT_accept_rows.md, 2026-12-20): '' when a block owes an Accept after its action (rule R-S16), else
    why not: the Approve block, a manual block, its own acceptance action or Accept, a results sequence, a link."""
    if str(b.get("title", "")).lower().startswith("approve"):
        return "the Approve block"
    if b.get("manual"):
        return "a manual block ('Mark done' is its acceptance)"
    if b.get("on_accept") or body_has_accept(b.get("body")):
        return "its own Accept"
    if b.get("results_seq"):
        return "its results sequence has the Accept"
    if str(b.get("makes") or "").lower().startswith("n/a: a link"):
        return "a link: makes nothing"
    return ""


def record_accept(cfg, sid, bid, by, note="", reg=None):
    """AD6: an 'accepted' event in the status register for each of the block's artifacts (never stops the panel)."""
    try:
        import cowork_paths
        cowork_paths.setup(dsm=False)
        import controller
        ids = [r["id"] for r in controller.block_artifacts(reg or controller.status(cfg), sid, bid)]
        if ids:
            controller.record(cfg, "accepted", ids, by, note=note, step=sid, block=bid)
    except Exception:  # noqa: BLE001
        pass


def operator_only(blocks):
    """AN1 (2026-12-20, rebuild cowork, found on F1 e): a block whose ai_action starts with "never" is the operator's
    only - ai=False, so the AI tick is disabled and a tick saved earlier no longer makes it wait for the AI agent.
    Used by StepBlocks and by step_panel.headless_blocks (the checks)."""
    for b_ in blocks or []:
        if isinstance(b_, dict) and str(b_.get("ai_action") or "").strip().lower().startswith("never"):
            b_["ai"] = False
    return blocks


class StepBlocks(ttk.Frame):
    """The step as blocks a, b, c ...: one row per block with a colour for where it stands, two ticks for
    who does it (I do it / AI may do it) and, opened, its tools and buttons.

    blocks: list of dicts
        id, title          "a", "Draw the area of interest from the LiDAR"
        check(entry)       -> (state, line): state "done" | "todo" | "running" | "redo" from the files; line =
                           the short result shown under the title. entry = the block's stored record.
        body(frame)        builds the operator's tools into frame (called once, when first opened)
        me, ai             whether the tick may be changed (False = locked: Approve is never the AI's)
        default            (me, ai) ticks for a new site
        manual             the operator marks it done (spot-checks, reviews); else done comes from the files
        ai_action          what the AI agent is asked to do (goes into its request)
        on_accept          (2026-12-07) called when the operator presses Accept on the AI agent's result (e.g. F1 a: clip
                           the terrain); False or an error keeps the block waiting
        why, gives         purpose of the block, and what it gives the next steps (shown first when opened)
        ai_recommended     (2026-12-06) text: the AI agent is RECOMMENDED for this block (e.g. D8's HEC-RAS test,
                           which needs modelling know-how): a yellow "Recommended" banner first when opened, the
                           tick reads "AI may do it (recommended)", default ticks: AI on, I off
    States shown: not started (grey), waiting for you / ready for the AI agent (amber), running (blue),
    AI agent finished: accept? (amber), done (green), redo (red). A block is 'waiting' only when all blocks
    before it are done. The AI agent's results come in with `workflow.py ... block <step> <id> --result`;
    only the operator's Accept turns them green."""

    COL = {"todo": ("#888780", "#F1EFE8", "#444441", "not started"),
           "waiting": ("#EF9F27", "#FAEEDA", "#633806", "waiting for you"),
           "ready_ai": ("#EF9F27", "#FAEEDA", "#633806", "ready: ask the AI agent"),
           "running": ("#378ADD", "#E6F1FB", "#0C447C", "running"),
           "review": ("#EF9F27", "#FAEEDA", "#633806", "AI agent finished: accept?"),
           "ai_wait": ("#EF9F27", "#FAEEDA", "#633806", "waiting for the AI agent"),
           "done": ("#639922", "#EAF3DE", "#27500A", "done"),
           "redo": ("#E24B4A", "#FCEBEB", "#791F1F", "redo")}

    def __init__(self, parent, cfg, sid, blocks, width=640, qgis_xy=None, strict_order=False, header=None,
                 features=None, viewers=None, step_sequence=False):
        """step_sequence (2026-12-12, operator: "it had sequence numbers to show what button to click next, in a
        sequence of the steps"): one numbered row under the Next line with every press of the step in order, the
        current one yellow with a black frame (the same look as a block's sequence row).
        strict_order (2026-12-04, the city DSM panels; operator: "previous blocks should all show green before
        the current block can work"): a block's work buttons (the widgets its body registered with header.lock(),
        Ask the AI agent, Mark done, Accept) stay disabled until every block before it is done (green); looking
        (Show in QGIS, reports, pictures) stays open. The flood panels keep the old behaviour."""
        super().__init__(parent)
        self.strict, self.header = strict_order, header
        self.step_sequence, self._seqrow = step_sequence, None
        self._use_reg, self.on_rerun = None, None          # the register (controller) and the panel's redraw
        self.on_toggle = None                              # 2026-12-14: f(block id, now open) - the picture follows the block
        KButton.PRESS_HOOK = self._pressed          # R-W1: the watchdog's record of every press
        self.after(500, self._wd_register)             # R-W4: opened, heartbeat, closed
        self.pending_approval = {}       # 2026-12-09: {approve block id: (folder, approve())} - approved by the operator,
        #                                  counted once the AI agent has finished the blocks before
        self.features = features        # 2026-12-04 (DSM): features(block_id) -> (label, command) under each block
        self._viewers = viewers         # 2026-12-07 (Cowork Panel Standard §3): the blocks' declared viewers
        operator_only(blocks)           # AN1 (2026-12-20): "never" blocks are the operator's
        self.wf, self.cfg, self.sid, self.defs, self.width = wf, cfg, sid, blocks, width
        self.qgis_xy, self.locked, self.states, self.rows = qgis_xy, False, {}, {}
        # 2026-12-10 (rows KIT_activation, operator "Yes, apply and switch"): every button of a step is switched on or
        # grey by the rules engine (role + state, the panel table); flood panels only (the DSM panels keep theirs)
        self.activation = _engine.activation_on(cfg)    # B15 / standard §6g: the one switch (rules_engine)
        if self.activation and header is not None:
            header.engine_owner = self
        self.head = ttk.Label(self, text="", font=("Segoe UI", 10, "bold"))
        self.head.pack(anchor="w")
        # 2026-12-09 (operator: "putting dark frame over the buttons that need attentions ... red means must do now"):
        # the Next line - what to press now, and where; a click opens that block (attention.py, _attend)
        self.next_lbl = tk.Label(self, text="", font=("Segoe UI", 10, "bold"), anchor="w", justify="left",
                                 wraplength=width - 20, cursor="hand2", padx=6, pady=3)
        self.next_lbl.pack(anchor="w", fill="x", pady=(2, 4))
        self.next_lbl.bind("<Button-1>", lambda ev: self._goto())
        self._attn = (None, None, None)                  # (block id, level, marked widget)
        self.seq_holder = tk.Frame(self)                 # the step's sequence row (step_sequence)
        self.seq_holder.pack(anchor="w", fill="x")
        leg = tk.Frame(self)
        leg.pack(anchor="w", pady=(0, 4))
        for k in ("todo", "waiting", "running", "done", "redo"):
            tk.Label(leg, text="■", fg=self.COL[k][0]).pack(side="left")
            tk.Label(leg, text={"waiting": "waiting for you / to accept"}.get(k, self.COL[k][3]),
                     fg="#555").pack(side="left", padx=(0, 10))
        stored = wf.blocks(cfg, sid)
        for b in blocks:
            self._row(b, stored.get(b["id"], {}))
        self.refresh()
        self.after(3000, self._tick)

    # ---------------------------------------------------------------- building
    def _row(self, b, e):
        r = {"def": b, "open": False, "built": False, "key": None, "auto_opened": False}
        fr = tk.Frame(self, highlightthickness=1, highlightbackground="#d0d0d0")
        fr.pack(fill="x", pady=2)
        r["frame"] = fr
        r["bar"] = tk.Frame(fr, width=7)
        r["bar"].pack(side="left", fill="y")
        inner = tk.Frame(fr)
        inner.pack(side="left", fill="both", expand=True, padx=6, pady=4)
        top = tk.Frame(inner)
        top.pack(fill="x")
        r["letter"] = tk.Label(top, text=f" {b['id']} ", font=("Segoe UI", 10, "bold"))
        r["letter"].pack(side="left")
        r["title"] = tk.Label(top, text=b["title"], font=("Segoe UI", 10, "bold"), anchor="w", cursor="hand2")
        r["title"].pack(side="left", padx=6)
        r["title"].bind("<Button-1>", lambda ev, i=b["id"]: self.toggle(i, by="operator"))   # OP3: the operator's own
        r["arrow"] = ttk.Button(top, text="▸ open", width=8, command=lambda i=b["id"]: self.toggle(i, by="operator"))
        r["arrow"].pack(side="right")
        dm, da = b.get("default", (False, True) if b.get("ai_recommended") else (True, True))
        r["me"] = tk.BooleanVar(value=e.get("me", dm))
        r["ai"] = tk.BooleanVar(value=e.get("ai", da) if b.get("ai", True) else False)
        r["cb_ai"] = ttk.Checkbutton(top, text="AI may do it" + (" (recommended)" if b.get("ai_recommended") else ""),
                                     variable=r["ai"],
                                     command=lambda i=b["id"]: self._ticks(i, "ai"))
        r["cb_me"] = ttk.Checkbutton(top, text="I do it", variable=r["me"],
                                     command=lambda i=b["id"]: self._ticks(i, "me"))
        r["cb_ai"].pack(side="right", padx=4)
        r["cb_me"].pack(side="right", padx=4)
        mid = tk.Frame(inner)
        mid.pack(fill="x")
        r["pill"] = tk.Label(mid, text="", font=("Segoe UI", 8), padx=6)
        r["pill"].pack(side="left", anchor="n")
        r["line"] = tk.Label(mid, text="", fg="#555", anchor="w", justify="left", wraplength=self.width - 170)
        r["line"].pack(side="left", fill="x", padx=6)
        r["body"] = tk.Frame(inner)
        if b.get("ai_recommended"):                       # 2026-12-06: the AI agent leads this block
            rb = tk.Frame(r["body"], bg="#FFF4C2", highlightthickness=1, highlightbackground="#E8C547")
            rb.pack(fill="x", pady=(4, 0))
            tk.Label(rb, text="Recommended: let the AI agent do it", bg="#FFF4C2", fg="#633806",
                     font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x", padx=6, pady=(3, 0))
            tk.Label(rb, text=b["ai_recommended"], bg="#FFF4C2", wraplength=self.width - 70, justify="left",
                     anchor="w").pack(fill="x", padx=6, pady=(0, 3))
        if b.get("why") or b.get("gives"):                # purpose and implication, first thing when opened
            info = tk.Frame(r["body"], bg="#eef3fb", highlightthickness=1, highlightbackground="#c6d6ee")
            info.pack(fill="x", pady=(4, 0))
            for head, key in (("Why this block", "why"), ("What it gives the next steps", "gives")):
                if b.get(key):
                    tk.Label(info, text=head, bg="#eef3fb", fg="#0C447C", font=("Segoe UI", 9, "bold"),
                             anchor="w").pack(fill="x", padx=6, pady=(3, 0))
                    tk.Label(info, text=b[key], bg="#eef3fb", wraplength=self.width - 70, justify="left",
                             anchor="w").pack(fill="x", padx=6, pady=(0, 3))
        if b.get("views") is not None:                   # 2026-12-07 (standard §3): the block's viewers, drawn
            try:                                          # by the base from its declaration (always open: looking)
                import viewer_actions as va
                va.views_row(r["body"], self.viewers(), b["views"]).pack(fill="x", pady=(4, 0))
            except Exception as ex:  # noqa: BLE001 - viewers never take the panel down
                tk.Label(r["body"], text=f"(viewers: {ex})", fg="#a33").pack(anchor="w")
        r["tools"] = tk.Frame(r["body"])
        r["tools"].pack(fill="x", pady=(4, 0))
        r["builds_upd"] = None
        if b.get("builds"):                              # 2026-12-08 (standard §3a): the block's builds, each with
            try:                                          # its run and view row, greyed out until built
                import viewer_actions as va
                bf, r["builds_upd"] = va.builds_frame(
                    r["tools"], self.viewers(), b["builds"], base=b.get("builds_base"),
                    lock=(self.header.lock if self.header is not None else None), width=self.width)
                bf.pack(fill="x")
            except Exception as ex:  # noqa: BLE001 - viewers never take the panel down
                tk.Label(r["tools"], text=f"(builds: {ex})", fg="#a33").pack(anchor="w")
        r["foot"] = tk.Frame(r["body"])
        r["foot"].pack(fill="x", pady=(4, 2))
        self.rows[b["id"]] = r

    def viewers(self):
        """The viewer adapter (common\\viewers\\viewer_actions.Viewers) for this workflow's config."""
        if self._viewers is None:
            import cowork_paths
            cowork_paths.setup(dsm=False)
            import viewer_actions as va
            self._viewers = va.Viewers(self.cfg, self.sid)
        return self._viewers

    def _ticks(self, bid, which):
        r = self.rows[bid]
        self.wf.set_block(self.cfg, self.sid, bid, me=bool(r["me"].get()), ai=bool(r["ai"].get()))
        if r[which].get() and not r["open"]:
            self.toggle(bid)
        else:
            self.refresh(force=True)

    def toggle(self, bid, refresh=True, by="panel"):
        """by 'operator' (a click on the block's title or arrow) or 'panel' (opened by the panel itself: the next block,
        the pointer's target). KIT rows OP3: the picture follows the operator's, not the panel's."""
        r = self.rows[bid]
        r["open"] = not r["open"]
        if r["open"]:
            if not r["built"] and r["def"].get("body"):
                try:                                       # 2026-12-09: a body that fails to build shows why
                    r["def"]["body"](r["tools"])           # (it left the block 'open' but empty)
                except Exception as ex:  # noqa: BLE001
                    tk.Label(r["tools"], text=f"(this block could not be drawn: {ex})", fg="#a33").pack(anchor="w")
                r["built"] = True
            r["body"].pack(fill="x")
            r["arrow"].config(text="▾ close")
        else:
            r["body"].pack_forget()
            r["arrow"].config(text="▸ open")
        if self.on_toggle:
            try:
                try:
                    self.on_toggle(bid, r["open"], by)
                except TypeError:                          # an older on_toggle(bid, now_open)
                    self.on_toggle(bid, r["open"])
            except Exception:  # noqa: BLE001 - the picture never stops a block
                pass
        if refresh:
            self.refresh(force=True)

    def open_results(self):
        """Cowork Panel Table T6 (2026-12-10): a step that declares 'ways' (report / viewer / chart) opens on its results
        when the panel opens, even when it is done - the operator sees the results before approving."""
        for b in self.defs:
            if b.get("ways") and self.states.get(b["id"]) not in (None, "todo", "locked") \
                    and not self.rows[b["id"]]["open"]:
                self.toggle(b["id"])

    def open_first_waiting(self):
        for b in self.defs:
            if self.states.get(b["id"]) in ("waiting", "review", "redo", "ready_ai"):
                if not self.rows[b["id"]]["open"]:
                    self.toggle(b["id"])
                return

    # ---------------------------------------------------------------- state
    def _tick(self):
        try:
            self.refresh()
        finally:
            self.after(3000, self._tick)

    def state_of(self, bid):
        return self.states.get(bid, "todo")

    def approvable(self, upto):
        """(ok, why, ai_left) for the Approve block `upto` (the Approve button standard, 2026-12-09): ok True when
        every block before it is done; "ai" when the blocks left are all the AI agent's to do ('AI may do it' ticked,
        'I do it' not; not waiting for your acceptance) - the approval then counts once it has finished them; False
        otherwise, why = what is missing. Never in reference mode."""
        if self.header is not None and getattr(self.header, "mode", "") == "reference":
            return False, "An approved step, opened to look back: 'Redo this step' to change it.", []
        left = []
        for b in self.defs:
            if b["id"] == upto:
                break
            if self.states.get(b["id"]) != "done":
                left.append(b)
        if not left:
            return True, "", []
        ai_left, mine = [], []
        for b in left:
            r = self.rows[b["id"]]
            st = self.states.get(b["id"])
            if (b.get("ai", True) and r["ai"].get() and not r["me"].get()
                    and st in ("todo", "ready_ai", "ai_wait", "running", "redo")):
                ai_left.append(b)
            else:
                mine.append(b)
        if not mine:
            return "ai", (f"Block{'s' if len(ai_left) > 1 else ''} {', '.join(b['id'] for b in ai_left)} left to the "
                          "AI agent: approve now and the approval counts once it has finished "
                          f"{'them' if len(ai_left) > 1 else 'it'}."), ai_left
        return False, (f"Not yet: block{'s' if len(mine) > 1 else ''} {', '.join(b['id'] for b in mine)} "
                       f"{'are' if len(mine) > 1 else 'is'} not done (green)" +
                       (" - waiting for you" if any(self.states.get(b['id']) in ("waiting", "review", "redo")
                                                    for b in mine) else "") + "."), ai_left

    def all_done(self, upto):
        """True when every block before `upto` is done."""
        for b in self.defs:
            if b["id"] == upto:
                return True
            if self.states.get(b["id"]) != "done":
                return False
        return True

    REG_EVERY_S = 10                 # the register is read again at most this often (in the background)

    def register(self, fresh=False):
        """The controller's rows (2026-12-08) for this workflow - every workflow since the dependency audit
        (2026-12-09; the DSM panels were left out because a cold read takes seconds). Read on a background thread:
        the panel uses the last rows and never waits (only the first read does); fresh=True (a forced refresh, after
        a job) starts a new read at once, shown at the next refresh (every 3 s)."""
        import threading
        if self._use_reg is None:
            try:
                import cowork_paths
                cowork_paths.setup(dsm=False)
                import controller  # noqa: F401
                self._use_reg = True
            except Exception:  # noqa: BLE001
                self._use_reg = False
        if not self._use_reg:
            return {}
        c = getattr(self, "_reg_cache", None)            # (time, rows)

        def read():
            try:
                import controller
                rows = controller.status(self.cfg)
            except Exception:  # noqa: BLE001
                rows = {}
            self._reg_cache = (time.time(), rows)
            self._reg_thread = None
        if c is None:                                   # the first read waits (once per panel)
            read()
            return self._reg_cache[1]
        if (fresh or time.time() - c[0] > self.REG_EVERY_S) and getattr(self, "_reg_thread", None) is None:
            self._reg_thread = threading.Thread(target=read, daemon=True)
            self._reg_thread.start()
        return c[1]

    def refresh(self, force=False):
        """BS1 (rows KIT_status_script_rows.md, 2026-12-20): the states come from block_status.evaluate - the one
        calculation the command line, the after-run report and the checks use too; this only draws the answer."""
        from cowork_ui import block_status as _bs
        reg = self.register(fresh=force)
        stored = self.wf.blocks(self.cfg, self.sid)
        con = self.wf.agent_connected(self.cfg)
        ticks = {b["id"]: (self.rows[b["id"]]["me"].get(), self.rows[b["id"]]["ai"].get()) for b in self.defs}
        try:
            res = _bs.evaluate(self.wf, self.cfg, self.sid, self.defs, stored, reg, ticks=ticks, strict=self.strict,
                               job=getattr(self, "job", None), approved=self._approved(),
                               approval_stale=self.approval_stale, workflow_id=self._workflow(), states=self.states,
                               connected=con)
        except Exception as ex:  # noqa: BLE001 - the panel never stops; it says so
            res = [dict(bid=b["id"], title=b["title"], st="todo", line=f"(could not work out the state: {ex})",
                        line_shown=None, label=self.COL["todo"][3], own_accept=False, not_connected=False, prov=0,
                        seq=None, decided=([], []), gated=[], ask_disagreement=None, live=[],
                        entry=stored.get(b["id"], {})) for b in self.defs]
        pal = getattr(self.wf.DEF, "PALETTE", None) if self.strict else None
        n_done = 0
        for b, x in zip(self.defs, res):
            bid, r = b["id"], self.rows[b["id"]]
            st, line, e, live = x["st"], x["line"], x["entry"], x["live"]
            r["gated"] = list(x["gated"])
            if x.get("ask_disagreement"):
                self._ask_disagreement(b, x["ask_disagreement"])
            r["seq"], r["prov"], r["decided"] = x["seq"], x["prov"], x["decided"]
            r["own_accept"] = x["own_accept"]
            r["reg_rows"] = reg
            self.states[bid] = st
            if r.get("builds_upd"):
                try:
                    r["builds_upd"](gated=list(r["gated"]) or None)
                except Exception:  # noqa: BLE001
                    pass
            n_done += st == "done"
            col, light, dark, _l = self.COL[st]
            label = x["label"]
            if pal and st == "done" and r["prov"]:            # R-S11: done, with provisional decisions (purple)
                col, light, dark = pal["purple"][:3]
            if x["not_connected"]:
                col, light, dark = "#E24B4A", "#FCEBEB", "#791F1F"
            r["bar"].config(bg=col)
            r["letter"].config(bg=light, fg=dark)
            r["pill"].config(text=label, bg=light, fg=dark)
            r["line"].config(text=line)
            if not b.get("me", True):
                r["cb_me"].config(state="disabled")
            if not b.get("ai", True):
                r["cb_ai"].config(state="disabled", text="AI: never (always yours)")
            if st == "review" and not r["open"] and not r["auto_opened"]:
                r["auto_opened"] = True
                self.toggle(bid, refresh=False)
            if x.get("line_shown"):                        # R-S15: locked until ... is green
                r["line"].config(text=x["line_shown"])
            key = (st, r["me"].get(), r["ai"].get(), e.get("by"), e.get("result"), self.locked, bool(live),
                   tuple(r["gated"]), r.get("prov"), r["own_accept"])
            if r["open"] and (force or key != r["key"]):
                r["key"] = key
                self._footer(b, r, st, e, live)
            self._gate(r)
        self._waiting_mode()                               # rows KIT activation section 11, W1 / W4
        if self.strict:                                    # 2026-12-04: what the panel shows, for the overview
            shown = {b["id"]: self.states[b["id"]] for b in self.defs}
            labels_ = self._button_labels()
            if shown != getattr(self, "_shown", None) or labels_ != getattr(self, "_shown_labels", None):
                states_changed = shown != getattr(self, "_shown", None)
                self._shown, self._shown_labels = shown, labels_
                if self.on_rerun and states_changed:       # 2026-12-08: the picture follows the bars
                    try:
                        self.on_rerun()
                    except Exception:  # noqa: BLE001
                        pass
                try:
                    p_ = os.path.join(os.path.dirname(self.wf.blocks_path(self.cfg, self.sid)), "blocks_shown.json")
                    # 2026-12-15 (audit S8 / S14 '?'): a block's buttons exist only once it was opened; keep the last
                    # recorded labels of a block that is not built now, for the same states
                    try:
                        old_ = json.load(open(p_, encoding="utf-8"))
                    except (OSError, ValueError):
                        old_ = {}
                    mode_ = getattr(self.header, "mode", "") if self.header is not None else ""
                    merged_ = (dict(old_.get("buttons") or {}) if old_.get("states") == shown
                               and old_.get("mode", "") == mode_ else {})        # W11 (KIT activation, 2026-12-18): same states and mode
                    merged_.update(labels_)
                    with open(p_, "w", encoding="utf-8") as fh:
                        json.dump({"date": time.strftime("%Y-%m-%d %H:%M"), "states": shown,
                               "gated": {b["id"]: list(self.rows[b["id"]].get("gated") or []) for b in self.defs},
                               "mode": getattr(self.header, "mode", "") if self.header is not None else "",
                                   "titles": {b["id"]: b["title"] for b in self.defs},
                                   "buttons": merged_,
                                   "grey": dict(getattr(self, "_grey_labels", {}) or {})}, fh, indent=1)   # AD11
                except OSError:
                    pass
        for up_, (fold_, cmd_) in list(self.pending_approval.items()):
            pp_ = os.path.join(fold_, "approval_pending.json")
            if not os.path.exists(pp_):
                self.pending_approval.pop(up_, None)
            elif self.all_done(up_):                  # the AI agent has finished: the operator's approval counts
                self.pending_approval.pop(up_, None)
                try:
                    os.replace(pp_, pp_.replace(".json", "_done.json"))
                except OSError:
                    pass
                self.after(200, cmd_)
        try:
            self._attend(reg)
        except Exception:  # noqa: BLE001 - the attention layer never takes the panel down
            pass
        try:
            self._step_seq(reg)
        except Exception:  # noqa: BLE001 - never takes the panel down
            pass
        self._watch(con)
        # 2026-12-10 (table T10, F5 rows P7): a locked step is not waiting for you - it waits for the step before it
        waiting = [b["id"] for b in self.defs if self.states[b["id"]] in ("waiting", "review", "redo")
                   and not self.rows[b["id"]].get("gated")]
        self.head.config(text=f"{n_done} of {len(self.defs)} done" + (f"  ·  waiting for you: {', '.join(waiting)}"
                                                                      if waiting else ""))

    # ---------------------------------------------------------------- the watchdog's record (R-W1, R-W2)
    def _events_dir(self):
        return os.path.dirname(self.wf.blocks_path(self.cfg, self.sid))

    def _watch(self, connected):
        """R-W2: write an 'issue' event when the panel disagrees with itself, a 'clear' when it stops (once each)."""
        if not self.strict or not getattr(self, "_wd_live", False):
            return                      # only a panel that is really open (its main loop ran _wd_register) is watched:
        try:                            # the checks (situations, dry run) build panels without opening them
            from . import panel_events as ev
            rows = []
            for b in self.defs:
                r = self.rows[b["id"]]
                sq = r.get("seq") or {}
                btns = [(str(w.cget("text")).strip(), str(w.cget("state")) != "disabled")
                        for w in _all_buttons(r["frame"])] if r.get("frame") is not None else []
                rows.append(dict(bid=b["id"], st=self.states.get(b["id"]), gated=r.get("gated"), wanted=sq.get("wanted"),
                                 buttons=btns, connected=connected, ai_ticked=bool(r["ai"].get())))
            seen = ev.issues(rows)
            prev = getattr(self, "_issues_seen", {})
            self._issues_seen = seen
            now = {k: t for k, t in seen.items() if k in prev}   # an issue must hold on two redraws (a block still being drawn is not one)
            old = getattr(self, "_issues", {})
            for k, t in now.items():
                if k not in old:
                    ev.log(self._events_dir(), "issue", step=self.sid, key=k, text=t)
            for k, t in old.items():
                if k not in now:
                    ev.log(self._events_dir(), "clear", step=self.sid, key=k, text=t)
            self._issues = now
        except Exception:  # noqa: BLE001 - the watchdog's record never takes the panel down
            pass

    def _wd_register(self):
        """R-W4: 'open' event + heartbeat while the panel lives; 'close' event when its window is destroyed."""
        try:
            from . import panel_events as ev
            ev.register(self.winfo_toplevel(), self.after, self._events_dir(), self.sid)
            self._wd_live = True
        except Exception:  # noqa: BLE001 - the watchdog's record never takes the panel down
            pass

    def _pressed(self, label):
        """R-W1: one 'press' event per button press, with the states and what the sequence wanted."""
        try:
            from . import panel_events as ev
            wanted = {b["id"]: (self.rows[b["id"]].get("seq") or {}).get("wanted") for b in self.defs}
            hit = [k for k, w in wanted.items() if w and str(label).strip().lower().startswith(str(w).lower())]
            ev.log(self._events_dir(), "press", step=self.sid, button=str(label), block=hit[0] if hit else "",
                   expected=bool(hit), states=dict(self.states), wanted={k: v for k, v in wanted.items() if v})
        except Exception:  # noqa: BLE001
            pass

    def _waiting_mode(self):
        """Rows KIT activation section 11 (operator, 2026-12-15: "There is no active button for me to accept the block. I
        notice that this happens a lot"). W1: an approved step with a block waiting for the operator (the AI agent's
        result to accept, state 'review') is not looked back at - it switches itself to work mode, with the note.
        W4: when every block is green again (and the approval still holds), it goes back to reference by itself."""
        h = self.header
        if h is None:
            return
        try:
            wait = [b["id"] for b in self.defs if self.states.get(b["id"]) == "review"]
            approved = os.path.exists(os.path.join(os.path.dirname(self.wf.blocks_path(self.cfg, self.sid)),
                                                   "approval.json"))
            mine = getattr(h, "_waiting", False)
            if wait and approved and (h.mode == "reference" or (h.mode == "work" and (mine or not h.note))):
                note = (f"WAITING FOR YOU: block {', '.join(wait)} - the AI agent's result to accept (Accept in the "
                        f"block). The approval stays.")
                if h.mode != "work" or h.note != note:
                    h.mode, h.note, h._waiting = "work", note, True
                    h.apply()
            elif mine and not wait:
                h._waiting, h.note = False, ""
                stale = self.approval_stale()
                if stale:                            # W7: results changed - the existing rule says so
                    h.note = "NOT APPROVED ANY MORE: its results changed after the approval - approve it again"
                elif all(self.states.get(b["id"]) == "done" for b in self.defs):
                    h.mode = "reference"
                h.apply()
            elif str(h.note or "").startswith("NOT APPROVED ANY MORE") and approved and not self.approval_stale():
                h.note = ""                          # W10 (KIT activation, 2026-12-18): approved again - the stale note goes
                if all(self.states.get(b["id"]) == "done" for b in self.defs):
                    h.mode = "reference"
                h.apply()
        except Exception:  # noqa: BLE001 - never takes the panel down
            pass

    def _accept_after(self, b, e, reg):
        """BS1: block_status.accept_after (kept for callers)."""
        from cowork_ui import block_status as _bs
        return _bs.accept_after(self.wf, self.cfg, self.sid, b, e, reg)

    def approval_stale(self, reg=None):
        """'' when the step's approval.json still holds, else why not (controller.approval_stale). An approved step
        whose results changed after the approval is not approved any more: no 'Redo this step' - the panel switches
        itself to work mode and its Approve block asks for the approval again."""
        try:
            import controller
            p = os.path.join(os.path.dirname(self.wf.blocks_path(self.cfg, self.sid)), "approval.json")
            why = controller.approval_stale(reg if reg is not None else self.register(), self.sid, p)
        except Exception:  # noqa: BLE001
            why = ""
        h = self.header
        if why and h is not None and getattr(h, "mode", "") == "reference":
            h.mode, h.note = "work", "NOT APPROVED ANY MORE: its results changed after the approval - approve it again"
            h.apply()
        return why

    # ---------------------------------------------------------------- attention (2026-12-09, attention.py)
    def _target(self, reg, skip_pointer=False):
        """(block id or '__redo__' or None, level 'now' / 'next' / 'ai' / None, the button label wanted, the Next
        line). One target per panel, decided by the rules engine (R-T1-R-T10 in the panel table's order)."""
        t = _engine.target(self._pctx(reg, skip_pointer))
        self._seq_target = t["seq_target"]
        self._decided_target = (t["rules"], t["exceptions"])
        return t["block"], t["level"], t["wanted"], t["text"]

    def _pctx(self, reg, skip_pointer=False):
        """The panel's inputs for the engine's target rules."""
        A = _attention()
        ref = self.header is not None and getattr(self.header, "mode", "") == "reference"
        steps = []
        for b in self.defs:
            bid = b["id"]
            r = self.rows[bid]

            def how(bid=bid):
                h_ = None
                try:
                    for a_ in self._ctl().block_artifacts(reg or {}, self.sid, bid):
                        if a_["state"] != "current":
                            h_ = h_ or A.quoted(a_.get("how", ""))
                except Exception:  # noqa: BLE001
                    pass
                return h_
            steps.append(dict(bid=bid, title=b["title"], st=self.states.get(bid), gated=r.get("gated"),
                              seq=r.get("seq"), ai_on=r["ai"].get() and b.get("ai", True), next=b.get("next"),
                              how=how, line=r["line"].cget("text") or "", prov=r.get("prov"),
                              own=bool(r.get("own_accept"))))
        return _engine.Ctx(sid=self.sid, place={"workflow": self._workflow(), "block": self.sid}, ref=ref,
                           pointer=A.hints(self.wf.agent_dir(self.cfg)).get(self.sid), skip_pointer=skip_pointer,
                           steps=steps)

    def _workflow(self):
        if getattr(self, "_wf_id", None) is None:
            self._wf_id = _engine.workflow_of(self.cfg)
        return self._wf_id

    @staticmethod
    def _ctl():
        import controller
        return controller

    def _button_labels(self):
        """2026-12-10: the enabled buttons each drawn block shows (blocks_shown.json 'buttons'), so the AI agent's
        `point` can refuse a button the block does not have (a stale pointer framed nothing)."""
        A, out = _attention(), {}
        hold = {"grey": []}

        def walk(w, acc):
            for c in w.winfo_children():
                try:
                    if c.winfo_class() in ("Button", "Menubutton", "TButton") and str(c.cget("state")) != "disabled":
                        acc.append(A.label_of(c))
                    elif c.winfo_class() in ("Button", "TButton"):              # AD11: the grey ones too
                        hold["grey"].append(A.label_of(c))
                    elif hasattr(c, "refresh") and hasattr(c, "button"):     # an Approve box
                        acc.append(A.label_of(c))
                except Exception:  # noqa: BLE001
                    pass
                walk(c, acc)
        grey = {}
        for bid, r in self.rows.items():
            if r.get("built") or r["open"]:
                acc, hold["grey"] = [], []
                walk(r["body"], acc)
                out[bid] = [x for x in acc if x]
                grey[bid] = [x for x in hold["grey"] if x]
        self._grey_labels = grey
        return out

    def _ask_disagreement(self, b, check_line):
        """2026-12-10: a block whose own check says 'redo' while the register says its results are current - the AI
        agent is asked once per disagreement (same check line) to look and post its finding for Accept."""
        key = "Check disagreement: " + check_line[:160]
        try:
            if any(key in (q.get("action") or "") for q in self.wf.block_requests(self.cfg, self.sid, b["id"])):
                return
            self.wf.request_agent(self.cfg, self.sid, f"Block {b['id']}) {b['title']}: {key} - the status register "
                                  "says the block's results are current. Find which is right, fix the check or rerun, "
                                  "and post the finding for the operator's Accept.", "this block only",
                                  "Asked by the panel (register and block check disagree).", block=b["id"])
        except Exception:  # noqa: BLE001 - never stops the panel
            pass

    AI_STEPS = ("Ask the AI agent to do it", "it works (blue)", "Accept / Send back")

    def _ai_sequence(self, f, st, live):
        """2026-12-09 (operator: "the sequence of buttons should be part of the standard when I click on AI may do it.
        ie. show what to click in sequence in the panel step"): the clicks of a block left to the AI agent, the
        current one highlighted, the ones before ticked (Cowork Panel Standard §6c). Drawn by sequence_row (one look
        for every sequence, rows F4 13 Q7)."""
        cur = 2 if st == "review" else (1 if (live or st in ("running", "ai_wait")) else 0)
        sequence_row(f, {"items": list(self.AI_STEPS), "cur": cur}, title="With the AI agent:")

    def _second(self, first):
        """R-T11 (rules engine): a purple block (done, with provisional decisions) as an optional second target."""
        return _engine.second(self._pctx(None, True), first)

    def _step_seq(self, reg):
        """The step's presses in order, over all its blocks (a build with a run button is a press, the Approve block the
        last one): done ones ticked, the first not done is the current one."""
        if not self.step_sequence:
            return
        import viewer_actions as va
        items, states = [], []
        for b in self.defs:
            runs = [x for x in (b.get("builds") or []) if x.get("run")]
            for k, x in enumerate(runs):
                items.append(x.get("seq") or x["run"][0][0])
                try:
                    st = va.build_state(x, reg, self.cfg)[0]
                except Exception:  # noqa: BLE001
                    st = "todo"
                if k == len(runs) - 1 and st == "done" and self.states.get(b["id"], "todo") != "done":
                    st = "todo"           # its last press is not the end of the block: the block still waits (same target as the Next line)
                states.append(st)
            if b["title"].lower().startswith("approve"):
                items.append(b["title"])
                states.append(self.states.get(b["id"], "todo"))
            elif not runs and b.get("check"):
                # a block the operator works in without a build (a review list, a decision): in the order too
                # (as built 2026-12-15, N1b: "Decide the segments / structures" were missing from the strip)
                import re as _re
                items.append(b.get("seq") or _re.sub(r"^\d+\s+", "", b["title"]))
                states.append(self.states.get(b["id"], "todo"))
        cur = next((i for i, st in enumerate(states) if st != "done"), len(items))
        sig = (tuple(items), cur)
        if sig == self._seqrow:
            return
        self._seqrow = sig
        for w in self.seq_holder.winfo_children():
            w.destroy()
        if len(items) >= 2:
            sequence_row(self.seq_holder, {"items": items, "cur": cur}, title="Steps, in this order:", per_line=3)

    def _attend(self, reg):
        A = _attention()
        bid, level, wanted, text = self._target(reg)
        sec = self._second(bid)
        if sec and bid is None:                          # nothing else to do: the purple block is the target
            bid, level, wanted, text = sec
            sec = None
        w = None
        if bid == "__redo__":
            w = getattr(self.header, "redo_btn", None)
        elif bid and level:
            r = self.rows[bid]
            if not r["open"] and r.get("attn_opened") != (bid, level, wanted):
                r["attn_opened"] = (bid, level, wanted)     # open the target block once (the operator may close it)
                self.toggle(bid, refresh=False)
            if r["open"]:
                bs = A.buttons_in(r["body"])
                w = A.find(bs, wanted)
                g_ = A.find(_all_buttons(r["body"]), wanted) if (w is None and wanted) else None
                if g_ is not None and getattr(g_, "_engine_why", ""):   # B4: the button is there, grey - say why
                    text += f" ('{A.label_of(g_)}' is grey: {g_._engine_why})"
                elif w is None and getattr(self, "_seq_target", False):   # rows F4 13 Q4: the sequence's button
                    if r.get("built") and bs:                            # or none (said only once the body is
                        text += f" (the button '{wanted}' is not shown in block {bid}: tell the AI agent)"   # drawn)
                elif w is None and level != "ai":           # a pointer frames only the button it names (2026-12-09:
                    #                                         'Accept' absent framed 'Make the frontier lines')
                    #                                         the block's main button: run, then approve, then any
                    def bg(x):                              # button that is not looking / moving
                        x = getattr(x, "button", x)
                        return getattr(x, "_attn_orig", {}).get("bg") or str(x.cget("bg"))
                    order_ = ((BTN["approve"][0], BTN["run"][0], None) if not r["def"].get("ai", True)
                              else (BTN["run"][0], BTN["approve"][0], None))    # R-A11: an operator-only block's
                    for want in order_:                                          # own Accept first (2026-12-20)
                        w = next((x for x in bs if (hasattr(x, "refresh") and want is None) or
                                  (want and bg(x) == want) or
                                  (want is None and bg(x) not in (BTN["look"][0], BTN["move"][0], BTN["qgis"][0],
                                                                 BTN["features"][0]))), None)
                        if w is not None:
                            break
                    if w is None:                           # a block still done in an earlier panel: that panel
                        w = A.find(bs, "Open the earlier panel")
                if w is not None and getattr(w, "_engine_why", ""):   # B4: never frame a grey button
                    text += f" ('{A.label_of(w)}' is grey: {w._engine_why})"
                    w = None
                if w is not None and not wanted:
                    text += f": press '{A.label_of(w)}'"
                if w is None and level == "ai" and bs:      # 2026-12-10: the button the AI agent named is not
                    stale_ = (f"(The AI agent's pointer no longer applies: '{wanted}' is not in block {bid} now.)")
                    bid, level, wanted, text = self._target(reg, skip_pointer=True)   # there: the block's own
                    text = text + chr(10) + stale_                                     # target instead
                    if bid in self.rows and level and self.rows[bid]["open"]:
                        bs = A.buttons_in(self.rows[bid]["body"])
                        w = A.find(bs, wanted) if wanted else None
                        if w is None:
                            w = next((x for x in bs if hasattr(x, "refresh") or
                                      str(getattr(x, "_attn_orig", {}).get("bg") or x.cget("bg")) == BTN["run"][0]),
                                     None)
        w2 = None
        if sec:
            r2 = self.rows[sec[0]]
            if not r2["open"] and r2.get("attn_opened") != sec[:3]:
                r2["attn_opened"] = sec[:3]
                self.toggle(sec[0], refresh=False)
            if r2["open"]:
                w2 = A.find(A.buttons_in(r2["body"]), sec[2])
            text += chr(10) + sec[3]
        for old in (self._attn[2], getattr(self, "_attn2", None)):
            if old is not None and old is not w and old is not w2:
                A.mark(old, None)
        if w is not None:
            A.mark(w, level)
        if w2 is not None:
            A.mark(w2, "next")
        self._attn, self._attn2 = (bid, level, w), w2
        for i, r in self.rows.items():                     # the target block's frame follows the level
            fr = r.get("frame")
            if fr is not None:
                c = ({"now": A.NOW[0], "next": A.FRAME, "ai": A.AI}.get(level) if i == bid else
                     (A.AI if sec and i == sec[0] else None))
                fr.config(highlightthickness=3 if c else 1, highlightbackground=c or "#d0d0d0")
        fg, bg = {"now": ("#ffffff", A.NOW[0]), "next": ("#111111", "#fff4c2"), "ai": ("#ffffff", A.AI)}.get(
            level, ("#444444", "#eeeeee"))
        if self.next_lbl.cget("text") != text or self.next_lbl.cget("bg") != bg:
            self.next_lbl.config(text=text, fg=fg, bg=bg)

    def _goto(self):
        bid = self._attn[0]
        if bid in self.rows and not self.rows[bid]["open"]:
            self.toggle(bid)
        w = self._attn[2]
        try:
            if w is not None:
                getattr(w, "button", w).focus_set()
        except Exception:  # noqa: BLE001
            pass

    # ---------------------------------------------------------------- activation by role (rules engine R-A1-A10)
    def _activate(self, r):
        """Switch every button of the step on or grey by the rules engine's answer; the reason on hover. What the
        panel's own code asks (a view with nothing to show yet) is kept: on only when both say on."""
        if not r.get("built") and not r.get("foot"):
            return
        b = r["def"]
        bid = b["id"]
        dec = (r.get("decided") or ([], []))[0]
        before = next((x["id"] for x in self.defs[:self.defs.index(b)] if self.states.get(x["id"]) != "done"), None)
        ref = self.header is not None and getattr(self.header, "mode", "") == "reference"
        st = self.states.get(bid)
        ans = _engine.activation(dict(bid=bid, st=st, gated=r.get("gated"), prov=r.get("prov"),
                                      line=r["line"].cget("text"), disagree="R-S4" in dec,
                                      set_aside="R-S7" in dec and st == "todo", before=before, seq=r.get("seq"),
                                      results=bool(b.get("results_seq")),
                                      operator_only=(not b.get("ai", True) and accept_exempt(b) == "its own Accept")), ref=ref)   # R-A11
        runs = {}
        for x in (b.get("builds") or []):
            for lab, _fn in (x.get("run") or []):
                try:
                    import viewer_actions as va
                    runs[lab] = va.run_permission(x, r.get("reg_rows"), self.cfg)
                except Exception:  # noqa: BLE001
                    runs[lab] = (True, "")
        r["activation"] = ans
        for w in _all_buttons(r["frame"]):
            try:
                label = str(w.cget("text")).strip()
            except tk.TclError:
                continue
            if not label or label[0] in "▸▾":
                continue
            _own_state(w)
            v = _engine.button_state(ans, label, role="run" if label in runs else _engine.declared_role(w),
                                     run_perm=runs.get(label),
                                     results_line=bool(b.get("results_seq")) and _engine.in_results_line(label),
                                     seq=r.get("seq"), owner_off=w._owner_state == "disabled")
            if v is None:                                # R-A8: the Approve box decides
                continue
            on = v[0] and w._owner_state != "disabled"
            why = v[1] if not v[0] else ("" if on else "")
            want = "normal" if on else "disabled"
            if str(w.cget("state")) != want:
                w._engine_setting = True
                try:
                    type(w).configure(w, state=want)
                finally:
                    w._engine_setting = False
            w._engine_why = why
            _tip(w, why)

    def _gate(self, r):
        """strict_order: the work widgets inside this block's body follow the gate (and the header's lock)."""
        if getattr(self, "activation", False):        # the rules engine does it (R-A3, R-A5)
            self._activate(r)
            return
        if not self.strict or self.header is None or not r.get("built"):
            return
        path = str(r["tools"])
        want = "disabled" if (r["gated"] or self.header.mode == "reference") else "normal"
        for w in self.header.locked:                   # every refresh: the header's apply() may have reset them
            try:
                if str(w).startswith(path + "."):
                    self.header._set_state(w, want)
            except tk.TclError:
                pass

    # ---------------------------------------------------------------- the buttons under a block
    def _footer(self, b, r, st, e, live):
        for w in r["foot"].winfo_children():
            w.destroy()
        old2 = r.pop("foot2", None)                  # rows KIT activation section 11 W8: the line under the list
        if old2 is not None:
            try:
                old2.destroy()
            except tk.TclError:
                pass
        f = r["foot"]
        try:                       # 2026-12-10 (operator: F4 d's Accept was under a long body, out of sight): the
            if st == "review":     # AI agent's answer and Accept / Send back come first; else under the tools
                f.pack_configure(before=r["tools"])
            else:
                f.pack_configure(after=r["tools"])
        except tk.TclError:
            pass
        dis = "disabled" if (self.locked or r.get("gated")) else "normal"
        if self.features:                    # 2026-12-04: the HEC-RAS features so far, under every block
            try:
                lab, cmd = self.features(b["id"])
                kbutton(f, lab, "features", cmd).pack(anchor="w", pady=(0, 3))
            except Exception:  # noqa: BLE001 - never stops the block
                pass
        sq_ = r.get("seq")
        old_sf = r.pop("seqf", None)
        if old_sf is not None:
            try:
                old_sf.destroy()
            except tk.TclError:
                pass
        if sq_ and len(sq_["items"]) >= 2:                # rows F4 section 13 Q1: one row, one target (§6c), at the
            try:                                          # top of the step (screen check 13:52: it sat at the bottom)
                sf = tk.Frame(r["tools"].master)
                sf.pack(fill="x", before=f if st == "review" else r["tools"])
                r["seqf"] = sf
                sequence_row(sf, sq_)
            except Exception:  # noqa: BLE001 - never stops the panel
                pass
        elif (b.get("ai", True) and r["ai"].get() and st != "done" and not r.get("own_accept")
                and not b["title"].lower().startswith("approve")):
            self._ai_sequence(f, st, bool(live))
        if st == "review" and r.get("own_accept"):         # AD4 (R-S16): the operator's own action waits for an
            tk.Label(f, text="Done: look at the result (the viewers below), then press Accept. The AI agent presses "  # Accept
                     "it only when you tell it to, as the operator.", wraplength=self.width - 60, justify="left",
                     anchor="w").pack(fill="x")
            row = ttk.Frame(f)
            row.pack(fill="x", pady=2)
            acc = (kbutton(row, "Accept", "approve", lambda: self._accept(b), state="disabled" if (
                self.locked or r.get("gated")) else "normal") if self.strict else
                   ttk.Button(row, text="Accept", command=lambda: self._accept(b),
                              state="disabled" if (self.locked or r.get("gated")) else "normal"))
            acc.pack(side="left", padx=4)
            if _has_list(r["tools"]) or _has_inputs(r["tools"]):      # W12: again at the foot, same state
                try:
                    f2 = tk.Frame(r["tools"].master)
                    f2.pack(fill="x", after=r["tools"], pady=(4, 2))
                    r["foot2"] = f2
                    tk.Label(f2, text="Your action (at the top of this block): ", font=("Segoe UI", 9),
                             anchor="w").pack(side="left")
                    st_ = "disabled" if (self.locked or r.get("gated")) else "normal"
                    (kbutton(f2, "Accept", "approve", lambda: self._accept(b), state=st_) if self.strict else
                     ttk.Button(f2, text="Accept", command=lambda: self._accept(b), state=st_)).pack(side="left", padx=4)
                except tk.TclError:
                    pass
            self._rerun_buttons(lambda p_, t_, k_, c_, state="normal": (
                kbutton(p_, t_, k_, c_, state=state) if self.strict else ttk.Button(p_, text=t_, command=c_,
                                                                                   state=state)), row, b, r,
                "disabled" if (self.locked or r.get("gated")) else "normal")
            return
        if st == "review":
            tk.Label(f, text=e.get("result", ""), wraplength=self.width - 60, justify="left", anchor="w"
                     ).pack(fill="x")
            if e.get("verdict"):
                tk.Label(f, text="Verdict: " + e["verdict"], font=("Segoe UI", 9, "bold"), wraplength=self.width - 60,
                         justify="left", anchor="w").pack(fill="x")
        row = ttk.Frame(f)
        row.pack(fill="x", pady=2)

        def B(parent, text, kind, command, state="normal"):     # strict (DSM): the job's colour (BTN)
            if self.strict:
                return kbutton(parent, text, kind, command, state=state)
            return ttk.Button(parent, text=text, command=command, state=state)
        if st == "review":
            if e.get("pictures"):
                B(row, "Pictures", "look", lambda: os.startfile(e["pictures"])).pack(side="left")
            if e.get("layers"):
                B(row, "Show in QGIS", "look", lambda: self._qgis(e["layers"], b)).pack(side="left", padx=4)
            B(row, "Accept", "approve", lambda: self._accept(b), dis).pack(side="left", padx=4)
            B(row, "Send back with a note...", "move", lambda: self._send_back(b), dis).pack(side="left", padx=4)
            if _has_list(r["tools"]) or _has_inputs(r["tools"]):   # W8 (2026-12-15, D1 f) / W12 (2026-12-21, F6 a): a review list or an edit box pushes the Accept out of
                try:                                 # sight: the same two buttons again where the list ends
                    f2 = tk.Frame(r["tools"].master)
                    f2.pack(fill="x", after=r["tools"], pady=(4, 2))
                    r["foot2"] = f2
                    tk.Label(f2, text="The AI agent's result (at the top of this block): ", font=("Segoe UI", 9),
                             anchor="w").pack(side="left")
                    B(f2, "Accept", "approve", lambda: self._accept(b), dis).pack(side="left", padx=4)
                    B(f2, "Send back with a note...", "move", lambda: self._send_back(b), dis).pack(side="left", padx=4)
                except tk.TclError:
                    pass
            return
        if live:
            B(row, "Stop the AI agent on this", "ai", lambda: [self.wf.set_request(self.cfg, q["id"], status="revoked",
                                                            result="stopped by the operator") for q in live], dis).pack(side="left")
            self._grey_accept(B, row, b, r, st, e, "the AI agent is working on it")
            return
        sq_ = r.get("seq")
        if sq_ and sq_.get("wanted") == "Accept" and st in ("waiting", "redo"):   # Accept (the review read or skipped)
            B(row, "Accept", "approve", lambda: self._accept(b), dis).pack(side="left", padx=(0, 6))
        else:
            self._grey_accept(B, row, b, r, st, e)       # AD10: the Accept is always there
        ai_ok = b.get("ai", True) and r["ai"].get()
        if ai_ok and st != "done" and not (sq_ and len(sq_["items"]) >= 2):
            B(row, "Ask the AI agent to do it...", "ai", lambda: self._ask(b, "do"), dis).pack(side="left", padx=(0, 6))
        if b.get("manual") and st != "done":          # the operator can always finish a review block
            B(row, "Mark done", "approve", lambda: self._mark(b), dis).pack(side="left", padx=(0, 6))
        if st == "done" and (b.get("manual") or e.get("by") == "agent"):
            B(row, "Reopen", "move", lambda: self._reopen(b), dis).pack(side="left", padx=(0, 6))
        if st == "done" and r.get("prov") and b.get("ai", True) and r["ai"].get():   # 2026-12-09 (operator: "I
            n_ = r["prov"]                         # marked AI do it, but no button tells me how to get it done"): a
            B(row, f"Ask the AI agent to go through the {n_} provisional decision{'s' if n_ > 1 else ''}...", "ai",
              lambda: self._ask(b, "check", note=(                       # purple block - the AI agent reviews its
                  f"Go through the {n_} provisional decision(s) of this block (the AI agent's marks): for each, keep "
                  "or change the suggestion with the reason, and say which the operator should agree to (Mark all "
                  "shown > Agree with the suggestion) and which to look at first.")), dis).pack(side="left",
                                                                                                 padx=(0, 6))
        elif st == "done" and b.get("ai", True) and e.get("by") != "agent":
            B(row, "Ask the AI agent to check this...", "ai", lambda: self._ask(b, "check"), dis).pack(side="left", padx=(0, 6))
        self._rerun_buttons(B, row, b, r, dis)

    def _grey_accept(self, B, row, b, r, st, e, why=None):
        """AD10 (rows KIT_accept_rows.md): an acting block that is not exempt always shows its Accept - grey here
        (it is active only in 'to accept'), with what comes first beside it. AD10b (2026-12-21): a results-sequence
        block too, until its sequence reaches the Accept (F5 d drew none)."""
        ex_ = accept_exempt(b)
        sq_ = r.get("seq") if b.get("results_seq") else None
        if ex_ and not (sq_ and ex_.startswith("its results sequence")):
            return
        try:
            if not self._ctl().block_artifacts(r.get("reg_rows") or {}, self.sid, b["id"]):
                return                                  # no action the panel can see (audit S16 says so)
        except Exception:  # noqa: BLE001
            return
        if why is None and sq_ and sq_.get("wanted") and st != "done":      # AD10b: the sequence's next press first
            why = f"first: {sq_['wanted']}" + (" - the report changed since you last opened it"
                                               if "changed" in str(r["line"].cget("text") or "") else "")
        if why is None:
            if st == "done":
                why = ("accepted " + str(e.get("accepted"))[5:]) if e.get("accepted") else "done, nothing new to accept"
            else:
                ln = str(r["line"].cget("text") or "").split("  ·  ")[0].strip()
                why = "first: " + (ln[:110] + ("..." if len(ln) > 110 else "") if ln else "the block's work")
        w = B(row, "Accept", "approve", lambda: self._accept(b), "disabled")
        w.pack(side="left", padx=(0, 4))
        try:
            w._engine_why = why
        except Exception:  # noqa: BLE001
            pass
        tk.Label(row, text=f"({why})", fg="#666", font=("Segoe UI", 8), wraplength=max(200, self.width - 360),
                 justify="left").pack(side="left", padx=(0, 8))

    # ---------------------------------------------------------------- rerun (2026-12-08, operator: "start from the
    # beginning by having a rerun block button so we can check the flow")
    def _rerun_buttons(self, B, row, b, r, dis):
        reg = r.get("reg_rows") or {}
        if not reg:
            return
        try:
            import controller
            plan = controller.rerun_plan(self.cfg, self.sid, b["id"], reg)
            batch, still = controller.last_rerun(self.cfg, self.sid)
        except Exception:  # noqa: BLE001
            return
        # a rerun only sets this step's own results aside: it never waits for an earlier step (operator 2026-12-08:
        # "where is the redo the block button?" - it was greyed out while F1 waited for F0); reference mode locks it
        dis = "disabled" if self.locked else "normal"
        if plan:
            B(row, "Rerun from here...", "move", lambda: self._rerun(b), dis).pack(side="left", padx=(0, 6))
        if still and batch and batch.split()[2] == b["id"]:
            B(row, "Undo the rerun", "move", lambda: self._undo_rerun(), dis).pack(side="left", padx=(0, 6))

    def _rerun(self, b):
        from tkinter import messagebox
        import controller
        plan = controller.rerun_plan(self.cfg, self.sid, b["id"])
        if not plan:
            return
        lst = "\n".join(f"- {x['title']}" for x in plan)
        if not messagebox.askyesno(
                f"Rerun from {self.sid} {b['id']}",
                f"Set these aside, so the step runs again from block {b['id']} and each result shows only when it "
                f"is built again:\n\n{lst}\n\nNo file is deleted: each is overwritten when built again, and "
                "'Undo the rerun' puts them back until then. Later steps show 'out of date' until rebuilt.",
                parent=self):
            return
        controller.rerun(self.cfg, self.sid, b["id"], by="operator")
        self.refresh(force=True)
        if self.on_rerun:
            self.on_rerun()

    def _undo_rerun(self):
        import controller
        controller.undo_rerun(self.cfg, self.sid, by="operator")
        self.refresh(force=True)
        if self.on_rerun:
            self.on_rerun()

    def ask_ai(self, bid, note):
        """A step's own tools ask the AI agent to do the step, with a note (e.g. the review question asked when a
        report is opened, T8)."""
        b = next((x for x in self.defs if x["id"] == bid), None)
        if b is not None:
            self._ask(b, "do", note=note)

    def _ask(self, b, kind, note=None):
        from tkinter import messagebox, simpledialog
        con = self.wf.agent_connected(self.cfg)
        ok_run = ""
        if kind == "do" and b.get("ask_ok"):        # 2026-12-10 (Cowork Panel Table: Ask on a model-run step is the
            if not messagebox.askyesno(              # operator's OK for one run; its question says what runs)
                    "Your OK for one run", f"{b['id']}) {b['title']}\n\n{b['ask_ok']}\n\nYes = your OK for this one "
                    "run. The AI agent asks again for any other run.", parent=self):
                return
            ok_run = "OPERATOR'S OK FOR ONE RUN (" + time.strftime("%Y-%m-%d %H:%M") + "): " + b["ask_ok"] + " "
        if note is None:
            note = simpledialog.askstring(
                "Ask the AI agent", f"{b['id']}) {b['title']}\n\n"
                + ("It does this block and puts its result here for you to accept." if kind == "do" else
                   "It checks your result and answers here.")
                + ("" if con else "\n\nThe AI agent is NOT connected now: this waits until a session is open.")
                + "\n\nInstructions (optional):", parent=self)
            if note is None:
                return
        what = (f"Block {b['id']}) {b['title']}: " + (b.get("ai_action", "do this block") if kind == "do" else
                                                       "check the operator's result and answer in the block"))
        self.wf.request_agent(self.cfg, self.sid, what, "this block only", ok_run + (note or ""), block=b["id"])
        self.refresh(force=True)

    def _mark(self, b):
        self.wf.set_block(self.cfg, self.sid, b["id"], state="done", by="operator", date=time.strftime("%Y-%m-%d %H:%M"))
        self.refresh(force=True)

    def _reopen(self, b):
        self.wf.set_block(self.cfg, self.sid, b["id"], state="todo", by="operator", date=time.strftime("%Y-%m-%d %H:%M"))
        self.refresh(force=True)

    def _worked_in(self, bid):
        """KIT rows OP3: the operator pressed a button in this block: its picture stays shown."""
        if getattr(self, "on_worked", None):
            try:
                self.on_worked(bid)
            except Exception:  # noqa: BLE001 - the picture never stops a block
                pass

    def _accept(self, b):
        self._worked_in(b["id"])
        if b.get("on_accept"):                     # 2026-12-07 (F1 a): the block's own acceptance action (the clip)
            try:
                if b["on_accept"]() is False:
                    return
            except Exception as ex:  # noqa: BLE001
                from tkinter import messagebox
                messagebox.showerror("Accept", str(ex), parent=self)
                return
        if b.get("results_seq"):                    # rows F4 section 12: accepted for this report (a new report
            try:                                     # asks again)
                from cowork_ui import report_review as _rr
                _rr.record(b["results_seq"]["review"], "accepted", b["results_seq"]["stamp"]())
            except Exception:  # noqa: BLE001
                pass
        st_ = self.states.get(b["id"])
        ai_result = st_ == "review" and not self.rows[b["id"]].get("own_accept")
        self.wf.set_block(self.cfg, self.sid, b["id"], state="done", by="agent" if ai_result else "operator",
                          accepted=time.strftime("%Y-%m-%d %H:%M"), accepted_t=time.time(),
                          accepted_by="operator")
        record_accept(self.cfg, self.sid, b["id"], "operator (panel: Accept)",
                      reg=self.rows[b["id"]].get("reg_rows"))   # AD6
        self.refresh(force=True)

    def _sequence(self, b, st, live, reg=None):
        """BS1: block_status.sequence (the step's presses in order, R-Q1-Q3)."""
        from cowork_ui import block_status as _bs
        return _bs.sequence(self.cfg, self.sid, b, st, live, reg, self._approved())

    def _approved(self):
        """The step's Approve block is done (from the last refresh)."""
        return any(self.states.get(x["id"]) == "done" for x in self.defs if x["title"].lower().startswith("approve"))

    def _send_back(self, b):
        self._worked_in(b["id"])
        from tkinter import simpledialog
        note = simpledialog.askstring("Send back to the AI agent", f"{b['id']}) {b['title']}\n\nWhat should it change?",
                                      parent=self)
        if not note:
            return
        self.wf.set_block(self.cfg, self.sid, b["id"], state="todo", by="operator", note=note)
        self._ask(b, "do", note="Sent back: " + note)

    def _qgis(self, paths, b=None):
        """A result's layers in QGIS. 2026-12-09 (operator: "Frontier line is not showing"): a file the block also
        declares in its views takes that layer's name and style (the frontier lines: orange, thick); without a style
        QGIS drew a thin default line hidden under the city outline."""
        known = {}
        try:
            v = (b or {}).get("views") or {}
            q = v.get("qgis") if isinstance(v, dict) else None
            for d in (q() if callable(q) else (q or [])):
                if isinstance(d, dict) and d.get("path"):
                    known[os.path.normcase(os.path.abspath(d["path"]))] = d
        except Exception:  # noqa: BLE001 - viewers never take the panel down
            pass
        lay = []
        for i, p in enumerate(paths):
            kind = "raster" if p.lower().endswith((".tif", ".tiff", ".vrt")) else "vector"
            d = known.get(os.path.normcase(os.path.abspath(p))) or {}
            lay.append({"id": f"blk{i}", "name": d.get("name") or os.path.basename(p), "path": p, "kind": kind,
                        "style": d.get("style") or ("classes" if p.lower().endswith("top_class.tif") else "")})
        x, y = self.qgis_xy or (0, 0)          # 2026-12-09: no place given = zoom to the layers (was: to 0, 0)
        _vb().goto_qgis(self.cfg, x, y, f"{self.sid} result", lay, zoom_to=self.qgis_xy is not None)
