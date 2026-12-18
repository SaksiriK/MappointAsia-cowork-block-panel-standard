# Quality Gates for Multi-Panel Tools — Coverage Tables and Automatic Checks

**For AI agents.** How to make sure an improvement made for one panel (a "Show in 3D" button, a right-click action,
a colour, a status record) reaches every panel and block where it applies, so the operator does not have to find
the gaps one by one. Written 2026-12-06 after the Thung Song operator: "each improvement must be walked through all
panels; keep a table and check it every time".

---

## 1. The rule

An improvement is **finished only when every panel and block has been checked** and marked: **yes**, **n/a (why)**
or **missing (planned where)**. Shared code first: a feature goes into the shared panel / viewer code and panels
switch it on; a per-panel copy needs a reason. Every wrap-up states the coverage.

## 2. Three tables

| Table | Made | Holds |
|---|---|---|
| **Panel capabilities** | by hand + a check script | rows = features (blocks and colours, AI buttons, console follows the agent, Show in QGIS, Show in 3D beside every QT Modeler button, review list + right-click, right-click on any feature, list order shared with QGIS, position column, provisional marks, late changes recorded from panel and from QGIS, rebuild strip, AI-recommended banner, storage, model blocks…); columns = every step; cells yes / n/a (why) / missing |
| **Viewer features** | generated from the code | every layer any panel sends to QGIS (name, style, sent by), its 3D and QT Modeler counterpart (or n/a: why), the palette, every QGIS style with its colours, colours outside the palette, viewer actions |
| **Artifacts** | generated from the status register | every artifact: built from, used by, status, owed actions |

## 3. The checks (run after every panel / viewer / model change)

- **Panels** (static code scan): a "QT Modeler" or item "Show in QGIS" button without a "3D" button within a few
  lines (unless the line is marked `no-3d: <reason>`); panel uses the shared blocks; console follows the agent;
  rebuild strip; shared list order; late changes recorded.
- **Viewers:** a layer sent with no style or an unknown style; a non-channel style using the reserved colour; a
  layer name contradicting the palette.
- **Status register audit:** dependency rules on made-up file times (each artifact newer / deleted / its chain step
  out of date → exactly the expected artifacts flagged); agreement with the chain and the 3D build records; every
  step-folder file listed or excluded with a reason; every main builder records its builds; concurrency (several
  writers), speed, failure handling.
- Exit code non-zero on a gap, so it can gate a commit.

## 4. Process for each improvement

1. Build it in the shared code.
2. Add / update its row in the panel table; walk every column.
3. Regenerate the viewer and artifact tables.
4. Run the checks; fix or mark every gap.
5. Say the coverage in the wrap-up and the handover.

## 5. Lessons

- Without the tables, the operator found the same gap panel after panel (3D missing in one step, the AI console in
  another, colours different between viewers, a right-click only on some layers).
- Generated tables stay true; hand-kept tables drift — generate wherever the code can tell.

## 6. Reference implementation

Thung Song (2026): `dsm\tools\check_capabilities.py`, `viewer_features.py`, `test_status_db.py`; tables
`docs\panel_capabilities.md`, `docs\viewer_features.md`, `docs\artifacts.md`, audit `docs\status_register_audit.md`.

## Update 2026-12-15: the gates in use now

The coverage tables and checks above still hold. Since 2026-12-10 they sit inside the table method: a Block is ready
when the **Panel Table audit** (`common\checks\panel_table.py audit`, elements B1-B15 and S1-S14) has no unexplained
NO, the situation test and (before a workflow switches to the table's activation) the **activation dry run**
(`common\checks\activation_dry_run.py`) show 0 differences, the **dependency audit** has no FAIL, and the screen look
is recorded (S12). The full list with commands and pass conditions: `methodology\Building a block panel.md` §3.
Lesson 2026-12-15: a check that a miss shows was missing becomes a Panel Table element (B15, S14 after D1 f),
not only a sentence.
