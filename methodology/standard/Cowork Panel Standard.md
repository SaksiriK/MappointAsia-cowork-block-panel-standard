# Cowork Panel Standard — what every step panel must contain and how it must behave

**Part of the Cowork Standard: start at `Cowork Standard - Overview.md`; the colours are in `Cowork Look and Feel.md`
(generated).** **This is the only copy.** Location: `methodology\standard\Cowork Panel Standard.md`. Every project, method
document and skill points here; read and update it here only (other places hold a pointer, never a copy).

Written 2026-12-07 after the flood panels F1–F7 of the Thung Song project were built from the shared base without
viewer buttons and with a block stuck "running" (operator: "is there an architecture document describing the
panels concept … why is it not standardised in the workflow"). This is a **standard** (required), not a
description: every step panel of every cowork workflow (e.g. DSM D0–D9, flood F1–F7, any future one) follows it,
the shared base enforces it, and a panel is not reported "ready" before its acceptance checklist passes.
Related: `methodology\methods\` 01 (cowork method), 02 (state and synchronisation), 13 (quality gates); in a
project: its methodology, sync method and coverage tables (Thung Song: `docs\cowork_methodology.md`,
`docs\cowork_sync_method.md`, `docs\panel_capabilities.md`).

---

## 1. Regions of a step panel (same order, same place, every panel)

```
┌──────────────────────────────── title: "<id> <name> — <mode: work | reference>" ─────────────────────────────┐
│ LEFT (picture)                         │ RIGHT                                                                │
│  the step's map / picture of its       │  HEADER   mode (work / reference / look ahead), the step's status    │
│  current result, with its legend;      │           line, "What is this step?" (EN / TH)                       │
│  click = choose an item / a place      │  BLOCKS   a, b, c … (§2), the last always "Approve <id>"             │
│                                        │  REVIEW   the step's review list (§4), when it has item decisions     │
│                                        │  CONSOLE  follows the running job and the AI agent's work (§5)       │
│                                        │  REMARKS  remarks / recommendations of this step                    │
│                                        │  BOTTOM STRIP  "Rebuild and return" (bright, same place everywhere), │
│                                        │           Changes, Owed actions of this step, Close                 │
└────────────────────────────────────────┴──────────────────────────────────────────────────────────────────────┘
```

## 2. The block contract

Each block is declared as data and drawn by the shared base (`StepBlocks`). Required fields:

| Field | Meaning |
|---|---|
| `id`, `title` | "a", "Bare-ground routing terrain" |
| `check(entry) → (state, line)` | worked out **from files** every refresh: `todo` / `running` / `done` / `redo`, and a one-line result |
| `why`, `gives` | why this block, what it gives the next steps (shown first when opened) |
| `body` | the block's tools: a **run** body (engine buttons), a **review** body (the review list), a **card** body (instruction card for another program, e.g. HEC-RAS, with "Open in …" buttons), or custom |
| `me`, `ai`, `default` | ticks "I do it" / "AI may do it"; `ai=False` for Approve |
| `ai_action` | what the AI agent is asked to do (goes into its request); a text starting "never" makes the block the operator's only (`ai=False`: the AI tick shows "AI: never (always yours)", and a tick saved earlier no longer makes it wait for the AI agent; 2026-12-20) |
| `ai_recommended` | text when the AI agent should lead (model tests, runs needing specialist know-how): yellow banner, ticks AI on / I off |
| `manual` | the operator marks it done (reviews, spot-checks) |
| **`views`** | **the block's viewer declaration (§3) — required for every block that produces or reviews something; or `"n/a: <why>"`** |
| **`makes`** | (2026-12-09) a block that writes a file has that file as an **artifact in the workflow's catalog** (its step and block, inputs, users); a block that writes none says why: `makes="n/a: <why>"` (a choice recorded elsewhere, a link to another workflow, an option that is off). Manual (card) blocks need neither. Checked by the dependency audit (§7a, B). |

The last block is always **Approve** (operator only). Blocks run in strict order: a block's work buttons stay
disabled until every block before it is done (green), and **a block is not green while a block before it in
the same step is not** (it shows "done before, counts again when everything before it is green"; since
2026-12-09 inside a step as well as across steps).

**An Accept after every action** (operator, 2026-12-20; rows `docs\block_rows\KIT_accept_rows.md` AA1-AA7, audit
element S16). A block that does an action (a build, a run button of its own, a review list written, a decision) ends
with an **Accept**: it is green only once an Accept is recorded after its last action. The operator presses it, or
tells the AI agent in chat to act as the operator at that point ("do it"); that press is outside the panel's
control and is recorded as the AI agent's, on the operator's word. The step's approval counts as the Accept of every
action before it. Exempt: the Approve block, a link-only block that makes nothing, a block whose own button is an
Accept. The audit checks the Accept's presence for every block of a panel when it is built (S16). Built 2026-12-20 (rule R-S16): the
block shows "done: accept?" with the Accept framed until it is pressed; the AI agent's press, on the operator's word,
is `workflow.py --config C accept <step> <block> --word "<the operator's words>"`.

**The Accept is always drawn** (operator, 2026-12-21, F5 d; rows `KIT_accept_rows.md` AD10b/AD10c). Every acting block shows its Accept in every state: grey with what comes first beside it ("first: Open the report"), active only in 'to accept'. A block whose results sequence ends in the Accept (report, review, Accept) shows it grey until the sequence reaches it; a remade report asks for 'Open the report' again. The button audit (`activation_dry_run.py`) fails an acting block with no Accept drawn: checking each drawn button's state is not enough, its presence is checked too.

**After an agreed rework, the AI agent re-accepts the earlier steps** (operator, 2026-12-20: "If you have to go back and modify a dataset after we agree, you should accept each of the prior steps"). A change agreed in the current panel that reruns earlier blocks or steps must not send the operator back through blocks already accepted: the AI agent reruns them through the controller, compares each result with the accepted one, and presses each Accept on the operator's standing word (recorded as such). A result that differs beyond the agreed change is shown to the operator first. The step's Approve stays the operator's.

**One status script** (operator, 2026-12-20: "The block panels status should be a script, not your independent
read"; rows `docs\block_rows\KIT_status_script_rows.md` BS1-BS9, audit element S17). A block's state, line, gating
and owed press are worked out in ONE place, `common\cowork_ui\block_status.py` (`evaluate`), from the record through
the rules engine. The panel draws its answer; the command line (`block_status.py --config C [chain | step <id> |
sync | full]`), the after-run report and the checks use the same function without a window. The AI agent quotes it
and never pieces a state together from the files. **Every run through `controller.py run` ends with its report**:
the approvals the run made stale, the next press (the earliest in the chain, with who presses it) and the owed presses
in chain order, with who built each result and when; a panel whose last drawing differs from it is reported as out
of sync, never written over. The script never changes a state, an approval or a result. Checked by
`common\checks\block_status_check.py` (no second calculation; the Approve check reads the states of the same
evaluation; a stale approval upstream comes first).

**The AI agent's watchdog** (operator, 2026-12-20: "How can we make it persistent like having a watchdog routine
to check"; rows `docs\block_rows\KIT_agent_watch_rows.md` AW1-AW9). The Claude session working in a folder runs
`common\cowork_ui\agent_watch.py --config C` in its background (re-armed each time its monitor expires). Every 30 s
it writes the heartbeat `agent\agent.alive`, so the panels show the AI agent connected exactly while it runs, and it
prints one line per new request, which wakes the AI agent; requests queued before it started are listed once as
such. When the session closes the heartbeat stops and the panels say NOT CONNECTED within 2 minutes - the truth.
It runs nothing and changes nothing. `agent_watch.py --config C status` says whether one runs; the overview and the
panel headers show "connected (watchdog since HH:MM)" or the last beat. Checked by
`common\checks\agent_watch_check.py`.

**The workflow interface** (2026-12-09). A workflow gives the shared kit what only it knows, and the kit names
no project ids:
- `Workflow.block_defs(cfg)` gives every step's blocks without a window (`step_panel.headless_blocks`).
- The catalog module gives the artifacts and three declarations:
  - `OPTIONAL`: inputs used when they exist;
  - `LINK_STEPS`: steps whose rows are another workflow's products;
  - `BACK_LINKS`: dependencies against the step or block order, each with its reason.

  `status_db.relations` reads them.

## 3. Viewers: declared per block, drawn by the base

`views` = `{"qgis": layers(), "d3": {...}, "qtm": {...}}` (any may be `"n/a: why"`):

| Key | Content | Button the base draws in the block |
|---|---|---|
| `qgis` | a function returning the block's layers `[{id, name, path, kind, style, visible}]`; every layer with a **named style** from the palette | **Show in QGIS** (this block's view: its layers ticked, the step's Reference group, earlier blocks unticked) |
| `d3` | `{layers: [3D layer names], preset: step, build: how to make missing copies}` | **Show in 3D** (fly to the step's area / the selected item, the preset's ticks) |
| `qtm` | `{clip: "points 80 m" | "DSM + points 300 m"}` | **Open in QT Modeler** (at the selected item / place) |

Rules:
- The **base** draws these buttons from the declaration — a panel never writes its own viewer buttons. A block
  without a declaration fails the check.
- **Items** (review lists, selected places) always get the same item row: **in QGIS · in 3D · in QT Modeler · copy
  x,y · copy lat,lon**, and the right-click in QGIS (§4).
- The workflow's bridge passes **its own** config and request queue (each workflow has its queue; one QGIS serves all).
- Every declared layer appears in the generated viewer table with its 3D / QT Modeler counterpart.
- **A 3D view shows what the step works on** (2026-12-21, rows HL12): the preset names the surface, the line sets on (the project's table may add sets of its own, each with its own tick box and legend part), whether the change labels show and whether the point cloud starts on; the clip box keeps the highest ground inside it whole, also beyond the main ground (the project's table names its other grounds, `box_grounds`; rows M3D4). A view still on an earlier step's preset is a defect.

### 3a. Builds: every build of data can be viewed, views accumulate (policy, 2026-12-08)

Operator: "each build of data can be viewed in QGIS and 3D with build layers accumulating … built into the format,
but no data available till the step is done."

- **The unit of viewing is a build** (any engine run that writes data), not the block. A block with more than one
  build declares `builds=[…]` instead of one `views`; a one-build block may keep `views` (it is its build).
- A build declares: `id` (a1, a2 …), `title`, `note`, `run` (its button(s)), **`artifacts`** (its ids in the central
  status register, §6 — the build's state comes from there: built and current / out of date / not built), or a
  `check()` for what the register does not hold, `picture`, and its **own** `qgis` layers, `d3`, `qtm` (each may be
  `"n/a: why"`; `qgis` and `d3` are required).
- **The base draws every build from the start**, in order, as its own box: title, state (not built yet / built /
  out of date: build again / building), run button, and the view row **Picture · Show in QGIS · Show in 3D · Open
  in QT Modeler**. The view row is **greyed out, "no data until it is built"**, until the build's artifacts are
  current. The panel writes none of these buttons (hand-written stage buttons fail the check).
- **Views accumulate:** the QGIS view of build *n* = its own layers on top, then every earlier build of the block
  that is built and current (latest on top), then the step's inputs (`builds_base`, e.g. the bare ground + the
  city edge). Not-built or out-of-date builds add nothing. 3D: the step's preset, flown to the build's place.
- **The layer order is the build order (operator, 2026-12-16: "newer layers on top of older ones ... city map layer
  at the bottom. Then AI built on top of it"):** the kit stacks every QGIS request by the relationship table, not by
  the panel's list: a later step above an earlier one, a later block above an earlier one, in one block a layer built
  from another above it; the step's inputs and delivered data (files outside the workflow's folders) the lowest.
  `view_bridge.stack`; checked by `viewer_features.py --check` (a layer with no rank is a gap); rows
  `docs\block_rows\KIT_layer_order_rows.md`.
- **Rasters at the bottom, always (operator, 2026-12-16: "raster layers must be at the bottom. This rule should be in
  the standard for QGIS showing along with layer creation chronology"):** every raster is below every vector in the
  QGIS layer list, the Reference rasters (orthophoto, online maps, the reference surface) included. Top to bottom:
  this block's vectors (newest first), earlier blocks' vectors, Outlines (the Reference lines), the step's surfaces
  (newest first), the Reference group last. The listener puts the Reference group last after every request and
  every reload (`qgis_listener.sink_reference`, v52).
- **Two layer orders, each feature drawn once (operator, 2026-12-16: "2 type of order of layers a) chronological b) by
  feature by creation agent in chronological order"):** (a) by build, one group per block, newest on top (the default);
  (b) by feature type, inside it one sub-group per creation agent (city map, rules, AI agent, operator, build), newest
  on top; points above lines above areas; rasters stay below. The order is a record (`view_order.json`), switched in
  QGIS (toolbar "Layer order", City DSM menu) or by `view_bridge.py order`. Every layer declares its `feature` and
  `agent`; a layer that draws another's features again declares `covers` (the covered one is unticked) or is an
  `overlay` (a check marking a problem); a layer whose features were decided by several agents is `split` so each
  feature is drawn once, in the newest agent's sub-layer. A layer a block builds from an input shows only what the
  block added. `viewer_features.py --check` finds two ticked layers drawing the same features (rows KIT LO11-LO17).
- **The step's picture (left) follows the same rule:** the inputs, then only what is built and current; its legend
  lists only what is drawn.
- **One build at a time:** a build never starts the next one by itself, so each can be looked at before the next.
- **A redo starts from nothing:** the step sets its earlier outputs aside (kept in `_previous\<date time>\`), so
  nothing built in an earlier round is shown as current.
- **Where the state lives:** the status, process and permission controller (§6a) on the central status register.
  The panel, the overview, the AI agent and the check all read the same rows; a new build output is first added
  to the register's catalog. A build's run button asks the controller's permission (its inputs current) and says
  what it waits for.

### 3d. A saved viewer package per step (operator, 2026-12-22; adapter contract V10; QGIS in the reference)

Every step writes, in its own folder, **`<step id>.gpkg`** (its vector layers, each with its style saved inside) and
**`<step id>.qgz`** (the project that opens them: one group per block, newest on top, the inputs and the Reference
group below, rasters at the bottom, relative paths). The layers are the step's declared QGIS layers prepared exactly
as a live request (§3a: split, ranked, stacked), so the package looks like the live window. Inputs from outside the
folder and rasters are referenced, not copied. Made by the Approve press, by the **QGIS package** button in the top
row, and by `common\viewers\step_package.py`; artifact `<step id>_package` in the status register (out of date
when a step artifact is newer); an approved step without a current package is a WARN in the panel table audit.
One index page per workflow, `<out_dir>\step_packages.html`, lists every step in order with each package made of it (earlier ones kept in `_packages\<date>`): the audit chronology; its **Open in QGIS** links work through the kit's local helper (`step_package.py serve`). Rows: `docs\block_rows\KIT_step_package_rows.md` (SP1-SP11).

### 3e. Cumulative building: each step builds on the one before (policy, operator 2026-12-17)

"I want each step to build a surface for the next so I can go back and check each step. This should be a policy of
the cowork steps, cumulative building." It holds for any product made in stages (a surface, an image, a layer set):

1. Every step that changes the product writes **its own version, built on the version of the step before it** in
   the workflow order. No step starts again from the source or from an earlier version beside another step.
2. Each step's version is kept (never overwritten by a later step), so the operator can open any step and see the
   product as it stood after it, and the difference it made.
3. A step added later into the chain is put **in** the chain: the step after it is changed to read the new version in
   the same change (its rows, its engine, the catalog). Two steps in parallel on the same input is a fault.
4. The catalog shows the chain: each version lists the previous one as an input, so a rebuild upstream marks every
   later version out of date. Checked by the dependency audit (C-chain: the workflow declares its kept versions in
   order; each but the first has exactly one such input, the one of the step before it).

Worked example: the city DSM chain, `..\examples\flood_dsm\Cowork Surface Chain Standard.md` (in the reference project's `methodology\`, not in the standard repository).

### 3b. Sources and rerun (2026-12-08)

- **A workflow starts with a sources step** (flood: F0) when its results depend on map data the operator may improve:
  one **source row** per source (base: `viewer_actions.source_rows`): a tick to include it, its kind (online /
  from another step / your file / drawn here), what it holds and how much of the study area it covers, its
  licence, Show in QGIS on the step's context. Online sources are ticked and fetched (with their date); local files
  are pointed to and never copied or changed; "Digitize a new layer" makes an empty layer with the agreed fields
  and opens it in QGIS over the imagery that may be traced. A "write the selection" build hands one file per role
  to the next steps, which read only that (and show it: "Map sources: …", with a button back to the sources step).
- **Rerun from here** (base, every block with artifacts in the register): sets aside this block's outputs and
  everything built from them in the step (events only; files are overwritten when built again), after listing them
  for the operator; "Undo the rerun" restores them until rebuilt. The bars go grey, the views greyed out, the
  picture back to the inputs: the operator walks the flow again, each stage shown as it is run. Later steps show
  "out of date" by lineage until rebuilt.

## 4. Review list (when a step has item decisions)

Items with `key`, stable `num`, `label`, `why`, suggestion (★), `details`, `mark` / `mark_by`, AI mark (purple);
filters (to decide / yours / AI / all), the order box shared with QGIS, a position column; choices as buttons with
keys 1–9; "Agree with the AI"; the same list as a QGIS review layer (right-click decide, step bar, dock); decisions
from QGIS taken in on refresh; after approval → change register.

## 5. Jobs and AI requests: their life must always end visibly

**The overview follows the register too** (2026-12-10, operator: "F4a is all approved, but main panel shows the block
diagram not to be green"). An approved step is "needs redo" only when the register says one of its results is out
of date or was built after its approval (`controller.approval_stale`), the same rule as its own panel. An earlier step
approved again with the same results does not make it red. The order-of-approvals rule stays only for steps the
register does not know. `workflow.steps`, `workflow._register`.

**An approval made ahead replaces an older one.** It counts as soon as the AI agent's blocks are done, also when the
step still has an older (stale) approval. It used to wait for "no approval at all", which locked Approve.
(`step_panel.approve_check`.)

**The register decides the colour** (2026-12-10, operator: "the d step shows red and no active button. With the
status table methodology, this should not happen"). A block's own check (files, logs) may add detail, and may make a
block less done only together with the register. When the check says "redo" but the status register says every one
of the block's results is current (and the last run did not fail), the block is **amber**, not red. Its line says
"The block's check says: ... · The status register says its results are current: the AI agent is asked to look".
The panel asks the AI agent once per disagreement. The AI agent fixes the check or the engine, or reruns, and posts
its finding for Accept. A result the AI agent posted for Accept stays, with its Accept button, unless the register
says it is out of date. The dependency audit lists every such disagreement (S, WARN). `StepBlocks.refresh`,
`controller.block_current`, `StepBlocks._ask_disagreement`.

| Event | What the block / console shows |
|---|---|
| a job starts (run button) | block **blue "running"**, console follows the log, a `<log>.running` marker (pid, what, since) |
| the job ends OK | block turns **done** (green) or **"accept?"** (amber, when the AI ran it), console "done in N min", marker removed |
| the job fails | block **red "redo"** with the log's last lines; marker removed |
| the panel was closed / reopened during a job | the base re-attaches to the marker (live pid) or, if the pid is gone, reads the log's end and shows done / failed — **never stays blue** |
| an AI request is sent | request file (queued); the overview and the block show "waiting for the AI agent"; if no agent heartbeat (agent.alive) within 2 min: "AI agent not connected — do it yourself or start a session" |
| the agent picks it up / finishes | working → done (result, provisional marks) → the operator accepts |

A block's state is always worked out from files (outputs, markers, logs, requests), so a stale memory state cannot
survive a refresh.

## 6. Status, gating, approval, provisional (identical in every workflow)

Colours: grey not started, blue running, amber waiting for you, red redo, purple provisional, green fully yours.
A step opens for work when the step before is **green or purple** (an unfinished-by-design step, e.g. a field
survey, never blocks). Approve writes `approval.json` (followed / changed the recommendation, counts). Provisional
acceptance keeps AI marks purple until accepted. Late changes after approval go to the change register; the step's
outputs owed appear in the status register and on the bottom strip.

### 6b. The Approve button (2026-12-09)

Operator: "make Approve button stand out with brighter color for all panels. Make it active only if it can be
clicked on, OTW gray out. If possible to be clicked on with AI finishing up prior steps, then make it active."

Every panel's Approve button, in every workflow, is the shared widget (`common\cowork_ui\approve_widget.py`; block
panels: `panel_common.approve_button`). It has three looks and is re-checked every 1.5 s and again at the click:

| Look | When | A click |
|---|---|---|
| **Bright green**, white bold "✔ Approve …" | every block before Approve is done (green) and the step's own conditions hold | the usual confirmation, then `approval.json` |
| **Bright blue**, white bold | the only blocks left are the AI agent's: "AI may do it" ticked, "I do it" not, not waiting for the operator's acceptance | confirms, asks the AI agent for each block not yet asked, writes `approval_pending.json`; the approval is written (and counts) by itself when those blocks turn green, with `approved_on` and `finished_by_ai` |
| **Grey**, with the reason under it | anything else: a block waiting for the operator, a run going, settings changed since the run, already approved, reference mode, or approved and waiting for the AI agent | nothing |

Rules:
- The reason is always written under a grey button ("Not yet: block b is not done (green) - waiting for you.").
  Never a live button that refuses with a message box afterwards.
- The gate is one function per panel (`can() -> (ok, why)`; block panels `StepBlocks.approvable(upto)`); the
  click runs only when it allows it at that moment. Panels add their own conditions (D0: check run, no MISSING;
  results: a full run, not a test) to it, not to a message after the click.
- The button is not registered with the header's `lock()` (that would override its look); reference mode is part of
  the gate.
- Approve is never the AI agent's: the blue look lets the operator approve **ahead**; it does not let the AI agent
  approve. Until the AI agent has finished, the step is not approved and the next steps wait.
- Older single-window panels without blocks use the same widget with their own `can()`.
- **An approval holds only while the step's results are not newer** (2026-12-09, operator: "Redo should be only if
  the panel has been approved"; `controller.approval_stale`, `StepBlocks.approval_stale`). When a result of the step
  (not a viewer's copy) was built after `approval.json`, or is out of date, the step is not approved any more: its
  panel opens in **work** mode by itself (header: "NOT APPROVED ANY MORE … approve it again"; no "Redo this step"),
  the Approve block is red ("Approve again: <what changed>") and the button is live. Reference mode is only for a
  step whose approval still holds.
- **A disabled button is grey** (`panel_common.KButton`): it never keeps the colour of its job while it cannot be
  pressed, and gets it back when enabled.

### 6c. Attention: which button to press now (2026-12-09)

Operator: "make it more relevant by putting dark frame over the buttons that need attentions and use color changes
like red means must do now. I am not getting enough assistance from AI on what buttons are important." Agreed as
proposed. Every block panel (`StepBlocks`) marks **one** target and says it in the **Next line** under the block
count (a click opens that block); `common\cowork_ui\attention.py`.

| Level | The button | The Next line and the block's frame | When |
|---|---|---|---|
| **Must do now** | **red fill, white bold, thick black frame** (Approve keeps its bright green, with the black frame) | red | a block out of date or to redo (the register's out-of-date rows); the Approve that the next steps wait for; an approved step whose block changed (the target is **Redo this step**) |
| **Do this next** | thick black frame on its own colour | yellow line, black frame | the next button on the path in the first block that is not done |
| **The AI agent points** | thick black frame | **purple** line with the AI agent's reason, purple frame | the AI agent's pointer (`<workflow>.py --config … point <step> <block> "<button>" --why "…"`; `--clear`); it lasts until that block is done |
| (no mark) | as before | grey line: "Wait: … running", "Locked: … must be green first", "All blocks are done." | nothing for the operator to press |

How the panel picks the button (no per-panel code needed):
1. the AI agent's pointer for the step, if its block is not done;
2. else the first block that is not done: review → **Accept**; "AI may do it" only → **Ask the AI agent to do it**;
   Approve block → **Approve**; else the button the block declares (`next="<label>"` in the block dict), else the
   label quoted in the register's rebuild text for that block ("F3 a 'Find the gauges'"), else the block's first
   run button, then approve, then any button that is not looking or moving, then "Open the earlier panel";
3. the target block opens once by itself (the operator may close it).

Rules:
- **One red at most, one target per panel.** If everything is red, nothing is.
- Red means "later steps wait on this". The AI agent's advice is purple, never red: the operator always sees whose
  advice it is.
- The frame is a solid 3 px border (`relief solid`): on Windows Tk does not draw a button's highlight colour.
- The AI agent points at a button **when it answers a block or finishes a run** that leaves the operator a press
  (Accept, Approve, Write the selection…), with a one-line reason; it clears its pointer when the reason is gone.
- Older single-window panels without `StepBlocks` do not have it yet (their Approve has §6b).
- **A purple block** (done, with provisional decisions) is done: the step goes on and its decisions count as they
  are. It gets an optional second line in the Next box and a black frame on its button: with "AI may do it" ticked
  "Ask the AI agent to go through the N provisional decisions..." (a block button added for this), else
  "Mark all shown" (agree with the suggestions). In reference mode the line only explains (approved as it is).
- **"AI may do it" shows the click sequence** (2026-12-09, operator: "when I click on AI agent may do it. It should
  highlight the next button and the one after"; "the sequence of buttons should be part of the standard ... show
  what to click in sequence in the panel step"). A block with "AI may do it" ticked (not done, not Approve) shows,
  above its buttons: **With the AI agent: ① Ask the AI agent to do it → ② it works (blue) → ③ Accept / Send back**.
  The current step is highlighted (yellow, black frame), the ones before are ticked. The attention follows it:
  ① frames "Ask the AI agent to do it" (red when the block is to redo); during ② the Next line says what comes
  after; ③ frames "Accept". `StepBlocks._ai_sequence`.
- **A pointer frames only the button it names, and is never stale** (2026-12-10). `point` refuses a button the
  block does not show: the panel writes each drawn block's enabled buttons into `blocks_shown.json` (`buttons`), and
  'Accept' needs a result waiting. If the named button goes away in the panel, the Next line adds "The AI agent's
  pointer no longer applies", and the block's own target (red / black frame) shows instead; never nothing.
- **An answer waiting for Accept comes first in its block** (2026-12-10, operator: F4 d's Accept was under a long
  body, out of sight): in the review state the AI agent's answer, its verdict and Accept / Send back are drawn above
  the block's tools (builds, tables, charts); otherwise under them (`StepBlocks._footer`). **And again at the foot**
  when the block's tools hold an item list or an edit box (2026-12-21, operator on F6 a: "I cannot see one"; kit rows
  W8 / W12): the same Accept / Send back, same state, under the tools, so the press is where the operator ends the block.
- **Every step shows its sequence row** (2026-12-10 13:45, operator: "I like the sequence row. It should be standard way to advise the operator to step through therefore it should be in the panel standard"). One row, the step's presses in order: each build that has a run button (§3a; a build without one is not a press), then for a results step Open the report → The review → Accept → Approve <Block>. The current press is yellow with a black frame and its button is framed (red when the step is out of date); the Next line names it; done presses are ticked, a skipped review grey. A step only out of date because its review is stays in the results part (open the new report), never back at the builds. The sequence names the button it frames: if that button is not in the step, the Next line says so - no other button is framed instead. Shown when a step has two presses or more; it replaces the "With the AI agent" row there (one row, one target); both rows have one look (`panel_common.sequence_row`, colours `SEQ_COL`). Rows: F4 section 13.
- **A results step shows the results sequence** (2026-12-10, operator on F4 d: "report and AI opinion should be a button that pop up the report in a browser. Also in the previous standard, you had highlighted buttons that need to be clicked on and in sequence"; "table and chart should be part of the report, not the panel"). A step that declares `ways` shows **buttons only**: Open the report (English / ภาษาไทย), the viewer (Show in QGIS), the review's line (Open the review, Ask the AI agent to review / Skip the review, Earlier reviews). No results table or chart in the panel: they are in the report (S10 fails on a Treeview or plot canvas in the body). Above them one row, in place of the "With the AI agent" row: **Results: ① Open the report → ② The review → ③ Accept → ④ Approve**, the current one yellow with a black frame, the ones before ticked, a skipped review grey; the attention frames its button. The panel records the report and review opened from its buttons per report stamp (`review_asked.json`: `opened`, `review_opened`, `accepted`); the step is done only once its results are accepted for the current report, so a new report starts again at ①. An early pointer at Accept does not win over ① and ②. Block key `results_seq`; kit `report_review.sequence` / `sequence_row`.
- **A block's engine runs are builds (§3a), never bare run buttons** (2026-12-10, operator: "the buttons in step d
  seem nondescript"): each run shows what it makes, whether it is built / out of date, and its views.
- **Viewer paths are absolute** (`view_bridge._absolute`): a relative path in a QGIS / 3D request is resolved against
  the project root before the viewer sees it.

### 6a. The status, process and permission controller (2026-12-08)

Operator: "file time does not give the overall picture, but a table does with time and can be used to infer and
understand the overall status … implement it as the status, process, and permission controller."

- **One event table** in the central status register (`status.db`, table `event`): every build, failure,
  set-aside, acceptance, withdrawal and approval — when, by whom, and for a build **which version (event id) of
  each input it was built from** (lineage).
- **Status** comes from the table, not from file times: an artifact is *current* when its last event is a build
  and every input's latest build is the one it was built from; *out of date* when an input was built again since
  (or is itself not current); *set aside* when set aside and not built again; *not built / missing* when its file
  is not there. File times are kept only for existence and as the safety net: a file that changed with no event
  gets one, "seen by the register" (a run outside the panels), so the history stays complete.
- **Process:** the step's artifacts in order with their state, and the **next action** = the first one not current
  whose inputs are current.
- **Permission:** a build may run when its inputs are current; an Accept when what it needs is current (so built
  from each other's latest versions); Approve as before (every block green). Panels, engines and the AI agent ask
  the same function; the panel greys out and explains ("waits for: …").
- **Who writes events:** the base after every panel job (by the operator, with the job's name), the engines'
  set-aside / Accept, and the safety net. Workflows with their own decision chain (the DSM's `chain.py`) keep that
  verdict; the controller adds lineage around it.
- **Recorded, not inferred** (2026-12-09). Every build is recorded by what ran it:
  - **Panel jobs:** `BackgroundJob(track=cfg)` snapshots the input versions when the job **starts** and records each
    file the job wrote as built by the operator, from those versions.
  - **AI agent:** runs engines through `controller.py --config <cfg> run --by "AI agent" -- <script> <args>`, which
    does the same.
  - **Engines:** `status_db.record` writes into the event table too.

  Within one run, an artifact built from another one the run built first points to that new build. The safety net
  ("seen by the register") is for mistakes only, and the audit lists each one.
- **Every panel reads the register** (2026-12-09). `StepBlocks.register` reads it on a background thread, at most
  every 10 s, and the panel never waits after its first read. The city DSM panels were left out before because a
  cold read takes seconds.
- Code: `common\status\controller.py` (`status`, `process`, `may`, `record`, `history`, `begin` / `finish` / `run`; CLI `controller.py --config
  <cfg> status [step] | may run <artifact> | history <artifact>`).

## 6d. The Cowork Panel Table: the written table every Block and step is built from (2026-12-10)

Operator: "I want development to be based on a written table which I can also request to see ... as each block
is developed, it can be used to audit to make sure nothing gets forgotten to be included. The look and feel should
be a standard along with the table."

- **The table** is data: `common\cowork_ui\panel_table.json`. It holds:
  - the elements every Block (B1-B10) and every step (S1-S9) must have;
  - the button roles;
  - the interface rules (step, Approve and Block states: colour, active roles, framing, Next line);
  - the rules;
  - a change log.
  The AI agent designs and improves it as the work goes on.
- **The readable standard** is generated from it: `Cowork Panel Table.md` (this folder), with
  `common\checks\panel_table.py standard`. The look and feel that goes with it is `Cowork Look and Feel.md`,
  generated from the code. The two are the standard together.
- **The audit** of a workflow against it: `panel_table.py audit --config <cfg> [--block <Block>]`. It writes
  `docs\panel_table_<flood|dsm>.md`: every Block and step, yes / NO / n/a / ? / todo, and the gaps with what to
  do. Manual elements and n/a reasons: `panel_table.py record`.
- **When:**
  - Before building a Block or step: its rows, agreed with the operator.
  - After building it: the audit for that Block, with each NO fixed or planned.
  - At every change of the table: regenerate the standard (`--check` in the gate).
  - When the operator asks to see "the panel table" (the standard) or "the panel table audit".

## 3c. One picture per block (2026-12-14)
The map of a step panel follows the block the operator opened last (`Panel.active_block`, `StepBlocks.on_toggle`): each block
draws what it makes, coloured by class or by who decided, with a legend that names every colour and its count. A block whose file
is not built draws a one-line "need ..." hint, never an empty map. Selecting an item still zooms to it. Closing all blocks shows
the step's overview. Every step panel declares `draw(ax, P)` this way. **Since 2026-12-15** each block declares `picture` (ax, P) or `"n/a: why"`; the step's `draw` is the overview; audit S15.

**Since 2026-12-17 (operator, N7: "It should show related to steps that I clicked on to approve")**: the picture follows the *operator's* blocks. A block the operator opens, or presses Accept / Send back in, keeps the picture when the panel then opens another block by itself (the next block, the pointer's target); before the operator has opened or pressed anything, the block the panel opened last takes it. A block with nothing of its own yet draws the step's ground (a light hillshade) and the perimeter, with a purple note naming what will appear and the button that makes it (`StepBlocks.toggle(..., by)`, `on_worked`; KIT rows OP3-OP5, situation KIT-OP3).

## 6e. A clear path in every block (operator, 2026-12-14)
> "The steps should have a clear path of buttons for me, or the AI should do it. If there is nothing for me to do, the AI should
> run the step, turn green and move on."

1. **A block never shows a button the register refuses.** `builds_frame` reads `controller.may("run")` for each build: when it is
   refused the run buttons are disabled and the line says "Blocked by another step: <artifact> (step X). Nothing to do in this
   block." (an input of another step is not current) or "Waits for an earlier block: <why>" (an input of this step). No "Not yet" after the press.
2. **Audit S13**: a block whose build is refused because of ANOTHER step's input is a gap (NO): the block would need a person to fix
   something outside it. Fix by accepting that input as it is (rule 3) or by fixing that step. A refusal by an earlier block of the
   same step is allowed.
3. **Accepted inputs** (`status_db.ACCEPTED`, `{(artifact, input): reason}`; `relations()["accepted"]`): the artifact is built on the
   input AS IT IS. The input must exist; its own out-of-date state from an earlier step does not turn the artifact red; if the input
   is built again the artifact is out of date (lineage still counts). Every accepted input carries its reason and is listed by the
   dependency audit (INFO). Never used to hide a real change.
4. **AI-built blocks run themselves** when they only follow decisions (an autopilot per workflow, e.g. `n1_autopilot.py`): it polls
   the register, runs the owed AI-built block when the controller allows it and the operator has not ticked "I do it", one build at a
   time, through `controller.py run --by "AI agent (autopilot)"`, and stops when the panel closes (`panel.alive`). It never runs a
   block that renumbers items (it needs a remap), never decides for the operator, never Accepts, never Approves. The operator only
   sees amber "Accept".
5. **"AI may do it" needs a watcher**: a request does nothing unless the AI agent's watcher is armed; the panel says "waits for the
   AI agent and none is connected" and the AI agent arms the watcher at session start.

## 6f. AI decides by class, the operator overrules (operator, 2026-12-14)
A decision step (buildings, anomalies, breaks) is built as: (1) a class rule table written in the rows document before the code;
(2) the engine decides every item by class with a stored rule and reason and `by` (AI agent / operator / earlier mark);
(3) precedence: operator mark > earlier mark > the AI agent's class rule > the source type; (4) counts per class and who decided are
shown in the panel line and the legend; (5) an operator mark file the engine reads (never written by the AI); (6) a first run that
flags far too many items is a rule error, tuned the same day and the tuning logged (N6: 10,253 "spikes" became 275).

## 6g. One source for button states: the record, through the table (policy, operator 2026-12-15)

> "The panel and the table row of the block should be connected. And as each action is taken, the row record changes,
> which can be used to set button status. All rows and block panels should work in this same way." ... "I want to make
> it a policy or standard to be checked when building a block panel so it does not happen again."

Met at D1 f (2026-12-15): the block's record said "to accept" but the window had been opened as "reference" and
greyed every work button. On the DSM and N panels the footer code, not the table, switched the buttons.

1. **Every action writes the record**, and nothing else:
   - a build or rebuild: the register;
   - the AI agent's result, Accept, Send back, Mark done, a mark, a request, Approve: `blocks.json` / `approval.json`.
2. **One function sets every button**: the rules engine's activation (R-A1-R-A10). It reads the records and the
   Panel Table and gives each button its state and its reason (on hover). No other code enables or disables a
   button:
   - not a test of the block's own;
   - not a lock list;
   - not the window's mode. Work / reference / "approved, waiting for you" are states in the table, worked out from
     the records.
   - The only exceptions are the Approve box (R-A8, by `approve_states`) and a viewer with nothing to show yet
     (R-A10). Both are rows of the table.
3. **A new behaviour is a table row first** (roles, `step_states` "active", `decide`), agreed with the operator,
   then a situation test, then code. It is never a special case in a panel.
4. **The AI agent's pointer** names only a button that the record makes active (`point` checks the table's answer).
5. **Checked by the audit** (`panel_table.py audit`), and part of "panel ready" (§7 item 00):
   - **B15**: the Block's panel uses the table's activation (NO when another path switches its buttons);
   - **S14**: the buttons the step last drew active equal the table's answer for its recorded state.

## 7. Acceptance checklist — "panel ready" (all must pass before telling the operator)

Not the developer's judgement: each item is a check with a result, reported to the operator in plain words.

00. **Built from this standard** (2026-12-10, forced): the Block's rows name the standard sections applied (B12);
   every button's state comes from the record through the table (B15, S14, §6g, 2026-12-15);
   no bare run button (S11, §3a); the step looked at on screen against the "screen" sections and recorded (S12,
   `panel_table.py screen`). Each section of this standard is mapped to its check, by code or on screen, in the
   panel table (`standard_sections`). **Since 2026-12-15 the audit checks the mapping itself** (A-std): a section of this standard with no check is a FAIL, an operator requirement with no check a WARN.

0. **The panel table audit** (§6d): `panel_table.py audit --config <cfg> --block <Block>` shows no NO for the
   Block, or each NO is planned (date and where) in the findings. Then the **situation test**
   (`panel_states_check.py`, to be built): every row of the interface rules
   table played on every Block panel, off-screen on a copy of the Block's folder; what the panel shows must match
   the table. Until it exists, play the rows that the change touches by hand, in a visible window large enough to
   draw every step (a hidden or too small window draws nothing).

1. **Static check** (`check_capabilities.py`, over **every** workflow folder): every block has `views` or `n/a: why`
   (or `builds`, each build declaring `qgis` and `d3`);
   Approve last and operator-only, drawn by the shared Approve widget (§6b); the panel uses the shared base (no hand-written viewer buttons); review lists
   use the shared list; the bottom strip present.
2. **Viewer table** regenerated (`viewer_features.py --check`): every declared layer styled, counterparts stated.
3. **Status register:** every artifact of the step in the catalog; audit passes.
4. **Live, on screen:** open the panel in work mode; for each block with views press Show in QGIS (request shows,
   layers styled) and Show in 3D (the page flies there); for each build: greyed out before it is built, then its
   view shows it on top of the earlier builds; run one short job → blue → done; send one AI request →
   picked up (or "not connected" shown); close and reopen during a job → state correct.
5. **Coverage table** row(s) updated for the step's column; HANDOVER entry.
6. **Attention (§6c):** with the panel open, the Next line names a button and that button has the frame; after
   pressing it, the target moves on.
7. **One state (§5, §6d):** no step is red while the register says current (audit S); the overview's Block colour
   equals the panel's.
8. **Every approval path** works: fresh; stale (results built after it); approved ahead; approved ahead while an
   older approval exists (it counts when the AI agent's steps are done; 2026-12-10).
9. **A result posted by the AI agent** shows with its Accept, also when the step's own check disagrees.
10. **Pointers** only at buttons the step shows (`point` refuses the rest).
11. **Model runs:** a run step shows the run's statistics and results when it finishes (§5 job life); a rerun is
    started only when an input really changed (geometry, terrain, storm, lines).
12. **No open program runs older code (2026-12-22, code sync):** every panel, overview, QGIS viewer, page helper
    and watchdog registers the project files it loaded (`common\code_sync.py`); after a kit change the status
    script lists "Reopen these before trusting them". QGIS reloads its listener in place (`qgis_listener_boot.py`);
    a panel shows an orange "older code" line with Reopen; the helper and the watchdogs restart themselves. No hand
    kept version number decides it (rows `docs\block_rows\KIT_code_sync_rows.md`).

## 7a. The periodic dependency audit (2026-12-09)

Gates and the register only work if the relationship table (catalog: inputs, step, block) and the event table
(lineage) are complete. A read-only audit checks them; the site's `CLAUDE.md` defines when it runs and how the
operator is told. Run it by event, not by the clock:
- at session start;
- after any change to block definitions, the catalog or the status code;
- after every third block run in a session;
- before an approval.

The audit's five checks:

| Code | Checks | FAIL / WARN when |
|---|---|---|
| C | the catalog | an input is missing, there is a loop, or an input comes from a later step (FAIL); an input comes from a later block of the same step, or an artifact names no block (WARN) |
| B | blocks | a block that makes something has no catalog artifact: its status is only its own file check, and nothing after it turns red when it changes |
| L | lineage | an artifact has no build event (FAIL); its builds were only "seen by the register" and never recorded by the code that made them |
| S | status | a block is green while the register says missing (FAIL); a step owes an action |
| P | panels | (INFO) whether the workflow's panels read the register for block state |

It reports only what is new or resolved since the last run. Code: `common\checks\audit_dependencies.py`.

## 8. Where it lives in code

Shared base: `common\cowork_ui\` (`StepBlocks`, `step_panel`, viewer bridge / listener, review lists, jobs,
status register). A workflow supplies only: its step definitions (blocks with checks, bodies, `views`), its
engines, its catalog entries. Reference implementation: Thung Song (DSM and flood).

## Change log

| Date | Change |
|---|---|
| 2026-12-16 | §3a the layer order is the build order (kit `view_bridge.stack`, check in `viewer_features.py`). |
| 2026-12-16 | §3a two layer orders (by build; by feature then creation agent), each feature drawn once (covers / overlay / split), listener v53, check LO17. |
| 2026-12-17 | §3c the picture stays on the block the operator works in (OP3-OP5), found in N7. |
| 2026-12-15 | §3c audited (S15: each block's `picture`); §7 item 00: the audit checks that every section has a check (A-std). Operator: "this tells me why i keep seeing standards being dropped". |
| 2026-12-14 | §3c one picture per block; §6e a clear path in every block (blocker line, S13, accepted inputs, autopilot, watcher); §6f the AI decides by class; the surface chain is `Cowork Surface Chain Standard.md`. From N1 i/k, N5, N6. |
| 2026-12-07 | First version (block `views`, job / AI-request life, acceptance checklist). |
| 2026-12-22 | §7 item 12: code sync (no open program on older code; QGIS reloads in place). |
| 2026-12-08 | §3b sources step and source rows (flood F0); Rerun from here / Undo the rerun in the base; a block's bar is made less done by the controller (set aside = not started, out of date = redo). |
| 2026-12-08 | §6a the status, process and permission controller: an event table with lineage decides status, the next action and what may run / be accepted; file times only for existence and the safety net. First users: flood F1 (block a's builds, F1 e's Accept). |
| 2026-12-09 | §2 `makes` (each file-making block has its catalog artifact, or says why not), strict order inside a step, the workflow interface (`block_defs`, `OPTIONAL` / `LINK_STEPS` / `BACK_LINKS`; no project ids in the kit); §6a builds recorded with the input versions at their start (panel jobs, `controller.py run`, engines), every panel reads the register in the background. From the first dependency audit. |
| 2026-12-09 | §7a the periodic dependency audit (catalog, blocks, lineage, status, panels), run by event; only what changed is reported. |
| 2026-12-09 | §6b the Approve button: bright green when it can be pressed, bright blue when the blocks left are the AI agent's (approve ahead; counts when it has finished), grey with the reason otherwise; one gate per panel, re-checked at the click. All panels (flood F0-F7, DSM D0-D9, the earlier flood panels). |
| 2026-12-08 | §3a builds: a view row per build, greyed out until built, views accumulating on the inputs, state from the status register; one build at a time; a redo sets earlier outputs aside. Base: `viewer_actions.builds_frame`, `StepBlocks` key `builds` / `builds_base`. First user: flood F1 a. |

- 2026-12-08: §6a — "Rerun from here" / "Undo the rerun" are never locked by an earlier step's gate (they only set this
  step's own results aside); reference mode locks them. A block's results show in the picture and its build views only
  when its bar is green.

- 2026-12-08: a button that writes a report says where the report is (console + a message) and opens it for the
  operator to read and close (Thai first when both languages are written); `Panel.run(..., report=...)`.

- 2026-12-09: §6c Attention - the Next line and one marked button per panel (red = must do now, black frame = do
  this next, purple = the AI agent points; `attention.py`, `StepBlocks._attend`, workflow CLI `point`).
- 2026-12-09: an approval older than the step's own results no longer holds (work mode, red Approve, no Redo);
  disabled buttons are grey (§6b).
- 2026-12-09: "AI may do it" shows the click sequence (§6c).
- 2026-12-10:
  - The register decides the colour; a result posted for Accept stays; the overview reads the same state (§5).
  - An approval made ahead replaces an older one (§5).
  - Pointers only at buttons shown (§6c).
  - The table method: §7 item 0 and items 7-11 from today's errors.
  - §6d: the Cowork Panel Table (`panel_table.json`, the generated `Cowork Panel Table.md`, the audit
    `panel_table.py`) replaces the draft rules table.
  - §6c: the results sequence (① report → ② review → ③ Accept → ④ Approve) and buttons only in a results step; tables and charts in the report (T6 / T7 rewritten).

  - §6c: every step shows its sequence row (builds with a run button, then the results presses); the sequence frames only its own button; colours SEQ_COL / BUILD_COL / BUILD_BOX / LINE_COL in the look and feel.
- 2026-12-15: §6g one source for button states (the record, through the table); audit B15 and S14; §7 item 00.
- 2026-12-18: §6g in practice (kit rows W10, W11): a stale-approval note clears once the register says the approval holds again; the drawn-buttons record (`blocks_shown.json`) keeps a folded block's old labels only for the same block states and mode (else audit S14 reads a false gap).
- 2026-12-22: §3d A QGIS package per step (`<step id>.gpkg` + `.qgz`), rows KIT_step_package_rows.md.
