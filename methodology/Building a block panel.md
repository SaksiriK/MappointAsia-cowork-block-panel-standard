# Building a block panel: the procedure as practised (2026-12-15)

This is how a Block (a box of the main diagram: F1, D2, N1 ...) and its steps (a, b, c ... inside its panel) are
built or changed in a cowork project. It puts together what the operator asked for between 2026-12-06 and
2026-12-15; each rule cites where it comes from. The required result is in `standard\Cowork Panel Standard.md`.
This document is the way to get there. The AI agent's skill `cowork-step-builder` follows it.

**Words with the operator:** **Block** = F0, F1 ... / D0 ... / N1 ...; **step** = a, b, c inside a Block's panel.
(The older code and documents use them the other way round.)

## 0. The idea in one paragraph

A panel is **the interface of four tables** (operator, 2026-12-10: the panels "are just physical interface of the
table run status for blocks and steps"):
1. the **relationship table**: the catalog of results, their inputs and users;
2. the **event table**: every build, accept and approval, with the inputs it started from;
3. the **state** worked out from 1 and 2 by one function;
4. the **interface rules**: for each state, the colour, the active button roles, the framed button and the Next line.

Every action writes the record, and only the rules engine turns the record into what the panel shows (§6g, operator
2026-12-15: "as each action is taken, the row record changes which can be used to set button status. All rows and
block panels should work in this same way"). Nothing is decided "by the code of one button".

## 1. Before any code: the rows

1. **Read the standard** (`standard\Cowork Panel Standard.md`) and the Panel Table's elements (B1-B15 for a Block,
   S1-S14 for a step: `standard\Cowork Panel Table.md`).
2. **Write the Block's rows document** in `docs\block_rows\<Block>_<name>_rows.md` (shared behaviour:
   `KIT_<topic>_rows.md`). It holds:
   - **What the operator asked**, quoted, with the date.
   - **The current state** (read in the code and the data, not from memory) and the problem.
   - **Decisions for the operator**, the recommendation first.
   - **The rows**: one table per kind:
     - catalog rows: result, step, inputs, users, how to rebuild;
     - state rows: a new state a step can be in, and its reason;
     - interface rows: per state, the active roles, the framed button, the Next line. Every button has exactly one
       role (run, look, decide, edit, ask-ai, stop-ai, accept, send-back, mark-done, reopen, rerun, earlier,
       approve, redo-block).
   - **"Standard sections applied"**: each section of the standard the change touches and how it is met (audit
     B12).
   - **Situation tests** to play before the code is called ready.
   - Header: `PROPOSED`, then `AGREED: operator, <date> "<their words>"`.
3. **Show the operator the rows** in plain words (a table), and get the OK. Only then code.
4. **A new behaviour is a row in the Panel Table first** (`common\cowork_ui\panel_table.json`: roles, `step_states`
   "active", `decide` rules, exceptions with their reason and who agreed), logged in its `changes`, the readable
   table regenerated (`panel_table.py standard`). Never a special case inside one panel.

## 2. Building: with the kit's parts only

- **The base:** a `StepDef` (blocks with `check`, `body`, `why`, `gives`, `views` or `builds`, `ai_action`,
  `shows`) drawn by `common\cowork_ui\step_panel.py` and `panel_common.StepBlocks`. No hand-written viewer buttons,
  approve buttons or review lists.
- **Engine runs are builds** (§3a), each with its state and its views, never a bare run button (S11). The AI agent's
  builds run through `controller.py run --by "AI agent" -- <engine> <args>` (or the panel), so the event table
  records them (S5).
- **Every result is a catalog artifact** (`status_db` catalog: id, title, step, block, folder, path, inputs, users,
  rebuild; S3, S4). A source has no inputs, never a later block as input.
- **Button states:** from the record, through the table: the rules engine's activation (§6g, B15, S14). The window's
  work / reference mode is a table state (`approved`, `approved, waiting for you`), not a lock of its own.
- **Approve is the last step and the operator's only** (shared Approve widget, §6b). The AI agent never Approves,
  never Accepts, never writes an operator mark.
- **AI-built steps:** a step the AI agent builds shows "AI built: ..." and turns amber ("accept?") until the operator
  Accepts; a build newer than the Accept asks again. Purple = done with the AI agent's provisional decisions.
- **Review lists** (`ReviewStep`): the operator's marks and the AI agent's marks kept apart; "Mark all shown >
  Agree with the suggestion"; the Accept also under the list (W8).
- **One picture per block** (§3c), **a clear path in every block** (§6e), **AI decides by class, the operator
  overrules** (§6f).
- **Look and feel:** a colour means one thing (`palette.json`; blue is for channels only); the operator's layout and
  colour requirements are in `operator_style.md` (skill folder), read before any panel, block, QGIS or 3D work, and
  updated the same turn the operator gives a new one.
- **Step page** (`<step>.md` + `_th.md`, "What is this step?"), the operator manual section, the coverage row in
  `docs\panel_capabilities.md`.

## 3. Checks: results, not judgement

Run them before saying a Block is ready, and report them to the operator in plain words:

| Check | Command | Passes when |
|---|---|---|
| Panel Table audit | `python common\checks\panel_table.py audit --config <cfg> --block <Block>` | no NO, or each NO planned in the findings (B1-B15, S1-S14) |
| Situation test | a hidden panel built in each state (as `common\checks\activation_dry_run.py` does; scratch probes for one step) | what each button shows equals the table's answer for that state |
| Activation dry run (before switching a workflow to the table) | `python common\checks\activation_dry_run.py --config <cfg> [--mode work] --md docs\audits\...` | 0 buttons differ, 0 without a role |
| Dependency audit | `python common\checks\audit_dependencies.py --config <cfg> --md docs\audits\...` | FAIL 0; what is NEW is told to the operator |
| Coverage | `python dsm\tools\check_capabilities.py` | no mechanical gaps |
| Viewers | `python dsm\tools\viewer_features.py --check` | 0 gaps |
| Look and feel | `python common\checks\look_and_feel.py --check` | the document matches the code |
| Panel Table document | `python common\checks\panel_table.py standard --check` | the document matches the table |
| Code sync (S18) | `python common\code_sync.py list` (also in every `block_status.py` report) | no program marked OLD; reopen what you started, tell the operator about the rest |
| Screen look (S12) | open the panel, look at each changed step, `panel_table.py screen --config <cfg> "<Block> <step>" --ok --note "..."` | the button to press is the obvious one and framed; labels say what they do; nothing cut off |

A test panel built hidden must not leave marks: it writes `blocks_shown.json`, and anything faked for a test stays
in memory. Panels opened before a code change keep running the old code until they are reopened: since 2026-12-22
they say so themselves (an orange "older code" line with Reopen) and the status script lists them (code sync,
rules R-C1 to R-C5). After every kit change, run `code_sync.py list` before trusting any open panel, and before
operating one for a screen check. A new kind of long-running program (a viewer, a helper, a server) is built with
its registration (`code_sync.register`) and its reaction (reload, older-code line, or restart).

## 4. After building: the rows say what was built

- **"As built"** in the rows document: what was built, where (file and function), what differs from the rows and
  why, the situation tests and their results, the audits (B14: the rows are not older than the code).
- **Findings** (`pipeline\FINDINGS.md`), the handover, the operator manual, the step pages: the same day.
- A miss that the checks did not catch becomes a check (a Panel Table element or an audit line), not only a
  sentence (2026-12-15: B15 and S14 after D1 f).

## 5. The AI agent's side while the operator works

- **The watcher:** while a session is open and any panel is open (`panel.alive` under 10 minutes old), a monitor
  touches `agent\agent.alive` every 30 s and reports queued requests. Re-arm it on every expiry. Without it the
  panels say "AI agent not connected - connect..." (nothing is lost; requests wait).
- **A request** ("AI may do it", "Ask the AI agent") is the operator's permission for that step: `claim` it, run
  through the controller, answer with `block <Block> <step> --result --verdict --pictures --rid`. The step turns
  amber; only the operator's Accept turns it green.
- **Point at the button** the operator should press next (`point <Block> <step> "<button>" --why "..."`): only at a
  button the record makes active, and at Accept once nothing before it is needed.
- **The operator decides**; the AI agent recommends, operates and explains. Never drive the industry applications'
  windows; open them only to show something.

## 6. When a project starts from this

1. Copy this folder and `common\` (the kit) into the new project; keep the Panel Table JSON and its change log.
2. Write the new project's `CLAUDE.md` from the project's (roles, rules, the table method, the audits and when).
3. Draw the main diagram (the Blocks) with the operator; for each Block, its rows first (section 1).
4. Build the first Block on the base, pass the checks, then the next.

## The last step: audit the built panel against the standard (operator, 2026-12-15)

> "As the last step in building a block, there should be an auditing feature that audits the built panel against the
> standard."

Run `python common\checks\panel_table.py audit --config <cfg> --block <Block>`. It is the last step, and nothing is
called ready before it passes. It first checks the standard itself:
- **"Standard coverage" (A-std):** every section of the Panel Standard has a check in the Panel Table (FAIL if not);
  every operator requirement in `operator_style.md` names its check (WARN if not).
- **Then every element:** B1-B15 per Block and S1-S15 per step.

A section added to the standard, or a requirement the operator gives, gets its check in the same turn. Otherwise the
next audit fails: that is how a standard stops being dropped.

## The screen check is done by operating the panel (operator, 2026-12-15)

> "you need to be able to operate the panels like an operator so you can visually check it."

Open the step's panel, open each block in turn and read what each one shows: its picture, its lines, its buttons.
`python common\checks\panel_walk.py --config <cfg> --step <Block> --out <folder>` does the opening and grabs each
block. To press buttons in the open panel, start the AI agent's own copy with the console Python
(`...\Scripts\python.exe`, not `pythonw.exe`), so its window can be reached by screen control. Record what was opened
with `panel_table.py screen`. A picture drawn without the panel is not the screen check.
