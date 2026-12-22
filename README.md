# Cowork block panel standard

A standard, a method and a shared code kit for **cowork workflows**: a data product made step by step by a human
operator and an AI agent together. The operator decides and presses Accept / Approve; the AI agent prepares, runs
and explains. Every step is a **block panel** (blocks a, b, c ... with "I do it" / "AI may do it", builds recorded by
lineage, the operator's Approve), and every button's state comes from the record through one **rules table**.

It was written while building a city DSM and a mountain-to-city flood study (HEC-RAS 2D, QGIS, Potree), and is kept
apart from that study so that any workflow can start from it.

## What is here

| Folder | What |
|---|---|
| `common\` | **the kit** (Python): the block panel (`cowork_ui\step_panel.py`), the overview, the rules engine and its table (`cowork_ui\panel_table.json`), the colour palette, the status register (`status\status_db.py`, SQLite, by lineage), the controller (`status\controller.py`: may this run, what is owed, run an engine and record it), the viewers (QGIS bridge and listener, Potree 3D, QT Modeler, HEC-RAS editor hook), the checks |
| `methodology\` | **the standard and the method**: start at `methodology\README.md` (Overview, the procedure "Building a block panel", the Panel Standard, the Panel Table, the Look and Feel, the methods 01-06 and 13) |
| `skills\` | instructions an AI agent loads: `cowork-step-builder` (the order of building a Block and its quality gate; `operator_style.md`, the operator's layout and colour rules), `cowork-viewers`, `session-handover` |
| `example\` | the smallest complete workflow on the kit: two Blocks, X1 "Read the points" and X2 "Summary", with its catalog, engines, step pages (EN / TH), situation rows and manual; `docs\` holds its rows and audit results |
| `cowork_project.json` | the project's declaration of its workflows: **the kit names no project**, it reads this file |
| `cowork_panel_table.json` | the project's rows of the panel table (which code makes each Block, agreed exceptions) |

## Try it (Windows, Python 3.10-3.13 with tkinter, matplotlib)

```
python example\make_site.py
python example\ex_workflow.py --config example\site\site.json status
python example\ex_panel.py --config example\site\site.json --step X1
```

The checks a Block must pass before it is called ready (Panel Standard §7):

```
python common\checks\panel_states_check.py --config example\site\site.json      situation rows
python common\checks\rules_engine_check.py                                       the rules engine (kit test)
python common\checks\panel_table.py audit --config example\site\site.json        the Panel Table audit
python common\checks\audit_dependencies.py --config example\site\site.json       catalog, lineage, status
python common\checks\look_and_feel.py --check                                    the look and feel document
python common\checks\kit_purity.py                                               no project ids in the kit
```

## Starting a new workflow

**Follow `methodology\Starting a new project.md`** (the phases, with a worked sketch for a different kind of project); the AI agent works by `methodology\standard\Cowork AI Agent Operating Rules.md` and checks each tool against `methodology\standard\Cowork Adapter Contracts.md`. In short:

1. Copy `example\` to your workflow's folder and declare it in `cowork_project.json` (key, folder, modules, the
   config keys that recognise its site file).
2. Write the Block's rows first (`docs\block_rows\<Block>_rows.md`, with "Standard sections applied"), agree them with
   the operator, then the situation rows, then the code (`methodology\Building a block panel.md`).
3. Run the checks above; look at the panel on screen (`common\checks\panel_walk.py`) and record it
   (`panel_table.py screen`); report the results to the operator.

## Using it inside a project

A project keeps `common\` and `methodology\` from this repository and its own workflows beside them; a change to the
kit made in the project is brought back here (kit rows: "about how panels work" goes into the kit and the standard
together). The kit's checks fail when a project id enters the kit (`kit_purity.py`).
