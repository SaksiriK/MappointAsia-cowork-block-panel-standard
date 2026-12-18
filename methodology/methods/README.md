# Methods — index (methodology\methods\)

Methods written for AI agents to reuse in future projects. Each document stands alone: when to use it, inputs,
outputs, the procedure in detail, rules, pitfalls met, how to verify, and where a reference implementation lives.
They were written on 2026-12-06 from the Thung Song city DSM + flood modelling project (HEC-RAS 2D, QGIS, Potree,
QT Modeler), but are written to apply beyond it. Moved here from `E:\AI methodologies\` on 2026-12-15 (operator),
beside the standard and the kit; 14 (a pointer to the Panel Standard) was dropped.

## How to work (process methods)

| # | Document | Use it for |
|---|---|---|
| 01 | Cowork Workflow Method — Operator, AI Agent and Step Panels | building any step-by-step product with a human operator deciding and an AI agent doing the work |
| - | The standard (`..\standard\`) and the procedure (`..\Building a block panel.md`) | **required** layout and behaviour of every block panel, the Panel Table, the look and feel; how a Block is built and checked |
| 02 | Shared State and Synchronization Method — Panels, QGIS, 3D, QT Modeler and a Status Database | the mechanism: state files, the five flows, rules, how to build a step, build order |
| 13 | Quality Gates for Multi-Panel Tools — Coverage Tables and Checks | making one improvement reach every panel; generated tables and checks |
| 06 | Late Changes After Approval — Change Register and Rebuild Chain | corrections after a step is approved, without losing approvals or forgetting downstream work |

## How to show and decide (viewer methods)

| # | Document | Use it for |
|---|---|---|
| 03 | Driving QGIS from a Workflow Without Touching Its Window — Bridge, Listener, Named Styles, Review Lists, Right-Click Actions | layers in the operator's QGIS, deciding on the map |
| 04 | 3D Point-Cloud and Surface Review in the Browser with Potree | 3D review of point clouds, surfaces, vectors, flood water |
| 05 | One Colour Palette Across GIS and 3D Viewers | identical colours everywhere, one meaning per colour |

## Domain methods (not in this repository)

The domain methods written with the same standard (HEC-RAS headless runs and terrain tests, the hydro-enforced city
DSM, rooftop solar, watersheds that respect canals, QField survey packages: 07-12) stay with the project they came
from, the Thung Song study; a project that needs one copies it from there.

## Suggested reading order for a new cowork project

01 → the standard → 02 → 13 → 03 → 05 → 04 → 06, then the domain methods the project needs.
