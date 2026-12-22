# The cowork methodology and standard (start here)

This folder holds the method and the standard for building **cowork projects**: a data product made step by step by a
human operator and an AI agent together, in block panels, inside the industry applications the operator already
trusts (QGIS, a 3D viewer, HEC-RAS). It is the repository future projects start from.

**Where it comes from.** It was written while building the Thung Song study (the city DSM, the network-first DSM and
the mountain → city flood model). It is kept **here, beside the shared code (`common\`) that implements it**, and
updated in the same piece of work as every change to standards, methods, layout or look and feel (operator,
2026-12-15). It was moved here from `E:\AI cowork methodology\` and `E:\AI methodologies\`, which now hold only a
pointer. After the project it stays here as the reference: a new project copies this folder together with `common\`.

## Read in this order

| # | Document | What it is |
|---|---|---|
| 0 | `standard\Cowork AI Agent Operating Rules.md` | **how the AI agent works with the operator**, whatever the tools: who decides, who presses what (and on whose word), where the state comes from, how engines and models are run, how panels are built, sessions and records, programs on older code, data safety. Read it first |
| 0a | `standard\Cowork Adapter Contracts.md` | what any viewer, engine, model application and panel toolkit must offer (V1-V12, E1-E10, M1-M10, P1-P6, each with its test), and the adapter card a project fills in per tool |
| 0b | `Starting a new project.md` | **the procedure for a new project**, in phases: set up on `example\`, the operator's brief, adapter cards, the chain of Blocks agreed as a table, the catalog and declaration, the overview first, one Block end to end, then the others |
| 1 | `standard\Cowork Standard - Overview.md` | the standard as a whole: its parts, where each is defined and coded, how mature it is, the working rule |
| 2 | `Building a block panel.md` | **the procedure**, as practised now: rows → standard sections → situation test → code → as built → audits → screen check → report. The checklist an AI agent follows for every Block and step |
| 3 | `standard\Cowork Panel Standard.md` | the **required** architecture of every block panel: regions, block contract, viewers, builds, jobs and AI requests, status and gates, Approve, attention, the Panel Table, one source for button states (§6g), the "panel ready" checklist (§7) |
| 4 | `standard\Cowork Panel Table.md` | **generated** from `common\cowork_ui\panel_table.json`: the elements every Block (B1-B15) and step (S1-S14) must have, the button roles, the states and what each makes active, the rules, the exceptions, the change log |
| 5 | `standard\Cowork Look and Feel.md` | **generated** from the code: every colour and face of the panels and what it means |
| 6 | Panel Standard §3e | cumulative building: each step builds its product on the one before, kept (the reference project's surface chain is its worked example, kept in that project) |
| 7 | `methods\` (01-06 and 13, index `methods\README.md`) | the methods in depth: the cowork method, shared state and sync, one palette, late changes, quality gates; 03 (QGIS) and 04 (browser 3D) are the reference adapters for the viewer contract |

## How this folder is kept

- **Generated, never edited by hand:** `Cowork Panel Table.md` (`python common\checks\panel_table.py standard`; the
  gate's `--check` fails when it is out of step with the JSON) and `Cowork Look and Feel.md`
  (`python common\checks\look_and_feel.py`; `--check`).
- **Written:** everything else. A change cites the operator's words and the date, and goes into the document's change
  log and `CHANGELOG.md` here.
- **The paths in code** come from `common\cowork_paths.py` (`METHODOLOGY`, `STANDARD`, `METHODS`), never written
  out.
- **The design records of the kit** (rows for shared behaviour: `docs\block_rows\KIT_*_rows.md`) stay with the
  project's rows; they are the history of why the standard says what it says.
- **What is NOT here:** the study (engines, step definitions, data, results, the project's findings and handovers).
  The rule from the Overview §1: *about how panels work* → here and in `common\`; *about the study* → the project.
- **Skills** (instructions the AI agent loads): the live copies are in the project's `.claude\skills\`, the master
  copies in `E:\AI skills\`. `cowork-step-builder` follows `Building a block panel.md`; `operator_style.md` beside it
  holds the operator's layout and colour requirements.

See `CHANGELOG.md` for what changed when.
