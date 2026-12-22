r"""
Potree: a quick 3D point-cloud viewer beside QT Modeler (2026-12-02). One browser window stays open; the panels and
QGIS's right-click send it to a spot ("go to") instead of starting a new QT Modeler with a clip each time.
QT Modeler stays for detailed work.

    python potree_view.py --config sites\<site>\dsm_site.json build [--only d1|dsm|ours]   convert the layers
                                    (hours for D1; 'ours' = D2 ground, DSM v0, DSM v1 only - minutes, after a rebuild)
    python potree_view.py --config ... serve                       the local server (started by 'open' / 'goto')
    python potree_view.py --config ... open                        server + the viewer window
    python potree_view.py --config ... goto X Y [--label L] [--step D5] [--wkt "POLYGON ..."]
                                    fly the open viewer to (X, Y), site CRS; the step sets the starting ticks, the
                                    item's outline (wkt) the clip box

Files: <work>\potree\ (dsm_site.json point_cloud.work_dir): converter\ and viewer\ (PotreeConverter 2.1.5 and Potree
1.8.2, downloaded 2026-12-02 from github.com/potree, BSD licence), clouds\<layer>\ (octrees), src\ (LAS made for
the surface layers), clouds.json (the layers the page loads). The page is tools\potree_view\index.html; it asks
the server for goto.json every second (written by 'goto' into view_requests\).

Layers: D1's classified points (colour by class, the palette below - QGIS's; switchable to the scanner's true
colour), our DSM v1 coloured by its change against the contractor's DTM (brown lowered, grey same, red raised;
as in QT Modeler's compare), the contractor's DSM (grey) and DTM (tan), 1 m points.

2026-12-04 (operator: "the point cloud and surfaces should always be available to be ticked on or off; the clip
controlled by the item being worked on"):
- a layer box on the view: one tick per layer (D1 points; the surfaces D2 ground, DSM v0, DSM v1, contractor's DSM
  and DTM), each with its colour choice. Surfaces lie at about the same height and show through each other, so
  ticking one unticks the other surfaces (Shift+tick keeps them, to compare); the points are independent.
- the step that sends a spot sets the starting ticks (PRESETS) when the step changes; within a step your ticks stay.
- the clip box is fitted to the item's outline (its smallest turned rectangle + a margin; at least 40 m), turned
  along long items, looked at across them; the height colours from the ground inside it. No outline: 80 m square.
- our surfaces are converted into new folders (<layer>_<date>) after every rebuild (rerun_chain's last part, and
  'goto' when a surface is newer than its 3D copy); the page then says to press F5. The two newest are kept.
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))       # common\ (Phase 2 shared base, 2026-12-06)
import cowork_paths  # noqa: E402
cowork_paths.setup()
PORT = 8765
# the surfaces' colours come from the shared palette (common/cowork_ui/palette.json, 2026-12-06: blue is for the
# channel vectors only, so below-ground is charcoal-grey, ground brown, then green / yellow / red as before)
sys.path.insert(0, os.path.join(HERE, "..", "..", "common", "cowork_ui"))
import palette as _pal  # noqa: E402
_PAL = _pal.load()
GROUND_SCALE = [(float(d), c) for d, c in _PAL["height_scale"]]
# class colours (ASPRS codes): the QGIS listener's CLASS_COLORS, so QGIS and Potree agree. QT Modeler picks its own
# colours per file (its help: "QTM will choose a separate color for all existing classifications"); its table
# replaces these once read from a QT Modeler screenshot.
CLASSES = [(1, "#9e9e9e", "Unassigned"), (2, "#a0522d", "Ground"), (3, "#b7e4a7", "Low vegetation"),
           (4, "#74c476", "Medium vegetation"), (5, "#238b45", "High vegetation"), (6, "#e31a1c", "Building"),
           (7, "#ff00ff", "Noise"), (9, _PAL["class_water"], "Water"), (17, "#ff7f00", "Bridge deck")]  # water teal: blue = channels


def paths(cfg):
    work = ((cfg.get("point_cloud") or {}).get("work_dir")          # the site's point-cloud work folder; a site
            or (_T.work_dir(cfg) if hasattr(_T, "work_dir") else None)   # without one: the project's 3D table says
            or os.path.join(cfg["out_dir"], "potree_work"))
    root = os.path.join(work, "potree")
    conv = os.path.join(root, "converter", "PotreeConverter_2.1.5_x64_windows", "PotreeConverter.exe")
    return {"root": root, "conv": conv, "viewer": os.path.join(root, "viewer", "Potree_1.8.2"),
            "clouds": os.path.join(root, "clouds"), "src": os.path.join(root, "src"),
            "manifest": os.path.join(root, "clouds.json"), "page": os.path.join(HERE, "potree_view"),
            "goto": os.path.join(cfg["out_dir"], "view_requests", "potree_goto.json"),
            "log": os.path.join(root, "server.log")}


# the project's 3D layers (rows KIT_split_rows.md SP5, 2026-12-18): which surfaces, their colours, the starting ticks
# per step and how each is converted are the workflow's, declared in the module that cowork_project.json names under
# viewers.potree (LAYERS, PRESETS, OURS, SHADED, CANOPY_LEGEND, surface_sources(cfg), build(cfg, only, kit),
# goto_ground(cfg)); none: the viewer shows no layers
_T = cowork_paths.viewer_table("potree")
LAYERS = list(getattr(_T, "LAYERS", []))
PRESETS = dict(getattr(_T, "PRESETS", {}))
OURS = tuple(getattr(_T, "OURS", ()))
SHADED = tuple(getattr(_T, "SHADED", ()))
# the legends in the layer box (operator 2026-12-04: "where is the legend for the colours?")
HEIGHT_LEGEND = [tuple(x) for x in _PAL["height_legend"]]
CHANGE_LEGEND = [tuple(x) for x in _PAL["change_legend"]]
CANOPY_LEGEND = list(getattr(_T, "CANOPY_LEGEND", []))
def surface_sources(cfg):
    """{layer: raster} of the workflow's own surfaces (its 3D table)."""
    return _T.surface_sources(cfg) if hasattr(_T, "surface_sources") else {}


def stale_surfaces(cfg):
    """Our surfaces whose raster is newer than its 3D copy (or that have none)."""
    P = paths(cfg)
    m = json.load(open(P["manifest"], encoding="utf-8")) if os.path.exists(P["manifest"]) else {}
    built = m.get("built") or {}
    return [n for n, f in surface_sources(cfg).items()
            if os.path.exists(f) and os.path.getmtime(f) > (built.get(n) or {}).get("src_mtime", 0) + 1]


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def _points(f):
    import laspy
    with laspy.open(f) as r:
        return r.header.point_count


def convert(P, src, name):
    out = os.path.join(P["clouds"], name)
    srcs = src if isinstance(src, list) else [src]
    log(f"PotreeConverter {len(srcs)} file(s) -> {out}")
    r = subprocess.run([P["conv"], *srcs, "-o", out], capture_output=True, text=True)
    if r.returncode or not os.path.exists(os.path.join(out, "metadata.json")):
        raise SystemExit(f"PotreeConverter failed for {name}: {(r.stdout + r.stderr)[-800:]}")
    return out


def cmd_build(cfg, only=None):
    """Convert the workflow's layers (the project's 3D table: build(cfg, only, kit))."""
    if not hasattr(_T, "build"):
        raise SystemExit("no 3D layers declared for this project (cowork_project.json viewers.potree)")
    _T.build(cfg, only, sys.modules[__name__])


def write_manifest(P, built=None):
    """clouds.json: every cloud (D1's blocks share one name), our surfaces from their newest folder (<name>_<date>,
    or the old undated one); folders older than the two newest are deleted."""
    import glob
    import re
    import shutil
    old = json.load(open(P["manifest"], encoding="utf-8")) if os.path.exists(P["manifest"]) else {}
    lays = []
    for n, t, c, v, grp, choices in LAYERS:
        subs = [os.path.basename(os.path.dirname(d))
                for d in glob.glob(os.path.join(P["clouds"], n + "*", "metadata.json"))]
        if n == "d1_classes":                      # the newest copy of each block (d1_classes_bRC[_date])
            per = {}
            for x in sorted(subs):
                if x.startswith("d1_classes_b"):
                    per.setdefault(x[:len("d1_classes_b") + 2], []).append(x)
            pick = []
            for k, xs in sorted(per.items()):
                xs = sorted(xs, key=lambda x: (x != k, x))                  # the undated one is the oldest
                pick.append(xs[-1])
                for x in xs[:-2]:
                    shutil.rmtree(os.path.join(P["clouds"], x), ignore_errors=True)
        else:
            mine = sorted((x for x in subs if x == n or re.fullmatch(re.escape(n) + r"_\d{8}_\d{4}", x)),
                          key=lambda x: (x != n, x))                       # the undated one is the oldest
            pick = mine[-1:]
            for x in mine[:-2]:
                shutil.rmtree(os.path.join(P["clouds"], x), ignore_errors=True)
        for sub in pick:
            lays.append({"name": n, "title": t + (f" [{sub[len('d1_classes_'):len('d1_classes_') + 3]}]"
                                                   if n == "d1_classes" else ""), "colour": c,
                         "visible": v, "group": grp, "choices": choices, "url": f"clouds/{sub}/metadata.json"})
    b = dict(old.get("built") or {})
    b.update(built or {})
    m = {"layers": lays, "classes": {str(k): {"name": nm, "color": c} for k, c, nm in CLASSES},
         "presets": PRESETS, "built": b, "shaded": list(SHADED),
         "legend": {"height": HEIGHT_LEGEND, "change": CHANGE_LEGEND, "canopy": CANOPY_LEGEND}, "date": time.strftime("%Y-%m-%d %H:%M:%S")}
    tmp = P["manifest"] + ".tmp"
    json.dump(m, open(tmp, "w", encoding="utf-8"), indent=1)
    os.replace(tmp, P["manifest"])
    log(f"{len(lays)} layer(s) -> {P['manifest']}")


# ------------------------------------------------------------------ the local server (Range requests for Potree 2)
def patch_potree(P):
    """Potree 1.8.2's adaptive point size keeps one entry per visible node in a fixed 2048-node texture; more visible
    nodes in one cloud threw 'RangeError: offset is out of bounds' and stopped the viewer (2026-12-06). The extra
    nodes are cut off instead (they draw with a default size). Idempotent; applied whenever the server starts."""
    import glob
    for js in glob.glob(os.path.join(P["viewer"], "**", "build", "potree", "potree.js"), recursive=True):
        s = open(js, encoding="utf-8").read()
        old = "data.set(visibilityTextureData.data);"
        if old in s:
            s = s.replace(old, "data.set(visibilityTextureData.data.subarray(0, data.length));  // patched: <= 2048 nodes")
            open(js, "w", encoding="utf-8").write(s)
            log(f"patched {js} (visible-node table overflow)")


def cmd_serve(cfg):
    import http.server
    import mimetypes
    import socketserver
    import urllib.parse
    P = paths(cfg)
    patch_potree(P)
    state = {"poll": 0.0}
    roots = {"potree": P["viewer"], "clouds": P["clouds"]}

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _json(self, obj, code=200):
            b = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            p = urllib.parse.unquote(u.path).lstrip("/")
            if p == "alive":
                return self._json({"page_age_s": time.time() - state["poll"] if state["poll"] else None})
            if p == "goto.json":
                state["poll"] = time.time()
                g = json.load(open(P["goto"], encoding="utf-8")) if os.path.exists(P["goto"]) else {}
                return self._json(g)
            if p == "channels.json":             # 2026-12-06: D2's channels, coloured by where each one stands
                try:
                    import channels_3d
                    return self._json(channels_3d.build(cfg))
                except Exception as e:  # noqa: BLE001
                    return self._json({"features": [], "error": str(e)})
            if p == "qgis_goto":                 # 2026-12-06: 'Show in QGIS' from the 3D page
                try:
                    q = urllib.parse.parse_qs(u.query)
                    import view_bridge as vb
                    vb.goto_qgis(cfg, float(q["x"][0]), float(q["y"][0]), q.get("label", ["3D"])[0], [])
                    return self._json({"ok": True})
                except Exception as e:  # noqa: BLE001
                    return self._json({"ok": False, "error": str(e)})
            if p == "changes.json":              # 2026-12-05: the change register, with heights from DSM v1
                try:
                    import change_register as cr
                    return self._json({"changes": cr.for_3d(cfg)})
                except Exception as e:  # noqa: BLE001
                    return self._json({"changes": [], "error": str(e)})
            if p == "features.json":             # 2026-12-04: the HEC-RAS feature register, lines with heights
                try:
                    import hecras_features as hf
                    d = hf.load(cfg)
                    fs = [{**{k: x[k] for k in ("id", "layer", "title", "colour", "step", "block", "route", "decided",
                                                "in_dsm", "xyz")}, "set": "hecras", "set_title": "HEC-RAS features"}
                          for x in d.get("features", [])]
                    # 2026-12-21 (rows HL12b): the project's table may add line sets of its own (field `set`, its
                    # title `set_title`); each gets its own tick box on the page
                    if hasattr(_T, "features"):
                        try:
                            fs += list(_T.features(cfg) or [])
                        except Exception as e:  # noqa: BLE001 - the register's lines still show
                            log(f"the table's line sets: {e}")
                    return self._json({"date": d.get("date"), "features": fs})
                except Exception as e:  # noqa: BLE001
                    return self._json({"features": [], "error": str(e)})
            if p == "clouds.json":
                return self._json(json.load(open(P["manifest"], encoding="utf-8")) if os.path.exists(P["manifest"])
                                  else {"layers": []})
            head, _, rest = p.partition("/")
            base = roots.get(head)
            if base is None:
                base, rest = P["page"], (p or "index.html")
            f = os.path.normpath(os.path.join(base, rest))
            if not f.startswith(os.path.normpath(base)) or not os.path.isfile(f):
                self.send_error(404)
                return
            size = os.path.getsize(f)
            a, b = 0, size - 1
            rng = self.headers.get("Range")
            if rng and rng.startswith("bytes="):
                s_, _, e_ = rng[6:].partition("-")
                a = int(s_) if s_ else max(0, size - int(e_))
                b = int(e_) if (e_ and s_) else size - 1
                b = min(b, size - 1)
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
            else:
                self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(f)[0] or "application/octet-stream")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(b - a + 1))
            self.end_headers()
            with open(f, "rb") as fh:
                fh.seek(a)
                left = b - a + 1
                while left > 0:
                    chunk = fh.read(min(1 << 20, left))
                    if not chunk:
                        break
                    try:
                        self.wfile.write(chunk)
                    except (ConnectionError, OSError):
                        return
                    left -= len(chunk)

    class S(socketserver.ThreadingMixIn, http.server.HTTPServer):
        daemon_threads = True
        allow_reuse_address = True

    with S(("127.0.0.1", PORT), H) as srv:
        log(f"Potree viewer on http://127.0.0.1:{PORT}/")
        srv.serve_forever()


def _get(path, timeout=1.0):
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/{path}", timeout=timeout) as r:
            return json.loads(r.read())
    except Exception:  # noqa: BLE001
        return None


def _raise_viewer():
    """Bring the browser window showing the viewer to the front (its title starts with the page's title, which a
    browser shows only while the viewer is that window's active tab). True if found."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(h, _l):
        if u.IsWindowVisible(h):
            n = u.GetWindowTextLengthW(h)
            b = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(h, b, n + 1)
            if b.value.startswith("City DSM 3D viewer"):
                found.append(h)
        return True
    u.EnumWindows(each, 0)
    for h in found:
        if u.IsIconic(h):
            u.ShowWindow(h, 9)                                        # restore if minimised
        u.keybd_event(0x12, 0, 0, 0)                                  # Alt tap: Windows lets the window come forward
        u.SetForegroundWindow(h)
        u.keybd_event(0x12, 0, 2, 0)
        return True
    return False


def ensure_open(cfg, cfg_path):
    """The server (a background process) and the viewer window (a new tab in the default browser), if not running."""
    P = paths(cfg)
    if _get("alive") is None:
        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        subprocess.Popen([pyw if os.path.exists(pyw) else sys.executable, os.path.abspath(__file__), "--config",
                          cfg_path, "serve"], creationflags=0x00000008 | 0x08000000,
                         stdout=open(P["log"], "a"), stderr=subprocess.STDOUT, cwd=HERE)
        for _ in range(30):
            time.sleep(0.3)
            if _get("alive") is not None:
                break
    a = _get("alive") or {}
    if a.get("page_age_s") is not None and a["page_age_s"] <= 5 and _raise_viewer():
        return "already open (brought to the front)"
    # no viewer page, or its tab is behind another tab: a new tab in the default browser (the older one stops itself)
    os.startfile(f"http://127.0.0.1:{PORT}/")
    return "opened"


CLIP_DEFAULT, CLIP_MIN, CLIP_MARGIN = 80.0, 40.0, 15.0


def item_box(x, y, geom=None):
    """The clip box for an item: (cx, cy, length, width, angle_rad) - its smallest turned rectangle plus a margin,
    at least CLIP_MIN across; the length along the angle. No outline (or a point): the 80 m square at (x, y)."""
    import math
    if geom is not None and not getattr(geom, "is_empty", True) and geom.length > 0:
        r = geom.minimum_rotated_rectangle
        cs = list(r.exterior.coords) if r.geom_type == "Polygon" else list(r.coords)
        if len(cs) >= 2:
            (x0, y0), (x1, y1) = cs[0], cs[1]
            (x2, y2) = cs[2] if len(cs) > 2 else cs[1]
            a, b = math.hypot(x1 - x0, y1 - y0), math.hypot(x2 - x1, y2 - y1)
            ang = math.atan2(y1 - y0, x1 - x0) if a >= b else math.atan2(y2 - y1, x2 - x1)
            L, W = max(a, b), min(a, b)
            c = r.centroid
            return (c.x, c.y, max(CLIP_MIN, L + 2 * CLIP_MARGIN), max(CLIP_MIN, W + 2 * CLIP_MARGIN),
                    (ang + math.pi / 2) % math.pi - math.pi / 2)
    return x, y, CLIP_DEFAULT, CLIP_DEFAULT, 0.0


def build_layer(cfg, cfg_path, name):
    """Start 'build --only <name>' in the background when that surface is newer than its 3D copy (or has none);
    returns a message or None (current). 2026-12-07: the flood panels' 'Show in 3D' builds what it needs."""
    P = paths(cfg)
    lock = os.path.join(P["root"], "surfaces_building.lock")
    if os.path.exists(lock) and time.time() - os.path.getmtime(lock) < 3600:
        return "a 3D copy is being built: press F5 in the viewer when it is ready"  # kit-ok: the F5 key
    if name not in stale_surfaces(cfg):
        return None
    subprocess.Popen([sys.executable, "-u", os.path.abspath(__file__), "--config", cfg_path, "build", "--only", name],
                     creationflags=0x00000008 | 0x08000000, cwd=HERE,
                     stdout=open(os.path.join(P["root"], "surfaces_build.log"), "a"), stderr=subprocess.STDOUT)
    return f"the 3D copy of {name} is being built (a few minutes): press F5 in the viewer when it is ready"


def refresh_surfaces(cfg, cfg_path):
    """Start 'build --only ours' in the background when a surface is newer than its 3D copy (not if one runs)."""
    P = paths(cfg)
    lock = os.path.join(P["root"], "surfaces_building.lock")
    if os.path.exists(lock) and time.time() - os.path.getmtime(lock) < 3600:
        return "running"
    st = stale_surfaces(cfg)
    if not st:
        return None
    subprocess.Popen([sys.executable, "-u", os.path.abspath(__file__), "--config", cfg_path, "build", "--only",
                      "ours"], creationflags=0x00000008 | 0x08000000, cwd=HERE,
                     stdout=open(os.path.join(P["root"], "surfaces_build.log"), "a"), stderr=subprocess.STDOUT)
    return "started for " + ", ".join(st)


def cmd_goto(cfg, cfg_path, x, y, label="spot", step=None, geom=None, features=False):
    import math
    import numpy as np
    import rasterio
    from rasterio.windows import from_bounds
    if isinstance(geom, str):
        from shapely import wkt as _wkt
        try:
            geom = _wkt.loads(geom)
        except Exception:  # noqa: BLE001 - a bad outline: the 80 m square
            geom = None
    cx, cy, L, W, ang = item_box(x, y, geom)
    z, zr, zspan = None, None, None
    gp = _T.goto_ground(cfg) if hasattr(_T, "goto_ground") else None      # the ground the box's heights come from
    if gp and os.path.exists(gp):
        with rasterio.open(gp) as s:
            v = float(next(s.sample([(x, y)]))[0])
            z = v if v > -1000 else None
            h = max(L, W) / 2 + 20                   # the ground inside the box (and a little around it)
            n = int(min(400, max(40, 2 * h / 2)))
            a = s.read(1, window=from_bounds(cx - h, cy - h, cx + h, cy + h, s.transform), boundless=True,
                       fill_value=np.nan, out_shape=(n, n)).astype(float)
            a[a < -1000] = np.nan
            if np.isfinite(a).any():                 # the typical ground in the box: brown; water below, roofs above
                zg = float(np.nanmedian(a))
                zr = [round(zg + GROUND_SCALE[0][0], 2), round(zg + GROUND_SCALE[-1][0], 2)]
                # 2026-12-21 (rows HL12e): the lowest and highest ground in the box, so the clip box keeps a hill
                # whole (reference project: the 209 m limestone hill in the town lost its top to the 200 m box)
                zspan = [round(float(np.nanmin(a)), 2), round(float(np.nanmax(a)), 2)]
                if z is None:
                    z = zg
    # 2026-12-21 (rows M3D4): grounds of the project's other surfaces (e.g. a coarse mountain ground beyond the city's
    # LiDAR) widen the box's height span, so a mountain box is not cut at the city's heights
    for ep in (_T.box_grounds(cfg) if hasattr(_T, "box_grounds") else []):
        if not ep or not os.path.exists(ep):
            continue
        try:
            with rasterio.open(ep) as s:
                h = max(L, W) / 2 + 20
                a = s.read(1, window=from_bounds(cx - h, cy - h, cx + h, cy + h, s.transform), boundless=True,
                           fill_value=np.nan, out_shape=(200, 200)).astype(float)
        except Exception:  # noqa: BLE001 - a ground that cannot be read widens nothing
            continue
        a[a < -1000] = np.nan
        if np.isfinite(a).any():
            lo, hi = float(np.nanmin(a)), float(np.nanmax(a))
            zspan = [round(min(lo, zspan[0]), 2), round(max(hi, zspan[1]), 2)] if zspan else [round(lo, 2), round(hi, 2)]
            if z is None:
                z = float(np.nanmedian(a))
    step = (step or label.split(" ")[0] or "").upper()
    step = next((k for k in PRESETS if k.upper() == step), step)   # 2026-12-09: "F4a" upper-cased was no preset
    g = {"id": time.strftime("%Y%m%d_%H%M%S") + f"_{x:.0f}_{y:.0f}", "x": x, "y": y, "z": z, "zrange": zr,
         "scale": [[round((d - GROUND_SCALE[0][0]) / (GROUND_SCALE[-1][0] - GROUND_SCALE[0][0]), 4), c]
                   for d, c in GROUND_SCALE], "label": label, "step": step if step in PRESETS else None,
         "features": bool(features), "zspan": zspan, "box": {"x": cx, "y": cy, "len": round(L, 1), "wid": round(W, 1), "ang": round(ang, 4),
                 "deg": round(math.degrees(ang), 1)}}
    try:
        g["refresh"] = refresh_surfaces(cfg, cfg_path)
    except Exception as e:  # noqa: BLE001 - the spot is shown anyway
        g["refresh"] = f"could not check: {e}"
    P = paths(cfg)
    tmp = P["goto"] + ".tmp"
    json.dump(g, open(tmp, "w", encoding="utf-8"))
    os.replace(tmp, P["goto"])
    w = ensure_open(cfg, cfg_path)
    log(f"goto {label} ({x:.0f}, {y:.0f}, z {z}) box {g['box']['len']}x{g['box']['wid']} m "
        f"{g['box']['deg']} deg, step {g['step']} - viewer {w}; 3D surfaces refresh: {g.get('refresh')}")
    return g


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--only", choices=("d1", "dsm", "ours") + OURS)
    sub.add_parser("manifest")
    sub.add_parser("serve")
    sub.add_parser("open")
    g = sub.add_parser("goto")
    g.add_argument("x", type=float)
    g.add_argument("y", type=float)
    g.add_argument("--label", default="spot")
    g.add_argument("--step", default=None)
    g.add_argument("--wkt", default=None, help="the item's outline (or its turned bounding box), site CRS")
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding="utf-8"))
    if a.cmd == "build":
        cmd_build(cfg, a.only)
    elif a.cmd == "manifest":
        write_manifest(paths(cfg))
    elif a.cmd == "serve":
        cmd_serve(cfg)
    elif a.cmd == "open":
        print(ensure_open(cfg, os.path.abspath(a.config)))
    else:
        cmd_goto(cfg, os.path.abspath(a.config), a.x, a.y, a.label, a.step, a.wkt)


if __name__ == "__main__":
    main()
