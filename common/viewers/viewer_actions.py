r"""
The viewers of a block or an item, as the Cowork Panel Standard asks (docs\cowork_panel_standard.md §3, 2026-12-07):
a block declares `views`, the shared base (panel_common.StepBlocks, step_panel) draws the buttons and calls this.

    views = {"qgis": <layers() | {"show": fn}>,
             "d3":   {"preset": "F1", "at": fn -> (x, y, geom) | None, "build": fn -> message | None} | {"show": fn},
             "qtm":  {"clip": "points 80 m" | "DSM + points 300 m", "at": fn,
             "clouds": fn(x, y) -> [LAS files] (a step's own clip, e.g. a surface as points)} | {"show": fn}}
    Where a viewer goes: the selected item, else the place clicked on the panel's map, else the block's "at", else
    the site's area.
    any value may be "n/a: <why>"; the whole declaration may be "n/a: <why>".

QGIS: the calling workflow's OWN config and request queue (flood: pipeline\view_requests; one QGIS serves every queue,
listener v43). 3D and QT Modeler: the city DSM's viewer (its Potree copies and point cloud), so a flood config is
mapped to the DSM site's config (pipeline site.json "city_terrain" -> "config").

Items get the standard row (item_row): in QGIS · in 3D · in QT Modeler · copy x,y · copy lat,lon.
"""
import json
import os
import time

NA = "n/a"


def is_na(v):
    return isinstance(v, str) and v.strip().lower().startswith(NA)


class Viewers:
    def __init__(self, cfg, sid="", cfg_path=None, place=None):
        self.cfg, self.sid, self.cfg_path = cfg, sid, cfg_path
        self._dsm = None
        self.place = place or (lambda: None)      # () -> (x, y) clicked on the panel's map, or None

    # ---------------------------------------------------------------- configs
    def dsm(self):
        """The config whose 3D / QT Modeler data are used: the DSM site's (itself for a DSM config)."""
        import cowork_paths
        cowork_paths.setup(dsm=True)              # 3D / QT Modeler use the DSM's tools (d6_compare, d2_ground ...)
        if self._dsm is None:
            if "point_cloud" in self.cfg:
                self._dsm = (self.cfg, os.path.join(self.cfg["out_dir"], cowork_paths.site_file(self.cfg)))
            else:
                p = (self.cfg.get("city_terrain") or {}).get("config", "")
                try:
                    self._dsm = (json.load(open(p, encoding="utf-8")), p)
                except (OSError, ValueError):
                    self._dsm = ({}, "")
        return self._dsm

    def centre(self):
        """The site's area when a block shows no particular place: the DSM's AOI (else the town outline)."""
        import geopandas as gpd
        d, _ = self.dsm()
        for p in (d.get("aoi_shp"), self.cfg.get("city_outline_shp"), d.get("city_outline_shp")):
            if p and os.path.exists(p):
                g = gpd.read_file(p).union_all()
                c = g.centroid
                return c.x, c.y, g
        return None

    # ---------------------------------------------------------------- the three viewers
    def qgis(self, layers, title="", x=None, y=None, label=None, block=None):
        """(ok, message). layers: [{id, name, path, kind, style, visible}] - only those whose file exists."""
        import view_bridge as vb
        lay = [x_ for x_ in (layers or []) if x_.get("kind") == "xyz"           # online tiles have no file
               or os.path.exists(str(x_.get("path", "")).split("|")[0])]
        if not lay and x is None:
            return False, "Nothing of this block to show in QGIS yet (its files are not there)."
        try:
            if vb.qgis_outdated(self.cfg):
                return False, ("The open QGIS runs an older version of the link to the panels: close that QGIS window "
                               "once and press the button again.")
            vb.goto_qgis(self.cfg, x, y, label or title, lay, zoom_to=x is not None,
                         view={"step": self.sid, "title": title or self.sid}, block=block)
            return True, f"QGIS: {len(lay)} layer(s)" + (f" at {label}" if label else "")
        except Exception as e:  # noqa: BLE001
            return False, f"QGIS: {e}"

    def d3(self, spec, x=None, y=None, label=None, geom=None):
        import view_bridge as vb
        d, cp = self.dsm()
        if not d:
            return False, "No city DSM site configured: the 3D viewer lives there."
        spec = spec if isinstance(spec, dict) else {}
        msg = ""
        if spec.get("build"):
            try:
                msg = spec["build"]() or ""
            except Exception as e:  # noqa: BLE001
                msg = f"(3D copy: {e})"
        if x is None and self.place():
            x, y = self.place()
        if x is None and spec.get("at"):
            at = spec["at"]()
            if at:
                x, y, geom = at
        if x is None:
            c = self.centre()
            if c:
                x, y, geom = c
        ok, m = vb.show_3d(d, x, y, label or spec.get("label") or f"{self.sid} {spec.get('preset', '')}".strip(),
                           step=spec.get("preset") or self.sid, geom=geom)
        return ok, m + (f" - {msg}" if msg else "")

    def qtm(self, spec, x=None, y=None, label=None):
        import view_bridge as vb
        d, _ = self.dsm()
        spec = spec if isinstance(spec, dict) else {}
        if x is None and self.place():
            x, y = self.place()
        if x is None and spec.get("at"):
            at = spec["at"]()
            if at:
                x, y = at[0], at[1]
        if x is None:
            return False, "Select an item, or click a place on the map, first: QT Modeler opens a clip around it."
        if spec.get("clouds"):                    # the step's own clip (e.g. F1: its routing ground as points)
            files = [f for f in spec["clouds"](x, y) if f and os.path.exists(f)]
            if not files:
                return False, "Nothing to show in QT Modeler at this place."
            pf = os.path.join(vb.queue_dir(d), "qtm_spot.pid")
            if os.path.exists(pf):                # one clip window at a time
                try:
                    vb.close_qtm(int(open(pf).read().strip()), 3)
                except Exception:  # noqa: BLE001
                    pass
            # QT Modeler takes the first file of a window as a gridded surface when it is a regular grid (a raster
            # turned into points) and then refuses any further file (QT Error 25002, 2026-12-07). With LiDAR points
            # first (qtm_clips) one window holds them all; without, each surface opens in a window of its own.
            if "qtm_clips" in files[0].replace("\\", "/"):
                r = vb.show_mixed_qtm(d, files, [], self.sid, f"{label or self.sid} ({x:.0f}, {y:.0f})")
            else:
                r = vb.show_mixed_qtm(d, [], files, self.sid, f"{label or self.sid} ({x:.0f}, {y:.0f})")
            if r.get("qtm_pid"):
                open(pf, "w").write(str(r["qtm_pid"]))
            return r.get("status") != "failed", r.get("status_note") or f"QT Modeler: {len(files)} cloud(s) at " \
                f"{x:.0f}, {y:.0f}"
        r = vb.qtm_spot(d, x, y, label or self.sid, self.sid, points_only=str(spec.get("clip", "")).startswith("points"))
        return r.get("status") != "failed", r.get("note") or r.get("status_note") or r.get("status", "")

    # ---------------------------------------------------------------- one entry for a declaration
    def run(self, kind, decl, item=None):
        """kind 'qgis' | 'd3' | 'qtm'; decl = the block's views[kind]; item = a selected review item or None."""
        if is_na(decl):
            return False, decl
        if isinstance(decl, dict) and decl.get("show"):
            r = decl["show"](item) if item is not None and decl.get("item") else decl["show"]()
            return (True, "") if r is None else (r if isinstance(r, tuple) else (True, str(r)))
        x = y = None
        geom, lab = None, None
        if item:
            x, y, geom, lab = item.get("x"), item.get("y"), item.get("geom"), f"{self.sid} {item.get('num', '')}"
        if kind == "qgis":
            lay = decl() if callable(decl) else (decl.get("layers")() if isinstance(decl, dict) and callable(
                decl.get("layers")) else [])
            return self.qgis(lay, f"{self.sid}", x, y, lab)
        if kind == "d3":
            return self.d3(decl, x, y, lab, geom)
        if kind == "qtm":
            return self.qtm(decl, x, y, lab)
        return False, f"unknown viewer {kind}"


def latlon(cfg, x, y):
    from pyproj import Transformer
    t = Transformer.from_crs(f"EPSG:{cfg.get('epsg', 32647)}", "EPSG:4326", always_xy=True)
    lon, lat = t.transform(x, y)
    return lat, lon


LABEL = {"qgis": "Show in QGIS", "d3": "Show in 3D", "qtm": "Open in QT Modeler"}
KIND = {"qgis": "qgis", "d3": "look", "qtm": "look"}


def views_row(parent, viewers, views, status=None, item_of=None):
    """The block's viewer buttons, drawn from its declaration (never written by a panel). Returns the frame."""
    import tkinter as tk
    from tkinter import messagebox, ttk
    from cowork_ui import panel_common as pc
    f = ttk.Frame(parent)
    if views is None:
        return f
    if is_na(views):
        tk.Label(f, text=f"Viewers: {views}", fg="#777", font=("Segoe UI", 8)).pack(side="left")
        return f
    na = []
    for k in ("qgis", "d3", "qtm"):
        d = views.get(k)
        if d is None:
            continue
        if is_na(d):
            na.append(f"{LABEL[k].split(' ', 1)[1]}: {d[4:].strip(' :')}")
            continue

        def go(k_=k, d_=d):
            try:
                ok, msg = viewers.run(k_, d_, item_of() if item_of else None)
            except Exception as e:  # noqa: BLE001 - a viewer never takes the panel down
                ok, msg = False, str(e)
            if status is not None:
                status(msg)
            if not ok and msg:
                messagebox.showinfo(LABEL[k_], msg, parent=f)
        pc.kbutton(f, LABEL[k], KIND[k], go).pack(side="left", padx=(0, 4))
    if na:
        tk.Label(f, text="  ·  ".join(na), fg="#777", font=("Segoe UI", 8), wraplength=420,
                 justify="left").pack(side="left", padx=4)
    return f


# ---- builds (Cowork Panel Standard §3a, 2026-12-08; operator: "each build of data can be viewed in QGIS and 3D with
# build layers accumulating ... built into the format, but no data available till the step is done")
BUILD_COL = {"done": ("#27500A", "#EAF3DE", "built"), "redo": ("#791F1F", "#FCEBEB", "out of date: build again"),
             "running": ("#0C447C", "#E6F1FB", "building"), "todo": ("#444441", "#F1EFE8", "not built yet")}
BUILD_BOX = {"border": "#d8d8d8", "line": "#555555", "waits": "#8a5a00", "hint": "#777777"}   # rows F4 13 Q7


def register_rows(cfg):
    """{artifact id: row} from the status, process and permission controller (the register's rows with the
    event-based state), or {} when it cannot be read."""
    try:
        import cowork_paths
        cowork_paths.setup(dsm=False)
        import controller
        return controller.status(cfg)
    except Exception:  # noqa: BLE001
        return {}


def build_state(b, reg=None, cfg=None):
    """(state, line) of a build: its own check() when it has one, else its artifacts in the status register
    (done = every one current; redo = one out of date; todo = not built / missing)."""
    if callable(b.get("check")):
        return b["check"]()
    arts = b.get("artifacts") or []
    if not arts:
        return "todo", "no check and no artifact declared"
    if reg is None:
        reg = register_rows(cfg)
    import controller
    return controller.state_of(cfg, arts, reg)


def run_permission(b, reg, cfg):
    """(ok, why) may the build run now? Its inputs current (the controller); a build without artifacts: yes."""
    if not b.get("artifacts"):
        return True, ""
    try:
        import controller
        return controller.may(cfg, "run", b["artifacts"], reg=reg)
    except Exception as e:  # noqa: BLE001
        return True, f"(permission not read: {e})"


def build_layers(builds, i, base=None, reg=None, cfg=None):
    """The QGIS view of build i: its own layers, then every EARLIER build of the block that is built and current
    (latest on top), then the step's inputs (base). A build that is not built adds nothing."""
    out = list(builds[i]["qgis"]()) if callable(builds[i].get("qgis")) else []
    if reg is None and any(not callable(b.get("check")) for b in builds[:i]):
        reg = register_rows(cfg)
    for j in range(i - 1, -1, -1):
        b = builds[j]
        try:
            st = build_state(b, reg, cfg)[0]
        except Exception:  # noqa: BLE001
            st = "todo"
        if st == "done" and callable(b.get("qgis")):
            out += list(b["qgis"]())
    if base:
        out += list(base())
    seen, uniq = set(), []
    for x in out:                                  # one layer once (the topmost wins)
        if x["id"] not in seen:
            seen.add(x["id"])
            uniq.append(x)
    return uniq


def builds_frame(parent, viewers, builds, base=None, status=None, lock=None, width=600):
    """A block's builds, drawn by the base (never by a panel): per build its title, state, run button(s) and the view
    row Picture · Show in QGIS · Show in 3D · Open in QT Modeler - visible from the start, greyed out ("not built
    yet") until the build's outputs exist and are current.

    build = {id, title, note, run: [(label, fn)],
             artifacts: [ids in the status register, status.db] - the state comes from there (preferred), or
             check: fn -> (state 'done'|'todo'|'redo'|'running', line) for what the register does not hold,
             picture: fn -> path | path | None, qgis: fn -> its OWN layers | "n/a: why",
             d3: {...} | "n/a: why", qtm: {...} | "n/a: why"}
    Returns (frame, update): update() re-reads every build's state (the base calls it on each refresh)."""
    import tkinter as tk
    from tkinter import messagebox, ttk
    from cowork_ui import panel_common as pc
    f = ttk.Frame(parent)
    rows = []

    def say(ok_msg, title):
        ok, msg = ok_msg
        if status is not None and msg:
            status(msg)
        if not ok and msg:
            messagebox.showinfo(title, msg, parent=f)

    for i, b in enumerate(builds):
        box = tk.Frame(f, highlightthickness=1, highlightbackground=BUILD_BOX["border"])
        box.pack(fill="x", pady=(4, 0))
        top = tk.Frame(box)
        top.pack(fill="x", padx=4, pady=(3, 0))
        tk.Label(top, text=f"{b['id']}  {b['title']}", font=("Segoe UI", 9, "bold"), anchor="w").pack(side="left")
        pill = tk.Label(top, text="", font=("Segoe UI", 8), padx=6)
        pill.pack(side="left", padx=6)
        line = tk.Label(box, text="", fg=BUILD_BOX["line"], anchor="w", justify="left", wraplength=width - 40)
        line.pack(fill="x", padx=4)
        if b.get("note"):
            tk.Label(box, text=b["note"], anchor="w", justify="left", wraplength=width - 40,
                     font=("Segoe UI", 8)).pack(fill="x", padx=4)
        act = tk.Frame(box)
        act.pack(fill="x", padx=4, pady=(2, 1))
        runs = []
        for lab, fn in b.get("run") or []:
            def go_run(fn_=fn, b_=b):              # the controller's permission, asked again at the press
                ok, why = run_permission(b_, register_rows(viewers.cfg), viewers.cfg)
                if not ok:
                    messagebox.showinfo(b_["title"], f"Not yet: {why}", parent=f)
                    return
                fn_()
            w = pc.kbutton(act, lab, "run", go_run)
            w.pack(side="left", padx=(0, 4))
            runs.append(w)
            if lock:
                lock(w)
        why_lbl = tk.Label(act, text="", fg=BUILD_BOX["waits"], font=("Segoe UI", 8), wraplength=width - 260,
                           justify="left")
        why_lbl.pack(side="left", padx=4)
        vr = tk.Frame(box)
        vr.pack(fill="x", padx=4, pady=(0, 4))
        btns = []
        pic = b.get("picture")
        if pic:
            def open_pic(p_=pic, t_=b["title"]):
                p = p_() if callable(p_) else p_
                if p and os.path.exists(p):
                    os.startfile(p)
                else:
                    messagebox.showinfo(t_, f"Not there yet: {p}", parent=f)
            btns.append(pc.kbutton(vr, "Picture", "look", open_pic))
        na = []
        for k in ("qgis", "d3", "qtm"):
            d = b.get(k)
            if d is None:
                continue
            if is_na(d):
                na.append(f"{LABEL[k].split(' ', 1)[1]}: {d[4:].strip(' :')}")
                continue
            if k == "qgis":
                def go(i_=i):
                    say(viewers.qgis(build_layers(builds, i_, base, cfg=viewers.cfg), viewers.sid), "Show in QGIS")
            else:
                def go(k_=k, d_=d):
                    try:
                        r = viewers.run(k_, d_)
                    except Exception as e:  # noqa: BLE001 - a viewer never takes the panel down
                        r = (False, str(e))
                    say(r, LABEL[k_])
            btns.append(pc.kbutton(vr, LABEL[k], KIND[k], go))
        for w in btns:
            w.pack(side="left", padx=(0, 4))
        hint = tk.Label(vr, text="  ·  ".join(na), fg=BUILD_BOX["hint"], font=("Segoe UI", 8))
        hint.pack(side="left", padx=4)
        rows.append((b, pill, line, btns, hint, "  ·  ".join(na), why_lbl, runs))

    def blocker(b, reg, why):
        """The refusal in plain words: another step's artifact = nothing to do here; an earlier block = it waits."""
        own = set(b.get("artifacts") or [])
        other = []
        for a in own:
            for i in (reg.get(a) or {}).get("inputs", []):
                ri = reg.get(i)
                if i in own or ri is None or ri.get("state") == "current":
                    continue
                if ri.get("step") != (reg.get(a) or {}).get("step"):
                    other.append(f"{ri.get('title', i)} (step {ri.get('step')})")
        if other:
            return f"Blocked by another step: {'; '.join(other)}. Nothing to do in this block."
        return f"Waits for an earlier block: {why}"

    def update(gated=None):
        reg = register_rows(viewers.cfg)
        for b, pill, line, btns, hint, na, why_lbl, runs in rows:
            ok, why = run_permission(b, reg, viewers.cfg)
            why_lbl.config(text="" if ok else blocker(b, reg, why))
            for w in runs:                       # 2026-12-14: never a button the register refuses (it said "Not yet")
                try:
                    if not ok:
                        w.config(state="disabled")
                        w._refused = True
                    elif getattr(w, "_refused", False):
                        w.config(state="normal")
                        w._refused = False
                except tk.TclError:
                    pass
            try:
                st, ln = build_state(b, reg, viewers.cfg)
                if st == "done" and callable(b.get("summary")):      # the build's own one-line result
                    ln = f"{b['summary']()}  ·  {ln}"
            except Exception as e:  # noqa: BLE001
                st, ln = "todo", f"(could not check: {e})"
            fg, bg, lab = BUILD_COL.get(st, BUILD_COL["todo"])
            pill.config(text=lab, fg=fg, bg=bg)
            line.config(text=ln or "")
            show = st == "done" and not gated            # the block's gate counts too (bars and views agree)
            for w in btns:
                try:
                    w.config(state="normal" if show else "disabled")
                except tk.TclError:
                    pass
            hint.config(text=na if show else (f"locked until {', '.join(gated)} green" if gated and st == "done"
                                              else "no data until it is built") + (f"  ·  {na}" if na and not show
                                                                                   else ""))
    update()
    return f, update


# ---- source rows (2026-12-08, F0 Sources; Cowork Panel Standard §3b): one row per map source a step may use
def source_rows(parent, viewers, rows, on_tick, on_remove=None, context=None, lock=None, status=None, width=600):
    """rows: [{id, title, include, kind ('online'|'linked'|'local'|'digitized'), described, licence, layers}] - a tick to
    include it, its state (what it holds, how much of the study area it covers), its licence, Show in QGIS (the source
    on the context, e.g. the city edge and the ground) and, for the operator's own files, Remove. Drawn by the base."""
    import tkinter as tk
    from tkinter import messagebox
    from cowork_ui import panel_common as pc
    f = tk.Frame(parent)
    KIND = {"online": "online", "linked": "from another step", "local": "your file", "digitized": "drawn here"}
    for r in rows:
        box = tk.Frame(f, highlightthickness=1, highlightbackground="#e0e0e0")
        box.pack(fill="x", pady=(2, 0))
        top = tk.Frame(box)
        top.pack(fill="x", padx=4, pady=(2, 0))
        v = tk.BooleanVar(value=bool(r.get("include")))
        cb = tk.Checkbutton(top, text=r["title"], variable=v, font=("Segoe UI", 9, "bold"), anchor="w",
                            command=lambda i=r["id"], v_=v: on_tick(i, bool(v_.get())))
        cb.pack(side="left")
        if lock:
            lock(cb)
        tk.Label(top, text=KIND.get(r.get("kind"), r.get("kind", "")), fg="#0C447C", bg="#E6F1FB",
                 font=("Segoe UI", 8), padx=4).pack(side="left", padx=4)
        tk.Label(box, text=r.get("described", ""), fg="#555", anchor="w", justify="left", wraplength=width - 40,
                 font=("Segoe UI", 8)).pack(fill="x", padx=22)
        if r.get("licence"):
            tk.Label(box, text=r["licence"], fg="#8a5a00" if "not allow" in r["licence"] else "#777", anchor="w",
                     justify="left", wraplength=width - 40, font=("Segoe UI", 8)).pack(fill="x", padx=22)
        row = tk.Frame(box)
        row.pack(fill="x", padx=22, pady=(1, 3))
        lay = r.get("layers") or []
        if lay:
            def show(l_=lay, t_=r["title"]):
                ok, msg = viewers.qgis(list(l_) + (list(context()) if context else []), viewers.sid)
                if status is not None and msg:
                    status(msg)
                if not ok and msg:
                    messagebox.showinfo(t_, msg, parent=f)
            pc.kbutton(row, "Show in QGIS", "qgis", show).pack(side="left", padx=(0, 4))
        if on_remove and r.get("kind") in ("local", "digitized"):
            w = pc.kbutton(row, "Remove from the list", "move", lambda i=r["id"]: on_remove(i))
            w.pack(side="left", padx=(0, 4))
            if lock:
                lock(w)
    return f


def item_row(parent, cfg, get_item, on_qgis, on_3d, on_qtm, status=None):
    """The standard item row: in QGIS · in 3D · in QT Modeler · copy x,y · copy lat,lon. on_* (item) do the showing
    (the panel's own, e.g. the review layer at this item); a None one is drawn disabled with its reason."""
    from tkinter import messagebox, ttk
    from cowork_ui import panel_common as pc
    f = ttk.Frame(parent)

    def need():
        it = get_item()
        if not it:
            messagebox.showinfo("Item", "Select an item in the list first.", parent=f)
        return it

    def call(fn):
        it = need()
        if it:
            try:
                r = fn(it)
                if isinstance(r, tuple) and not r[0] and r[1]:
                    messagebox.showinfo("Viewer", r[1], parent=f)
            except Exception as e:  # noqa: BLE001
                messagebox.showerror("Viewer", str(e), parent=f)

    def copy(latlon_=False):
        it = need()
        if not it:
            return
        if latlon_:
            la, lo = latlon(cfg, it["x"], it["y"])
            txt = f"{la:.6f}, {lo:.6f}"
        else:
            txt = f"{it['x']:.1f}, {it['y']:.1f}"
        f.clipboard_clear()
        f.clipboard_append(txt)
        if status:
            status(f"Copied {txt}")
    for text, kind, fn in (("in QGIS", "look", on_qgis), ("in 3D", "look", on_3d), ("in QT Modeler", "look", on_qtm)):
        b = pc.kbutton(f, text, kind, (lambda fn_=fn: call(fn_)) if fn else None)
        if not fn:
            b.config(state="disabled")
        b.pack(side="left", padx=2)
    pc.kbutton(f, "copy x,y", "move", lambda: copy(False)).pack(side="left", padx=2)
    pc.kbutton(f, "copy lat,lon", "move", lambda: copy(True)).pack(side="left", padx=2)
    return f
