# 3D Point-Cloud and Surface Review in the Browser with Potree

**For AI agents.** How to give an operator a 3D view of a dense LiDAR point cloud, derived surfaces (ground, DSM,
change maps, flood water) and workflow vectors (channels, changes) in a browser, driven by the workflow ("Show in
3D" flies to the item), consistent with QGIS. Written 2026-12-06 from the Thung Song DSM workflow (785 million
points, Potree 1.8.2, PotreeConverter 2.1.5).

---

## 1. When to use it

- The operator must judge things that are hard to see in 2D: roofs vs tree crowns, bridge decks, embankments, a
  channel under canopy, a pond behind a road, flood water over buildings.
- A desktop point-cloud tool (QT Modeler) is available but cannot be told where to look from outside, or is
  licence-limited; the browser viewer complements it.
- Everything is local (no web server beyond localhost; no upload).

## 2. Parts

| Part | Job |
|---|---|
| PotreeConverter | converts LAS/LAZ to Potree's octree format, one folder per layer |
| `potree_view.py build` | builds the copies: the classified point cloud (in blocks), our surfaces as points (each raster cell a point), coloured |
| `potree_view.py serve` | a small local HTTP server (127.0.0.1:8765) serving the Potree viewer, the clouds, and JSON endpoints |
| `potree_view.py goto x y --label --step --wkt` | writes `goto.json`: the spot, the step (its preset), the item's turned bounding box |
| `index.html` | the page: layer box with legends, presets per step, point size / budget, fly-to, clip box, vectors, show-through |
| `clouds.json` (manifest) | layers, classes, presets, legends, `built` (per layer: source time, date) |

## 3. Building the copies

- **Point cloud:** the classified tiles, grouped into blocks; a block is rebuilt only when one of its source tiles
  is newer than its copy. Colour modes: true colour (RGB) and classes (the same class colours as QGIS).
- **Surfaces as points:** each raster cell → one point (e.g. 1 m from a 0.5 m raster: every second cell), class
  set (ground 2 / building 6 / water 9), colour by height relative to the local ground (a scale from the shared
  palette) or baked RGB (e.g. change: lowered brown / same grey / raised red).
- **New copies go into new folders** (`<layer>_<date>`): an open viewer keeps reading the old one; the page tells
  the operator to press F5. Keep the two newest.
- **Record each build** (source time and date) so a status check can say a copy is behind its source.
- Rebuild the copies **after every rebuild** of the surfaces (part of "Rebuild and return").

## 4. The page

- **Layer box:** every layer tickable; surfaces one at a time (Shift keeps several); a colour choice per layer;
  a legend for whatever is on (classes, height, change, channel status).
- **Presets per step:** each step's "goto" sets the starting ticks (e.g. D2: classes + the D2 ground; D5: true colour
  + the change surface; D8: the test water).
- **Fly-to:** reads `goto.json` every few seconds; flies to the spot; a clip box fitted to the item's turned
  bounding box (or 80 m square); "Show all" removes the clip.
- **Point size:** adaptive size with a minimum node size; a fixed-size option; the point budget slider changes how
  many points stream, **not** the point size (operators expect otherwise: explain it).
- **Mouse:** handle the modern `wheel` event (Potree 1.8.2 listens to legacy `mousewheel` only); set the mouse
  position on mousedown/dblclick/wheel; make labels `pointer-events: none` so they don't block the mouse.
- **Vectors** (e.g. drainage channels): wide lines (three.js `LineSegments2` / `LineMaterial`) at the ground
  height + 0.3 m; solid for decided, dashed with a white underlay and a status-coloured midpoint dot for not yet
  decided, thin grey dashed for dropped; points for crossings; "Show through trees and roofs" (no depth test); a
  fly-to list ordered "not yet yours first"; "Show in QGIS" from the selected item. Re-read every 10 s so a mark
  made in the panel or QGIS recolours the line.
- **Late changes** as labels in their state's colour, with a list that flies to each.

## 5. Pitfalls met

- **"RangeError: offset is out of bounds"**: Potree 1.8.2 uses a fixed 2048-node visibility texture; large clouds
  overflow it. Lower the budget / raise the minimum node size and patch the texture size at serve time.
- A browser can report `ERR_NO_BUFFER_SPACE` while many tiles stream — harmless.
- The colour scale must not reuse the vector colour (here blue was reserved for channels: below-ground became
  charcoal/grey, water teal).
- A goto written before a colour-scale change keeps its old scale until the next goto.
- Starting the server from a short-lived shell kills it; run it as a background process.

## 6. Verification

- Open `http://127.0.0.1:8765/?step=<step>` in a browser pane; check via JavaScript which point clouds are visible
  and which folder each reads; screenshot at a small viewport for a readable image.
- After a rebuild: the status register shows each 3D copy current (source time = recorded source time).

## 7. Reference implementation

Thung Song (2026): `dsm\tools\potree_view.py`, `dsm\tools\potree_view\index.html`, `dsm\tools\channels_3d.py`;
data `G:\…\work\potree\` (viewer, clouds, `clouds.json`).
