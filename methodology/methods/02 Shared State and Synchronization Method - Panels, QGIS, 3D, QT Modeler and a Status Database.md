# Shared State and Synchronization Method — keeping Panels, QGIS, a 3D Viewer, QT Modeler and a Model in agreement through files and a status database

**For AI agents.** The mechanism behind a cowork process (document 01): which files hold the shared state, how a
decision, a build, a late change, a viewer request and an AI request move through them, the rules that keep every
view consistent, and the order to build it in so nothing has to be rewritten. Written 2026-12-06 from the Thung
Song DSM workflow, where this was reached in increments — this document gives the final design up front.

---

## 1. The core idea

Every fact lives in **one file**. Every view — the step panels, QGIS, the 3D viewer, QT Modeler clips, the
hydraulic model's inputs — is **made from those files** and writes back **only to those files**. Status ("is this
current?", "what is owed?") is **worked out from the files every time**, never trusted from a program's memory.
A small SQLite database (the **status register**) lists every artifact the workflow makes, what it is built from,
who uses it and whether it is current, and records every build.

## 2. The state files (what you get)

All per site, in the step's folder `sites\<site>\Dn_<name>\` or the site folder:

| File | Written by | Holds | Read by |
|---|---|---|---|
| `Dn\approval.json` | the panel's Approve (operator only) | `approved_by`, `date`, `result`, `followed_recommendation`, `changed_from_recommendation`, counts (`doubtful`, `marked`), `provisional_before` | overview, the next step's gate, status register |
| `Dn\blocks.json` | panel, AI agent | per block: `state` (done/todo/redo), `by` (operator/agent), `date`, ticks `me`/`ai`, `result`, `verdict` (provisional), `accepted`, `history`; `items`: one per decision — `key`, `num` (stable id shown to the operator), `label`, `x`, `y`, `mark`, `mark_by`, `ai_mark`, `ai_note`, `rule_mark` | panel, review list, chain, viewers |
| `Dn\blocks_shown.json` | panel | the block states as last shown | overview's block letters |
| `Dn\marks.json`, `ai_marks.json` | panel, AI agent | the step's review-list marks: the operator's, and the AI agent's provisional ones (`mark`, `why`, `date`) | panel, downstream steps |
| `Dn\review*.gpkg` (+ `.json` spec) | the review-list sync | the step's items as a GIS layer `review`: `key`, `num`, `label`, `why`, `sugg`, `sugg_txt`, `details`, order fields, `decision`, `panel_mark`, `note`, `by`, `when`; spec: `choices`, `order`, `title_short` | QGIS (right-click decide), panel (takes decisions in) |
| `Dn\chain.json` | the builder (`stamp`) | `output` (path, size/time, checksum), `input` (producing step's output checksum), `decisions` (one content checksum per decision part) | chain status |
| `changes\register.json` | change register | every change after approval: `id`, `made_in`, `belongs_to`, `item`, `kind`, `before`, `after`, `effect`, `state` (waiting/built/no effect), geometry | Changes window, rebuild, chain |
| `status.db` (SQLite, WAL) | status register | `artifact` (id, title, step, block, path, inputs, users, action, built, state, why, owed), `build` (artifact, at, by, note, input times), `check` (each status run) | overview "Owed actions", handover table |
| `palette.json` (shared code) | by hand | every colour (see document 05) | QGIS listener, 3D viewer, builders |
| `view_requests\*.json` | viewer bridge | `viewer`, `action`, `layers` (`id`, `name`, `path`, `kind`, `style`, `visible`), `status` queued→shown/failed | QGIS listener |
| `view_requests\qgis_listener.alive` | QGIS listener (every 1.5 s) | `pid vN hHASH` (the open QGIS, its listener version and the fingerprint of the listener code it runs) | bridge |
| `%LOCALAPPDATA%\cowork\running\<pid>.json` | every long-running program that loads kit code, at start (`common\code_sync.py`) | kind (panel, overview, qgis, helper, watchdog), script, arguments, start time, the project files it loaded with size and time | status script ("Reopen these"), audit S18, the program itself (older-code line, reload, restart) |
| `agent\requests\*.json`, `agent.alive`, `activity.jsonl` | panel, AI agent | requests (queued→working→done/failed/revoked), heartbeat, what the agent ran | agent's watcher, panel console, overview |
| 3D: `clouds.json`, `goto.json`, `channels.json`, `changes.json` | 3D viewer tools | 3D copies (`built`: source time per layer), the spot to fly to, vectors with status, late changes | 3D page (re-reads every few seconds) |

## 3. The five flows

### 3.1 A decision (in the panel, or in QGIS by right-click)
1. Panel: the item in `blocks.json` / `marks.json` gets `mark`, `mark_by`. QGIS: the right-click writes
   `decision`, `by`, `when` into the step's `review*.gpkg` (also from **any** feature of ours that is a list item).
2. The panel's next refresh **syncs**: decisions made in QGIS are taken into the panel's marks. If both sides
   changed since the last sync, the panel's mark stays and the conflict is listed.
3. If the step is already approved, the change register records the change (from the panel and from QGIS).
4. The chain sees the decision part's checksum differ → the step's output is out of date → the rebuild square
   shows it and the status register lists the outputs as owed.

### 3.2 A build
1. The builder writes its output, then stamps the chain (output, input, decision checksums) and records the build
   in the status register (`record(artifact, by, note)`).
2. Safety net: a file whose time changed without a builder record is recorded by the register itself on its next
   check ("seen by the register").
3. Copies follow (3D copies, status layers for QGIS, review lists); each records its own build; a copy older than
   its source is owed.

### 3.3 A late change (after approval)
1. The change register lists it (waiting). A change that has **no effect** on the output (e.g. drawing a bridge on a
   crossing already decided as a bridge) is marked "no effect" and the chain ignores it (the chain counts the
   *effective* content).
2. "Rebuild and return": snapshot every step's items; run the builders in **data order**; then report which items
   are new or changed near where the output moved (those come back for a look; other approvals are kept); mark the
   changes built.
3. The status register keeps listing what is still owed downstream (re-register in the model, rerun the test…)
   until it is done.

### 3.4 A viewer request
1. A panel calls the bridge with layers, each with a **named style**; the request is a file in the queue.
2. The QGIS listener (started with QGIS; environment gives the queue, palette and Python paths) adds the layers
   styled from the palette, grouped by step, zooms, marks the request shown. A changed listener version tells the
   operator to close QGIS once.
3. 3D: the tool writes `goto.json` (spot, the item's turned box, the step's preset); the page flies there. QT
   Modeler: a point clip (80 m) or a DSM + points clip (300 m) is cut and opened.

### 3.5 An AI agent request
1. The panel writes a request file; the agent's watcher picks it up, marks it working, runs, logs; the panel's
   console follows it.
2. The agent's marks are provisional until accepted.

## 4. Rules that must always hold

1. **One source per fact.** Every view is made from it.
2. **Status is worked out from files**, every time.
3. **Every builder records its build.**
4. **Every file in a step folder is an artifact or explicitly excluded with a reason.**
5. **Every layer sent to a viewer has a named style; every colour comes from the palette;** a colour has one meaning.
6. **The chain counts what changes the output, not the file.** (Example: a dead-end list flipped between rebuilds
   while the DSM did not change — count only the dead ends that are burned into the DSM.)
7. **Every data link is in the register,** including links that are not decisions. (Example: the channel beds used
   a canopy count that was not in the chain; only the register showed the dependency.)
8. **A step is tested without later steps' data.**
9. **Evaluate status in dependency order,** not list order (an input listed after its user was silently ignored).
10. **Never start, drive or close an external app while it computes.**
11. **An improvement to one panel is a requirement for all panels where it applies.**
12. **The register decides the colour** (2026-12-10). A step whose own check says "redo" while the register says
    current is amber, and the AI agent is asked to find which is right. Never red against the register.
13. **The overview reads the same state as the panels.** A Block needs a redo only when one of its results is out of
    date or was built after its approval, not because an earlier Block was approved again with the same results.
14. **Approvals:**
    - An approval goes stale when a result of the Block is built after it.
    - An approval made ahead, waiting for the AI agent's steps, replaces an older one, and counts when those steps
      are done.
    - Redo is offered only for an approved Block.
15. **Every run is recorded** by the controller (`controller.py run --by ... -- <engine>`), so the event table knows
    what it started from. A dependency audit (relationship, lineage, status, panels) runs at session start, after
    every mechanism change and before approvals; it reports only what is new.
17. **No program runs older code than the files without saying so (code sync, 2026-12-22).** Every program loads its
    code once at start and keeps it while it runs, so a kit change does not reach an open panel, overview, QGIS,
    page helper or watchdog. Each registers the files it loaded; a changed file is seen within seconds; QGIS
    reloads its listener in place, a panel shows "older code" with Reopen, a program with no window restarts
    itself, and the status script lists the rest. A hand-kept version number is never the test (it was skipped
    once and nothing noticed). An engine run keeps the code it started with.
16. **Before rerunning a model,** check whether its inputs actually changed. Example: a model's reference lines were
    rewritten byte-for-byte identical, so the run still held; only the check that labels its results was run again.

## 5. The status register in detail

- **Catalog** (code): one entry per artifact — `id`, `title`, `step`, `block`, `step folder`, `path` (a file, a
  folder = newest file, `glob:` pattern, or `potree:<layer>` for a 3D copy), `inputs` (artifact ids), `users`,
  `how to rebuild`. Plus `EXCLUDE` patterns with reasons for files that are not artifacts (state/decision JSON,
  kept copies, the operator's own drawn layers).
- **Status per artifact:** *current*; *out of date* (an input newer by more than 60 s, the chain says so, a 3D copy
  built from an older source, or an input itself not current); *not built* (no file, step not approved);
  *missing* (no file, step approved). **Owed** = out of date or missing while the step is under way or approved.
- **Order:** evaluate in topological order of the inputs; report in catalog order.
- **Database:** `artifact` (last status), `build` (every build with input times), `check` (each run). SQLite with
  WAL, short timeouts; a builder's `record()` never raises.
- **Surfaces:** the overview's "Owed actions (N)" button (orange when N > 0; window lists owed first); a generated
  handover table (`artifacts.md`).
- **Audit it** with a test that feeds made-up file times: make each artifact newer / delete it / flag its chain step
  → exactly the expected artifacts out of date, missing or owed (Thung Song: 335 checks).

## 6. How to build a new step (order)

The panel itself follows the Cowork Panel Standard (`methodology\standard\Cowork Panel Standard.md`, the only copy): blocks declare their viewers (`views`), the base draws
the buttons, and the acceptance checklist must pass.

1. Catalog entries (artifacts, inputs, users, rebuild).
2. Chain parts (decision files counted by content).
3. Items and the review list (decisions, suggestions, order).
4. Viewer layers with named styles; 3D / QT Modeler counterparts or "n/a: why".
5. The panel (blocks; AI-recommended blocks where the AI should lead).
6. Checks (panel coverage, viewer table, register audit): no gaps.
7. The engine, recording its builds.
8. Documents (step design, regenerated tables, handover).

## 7. Build order for a new project

| Day | Build | Why first |
|---|---|---|
| 1 | palette; status register + catalog; viewer bridge + listener with named styles; review lists | every panel and viewer depends on them |
| 2 | the shared panel (blocks, console, AI requests, provisional, owed actions) | all steps look and behave the same |
| 3 | one step end to end | proves the pattern |
| then | the other steps, each through §6 | |

At Thung Song the order was the reverse (engines and panels first, viewer buttons per panel, colours per viewer,
status per file) and each shared piece forced a pass through every panel.

## 8. Limits to be aware of

- A file rewritten without changing its time is only caught through the chain's content checksums.
- Edits made inside the modelling application (e.g. terrain modifications in RAS Mapper) are not read back unless
  a reader for them is built; keep one source for the ground.
- Pictures drawn inside panels (matplotlib) need the palette too.
- Code sync sees only the programs that register: a window opened before its kind was registered, or a new kind of
  long-running program added without its registration, is invisible to it (rule R-C5).

## 9. Reference implementation (Thung Song, 2026)

`E:\HECRAS projects\thung_song\`: `common\cowork_ui\` (engine, overview, panels, palette), `dsm\tools\review_layer.py`
(review lists), `chain.py`, `change_register.py`, `status_db.py` (+ `test_status_db.py`), `view_bridge.py`,
`qgis_listener.py`, `potree_view.py` + `potree_view\index.html`, `rerun_chain.py`, `rebuild_return.py`,
`check_capabilities.py`, `viewer_features.py`.

## 10. The state function and the interface rules table (2026-12-10)

The status register (section 5) is the shared state. On top of it:
- **The state function** gives one state per step and per Block, with its reason. Everything reads it: the panel,
  the overview, the audit, the AI agent's `point` command.
- **The interface rules table** (Cowork Panel Standard §6d) maps that state to what the panel shows: colour, label,
  active button roles, the framed button, the Next line.

See document 01, section 11, for the full method and the development order (table, then test, then code).

## A project and its workflows (2026-12-18, the kit split from the study)

The kit (`common\`) names no project, no workflow, no step id and no site file. A project says what it holds in two
files at its root, beside `common\`:

- **`cowork_project.json`**: its workflows. Each has a key, its code folder, its workflow module (it calls
  `cowork_ui.workflow.use(...)`), its catalog module (`catalog(cfg)` and the declarations the status register reads:
  `HOOKED`, `EXCLUDE`, `OPTIONAL`, `LINK_STEPS`, `BACK_LINKS`, `ACCEPTED`, `CHAIN_ARTIFACTS`, `NOT_TRACKED`; a rebuild
  chain's `chain_links / chain_base / chain_parts / chain_part_hash`; QGIS review layers `review_layers`), the config
  keys that recognise its site file (`detect_keys`), the site file name, where its site files are (`configs`), the
  Blocks that may write into a model (`model_writers`, `model_key`), and its variants (a second step list on the same
  site, chosen by `COWORK_WORKFLOW`). At the top: the workflows whose buttons come from the rules table
  (`activation`), and per viewer the module with the project's tables (`viewers.potree`: the 3D layers).
- **`cowork_panel_table.json`**: the project's rows of the Panel Table: which code files make each Block
  (`rows_code`, audit B14), the exceptions agreed with the operator, the older bare run buttons still allowed. The
  rules engine reads the kit's table with these over it (`rules_engine.table()`); the standard document is written
  from the kit's alone.

The kit finds a config's workflow with `cowork_paths.workflow(cfg)` / `workflow_key(cfg)` / `load_workflow(cfg)` /
`catalog_module(cfg)` / `site_file(cfg)`. The check `common\checks\kit_purity.py` (in the Panel Table audit) fails
when a project id appears in a kit string. The smallest complete workflow on the kit is the standard repository's
`example\` (two Blocks).
