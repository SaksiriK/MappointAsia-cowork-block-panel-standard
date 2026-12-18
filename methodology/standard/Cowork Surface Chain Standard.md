# Cowork Surface Chain Standard (2026-12-14, applied to N1, N5, N6)

From the N1 main-channels panel (operator's rules of 2026-12-14). It applies to every process step that changes a
surface (ground, DSM) one after the other: N1 main channels, then building footprints, and so on.

## 0. Policy: cumulative building (operator, 2026-12-17)
"I want each step to build a surface for the next so I can go back and check each step. This should be a policy of the
cowork steps, cumulative building."
1. Every step that changes the surface writes **its own surface, built on the surface of the step before it** in the
   workflow order. No step starts again from the source or from an earlier surface beside another step.
2. Each step's surface is kept (never overwritten by a later step), so the operator can open any step and see the
   surface as it stood after that step, and the difference it made.
3. A step added later into the chain (as N1b was) is put **in** the chain: the step after it is changed to read the new
   surface in the same change, in its rows, its engine and the catalog. Two steps in parallel on the same input is a fault.
4. The catalog shows the chain: each surface artifact lists the previous surface as an input, so a rebuild upstream
   marks every later surface out of date. The dependency audit checks it (planned check C-chain: every surface artifact
   but the first has exactly one surface input, and it is the one of the step before it).

## 1. The chain
1. Each step starts from the surface the step before it wrote, never from the source data again.
2. N1 writes: the ground with the main channels burnt and the culverts and burns that unblock flow, as a raster, plus
   the approximate blue channel vector (the decided main channels). Both are written for HEC-RAS.
3. The source terrain is never edited; each step writes its own copy and records its input (status register).
4. The surface of a step and its inputs are catalog artifacts (inputs, users, rebuild), so a change upstream marks every
   later surface out of date.

## 2. What QGIS shows in a step (Show)
1. Only the layers of this step, cumulative by level inside the step (level 1 = first AI-built part ... last level =
   this step's surface). Detail layers of earlier steps are not repeated: the operator opens that step's panel to see them.
2. Always present as reference: the final approximate blue channel vector (solid blue, channels only), the city boundary
   and the hillshade of the incoming surface.
3. Rasters below vectors; this step's built surface on top of the rasters. Oldest layer at the bottom, newest on top.
4. A step's Show zooms to the city (the listener transforms each layer's extent to the map CRS; no layer in degrees).

## 3. The panel pattern (look and feel)
1. A step is a row of numbered AI-built parts. Each: a purple "AI built only - nothing here is decided" tag, a build
   button labelled "AI built: ...", Show in QGIS (adds that part's layers), then Accept or Send back by the operator.
2. The order is strict: a part unlocks when the one before is accepted. The last part builds the step's surface; the
   operator's final look along the blue channels is the check, then Approve (operator only).
3. Decisions by class or one by one; the AI agent may take over decisions on the operator's request.
4. Provenance mark: every decision carries who made it (your own mark / your layer / AI agent's proposal accepted /
   rule's answer applied in bulk / earlier mark). It stays visible in the written lists; AI-settled decisions can be
   reviewed later (purple).
5. Colours from `palette.json`: blue for channels only, purple for the AI agent. No new colour without a palette entry.
6. Rows (`docs\block_rows\`) before and after every change; audit B12 / B14; each changed part looked at on screen (S12).

## 4. HEC-RAS compatibility
1. Every step runs a cheap structural check on its surface (seconds): no sink on a blue channel, no channel bed rising
   downstream, nothing built on a blue channel (footprints), cuts within the stated limit.
2. One real HEC-RAS test (headless test copy, uniform rain, free outlets) on the last surface, where it is most
   efficient; run earlier only when a step's structural check fails or the step is a risk.
3. Sizes (culvert width, burn width, depth) are marked ASSUMED until a field check or the model run says otherwise;
   the operator decides corrections after seeing HEC-RAS scenario results.

## 5. The next step (building footprints), as agreed
Starts from the N1 surface; shows only footprint layers (candidate footprints, doubtful ones, buildings on channels) over
the blue channels; builds the building surface on the N1 surface; its structural check flags any building on a blue
channel.

## Open
- The per-step structural check is not built yet (N1 has none as a button; its checks are inside the engines).
- Surface-chain catalog entries for the next step to be added when it is built.


## 5. The chain as built (Thung Song, 2026-12-14; operator: "each block builds or adds on to the surface")
| Surface | Step | Adds on the one before | Written as |
|---|---|---|---|
| 0 | D2 | the LiDAR ground, conditioned | `ground_conditioned_0p5m.tif` |
| 1 | N1 | main channels, culverts and burns cut in | `N1_main_channels\dsm_n1\dsm_n1.tif` |
| 2 | N5 | solid buildings raised (D3 outlines + D4 volumes; AI decides the doubtful ones; N1 channels stay open under them) | `N5_buildings\dsm_n5.tif` |
| 3 | N6 | holes, false pits, spikes fixed by class; real hollows kept; no-ground areas listed, never invented | `N6_anomalies\dsm_n6.tif` |
| (4) | N7 | not a new surface: HEC-RAS ingestion test of surface 3 (perimeter, terrain, Manning's n, structures, preprocessor on a test copy, rain-on-grid flow check) | test copy; plan and geometry untouched |
Rules added: (1) a surface step's catalog has two artifacts, the decisions (a) and the surface (b), each with inputs and rebuild;
(2) the AI decides by class (Panel Standard 6f); (3) the step shows its classes in the map legend with counts; (4) a step that changes
what an earlier step decided (a building over an N1 channel) keeps the earlier decision and lists the case; (5) the master panel
lists only the steps on the path: a retired step keeps its code and catalog rows but leaves the list; (6) a provisional step is never
skipped by the "Next" line (`provisional_passes` off) unless the operator says so.

## 6. The chain found on 2026-12-17 (N1b approved) and the chain to build
Found: N1b (`N1b_drainage_channels\n1b_surface.tif`, approved 12-17 08:30) and N1 (`dsm_n1.tif`) both start from the D2
ground; N5 reads N1's surface, so N1b's channels do not reach N5, N6 or N7 (only its HEC-RAS structures reach N7). A fault
under §0.3.

| Surface | Step | Adds on the one before | Built on |
|---|---|---|---|
| 0 | D2 | LiDAR ground, conditioned | the source |
| 1 | N1b | the city map's drainage channels cut to the design bed, structures' openings | surface 0 |
| 1b | N1 | only the main channels not on the city map (mountain side, other streams) | surface 1 (to change) |
| 2 | N5 | solid buildings raised, channels open under them | surface 1b (to change: reads N1's, which reads N1b's) |
| 3 | N6 | no-data holes, false pits, spikes fixed; real hollows and channel cells kept | surface 2 |
| (4) | N7 | HEC-RAS ingestion test of surface 3 and the structures of N1b / N1 | surface 3 |
Rows for the N1 change are to be agreed with the operator before the code.

**2026-12-17 10:12, renumbered (operator: "why is n6 before n5 ... fix it"):** a step's number follows its place in the chain.
Ground anomalies is N5 (surface 2), structures N6 (surface 3). Rule: when a step is moved in the chain, its number moves with it
(ids, folders, catalog ids and the register's history together); text written earlier keeps its numbers as history.
