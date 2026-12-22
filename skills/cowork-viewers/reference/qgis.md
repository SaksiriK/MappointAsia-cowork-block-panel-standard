# QGIS — bridge, listener, styles, review lists, right-click

## Start
- `<QGIS bin>\qgis-ltr.bat --code <viewers>\qgis_listener_boot.py` (since 2026-12-22: the starter loads the listener
  as a module and reloads it in place when its files change; the old `--code qgis_listener.py` still works, without
  the reload) with env `DSM_VIEW_QUEUE=<site>\view_requests`,
  `COWORK_PALETTE=<shared>\palette.json`, `COWORK_PYTHON=<workflow python>`. Never `qgis-ltr-designer.bat`.
- One QGIS: a `qgis_starting` marker (some minutes) prevents a second launch; heartbeat
  `view_requests\qgis_listener.alive` = `pid vN`, touched every 1.5 s. If a request stays "queued" with no fresh
  heartbeat: remove a stale `qgis_starting` and start QGIS (`ensure_qgis`).
- Version: `LISTENER_VERSION` in listener + bridge; bump both on any listener change; old QGIS → "close once".

- **One queue per workflow** (e.g. `dsm\sites\<site>\view_requests` and `pipeline\view_requests`); the bridge is
  given the workflow's own config; one QGIS window serves all queues (the listener watches each).

## Request file (`view_requests\<id>.json`)
`viewer: "qgis"`, `action` (show / view / review / reload_base), `layers: [{id, name, path ("file|layername=x"
for GeoPackage), kind: raster|vector|surface|pointcloud, style, visible}]`, `status` queued → shown / failed,
`status_note`. Views: only that view's layers ticked, Reference group kept, earlier blocks unticked.

## Named styles (examples from the reference implementation)
Raster: `classes` (ASPRS class colours), `terrain` (hillshade), `diff` (lowered/raised from palette `change`),
`depth` (0–2 m ramp), `cut`, `hag`, `canopy`, `ground_source(_detail)`. Vector: `outline`, `doubt`, `gap`,
`channels` (mapped solid / found dashed, blue), `channel_status` (solid = yours, dashed + white underlay + status
dot = not yet, grey dashed = dropped; crossings as status dots), `main_channels`, `crossings`, `fixes`,
`blockages`, `puddles`, `snapped`, `footprints`, `d8_spots` (by class), `single:<palette layer key>`,
`each:<colour>` (one legend entry per feature), `qml:<file>`. Every colour from `PAL` (the palette).

## Building styles safely
- `QgsLineSymbol.createSimple({...})` for simple lines; extra layers: `QgsSimpleLineSymbolLayer(QColor, width,
  Qt.DashLine)`, `QgsMarkerLineSymbolLayer()` with `setPlacements(CentralPoint)` (older: `setPlacement`) and a
  `QgsMarkerSymbol` sub-symbol. **Do not** append `createSimple(...).symbolLayer(0).clone()` — crash.
- Headless test: a script that execs the listener's style functions (cut the file before the auto-start block) on
  sample layers under `QgsApplication([], False)`; enable `faulthandler` and line-buffered stdout (a crash otherwise
  prints nothing).

## Review lists
GeoPackage layer `review`: key, num, label, why, sugg, sugg_txt, doubt, details, ord / ordn / ordk / ord2, grp,
x, y, decision, panel_mark, note, by, when, geometry (small area). Spec `.json`: step, title, gpkg, layer, choices
[[code, text]], order, title_short, qtm, group. Listener review mode: right-click choices, Clear, Note, Details,
3D, QT Modeler; step bar; dock; keys 1–9. Decisions written provider-level. Panel `sync`: applied / conflicts
(panel wins) / refused; after approval → change register.

## Right-click on any feature
Visible layers whose file is under the workflow's folder: header, decisions when the feature matches a review
item (key / num / id fields / id-like label tokens; index of all `review*.gpkg` cached on file times), Details,
3D, QT Modeler; several features → sub-menus, most specific first, same item once. Needs the workflow's Python +
config at start (env) for 3D / QT Modeler.

## Pitfalls
`-wal` files hold unsaved edits; Pan tool needed for menus; Windows file locks; a dashed line over a solid line of
the same colour needs a white underlay; never write `\v` / `\f` into Python sources from scripts.
