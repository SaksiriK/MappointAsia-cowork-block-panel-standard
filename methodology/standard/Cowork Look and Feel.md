# Cowork Look and Feel - the colours and faces of every cowork panel

**Generated from the shared code** (`common\checks\look_and_feel.py`); do not edit by hand. Change the code (`common\cowork_ui\`), then run the script: the panels and this document stay the same. Part of the Cowork Standard (see `Cowork Standard - Overview.md`); the layout and behaviour are in `Cowork Panel Standard.md`.

**Goes with the Cowork Panel Table** (`Cowork Panel Table.md`, 2026-12-10): the table says what every Block and step must have, the button roles and which buttons are active and framed in each state; this document says how they look. Together they are the panel standard.

## Principles

- **A colour means one thing everywhere.** A button's colour is its job; a block's colour is its state; a decision's colour is the same in the panel, in QGIS and in the 3D viewer. **So is every feature's colour** (a class, a status, a layer): one entry in `palette.json`, read by the panel map, the QGIS style and the 3D viewer; where a viewer cannot show it, the table says why (operator, 2026-12-12).
- **Blue is for water.** Channels are blue on every map and in 3D; the height scales leave blue out.
- **The one action that matters stands out.** Approve is the only bright, filled button; everything else is pale with a coloured border. On top of that, **one** button per panel carries the attention mark: red = must do now, black frame = do this next, purple line = the AI agent points (see Attention).
- **Grey means not now, and says why.** A disabled control has its reason beside it.
- **Faces:** Segoe UI; titles 10-11 pt bold, body 9-10 pt, reasons 8 pt grey.

## Block states (`StepBlocks.COL`)

| State | Bar | Light | Text | Label |
|---|---|---|---|---|
| `todo` | `#888780` | `#F1EFE8` | `#444441` | not started |
| `waiting` | `#EF9F27` | `#FAEEDA` | `#633806` | waiting for you |
| `ready_ai` | `#EF9F27` | `#FAEEDA` | `#633806` | ready: ask the AI agent |
| `running` | `#378ADD` | `#E6F1FB` | `#0C447C` | running |
| `review` | `#EF9F27` | `#FAEEDA` | `#633806` | AI agent finished: accept? |
| `ai_wait` | `#EF9F27` | `#FAEEDA` | `#633806` | waiting for the AI agent |
| `done` | `#639922` | `#EAF3DE` | `#27500A` | done |
| `redo` | `#E24B4A` | `#FCEBEB` | `#791F1F` | redo |

Provisional (decisions still the rule's or the AI agent's): purple `#7b4fc9`. Reference mode (an approved step opened to look back): grey band `#d9d9d9`; needs redo: orange band `#fdae6b`; working: `#dbe9f6`.

## Buttons: the colour is the job (`panel_common.BTN`)

| Kind | Background | Text | Border | Used for |
|---|---|---|---|---|
| `keep` | `#e3f1df` | `#1b5e20` | `#2e7d32` | a decision: keep as it is |
| `change` | `#fde3cc` | `#8a3b00` | `#e65100` | a decision: change the DSM (fill, burn, accept the fix) |
| `structure` | `#dbe8f8` | `#0d3c78` | `#1565c0` | a decision: a structure in HEC-RAS / open under a roof |
| `notreal` | `#eeeeee` | `#424242` | `#9e9e9e` | a decision: not real / not needed |
| `field` | `#efe0f5` | `#4a148c` | `#7b1fa2` | a decision: the field survey settles it |
| `move` | `#f3f3f3` | `#333333` | `#bdbdbd` | previous / next / clear |
| `look` | `#dff2ef` | `#004d40` | `#00897b` | in QGIS / in 3D / in QT Modeler / more views |
| `qgis` | `#cfe8e4` | `#00382f` | `#00695c` | the QGIS round trip (review there, take the decisions in) |
| `bulk` | `#fff3c4` | `#6d4c00` | `#f9a825` | many items at once (always asks) |
| `ai` | `#ede0f7` | `#4a148c` | `#8e24aa` | the AI agent / the AI's provisional marks |
| `run` | `#dbe8f8` | `#0d3c78` | `#1565c0` | run / prepare / rebuild |
| `approve` | `#dcefd5` | `#1b5e20` | `#388e3c` | mark done / accept / approve |
| `features` | `#e8eaf6` | `#1a237e` | `#3949ab` | the HEC-RAS feature list |

## The Approve button (`approve_widget`)

| Look | Background | Text | Border | When |
|---|---|---|---|---|
| bright green | `#16a34a` | `#ffffff` bold | `#0f7a37` | it can be pressed now |
| bright blue | `#0ea5e9` | `#ffffff` bold | `#0369a1` | the blocks left are the AI agent's: approve ahead, it counts when they are done |
| grey | `#d9d9d9` | `#8c8c8c` | `#c4c4c4` | not yet; the reason is written under it |

Text "✔  Approve <step>", Segoe UI 10 bold, flat, 16 px side padding; the reason under it in 8 pt.

## Attention: the button to press now (`attention.py`)

| Level | Button | Frame | Next line / block frame | When |
|---|---|---|---|---|
| must do now | `#d32f2f` fill, `#ffffff` bold | `#111111` 3 px solid | `#d32f2f` | out of date / redo, the Approve the next steps wait for, Redo this step |
| do this next | its own colour | `#111111` 3 px solid | #fff4c2 line, `#111111` frame | the next button on the path |
| the AI agent points | its own colour | `#111111` 3 px solid | `#8e24aa` | the AI agent's pointer, with its reason |

One target per panel, at most one red. The Next line sits under the block count; a click opens the block.

**"AI may do it": the click sequence** (`StepBlocks._ai_sequence`, 2026-12-09). A block with "AI may do it" ticked (not done, not Approve) shows above its buttons, on #f6f0fb with a #d9c3ea line: **With the AI agent: ① Ask the AI agent to do it → ② it works (blue) → ③ Accept / Send back**. The current step is #fff4c2 with a 2 px black frame, earlier ones are ticked (✓, grey). The attention follows: ① framed (red when the block is to redo), ③ frames Accept.

## The sequence row (`panel_common.SEQ_COL`, Cowork Panel Standard §6c)

Every step's presses in order (builds, then report, review, Accept, Approve); the AI agent's clicks use the same row.

| Role | Colour |
|---|---|
| row | `#f6f0fb` |
| border | `#d9c3ea` |
| title | `#4a148c` |
| arrow | `#777777` |
| now | `#fff4c2` |
| frame | `#111111` |
| todo | `#111111` |
| done | `#888888` |
| skipped | `#888888` |
| waiting | `#eeeeee` |

## Builds (`viewer_actions.BUILD_COL`, `BUILD_BOX`, standard §3a)

| State | Text | Background | Label |
|---|---|---|---|
| done | `#27500A` | `#EAF3DE` | built |
| redo | `#791F1F` | `#FCEBEB` | out of date: build again |
| running | `#0C447C` | `#E6F1FB` | building |
| todo | `#444441` | `#F1EFE8` | not built yet |

| Part | Colour |
|---|---|
| border | `#d8d8d8` |
| line | `#555555` |
| waits | `#8a5a00` |
| hint | `#777777` |

## The review's line (`report_review.LINE_COL`, T8)

| State | Colour |
|---|---|
| none | `#7f7f7f` |
| stale | `#b35806` |
| current | `#6a3d9a` |

## Check rows (`STATUS_BG`)

| Status | Background |
|---|---|
| OK | `#e5f5e0` |
| WARN | `#fff4c2` |
| MISSING | `#fcbba1` |
| INFO | `#eef3fb` |

## Maps and 3D: one palette (`palette.json`)

Channels `#1e6fd9` (dropped `#9e9e9e`).

| Decision status | Colour | Meaning |
|---|---|---|
| `yours` | `#2e7d32` | decided by you |
| `provisional` | `#7b4fc9` | provisional (rule / AI agent) |
| `waiting` | `#ef9f27` | waiting for your mark |
| `field` | `#e24b4a` | to the field survey |
| `dropped` | `#9e9e9e` | dropped / not a channel |

| Channel line | Style |
|---|---|
| `yours` | solid blue |
| `not_yet` | dashed blue + a dot in the status colour |
| `dropped` | thin grey dashed |

**height scale:** -4 `#1b1b1b` → -1.2 `#3e3e3e` → -1.19 `#6f6f6f` → -0.35 `#a2a2a2` → -0.34 `#7a4a22` → 0.6 `#a8743f` → 0.61 `#4caf50` → 2.5 `#9ccc3c` → 2.51 `#f0d000` → 6 `#ff8c00` → 6.01 `#e8401c` → 14 `#b0000a`

## What a block says when it cannot run, and surface colours (2026-12-14)

- **A refused build** (the register says an input is not current): its run buttons are grey and the line under it says "Blocked by another step: <what> (step X). Nothing to do in this block." or "Waits for an earlier block: <why>". Never a button that answers "Not yet" after the press (standard 6e).
- **Surface layers** (QGIS and the step map): the step's own surface on top of the rasters, terrain ramp; blue is for channels only; decisions: AI agent purple, operator green, waiting amber, field red, kept grey.
- **Classes of a surface step** (one colour per class, named in the legend with its count): buildings solid brown `#8d6e63`, open teal `#26a69a`, ignored grey `#bdbdbd`; anomalies: hole orange `#ef6c00`, false pit amber `#ffb300`, real hollow teal `#26a69a`, in a channel grey `#9e9e9e`, wide flat light teal `#80cbc4`, spike brown `#8d6e63`, no ground red `#c62828`; a building over a channel outlined amber `#ffb300`.
- **The map follows the block** the operator opened last (one picture per block, standard 3c).

## Using it in a new project

Import the shared base (`common\cowork_ui\`): `kbutton(parent, text, kind, cmd)` for every button (pick the kind by its job), `approve_button(...)` for Approve, `StepBlocks` for the blocks, `palette.load()` for map and 3D styles. A new kind of job gets a new `BTN` entry (and a line in `BTN_KEY`), never a one-off colour in a panel; then run this script.
