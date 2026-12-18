# One Colour Palette Across GIS and 3D Viewers

**For AI agents.** How to keep colours identical in QGIS, a 3D viewer (Potree), baked point colours and panel
pictures, with each colour reserved for one meaning. Written 2026-12-06 after the Thung Song operator asked for
channel vectors to stand out ("use blue for channels; leave blue out of the DSM gradients; QGIS and Potree
consistent").

---

## 1. The rule

**One file holds every colour** (`palette.json` in the shared code). Every viewer and every builder reads it.
**A colour has one meaning** across the whole project. A new colour goes into the palette, never only into one
viewer.

## 2. What the palette holds (example structure)

| Key | Example | Meaning |
|---|---|---|
| `channel` | `#1e6fd9` | channels / drainage vectors only (blue reserved) |
| `channel_dropped` | `#9e9e9e` | dropped / not a channel |
| `status` | yours `#2e7d32`, provisional `#7b4fc9`, waiting `#ef9f27`, field `#e24b4a`, dropped `#9e9e9e` | where a decision stands (same as the panels' colour language) |
| `status_label` | text per status | legends |
| `height_scale` | pairs (metres relative to local ground, colour): below ground charcoal → grey, ground brown, low structures green, houses yellow-orange, tall buildings red | surfaces by height |
| `height_legend` | colour + text | the legend for the above |
| `change` | lowered_far / lowered_near (browns), same (light grey), raised_near / raised_far (reds) | a surface's change against a reference |
| `height_above_ground_ramp` | yellow → dark red | heights above ground, water depth (until a depth colour is chosen) |
| `class_water` | teal | the water class in point clouds (not blue) |
| `layer` | `single:<name>` colours for single-colour layers (findings, sinks, survey sites, roads…) | layers with one colour |

## 3. How each consumer reads it

- **QGIS listener:** reads the file given by an environment variable at QGIS start (with a relative fallback and
  built-in defaults); every named style takes its colours from it; `single:<key>` styles look up `layer[key]`.
- **3D viewer:** the server writes the height scale and legends into its manifest from the palette; vectors get
  `channel` and `status` colours from the endpoint that serves them.
- **Builders that bake colours into points** (e.g. the change surface) read the palette when building — a colour
  change requires rebuilding those copies.
- **Panel pictures** (matplotlib) should read it too (often forgotten).

## 4. Line styles are part of the palette's meaning

Colour alone cannot carry everything. In Thung Song: decided = solid blue; not yet decided = dashed blue with a
white underlay (gaps stay visible over a solid line) and a dot in the status colour at the middle; dropped = thin
grey dashed; crossings = points in the status colour. The same in QGIS and 3D.

## 5. Checking it

- A generated viewer table lists every QGIS style with the colours it uses, and every colour written in viewer
  code that is **not** in the palette.
- A check fails when a non-channel style uses a blue, or when a layer name says "blue" for something not a channel.

## 6. Pitfalls

- Water depth is shown in blues by convention; with blue reserved for channels, decide explicitly (non-blue depth
  ramp, or blue depth with channels drawn as thin dark outlines on result maps) and record the decision.
- Baked colours (in LAS points) do not change until rebuilt.

## 7. Reference implementation

Thung Song (2026): `common\cowork_ui\palette.json` + `palette.py`; consumers `dsm\tools\qgis_listener.py`,
`potree_view.py`, `channels_3d.py`, `d6_compare.py`; check `dsm\tools\viewer_features.py`.
