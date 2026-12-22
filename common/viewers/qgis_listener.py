r"""
QGIS side of the viewer bridge (view_bridge.py). Runs inside QGIS, started by the bridge as

    qgis-ltr.bat --code qgis_listener.py          with DSM_VIEW_QUEUE=<site out_dir>\view_requests

It opens the base layers (orthophoto, town outline), then every 1.5 s looks for queued requests with
viewer "qgis" and adds their layers to this window, styled and grouped by step, zooms to them and marks
the request "shown" (or "failed" with the reason). It touches `qgis_listener.alive` so the bridge knows
this window is open. Closing QGIS ends it; the next tick starts a new window.

Also (2026-11-18): a layer whose file is rewritten while QGIS has it open (a new whole-town run) is reloaded
by itself; a request {"action": "reload_base"} replaces the Reference group with the layers of base.json
(e.g. after the orthophoto choice changed in D0), removing other copies of those files.
"""
import glob
import json
import os
import time

from qgis.core import (QgsColorRampShader, QgsMapLayer, QgsCoordinateReferenceSystem, QgsFillSymbol, QgsHillshadeRenderer,
                       QgsPalettedRasterRenderer, QgsPointCloudLayer, QgsProject, QgsRasterLayer, QgsRasterShader,
                       QgsRectangle, QgsSingleBandPseudoColorRenderer, QgsVectorLayer, QgsGraduatedSymbolRenderer,
                       QgsRendererRange, QgsPointCloudClassifiedRenderer, QgsPointCloudRgbRenderer,
                       QgsCategorizedSymbolRenderer, QgsRendererCategory, QgsLineSymbol, QgsMarkerSymbol, QgsSingleSymbolRenderer)
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtGui import QColor
from qgis.utils import iface

QUEUE = os.environ.get("DSM_VIEW_QUEUE", "")
HEARTBEAT = os.path.join(QUEUE, "qgis_listener.alive")
# view_bridge.LISTENER_VERSION must match; a QGIS started with an older listener is reported to the operator
# (close QGIS once, the next "Show in QGIS" reopens it with this code)
LISTENER_VERSION = 55
# v54 (2026-12-22, rows KIT_qgis_listener QL1): the heartbeat also carries a fingerprint of this code, so the bridge
# sees a changed listener without a version bump


def _code_hash():
    import hashlib
    try:
        with open(os.path.join(os.environ.get("COWORK_VIEWERS") or "", "qgis_listener.py"), "rb") as f_:
            return hashlib.sha1(f_.read()).hexdigest()[:8]
    except OSError:
        return "none"


CODE_HASH = _code_hash()

# the shared palette (v37, 2026-12-06, operator: blue is for the channel vectors only; QGIS and the 3D view use the
# same colours): common/cowork_ui/palette.json, its path passed by view_bridge as COWORK_PALETTE
def _palette():
    for p in (os.environ.get("COWORK_PALETTE", ""),
              os.path.join(os.path.dirname(QUEUE), "..", "..", "..", "common", "cowork_ui", "palette.json")):
        try:
            return json.load(open(p, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
    return {"channel": "#1e6fd9", "channel_dropped": "#9e9e9e", "class_water": "#4dd0c1",
            "status": {"yours": "#2e7d32", "provisional": "#7b4fc9", "waiting": "#ef9f27", "field": "#e24b4a",
                       "dropped": "#9e9e9e"},
            "status_label": {}, "change": {"lowered_far": "#4e2a0e", "lowered_near": "#b07a46", "same": "#bebebe",
                                           "raised_near": "#fc9272", "raised_far": "#a50f15"},
            "height_above_ground_ramp": ["#ffffcc", "#fed976", "#fd8d3c", "#e31a1c", "#800026"]}


PAL = _palette()
BLUE = PAL["channel"]

# ASPRS classes used by the DSM steps (pc_classify.py); water teal, not blue
CLASS_COLORS = [(1, "#9e9e9e", "Unassigned"), (2, "#a0522d", "Ground"), (3, "#b7e4a7", "Low vegetation"),
                (4, "#74c476", "Medium vegetation"), (5, "#238b45", "High vegetation"), (6, "#e31a1c", "Building"),
                (7, "#ff00ff", "Noise"), (9, PAL["class_water"], "Water"), (17, "#ff7f00", "Bridge deck")]


def _write(path, req):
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


def _status(path, req, status, note=""):
    req["status"], req["status_date"] = status, time.strftime("%Y-%m-%d %H:%M:%S")
    if note:
        req["status_note"] = note
    _write(path, req)


def style_raster(lyr, style):
    prov = lyr.dataProvider()
    if style == "classes":
        cls = [QgsPalettedRasterRenderer.Class(v, QColor(c), lab) for v, c, lab in CLASS_COLORS]
        lyr.setRenderer(QgsPalettedRasterRenderer(prov, 1, cls))
    elif style in ("hag", "doubt_raster"):
        hi = 30.0 if style == "hag" else 1.0
        sh = QgsColorRampShader(0, hi)
        sh.setColorRampType(QgsColorRampShader.Interpolated)
        r_ = PAL["height_above_ground_ramp"]           # v37: yellow to dark red, no blue
        sh.setColorRampItemList([QgsColorRampShader.ColorRampItem(0, QColor(r_[0]), "0"),
                                 QgsColorRampShader.ColorRampItem(hi * 0.1, QColor(r_[1])),
                                 QgsColorRampShader.ColorRampItem(hi * 0.3, QColor(r_[2])),
                                 QgsColorRampShader.ColorRampItem(hi * 0.6, QColor(r_[3])),
                                 QgsColorRampShader.ColorRampItem(hi, QColor(r_[4]), f"{hi:g}")])
        rs = QgsRasterShader()
        rs.setRasterShaderFunction(sh)
        lyr.setRenderer(QgsSingleBandPseudoColorRenderer(prov, 1, rs))
    elif style == "depth":                   # v42: water depth 0-2 m (no blue until the flood depth colour is chosen)
        r_ = PAL["height_above_ground_ramp"]
        sh = QgsColorRampShader(0.02, 2.0)
        sh.setColorRampType(QgsColorRampShader.Interpolated)
        sh.setColorRampItemList([QgsColorRampShader.ColorRampItem(0.02, QColor(255, 255, 204, 0), "dry"),
                                 QgsColorRampShader.ColorRampItem(0.05, QColor(r_[0]), "0.05 m"),
                                 QgsColorRampShader.ColorRampItem(0.3, QColor(r_[1]), "0.3"),
                                 QgsColorRampShader.ColorRampItem(0.6, QColor(r_[2]), "0.6"),
                                 QgsColorRampShader.ColorRampItem(1.0, QColor(r_[3]), "1"),
                                 QgsColorRampShader.ColorRampItem(2.0, QColor(r_[4]), "2 m or more")])
        rs = QgsRasterShader()
        rs.setRasterShaderFunction(sh)
        lyr.setRenderer(QgsSingleBandPseudoColorRenderer(prov, 1, rs))
    elif style == "cut":                     # D2 cut depth: 0 transparent, light to dark red up to 2 m
        sh = QgsColorRampShader(0, 2.0)
        sh.setColorRampType(QgsColorRampShader.Interpolated)
        sh.setColorRampItemList([QgsColorRampShader.ColorRampItem(0.01, QColor(255, 255, 178, 0), "0"),
                                 QgsColorRampShader.ColorRampItem(0.1, QColor("#fecc5c"), "0.1"),
                                 QgsColorRampShader.ColorRampItem(0.5, QColor("#fd8d3c"), "0.5"),
                                 QgsColorRampShader.ColorRampItem(1.0, QColor("#f03b20"), "1"),
                                 QgsColorRampShader.ColorRampItem(2.0, QColor("#bd0026"), "2 m")])
        rs = QgsRasterShader()
        rs.setRasterShaderFunction(sh)
        lyr.setRenderer(QgsSingleBandPseudoColorRenderer(prov, 1, rs))
    elif style == "canopy_m":                # v44 (2026-12-09): F4a height of trees taken off, 0 clear, 2-15 m greens
        sh = QgsColorRampShader(0, 15.0)
        sh.setColorRampType(QgsColorRampShader.Interpolated)
        sh.setColorRampItemList([QgsColorRampShader.ColorRampItem(0.5, QColor(255, 255, 255, 0), "0 (nothing taken off)"),
                                 QgsColorRampShader.ColorRampItem(1.0, QColor("#ffffcc"), "1 m (built-up, scrub)"),
                                 QgsColorRampShader.ColorRampItem(4.5, QColor("#c2e699"), "4.5 (orchard)"),
                                 QgsColorRampShader.ColorRampItem(6.0, QColor("#78c679"), "6 (rubber)"),
                                 QgsColorRampShader.ColorRampItem(10.0, QColor("#31a354"), "10 (forest)"),
                                 QgsColorRampShader.ColorRampItem(15.0, QColor("#006837"), "15 m or more")])
        rs = QgsRasterShader()
        rs.setRasterShaderFunction(sh)
        lyr.setRenderer(QgsSingleBandPseudoColorRenderer(prov, 1, rs))
        lyr.renderer().setOpacity(0.75)
    elif style == "terrain":
        lyr.setRenderer(QgsHillshadeRenderer(prov, 1, 315, 45))
    elif style == "ground_source_detail":    # v29: + 4 = DTM interpolated by the contractor (none of their points)
        cls = [QgsPalettedRasterRenderer.Class(1, QColor(0, 0, 0, 0), "1 DTM on a contractor ground point (not drawn)"),
               QgsPalettedRasterRenderer.Class(4, QColor(255, 140, 0, 150), "4 DTM interpolated by the contractor"),
               QgsPalettedRasterRenderer.Class(2, QColor(255, 210, 0, 170), "2 LiDAR ground (filtered by us)"),
               QgsPalettedRasterRenderer.Class(3, QColor(230, 0, 0, 190), "3 interpolated by us")]
        lyr.setRenderer(QgsPalettedRasterRenderer(prov, 1, cls))
    elif style == "canopy":                  # v30: D2 block c, 2 m cells with tree points
        cls = [QgsPalettedRasterRenderer.Class(1, QColor(40, 160, 60, 90), "1 trees, ground measured within 3 m"),
               QgsPalettedRasterRenderer.Class(2, QColor(230, 0, 200, 200), "2 trees, no ground point: guessed")]
        lyr.setRenderer(QgsPalettedRasterRenderer(prov, 1, cls))
    elif style == "ground_source":           # v28: D2's 1 DTM / 2 LiDAR / 3 interpolated - only the guessed cells show
        cls = [QgsPalettedRasterRenderer.Class(1, QColor(0, 0, 0, 0), "1 DTM (measured, not drawn)"),
               QgsPalettedRasterRenderer.Class(2, QColor(255, 210, 0, 170), "2 LiDAR ground (filtered by us)"),
               QgsPalettedRasterRenderer.Class(3, QColor(230, 0, 0, 190), "3 interpolated (no ground measured)")]
        lyr.setRenderer(QgsPalettedRasterRenderer(prov, 1, cls))
    elif style == "diff":                    # ours minus the contractor's: brown lowered, clear same, red raised (v37)
        sh = QgsColorRampShader(-2.0, 2.0)
        sh.setColorRampType(QgsColorRampShader.Interpolated)
        ch = PAL["change"]
        sh.setColorRampItemList([QgsColorRampShader.ColorRampItem(-2.0, QColor(ch["lowered_far"]), "-2 m (lowered)"),
                                 QgsColorRampShader.ColorRampItem(-0.5, QColor(ch["lowered_near"]), "-0.5"),
                                 QgsColorRampShader.ColorRampItem(-0.3, QColor(255, 255, 255, 0), "-0.3"),
                                 QgsColorRampShader.ColorRampItem(0.3, QColor(255, 255, 255, 0), "+0.3 (same)"),
                                 QgsColorRampShader.ColorRampItem(0.5, QColor(ch["raised_near"]), "+0.5"),
                                 QgsColorRampShader.ColorRampItem(2.0, QColor(ch["raised_far"]), "+2 m (raised)")])
        rs = QgsRasterShader()
        rs.setRasterShaderFunction(sh)
        lyr.setRenderer(QgsSingleBandPseudoColorRenderer(prov, 1, rs))
    lyr.triggerRepaint()


def style_vector(lyr, style):
    if style.startswith("qml:"):                         # v36 (2026-12-05): a style file next to the layer
        try:
            lyr.loadNamedStyle(style[4:])
            lyr.triggerRepaint()
        except Exception:  # noqa: BLE001
            pass
        return
    if style == "outline":
        lyr.renderer().setSymbol(QgsFillSymbol.createSimple(
            {"color": "0,0,0,0", "outline_color": "#e31a1c", "outline_width": "0.8"}))
    elif style == "doubt" and "doubt" in lyr.fields().names():
        ranges = []
        for lo, hi, col, lab in ((0, .2, "#1a9850", "low doubt"), (.2, .4, "#fee08b", "some doubt"),
                                 (.4, 1.01, "#d73027", "check this tile")):
            sym = QgsFillSymbol.createSimple({"color": "0,0,0,0", "outline_color": col, "outline_width": "0.9"})
            ranges.append(QgsRendererRange(lo, hi, sym, lab))
        lyr.setRenderer(QgsGraduatedSymbolRenderer("doubt", ranges))
    elif style == "gap":
        lyr.renderer().setSymbol(QgsFillSymbol.createSimple(
            {"color": "227,26,28,90", "style": "b_diagonal", "outline_color": "#e31a1c", "outline_width": "0.6"}))
    elif style == "canopy_stretch" and "cls" in lyr.fields().names():   # v31: D2 block c, channels under trees
        cats = []
        for val, col, w in (("guessed", "#e600c8", "3.2"), ("contractor guess", "#ff8c00", "2.0"),
                            ("trees, measured", "#2ca02c", "1.0"), ("open", "#bdbdbd", "0.8")):
            sym = QgsLineSymbol.createSimple({"line_color": col, "line_width": w, "capstyle": "round"})
            lab = {"guessed": "under trees, NO ground point: the bed is a guess",
                   "contractor guess": "contractor's DTM interpolated (mostly water in canals: block f)",
                   "trees, measured": "under trees, ground measured", "open": "open ground, measured"}[val]
            cats.append(QgsRendererCategory(val, sym, lab))
        lyr.setRenderer(QgsCategorizedSymbolRenderer("cls", cats))
    elif style == "channels" and "category" in lyr.fields().names():
        cats = []
        # v37: blue for every channel; solid = on the map, dashed = found by us (hidden / unmapped: not yet decided
        # here - their marks are in "D2 channels (status)"), dotted = connector, thin grey = flow path only
        for val, col, w, dash in (("mapped", BLUE, "1.2", "solid"), ("hidden", BLUE, "1.2", "dash"),
                                  ("unmapped", BLUE, "1.0", "dash"), ("flow path", "#9e9e9e", "0.4", "solid"),
                                  ("connector", BLUE, "0.8", "dot")):
            sym = QgsLineSymbol.createSimple({"line_color": col, "line_width": w, "line_style": dash})
            cats.append(QgsRendererCategory(val, sym, val))
        lyr.setRenderer(QgsCategorizedSymbolRenderer("category", cats))
    elif style in ("channels", "channels_thin") and "category" not in lyr.fields().names():
        # v47 (2026-12-10, operator: "why I dont see the OSM created channels"): a channel layer without the D2
        # 'category' field (F0 waterways, F1 canals, F1 run channels) fell through to QGIS's random default colour;
        # now the channel blue, thick, or thin for 'channels_thin' (a background set or a computed network)
        lyr.renderer().setSymbol(QgsLineSymbol.createSimple(
            {"line_color": BLUE, "line_width": "0.5" if style == "channels_thin" else "1.4", "capstyle": "round"}))
    elif style == "d8_spots" and "cls" in lyr.fields().names():   # v42: D8's spots by the nearest decision
        cats = []
        for val, col, lab in (("dsm", "#e31a1c", "DSM passage that does not work (fix in the DSM)"),
                              ("missed", "#e600c8", "no connection found here (a missed channel / culvert)"),
                              ("f6b", "#ff8c00", "a culvert / bridge added later in the HEC-RAS model"),
                              ("expected", "#9e9e9e", "decided / expected")):
            cats.append(QgsRendererCategory(val, QgsFillSymbol.createSimple(
                {"color": col + "40", "outline_color": col, "outline_width": "0.8"}), lab))
        lyr.setRenderer(QgsCategorizedSymbolRenderer("cls", cats))
    elif style.startswith("single:"):                    # v41: one colour from the palette's "layer" table
        k = style.split(":", 1)[1]
        col = (PAL.get("layer") or {}).get(k) or (k if k.startswith("#") else "#ff7f00")
        gt = lyr.geometryType()
        if gt == 0:
            sym = QgsMarkerSymbol.createSimple({"name": "circle", "color": col, "outline_color": "#000000",
                                                "outline_width": "0.2", "size": "2.6"})
        elif gt == 1:
            sym = QgsLineSymbol.createSimple({"line_color": col, "line_width": "1.0", "capstyle": "round"})
        else:
            sym = QgsFillSymbol.createSimple({"color": col + "40", "outline_color": col, "outline_width": "0.6"})
        # 2026-12-16: a layer may come with its own categorized style (in its GeoPackage): replace the renderer
        lyr.setRenderer(QgsSingleSymbolRenderer(sym))
    elif style == "channel_status" and "status" in lyr.fields().names():   # v37: as the 3D view (channels_3d.py)
        from qgis.core import QgsMarkerLineSymbolLayer, QgsSimpleMarkerSymbolLayer
        S, L = PAL["status"], PAL.get("status_label") or {}
        cats = []
        for val in ("yours", "map", "provisional", "waiting", "field", "dropped"):
            if lyr.geometryType() == 0:                  # crossings: a dot in the status colour
                if val == "map":
                    continue
                sym = QgsMarkerSymbol.createSimple({"name": "circle", "color": S[val], "outline_color": "#000000",
                                                    "outline_width": "0.1", "size": "1.8"})   # v38: smaller
            elif val in ("yours", "map"):
                sym = QgsLineSymbol.createSimple({"line_color": BLUE, "line_width": "1.4" if val == "yours" else "0.9",
                                                  "capstyle": "round"})
            elif val == "dropped":
                sym = QgsLineSymbol.createSimple({"line_color": PAL["channel_dropped"], "line_width": "0.4",
                                                  "line_style": "dash"})
            else:                                       # not yet yours: dashed blue + a dot in its status colour
                # v39: a white line under the dashes, so the gaps show even where the line runs along a solid one
                sym = QgsLineSymbol.createSimple({"line_color": "#ffffff", "line_width": "1.2", "capstyle": "flat"})
                from qgis.core import QgsSimpleLineSymbolLayer
                from qgis.PyQt.QtCore import Qt
                dl = QgsSimpleLineSymbolLayer(QColor(BLUE), 1.2, Qt.DashLine)
                sym.appendSymbolLayer(dl)
                ml = QgsMarkerLineSymbolLayer()
                try:
                    ml.setPlacements(QgsMarkerLineSymbolLayer.CentralPoint)
                except Exception:  # noqa: BLE001  (older QGIS)
                    ml.setPlacement(QgsMarkerLineSymbolLayer.CentralPoint)
                dot = QgsMarkerSymbol.createSimple({"name": "circle", "color": S[val], "outline_color": "#000000",
                                                    "outline_width": "0.2", "size": "2.4"})
                ml.setSubSymbol(dot)
                sym.appendSymbolLayer(ml)
            lab = {"map": "mapped canal (reference)"}.get(val) or L.get(val) or val
            cats.append(QgsRendererCategory(val, sym, lab))
        lyr.setRenderer(QgsCategorizedSymbolRenderer("status", cats))
    elif style.startswith("each:") and "label" in lyr.fields().names():   # one legend entry per feature (v14)
        col = style.split(":", 1)[1] or "#e31a1c"
        cats = []
        for f in lyr.getFeatures():
            lab = str(f["label"])
            if lyr.geometryType() == 1:
                sym = QgsLineSymbol.createSimple({"line_color": col, "line_width": "1.8", "capstyle": "round"})
            elif lyr.geometryType() == 2:
                sym = QgsFillSymbol.createSimple({"color": col + "66", "outline_color": col, "outline_width": "0.6"})
            else:
                sym = QgsMarkerSymbol.createSimple({"name": "circle", "color": col, "outline_color": "#000000",
                                                    "size": "3.0"})
            cats.append(QgsRendererCategory(lab, sym, lab))
        lyr.setRenderer(QgsCategorizedSymbolRenderer("label", cats))
    elif style == "fixes" and "kind" in lyr.fields().names():   # D2 fixes map (d2_fixes.py)
        cats = []
        if lyr.geometryType() == 1:                      # lines
            for val, col, w, dash in (("culvert", "#00897b", "1.8", "dash"), ("bridge", "#000000", "2.2", "solid"),
                                      ("valley link", "#e7298a", "1.6", "solid"), ("drawn channel", BLUE, "1.6", "solid"),
                                      ("burn", "#e31a1c", "1.4", "solid"), ("your line", "#ffd700", "3.0", "solid"),
                                      ("not connected", "#ff7f00", "2.4", "dot")):
                sym = QgsLineSymbol.createSimple({"line_color": col, "line_width": w, "line_style": dash,
                                                  "capstyle": "round"})
                cats.append(QgsRendererCategory(val, sym, val))
        else:
            for val, col, shp, sz in (("burn", "#e31a1c", "square", "2.6"), ("2D bridge", "#000000", "diamond", "3.2"),
                                      ("2D culvert", "#00897b", "circle", "3.0"), ("deck removed", "#999999", "square", "2.4"),
                                      ("barrier", "#6a3d9a", "triangle", "3.0"), ("none", "#cccccc", "circle", "1.8"),
                                      ("deck kept", "#666666", "diamond", "2.4"), ("dead end", "#ff7f00", "star", "4.2"),
                                      ("blocked", "#ff0000", "cross2", "5.0")):
                sym = QgsMarkerSymbol.createSimple({"name": shp, "color": col, "outline_color": "#000000",
                                                    "size": sz})
                cats.append(QgsRendererCategory(val, sym, val))
        lyr.setRenderer(QgsCategorizedSymbolRenderer("kind", cats))
    elif style == "blockages" and "really_blocked" in lyr.fields().names():   # D6 main-channel check
        cats = []
        for val, col, w, lab in ((True, "#e31a1c", "3.0", "blocked (lowest within 3 m > 0.3 m above the bed)"),
                                 (False, "#ff9900", "1.2", "line on a bank: open channel within 3 m")):
            sym = QgsLineSymbol.createSimple({"line_color": col, "line_width": w, "capstyle": "round"})
            cats.append(QgsRendererCategory(val, sym, lab))
        lyr.setRenderer(QgsCategorizedSymbolRenderer("really_blocked", cats))
    elif style == "main_channels":                       # the operator's main channels: wide, solid blue (v37)
        lyr.renderer().setSymbol(QgsLineSymbol.createSimple(
            {"line_color": BLUE, "line_width": "2.2", "capstyle": "round"}))
    elif style == "puddles" and "water_type" in lyr.fields().names():   # water in the canals
        cats = []
        for val, col in (("pool", "0,137,123,170"), ("puddle", "128,203,196,140")):   # v37: teal, blue = channels
            sym = QgsFillSymbol.createSimple({"color": col, "outline_color": "#00695c", "outline_width": "0.2"})
            cats.append(QgsRendererCategory(val, sym, val))
        lyr.setRenderer(QgsCategorizedSymbolRenderer("water_type", cats))
        try:
            from qgis.core import QgsPalLayerSettings, QgsVectorLayerSimpleLabeling
            pal = QgsPalLayerSettings()
            pal.fieldName = ("if(depth_m is null, if(water_type = 'pool', 'pool, default', ''), "
                             "to_string(depth_m) || ' m')")
            pal.isExpression = True
            lyr.setLabeling(QgsVectorLayerSimpleLabeling(pal))
            lyr.setLabelsEnabled(True)
        except Exception:
            pass
    elif style == "bc_results" and "role" in lyr.fields().names():   # v46 (2026-12-10): BC lines by role,
        from qgis.core import QgsPalLayerSettings, QgsVectorLayerSimpleLabeling  # labels, the line's graph on hover
        C = PAL.get("bc_role") or {}
        cats = []
        for val, w in (("inflow", "2.2"), ("both ways", "1.8"), ("outflow", "2.2"), ("tiny", "0.9")):
            sym = QgsLineSymbol.createSimple({"line_color": C.get(val, "#888888"), "line_width": w,
                                              "capstyle": "round"})
            cats.append(QgsRendererCategory(val, sym, val))
        lyr.setRenderer(QgsCategorizedSymbolRenderer("role", cats))
        try:
            pal = QgsPalLayerSettings()
            pal.fieldName = "label"
            pal.isExpression = False
            lyr.setLabeling(QgsVectorLayerSimpleLabeling(pal))
            lyr.setLabelsEnabled(True)
        except Exception:  # noqa: BLE001
            pass
        if "graph" in lyr.fields().names():
            lyr.setMapTipTemplate('<b>[% "label" %]</b><br>[% "suggested" %]<br>[% "look" %]<br>'
                                  '<img src="file:///[% "graph" %]" width="520">')
            try:
                iface.actionMapTips().setChecked(True)
            except Exception:  # noqa: BLE001
                pass
    elif style == "bc_arrows" and "angle" in lyr.fields().names():   # v46: the way the water crosses each line
        from qgis.core import QgsProperty, QgsSymbolLayer
        C = PAL.get("bc_role") or {}
        cats = []
        for val in ("inflow", "both ways", "outflow", "tiny"):
            sym = QgsMarkerSymbol.createSimple({"name": "arrow", "color": C.get(val, "#888888"),
                                                "outline_color": "#000000", "outline_width": "0.2",
                                                "size": "4.2" if val != "tiny" else "2.6"})
            try:
                sym.symbolLayer(0).setDataDefinedProperty(QgsSymbolLayer.PropertyAngle, QgsProperty.fromField("angle"))
            except Exception:  # noqa: BLE001
                pass
            cats.append(QgsRendererCategory(val, sym, val))
        lyr.setRenderer(QgsCategorizedSymbolRenderer("role", cats))
    elif style == "snapped":                             # map canals moved onto the valley
        lyr.renderer().setSymbol(QgsLineSymbol.createSimple(
            {"line_color": "#d7301f", "line_width": "0.5", "line_style": "dash"}))
    elif style == "crossings" and "kind" in lyr.fields().names():
        cats = []
        for val, col in (("bridge deck found", "#3B6D11"), ("mapped bridge", "#000000"),      # v37: no blue
                         ("mapped culvert", "#00897b"), ("candidate culvert", "#E24B4A")):
            sym = QgsMarkerSymbol.createSimple({"name": "circle", "color": "0,0,0,0", "outline_color": col,
                                                "outline_width": "0.8", "size": "4"})
            cats.append(QgsRendererCategory(val, sym, val))
        lyr.setRenderer(QgsCategorizedSymbolRenderer("kind", cats))
        if "xid" in lyr.fields().names():                 # the crossing's number, as in the panel and QTM
            try:
                from qgis.core import QgsPalLayerSettings, QgsVectorLayerSimpleLabeling
                pal = QgsPalLayerSettings()
                pal.fieldName = "xid"
                pal.isExpression = False
                lyr.setLabeling(QgsVectorLayerSimpleLabeling(pal))
                lyr.setLabelsEnabled(True)
            except Exception:
                pass
    elif style == "footprints":
        lyr.renderer().setSymbol(QgsFillSymbol.createSimple(
            {"color": "255,255,0,40", "outline_color": "#ffff00", "outline_width": "0.4"}))
    lyr.triggerRepaint()


def style_cloud(lyr, style):
    if style == "classes":
        cats = QgsPointCloudClassifiedRenderer.defaultCategories()
        r = QgsPointCloudClassifiedRenderer("Classification", cats)
        lyr.setRenderer(r)
    elif style == "rgb":
        lyr.setRenderer(QgsPointCloudRgbRenderer())
    lyr.triggerRepaint()


def find_loaded(path):
    """The loaded layer of this file; for 'file.gpkg|layername=x' the same layer of the file, not any layer."""
    want = os.path.normcase(path)
    for lyr in QgsProject.instance().mapLayers().values():
        src = lyr.source() if "|" in path else lyr.source().split("|")[0]
        if os.path.normcase(src) == want:
            return lyr
    return None


def show_only(group, layers):
    """A map view: these layers ticked and on top of the group in the request's order (first on top); the
    group's other layers unticked (not removed)."""
    ids = [lyr.id() for lyr in layers]
    for n in group.findLayers():
        if n.layerId() not in ids:
            n.setItemVisibilityChecked(False)
    for i, lyr in enumerate(layers):
        node = group.findLayer(lyr.id())
        if node is None:
            continue
        if node.parent() is not group:                 # in a sub-group (the fixes map): ticked, left in place
            tick_up(node)
            continue
        if group.children().index(node) != i:
            clone = node.clone()
            group.insertChildNode(i, clone)
            group.removeChildNode(node)
            node = clone
        node.setItemVisibilityChecked(True)


def tick_up(node):
    """Tick a layer node and every group above it: a layer ticked inside an unticked group stays hidden."""
    root = QgsProject.instance().layerTreeRoot()
    while node is not None and node is not root:
        node.setItemVisibilityChecked(True)
        node = node.parent()


def sub_group(group, path):
    """A nested group (v14): "Channel modifications" or "Channel modifications/Culverts"; created collapsed."""
    if not path:
        return group
    for name in str(path).split("/"):
        node = group.findGroup(name)
        if node is None:
            node = group.addGroup(name)
            node.setExpanded(False)
        group = node
    return group


def add_layer(x, group):
    """v53: add_layer, then the layer's declarations kept on it (LO13): id, feature, agent, rank, covers."""
    lyr = _add_layer(x, group)
    try:
        if lyr is not None:
            for k_, v_ in (("dsm_id", x.get("id")), ("dsm_feature", x.get("feature")), ("dsm_agent", x.get("agent")),
                           ("dsm_rank", json.dumps(x.get("rank"))), ("dsm_covers", json.dumps(x.get("covers") or [])),
                           ("dsm_overlay", "1" if x.get("overlay") else "")):
                if v_ is not None:
                    lyr.setCustomProperty(k_, str(v_))
    except Exception:  # noqa: BLE001
        pass
    return lyr


def _add_layer(x, group):
    """Add (or find) a layer. x["visible"] False (v10): a new layer is added unticked and copies already loaded
    keep their tick, so a relief can be at hand without covering the lines."""
    old = find_loaded(x["path"])
    if old is not None and x.get("rename") and old.name() != x.get("name"):
        old.setName(x["name"])                     # v27: the Input DSM's name carries its current state
    if old is not None and x.get("visible") is False:
        if x.get("kind") == "vector" and x.get("style"):
            style_vector(old, x["style"])
        return old
    if old is not None:
        root = QgsProject.instance().layerTreeRoot()
        want = os.path.normcase(x["path"])
        # every loaded copy of the file (a map view and a spot-check may each hold one), and their groups
        for lyr in QgsProject.instance().mapLayers().values():
            src = lyr.source() if "|" in x["path"] else lyr.source().split("|")[0]
            if os.path.normcase(src) == want:
                tick_up(root.findLayer(lyr.id()))
        if x.get("kind") == "vector" and x.get("style"):
            style_vector(old, x["style"])               # a newer style reaches layers already loaded
        return old
    kind, style = x.get("kind"), x.get("style", "")
    if kind == "xyz":                                     # online tiles (Google Satellite, OpenStreetMap)
        lyr = QgsRasterLayer(x["path"], x["name"], "wms")
        if not lyr.isValid():
            raise RuntimeError(f"QGIS could not open the online map {x['name']}")
        QgsProject.instance().addMapLayer(lyr, False)
        group.insertLayer(0, lyr)
        return lyr
    if kind in ("raster", "surface"):
        lyr = QgsRasterLayer(x["path"], x["name"])
    elif kind == "vector":
        lyr = QgsVectorLayer(x["path"], x["name"], "ogr")
    elif kind == "pointcloud":
        # a COPC file is already indexed: the "copc" provider streams it; "pdal" would index it again (hours)
        prov = "copc" if x["path"].lower().endswith(".copc.laz") else "pdal"
        lyr = QgsPointCloudLayer(x["path"], x["name"], prov)
    else:
        raise ValueError(f"unknown kind {kind}")
    if not lyr.isValid():
        raise RuntimeError(f"QGIS could not open {x['path']}")
    if kind in ("raster", "surface"):
        style_raster(lyr, style or ("terrain" if kind == "surface" else ""))
    elif kind == "vector":
        style_vector(lyr, style)
    else:
        style_cloud(lyr, style)
    _remember(lyr, x["path"])
    QgsProject.instance().addMapLayer(lyr, False)
    node = group.insertLayer(_slot(group, kind), lyr)
    if x.get("visible") is False and node is not None:
        node.setItemVisibilityChecked(False)
    return lyr


def _slot(group, kind):
    """Where a new layer goes in its group: vectors and point clouds on top, rasters (a relief, classes) below
    the group's vector layers, so an opaque relief never hides the lines and points (v4, 2026-11-24)."""
    if kind not in ("raster", "surface"):
        return 0
    kids = group.children()
    for i, ch in enumerate(kids):
        lyr = ch.layer() if hasattr(ch, "layer") else None
        if lyr is not None and lyr.type() == QgsMapLayer.RasterLayer:
            return i
    return len(kids)


def _remember(lyr, path):
    try:
        lyr.setCustomProperty("dsm_mtime", str(os.path.getmtime(path.split("|")[0])))
    except OSError:
        pass


def reload_changed():
    """Reload layers whose file changed on disk since QGIS opened it (otherwise QGIS keeps reading the old
    file's tiles and shows 'TIFFReadEncodedTile failed')."""
    for lyr in QgsProject.instance().mapLayers().values():
        src = lyr.source().split("|")[0]
        if not os.path.isfile(src):
            continue
        try:
            now = str(os.path.getmtime(src))
        except OSError:
            continue
        was = lyr.customProperty("dsm_mtime")
        if was is None:
            lyr.setCustomProperty("dsm_mtime", now)
        elif was != now:
            if lyr.type() == QgsMapLayer.VectorLayer:
                # a layer rewritten inside its GeoPackage (engines overwrite it while QGIS has it open):
                # reload() keeps the old features, so the source is opened again (v11, 2026-11-25)
                lyr.setDataSource(lyr.source(), lyr.name(), lyr.providerType())
            else:
                lyr.reload()
            lyr.triggerRepaint()
            lyr.setCustomProperty("dsm_mtime", now)


def reload_base():
    """Replace the Reference group with base.json's layers; other copies of those files are removed."""
    p = os.path.join(QUEUE, "base.json")
    b = json.load(open(p, encoding="utf-8"))
    paths = {os.path.normcase(x["path"]) for x in b["layers"] if x.get("kind") != "xyz"}
    root = QgsProject.instance().layerTreeRoot()
    g = root.findGroup("Reference")
    drop = [lyr.id() for lyr in QgsProject.instance().mapLayers().values()
            if os.path.normcase(lyr.source().split("|")[0]) in paths]
    if g is not None:
        drop += [n.layerId() for n in g.findLayers()]
    QgsProject.instance().removeMapLayers(list(set(drop)))
    if g is not None:
        root.removeChildNode(g)
    open_base()


def group_for(name):
    root = QgsProject.instance().layerTreeRoot()
    g = root.findGroup(name)
    return g if g is not None else root.insertGroup(0, name)


def zoom(layers):
    """Zoom to the layers. v51 (2026-12-14, operator: a step's Show zoomed to the wrong place): each layer's extent is
    transformed to the map's CRS first (a layer in degrees, e.g. YOUR corrections, threw the union off)."""
    from qgis.core import QgsCoordinateTransform
    ext = QgsRectangle()
    dest = iface.mapCanvas().mapSettings().destinationCrs()
    for lyr in layers:
        e = lyr.extent()
        if e.isEmpty():
            continue
        try:
            if lyr.crs().isValid() and lyr.crs() != dest:
                e = QgsCoordinateTransform(lyr.crs(), dest, QgsProject.instance()).transformBoundingBox(e)
        except Exception:  # noqa: BLE001 - a layer that cannot be transformed does not take part in the zoom
            continue
        if not e.isEmpty():
            ext.combineExtentWith(e)
    if not ext.isEmpty():
        ext.scale(1.05)
        iface.mapCanvas().setExtent(ext)
        iface.mapCanvas().refresh()


def goto(p):
    """A red labelled marker at (x, y) in the project CRS (layer 'Spot-check markers'), zoomed to 1:500."""
    from qgis.core import QgsFeature, QgsGeometry, QgsPointXY, QgsField, QgsMarkerSymbol, QgsPalLayerSettings, \
        QgsVectorLayerSimpleLabeling, QgsTextFormat
    from qgis.PyQt.QtCore import QVariant
    crs = QgsProject.instance().crs().authid()
    found = QgsProject.instance().mapLayersByName("Spot-check markers")
    if found:
        lyr = found[0]
    else:
        # v26: kept in a small file (view_requests\spot_markers.gpkg, new each QGIS session), not a temporary
        # layer - QGIS asked on every close whether to discard the temporary layer (operator, 12-02)
        from qgis.core import QgsVectorFileWriter, QgsCoordinateTransformContext
        mem = QgsVectorLayer(f"Point?crs={crs}", "Spot-check markers", "memory")
        mem.dataProvider().addAttributes([QgsField("label", QVariant.String)])
        mem.updateFields()
        fp = os.path.join(QUEUE, "spot_markers.gpkg")
        o_ = QgsVectorFileWriter.SaveVectorOptions()
        o_.driverName, o_.layerName = "GPKG", "markers"
        o_.actionOnExistingFile = QgsVectorFileWriter.CreateOrOverwriteFile
        QgsVectorFileWriter.writeAsVectorFormatV3(mem, fp, QgsCoordinateTransformContext(), o_)
        lyr = QgsVectorLayer(fp + "|layername=markers", "Spot-check markers", "ogr")
        if not lyr.isValid():
            lyr = mem
        lyr.renderer().setSymbol(QgsMarkerSymbol.createSimple({"name": "circle", "color": "255,0,0,60",
                                                               "outline_color": "#ff0000", "size": "8",
                                                               "outline_width": "0.8"}))
        ls = QgsPalLayerSettings()
        ls.fieldName = "label"
        tf = QgsTextFormat()
        tf.setColor(QColor("#ff0000"))
        tf.setSize(11)
        ls.setFormat(tf)
        lyr.setLabeling(QgsVectorLayerSimpleLabeling(ls))
        lyr.setLabelsEnabled(True)
        QgsProject.instance().addMapLayer(lyr, False)
        QgsProject.instance().layerTreeRoot().insertLayer(0, lyr)
    f = QgsFeature(lyr.fields())
    f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(p["x"], p["y"])))
    f.setAttribute("label", p.get("label", ""))
    lyr.dataProvider().addFeatures([f])
    lyr.triggerRepaint()
    c = iface.mapCanvas()
    c.setCenter(QgsPointXY(p["x"], p["y"]))
    c.zoomScale(500)
    c.refresh()


def open_base():
    p = os.path.join(QUEUE, "base.json")
    if not os.path.exists(p):
        return
    b = json.load(open(p, encoding="utf-8"))
    QgsProject.instance().setCrs(QgsCoordinateReferenceSystem(f"EPSG:{b['epsg']}"))
    g = group_for("Reference")
    added = []
    for x in reversed(b["layers"]):
        try:
            added.append(add_layer(x, g))
        except Exception:                       # a missing base layer must not stop the listener
            pass
    sink_reference()
    zoom([lyr for lyr in added if lyr.providerType() != "wms"])     # not the world extent of online maps


def sink_reference():
    """v52 (2026-12-16, operator: "raster layers must be at the bottom"): the Reference group (orthophoto, online
    maps, the reference surface) is the last group of the list, so its rasters are below every vector; its lines
    (town outline, work area) go to the Outlines group above the rasters. Run after the Reference group is (re)loaded
    and after every request, whatever restack did."""
    root = QgsProject.instance().layerTreeRoot()
    ref = root.findGroup("Reference")
    if ref is None:
        return
    outl = root.findGroup(OUTL_GROUP)
    for n in list(ref.findLayers()):
        if n.layer() is not None and n.layer().type() == QgsMapLayer.VectorLayer:
            if outl is None:
                outl = root.insertGroup(root.children().index(ref), OUTL_GROUP)
            _move(n, outl, len(outl.children()))
    ref = root.findGroup("Reference")
    surf = root.findGroup(SURF_GROUP)
    kids = root.children()
    if kids[-1] is ref and (surf is None or (len(kids) > 1 and kids[-2] is surf)):
        return                                            # already in place: nothing moved
    if surf is not None:                                  # the step's surfaces just above the Reference rasters
        _move(surf, root, len(root.children()))
    ref = root.findGroup("Reference")
    _move(ref, root, len(root.children()))


# ------------------------------------------------------------------ step views (v28, 2026-12-03)
# Operator 12-03: "when I am in each step, I should automatically see that step and other necessary layers only".
# A view request replaces what is loaded: kept are the Reference group (orthophoto, outlines), the group KEPT_GROUP
# (drag any layer there to keep it across views) and the spot-check markers; everything else is removed from the
# project (the files are untouched). A layer with unsaved edits stops the switch.
KEPT_GROUP = "Kept (drag layers here to keep them)"


# ------------------------------------------------------------------ one layer order for every panel (v32, 2026-12-03)
# Operator: "current panel vector layer highest, past vector layers lower, followed by input DSM and orthos";
# earlier blocks' layers stay loaded, unticked, tagged with their block. Top to bottom:
#   Spot-check markers | this block's group (review layer, YOUR corrections layer, the block's vectors) |
#   earlier blocks' groups (vectors, unticked, collapsed) | Outlines (Reference's lines) | Kept (untouched) |
#   Surfaces (this block's rasters first, then the others, unticked) | Reference (orthophotos)
SURF_GROUP, OUTL_GROUP = "Surfaces (rasters: this block's first)", "Outlines"
MARKERS = "Spot-check markers"
_CUR = {"tag": ""}


def _tag_of(req):
    """The block a request belongs to: 'D2 c', or the step alone ('D3') when the panel did not say."""
    import re
    v = req.get("view") or {}
    m = re.match(r"^(D\d)\s+view:\s*([a-z])\.", v.get("title") or "")
    if m:
        return f"{m.group(1)} {m.group(2)}"
    if req.get("block"):
        return str(req["block"]).strip()
    for s in ((req.get("review") or {}).get("step"), req.get("step")):
        m = re.match(r"^(D\d)([a-z])?(?![a-z])", str(s or ""))
        if m:
            return m.group(1) + (f" {m.group(2)}" if m.group(2) else "")
    # v45 (2026-12-09): a flood step's view ('F0', 'F4a', 'F6b') - before, it had no tag, so its layers were not
    # restacked: a reused raster stayed under other blocks' reliefs (F0 e's satellite image under two hillshades)
    m = re.match(r"^(F\d[a-z]?)$", str(v.get("step") or "").strip())
    if m:
        return m.group(1)
    # v52 (2026-12-16): any step id (N1b, N5, G1 ...) asked for alone - before, only D and F steps were tagged, so an
    # N step's request without a block was never restacked: new layers on top, the loaded ones where they were
    for s in (v.get("step"), req.get("step")):
        m = re.match(r"^([A-Z]\d+[a-z]?)$", str(s or "").strip())
        if m:
            return m.group(1)
    return ""


def _is_cur(t, tag):
    """A layer tagged t belongs to the current block: the same block, or a block of the step asked for alone."""
    return bool(t) and (t == tag or (" " not in tag and t.split(" ")[0] == tag))


def _set_tag(lyr, tag):
    import re
    if lyr is None or not tag or lyr.name() == MARKERS:
        return
    base = re.sub(r"^\[[^\]]*\]\s*", "", lyr.name())
    lyr.setCustomProperty("dsm_tag", tag)
    if lyr.name() != f"[{tag}] {base}":
        lyr.setName(f"[{tag}] {base}")


def _top(node):
    root = QgsProject.instance().layerTreeRoot()
    while node.parent() is not None and node.parent() is not root:
        node = node.parent()
    return node


def _move(node, group, idx):
    """Move a layer-tree node to group[idx] (clone + remove: QGIS has no move); returns the node now in place."""
    if node.parent() is group and group.children().index(node) == idx:
        return node
    c = node.clone()
    group.insertChildNode(idx, c)
    node.parent().removeChildNode(node)
    return c


def _special(name):
    return name in ("Reference", KEPT_GROUP, SURF_GROUP, OUTL_GROUP)


def tag_group(tag, title=None):
    """The group of a block (found by its tag, so a view and the block's review share it), renamed to the title."""
    root = QgsProject.instance().layerTreeRoot()
    g = next((c for c in root.children() if hasattr(c, "addGroup") and c.customProperty("dsm_tag") == tag), None)
    if g is None:
        g = root.insertGroup(0, title or tag)
        g.setCustomProperty("dsm_tag", tag)
    elif title and g.name() != title:
        g.setName(title)
    return g


def _close_reviews(tag):
    """Other blocks' reviews close (toolbar, keys, item list); their layers stay, unticked."""
    for step in list(_REV):
        r = _REV[step]
        lyr = QgsProject.instance().mapLayer(r.get("lyr"))
        if lyr is not None and _is_cur(lyr.customProperty("dsm_tag") or "", tag):
            continue
        if r.get("bar") is not None:
            r["bar"].hide()
        for sc in r.get("keys", []):
            sc.setEnabled(False)
        if _DOCK.get("step") == step and _DOCK.get("w") is not None:
            _DOCK["w"].hide()
            _DOCK["step"] = None
        del _REV[step]


def restack(tag, title, cur, exclusive=False, review_id=None, corr_id=None):
    """Put every layer in its place (see the order above). cur: this request's layers, top first; exclusive (a
    view, a map 'only'): the block's other layers are unticked too (the open review layer stays)."""
    if not tag:
        return
    proj = QgsProject.instance()
    root = proj.layerTreeRoot()
    _CUR["tag"] = tag
    cur = [lyr for lyr in cur if lyr is not None and lyr.name() != MARKERS]
    for lyr in cur:
        _set_tag(lyr, tag)
    cur_ids = [lyr.id() for lyr in cur]
    rev_ids = {r.get("lyr") for r in _REV.values()}
    G = tag_group(tag, title)
    for lyr in cur:
        lyr.setCustomProperty("dsm_gtitle", G.name())      # v53: order (a) rebuilds the block's group with it
    ref = root.findGroup("Reference")
    outl = root.findGroup(OUTL_GROUP) or root.addGroup(OUTL_GROUP)
    kept = root.findGroup(KEPT_GROUP)
    if kept is None:
        kept = root.addGroup(KEPT_GROUP)
        kept.setExpanded(False)
    surf = root.findGroup(SURF_GROUP) or root.addGroup(SURF_GROUP)
    if ref is not None:                                   # Reference's lines (town outline, work area) up
        for n in list(ref.findLayers()):
            if n.layer() is not None and n.layer().type() == QgsMapLayer.VectorLayer:
                _move(n, outl, len(outl.children()))
    for n in list(root.findLayers()):
        lyr = n.layer()
        if lyr is None or lyr.name() == MARKERS:
            continue
        top = _top(n)
        if top in (ref, outl, kept):
            continue
        t = lyr.customProperty("dsm_tag") or ""
        here = lyr.id() in cur_ids or _is_cur(t, tag)
        if not here or (exclusive and lyr.id() not in cur_ids and lyr.id() not in rev_ids):
            n.setItemVisibilityChecked(False)
        if lyr.type() == QgsMapLayer.RasterLayer:
            if top is not surf:
                _move(n, surf, len(surf.children()))
        elif here and top is not G:
            _move(n, G, len(G.children()))
    # this block's group: the review layer, YOUR corrections layer, the request's layers, the rest, sub-groups
    order = [i for i in (review_id, corr_id) if i] + cur_ids
    kids = G.children()
    direct = [c for c in kids if hasattr(c, "layerId")]
    subs = [c for c in kids if not hasattr(c, "layerId")]
    direct.sort(key=lambda c: order.index(c.layerId()) if c.layerId() in order else len(order))
    for i, c in enumerate(direct + subs):
        _move(c, G, i)
    G.setExpanded(True)
    if any(c.isVisible() for c in G.findLayers()):
        G.setItemVisibilityChecked(True)
    # Surfaces: this block's rasters first (in the request's order), then the others as they were
    sk = [c for c in surf.children() if hasattr(c, "layerId")]
    sk.sort(key=lambda c: (cur_ids.index(c.layerId()) if c.layerId() in cur_ids else len(cur_ids)))
    for i, c in enumerate(sk):
        _move(c, surf, i)
    surf.setItemVisibilityChecked(True)
    # the groups in order; earlier blocks' groups collapsed; empty ones go
    tops = root.children()
    marks = [c for c in tops if hasattr(c, "layerId") and c.layer() is not None and c.layer().name() == MARKERS]
    past = [c for c in tops if c is not G and c not in marks and not _special(c.name())]
    for c in past:
        if hasattr(c, "addGroup"):
            if not c.findLayers():
                root.removeChildNode(c)
                continue
            c.setExpanded(False)
    past = [c for c in root.children() if c is not G and c not in marks and not _special(c.name())]
    seq = marks + [G] + past + [outl, kept, surf] + ([ref] if ref is not None else [])
    for i, c in enumerate(seq):
        _move(c, root, i)
    _close_reviews(tag)


def clear_past():
    """'Remove the earlier blocks' layers' (City DSM menu): only when the operator asks. Kept, Reference, Outlines
    and the current block stay; a layer with unsaved edits stops it."""
    tag = _CUR["tag"]
    proj = QgsProject.instance()
    root = proj.layerTreeRoot()
    go = []
    for n in root.findLayers():
        lyr = n.layer()
        if lyr is None or lyr.name() == MARKERS or _top(n).name() in ("Reference", KEPT_GROUP, OUTL_GROUP):
            continue
        if not _is_cur(lyr.customProperty("dsm_tag") or "", tag):
            go.append(lyr)
    dirty = [x.name() for x in go if x.type() == QgsMapLayer.VectorLayer and x.isEditable() and x.isModified()]
    if dirty:
        iface.messageBar().pushWarning("Not removed", "Unsaved edits in: " + ", ".join(dirty) + ". Save or "
                                       "discard them first.")
        return
    _close_reviews(tag)
    keep = {n.layerId() for n in root.findLayers() if _top(n).name() in ("Reference", KEPT_GROUP, OUTL_GROUP)}
    proj.removeMapLayers([x.id() for x in go if x.id() not in keep])
    for c in list(root.children()):
        if hasattr(c, "addGroup") and not _special(c.name()) and not c.findLayers():
            root.removeChildNode(c)
    iface.messageBar().pushInfo("City DSM", f"{len(go)} earlier layer(s) removed; {tag or 'this block'} kept.")


def _menu():
    try:
        from qgis.PyQt.QtWidgets import QAction
        a = QAction("Remove the earlier blocks' layers", iface.mainWindow())
        a.triggered.connect(clear_past)
        iface.addPluginToMenu("City DSM", a)
        _CUR["action"] = a
    except Exception:  # noqa: BLE001
        pass


# ------------------------------------------------------------------ two layer orders (v53, rows LO11-LO17)
# Operator 2026-12-16: "2 type of order of layers a) chronological b) by feature by creation agent in chronological
# order". (a) 'build': one group per block (restack above). (b) 'feature': one group per feature type, a sub-group per
# creation agent, newest on top. Only the vector layers move; rasters stay in Surfaces, the Reference group last.
ORDER_FILE = "view_order.json"
_ORDER = {"mtime": None, "order": "build", "acts": {}}


def get_order():
    try:
        o = json.load(open(os.path.join(QUEUE, ORDER_FILE), encoding="utf-8")).get("order")
    except (OSError, ValueError):
        o = None
    return o if o in ("build", "feature") else "build"


def set_order(order):
    """The toolbar / menu switch: the record first (every queue this QGIS serves), then the layers."""
    rec = {"order": order, "by": "operator (QGIS)", "date": time.strftime("%Y-%m-%d %H:%M:%S")}
    for q_ in queues():
        try:
            _write(os.path.join(q_, ORDER_FILE), rec)
        except Exception:  # noqa: BLE001
            pass
    apply_order(order)


def _rank(lyr):
    try:
        r = json.loads(lyr.customProperty("dsm_rank") or "null")
    except ValueError:
        r = None
    if not r:
        return (-9, "", 0)
    return (r[0] if isinstance(r[0], (int, float)) else -9, str(r[1] or ""), r[2] if isinstance(r[2], (int, float)) else 0)


def _movable():
    """The vector layer nodes the orders move (not Reference, Kept, Outlines, markers)."""
    root = QgsProject.instance().layerTreeRoot()
    out = []
    for n in root.findLayers():
        lyr = n.layer()
        if lyr is None or lyr.name() == MARKERS or lyr.type() != QgsMapLayer.VectorLayer:
            continue
        if _top(n).name() in ("Reference", KEPT_GROUP, OUTL_GROUP, SURF_GROUP):
            continue
        out.append(n)
    return out


def _feature(lyr):
    import re
    f = lyr.customProperty("dsm_feature") or ""
    if f:
        return f
    n = re.sub(r"^\[[^\]]*\]\s*", "", lyr.name())
    return n.split(":")[0].strip()[:60] or "Other"


def _geo(lyr):
    try:
        from qgis.core import QgsWkbTypes
        return {QgsWkbTypes.PointGeometry: 3, QgsWkbTypes.LineGeometry: 2, QgsWkbTypes.PolygonGeometry: 1}.get(
            lyr.geometryType(), 0)
    except Exception:  # noqa: BLE001
        return 0


def _tops_in_place(groups):
    """Markers, the given groups, then Outlines, Kept, Surfaces, Reference (LO10); empty block / feature groups go."""
    root = QgsProject.instance().layerTreeRoot()
    for c in list(root.children()):
        if hasattr(c, "addGroup") and not _special(c.name()) and c not in groups and not c.findLayers():
            root.removeChildNode(c)
    tops = root.children()
    marks = [c for c in tops if hasattr(c, "layerId") and c.layer() is not None and c.layer().name() == MARKERS]
    rest = [c for c in root.children() if c not in marks and c not in groups and not _special(c.name())]
    spec = [root.findGroup(n) for n in (OUTL_GROUP, KEPT_GROUP, SURF_GROUP, "Reference")]
    for i, c in enumerate(marks + list(groups) + rest + [g for g in spec if g is not None]):
        _move(c, root, i)


def _orders():
    import sys
    d = os.environ.get("COWORK_VIEWERS") or ""
    if d and d not in sys.path:
        sys.path.insert(0, d)
    import layer_orders
    return layer_orders


def feature_order():
    """(b): Feature type > creation agent > layers, newest on top; points above lines above areas (LO14). The plan is
    layer_orders.plan (the same rules the situation tests check)."""
    root = QgsProject.instance().layerTreeRoot()
    LO = _orders()
    byid, items = {}, []
    for n in _movable():
        lyr = n.layer()
        byid[lyr.id()] = lyr
        try:
            rk = json.loads(lyr.customProperty("dsm_rank") or "null")
        except ValueError:
            rk = None
        items.append({"id": lyr.id(), "feature": _feature(lyr), "agent": lyr.customProperty("dsm_agent") or "build",
                      "rank": rk, "geo": {3: "point", 2: "line", 1: "polygon"}.get(_geo(lyr))})
    groups = []
    for f, agents in LO.plan(items):
        g = next((c for c in root.children() if hasattr(c, "addGroup") and c.customProperty("dsm_fgroup") == f), None)
        if g is None:
            g = root.insertGroup(0, f)
            g.setCustomProperty("dsm_fgroup", f)
        for i, (a, ids) in enumerate(agents):
            sg = g.findGroup(a)
            if sg is None:
                sg = g.addGroup(a)
            sg = _move(sg, g, i)
            for j, lid in enumerate(ids):
                n = root.findLayer(lid)
                if n is not None:
                    _move(n, sg, j)
            vis = any(x.itemVisibilityChecked() for x in sg.findLayers())
            sg.setItemVisibilityChecked(vis)
            sg.setExpanded(vis)
        for c in list(g.children()):                       # agents no longer there
            if hasattr(c, "addGroup") and not c.findLayers():
                g.removeChildNode(c)
        vis = any(x.itemVisibilityChecked() for x in g.findLayers())
        g.setItemVisibilityChecked(vis)
        g.setExpanded(vis)
        groups.append(g)
    _tops_in_place(groups)


def build_order():
    """(a): every layer back in its block's group (its tag), the groups newest first (LO1-LO10)."""
    root = QgsProject.instance().layerTreeRoot()
    B = {}
    for n in _movable():
        lyr = n.layer()
        B.setdefault(lyr.customProperty("dsm_tag") or "", []).append(lyr)
    order = sorted(B, key=lambda t: max(_rank(x) for x in B[t]), reverse=True)
    cur = _CUR.get("tag") or ""
    if cur in order:
        order.remove(cur)
        order.insert(0, cur)
    groups = []
    for t in order:
        title = next((x.customProperty("dsm_gtitle") for x in B[t] if x.customProperty("dsm_gtitle")), None)
        g = tag_group(t, title) if t else group_for("Results")
        for j, lyr in enumerate(sorted(B[t], key=_rank, reverse=True)):
            n = root.findLayer(lyr.id())
            if n is not None and _top(n) is not g:
                _move(n, g, j)
        g.setExpanded(t == cur)
        groups.append(g)
    for c in list(root.children()):                        # the feature groups go
        if hasattr(c, "addGroup") and c.customProperty("dsm_fgroup") and not c.findLayers():
            root.removeChildNode(c)
    _tops_in_place(groups)


def apply_covers(pairs):
    """LO15: a layer ticked by a request unticks (still loaded) the layers it covers."""
    root = QgsProject.instance().layerTreeRoot()
    cov = set()
    for lyr, x in pairs:
        if lyr is not None and x.get("visible") is not False:
            cov |= set(x.get("covers") or [])
    if not cov:
        return
    for n in root.findLayers():
        lyr = n.layer()
        if lyr is not None and str(lyr.customProperty("dsm_id") or "").split("@")[0] in cov:
            n.setItemVisibilityChecked(False)


def apply_order(order=None):
    order = order or get_order()
    try:
        (feature_order if order == "feature" else build_order)()
        sink_reference()
    except Exception as e:  # noqa: BLE001 - the order never stops the listener
        iface.messageBar().pushWarning("City DSM", f"layer order: {e}")
    for k_, a_ in _ORDER["acts"].items():
        a_.setChecked(k_ == order)
    _ORDER["order"] = order


def _order_watch():
    p = os.path.join(QUEUE, ORDER_FILE)
    m = os.path.getmtime(p) if os.path.exists(p) else None
    if m != _ORDER["mtime"]:
        _ORDER["mtime"] = m
        if get_order() != _ORDER["order"]:
            apply_order()


def _order_menu():
    """The switch (LO12): the City DSM menu and a 'Layer order' toolbar."""
    try:
        from qgis.PyQt.QtWidgets import QAction, QActionGroup
        grp = QActionGroup(iface.mainWindow())
        bar = iface.mainWindow().addToolBar("Layer order")
        bar.setObjectName("dsm_layer_order")
        for k_, t_ in (("build", "Layer order: by build (chronological)"),
                       ("feature", "Layer order: by feature, then who made it")):
            a = QAction(t_, iface.mainWindow())
            a.setCheckable(True)
            a.setChecked(get_order() == k_)
            a.triggered.connect(lambda _c=False, k__=k_: set_order(k__))
            grp.addAction(a)
            iface.addPluginToMenu("City DSM", a)
            bar.addAction(a)
            _ORDER["acts"][k_] = a
        _ORDER["order"] = get_order()
    except Exception:  # noqa: BLE001
        pass


def _top_nodes_to_clear(keep_prefix=None, keep_exact=None):
    """Top-level layer-tree nodes a view switch removes; keep_prefix: groups of the same step kept (a review)."""
    root = QgsProject.instance().layerTreeRoot()
    out = []
    for n in root.children():
        name = n.name()
        if name in ("Reference", KEPT_GROUP, "Spot-check markers"):
            continue
        if keep_prefix and name.startswith(keep_prefix):
            continue
        if keep_exact and name == keep_exact:          # the step's review group ("D2"), not its old view groups
            continue
        out.append(n)
    return out


def _layers_under(nodes):
    from qgis.core import QgsLayerTreeGroup
    ids = []
    for n in nodes:
        if isinstance(n, QgsLayerTreeGroup):
            ids += [x.layerId() for x in n.findLayers()]
        elif hasattr(n, "layerId"):
            ids.append(n.layerId())
    return ids


def _clear_for_view(keep_prefix=None, keep_exact=None):
    """Remove the other steps' layers and close their reviews. Returns '' or why it stopped (unsaved edits)."""
    root = QgsProject.instance().layerTreeRoot()
    nodes = _top_nodes_to_clear(keep_prefix, keep_exact)
    ids = set(_layers_under(nodes))
    kept = set(_layers_under([n for n in root.children() if n not in nodes]))
    ids -= kept                                       # a layer also shown in a kept group stays loaded
    proj = QgsProject.instance()
    dirty = [proj.mapLayer(i).name() for i in ids if proj.mapLayer(i) is not None
             and proj.mapLayer(i).type() == QgsMapLayer.VectorLayer and proj.mapLayer(i).isEditable()
             and proj.mapLayer(i).isModified()]
    if dirty:
        return ("Unsaved edits in: " + ", ".join(dirty) + ". Save them (Save Layer Edits) or discard them, "
                "then ask for the view again.")
    for i in ids:
        lyr = proj.mapLayer(i)
        if lyr is not None and lyr.type() == QgsMapLayer.VectorLayer and lyr.isEditable():
            lyr.rollBack()                            # editing on, nothing changed
    for step in list(_REV):                           # the removed steps' reviews: toolbar, keys, item list
        r = _REV[step]
        if r.get("lyr") in ids:
            if r.get("bar") is not None:
                r["bar"].hide()
            for sc in r.get("keys", []):
                sc.setEnabled(False)
            if _DOCK.get("step") == step and _DOCK.get("w") is not None:
                _DOCK["w"].hide()
                _DOCK["step"] = None
            del _REV[step]
    proj.removeMapLayers(list(ids))
    for n in nodes:
        if n.parent() is not None:
            n.parent().removeChildNode(n)
    if root.findGroup(KEPT_GROUP) is None:
        ref = root.findGroup("Reference")
        g = root.insertGroup(root.children().index(ref) if ref is not None else len(root.children()), KEPT_GROUP)
        g.setExpanded(False)
    return ""


def set_view(req):
    """A step view (v28): {"view": {"step": "D2", "title": "D2 view: ..."}} + layers. Same-step reviews stay."""
    v = req["view"]
    root = QgsProject.instance().layerTreeRoot()
    tag = _tag_of(req) or str(v.get("step") or v["title"])   # v32: earlier blocks' layers stay, unticked; v45:
    #                                                   never untagged, so the view's layers are always restacked
    g = tag_group(tag, v["title"]) if tag else root.insertGroup(0, v["title"])
    g.setExpanded(True)
    layers = [add_layer(x, sub_group(g, x.get("subgroup"))) for x in reversed(req["layers"])]
    for lyr, x in zip(layers, reversed(req["layers"])):
        node = root.findLayer(lyr.id())
        if node is not None and node.parent() is not g and node.parent() is not None \
                and node.parent().name() in ("Reference", KEPT_GROUP):
            continue                                  # already in Reference / Kept: left where the operator put it
        if node is not None:
            node.setItemVisibilityChecked(x.get("visible") is not False)
    restack(tag, v["title"], list(reversed(layers)), exclusive=True,
            corr_id=next((lyr.id() for lyr, x in zip(layers, reversed(req["layers"]))
                          if x.get("id") == "your_corrections"), None))
    apply_covers(list(zip(layers, reversed(req["layers"]))))       # v53 LO15
    if get_order() == "feature":
        feature_order()                                             # v53 LO11
    sink_reference()
    sp = QgsProject.instance().mapLayersByName("Spot-check markers")
    if sp:                                            # the markers on top
        n = root.findLayer(sp[0].id())
        if n is not None and root.children().index(n) != 0:
            c = n.clone()
            root.insertChildNode(0, c)
            n.parent().removeChildNode(n)
    return layers


# ------------------------------------------------------------------ review mode (v15, 2026-12-01)
# A step's review.gpkg (review_layer.py): hover = the item's details (map tip), right-click on an item = the step's
# choices (the suggestion starred, the current one ticked), a bar on top to step through the list in map order.
# Decisions are written into the layer at once (provider level, no edit mode); the panel takes them in.

_REV = {}                       # step -> {"lyr": layer id, "spec": review.json, "bar": QToolBar, "i": index, ...}
_REV_COLORS = ["#1a9850", "#2166ac", "#984ea3", "#ff7f00", "#a6761d", "#737373"]


def _rt(step):
    """The review's short title for messages (a step with two lists: 'D2 crossings')."""
    return (_REV.get(step, {}).get("spec") or {}).get("title_short") or step


def _rev_find(step, key):
    from qgis.core import QgsFeatureRequest
    r = _REV.get(step)
    lyr = QgsProject.instance().mapLayer(r["lyr"]) if r else None
    if lyr is None:
        return None, None
    k = str(key).replace("'", "''")
    f = next(lyr.getFeatures(QgsFeatureRequest().setFilterExpression(f"\"key\" = '{k}'")), None)
    return lyr, f


def _rev_list(step):
    """[(key, decided)] in map order."""
    r = _REV.get(step)
    lyr = QgsProject.instance().mapLayer(r["lyr"]) if r else None
    if lyr is None:
        return []
    return [(f["key"], f["decision"] not in (None, "")) for f in _rev_sorted(step, lyr)]


def _rev_sorted(step, lyr):
    """The review's features in the order chosen in the panel (v35, review .json "order"): map order (ord), by
    number (ordn), by kind (ordk), group by group (ord2, e.g. canal by canal)."""
    fld = {"map": "ord", "num": "ordn", "kind": "ordk", "grp": "ord2"}.get(_REV[step].get("order"), "ord")
    fld = fld if fld in lyr.fields().names() else "ord"
    return sorted(lyr.getFeatures(), key=lambda f: (f[fld] if f[fld] not in (None, "") else 10 ** 9))


def _rev_write(step, key, values):
    lyr, f = _rev_find(step, key)
    if f is None:
        return False
    flds = lyr.fields()
    ch = {flds.indexOf(n): v for n, v in values.items() if flds.indexOf(n) >= 0}
    ok = lyr.dataProvider().changeAttributeValues({f.id(): ch})
    lyr.triggerRepaint()
    _remember(lyr, lyr.source())             # our own write: not a reason to reload the layer
    return ok


def _rev_decide(step, key, code):
    _rev_write(step, key, {"decision": code, "by": "qgis" if code else None,
                           "when": time.strftime("%Y-%m-%d %H:%M") if code else None})
    r = _REV[step]
    lst = _rev_list(step)
    keys = [k for k, _ in lst]
    if code and key in keys and r.get("i") is not None and keys[r["i"]:r["i"] + 1] == [key]:
        _rev_next_undecided(step)            # decided the current item: on to the next undecided
    else:
        _rev_count(step)


def _rev_note(step, key):
    from qgis.PyQt.QtWidgets import QInputDialog
    lyr, f = _rev_find(step, key)
    if f is None:
        return
    old = f["note"] if f["note"] not in (None, "") else ""
    t, ok = QInputDialog.getText(iface.mainWindow(), f"{_rt(step)} {f['num']}", "Note:", text=str(old))
    if ok:
        _rev_write(step, key, {"note": t or None})


def _rev_details(step, key):
    from qgis.PyQt.QtWidgets import QMessageBox
    lyr, f = _rev_find(step, key)
    if f is None:
        return
    names = dict(map(tuple, _REV[step]["spec"]["choices"]))
    d = f["decision"] if f["decision"] not in (None, "") else None
    QMessageBox.information(iface.mainWindow(), f"{_rt(step)} {f['num']}",
                            f"{f['label']}\n\nWhy listed: {f['why']}\nSuggested: {f['sugg_txt']}\n"
                            f"Yours: {names.get(d, d) or 'not decided'}"
                            + (f" ({f['by']} {f['when']})" if d else "") + f"\n\n{f['details'] or ''}"
                            + (f"\n\nNote: {f['note']}" if f["note"] not in (None, "") else ""))


def _rev_menu(menu, ev):
    """Right-click on the map: the choices for the review item under the cursor, above QGIS's own entries."""
    from functools import partial
    from qgis.core import QgsFeatureRequest, QgsGeometry
    from qgis.PyQt.QtWidgets import QAction
    c = iface.mapCanvas()
    pt = ev.mapPoint()
    tol = c.mapUnitsPerPixel() * 5
    rect = QgsRectangle(pt.x() - tol, pt.y() - tol, pt.x() + tol, pt.y() + tol)
    probe = QgsGeometry.fromRect(rect)
    root = QgsProject.instance().layerTreeRoot()
    for step, r in _REV.items():
        lyr = QgsProject.instance().mapLayer(r["lyr"])
        node = root.findLayer(r["lyr"]) if lyr else None
        if lyr is None or node is None or not node.isVisible():
            continue
        hits = [f for f in lyr.getFeatures(QgsFeatureRequest().setFilterRect(rect)) if f.geometry().intersects(probe)]
        if not hits:
            continue
        f = min(hits, key=lambda q: q.geometry().area())       # the most specific item under the cursor
        key = f["key"]
        first = menu.actions()[0] if menu.actions() else None
        acts = []
        t = QAction(f"{_rt(step)} {f['num']}: {str(f['why'])[:70]}", menu)
        t.setEnabled(False)
        acts.append(t)
        dec = f["decision"] if f["decision"] not in (None, "") else None
        for i, (code, text) in enumerate(r["spec"]["choices"]):
            a = QAction(("★ " if code == f["sugg"] else "     ") + f"{i + 1}  {text}" + ("   ✓" if code == dec else ""),
                        menu)
            a.triggered.connect(partial(_rev_decide, step, key, code))
            acts.append(a)
        for text, fn in (("     Clear my decision", partial(_rev_decide, step, key, None)),
                         ("     Note...", partial(_rev_note, step, key)),
                         ("     Details...", partial(_rev_details, step, key)),
                         ("     Show here in 3D (Potree, stays open)",
                          partial(_rev_3d, step, f.geometry().centroid().asPoint().x(),
                                  f.geometry().centroid().asPoint().y(), f"{_rt(step)} {f['num']}",
                                  QgsGeometry(f.geometry()))),
                         ("     Open here in QT Modeler" + ("" if (r["spec"].get("qtm") == "points") else
                                                                 " (DSM + points, 300 m)"),
                          partial(_rev_qtm, step, f.geometry().centroid().asPoint().x(),
                                  f.geometry().centroid().asPoint().y(), f"{_rt(step)} {f['num']}"))):
            a = QAction(text, menu)
            a.triggered.connect(fn)
            acts.append(a)
        sep = QAction(menu)
        sep.setSeparator(True)
        acts.append(sep)
        menu.insertActions(first, acts)
        return


def _rev_count(step):
    r = _REV[step]
    lst = _rev_list(step)
    und = sum(1 for _, d in lst if not d)
    i = r.get("i")
    cur = ""
    if i is not None and i < len(lst):
        lyr, f = _rev_find(step, lst[i][0])
        cur = f" · {f['num']}" if f is not None else ""
    r["count"].setText(f"  {(i + 1) if i is not None else '-'} of {len(lst)} · {und} undecided{cur}  ")
    _rev_dock_fill(step)


def _rev_crs(lyr):
    """v20: keep the map in the review layer's CRS (the site's, metres). A layer in another CRS added to a fresh
    QGIS (the operator's corrections layer, drawn in WGS 84) switched the project to degrees (2026-12-02)."""
    if lyr is not None and QgsProject.instance().crs() != lyr.crs():
        QgsProject.instance().setCrs(lyr.crs())


def _rev_go(step, i):
    from qgis.core import QgsRectangle as R
    r = _REV[step]
    lst = _rev_list(step)
    if not lst:
        _rev_count(step)
        return
    i = max(0, min(len(lst) - 1, i))
    r["i"] = i
    lyr, f = _rev_find(step, lst[i][0])
    if f is not None:
        lyr.selectByIds([f.id()])
        g = f.geometry()
        b = g.boundingBox()
        w = max(b.width(), b.height(), 60.0) * 1.6
        cx, cy = b.center().x(), b.center().y()
        c = iface.mapCanvas()
        _rev_crs(lyr)
        ext = R(cx - w / 2, cy - w / 2, cx + w / 2, cy + w / 2)
        if c.mapSettings().destinationCrs() != lyr.crs():          # v20: whatever CRS the map is in
            from qgis.core import QgsCoordinateTransform
            ext = QgsCoordinateTransform(lyr.crs(), c.mapSettings().destinationCrs(),
                                         QgsProject.instance()).transformBoundingBox(ext)
        c.setExtent(ext)
        c.refresh()
        try:
            c.flashGeometries([g], lyr.crs())
        except Exception:
            pass
    _rev_count(step)


def _rev_next_undecided(step):
    r = _REV[step]
    lst = _rev_list(step)
    if not lst:
        return
    i0 = r.get("i") if r.get("i") is not None else -1
    for j in list(range(i0 + 1, len(lst))) + list(range(0, i0 + 1)):
        if not lst[j][1]:
            _rev_go(step, j)
            return
    _rev_count(step)
    iface.messageBar().pushSuccess(f"{_rt(step)} review", "Every item is decided. Take the decisions in from the panel.")


def _rev_decide_current(step, n):
    r = _REV[step]
    ch = r["spec"]["choices"]
    lst = _rev_list(step)
    if r.get("i") is None or n >= len(ch) or not lst:
        return
    _rev_decide(step, lst[r["i"]][0], ch[n][0])


def _rev_style(lyr, spec):
    from qgis.core import QgsTextBufferSettings
    names = dict(map(tuple, spec["choices"]))
    cats = []
    if "kcol" in lyr.fields().names() and "kind" in lyr.fields().names():
        # v49: colour by the kind of problem; a thick black outline once the operator has decided it
        from qgis.core import QgsProperty, QgsSymbolLayer
        seen = {}
        for f in lyr.getFeatures():
            if f["kind"] and f["kind"] not in seen:
                seen[f["kind"]] = f["kcol"]
        und = '("decision" IS NULL OR "decision" = \'\')'
        for kind, kc in sorted(seen.items()):
            col = QColor(kc or "#888888")
            s = QgsFillSymbol.createSimple({"color": f"{col.red()},{col.green()},{col.blue()},90",
                                            "outline_color": col.name(), "outline_width": "0.6"})
            sl = s.symbolLayer(0)
            sl.setDataDefinedProperty(QgsSymbolLayer.PropertyStrokeColor, QgsProperty.fromExpression(
                f"if({und}, '{col.name()}', '#000000')"))
            sl.setDataDefinedProperty(QgsSymbolLayer.PropertyStrokeWidth, QgsProperty.fromExpression(
                f"if({und}, 0.6, 2.2)"))
            cats.append(QgsRendererCategory(kind, s, kind))
        lyr.setRenderer(QgsCategorizedSymbolRenderer("kind", cats))
    else:
        for i, (code, text) in enumerate(spec["choices"]):
            col = QColor(_REV_COLORS[i % len(_REV_COLORS)])
            s = QgsFillSymbol.createSimple({"color": f"{col.red()},{col.green()},{col.blue()},35",
                                            "outline_color": col.name(), "outline_width": "0.7"})
            cats.append(QgsRendererCategory(code, s, text))
        cats.append(QgsRendererCategory(None, QgsFillSymbol.createSimple({"color": "255,0,255,50",
                                                                         "outline_color": "#ff00ff",
                                                                         "outline_width": "1.0"}), "Not decided"))
        lyr.setRenderer(QgsCategorizedSymbolRenderer("decision", cats))
    from qgis.core import QgsPalLayerSettings, QgsTextFormat, QgsVectorLayerSimpleLabeling
    ls = QgsPalLayerSettings()
    ls.fieldName = "num"
    tf = QgsTextFormat()
    tf.setSize(9)
    bf = QgsTextBufferSettings()
    bf.setEnabled(True)
    tf.setBuffer(bf)
    ls.setFormat(tf)
    lyr.setLabeling(QgsVectorLayerSimpleLabeling(ls))
    lyr.setLabelsEnabled(True)
    lyr.setMapTipTemplate(
        "<b>[% \"num\" %]</b> [% \"label\" %]<br>[% \"why\" %]<br>Suggested: <b>[% \"sugg_txt\" %]</b><br>"
        "Yours: <b>[% coalesce(\"decision\", 'not decided') %]</b>"
        "[% if(\"note\" is not null, '<br>Note: ' || \"note\", '') %]<br><i>right-click to decide</i>")
    try:
        lyr.setMapTipsEnabled(True)
    except AttributeError:
        pass
    try:
        iface.actionMapTips().setChecked(True)
    except Exception:
        pass
    lyr.triggerRepaint()


def _rev_bar(step):
    from functools import partial
    from qgis.PyQt.QtWidgets import QLabel, QShortcut, QToolBar
    from qgis.PyQt.QtGui import QKeySequence
    r = _REV[step]
    if r.get("bar") is not None:
        iface.mainWindow().removeToolBar(r["bar"])
        r["bar"].deleteLater()
    for r_ in _REV.values():                     # the digit keys belong to the latest review opened only
        for sc in r_.get("keys", []):
            sc.setEnabled(False)
            sc.deleteLater()
        r_["keys"] = []
    title = r["spec"].get("title_short") or step
    bar = QToolBar(f"{title} review", iface.mainWindow())
    bar.setObjectName(f"dsm_review_{step}")
    t = QLabel(f"  <b>{title} review</b> (right-click an item, or keys "
               + " / ".join(f"{i + 1} {c[1].split(' (')[0]}" for i, c in enumerate(r["spec"]["choices"][:6])) + ")  ")
    bar.addWidget(t)
    bar.addAction("◀ Previous", lambda: _rev_go(step, (r.get("i") or 0) - 1))
    bar.addAction("Next ▶", lambda: _rev_go(step, (r.get("i") if r.get("i") is not None else -1) + 1))
    bar.addAction("Next undecided ▶▶", lambda: _rev_next_undecided(step))
    r["count"] = QLabel("")
    bar.addWidget(r["count"])
    bar.addAction("Close", lambda: (bar.hide()))
    iface.mainWindow().addToolBarBreak()
    iface.mainWindow().addToolBar(bar)
    r["bar"] = bar
    keys = []
    for n in range(min(9, len(r["spec"]["choices"]))):
        sc = QShortcut(QKeySequence(str(n + 1)), iface.mainWindow())
        sc.activated.connect(partial(_rev_decide_current, step, n))
        keys.append(sc)
    r["keys"] = keys



# ------------------------------------------------------------------ review item list (2026-12-02, v18)
_DOCK = {}


def _kind_of(f, has_kind):
    """The kind of problem: the layer's 'kind' field when the step gives one, else the start of 'Why listed'."""
    return str(f["kind"] or "") if has_kind else str(f["why"] or "").split(";")[0].strip()


def _rev_dock(step):
    """A docked list of the review's items in map order (the latest review opened): click a row to go to it;
    the filter shows all / undecided / one decision. Kept up to date on every decision and step."""
    from qgis.PyQt.QtCore import Qt
    from qgis.PyQt.QtWidgets import (QAbstractItemView, QComboBox, QDockWidget, QHBoxLayout, QLabel, QTableWidget,
                                     QVBoxLayout, QWidget)
    r = _REV[step]
    if _DOCK.get("w") is None:
        dw = QDockWidget("Review items", iface.mainWindow())
        dw.setObjectName("dsm_review_items")
        w = QWidget()
        v = QVBoxLayout(w)
        h = QHBoxLayout()
        h.addWidget(QLabel("Show:"))
        cb = QComboBox()
        h.addWidget(cb, 1)
        kl = QLabel("")                                  # v50: the kinds found, with their counts
        kl.setWordWrap(True)
        _DOCK["kl"] = kl
        oc = QLabel("")                                  # v35: the order is chosen in the panel, shown here
        h.addWidget(oc)
        _DOCK["oc"] = oc
        v.addLayout(h)
        v.addWidget(kl)
        tb = QTableWidget(0, 5)
        tb.setHorizontalHeaderLabels(["#", "Item", "Why listed", "Suggested", "Yours"])
        tb.setSelectionBehavior(QAbstractItemView.SelectRows)
        tb.setSelectionMode(QAbstractItemView.SingleSelection)
        tb.setEditTriggers(QAbstractItemView.NoEditTriggers)
        tb.verticalHeader().setVisible(False)
        tb.horizontalHeader().setStretchLastSection(True)
        v.addWidget(tb)
        dw.setWidget(w)
        iface.addDockWidget(Qt.RightDockWidgetArea, dw)
        _DOCK.update(w=dw, cb=cb, tb=tb)

        def clicked(row, _col):
            it = tb.item(row, 0)
            s = _DOCK.get("step")
            if it is None or s not in _REV:
                return
            keys = [k for k, _ in _rev_list(s)]
            k = it.data(Qt.UserRole)
            if k in keys:
                _rev_go(s, keys.index(k))
        tb.cellClicked.connect(clicked)
        cb.currentIndexChanged.connect(lambda _i: _rev_dock_fill(_DOCK.get("step")))

    _DOCK["step"] = step
    cb = _DOCK["cb"]
    cb.blockSignals(True)
    cb.clear()
    cb.addItem("All items", "all")
    cb.addItem("Not decided", "")
    for code, text in r["spec"]["choices"]:
        cb.addItem("Yours: " + text, code)
    for code, text in r["spec"]["choices"]:          # v44: by the suggested answer (the legend colours follow
        cb.addItem("Suggested: " + text, "sugg:" + code)  # only the operator's own marks)
    try:                                              # v44: by the kind of problem (the start of 'Why listed')
        lyr_ = QgsProject.instance().mapLayer(r["lyr"])
        from collections import Counter
        hk_ = "kind" in lyr_.fields().names()
        cnt = Counter(_kind_of(f, hk_) for f in lyr_.getFeatures())
        cnt.pop("", None)
        kinds = sorted(cnt)
        if 1 < len(kinds) <= 14:
            for k in kinds:
                cb.addItem(f"Kind: {k} ({cnt[k]})", "kind:" + k)
            _DOCK["kl"].setText("<b>Found:</b> " + " · ".join(f"{k} {cnt[k]}" for k in kinds))
        else:
            _DOCK["kl"].setText("")
    except Exception:
        pass
    cb.setCurrentIndex(0)                  # v24: all items; a marked one stays listed (its mark under 'Yours')
    cb.blockSignals(False)
    _rev_order_label(step)
    _DOCK["w"].setWindowTitle(f"{r['spec'].get('title_short') or step} items (click one to go there)")
    _DOCK["w"].show()
    _rev_dock_fill(step)


def _rev_order_label(step):
    r = _REV.get(step)
    if r is None or _DOCK.get("oc") is None:
        return
    _DOCK["oc"].setText(f"Order: {r['spec'].get('order_name') or 'Map order'} (set in the panel)")


def _rev_watch():
    """v35: the panel's 'Order:' box writes the review .json; the list follows (checked every tick)."""
    for step, r in list(_REV.items()):
        sp = os.path.splitext(r["spec"]["gpkg"])[0] + ".json"
        try:
            mt = os.path.getmtime(sp)
        except OSError:
            continue
        if r.get("spec_mt") is None:
            r["spec_mt"] = mt
            continue
        if mt == r["spec_mt"]:
            continue
        r["spec_mt"] = mt
        try:
            spec = json.load(open(sp, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        o = spec.get("order") or "map"
        r["spec"]["order_name"] = spec.get("order_name")
        if o != r.get("order"):
            r["order"] = o
            r["i"] = None
            if _DOCK.get("step") == step:
                _rev_order_label(step)
                _rev_dock_fill(step)
            _rev_count(step)


def _rev_dock_fill(step):
    from qgis.PyQt.QtCore import Qt
    from qgis.PyQt.QtGui import QBrush
    from qgis.PyQt.QtWidgets import QTableWidgetItem
    if not step or _DOCK.get("step") != step or step not in _REV:
        return
    r = _REV[step]
    lyr = QgsProject.instance().mapLayer(r["lyr"])
    if lyr is None:
        return
    names = dict(map(tuple, r["spec"]["choices"]))
    want = _DOCK["cb"].currentData()
    fs = _rev_sorted(step, lyr)
    grp = "grp" in lyr.fields().names()
    tb = _DOCK["tb"]
    tb.setUpdatesEnabled(False)
    tb.setRowCount(0)
    cur = None
    lst = [k for k, _ in _rev_list(step)]
    ck = lst[r["i"]] if r.get("i") is not None and r["i"] < len(lst) else None
    for n, f in enumerate(fs):
        d = f["decision"] if f["decision"] not in (None, "") else ""
        if want == "all":
            pass
        elif isinstance(want, str) and want.startswith("sugg:"):
            if str(f["sugg"] or "") != want[5:]:
                continue
        elif isinstance(want, str) and want.startswith("kind:"):
            if _kind_of(f, "kind" in lyr.fields().names()) != want[5:]:
                continue
        elif d != want:
            continue
        row = tb.rowCount()
        tb.insertRow(row)
        vals = [str(n + 1), str(f["num"]) + (f"  [{f['grp']}]" if grp and r.get("order") == "grp" else ""),
                str(f["why"] or ""), str(f["sugg_txt"] or ""), names.get(d, d) or "-"]
        for c, t in enumerate(vals):
            it = QTableWidgetItem(t)
            if c == 0:
                it.setData(Qt.UserRole, f["key"])
            if not d:
                it.setForeground(QBrush(QColor("#b0006a")))
            tb.setItem(row, c, it)
        if f["key"] == ck:
            cur = row
    tb.resizeColumnsToContents()
    tb.setColumnWidth(2, min(tb.columnWidth(2), 260))
    tb.setUpdatesEnabled(True)
    if cur is not None:
        tb.selectRow(cur)
        tb.scrollToItem(tb.item(cur, 0))


def _rev_extra_layers(req, spec, tag=""):
    """The layers a review opens with (the step's own, e.g. the DSM so far and YOUR corrections layer - editable),
    in the block's group under the review layer (v32: placed by restack). Returns [(layer, entry)], top first."""
    g = tag_group(tag) if tag else group_for(spec.get("group") or spec["step"])
    out = []
    for x in reversed(req.get("layers") or []):
        try:
            lyr = add_layer(x, g)
        except Exception as e:  # noqa: BLE001
            iface.messageBar().pushWarning("Review", f"{x.get('name')}: {e}")
            continue
        if lyr is not None:
            out.append((lyr, x))
        if x.get("id") == "your_corrections" and lyr is not None:
            _rev_corr_on_top(lyr, g)
    return list(reversed(out))


def _rev_corr_on_top(lyr, g):
    """v25: YOUR corrections layer always at the top of the open review's group, ticked - a copy loaded earlier for
    another step stayed in that step's group further down the list, and looked missing (operator, 12-02)."""
    root = QgsProject.instance().layerTreeRoot()
    node = root.findLayer(lyr.id())
    if node is None:
        return
    if node.parent() is not g:
        clone = node.clone()
        g.insertChildNode(0, clone)
        node.parent().removeChildNode(node)
        node = clone
    else:
        idx = g.children().index(node)
        if idx:
            clone = node.clone()
            g.insertChildNode(0, clone)
            g.removeChildNode(node)
            node = clone
    node.setItemVisibilityChecked(True)
    g.setItemVisibilityChecked(True)
    g.setExpanded(True)


def _clean_env():
    """v21: not QGIS's own Python / GDAL / PROJ settings - they break the project's python (nothing started, 12-02)."""
    qg = os.path.normcase(os.path.dirname(os.path.dirname(os.__file__)))
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("PYTHON", "GDAL", "PROJ", "QT_", "QGIS", "O4W", "OSGEO4W", "PDAL"))}
    env["PATH"] = os.pathsep.join(q for q in os.environ.get("PATH", "").split(os.pathsep)
                                  if q and "qgis" not in q.lower() and "osgeo4w" not in q.lower()
                                  and not os.path.normcase(q).startswith(qg))
    return env


def _rev_3d(step, x, y, label, geom=None, sid=None):
    """v23: fly the Potree 3D viewer (potree_view.py goto) to the spot; it opens once and stays open.
    v34: also the step (its starting layers) and the item's turned bounding box (the clip fitted to the item).
    v40: from any feature too (helper from any review of the site, the step given)."""
    import subprocess
    h = (_REV.get(step, {}).get("spec") or {}).get("helper") or _any_helper()
    if not (h.get("python") and h.get("config")):
        iface.messageBar().pushWarning("3D viewer", "Reopen the review from the panel once.")
        return
    tool = os.path.join(os.path.dirname(h.get("bridge") or ""), "potree_view.py")
    logp = os.path.join(QUEUE, "potree_goto.log")
    lf = open(logp, "w", encoding="utf-8")
    extra = []
    sid = sid or str((_REV.get(step, {}).get("spec") or {}).get("step") or label.split(" ")[0])
    if sid:
        extra += ["--step", sid]
    try:
        if geom is not None and not geom.isEmpty():
            bb = geom.orientedMinimumBoundingBox()[0]
            if bb is not None and not bb.isEmpty():
                extra += ["--wkt", bb.asWkt(2)]
    except Exception:  # noqa: BLE001 - no outline: the 80 m square
        pass
    pr = subprocess.Popen([h["python"], "-u", tool, "--config", h["config"], "goto", f"{x:.1f}", f"{y:.1f}",
                           "--label", label, *extra], creationflags=0x08000000, env=_clean_env(), cwd=os.path.dirname(tool),
                          stdout=lf, stderr=subprocess.STDOUT)

    def check(n=0):
        if pr.poll() is None:
            if n < 30:
                QTimer.singleShot(1000, lambda: check(n + 1))
            return
        lf.close()
        if pr.returncode:
            tail = open(logp, encoding="utf-8", errors="replace").read().strip().splitlines()[-3:]
            iface.messageBar().pushCritical("3D viewer", f"{label}: failed - {' | '.join(tail)} (log: {logp})")
    QTimer.singleShot(1000, check)


def _rev_qtm(step, x, y, label):
    """Open the spot in QT Modeler: the panel's helper (flood1_env) cuts the DSM so far and the classified points
    around it and starts QT Modeler (one spot window at a time)."""
    import subprocess
    h = (_REV.get(step, {}).get("spec") or {}).get("helper") or _any_helper()
    if not (h.get("python") and h.get("config") and h.get("bridge")):
        iface.messageBar().pushWarning("QT Modeler", "Reopen the review from the panel once (it adds the QT Modeler "
                                       "helper).")
        return
    env = _clean_env()
    logp = os.path.join(QUEUE, "qtm_spot.log")
    lf = open(logp, "w", encoding="utf-8")
    pr = subprocess.Popen([h["python"], "-u", h["bridge"], "--config", h["config"], "qtm-spot", f"{x:.1f}", f"{y:.1f}",
                           "--label", label, "--step", step]
                          + (["--points-only"] if (_REV.get(step, {}).get("spec") or {}).get("qtm") == "points" else []),
                          creationflags=0x08000000, env=env,
                          cwd=os.path.dirname(h["bridge"]), stdout=lf, stderr=subprocess.STDOUT)

    def check(n=0):
        if pr.poll() is None:
            if n < 60:
                QTimer.singleShot(2000, lambda: check(n + 1))
            return
        lf.close()
        if pr.returncode:
            tail = open(logp, encoding="utf-8", errors="replace").read().strip().splitlines()[-3:]
            iface.messageBar().pushCritical("QT Modeler", f"{label}: failed - {' | '.join(tail)} (log: {logp})")
    QTimer.singleShot(2000, check)
    iface.messageBar().pushInfo("QT Modeler", f"{label}: cutting the points around it"
                                + ("" if (_REV.get(step, {}).get("spec") or {}).get("qtm") == "points"
                                   else " and 300 m of the DSM") + " - QT Modeler opens in a few seconds.")


def review(req):
    spec = req["review"]
    step = spec["step"]
    path = spec["gpkg"]
    tag = _tag_of(req)                            # v32: the block's group; earlier blocks stay, unticked
    lyr = next((x for x in QgsProject.instance().mapLayers().values()
                if os.path.normcase(x.source().split("|")[0]) == os.path.normcase(path)), None)
    if lyr is None:
        lyr = QgsVectorLayer(f"{path}|layername={spec['layer']}",
                             spec.get("name") or f"{step} review: right-click an item to decide", "ogr")
        if not lyr.isValid():
            raise RuntimeError(f"cannot open {path}")
        QgsProject.instance().addMapLayer(lyr, False)
        (tag_group(tag) if tag else group_for(spec.get("group") or step)).insertLayer(0, lyr)
    _set_tag(lyr, tag)
    _remember(lyr, path)
    old = _REV.get(step, {})
    _REV[step] = {"lyr": lyr.id(), "spec": spec, "bar": old.get("bar"), "keys": old.get("keys", []), "i": None,
                  "order": spec.get("order") or "map"}              # v35: the panel's choice
    _rev_style(lyr, spec)
    global _rev_hooked
    if not _rev_hooked:
        iface.mapCanvas().contextMenuAboutToShow.connect(_rev_menu)
        _rev_hooked = True
    root_ = QgsProject.instance().layerTreeRoot()
    for s_, r_ in _REV.items():                    # v22: one review active at a time (its keys, its list)
        n_ = root_.findLayer(r_["lyr"])
        if n_ is not None:
            n_.setItemVisibilityChecked(s_ == step)
            if s_ == step and n_.parent() is not None:
                n_.parent().setItemVisibilityChecked(True)
    _rev_bar(step)
    extra = _rev_extra_layers(req, spec, tag)
    restack(tag, None, [lyr] + [e for e, _ in extra], review_id=lyr.id(),
            corr_id=next((e.id() for e, x in extra if x.get("id") == "your_corrections"), None))
    n_ = root_.findLayer(lyr.id())
    if n_ is not None:
        n_.setItemVisibilityChecked(True)
    _rev_crs(lyr)
    _rev_dock(step)
    iface.setActiveLayer(lyr)
    try:
        iface.actionPan().trigger()                # right-click menus need the Pan tool (not a digitising tool)
    except Exception:
        pass
    keys = [k for k, _ in _rev_list(step)]

    def first():
        if req.get("start_key") in keys:
            _rev_go(step, keys.index(req["start_key"]))
        else:
            lst = _rev_list(step)
            _rev_go(step, next((j for j, (_, d) in enumerate(lst) if not d), 0))
    first()
    QTimer.singleShot(2500, first)             # QGIS just started: the canvas may not take the zoom yet
    return len(keys)


# ------------------------------------------------------------------ right-click on any feature (v40, 2026-12-06)
# Operator: "for all features available for display in QGIS there should be a right click to select actions if
# applied, or to show the feature in 3D (Potree)". Every visible layer of ours (files under dsm\) gets, for the
# features under the cursor: a header (layer, feature, its decision), the decision choices when the feature is an
# item of a review list (any step's review*.gpkg, matched by its key / number, e.g. dead end E004 -> D5), written
# into that review exactly as from its own layer (the panel takes them in), Details..., Show here in 3D, Open here
# in QT Modeler. Several features under the cursor: one sub-menu each, the most specific first (points, then lines
# nearest, then areas smallest). The review layers keep their own menu (_rev_menu).

_SITE = os.path.dirname(QUEUE) if QUEUE else ""
_DSM = os.path.normpath(os.path.join(_SITE, "..", "..")) if QUEUE else ""
_IDX = {"sig": None, "ids": {}, "helper": {}}
_ID_FIELDS = ("key", "num", "fid_", "xid", "ref", "eid", "vid", "item", "label", "name")


def _review_index():
    """{id: [(spec, gpkg)]} over every review list of the site, + a helper (python / config / bridge)."""
    files = sorted(glob.glob(os.path.join(_SITE, "*", "review*.gpkg")))
    sig = tuple((f, os.path.getmtime(f), os.path.getmtime(f + "-wal") if os.path.exists(f + "-wal") else 0)
                for f in files)
    if sig == _IDX["sig"]:
        return _IDX
    ids, helper = {}, {}
    for g in files:
        try:
            spec = json.load(open(os.path.splitext(g)[0] + ".json", encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        helper = helper or spec.get("helper") or {}
        lyr = QgsVectorLayer(f"{g}|layername={spec.get('layer') or 'review'}", "idx", "ogr")
        if not lyr.isValid():
            continue
        for f in lyr.getFeatures():
            for k in {str(f["key"]), str(f["num"])}:
                if k not in ("", "None", "NULL"):
                    ids.setdefault(k, [])
                    if not any(x[1] == g for x in ids[k]):
                        ids[k].append((spec, g))
    _IDX.update(sig=sig, ids=ids, helper=helper)
    return _IDX


def _any_helper():
    """The panel side (its Python, the site config, view_bridge.py) without a review opened first: the Python is
    passed by view_bridge when it starts QGIS (COWORK_PYTHON), the rest is where it always is."""
    py = os.environ.get("COWORK_PYTHON") or ""                 # SP5: no fixed Python, no fixed site file name
    cp = next(iter(sorted(glob.glob(os.path.join(_SITE, "*site.json")))), "")
    # QGIS runs this file with --code: no __file__ here (NameError on every right-click 3D / QT Modeler, 2026-12-22);
    # the bridge passes its folder as COWORK_VIEWERS (v53)
    br = os.path.join(os.environ.get("COWORK_VIEWERS") or "", "view_bridge.py")
    if not os.path.exists(br):
        br = os.path.join(_DSM, "tools", "view_bridge.py")
    if os.path.exists(py) and os.path.exists(cp) and os.path.exists(br):
        return {"python": py, "config": cp, "bridge": br}
    try:
        return _review_index()["helper"] or {}
    except Exception:  # noqa: BLE001
        return {}


def _step_of(path):
    """D2_ground\\x.gpkg -> 'D2' (the 3D viewer's starting ticks)."""
    try:
        rel = os.path.relpath(path, _SITE).split(os.sep)[0]
        return rel.split("_")[0] if rel[:1].isalpha() and rel[:1].isupper() and rel[1:2].isdigit() else None
    except Exception:  # noqa: BLE001
        return None


def _review_item(spec, gpkg, key):
    lyr = QgsVectorLayer(f"{gpkg}|layername={spec.get('layer') or 'review'}", "item", "ogr")
    k = str(key).replace("'", "''")
    from qgis.core import QgsFeatureRequest
    f = next(lyr.getFeatures(QgsFeatureRequest().setFilterExpression(f"\"key\" = '{k}' OR \"num\" = '{k}'")), None)
    return lyr, f


def _any_decide(spec, gpkg, key, code):
    step = spec.get("step")
    r = _REV.get(step)
    if r and os.path.normcase(r["spec"].get("gpkg") or "") == os.path.normcase(gpkg):
        _rev_decide(step, key, code)                 # its review is open: the same as its own menu
    else:
        lyr, f = _review_item(spec, gpkg, key)
        if f is None:
            iface.messageBar().pushWarning("Decide", f"{key} is no longer in {spec.get('title_short') or step}'s list.")
            return
        flds = lyr.fields()
        vals = {"decision": code, "by": "qgis" if code else None,
                "when": time.strftime("%Y-%m-%d %H:%M") if code else None}
        lyr.dataProvider().changeAttributeValues({f.id(): {flds.indexOf(n): v for n, v in vals.items()
                                                           if flds.indexOf(n) >= 0}})
    names = dict(map(tuple, spec.get("choices") or []))
    iface.messageBar().pushSuccess(spec.get("title_short") or step or "Decide",
                                   f"{key}: {names.get(code, code) if code else 'decision cleared'} - the "
                                   f"{spec.get('group') or step} panel takes it in (as from its review list).")
    _IDX["sig"] = None
    for x in QgsProject.instance().mapLayers().values():
        x.triggerRepaint()


def _any_details(lyr, f, item):
    from qgis.PyQt.QtWidgets import QMessageBox
    rows = [f"{n}: {f[n]}" for n in lyr.fields().names() if f[n] not in (None, "") and str(f[n]) != "NULL"]
    txt = f"Layer: {lyr.name()}\nFile: {lyr.source().split('|')[0]}\n\n" + "\n".join(rows[:40])
    if item:
        spec, gpkg, rf = item
        names = dict(map(tuple, spec.get("choices") or []))
        d = rf["decision"] if rf["decision"] not in (None, "") else None
        txt += (f"\n\n--- {spec.get('title_short') or spec.get('step')} list: {rf['num']} ---\n{rf['label']}\n"
                f"Why listed: {rf['why']}\nSuggested: {rf['sugg_txt']}\nYours: {names.get(d, d) or 'not decided'}"
                + (f" ({rf['by']} {rf['when']})" if d else "") + (f"\n\n{rf['details']}" if rf["details"] else ""))
    QMessageBox.information(iface.mainWindow(), lyr.name()[:60], txt)


def _feat_label(lyr, f):
    names = lyr.fields().names()
    for n in ("label", "name", "num", "fid_", "key", "ref", "eid", "vid", "kind", "category", "id"):
        if n in names and f[n] not in (None, "") and str(f[n]) != "NULL":
            return str(f[n])[:60]
    return f"feature {f.id()}"


def _feat_item(lyr, f, idx):
    """The review item this feature is (spec, gpkg, review feature) or None."""
    names = lyr.fields().names()
    cands = []
    for n in _ID_FIELDS:
        if n in names and f[n] not in (None, "") and str(f[n]) != "NULL":
            v = str(f[n])
            cands += [v] + ([t.strip(":,") for t in v.split()] if n in ("label", "name") else [])
    for c in cands:
        for spec, gpkg in idx["ids"].get(c, []):
            lyr_, rf = _review_item(spec, gpkg, c)
            if rf is not None:
                return spec, gpkg, rf
    return None


def _any_menu(menu, ev):
    from functools import partial
    from qgis.core import QgsCoordinateTransform, QgsFeatureRequest, QgsGeometry, QgsPointXY
    from qgis.PyQt.QtWidgets import QAction, QMenu
    if not _DSM:
        return
    try:
        c = iface.mapCanvas()
        pt = ev.mapPoint()
        tol = c.mapUnitsPerPixel() * 6
        crect = QgsRectangle(pt.x() - tol, pt.y() - tol, pt.x() + tol, pt.y() + tol)
        ccrs = c.mapSettings().destinationCrs()
        rev_ids = {r["lyr"] for r in _REV.values()}
        hits = []
        for node in QgsProject.instance().layerTreeRoot().findLayers():
            lyr = node.layer()
            if lyr is None or not node.isVisible() or lyr.type() != QgsMapLayer.VectorLayer or lyr.id() in rev_ids:
                continue
            src = lyr.source().split("|")[0]
            if not os.path.normcase(os.path.abspath(src)).startswith(os.path.normcase(_DSM)):
                continue                              # our layers only
            tr = QgsCoordinateTransform(ccrs, lyr.crs(), QgsProject.instance())
            back = QgsCoordinateTransform(lyr.crs(), ccrs, QgsProject.instance())
            lrect = tr.transformBoundingBox(crect)
            probe = QgsGeometry.fromRect(lrect)
            lpt = QgsGeometry.fromPointXY(tr.transform(pt))
            for f in lyr.getFeatures(QgsFeatureRequest().setFilterRect(lrect)):
                g = f.geometry()
                if g is None or g.isEmpty() or not g.intersects(probe):
                    continue
                gt = lyr.geometryType()
                rank = (0 if gt == 0 else 1 if gt == 1 else 2, g.distance(lpt) if gt == 1 else
                        (g.area() if gt == 2 else 0))
                gc = QgsGeometry(g)
                gc.transform(back)
                near = gc.nearestPoint(QgsGeometry.fromPointXY(QgsPointXY(pt))).asPoint() if gt != 0 else \
                    gc.centroid().asPoint()
                hits.append((rank, lyr, f, gc, near))
        if not hits:
            return
        hits.sort(key=lambda h: h[0])
        idx = _review_index()
        groups, seen = [], {}
        for rank, lyr, f, gc, near in hits:
            item = _feat_item(lyr, f, idx)
            k = (item[1], str(item[2]["key"])) if item else None
            if k and k in seen:                       # the same item through another layer: named once
                seen[k]["also"].append(lyr.name())
                continue
            gr = {"lyr": lyr, "f": f, "g": gc, "near": near, "item": item, "also": []}
            if k:
                seen[k] = gr
            groups.append(gr)
            if len(groups) >= 6:
                break
        first = next((a for a in menu.actions() if not a.property("cowork")), None)

        def fill(target, gr):
            lyr, f, item = gr["lyr"], gr["f"], gr["item"]
            lab = _feat_label(lyr, f)
            acts = []

            def add(text, fn=None, enabled=True):
                a = QAction(text, target)
                a.setProperty("cowork", True)
                a.setEnabled(enabled)
                if fn:
                    a.triggered.connect(fn)
                acts.append(a)
            step = _step_of(lyr.source().split("|")[0]) or (item[0].get("group") if item else None)
            if item:
                spec, gpkg, rf = item
                names = dict(map(tuple, spec.get("choices") or []))
                dec = rf["decision"] if rf["decision"] not in (None, "") else None
                key = str(rf["key"])
                add(f"{spec.get('title_short') or spec.get('step')} {rf['num']}: "
                    f"{names.get(dec, dec) if dec else 'not decided'}", enabled=False)
                for i, (code, text) in enumerate(spec.get("choices") or []):
                    add(("★ " if code == rf["sugg"] else "     ") + f"{i + 1}  {text}" + ("   ✓" if code == dec else ""),
                        partial(_any_decide, spec, gpkg, key, code))
                add("     Clear my decision", partial(_any_decide, spec, gpkg, key, None))
                step = str(spec.get("group") or step)
            else:
                add("     (nothing to decide on this layer)", enabled=False)
            add("     Details...", partial(_any_details, lyr, f, item))
            x, y = gr["near"].x(), gr["near"].y()
            g3 = gr["g"]
            try:                                      # long lines / big areas: the 80 m square at the click
                bb = g3.orientedMinimumBoundingBox()
                if bb[0] is None or max(bb[3], bb[4]) > 150:
                    g3 = None
            except Exception:  # noqa: BLE001
                g3 = None
            add("     Show here in 3D (Potree, stays open)",
                partial(_rev_3d, step, x, y, f"{step} {lab}", g3, step))
            add("     Open here in QT Modeler (DSM + points, 300 m)", partial(_rev_qtm, step, x, y, f"{step} {lab}"))
            return lab, acts

        out = []
        if len(groups) == 1:
            gr = groups[0]
            lab, acts = fill(menu, gr)
            h = QAction(f"{gr['lyr'].name()[:45]}: {lab}" + (f"  (also in {', '.join(gr['also'][:2])})"
                                                             if gr["also"] else ""), menu)
            h.setEnabled(False)
            h.setProperty("cowork", True)
            out = [h] + acts
        else:
            h = QAction(f"{len(groups)} features here (most specific first):", menu)
            h.setEnabled(False)
            h.setProperty("cowork", True)
            out = [h]
            for gr in groups:
                sub = QMenu(menu)
                lab, acts = fill(sub, gr)
                for a in acts:
                    sub.addAction(a)
                d = ""
                if gr["item"]:
                    rf = gr["item"][2]
                    d = f"  [{rf['decision'] or 'not decided'}]"
                sub.setTitle(f"{gr['lyr'].name()[:38]}: {lab}{d}")
                a = sub.menuAction()
                a.setProperty("cowork", True)
                out.append(a)
        sep = QAction(menu)
        sep.setSeparator(True)
        sep.setProperty("cowork", True)
        out.append(sep)
        menu.insertActions(first, out)
        menu._cowork_keep = [out]                     # keep the sub-menus alive while the menu is open
    except Exception as e:  # noqa: BLE001
        iface.messageBar().pushWarning("Right-click", f"could not build the menu: {e}")


_rev_hooked = False


def _other_viewer():
    """v33 (2026-12-04): the process id of another QGIS that is already the city DSM viewer (its heartbeat is
    fresh), else None. Several QGIS were started at once while the first was still loading; each ran a listener
    and they took requests from each other."""
    try:
        if time.time() - os.path.getmtime(HEARTBEAT) > 6:
            return None
        pid = int(open(HEARTBEAT).read().split()[0])
    except (OSError, ValueError, IndexError):
        return None
    return pid if pid != os.getpid() else None


HOME = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "cowork", "qgis_home.txt")


def queues():
    """v43 (2026-12-07, Cowork Panel Standard: one QGIS serves every workflow): this QGIS's own queue (the one it was
    started with) and every other workflow's queue registered in <own queue>\also_watch.json by its bridge."""
    out = [QUEUE]
    try:
        for q in json.load(open(os.path.join(QUEUE, "also_watch.json"), encoding="utf-8")):
            if q and os.path.isdir(q) and os.path.normcase(q) not in {os.path.normcase(x) for x in out}:
                out.append(q)
    except (OSError, ValueError):
        pass
    return out


def tick():
    other = _other_viewer()
    if other:                                    # another QGIS is the viewer: this one steps back for good
        _dsm_view_timer.stop()
        iface.mainWindow().setWindowTitle("QGIS - NOT the city DSM viewer (another QGIS window is): close this one")
        iface.messageBar().pushWarning("City DSM", f"Another QGIS window (process {other}) already shows the panels' "
                                       "layers. This window does not take requests: close it.")
        return
    qs = queues()
    for q_ in qs:                                # v43: a heartbeat in every queue this QGIS serves
        try:
            with open(os.path.join(q_, "qgis_listener.alive"), "w") as f:
                f.write(f"{os.getpid()} v{LISTENER_VERSION} h{CODE_HASH}")
        except OSError:
            pass
    try:                                         # where the bridges of other workflows find this QGIS
        os.makedirs(os.path.dirname(HOME), exist_ok=True)
        with open(HOME, "w", encoding="utf-8") as f:
            f.write(QUEUE)
    except OSError:
        pass
    try:
        _rev_watch()                             # v35: the order chosen in the panel
    except Exception:  # noqa: BLE001
        pass
    try:
        _order_watch()                           # v53: the layer order (the record)
    except Exception:  # noqa: BLE001
        pass
    for path in sorted(p_ for q_ in qs for p_ in glob.glob(os.path.join(q_, "*_qgis.json"))):
        try:
            req = json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if req.get("status") != "queued":
            continue
        if req.get("action") == "review":
            try:
                n = review(req)
                iface.mainWindow().raise_()
                iface.mainWindow().activateWindow()
                _status(path, req, "shown", f"review of {n} item(s)")
            except Exception as e:
                _status(path, req, "failed", str(e))
            continue
        if req.get("action") == "reload_base":
            try:
                reload_base()
                _status(path, req, "shown", "reference layers reloaded")
            except Exception as e:
                _status(path, req, "failed", str(e))
            continue
        if req.get("view"):
            try:
                layers = set_view(req)
                if req.get("goto"):
                    goto(req["goto"])
                else:
                    zoom([lyr for lyr in layers if lyr.providerType() != "wms"])
                iface.mainWindow().raise_()
                iface.mainWindow().activateWindow()
                _status(path, req, "shown", f"view {req['view']['title']}: {len(layers)} layer(s)")
            except Exception as e:
                _status(path, req, "failed", str(e))
            continue
        try:
            tag = _tag_of(req)
            g = tag_group(tag) if tag else group_for(req.get("step") or "Results")
            layers = [add_layer(x, sub_group(g, x.get("subgroup"))) for x in reversed(req["layers"])]
            if req.get("only"):
                show_only(g, list(reversed(layers)))
            restack(tag, None, list(reversed(layers)), exclusive=bool(req.get("only")),
                    corr_id=next((lyr.id() for lyr, x in zip(layers, reversed(req["layers"]))
                                  if x.get("id") == "your_corrections"), None))
            apply_covers(list(zip(layers, reversed(req["layers"]))))   # v53 LO15
            if get_order() == "feature":
                feature_order()                                         # v53 LO11
            sink_reference()
            if req.get("goto"):
                goto(req["goto"])
            else:
                zoom(layers)
            iface.mainWindow().raise_()
            iface.mainWindow().activateWindow()
            _status(path, req, "shown", f"{len(layers)} layer(s) in QGIS")
        except Exception as e:
            _status(path, req, "failed", str(e))
    global _n_tick
    _n_tick += 1
    if _n_tick % 4 == 0:                        # every 6 s
        try:
            reload_changed()
        except Exception:
            pass


_n_tick = 0
_STATE_KEYS = ("_CUR", "_REV", "_DOCK", "_IDX")


def start(first=True, state=None):
    """CS3: start serving the panels. first: a new QGIS (title, base layers); else a reload in the same QGIS, with
    the state of the listener it replaces (reviews, docks, the right-click index)."""
    global _dsm_view_timer, _rev_hooked
    if first:
        iface.mainWindow().setWindowTitle("QGIS - city DSM viewer (layers added from the step panels)")
        open_base()
    for k in _STATE_KEYS:
        if state and k in state:
            globals()[k].clear()
            globals()[k].update(state[k])
    _menu()
    _order_menu()
    iface.mapCanvas().contextMenuAboutToShow.connect(_any_menu)     # v40: right-click on any feature of ours
    if _REV:
        iface.mapCanvas().contextMenuAboutToShow.connect(_rev_menu)
        _rev_hooked = True
    _dsm_view_timer = QTimer(iface.mainWindow())
    _dsm_view_timer.timeout.connect(tick)
    _dsm_view_timer.start(1500)
    tick()


def stop():
    """CS3: undo start() (timer, menus, the 'Layer order' toolbar, right-click hooks) before a reload; the layers, the
    reviews' toolbars and keys stay. -> the state for the next start()."""
    global _rev_hooked
    try:
        _dsm_view_timer.stop()
        _dsm_view_timer.deleteLater()
    except Exception:  # noqa: BLE001
        pass
    for fn in (_any_menu, _rev_menu):
        try:
            iface.mapCanvas().contextMenuAboutToShow.disconnect(fn)
        except Exception:  # noqa: BLE001
            pass
    _rev_hooked = False
    acts = [_CUR.pop("action", None)] + list(_ORDER["acts"].values())
    for a in acts:
        if a is not None:
            try:
                iface.removePluginMenu("City DSM", a)
                a.deleteLater()
            except Exception:  # noqa: BLE001
                pass
    _ORDER["acts"] = {}
    try:
        from qgis.PyQt.QtWidgets import QToolBar
        for b in iface.mainWindow().findChildren(QToolBar, "dsm_layer_order"):
            iface.mainWindow().removeToolBar(b)
            b.deleteLater()
    except Exception:  # noqa: BLE001
        pass
    return {k: dict(globals()[k]) for k in _STATE_KEYS}


if QUEUE and os.path.isdir(QUEUE) and not os.environ.get("COWORK_LISTENER_BOOT"):
    start()                                      # CS4: started directly (--code qgis_listener.py, the old way)
