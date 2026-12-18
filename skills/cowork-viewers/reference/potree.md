# Potree 3D viewer — copies, server, goto, presets, vectors

## Build copies
- Point cloud: classified tiles in blocks (`<layer>_b<row><col>`); rebuild a block only when a source tile is newer.
- Surfaces: each raster cell → a point (step 2 on a 0.5 m raster = 1 m; step 1 on a 5 m water raster), class set,
  colour by height (palette `height_scale`) or baked RGB (change colours, water class colour).
- PotreeConverter into a **new folder** `<layer>_<YYYYmmdd_HHMM>`; keep the two newest; the page asks for F5.
- Record `built[layer] = {src_mtime, date}` in `clouds.json` and the build in the status register.
- After every rebuild of the surfaces: `potree_view build --only ours` (part of "Rebuild and return").

## Serve
`python potree_view.py --config <site cfg> serve` (note: `--config` before the sub-command) as a **background
process**; 127.0.0.1:8765; endpoints `clouds.json`, `goto.json`, `features.json`, `changes.json`, `channels.json`,
`qgis_goto`. A short-lived shell kills it.

## Goto
`potree_view goto x y --label L --step Dn --wkt <turned box WKT>` → `goto.json` (spot, z range and colour scale
relative to the local ground, preset, box). The page re-reads it and flies there; clip box = the item's box (or 80 m).

## Page essentials
- Layer box (surfaces one at a time, Shift for more), colour choice per layer, legends.
- Presets per step (`PRESETS[step] = {points: rgba|classification, surface: [layer, colour]}`).
- Point size: adaptive with min node size; budget slider ≠ point size (explain to the operator).
- Mouse: listen to `wheel` (1.8.2 only listens to `mousewheel`); set mouse position on mousedown/dblclick/wheel;
  labels `pointer-events:none`.
- Vectors: `LineSegments2` / `LineMaterial` (dashed: `m.dashed = true; m.defines.USE_DASH = ""`, `dashSize`,
  `gapSize`, `computeLineDistances()`), white underlay under dashes, status dots as `Points`; render order white <
  dashes < dots; "Show through trees and roofs" = no depth test; re-read every 10 s.

## Pitfalls
- `RangeError: offset is out of bounds`: 2048-node visibility texture overflow → patch at serve time, lower budget.
- `ERR_NO_BUFFER_SPACE` while streaming: harmless.
- A goto keeps the colour scale it was written with until the next goto.
- Verify with JavaScript in a browser pane: `viewer.scene.pointclouds.filter(p => p.visible).map(p => p.pcoGeometry.url)`.
