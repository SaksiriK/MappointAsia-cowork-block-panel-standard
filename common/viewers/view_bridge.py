r"""
Viewer bridge: show a step's results in QGIS or QT Modeler when the operator ticks them in a panel.

Every step writes `view.json` next to its outputs: the layers the operator can look at.

    {"step": "D1_point_classes", "title": "...", "layers": [
        {"id": "classes", "name": "Point classes (0.5 m)", "path": "...tif", "kind": "raster",
         "style": "classes", "viewers": ["qgis"]}, ...]}

    kind     raster | vector | pointcloud | surface (a 32-bit GeoTIFF DEM; QT Modeler can load it)
    style    classes | hag | doubt | terrain | outline | rgb (see qgis_listener.py); empty = QGIS default
    viewers  which viewers can show it: qgis, qtm

A tick becomes a request file in `<site out_dir>\view_requests\` and is shown at once:
    qgis   a QGIS window started with qgis_listener.py (QGIS's own Python) adds the layers, styled,
           to the same window each time; the first request starts it
    qtm    QT Modeler is started with the files on its command line (it accepts LAS/LAZ, QTC, QTT,
           32-bit GeoTIFF DEMs; not vectors or textures)
    agent  for what the viewers cannot do by themselves (drape the orthophoto in QT Modeler, add a
           shapefile there, a particular view): the request waits for the AI agent, who loads it by
           screen control while a session is open

    python view_bridge.py --config sites\<site>\dsm_site.json pending          requests waiting for the agent
    python view_bridge.py --config ... done <request id> [--note "..."]        mark one shown
    python view_bridge.py --config ... show <step dir> <layer id>... --viewer qgis|qtm|agent

Request statuses: queued -> shown | failed | waiting_agent. The list is kept as a record of what the
operator looked at before approving a step.
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))       # common\ (Phase 2 shared base, 2026-12-06)
import cowork_paths  # noqa: E402
cowork_paths.setup()
QGIS_BIN = r"C:\Program Files\QGIS 3.44.15\bin"
QTM_EXE = r"C:\Program Files\QTModeler_8070_ix64_trial\QTModeler.exe"
QTM_KINDS = ("pointcloud", "surface")
LISTENER_VERSION = 55   # qgis_listener.LISTENER_VERSION; older = QGIS must be closed once
STARTING_S = 180     # a QGIS started less than this ago is still loading: do not start another
ALIVE_S = 6          # the QGIS listener touches its heartbeat file every 2 s


def queue_dir(cfg):
    d = os.path.join(cfg["out_dir"], "view_requests")
    os.makedirs(d, exist_ok=True)
    return d


def tools(cfg):
    t = cfg.get("tools") or {}
    return t.get("qgis_bin") or QGIS_BIN, t.get("qtm_exe") or QTM_EXE


def qtm_available(cfg):
    """QT Modeler is OPTIONAL (2026-12-03): a PC without it (tools.qtm_exe missing, or set to "") gets Potree and
    QGIS instead."""
    _, exe = tools(cfg)
    return bool(exe) and os.path.exists(exe)


def allowed_viewers(cfg, layer):
    """Viewers that may show this layer. Point clouds go to QT Modeler only (operator, 2026-11-17: QGIS is not
    a good point-cloud viewer); config "viewers": {"pointcloud": [...]} changes that, e.g. back to
    ["qtm", "qgis"] if the QT Modeler trial licence lapses."""
    v = layer.get("viewers", ["qgis"])
    if layer.get("kind") == "pointcloud":
        rule = ((cfg or {}).get("viewers") or {}).get("pointcloud", ["qtm"])
        if not qtm_available(cfg):                 # optional: without it, point clouds go to QGIS
            rule = [x for x in rule if x != "qtm"] or ["qgis"]
        v = [x for x in v if x in rule]
    return v


def read_manifest(step_dir):
    p = os.path.join(step_dir, "view.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {"layers": []}


def write_manifest(step_dir, step, title, layers):
    """Write a step's view.json; layers whose file is missing are left out."""
    keep = [x for x in layers if os.path.exists(x["path"].split("|")[0])]   # a GeoPackage layer: file|layername=
    m = {"step": step, "title": title, "date": time.strftime("%Y-%m-%d %H:%M"), "layers": keep}
    with open(os.path.join(step_dir, "view.json"), "w", encoding="utf-8") as f:
        json.dump(m, f, indent=1, ensure_ascii=False)
    return m


def base_layers(cfg):
    """Reference layers every QGIS view opens with: the orthophoto (light copy if there is one) and the
    town outline."""
    t = cfg.get("city_terrain", {})
    out = []
    ortho = t.get("ortho")
    chosen = (cfg.get("orthophoto") or {}).get("view")      # D0's choice (2026-11-18): the 5 cm viewing copy
    if chosen and os.path.exists(chosen):
        out.append({"id": "base_ortho", "name": f"Orthophoto ({os.path.basename(chosen)})", "kind": "raster",
                    "style": "rgb", "path": chosen})
    elif ortho:
        view = os.path.splitext(ortho)[0] + "_view.tif"
        out.append({"id": "base_ortho", "name": "Orthophoto", "kind": "raster", "style": "rgb",
                    "path": view if os.path.exists(view) else ortho})
    # online maps (operator's choice, 2026-11-17: Google Satellite), below the local orthophoto
    out.append({"id": "base_google", "name": "Google Satellite (online)", "kind": "xyz", "style": "",
                "path": "type=xyz&url=https://mt1.google.com/vt/lyrs%3Ds%26x%3D%7Bx%7D%26y%3D%7By%7D%26z%3D%7Bz%7D"
                        "&zmax=21&zmin=0"})
    out.append({"id": "base_osm", "name": "OpenStreetMap (online)", "kind": "xyz", "style": "",
                "path": "type=xyz&url=https://tile.openstreetmap.org/%7Bz%7D/%7Bx%7D/%7By%7D.png&zmax=19&zmin=0"})
    if cfg.get("city_outline_shp"):
        out.append({"id": "base_outline", "name": "Town outline (city model 2D area)", "kind": "vector",
                    "style": "outline", "path": cfg["city_outline_shp"]})
    if cfg.get("aoi_shp"):
        out.append({"id": "base_aoi", "name": "AOI: LiDAR coverage (DSM work area)", "kind": "vector",
                    "style": "outline", "path": cfg["aoi_shp"]})
    rs = cfg.get("reference_surface") or {}            # LO9 (2026-12-16): the last step's surface, as a reference
    if rs.get("path"):
        out.append({"id": "base_surface", "name": rs.get("name") or "Reference surface (hillshade)", "kind": "raster",
                    "style": rs.get("style") or "terrain", "path": rs["path"], "visible": False})
    order = {"base_aoi": 0, "base_outline": 1, "base_surface": 2, "base_ortho": 3, "base_google": 4,
             "base_osm": 5}  # top to bottom
    return sorted([x for x in out if x["kind"] == "xyz" or os.path.exists(x["path"])], key=lambda x: order[x["id"]])


_BLOCK_SRC = {"f": None}


def set_block_source(f):
    """A panel says which block is open (listener v32: layers are tagged and ordered by block): f() -> 'D2 c'."""
    _BLOCK_SRC["f"] = f


def current_block():
    try:
        return (_BLOCK_SRC["f"]() or "").strip() if _BLOCK_SRC["f"] else ""
    except Exception:  # noqa: BLE001
        return ""


def goto_qgis(cfg, x, y, label, layers=(), only=False, view=None, zoom_to=True, block=None):
    """Zoom the shared QGIS viewer to (x, y) in the site CRS with a red marker labelled `label`, adding
    `layers` (view.json-style entries) first. view = {"step": "D2", "title": "..."} (listener v28): a step view -
    these layers on top, the block's other layers unticked (listener v32: every block's layers stay loaded, tagged
    [D2 c], earlier ones unticked); zoom_to False: zoom to the layers. block: 'D2 c' (default: the panel's open block)."""
    rid = time.strftime("%Y%m%d_%H%M%S_") + f"{int(time.time() * 1000) % 1000:03d}{os.urandom(2).hex()}_qgis"
    path = os.path.join(queue_dir(cfg), rid + ".json")
    req = {"id": rid, "date": time.strftime("%Y-%m-%d %H:%M:%S"), "step": "spot-check", "viewer": "qgis",
           "layers": list(layers), "goto": {"x": x, "y": y, "label": label} if zoom_to else None,
           "status": "queued", "only": bool(only),     # only: a map view, the group's other layers are unticked
           "block": block or current_block()}
    if view:
        req.update(view=view, step=view["title"])
    _write(path, _stacked(cfg, req))
    ensure_qgis(cfg)
    return rid


# ------------------------------------------------------------------ the layer order by build order (2026-12-16)
# Operator: "The order of the layers should be newer layers on top of older ones. So it should start with city map
# layer at the bottom. Then AI built on top of it." Rows: docs\block_rows\KIT_layer_order_rows.md (LO1-LO7).
_RANKS = {}


def _norm(p):
    return os.path.normcase(os.path.normpath(str(p or "").split("|")[0])).replace("\\", "/")


def _ranks(cfg):
    """{file: (step place, block, depth, id)} from the relationship table, and the delivered inputs' folders."""
    key = json.dumps([cfg.get("out_dir"), cfg.get("site_dir"), cfg.get("epsg"), sorted(cfg)], default=str)
    if key in _RANKS:
        return _RANKS[key]
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "status"))
        import status_db
        cat = status_db.catalog(cfg)
    except Exception:  # noqa: BLE001 - no catalog: no ranks, the panel's order stays
        cat = []
    step_at, blk, inp = {}, {}, {}
    for r in cat:
        step_at.setdefault(r[2], len(step_at))
        blk[r[0]] = (r[2], str(r[3] or ""))
        inp[r[0]] = [i for i in (r[6] or []) if i]
    depth = {}

    def d(a, seen=()):
        if a in depth:
            return depth[a]
        if a in seen:
            return 0
        depth[a] = v = 1 + max([d(i, seen + (a,)) for i in inp.get(a, []) if i in inp] or [-1])
        return v
    by_file, by_step, delivered = {}, {}, {}
    for r in cat:
        rk = (step_at[r[2]], str(r[3] or ""), d(r[0]), r[0])
        by_step.setdefault((r[2], str(r[3] or "")), rk)
        if r[5]:
            by_file[_norm(r[5])] = rk
            if not inp.get(r[0]):
                delivered[os.path.dirname(_norm(r[5]))] = rk
    _RANKS[key] = out = {"file": by_file, "step": by_step, "steps": step_at, "delivered": delivered}
    return out


def layer_rank(cfg, lay):
    """A layer's build rank (LO2-LO4), or None. A split sub-layer carries its agent's block (LO16): rank_hint."""
    import re
    if lay.get("rank_hint"):
        return tuple(lay["rank_hint"])
    R = _ranks(cfg)
    f = _norm(lay.get("path"))
    if f in R["file"]:
        return R["file"][f]
    g = re.sub(r"_state(\.[a-z0-9]+)$", r"\1", f)
    if g in R["file"]:
        return R["file"][g]
    m = re.match(r"^\[?([A-Z]\d+[a-z]?)\]?\s+([a-z])\d?\b", str(lay.get("name") or ""))
    if m and (m.group(1), m.group(2)) in R["step"]:
        sp, b, dp, i = R["step"][(m.group(1), m.group(2))]
        return (sp, b, dp + 0.5, i)
    m = re.match(r"^\[?([A-Z]\d+[a-z]?)\]?\s*[: -]", str(lay.get("name") or ""))
    if m and m.group(1) in R["steps"]:
        return (R["steps"][m.group(1)], "", 0, m.group(1))
    if os.path.dirname(f) in R["delivered"]:
        return R["delivered"][os.path.dirname(f)]
    out = _norm(cfg.get("out_dir"))
    if f and out and not f.startswith(out + "/") and "://" not in f and not f.startswith(("type=", "dbname=")):
        return (-1, "", 0, "delivered")        # LO4: a file from outside the workflow's folders: delivered data, lowest
    return None


def stack(cfg, layers):
    """The layers top first by build order (LO1-LO7): newer above older; a layer with no rank keeps its place next to
    the layer the panel listed above it; ties keep the panel's order. Returns (layers, [names without a rank])."""
    layers = list(layers or [])
    if len(layers) < 2:
        return layers, [x.get("name") or x.get("id") for x in layers if layer_rank(cfg, x) is None]
    rks = [layer_rank(cfg, x) for x in layers]
    known = [(rk, i) for i, rk in enumerate(rks) if rk is not None]
    order = [i for _, i in sorted(known, key=lambda t: (tuple(-v if isinstance(v, (int, float)) else _neg(v)
                                                                for v in t[0][:3]), t[1]))]
    out = [layers[i] for i in order]
    loose = []
    for i, rk in enumerate(rks):
        if rk is None:
            loose.append(layers[i].get("name") or layers[i].get("id"))
            above = next((layers[j] for j in range(i - 1, -1, -1) if rks[j] is not None), None)
            out.insert(out.index(above) + 1 if above is not None else 0, layers[i])
    return out, loose


def _neg(s):
    """A text sorted the other way (a later block letter first)."""
    return tuple(-ord(c) for c in str(s)) + (1,)


def _stacked(cfg, req):
    if req.get("viewer", "qgis") == "qgis" and req.get("layers"):
        req["layers"] = [d for lay in req["layers"] for d in expand_split(cfg, lay)]     # LO16
        for lay in req["layers"]:
            decorate(cfg, lay)                                                          # LO13
        req["layers"], loose = stack(cfg, req["layers"])
        if loose:
            req["unranked"] = loose
        req["order"] = get_order(cfg)                                                   # LO12
    return req


# ------------------------------------------------------------------ two layer orders (LO11-LO17, 2026-12-16)
# Operator: "2 type of order of layers a) chronological b) by feature by creation agent in chronological order".
ORDERS = ("build", "feature")
ORDER_FILE = "view_order.json"


def get_order(cfg):
    """LO12: the layer order chosen (the record): 'build' (chronological, the default) or 'feature'."""
    try:
        o = json.load(open(os.path.join(queue_dir(cfg), ORDER_FILE), encoding="utf-8")).get("order")
    except (OSError, ValueError):
        o = None
    return o if o in ORDERS else "build"


def set_order(cfg, order, by="operator"):
    if order not in ORDERS:
        raise ValueError(f"order must be one of {ORDERS}")
    p = os.path.join(queue_dir(cfg), ORDER_FILE)
    _write(p, {"order": order, "by": by, "date": time.strftime("%Y-%m-%d %H:%M:%S")})
    return p


def decorate(cfg, lay):
    """LO13: the feature type, the creation agent and the build rank every layer carries to QGIS."""
    import re
    rk = layer_rank(cfg, lay)
    lay["rank"] = list(rk) if rk is not None else None
    if not lay.get("feature"):
        n = re.sub(r"^\[[^\]]*\]\s*", "", str(lay.get("name") or lay.get("id") or ""))
        n = re.sub(r"^[A-Z]\d+[a-z]?(\s+[a-z](/[a-z])*\d?)?\s*:\s*", "", n)
        lay["feature"] = (n.split(":")[0] if n.lower().startswith("city map") else n.split("(")[0]).strip()[:60] or "Other"
    if not lay.get("agent"):
        lay["agent"] = "delivered data" if rk is not None and rk[0] == -1 else "build"
    return lay


def _count(path, where):
    """Features a sub-layer's filter takes, or None when it cannot be counted (then it is sent)."""
    f, _, rest = path.partition("|layername=")
    try:
        import pyogrio
        return len(pyogrio.read_dataframe(f, layer=rest.split("|")[0] or None, where=where, read_geometry=False))
    except Exception:  # noqa: BLE001
        return None


def expand_split(cfg, lay):
    """LO16: a layer with split = {column, agents: [{agent, block, where}, ...]} (oldest first) becomes one sub-layer
    per agent, each with a subset filter; the first agent takes every feature no later agent's filter takes, so each
    feature is drawn once. An empty sub-layer is not sent."""
    sp = lay.get("split")
    if not sp or lay.get("kind") != "vector":
        return [lay]
    ags = list(sp.get("agents") or [])
    later = [a["where"] for a in ags[1:] if a.get("where")]
    out, base = [], layer_rank(cfg, lay)
    for k, a in enumerate(ags):
        w = a.get("where") if k else ("NOT (" + " OR ".join(f"({x})" for x in later) + ")" if later else "")
        if k == 0 and later:
            col = sp.get("column")
            w = f"({w}) OR \"{col}\" IS NULL" if col else w
        if w and _count(lay["path"], w) == 0:
            continue
        d = {kk: v for kk, v in lay.items() if kk != "split"}
        d["id"] = f"{lay['id']}@{k}"
        d["path"] = lay["path"] + (f"|subset={w}" if w else "")
        d["agent"] = a.get("agent") or "build"
        d["name"] = a.get("name") or f"{lay.get('name')} - {d['agent']}"
        if k and "visible" in a:
            d["visible"] = a["visible"]
        if base is not None and a.get("block"):
            R = _ranks(cfg)
            step = [s for s, i in R["steps"].items() if i == base[0]]
            sr = R["step"].get((step[0], a["block"])) if step else None
            d["rank_hint"] = list(sr[:2]) + [base[2] + 0.01 * k, d["id"]] if sr else None
        out.append(d)
    return out or [lay]


# ------------------------------------------------------------------ requests

def _absolute(req):
    """2026-12-09 (operator: "I want to see Frontier line in QGIS, but it is not working"): a layer path relative to
    the project (pipeline/02_frontier/...) failed in QGIS, whose working folder is elsewhere. Every file path in a
    request is made absolute against the project root (the folder above common/) before QGIS / 3D see it."""
    root = os.path.dirname(os.path.dirname(HERE))
    for lay in req.get("layers") or []:
        p = str(lay.get("path") or "")
        if p and not os.path.isabs(p) and "://" not in p and not p.startswith(("type=", "potree:", "dbname=")):
            lay["path"] = os.path.normpath(os.path.join(root, p)).replace("\\", "/")
    return req


def _write(path, req):
    if isinstance(req, dict):
        req = _absolute(req)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(req, f, indent=1, ensure_ascii=False)
    for i in range(20):                  # Windows: a reader (panel, QGIS) may hold the file for a moment
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.1)
    os.replace(tmp, path)


def requests(cfg, step=None):
    out = []
    for p in sorted(glob.glob(os.path.join(queue_dir(cfg), "*.json"))):
        try:
            r = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if step is None or r.get("step") == step:
            r["_file"] = p
            out.append(r)
    return out


def set_status(path, status, note=""):
    r = json.load(open(path, encoding="utf-8"))
    r["status"], r["status_date"] = status, time.strftime("%Y-%m-%d %H:%M:%S")
    if note:
        r["status_note"] = note
    _write(path, r)
    return r


def request(cfg, step_dir, layer_ids, viewer, note=""):
    """Queue a request and carry it out (qgis / qtm) or leave it for the agent. Returns the request."""
    m = read_manifest(step_dir)
    by_id = {x["id"]: x for x in m["layers"]}
    layers = [by_id[i] for i in layer_ids if i in by_id and (viewer == "agent" or viewer in allowed_viewers(cfg, by_id[i]))]
    rid = time.strftime("%Y%m%d_%H%M%S_") + viewer
    path = os.path.join(queue_dir(cfg), rid + ".json")
    req = {"id": rid, "date": time.strftime("%Y-%m-%d %H:%M:%S"), "step": m.get("step"),
           "step_dir": step_dir, "viewer": viewer, "layers": layers, "note": note, "status": "queued",
           "block": current_block()}
    _write(path, _stacked(cfg, req))
    if viewer == "qgis":
        ensure_qgis(cfg)                     # the listener picks the request up and marks it shown
    elif viewer == "qtm":
        req = show_qtm(cfg, path, req)
    else:
        req = set_status(path, "waiting_agent")
    req["_file"] = path
    return req


# ------------------------------------------------------------------ QGIS

def qgis_alive(cfg):
    hb = os.path.join(queue_dir(cfg), "qgis_listener.alive")
    return os.path.exists(hb) and time.time() - os.path.getmtime(hb) < ALIVE_S


def qgis_outdated(cfg):
    """True when the open QGIS runs an older listener (started before qgis_listener.py changed): it cannot
    do what newer requests ask (e.g. untick the other layers). Close QGIS once; the next request reopens it."""
    if not qgis_alive(cfg):
        return False
    try:
        txt = open(os.path.join(queue_dir(cfg), "qgis_listener.alive")).read()
    except OSError:
        return False
    parts = txt.split()
    v = next((x[1:] for x in parts if x.startswith("v")), "0")
    h = next((x[1:] for x in parts if x.startswith("h")), "")
    if not v.isdigit() or int(v) < LISTENER_VERSION:
        return True
    return h != listener_hash()                   # QL1: the code changed since that QGIS started


def listener_hash():
    """QL1: the fingerprint of qgis_listener.py on disk (the listener writes the same at its start)."""
    import hashlib
    try:
        with open(os.path.join(HERE, "qgis_listener.py"), "rb") as f:
            return hashlib.sha1(f.read()).hexdigest()[:8]
    except OSError:
        return "none"


def write_base(cfg):
    """base.json: the reference layers QGIS opens with (orthophoto, outlines, online maps)."""
    q = queue_dir(cfg)
    with open(os.path.join(q, "base.json"), "w", encoding="utf-8") as f:
        json.dump({"epsg": cfg["epsg"], "layers": base_layers(cfg)}, f, indent=1, ensure_ascii=False)
    return q


def reload_base(cfg):
    """Ask the open QGIS to replace its Reference group with the current base layers (after a config change,
    e.g. the orthophoto chosen in D0). Starts QGIS if none is open (it then opens with them anyway)."""
    write_base(cfg)
    rid = time.strftime("%Y%m%d_%H%M%S_") + f"{int(time.time() * 1000) % 1000:03d}{os.urandom(2).hex()}_qgis"
    path = os.path.join(queue_dir(cfg), rid + ".json")
    _write(path, {"id": rid, "date": time.strftime("%Y-%m-%d %H:%M:%S"), "step": "reference", "viewer": "qgis",
                  "action": "reload_base", "layers": [], "status": "queued"})
    ensure_qgis(cfg)
    return rid


HOME = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "cowork", "qgis_home.txt")


def join_open_qgis(cfg):
    """v43 (2026-12-07, Cowork Panel Standard: each workflow has its own request queue, one QGIS serves all): when a
    QGIS with a listener is open for another workflow's queue, register this workflow's queue with it
    (<its queue>\also_watch.json) and wait for its heartbeat here. True when it serves this queue now."""
    try:
        home = open(HOME, encoding="utf-8").read().strip()
    except OSError:
        return False
    hb = os.path.join(home, "qgis_listener.alive")
    if not home or not os.path.exists(hb) or time.time() - os.path.getmtime(hb) > ALIVE_S:
        return False
    mine = queue_dir(cfg)
    if os.path.normcase(os.path.abspath(home)) == os.path.normcase(os.path.abspath(mine)):
        return False
    p = os.path.join(home, "also_watch.json")
    try:
        lst = json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        lst = []
    if os.path.normcase(mine) not in {os.path.normcase(x) for x in lst}:
        lst.append(mine)
        _write(p, lst)
    for _ in range(20):                    # the listener polls every 1.5 s
        if qgis_alive(cfg):
            return True
        time.sleep(0.25)
    return qgis_alive(cfg)


_TOAST = {}


def starting_toast(cfg, again=False):
    """2026-12-09 (operator: "nothing is happening when I click ... show in qgis"): a QGIS that is not open yet takes
    about a minute to load (orthophoto, online maps) before it takes the request, and the panel said nothing. Every
    panel starts QGIS through ensure_qgis, so the note is shown here: a small window on the panel that closes itself
    when QGIS answers (or after STARTING_S). Only from the panel's main (Tk) thread; never twice at once."""
    import threading
    try:
        import tkinter as tk
    except ImportError:
        return
    root = getattr(tk, "_default_root", None)
    if root is None or threading.current_thread() is not threading.main_thread():
        return
    w = _TOAST.get("w")
    try:
        if w is not None and w.winfo_exists():
            return
    except tk.TclError:
        pass
    try:
        w = tk.Toplevel(root)
    except tk.TclError:
        return
    _TOAST["w"] = w
    w.title("QGIS is starting")
    w.attributes("-topmost", True)
    w.resizable(False, False)
    tk.Label(w, text=("QGIS is still starting." if again else "QGIS is starting."), font=("Segoe UI", 11, "bold"),
             padx=16, pady=(8)).pack(anchor="w")
    tk.Label(w, justify="left", padx=16, wraplength=380,
             text="It takes about a minute: the orthophoto and the online maps load first. The layers you asked for "
                  "appear by themselves when it is ready; there is no need to press the button again.").pack(anchor="w")
    tk.Button(w, text="OK", width=8, command=w.destroy).pack(pady=8)
    t0 = time.time()

    def poll():
        try:
            if not w.winfo_exists():
                return
            if qgis_alive(cfg) or time.time() - t0 > STARTING_S:
                w.destroy()
                return
            w.after(2000, poll)
        except tk.TclError:
            pass
    w.after(2000, poll)


def ensure_qgis(cfg):
    """Start QGIS with the listener unless one is running (for this queue, or for another workflow's queue: then it
    takes this queue too). Returns True if it was started now."""
    if qgis_alive(cfg) or join_open_qgis(cfg):
        return False
    host = (cfg.get("city_terrain") or {}).get("config")       # the flood workflow: QGIS starts as the city DSM's
    if host and os.path.exists(host) and "point_cloud" not in cfg:   # viewer (its base layers, right-click helpers)
        try:                                                   # and takes the flood's queue too
            hcfg = json.load(open(host, encoding="utf-8"))
            p = os.path.join(queue_dir(hcfg), "also_watch.json")
            try:
                lst = json.load(open(p, encoding="utf-8"))
            except (OSError, ValueError):
                lst = []
            if os.path.normcase(queue_dir(cfg)) not in {os.path.normcase(x) for x in lst}:
                _write(p, lst + [queue_dir(cfg)])              # registered before QGIS starts: its first tick
            ensure_qgis(hcfg)                                  # already serves this queue
            open(os.path.join(queue_dir(cfg), "qgis_starting"), "w").write(str(time.time()))
            return True
        except (OSError, ValueError):
            pass
    mark = os.path.join(queue_dir(cfg), "qgis_starting")    # 2026-12-04: one QGIS at a time while it loads
    if os.path.exists(mark) and time.time() - os.path.getmtime(mark) < STARTING_S:
        starting_toast(cfg, again=True)
        return False
    open(mark, "w").write(str(time.time()))
    starting_toast(cfg)
    qbin, _ = tools(cfg)
    bat = os.path.join(qbin, "qgis-ltr.bat")
    q = write_base(cfg)
    env = dict(os.environ, DSM_VIEW_QUEUE=q,       # + the shared palette (2026-12-06), the same colours as the 3D view
               COWORK_PALETTE=os.path.join(HERE, "..", "..", "common", "cowork_ui", "palette.json"),
               COWORK_PYTHON=sys.executable,        # v40: right-click 3D / QT Modeler on any feature
               COWORK_VIEWERS=HERE)                 # v53: layer_orders.py (the order (b) plan)
    subprocess.Popen(f'"{bat}" --code "{os.path.join(HERE, "qgis_listener_boot.py")}"', env=env,   # CS3
                     creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)
                     | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    return True


# ------------------------------------------------------------------ QT Modeler

def show_qtm(cfg, path, req):
    """Start QT Modeler with the request's point clouds and surfaces on its command line."""
    _, exe = tools(cfg)
    # point clouds first: QT Modeler opens a LAS given after a surface with "QT Error 25002: File Open Error"
    # (tested 2026-11-17: Ground.las + DTM works in that order, not the other way round)
    files = [x["path"] for k in QTM_KINDS for x in req["layers"] if x["kind"] == k]
    skipped = [x["name"] for x in req["layers"] if x["kind"] not in QTM_KINDS]
    if not qtm_available(cfg):
        return set_status(path, "failed", "QT Modeler is not installed on this PC (it is optional): use the 3D "
                                          "view (Potree) or QGIS instead")
    if not files:
        return set_status(path, "failed", "QT Modeler opens only point clouds and surfaces from the "
                                          "command line; ask the AI agent for: " + ", ".join(skipped))
    bad = [f for f in files if not f.isascii()]
    if bad:
        return set_status(path, "failed", "QT Modeler cannot open non-ASCII paths: " + bad[0])
    p = subprocess.Popen([exe] + [os.path.normpath(f) for f in files], cwd=os.path.dirname(exe))
    note = f"QT Modeler started (process {p.pid}) with {len(files)} file(s)"
    if skipped:
        note += "; not loadable from the command line (ask the AI agent): " + ", ".join(skipped)
    r = set_status(path, "shown", note)
    r["qtm_pid"] = p.pid
    place_qtm(p.pid, *(req.get("_slot") or (0, 1)))
    _write(path, {k: v for k, v in r.items() if k != "_file"})
    return r


def place_qtm(pid, slot=0, slots=1, wait_s=60.0):
    """2026-12-09 (operator: F4a's QT Modeler "does not work as before"): QT Modeler reopens at the size it last
    had, and after a window was shrunk every new one came up as a bare 160 x 39 title bar. In the background: wait
    for the process's main window, then give it its share of the screen's work area (side by side when a request
    opens several windows). Windows only; never raises."""
    if os.name != "nt":
        return

    def run():
        try:
            import ctypes
            import ctypes.wintypes as W
            u = ctypes.windll.user32
            wa = W.RECT()
            u.SystemParametersInfoW(0x0030, 0, ctypes.byref(wa), 0)          # SPI_GETWORKAREA
            t0 = time.time()
            while time.time() - t0 < wait_s:
                found = []

                def cb(h, _):
                    pp = W.DWORD()
                    u.GetWindowThreadProcessId(h, ctypes.byref(pp))
                    if pp.value == pid and u.IsWindowVisible(h):
                        n = u.GetWindowTextLengthW(h)
                        b = ctypes.create_unicode_buffer(n + 1)
                        u.GetWindowTextW(h, b, n + 1)
                        if b.value.startswith("Quick Terrain Modeler"):
                            found.append(h)
                    return True
                u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, W.HWND, W.LPARAM)(cb), 0)
                if found:
                    h = found[0]
                    w = (wa.right - wa.left) // max(1, slots)
                    u.ShowWindow(h, 9)                                          # SW_RESTORE
                    u.MoveWindow(h, wa.left + slot * w, wa.top, w, wa.bottom - wa.top, True)
                    u.SetForegroundWindow(h)
                    return
                time.sleep(0.5)
        except Exception:  # noqa: BLE001 - placing a window never fails a request
            pass
    import threading
    threading.Thread(target=run, daemon=True).start()


def show_files_qtm(cfg, files, step="spot-check", note=""):
    """Open point clouds (by path) in a new QT Modeler window; recorded like any other viewing request."""
    rid = time.strftime("%Y%m%d_%H%M%S_") + "qtm"
    path = os.path.join(queue_dir(cfg), rid + ".json")
    req = {"id": rid, "date": time.strftime("%Y-%m-%d %H:%M:%S"), "step": step, "viewer": "qtm", "note": note,
           "layers": [{"id": f"f{i}", "name": os.path.basename(f), "path": f, "kind": "pointcloud"}
                      for i, f in enumerate(files)], "status": "queued"}
    _write(path, req)
    return show_qtm(cfg, path, req)


def show_mixed_qtm(cfg, clouds=(), surfaces=(), step="compare", note=""):
    """Open point clouds and surfaces (by path) in QT Modeler. QT Modeler opens only ONE surface per window from its
    command line (a second one gives 'QT Error 25002: File Open Error', 2026-11-27), so the first window gets the
    point clouds and the first surface, and every further surface opens in a window of its own (side by side)."""
    surfaces = list(surfaces)
    groups = [(list(clouds), surfaces[:1])] + [([], [s]) for s in surfaces[1:]]
    last = {}
    for gi, (cl, sf) in enumerate(groups):
        if not cl and not sf:
            continue
        rid = time.strftime("%Y%m%d_%H%M%S_") + f"qtm{gi}"
        path = os.path.join(queue_dir(cfg), rid + ".json")
        lays = ([{"id": f"c{i}", "name": os.path.basename(f), "path": f, "kind": "pointcloud"} for i, f in enumerate(cl)]
                + [{"id": f"s{i}", "name": os.path.basename(f), "path": f, "kind": "surface"} for i, f in enumerate(sf)])
        req = {"id": rid, "date": time.strftime("%Y-%m-%d %H:%M:%S"), "step": step, "viewer": "qtm",
               "note": f"{note} ({gi + 1}/{len(groups)})", "layers": lays, "status": "queued"}
        _write(path, req)
        n_ = sum(1 for c_, s_ in groups if c_ or s_)
        r = show_qtm(cfg, path, dict(req, _slot=(gi, n_)))
        if r.get("status") == "failed":
            return r
        last = r
        time.sleep(1.0)
    return last


def show_3d(cfg, x=None, y=None, label="spot", step=None, geom=None):
    """The 3D viewer (Potree) at a spot - the partner of every QT Modeler button (2026-12-05, operator: wherever QT
    Modeler can show something, Potree must too). Without a spot it just opens the viewer. Returns (ok, message)."""
    try:
        import potree_view
        cp = os.path.join(cfg["out_dir"], cowork_paths.site_file(cfg))
        P = potree_view.paths(cfg)
        if not os.path.exists(P["manifest"]) or not (json.load(open(P["manifest"], encoding="utf-8")).get("layers")):
            return False, ("The 3D copy is not built yet: the workflow's block 'Build the 3D viewer copy' "
                           "(potree_view.py build).")
        if x is None:
            potree_view.ensure_open(cfg, cp)
            return True, "3D viewer opened"
        potree_view.cmd_goto(cfg, cp, x, y, label, step=step, geom=geom)
        return True, f"3D viewer: {label}"
    except Exception as e:  # noqa: BLE001
        return False, f"The 3D viewer could not open: {e}"


def qtm_spot(cfg, x, y, label, step="review", points_only=False):
    """A review item's spot in QT Modeler (right-click in QGIS, 2026-12-02): D1's classified points (80 m, with a
    red pin on the spot), our DSM v1 as points coloured by its change against the contractor's DTM, and the
    contractor's DSM and DTM (300 m). The previous spot window is closed first."""
    if not qtm_available(cfg):                     # QT Modeler optional: the spot opens in Potree instead
        try:
            import potree_view
            cp = os.path.join(cfg["out_dir"], cowork_paths.site_file(cfg))
            potree_view.cmd_goto(cfg, cp, x, y, label)
            return {"status": "shown", "note": "QT Modeler not installed: shown in the 3D view (Potree)"}
        except Exception as e:  # noqa: BLE001
            return {"status": "failed", "note": f"QT Modeler not installed, and Potree could not open: {e}"}
    import d6_compare
    clouds = [] if points_only else d6_compare.clouds_for_qtm(cfg, x, y)      # D1 / D3: the points are the subject
    try:
        import d2_ground as d2g
        clouds = [d2g.clip_for_qtm(cfg, x, y, f"spot_{x:.0f}_{y:.0f}")[0]] + clouds
    except Exception:  # noqa: BLE001  (no classified points there)
        pass
    pf = os.path.join(queue_dir(cfg), "qtm_spot.pid")
    if os.path.exists(pf):
        try:
            close_qtm(int(open(pf).read().strip()), 3)
        except Exception:  # noqa: BLE001
            pass
    r = show_mixed_qtm(cfg, clouds, [], step, f"{label} ({x:.0f}, {y:.0f})")
    if r.get("qtm_pid"):
        open(pf, "w").write(str(r["qtm_pid"]))
    return r


def close_qtm(pid, wait_s=5):
    """Close a QT Modeler window this bridge started (viewing only: nothing to save). QT Modeler often
    ignores a polite close (it may wait on a dialog), so it is ended after wait_s seconds."""
    subprocess.run(["taskkill", "/PID", str(pid), "/T"], capture_output=True)
    t0 = time.time()
    while time.time() - t0 < wait_s:
        r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True)
        if str(pid) not in r.stdout:
            return
        time.sleep(0.5)
    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)


# ------------------------------------------------------------------ CLI (the agent's side)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("pending")
    sub.add_parser("list")
    d = sub.add_parser("done")
    d.add_argument("rid")
    d.add_argument("--note", default="")
    d.add_argument("--failed", action="store_true")
    s = sub.add_parser("show")
    s.add_argument("step_dir")
    s.add_argument("layer_ids", nargs="+")
    s.add_argument("--viewer", default="qgis", choices=("qgis", "qtm", "agent"))
    s.add_argument("--note", default="")
    q = sub.add_parser("qtm-spot", help="a spot (x y, site CRS) in QT Modeler: points + DSM, 300 m")
    q.add_argument("x", type=float)
    q.add_argument("y", type=float)
    q.add_argument("--label", default="spot")
    q.add_argument("--step", default="review")
    q.add_argument("--points-only", action="store_true", help="only the classified points")
    o = sub.add_parser("order", help="LO12: the QGIS layer order, by build (chronological) or by feature")
    o.add_argument("order", nargs="?", choices=ORDERS)
    o.add_argument("--by", default="operator")
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding="utf-8"))
    if a.cmd == "order":
        if a.order:
            set_order(cfg, a.order, a.by)
        print(get_order(cfg))
        return
    if a.cmd == "qtm-spot":
        r = qtm_spot(cfg, a.x, a.y, a.label, a.step, a.points_only)
        print(r.get("id"), r.get("status"), r.get("status_note", ""))
        return
    if a.cmd in ("pending", "list"):
        for r in requests(cfg):
            if a.cmd == "list" or r["status"] == "waiting_agent":
                print(f"{r['id']}  {r['status']:<14} {r.get('step')}: "
                      + ", ".join(x["name"] for x in r["layers"])
                      + (f"  | note: {r['note']}" if r.get("note") else ""))
                if a.cmd == "pending":
                    for x in r["layers"]:
                        print(f"     {x['kind']:<10} {x['path']}")
    elif a.cmd == "done":
        p = os.path.join(queue_dir(cfg), a.rid + ".json")
        r = set_status(p, "failed" if a.failed else "shown", a.note)
        print(r["id"], r["status"])
    else:
        r = request(cfg, a.step_dir, a.layer_ids, a.viewer, a.note)
        print(r["id"], r["status"], r.get("status_note", ""))


if __name__ == "__main__":
    main()
