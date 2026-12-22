---
name: cowork-step-builder
description: Build or change a step of a cowork workflow (operator + AI agent + step panels) in the right order, and run the quality gate after any change to a panel, a viewer, the status register or a model step. Use when adding a new step or block, adding a feature to panels, changing what a step builds or decides, or after finishing any such change (coverage tables, checks, handover).
---

## In plain words

**What it does.** Two things. (1) **Adds a new step** to a cowork workflow in the order that avoids rewriting
later: first the records (what the step makes, what it depends on, what the operator decides, how it is shown),
then the panel, then the actual processing. (2) **The quality gate** after any change: checks that the change
reaches every panel and viewer where it belongs, that the status register knows every file, and that the documents
are up to date — then reports the coverage.

**When it is used.** Building a new step (e.g. a flood step F1…F7), adding a block, adding a panel feature
(a button, a right-click action, a colour), or finishing any change to these.

**What you get.** A step that behaves like every other step (same colours, buttons, viewers, AI requests,
approvals, late changes, owed actions) and a short coverage report: "done in D1–D9; n/a in D0 (why); missing in
F3 (planned …)".

**What it never does.** Write the engine first; copy a feature into one panel only; approve for the operator;
decide a colour or which button is active in panel code (that is read from the tables).

**Words.** With the operator, a **Block** is F0, F1 ... / D0 ... (the main diagram) and a **step** is a, b, c ...
inside a Block's panel. The code still says it the other way round ("steps" F0..., "blocks" a, b...).

---

## 0. The table method (2026-12-10; method `E:\HECRAS projects\thung_song\methodology\methods\01`, section 11)

Panels are the interface of four tables:
- relationship: the catalog of artifacts, inputs and users;
- events: lineage;
- state: one function;
- interface rules: Cowork Panel Standard §6d.

Every behaviour starts as a table row agreed with the operator, then becomes a situation-test row, then code that
reads the tables. Before any panel code, write down for the change:
1. **Relationship rows:** each result with its Block, step, inputs, users and rebuild (the catalog).
2. **State rows:** any new state a step can be in (e.g. "short test passed"), and the reason it shows.
3. **Interface rows:** for each state, the active button roles, the framed button and the Next line. Every button
   gets exactly one role from §6d (run, look, ask-ai, stop-ai, accept, send-back, mark-done, reopen, rerun,
   earlier, approve, redo-block).
4. **Show the operator the rows** (plain words, a table) and get the OK. Only then code.
5. **Keep the rows with the code (operator, 2026-12-12: "you are making changes to the table rows also. Correct? I should
   not have to ask. It should be in the skill or rules").** Every later change to a Block's behaviour - a new button, a rule,
   a limit, a class, an order - is first a row in the Block's rows document (`docs\block_rows\`), in the same turn and
   before the code; afterwards the rows say what was built and what differs. The audit's **B14 Rows current** flags a rows
   document older than the Block's code (`panel_table.json` `rows_code` lists the code files per Block; add them for a new
   Block). Also log the change in `FINDINGS.md` and, for a layout or colour instruction, in `operator_style.md`.

6. **Buttons from the record, through the table: policy (operator, 2026-12-15: "the panel and the table row of the
   block should be connected ... all rows and block panels should work in this same way"; "make it a policy or
   standard to be checked when building a block panel").** At D1 f the block's record said "to accept", but the
   window had been opened as "reference" and the footer code greyed the Accept. So, for every block panel (Panel
   Standard §6g):
   - **Every action writes the record:** blocks.json, the register, approval.json.
   - **Only the rules engine's activation sets a button** (R-A1-R-A10, from the record and the table). Never a test in
     the block's footer, a lock list or the window's mode: work / reference / "approved, waiting for you" are table
     states.
   - **A new behaviour is a row** of `step_states` / `roles` / `decide` first, never a special case in the panel.
   - **Point only at a button the record makes active.**
   - **Checked by the audit:** **B15** (the workflow uses the table's activation; `rules_engine.ACTIVATION_WORKFLOWS`)
     and **S14** (the buttons drawn active = the table's answer for the recorded state; a "to accept" step with no
     active Accept is a gap). Both must be yes before a panel is called ready; the DSM / network-first workflows are
     NO until their switch (a dry run first, as for the flood on 2026-12-10).

**The Cowork Panel Table** is where these rows live:
- the data is `common\cowork_ui\panel_table.json`;
- the readable standard is `E:\HECRAS projects\thung_song\methodology\standard\Cowork Panel Table.md`, generated by
  `common\checks\panel_table.py standard`;
- with `Cowork Look and Feel.md` it is the panel standard.

**Building or changing a panel starts from the panel standard: routine and forced** (operator, 2026-12-10: "when
building each panel, it should refer to the panel standard. It should be routine and forced"). F4 d was built from its
rows without the standard (bare run buttons, Accept out of sight, the review in English only) and every check passed.
So, for every Block or step added or changed:
1. **Before any code:** read `Cowork Panel Standard.md` and write, in the Block's rows document
   (`docs\block_rows\`), a section **"Standard sections applied"**: each section the change touches and how it is
   met. The audit's B12 is a gap without it.
2. **Build with the kit's standard parts only:** engine runs as builds (§3a; a bare run button is the audit's S11
   gap), the shared Approve, review lists, viewers declared, the review box for a results report.
3. **The audit** (`panel_table.py audit --block <Block>`): no NO. Each section of the standard is mapped to its check
   in the table (`standard_sections`): by code, or "screen".
4. **On screen:** open the panel, take a screenshot of each changed step, check it against the "screen" sections
   (the button to press is the obvious one and framed; labels say what they do; nothing cut off; Thai where the
   report has Thai), and record it: `panel_table.py screen --config <cfg> "<Block> <step>" [--ok] --note "..."` (S12).
5. Only then tell the operator the step is ready.
A rule of the standard with no check yet is listed as such; when a miss shows one, the check is added (the table's
`changes`), not only the text.

At every Block or step added or changed:
1. Read the table's elements (B1-B15 for a Block, S1-S14 for a step).
2. Build each one.
3. Run `panel_table.py audit --config <cfg> --block <Block>`. Fix each NO, or record the plan (findings), or an
   n/a with its reason (`panel_table.py record`).
4. When the work shows something the table does not ask for yet, add it to the JSON first (a new element, role
   or state), log it in `changes` and regenerate the standard.
5. The operator may ask to see "the panel table" (the standard) or "the panel table audit"
   (`docs\panel_table_<workflow>.md`): send the file.

Never put a private rule in a step's check, an approval or the overview: a step's own check may add a detail line,
never a colour against the register.

## 0b. Look and feel, and the AI leads (read before any panel work; added 2026-12-12)

1. **Read `operator_style.md` (this folder) first.** It is the register of what the operator has told you to use. When he
   tells you a layout, colour or order, write it there the same turn and point to it from the project's handover.
2. **Colours and buttons come from the standard, never from the panel:** `E:\HECRAS projects\thung_song\methodology\standard\Cowork Look and Feel.md`
   (button colour = job, block colour = state, one meaning per colour) and `common\cowork_ui\palette.json`. Use
   `kbutton(kind)`; a new job gets a new `BTN` entry and a line in the standard, not a one-off colour.
3. **The AI leads by pointing at the next press.** Every block declares `seq` (a short verb phrase) on each build, so the
   step shows its sequence row (current press yellow with a black frame, earlier ones ticked) and the Next line names the
   button. A block with "AI may do it" shows ① ask -> ② works -> ③ Accept. After every answer or run that leaves the
   operator a press, point at that button with a one-line reason (`flood_workflow.py point ...` / `point --clear`);
   one target per panel, at most one red. Standard §6c.
4. **Viewers match:** every layer of a block's QGIS scene has a 3D counterpart with the same colours and item row, or a
   written "n/a: why"; never "n/a" for a layer the operator has approved in QGIS.
5. **Check on screen, not by code only:** after a panel change take a window-only screenshot and compare it with the
   standard (colours, framed button, sequence row, nothing cut off) before saying it is ready.

## A. Add a new step (in this order — the engine last)

0. **Read the Cowork Panel Standard** (`E:\HECRAS projects\thung_song\methodology\standard\Cowork Panel Standard.md`, the only copy):
   the required regions, the block contract (incl. `views` per block), the job / AI-request life, the acceptance
   checklist. Everything below follows it.
1. **Design note** (agree with the operator): the step's input, output, the decisions that shape the output, its
   blocks (run → review → approve, plus model / card blocks), who looks at what in which viewer.
2. **Status register catalog:** one entry per artifact the step makes — id, title, step, block, folder, path,
   inputs (artifact ids), users, how to rebuild. Add `EXCLUDE` patterns (with a reason) for files that are not
   artifacts. Builders must `record()` each build.
3. **Chain parts:** the decision files that shape the output, counted by **content that changes the output** (not
   timestamps, not items that go elsewhere). Include data links that are not decisions.
4. **Items and review list:** what the operator decides (key, stable num, label, why, suggestion, details, order
   fields), the choices; sync both ways with QGIS; after approval → change register.
5. **Viewer layers:** each with a named style (palette colours), its 3D and QT Modeler counterpart or "n/a: why"
   (skill `cowork-viewers`).
6. **The panel:** only block declarations on the shared base (`common\cowork_ui\step_panel.py` / `StepBlocks`):
   each block with `check`, `why` / `gives`, body, ticks, `ai_action`, `ai_recommended` where the AI should lead,
   and **`views`** (QGIS layers, 3D layers + preset, QT Modeler clip, or `"n/a: why"`) — the base draws the viewer
   buttons, the item row, the console, the review list and the bottom strip. No hand-written viewer buttons.
   A queued AI request shows amber "waiting for the AI agent" (blue only while the agent works on it) - a block
   stuck blue on a queued request with no agent was the 2026-12-07 F1 bug. Reference: `common\cowork_ui\step_panel.py`
   (StepDef + Panel helpers: run / card / link / review / approve blocks), `flood\f_steps.py`.
7. **Gating:** the step opens for work when the step before is green **or purple** (provisional); a later
   unfinished-by-design step (e.g. a field survey) must not block.
8. **The engine:** writes its outputs, stamps the chain, records the build.
9. **Quality gate (B).**

## B. Quality gate (after every change) - results, not judgement

0. **Situation test:** every row of the interface rules table played on every Block panel off-screen
   (`panel_states_check.py`, once the table is approved). Until then, play the touched rows by hand, in a visible
   window large enough to draw every step; a hidden or tiny window draws nothing. Today's error list (Panel
   Standard §7 items 7-11) is part of it:
   - one state: no red against the register, overview = panel;
   - every approval path, including an approval made ahead while an older approval exists;
   - a posted result keeps its Accept;
   - pointers only at buttons shown;
   - model runs show their statistics.
0a. **Panel table audit:** `panel_table.py audit --config <cfg> --block <Block>`: no NO left unexplained (B15 and S14:
   button states from the record through the table, §6g); and
   `panel_table.py standard --check` (the readable table matches the data).
0b. **Dependency audit** (`common\checks\audit_dependencies.py`, flood and DSM configs): after every change to
   step definitions, the catalog, the status code or an engine's output path. A FAIL is told to the operator before
   any approval; new findings go into the findings file.
0c. **The AI agent's runs** go through `controller.py run --by "AI agent" -- <engine> <args>`, so the event table
   records them.
1. **Panel coverage:** update the row(s) in `panel_capabilities.md` for the feature — every column (every step of
   **every** workflow: D… and F…) yes / n/a (why) / missing (planned where). Run `check_capabilities.py` over all
   workflow folders (every block has `views` or `n/a: why`, Approve last and operator-only, shared base only, review
   lists shared, bottom strip, late changes recorded).
2. **Viewer table:** `viewer_features.py` (writes `viewer_features.md`; `--check` fails on unstyled layers, unknown
   styles, reserved colours misused).
3. **Status register:** `status_db.py … write` (artifacts table, owed actions); if the register or the chain changed,
   run the audit `test_status_db.py` (dependency rules on made-up times, agreement with the chain, gaps, database).
4. **Compile** every changed module; headless QGIS test if the listener changed (the open QGIS reloads it itself).
4a. **Code sync (S18, rules R-C1 to R-C5):** `python common\code_sync.py list` after every kit change: reopen the
   panels you started (their Reopen button or close and start them), tell the operator about the windows they
   opened, and never trust or operate a panel marked OLD. A new long-running program (panel kind, viewer,
   helper, server) is built with its registration and its reaction (reload, older-code line, restart).
5. **Live acceptance** (the standard's checklist, §7): open the panel in work mode on screen; press Show in QGIS
   and Show in 3D for each block with views; run one short job (blue → done, never stuck blue; close and reopen
   during a job); send one AI request (picked up, or "not connected" shown). Only then call the panel ready.
6. **Report the results** of 0, 0b, 1 and 2 to the operator in plain words (what passed, what is new), and say the coverage in the wrap-up and append a dated entry to the project's `HANDOVER.md`.
7. If a check fails: fix it or mark the gap with its plan; never report "done" with an unexplained gap.

## Rules
- Shared code first; a per-panel copy needs a reason written next to it.
- One source per fact; status worked out from files.
- A step is tested without later steps' data.
- Document the same day.
- A program you started keeps its code until it is reopened: the fix for a panel that shows something wrong after
  a kit change is often a Reopen, and the question to ask is why the check did not say so (2026-12-22).

## Where the reference code is (Thung Song, 2026)
`E:\HECRAS projects\thung_song\common\` (shared by the DSM and flood workflows since 2026-12-06):
`cowork_ui\` (engine `workflow.py`, `panel_common.py` with `StepBlocks`, the generic step panel `step_panel.py` /
`review_step.py`, overview, palette), `viewers\` (`view_bridge.py`, `qgis_listener.py`, `review_layer.py`,
`potree_view.py`, `hecras_open.py`), `status\` (`status_db.py`, `chain.py`, `change_register.py`), `checks\`
(`check_capabilities.py`, `viewer_features.py`, `test_status_db.py`); tables in `docs\`.
Standard: `E:\HECRAS projects\thung_song\methodology\standard\Cowork Panel Standard.md` (the only copy). Method: `E:\HECRAS projects\thung_song\methodology\methods\01`, `02`,
`06`, `13`.
