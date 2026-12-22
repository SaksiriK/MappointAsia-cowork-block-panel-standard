---
name: cowork-viewers
description: Show workflow data to the operator in QGIS, the Potree 3D viewer and QT Modeler, consistently styled from one palette, and let them decide items by right-click. Use whenever a cowork panel or tool must show layers, an item, a surface or a point cloud to the operator, add a new layer or colour, add a right-click action, or fix how something looks in any of these viewers.
---

## In plain words

**What it does.** Puts the workflow's results in front of the operator in the three viewers they use — **QGIS**
(maps, drawing, deciding by right-click), **Potree** (3D in the browser: point cloud, surfaces, channels, water)
and **QT Modeler** (dense point clips) — always with the same colours and the same item numbers, and without the
AI ever clicking in those windows.

**When it is used.** Any "Show in QGIS / Show in 3D / Open in QT Modeler" button; any new layer, style, colour or
right-click action; any "why does it look different in QGIS and 3D?".

**What you get.** The layers in your own QGIS (grouped by step, styled, legend), the 3D view flown to the spot,
a point clip in QT Modeler — and decisions made by right-click in QGIS coming back into the panel.

**What it never does.** Click or type in QGIS / QT Modeler; send a layer without a named style; invent a colour
outside the palette; give one colour two meanings.

---

## Steps for the AI agent

### A. Show something to the operator
1. **Choose the viewers:** QGIS for anything on a map or to decide; 3D when height matters (roofs vs trees,
   decks, embankments, water over the ground); QT Modeler for the dense points at one place.
2. **QGIS:** call the bridge (`goto_qgis(cfg, x, y, label, layers, view=…)`) with every layer as
   `{id, name, path, kind, style, visible}`. `style` must be a **named style** the listener knows (see
   `reference\qgis.md`); point clouds and online base maps may go without.
3. **3D:** `potree_view goto x y --label … --step <step> --wkt <item outline>` (the step preset sets the starting
   ticks). If the data is new to 3D, build its copy first (`reference\potree.md`).
4. **QT Modeler:** cut a clip (80 m classified points; 300 m DSM + points) and open it; one clip window at a time
   (`reference\qtmodeler.md`).
5. **In a step panel, never write viewer buttons by hand.** Follow the **Cowork Panel Standard**
   (`E:\HECRAS projects\thung_song\methodology\standard\Cowork Panel Standard.md`, the only copy): each block declares
   `views = {"qgis": layers(), "d3": {layers, preset}, "qtm": {clip}}` (or `"n/a: why"`), and the shared base draws
   Show in QGIS / Show in 3D / Open in QT Modeler in that block. Items (review lists, selected places) get the
   standard item row (in QGIS · in 3D · in QT Modeler · copy x,y · copy lat,lon) from the base.
6. **Each workflow passes its own config and request queue** to the bridge (DSM and flood each have a queue; one
   QGIS serves both).
   Reference implementation (Thung Song, 2026-12-07): `common\viewers\viewer_actions.py` (`Viewers.run`,
   `views_row`, `item_row`; `{"show": fn}` keeps a panel's own richer viewer function), drawn by
   `panel_common.StepBlocks(viewers=...)`; listener v43 serves every queue registered in `<queue>\also_watch.json`
   (`view_bridge.join_open_qgis`); request ids carry milliseconds (two requests in one second overwrote each other).
7. Add / update the layer in the **viewer table** (generated: `viewer_features.py`) and run its check.

### B. Let the operator decide on the map
1. Put the step's items in a **review list** (`review_layer`): key, num, label, why, suggestion, details, order
   fields, decision. Choices come from the step.
2. The listener gives right-click choices (★ suggestion, ✓ current), Note, Details, 3D, QT Modeler, a step bar
   (Previous / Next / Next undecided) and a dock list in the panel's order.
3. Any other layer of ours gets the **right-click on any feature** menu: decide (if the feature is an item of any
   list), Details, 3D, QT Modeler.
4. The panel takes QGIS decisions in on refresh (`sync`); after approval they go to the change register.

### C. Add a new style, colour or layer kind
1. **Palette first:** add the colour to `palette.json` (one meaning per colour; check reserved colours — e.g. blue
   for channels only).
2. **QGIS:** add a style function to the listener reading the palette (`reference\qgis.md` §styles). Build symbol
   layers directly (never append a clone of a temporary symbol — QGIS's Python crashes).
3. **Test headless** with QGIS's own Python (`python-qgis-ltr.bat`) on a sample layer: renderer type, categories,
   colours. Only then a live QGIS.
4. **The open QGIS takes the new listener by itself (code sync, 2026-12-22):** QGIS is started with the small starter
   `qgis_listener_boot.py`, which reloads `qgis_listener.py` in place within about 5 s of a change (layers, map and
   window stay; message "Panel link updated"). Check that `qgis_listener.alive` shows the new fingerprint
   (`h` + the first 8 of the file's sha1, `view_bridge.listener_hash()`). Keep the listener reloadable: everything it
   creates at start (timer, menus, toolbar, right-click hooks) is created in `start()` and undone in `stop()`; state
   that must survive goes in `_STATE_KEYS`. Raise `LISTENER_VERSION` in both files only for a change the starter
   itself cannot take (a QGIS started the old way with `--code qgis_listener.py` must be closed once). Never ask the
   operator to close a QGIS that runs the starter.
5. **3D:** add the layer to the 3D page (layers list, legend, preset) and to the copy builder, colours from the
   palette; rebuild the copy; record the build in the status register.
6. **QT Modeler:** say what its counterpart is (clip type) or "n/a: why" in the viewer table.
7. Run the checks (viewer table, panel coverage) and say the coverage.

### D. Before telling the operator it works (the standard's acceptance checklist, viewer part)
- Headless test passed; after a listener change the open QGIS shows the new fingerprint (`code_sync.py list` shows no
  OLD qgis); **for every block with `views`**: Show in
  QGIS pressed live (request `status: shown`, layers styled) and Show in 3D pressed live (the page flies there, no
  console errors; a browser `ERR_NO_BUFFER_SPACE` while streaming is harmless). Never report a panel ready from
  code alone.

## Rules
- Never drive the viewer windows; files and the listener only.
- Never start or close QGIS while the operator may have unsaved work — ask them to close it.
- Test a listener reload on a separate QGIS first (its own `DSM_VIEW_QUEUE` and `LOCALAPPDATA` in a scratch folder),
  never on the operator's viewer.
- A new viewer helper (server, watcher) registers with `code_sync.register(kind)` and restarts itself when
  `code_sync.changed()` (rules R-C1 to R-C5).
- Rewritten files reload by themselves in QGIS; a file QGIS holds open can block a rebuild — ask the operator to
  close QGIS before a rebuild.

## Where the reference code is (Thung Song, 2026; to be generalised in the new repository)
`E:\HECRAS projects\thung_song\common\viewers\` (`view_bridge.py`, `qgis_listener.py`, `review_layer.py`,
`potree_view.py` + `potree_view\index.html`, `hecras_open.py`), `common\checks\viewer_features.py`,
`dsm\tools\channels_3d.py`; palette `common\cowork_ui\palette.json`.
Standard: `E:\HECRAS projects\thung_song\methodology\standard\Cowork Panel Standard.md` (the only copy; viewers declared per block). Method (the why): `E:\HECRAS projects\thung_song\methodology\methods\03`, `04`,
`05`.
