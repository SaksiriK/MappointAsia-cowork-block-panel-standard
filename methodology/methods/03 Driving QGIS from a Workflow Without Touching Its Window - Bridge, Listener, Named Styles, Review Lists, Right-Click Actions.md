# Driving QGIS from a Workflow Without Touching Its Window — Bridge, Listener, Named Styles, Review Lists and Right-Click Actions

**For AI agents.** How a workflow (step panels, scripts, an AI agent) shows layers in QGIS, styled consistently,
lets the operator decide items by right-click, and keeps QGIS in step with the workflow's files — without ever
clicking or typing in the QGIS window. Written 2026-12-06 from the Thung Song DSM workflow (QGIS 3.44 LTR).

---

## 1. When to use it

- A workflow needs the operator to **look at many layers** per step and **decide items on the map**.
- The operator's QGIS must stay **their** QGIS (one window, their own zoom, their drawings), not a separate viewer.
- The AI agent must not drive the GUI (no screen automation of QGIS).

## 2. The parts

| Part | Where it runs | Job |
|---|---|---|
| **Bridge** (`view_bridge.py`) | the workflow's Python | writes a request file per "Show in QGIS"; starts QGIS when none is open; checks the listener version |
| **Listener** (`qgis_listener.py`) | inside QGIS (`qgis-ltr.bat --code qgis_listener.py`) | polls the request folder every 1.5 s; adds layers styled; groups them by step; zooms; review mode; right-click menus; heartbeat |
| **Request files** | `view_requests\<id>.json` | `viewer`, `action`, `layers` [`id`, `name`, `path`, `kind` raster/vector/surface/pointcloud, `style`, `visible`], `status` queued → shown / failed, `status_note` |
| **Heartbeat** | `view_requests\qgis_listener.alive` | `pid vN`: alive + version |
| **Review lists** (`review_layer.py`) | workflow | a step's items as a GeoPackage layer the listener turns into a decision tool |

## 3. Starting QGIS correctly

- Launch: `<QGIS bin>\qgis-ltr.bat --code <path>\qgis_listener.py` with environment:
  `DSM_VIEW_QUEUE=<site>\view_requests`, `COWORK_PALETTE=<shared>\palette.json`, `COWORK_PYTHON=<workflow python>`.
  (Never `qgis-ltr-designer.bat` — that is Qt Designer.)
- One QGIS at a time: a `qgis_starting` marker prevents a second launch while the first is loading; a stale
  heartbeat (> a few seconds) means QGIS is closed.
- **Version handshake:** `LISTENER_VERSION` is a constant in both the listener and the bridge. When the listener
  code changes, bump both; the bridge then tells the operator "close QGIS once", and the next request starts QGIS
  with the new code. QGIS loads the listener only at start.
- **Code fingerprint (2026-12-22):** the heartbeat also carries a fingerprint of the listener's code
  (`pid vNN hXXXXXXXX`); the bridge compares it with the file on disk, so a change without a version bump is caught
  too (a QGIS started at 09:01 kept a 09:38 fix out and every panel called it current).
- **Reload in place (2026-12-22, rows KIT_code_sync CS3):** QGIS loads the small starter `qgis_listener_boot.py`; it
  imports the listener as a module (`start()` / `stop()`), and every 3 s reloads it when one of its files changed.
  The layers, the map and the window stay; closing QGIS is needed only for a QGIS started the old way.

## 4. Layers and named styles

- Every layer is sent with a **named style**; the listener has one function per style (raster: `classes`,
  `terrain` hillshade, `diff` lowered/raised, `depth`, `cut`, `hag`…; vector: `outline`, `channels`,
  `channel_status`, `crossings`, `fixes`, `d8_spots`, `single:<palette key>`, `each:<colour>` one legend entry per
  feature, `qml:<file>` a style file next to the layer).
- Colours come from the shared palette (document 05); the listener reads it from `COWORK_PALETTE`, with built-in
  fallbacks.
- **Never send a layer without a style** — QGIS then picks random colours and every session looks different.
  Exceptions: point clouds and online base maps (QGIS's own rendering is right).
- Groups: one group per step/block view; base layers (orthophoto, outlines) in a "Reference" group; a "view" request
  shows only that view's layers and keeps the rest unticked at hand.
- **Rewritten files reload by themselves:** the listener remembers each layer's file signature and reloads when
  the workflow rewrites it.

## 5. Review lists: deciding in QGIS

A step's items are written to `review.gpkg` (layer `review`) with: `key`, `num` (the id the operator sees),
`label`, `why` (why listed), `sugg` / `sugg_txt` (the suggestion), `details`, `doubt`, order fields (`ord` map order,
`ordn` by number, `ordk` by kind, `ord2` group by group), `decision`, `panel_mark`, `note`, `by`, `when`, geometry
(a small area around the item). A `.json` spec gives the `choices` (code, text), the order chosen in the panel and
the title.

The listener's review mode:
- **Right-click on an item:** header (number + why), the choices (★ the suggestion, ✓ the current decision), Clear,
  Note…, Details…, Show here in 3D, Open here in QT Modeler.
- **Step bar:** Previous / Next / Next undecided, a counter "i of N · k undecided"; keys 1–9 pick a choice.
- **Dock:** the list in the panel's order; selecting zooms there.
- Decisions are written straight into the GeoPackage (provider-level, no edit mode). The panel takes them in on its
  next refresh (`sync`): applied, conflicts (both sides changed: the panel wins and lists it), refused (a choice
  that does not fit the item).
- **After approval** a decision taken in from QGIS is recorded in the change register like a panel click.

## 6. Right-click on any feature

Beyond review lists, every visible layer whose file belongs to the workflow gets a right-click menu:
- header: the layer and the feature's label (with its decision when it has one);
- **the decision choices** when the feature is an item of any review list (matched by key / number / id fields /
  id-like tokens of its label) — written into that list as from its own layer;
- Details… (attributes + the list item's why / suggestion / decision), Show here in 3D, Open here in QT Modeler;
- several features under the cursor: one sub-menu each, the most specific first (points, nearest lines, smallest
  areas); the same item reached through several layers listed once;
- review layers keep their own menu.
3D / QT Modeler need the workflow's Python and config: pass them at QGIS start (`COWORK_PYTHON`, site config path)
so the menu works without a review opened first.

## 7. Pitfalls met

- **QGIS's Python crashes on some ownership patterns** (appending a cloned symbol layer of a temporary symbol). Build
  symbol layers directly (`QgsSimpleLineSymbolLayer(...)`) and **test listener code headless** with
  `python-qgis-ltr.bat` before a live QGIS.
- Edits held in a GeoPackage's `-wal` file: include it when fingerprinting a layer.
- A long dashed line over a solid line of the same colour looks solid: put a white line under the dashes.
- Right-click menus need the Pan tool active (not a digitising tool).
- Windows file locks: QGIS holding a file stops a rebuild; tell the operator to close QGIS before a rebuild, or
  write to a temporary name and replace.
- Escape sequences: writing Windows paths from scripts into Python sources (`\v`, `\f`) corrupts them — check.

## 8. Verification

- A headless QGIS-Python test that applies every named style to sample layers and prints the renderer type and
  colours.
- A viewer-features table generated from the code: every layer any panel sends, its style, and gaps (no style,
  unknown style, blue outside channels).
- A live check after every listener version: one request per step view, look at the legend.

## 9. Reference implementation

Thung Song (2026): `dsm\tools\view_bridge.py`, `qgis_listener.py`, `review_layer.py`, `viewer_features.py`;
the coverage tables in `docs\viewer_features.md`, `docs\panel_capabilities.md`.
