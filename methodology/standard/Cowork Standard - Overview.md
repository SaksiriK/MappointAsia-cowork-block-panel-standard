# Cowork Standard — Overview: what the standard is, where each part lives, how mature it is

**Read this first.** It is the entry point to the cowork standard (with `..\README.md`, the folder's index). Since
2026-12-15 it is kept in the reference project, `methodology\standard\`, beside the kit that implements it; the old
folders `E:\AI cowork methodology\` and `E:\AI methodologies\` hold a pointer here.

Written 2026-12-09 at the operator's request:

> step back and take an overview of this project to understand that while we are solving a problem, we are also
> developing a standard of panels relationships and look and feel to be used for future development of cowork
> projects

## 1. Two products from one project

The Thung Song project makes two things:

1. **The study.** The city DSM (D0–D9) and the mountain → city flood model (F0–F7). This is what the operator
   delivers.
2. **The cowork standard.** It covers how an operator and an AI agent build any step-by-step product together in
   panels: their layout, their **relationships** (what depends on what, and the status that follows from that) and
   their **look and feel**. Future cowork projects (another town, another model, another data chain) start from it.

Every change made for the study is also a test of the standard. So the question for each change is:
**is this about the study, or about how cowork panels work?**
- About the study: it stays in the project, as engines, step definitions, catalog rows and data.
- About how panels work: it goes into the shared kit (`common\`) and into this standard (a document here, and a
  check). It then applies to **every** panel of every workflow.

## 2. The parts of the standard

| Part | What it fixes | Defined in (central) | Shared code (the kit) | Check that enforces it |
|---|---|---|---|---|
| **Method** | The roles (operator decides, AI agent operates, apps are driven by files), the principles, how to build a new cowork process | `methods\01`; the procedure `Building a block panel.md` | — | — |
| **Panel layout and behaviour** | The regions; the block contract (check, body, views, builds); strict order; jobs and AI requests that always end visibly; reference mode | `Cowork Panel Standard.md` §1–5 | `common\cowork_ui\` (`StepBlocks`, `StepHeader`, `step_panel`, `BackgroundJob`, `ConsoleBox`, `review_step`) | `check_capabilities.py`; the §7 checklist |
| **Look and feel** | A colour means one thing: a button's colour is its job, a block's colour is its state; the same palette in QGIS and 3D; Approve the only bright button; grey always says why | `Cowork Look and Feel.md` (generated from the code) | `panel_common.BTN`, `StepBlocks.COL`, `approve_widget`, `palette.json` | `look_and_feel.py --check` |
| **Relationships** | Step order, block order inside a step, the artifact catalog (inputs, users, step and block that make it), links to other workflows, optional inputs | `Cowork Panel Standard.md` §6, §6a; `methods\02` | `common\status\status_db.py` (the catalog interface), `controller.py`; each workflow's catalog (e.g. `flood\flood_catalog.py`) | `audit_dependencies.py` (C, B) |
| **Status by lineage** | One event table records every build, with the versions of its inputs, plus set-asides, accepts and approvals; status, the next action and permissions all follow from it; a block can only be made *less* done | `Cowork Panel Standard.md` §6a; `cowork_sync_method.md` | `controller.py` (`status`, `process`, `may`, `begin` / `finish`, `run`), `status.db` | `audit_dependencies.py` (L, S) |
| **Gates and approval** | A step opens when the one before it is green or purple; Approve last and the operator's only; the Approve button's three looks; provisional acceptance; late changes go to the change register | `Cowork Panel Standard.md` §6, §6b; `methods\06` | `approve_widget`, `StepBlocks.approvable`, `write_approval`, `change_register.py` | `check_capabilities.py`; live check |
| **Viewers** | Every block declares what can be seen and where: QGIS with named styles, 3D (Potree), QT Modeler, HEC-RAS; a request file and a listener, never clicking an app's window | `Cowork Panel Standard.md` §3; `methods\03–05` | `common\viewers\` | `viewer_features.py --check` |
| **Quality gates and audit** | Checks run after each change and by event, report only what is new, and tell the operator | `Cowork Panel Standard.md` §7, §7a; `methods\13` | `common\checks\` | — (these are the checks) |

## 3. How mature each part is (2026-12-15)

| Part | State | What is still missing before a new project can use it as is |
|---|---|---|
| **The table method** (rows, then situation test, then code; panels are the interface of the tables) | **Firm and forced** since 2026-12-10: every Block has a rows document (`docs\block_rows\`) with "Standard sections applied" (B12) and is kept current with the code (B14); the procedure is `Building a block panel.md` | The situation test as one tool over every state of every panel (`panel_states_check.py`) is partly built: hidden-panel probes and the activation dry run play it today |
| **Panel layout and behaviour** | **Firm** on the shared base (`StepDef` / `step_panel` / `StepBlocks`): flood F0-F7, network-first N1-N7, and D1 / D2 moved onto it on 2026-12-15 | The old D0-D9 workflow keeps its earlier panels (by the operator's decision, for reference); D0, D3, D4 of the network-first workflow still open them |
| **Button states from the record, through the table** (§6g, B15, S14) | **Policy since 2026-12-15**; the rules engine's activation is on for the flood panels | The network-first panels (D1, D2, N1-N7) switch after the operator's look at the dry run (rows `KIT_activation_rows.md` 13: 328 buttons, every difference by an agreed row) |
| **Look and feel** | **Firm, generated from the code** (`Cowork Look and Feel.md`); the operator's layout and colour requirements in `operator_style.md` | — |
| **Relationships** (catalog) | **Firm**: every block that makes a file has its artifact, or says why not (audit B, S3, S4) | the DSM catalog still lives inside the kit's `status_db.py`: to move to `dsm\` |
| **Status by lineage** | **Firm**; builds through panels and `controller.py run` are recorded with their inputs | builds from before the register stay "only seen by the register" (S5) until they are next built. Lesson 2026-12-15: a view copy rewritten with the same content counted as a new build and made an approval stale; writers must write only on a change |
| **Gates and approval** | **Firm**; 2026-12-15: an approved step with a result waiting for the operator opens for work by itself | — |
| **Attention and the AI agent** | **Firm**: one framed button per panel, the AI agent's pointer, the watcher, the connect window (2026-12-15) | a pointer is checked against the step's buttons, not yet against the table's answer |
| **Viewers** | **Firm in design**: declared per block, drawn by the base | the viewer smoke test proposed 2026-12-09 is not built |
| **Audit** | **In use**: `panel_table.py audit` (B1-B15, S1-S14), `audit_dependencies.py`, `check_capabilities.py`, `viewer_features.py`, `look_and_feel.py`, the activation dry run | — |

## 4. The rule for working on a cowork project

1. **Classify each change**: about the study, or about how panels work (§1). A panel change goes into the kit and
   this standard in the same piece of work, and the coverage table records which panels have it.
2. **One source, generated documents.** Colours, viewer tables and coverage are generated from the code
   (`look_and_feel.py`, `viewer_features.py`, `check_capabilities.py`), never written by hand.
3. **No project ids in the kit.** Shared code receives the workflow's steps, blocks, catalog and links; it never
   names them.
4. **Record, don't infer.** Every build is recorded by what ran it (panel job, `controller.py run`, or the engine's
   own record), with its inputs. The safety net is for mistakes, not the normal way.
5. **Audit by event and say what changed** (`Cowork Panel Standard.md` §7a; the project's `CLAUDE.md`).
6. **The operator decides; the standard records why.** Each change cites the operator's words and date in its
   document's change log.

## 5. The documents (the folder `methodology\` of the reference project)

| Document | Role |
|---|---|
| `..\README.md` | the folder's index and how it is kept |
| `Cowork AI Agent Operating Rules.md` | **how the AI agent works**: roles, presses and the operator's word, state from the status script, runs through the controller, building from rows, sessions and records, code sync, data safety, talking to the operator; tool-neutral, with this project's mechanisms in an appendix |
| `Cowork Adapter Contracts.md` | **what each tool must offer**: viewer (V1-V12), engine (E1-E10), model application (M1-M10), panel toolkit (P1-P6), with tests, the reference adapters, and the adapter card per tool |
| `Cowork Standard - Overview.md` | this entry point: the parts, where they live, maturity, the working rule |
| `..\Starting a new project.md` | **the procedure for a new project**: brief, adapter cards, the chain of Blocks, catalog and declaration, overview, one Block end to end, the rest |
| `..\Building a block panel.md` | **the procedure**: rows, the standard's sections, build on the kit, checks, as built, the AI agent's side |
| `Cowork Panel Standard.md` | **required** layout, block contract, viewers, builds, jobs, status, gates, Approve, attention, the Panel Table, one source for button states, the acceptance checklist, the audit |
| `Cowork Panel Table.md` | **generated** from `common\cowork_ui\panel_table.json`: elements, roles, states, rules, exceptions, changes |
| `Cowork Look and Feel.md` | **generated**: every colour and face the panels use, and what each means |
| `..\examples\flood_dsm\` | the worked example (in the reference project's `methodology\`, not in the standard repository): the city DSM's surface chain (its policy now Panel Standard §3e), the domain methods 07-12, the history |
| `..\methods\01-13` | the methods in depth (cowork method, sync, QGIS, 3D, palette, change register, HEC-RAS, terrain test, DSM, solar, watersheds, field survey, quality gates) |
| Reference project (`E:\HECRAS projects\thung_song`) | the kit (`common\`), three workflows built on it (`flood\`, `dsm\` old and network-first), the rows (`docs\block_rows\`, kit rows `KIT_*`), the coverage tables, the audits (`docs\audits\`) |

**Decided by the operator (2026-12-15):** the standard and the methods live with the kit in the project
(`methodology\`), updated with every change; a new project takes this folder and `common\` together. Still open:
giving the kit and this folder a repository of their own (a subtree, as `watershed_prep`), so projects can pull
updates.

## Change log

| Date | Change |
|---|---|
| 2026-12-22 | `Starting a new project.md`: the phases from nothing to the first approved Block, with a sketch for a digitizing project (operator: "I might ask for an AI to build similar workflow overview and panels for digitizing a vector map from aerial images") |
| 2026-12-22 | The study's parts moved to `methodology\examples\flood_dsm\` (the surface chain, methods 07-12, the history); cumulative building made general as Panel Standard §3e; the study's button labels moved from the kit's Panel Table to the project's (`role_labels`); methods 03 and 04 marked reference adapters (operator: "Move them") |
| 2026-12-22 | `Cowork Adapter Contracts.md`: the tools behind the workflow as contracts (viewer, engine, model application, panel toolkit), so another project can use other tools (operator: "the tools and display apps may be different") |
| 2026-12-22 | `Cowork AI Agent Operating Rules.md`: the AI agent's working rules, until now in the project's guide and the AI agent's notes, gathered tool-neutral so another project and another AI agent start from them (operator: "I want to be able to handover the methodology documents to AI and have it follow the same methodology for another project similar to this") |
| 2026-12-22 | Code sync (operator: "How can we implement a version control variables that sync version of all QGIS in the panel"; "what else works along this line that needs syncing besides QGIS"): every long-running program registers the code it loaded; QGIS reloads its listener in place, panels and overviews show an older-code line with Reopen, the page helper and watchdogs restart themselves, the status script lists the rest; Panel Table rules R-C1 to R-C5, element S18 (audited), Panel Standard §7 item 12, method 02 rule 17, method 03 "Reload in place" |
| 2026-12-18 | The standard and the kit separated from the study (operator: "You must separate the standard and cowork methodology from the DSM workflow itself ... I want both to be on github."): the project declares its workflows (`cowork_project.json`) and its rows of the Panel Table (`cowork_panel_table.json`); the kit names none, checked by `common\checks\kit_purity.py` in the Panel Table audit; the standard's own repository `cowork-block-panel-standard` with an example workflow (two Blocks); method 02, last section |
| 2026-12-15 | Moved into the reference project (`methodology\standard\`) with the methods; maturity as of 2026-12-15 (the table method forced, D1 / D2 on the base, §6g button states from the record, B15 / S14); documents table; the procedure `Building a block panel.md`. |
| 2026-12-09 | The first audit's fixes, as kit changes: workflow interface, recorded lineage, strict order inside a step, every panel reads the register; maturity updated. |
| 2026-12-09 | First version: two products from one project; the parts of the standard with their documents, code and checks; maturity; the working rule. Look and feel written as a generated document. |
- 2026-12-09: Viewers marked "not checked live"; a viewer smoke test proposed (operator's note; not built yet).

- 2026-12-17: **Surface Chain Standard §0, cumulative building is policy** (operator): every surface step builds its own kept surface on the step before it.
- 2026-12-17: **a step's number follows its place in the chain** (operator): moving a step renumbers it, with its ids, folders, catalog ids and register history; audit check C-chain built.

## The table method (2026-12-10)

Panels are the interface of the tables: relationship (catalog), events (lineage), state (derived) and the interface
rules (Panel Standard §6d, draft for the operator's review). A behaviour is a table row first, then a situation
test, then code. "Panel ready" is the result of the checks (§7), never a judgement. Method:
`methods\01 Cowork Workflow Method`, section 11; procedure `Building a block panel.md`.

**The Cowork Panel Table** (`Cowork Panel Table.md`, generated from `common\cowork_ui\panel_table.json`) is the
written table: the elements every Block and step must have, the button roles and the interface rules. With
`Cowork Look and Feel.md` it is the standard for panels. `panel_table.py audit` checks a workflow against it, Block
by Block.

- 2026-12-14: **Cowork Surface Chain Standard.md** (draft): the chain of surfaces, what QGIS shows per step, the panel pattern, HEC-RAS checks.


## Addendum 2026-12-14: what the N1 / N5 / N6 work added
Panel Standard 3c (one picture per block), 6e (a clear path in every block: blocker line, audit S13, accepted inputs, autopilot,
watcher), 6f (the AI decides by class); Surface Chain Standard 5 (the chain as built); Look and Feel (blocked-build line, class
colours); Panel Table S13. Checks: `panel_table.py audit`, `audit_dependencies.py`, `check_capabilities.py`, `look_and_feel.py --check`.
- 2026-12-18: **Panel Standard §6g in practice** (kit rows W10, W11): the stale-approval note follows the register; the drawn-buttons record keeps one mode. Thung Song chain N1b → N7 approved on it.
