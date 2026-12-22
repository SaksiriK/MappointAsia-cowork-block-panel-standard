r"""
Overview panel of a cowork workflow: where the work stands and the way into each step. Shared by the flood
study (scripts
un_workflow.bat -> flood_overview.py) and the city DSM (dsm
un_dsm_workflow.bat).
A workflow's launcher sets its Workflow (workflow.use) and calls panel(cfg_path).

The overview only shows and navigates; the work is done in the step panels (run, show results, remarks,
"Let the AI agent do it", approve). It shows: the state now (waiting for you / running / the AI agent),
the flow strip with "you are here", the step table (status read from the step folders every few seconds,
which panels are open), the remarks that belong to no single step, the AI agent's activity log (read only)
and one "Stop all AI agent work" button.

A step panel opens to work (the current step) or as reference (an approved step, to look back; changes
disabled until "Redo this step" in its header). Several steps may be open at once, one window per step.
"""
import json
import os
import time

from . import workflow as wf

STATE_BG = {"you": "#fff4c2", "agent": "#c6dbef", "background": "#c6dbef", "idle": "#e5f5e0"}


def panel(cfg_path):
    import tkinter as tk
    from tkinter import messagebox, ttk
    from . import panel_common as pc

    cfg = json.load(open(cfg_path, encoding="utf-8"))
    cfg_t = {"t": os.path.getmtime(cfg_path)}   # BS10: read the site file again when it changes
    st = {"steps": [], "next": None, "remarks": [], "acts": [], "reqs": [], "open": {}, "lang": "en"}

    root = tk.Tk()
    root.title(f"{wf.DEF.name} - {wf.DEF.label(cfg)} - opened {time.strftime('%H:%M')}")
    root.geometry("1450x900")
    top = tk.Frame(root)
    top.pack(fill="x")
    pc.code_sync_bar(root, "overview", before=top)                       # CS5 (rows KIT_code_sync)
    now_lbl = tk.Label(top, text="", font=("Segoe UI", 12, "bold"), anchor="w", padx=10, pady=8)
    agent_lbl = tk.Label(top, text="", font=("Segoe UI", 10), padx=6)
    agent_lbl.pack(side="right")

    def stop_all():
        n = sum(1 for r in st["reqs"] if r["status"] in ("queued", "working"))
        if not n:
            messagebox.showinfo("Stop all AI agent work", "The AI agent has no permission open.")
            return
        if messagebox.askyesno("Stop all AI agent work", f"Revoke all {n} open permission(s)? A job already "
                                                         "running finishes its current stage and stops."):
            wf.stop_all_agent(cfg)
            refresh()
    stop_btn = tk.Button(top, text="Stop all AI agent work", command=stop_all, fg="#a33")
    stop_btn.pack(side="right", padx=6)
    owed_btn = None
    if hasattr(wf.DEF, "owed"):                         # 2026-12-06 (DSM): the central status register
        owed_btn = tk.Button(top, text="Owed actions", command=lambda: wf.DEF.owed_window(root, cfg))
        owed_btn.pack(side="right", padx=6)
    if hasattr(wf.DEF, "changes_window"):              # 2026-12-05 (DSM): the change register, all steps
        tk.Button(top, text="Changes (all steps)", command=lambda: wf.DEF.changes_window(root, cfg, cfg_path)
                  ).pack(side="right", padx=6)
    def packages():                                   # 2026-12-22 (rows KIT_step_package_rows.md SP12)
        import subprocess
        import sys
        sp_ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "viewers", "step_package.py")
        env = dict(os.environ)
        mod = type(wf.DEF).__module__.split(".")[-1]        # the workflow (variant) this overview shows
        if mod not in ("workflow", "__main__"):
            env["COWORK_WORKFLOW"] = mod
        subprocess.Popen([sys.executable, sp_, "--config", os.path.abspath(cfg_path), "open"], env=env,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    tk.Button(top, text="Step packages (QGIS)", command=packages).pack(side="right", padx=6)
    # 2026-12-22 (operator: "the buttons at the top ... got covered up"): the label is packed AFTER the buttons, so a
    # long 'Now' text takes only the space left and wraps; it never pushes the buttons out of the row
    now_lbl.pack(side="left", fill="x", expand=True)
    now_lbl.bind("<Configure>", lambda e: now_lbl.config(wraplength=max(200, e.width - 20)))
    hf = ttk.Frame(root, padding=(10, 0))
    hf.pack(fill="x")
    pc.explain_buttons(hf, wf.DEF.overview_doc)
    ttk.Label(hf, text="The work of each step is done in its panel. Open the current step to work; open earlier "
                       "steps as reference to look back.", foreground="#555").pack(anchor="w")

    # flow strip
    strip = tk.Canvas(root, height=124 if getattr(wf.DEF, "PALETTE", None) else 118, bg="white",
                      highlightthickness=0)
    strip.pack(fill="x", padx=10, pady=(4, 0))

    def draw_strip():
        strip.delete("all")
        w = max(strip.winfo_width(), 1300)
        n = len(st["steps"]) + 1
        gap = 14
        bw, y0 = (w - 20) / n - gap, 26
        end = [{"id": "→", "name": wf.DEF.end_box, "status": "pipeline"}] if wf.DEF.end_box else []
        n = len(st["steps"]) + len(end)
        bw = (w - 20) / n - gap
        for i, s in enumerate(st["steps"] + end):
            x = 10 + i * (bw + gap)
            cur = s["id"] == st["next"]
            fill_, edge_, sign_ = wf.STATUS_COLOR.get(s["status"], "#eeeeee"), "#888", ""
            pal = getattr(wf.DEF, "PALETTE", None)            # 2026-12-05 (DSM, opt-in): one colour language
            if pal and s["id"] != "→":
                try:
                    k_, why_ = wf.DEF.tile_state(cfg, s)
                    edge_, fill_, _, sign_, _ = pal[k_]
                    s["_tile"] = (k_, why_)
                except Exception:  # noqa: BLE001
                    pass
            strip.create_rectangle(x, y0, x + bw, y0 + 56, fill=fill_,
                                   outline="#08519c" if cur else edge_, width=3 if cur else 2 if pal else 1,
                                   tags=(f"s{i}",))
            if sign_:
                strip.create_text(x + bw - 8, y0 + 46, text=sign_, font=("Segoe UI", 11, "bold"), fill=edge_,
                                  tags=(f"s{i}",))
            if pal and s["id"] != "→" and hasattr(wf.DEF, "badge"):
                try:                                        # later changes that belong to this step (register)
                    bd_ = wf.DEF.badge(cfg, s["id"])
                except Exception:  # noqa: BLE001
                    bd_ = ""
                if bd_:
                    strip.create_text(x + bw - 4, y0 + 4, text=bd_, anchor="ne", font=("Segoe UI", 7, "bold"),
                                      fill="#b35900", tags=(f"s{i}",))
            label = s["name"] if s["id"] == "→" else f"{s['id']} {s['name']}"
            strip.create_text(x + bw / 2, y0 + 17, text=label, width=bw - 6, font=("Segoe UI", 8, "bold"),
                              tags=(f"s{i}",))
            if s["id"] != "→":
                nb = sum(1 for r in st["remarks"] if r.get("status") == "open" and r.get("step") == s["id"])
                op = st["open"].get(s["id"])
                sub = s["status"] + (f"  ● {nb}" if nb else "") + (f"\nopen ({op})" if op else "")
                strip.create_text(x + bw / 2, y0 + 40, text=sub, width=bw - 4, font=("Segoe UI", 7), fill="#333",
                                  tags=(f"s{i}",))
            if s["id"] != "→":
                block_marks(s, x, bw, y0 + 62)
            if i < n - 1:
                strip.create_line(x + bw, y0 + 28, x + bw + gap, y0 + 28, arrow="last", fill="#888")
            if cur:
                strip.create_text(x + bw / 2, 10, text="▼ you are here", fill="#08519c", font=("Segoe UI", 9, "bold"))
        pal = getattr(wf.DEF, "PALETTE", None)
        if pal:                                             # the legend of the colours (bottom left)
            lx = 12
            for k_ in ("green", "purple", "orange", "red", "blue", "grey"):
                e_, f_, t_, g_, lab_ = pal[k_]
                strip.create_rectangle(lx, 104, lx + 12, 116, fill=f_, outline=e_, width=2)
                txt = f"{g_} {lab_.split(':')[0].split(',')[0]}".strip()
                tid = strip.create_text(lx + 16, 110, text=txt, anchor="w", font=("Segoe UI", 8), fill=t_)
                lx = strip.bbox(tid)[2] + 12
        done = sum(1 for s in st["steps"] if s["status"] == "approved")
        strip.create_text(w - 12, 111, text=f"{done} of {len(st['steps'])} steps approved", anchor="e",
                          font=("Segoe UI", 9), fill="#555")

    def block_marks(s, x, bw, y):
        """2026-12-04 (operator): the main panel shows each step's blocks a, b, c... in the colours its panel
        last showed (blocks_shown.json, written by the DSM panels); a block the AI agent is asked to (re)do is blue
        even while its panel is closed; then R, the rebuild state (DEF.rebuild_state)."""
        p_ = os.path.join(s["folder"], "blocks_shown.json") if s.get("folder") else ""
        sh = wf._read(p_) if p_ and os.path.exists(p_) else None
        states = dict((sh or {}).get("states") or {})
        for bid in states:
            if any(q["status"] in ("queued", "working") for q in wf.block_requests(cfg, s["id"], bid)):
                states[bid] = "running"
        marks = [(bid, pc.StepBlocks.COL.get(stt, pc.StepBlocks.COL["todo"])) for bid, stt in states.items()]
        pal = getattr(wf.DEF, "PALETTE", None)          # 2026-12-05 (DSM): a done block with provisional decisions
        if pal:
            try:
                prov = wf.DEF.provisional(cfg, s["id"])
                marks = [(bid, pal["purple"][:3] if states.get(bid) == "done" and prov.get(bid) else col)
                         for bid, col in marks]
            except Exception:  # noqa: BLE001
                pass
        # the last square R (2026-12-04): the step's part of the DSM rebuilt from today's inputs (green), out of
        # date (orange), rebuilding now (blue), never built (grey); steps outside the DSM chain have none
        rb = getattr(wf.DEF, "rebuild_state", None)
        r_ = rb(cfg, s["id"]) if rb and s["status"] not in ("not started", "not built") else None
        if r_ and r_[0] == "current":          # R is the last block: green only when everything before it is green
            i_ = st["steps"].index(s)
            if any(v != "done" for v in states.values()) or not states or \
                    any(x["status"] not in ("approved", "accepted (provisional)") for x in st["steps"][:i_]):
                r_ = ("never", "waits for the blocks and steps before it")
        if r_:
            marks.append(("R", {"current": pc.StepBlocks.COL["done"], "running": pc.StepBlocks.COL["running"],
                                "never": ("#9e9e9e", "#ffffff", "#9e9e9e")}.get(r_[0], ("#E6550D", "#FDD0A2", "#7F2704"))))
        if not marks:
            return
        k = len(marks)
        sz = max(11.0, min(16.0, (bw + 10) / k - 2))     # may run into the gap: D2 has 9 blocks, letters stay readable
        x0 = x + (bw - k * (sz + 2)) / 2
        for j, (bid, col) in enumerate(marks):
            bx = x0 + j * (sz + 2) + (3 if bid == "R" else 0)          # R a little apart from the blocks
            tg = (f"s{st['steps'].index(s)}",) + (("R", r_[0]) if bid == "R" else ())
            strip.create_rectangle(bx, y, bx + sz, y + sz, fill=col[1], outline=col[0], width=2, tags=tg)
            strip.create_text(bx + sz / 2, y + sz / 2, text=bid, font=("Segoe UI", 7, "bold"), fill=col[2], tags=tg)

    def strip_click(e):
        tags = strip.gettags(strip.find_closest(e.x, e.y))
        if tags and tags[0].startswith("s") and int(tags[0][1:]) < len(st["steps"]):
            tree.selection_set(st["steps"][int(tags[0][1:])]["id"])
            # 2026-12-04 (DSM, opt-in): a click on an orange R offers the rebuild, then opens the step's panel
            rc_ = getattr(wf.DEF, "rebuild_click", None)
            if rc_ and "R" in tags and "stale" in tags:
                rc_(cfg, cfg_path, st["steps"][int(tags[0][1:])]["id"], root)
    strip.bind("<Button-1>", strip_click)
    strip.bind("<Double-1>", lambda e: (strip_click(e), do_open()))

    # step table
    mid = ttk.Frame(root, padding=(10, 6))
    mid.pack(fill="x")
    tree = ttk.Treeview(mid, columns=("function", "status", "approved", "result"), height=10, selectmode="browse")
    for c, t_, w_ in (("#0", "Step", 180), ("function", "What it does", 470), ("status", "Status", 200),
                      ("approved", "Approved", 160), ("result", "Result", 420)):
        tree.heading(c, text=t_)
        tree.column(c, width=w_, stretch=c in ("function", "result"))
    for k, v in wf.STATUS_COLOR.items():
        tree.tag_configure(k, background=v)
    for k, v in (getattr(wf.DEF, "PALETTE", None) or {}).items():
        tree.tag_configure("pal_" + k, background=v[1])
    tree.tag_configure("locked", foreground="#999")
    tree.pack(fill="x")
    pc.tree_tips(tree, lambda iid: next((f"{s['function']}\n{s['summary'] or ''}"
                                         + (f"\nNeeds redo: {s['redo']}" if s["redo"] else "")
                                         + (f"\nColour: {s['_tile'][0]} - {s['_tile'][1]}" if s.get("_tile") else "")
                                         for s in st["steps"] if s["id"] == iid), ""))
    bf = ttk.Frame(mid)
    bf.pack(fill="x", pady=6)
    sel_lbl = ttk.Label(mid, text="", wraplength=1380, justify="left", foreground="#333")

    def selected():
        s = tree.selection()
        return next((x for x in st["steps"] if x["id"] == s[0]), None) if s else None

    def mode_for(s):
        m = wf.DEF.mode_for(s)
        if m is not None:
            return m or None
        if s["status"] == "not built":
            return None
        if s["status"] in ("approved", "needs redo"):
            return "reference"
        return "work" if s["open"] else ("reference" if s["summary"] else None)

    def do_open():
        s = selected()
        if not s:
            return
        m = mode_for(s)
        if s["status"] == "not built":
            messagebox.showinfo("Open", f"{s['id']} {s['name']}: its panel is not built yet (milestone "
                                        f"{s['milestone']}). 'What is this step?' explains what it will do.")
            return
        if m is None:
            messagebox.showinfo("Open", f"{s['id']} opens when {st['next']} is approved; 'What is this step?' "
                                        "explains it now (look ahead).")
            return
        r = wf.open_panel(cfg_path, s["id"], m)
        sel_lbl.config(text=f"{s['id']} panel " + ("brought to the front (it was open already)." if r == "front"
                                                   else f"opening {'to work' if m == 'work' else 'as reference'} "
                                                        "(a few seconds)."))

    def do_explain():
        s = selected()
        if not s:
            return
        doc = s.get("doc") or os.path.basename(s["folder"])
        if os.path.exists(pc.explainer_path(doc)):
            pc.open_explainer(doc, "en")
        else:
            messagebox.showinfo("What is this step?", f"{s['id']} {s['name']}: {s['function']}.\n\nIts full "
                                                      f"explanation is written when its panel is built "
                                                      f"(milestone {s['milestone']}).")

    open_btn = ttk.Button(bf, text="Open", command=do_open, width=26)
    open_btn.pack(side="left", padx=(0, 6))
    ttk.Button(bf, text="What is this step?", command=do_explain).pack(side="left")
    sel_lbl.pack(anchor="w")

    def on_sel(_e=None):
        s = selected()
        if not s:
            return
        m = mode_for(s)
        open_btn.config(text={"work": "Open to work", "reference": "Open as reference"}.get(m, "Open (not yet)"))
        t = f"{s['id']} {s['name']}: {s['function']}."
        if s["running"]:
            t += f"  Running: {s['running'].get('what') or ''} {s['running']['last']}"
        if s["redo"]:
            t += f"  Needs redo: {s['redo']}."
        if m is None and s["status"] != "not built":
            t += f"  Look ahead: opens when {st['next']} is approved."
        sel_lbl.config(text=t)
    tree.bind("<<TreeviewSelect>>", on_sel)
    tree.bind("<Double-1>", lambda e: do_open())

    # tabs: remarks for no single step / the AI agent's activity (read only)
    nb = ttk.Notebook(root)
    nb.pack(fill="both", expand=True, padx=10, pady=(0, 10))
    tab_r, tab_a = ttk.Frame(nb, padding=6), ttk.Frame(nb, padding=6)
    nb.add(tab_r, text="Remarks for the whole workflow")
    nb.add(tab_a, text="AI agent activity (all steps)")
    ttk.Label(tab_r, text="Remarks that belong to no single step. Each step's own remarks and recommendations are in "
                          "its panel (the ● number on its box).", foreground="#555").pack(anchor="w")
    rt = ttk.Treeview(tab_r, columns=("kind", "text", "status"), height=6, selectmode="browse")
    for c, t_, w_ in (("#0", "", 30), ("kind", "Kind", 110), ("text", "Remark", 980), ("status", "Status", 220)):
        rt.heading(c, text=t_)
        rt.column(c, width=w_, stretch=c == "text")
    rt.tag_configure("closed", foreground="#999")
    rt.pack(fill="both", expand=True)
    pc.tree_tips(rt, lambda iid: next((r.get("th") if st["lang"] == "th" and r.get("th") else r.get("en", "")
                                       for r in st["remarks"] if r["id"] == iid), ""))
    rb = ttk.Frame(tab_r)
    rb.pack(fill="x", pady=4)
    ttk.Label(rb, text="Note to attach:").pack(side="left")
    comment = tk.StringVar()
    ttk.Entry(rb, textvariable=comment, width=50).pack(side="left", padx=4)

    def r_close(status):
        s = rt.selection()
        r = next((x for x in st["remarks"] if x["id"] == s[0]), None) if s else None
        if r and not r.get("readonly") and r.get("status") == "open":
            wf.close_remark(cfg, r["id"], status, comment.get())
            comment.set("")
            refresh()
    ttk.Button(rb, text="Done", command=lambda: r_close("done")).pack(side="left", padx=4)
    ttk.Button(rb, text="Not now / not needed", command=lambda: r_close("not now")).pack(side="left")
    lang_btn = ttk.Button(rb, text="ภาษาไทย")

    def toggle_lang():
        st["lang"] = "th" if st["lang"] == "en" else "en"
        lang_btn.config(text="English" if st["lang"] == "th" else "ภาษาไทย")
        fill_remarks()
    lang_btn.config(command=toggle_lang)
    lang_btn.pack(side="right")

    ttk.Label(tab_a, text="Everything the AI agent ran, in all steps (read only; click a line for its console "
                          "output). Permissions are given in the step panels; Stop all is at the top.",
              foreground="#555").pack(anchor="w")
    at = ttk.Treeview(tab_a, columns=("step", "what", "status", "result"), height=7, selectmode="browse")
    for c, t_, w_ in (("#0", "Time", 130), ("step", "Step", 60), ("what", "What", 520), ("status", "Status", 80),
                      ("result", "Result", 560)):
        at.heading(c, text=t_)
        at.column(c, width=w_, stretch=c in ("what", "result"))
    at.tag_configure("running", background="#c6dbef")
    at.tag_configure("failed", background="#fcbba1")
    at.pack(fill="x")
    ttk.Label(tab_a, text="Permissions given in the step panels:", foreground="#555").pack(anchor="w", pady=(8, 0))
    qt = ttk.Treeview(tab_a, columns=("step", "action", "scope", "status"), height=4, selectmode="none")
    for c, t_, w_ in (("#0", "Given", 130), ("step", "Step", 60), ("action", "Action", 760), ("scope", "Scope", 260),
                      ("status", "Status", 160)):
        qt.heading(c, text=t_)
        qt.column(c, width=w_, stretch=c == "action")
    qt.pack(fill="x")

    def act_click(_e=None):
        s = at.selection()
        a = next((x for x in st["acts"] if x["id"] == s[0]), None) if s else None
        if a:
            w = tk.Toplevel(root)
            w.title(f"{a.get('step')}: {a.get('what')}")
            cb = pc.ConsoleBox(w, height=24)
            cb.pack(fill="both", expand=True)
            cb.write(f"> {a.get('cmd', '')}\n", "cmd")
            if a.get("log") and os.path.exists(a["log"]):
                cb.write(open(a["log"], encoding="utf-8", errors="replace").read())
            cb.write(f"\n{a.get('status')}: {a.get('result', '')}\n")
            at.selection_remove(s)
    at.bind("<<TreeviewSelect>>", act_click)

    def fill_remarks():
        keep = rt.selection()
        rt.delete(*rt.get_children())
        order = {"open": 0, "logged": 2}
        mine = [r for r in st["remarks"] if r.get("step") in ("all", "", None) or r.get("kind") == "issue"]
        for r in sorted(mine, key=lambda r: (order.get(r.get("status"), 1), r.get("date") or "")):
            closed = r.get("status") != "open"
            text = (r.get("th") if st["lang"] == "th" and r.get("th") else r.get("en", "")).replace("\n", " ")
            stt = r.get("status", "") + (f" {r['closed'][5:16]}" if r.get("closed") else "") + \
                (f": {r['comment']}" if r.get("comment") else "")
            rt.insert("", "end", iid=r["id"], text="●" if not closed else ("✓" if r.get("status") == "done" else "·"),
                      values=(r.get("kind", "") + (f" {r['step']}" if r.get("kind") == "issue" else ""), text, stt),
                      tags=("closed",) if closed else ())
        if keep and rt.exists(keep[0]):
            rt.selection_set(keep)

    def refresh():
        try:                               # BS10 (2026-12-20): the site file changed (e.g. main_scenario): read it again
            t_ = os.path.getmtime(cfg_path)
            if t_ != cfg_t["t"]:
                new_ = json.load(open(cfg_path, encoding="utf-8"))
                cfg.clear()
                cfg.update(new_)
                cfg_t["t"] = t_
        except (OSError, ValueError):
            pass
        st["steps"], st["next"] = wf.steps(cfg)
        st["remarks"] = wf.remarks(cfg)
        st["acts"], st["reqs"] = wf.activity(cfg, 100), wf.agent_requests(cfg)
        st["open"] = wf.open_panels()
        kind, text = wf.now_state(cfg, st["steps"], st["next"])
        for w in (top, now_lbl, agent_lbl):
            w.config(bg=STATE_BG[kind])
        now_lbl.config(text=text)
        con = wf.agent_connected(cfg)
        try:                                       # AW7: the watchdog's own words (since when / last beat)
            from . import agent_watch as _aw
            _c, _txt = _aw.label(wf.agent_dir(cfg))
        except Exception:  # noqa: BLE001
            _txt = "AI agent connected" if con else "AI agent not connected - connect..."
        agent_lbl.config(text=_txt,
                         fg="#1a7f37" if con else "#a33", cursor="" if con else "hand2")
        if not getattr(agent_lbl, "_connect_bound", False):     # rows KIT activation 11.1 C1
            from . import panel_common as _pc
            agent_lbl.bind("<Button-1>", lambda e_: None if wf.agent_connected(cfg) else _pc.connect_window(top, cfg))
            agent_lbl._connect_bound = True
        sel = tree.selection()
        tree.delete(*tree.get_children())
        for s in st["steps"]:
            m = mode_for(s)
            status = s["status"] + ("" if m or s["status"] == "not built" else " (look ahead)")
            if st["open"].get(s["id"]):
                status += f"  [open: {st['open'][s['id']]}]"
            appr = (s["approved"] or "") + ("" if s["followed"] is None else
                                            (", as recommended" if s["followed"] else ", changed"))
            tags = [s["status"]] + ([] if m or s["status"] == "not built" else ["locked"])
            if getattr(wf.DEF, "PALETTE", None):      # 2026-12-05 (DSM): the row in its square's colour
                try:
                    tags[0] = "pal_" + wf.DEF.tile_state(cfg, s)[0]
                except Exception:  # noqa: BLE001
                    pass
            tree.insert("", "end", iid=s["id"], text=f"{s['id']}  {s['name']}",
                        values=(s["function"], status, appr, s["summary"] or ""), tags=tags)
        if sel and tree.exists(sel[0]):
            tree.selection_set(sel)
        fill_remarks()
        at.delete(*at.get_children())
        for a in st["acts"]:
            at.insert("", "end", iid=a["id"], text=a.get("start", "")[5:16], tags=(a.get("status", ""),),
                      values=(a.get("step", ""), a.get("what", ""), a.get("status", ""), a.get("result", "")))
        at.yview_moveto(1)
        qt.delete(*qt.get_children())
        for r in st["reqs"]:
            qt.insert("", "end", iid=r["id"], text=r["date"][5:16],
                      values=(r["step"], r["action"], r["scope"],
                              r["status"] + (f": {r['result']}" if r.get("result") else "")))
        draw_strip()
        if owed_btn is not None:
            try:
                n_ = len(wf.DEF.owed(cfg))
                owed_btn.config(text=f"Owed actions ({n_})", bg="#ff9800" if n_ else "#c8e6c9",
                                fg="black")
            except Exception:  # noqa: BLE001
                pass

    def tick():
        try:
            refresh()
        finally:
            root.after(4000, tick)

    root.after(200, tick)
    try:                                   # R-W4: the overview registers with the watchdog too
        from cowork_ui import panel_events as _pe
        _pe.register(root, root.after, wf.agent_dir(cfg), "overview")
    except Exception:  # noqa: BLE001 - never stops the overview
        pass
    root.mainloop()


