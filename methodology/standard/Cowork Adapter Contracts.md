# Cowork Adapter Contracts

What any **viewer**, **engine**, **model application** and **panel toolkit** must do so that a cowork workflow works
with it. Part of the cowork standard (2026-12-22). The panel standard and the AI agent's operating rules say *what*
the workflow does; these contracts say what each tool must offer for it, whatever the tool is. The tools used in the
reference project (QGIS, a browser 3D viewer, QT Modeler, HEC-RAS, Python and Tk) are worked examples, listed at the
end of each contract.

**For an AI agent starting a new project:** for each tool the project will use, fill in its adapter card (section 5)
before building the first Block: which contract items it meets, how, and which it cannot (with what replaces them).
A tool that cannot meet a MUST item needs the operator's decision before work starts.

Words as in `Cowork AI Agent Operating Rules.md`. **MUST** = the workflow breaks without it. **SHOULD** = the operator
loses something without it; say what, in the adapter card. Item ids (V1, E1, M1, P1) are what rows and audits cite.

---

## 1. Viewer (shows results to the operator; takes decisions on items)

A viewer is any application the operator looks at results in: a map, a 3D view, an image viewer, a web page.

**The panel side asks; the viewer side shows.** The panel never drives the viewer's window. It writes a request; an
adapter inside or beside the viewer carries it out and writes back what happened.

| Id | MUST | Why |
|---|---|---|
| V1 | **Requests by file (or another queue the panel can write without the viewer's window):** each request names the step, the layers (id, name, path, kind, style, visible), and optionally a place to go to. The adapter takes each request once and writes its status back: `queued → shown` or `failed` with the reason | the panel shows what happened; the record keeps what the operator looked at before approving |
| V2 | **Named styles from one palette:** a layer arrives with a style name; the adapter draws it from the shared palette file (one meaning per colour, reserved colours kept) | the same thing looks the same in every viewer and every panel |
| V3 | **A heartbeat:** while it serves requests the adapter writes, every few seconds, its process id and the code it runs (version and fingerprint) | the panel knows whether the viewer is there and current, and offers to start it |
| V4 | **One viewer window serves every workflow of the project;** a second one started by mistake steps back and says so | requests are not taken twice or lost between windows |
| V5 | **Reload, never restart, for new code:** when the adapter's code changes, it takes the new code without closing the viewer (layers and view kept), or says plainly that it must be closed once; it registers with code sync | a kit change reaches the open viewer; nothing old runs unseen |
| V6 | **Start on demand:** the first request starts the viewer (with the adapter loaded) if none is running; the panel says it is starting and how long that takes; a second press while it starts is refused | the operator never has to open it by hand, and never opens four |
| V7 | **Layers stacked by the relationship table:** newer results above older ones, inputs and delivered data below, rasters below vectors; a layer of an earlier step is not left on top | the operator reads the current step first |

| Id | SHOULD | What is lost without it |
|---|---|---|
| V8 | **Decide on the item:** a review list as a layer; hover shows the item's details, a click or right-click offers the step's choices, the choice is written into the layer (no edit mode) and read back by the panel | the operator decides only in the panel's list, without the map |
| V9 | **Right-click actions on any of our features:** open the same place in another viewer (3D, point cloud), copy coordinates, show the item in the panel | moving between viewers by hand |
| V10 | **A saved package per step:** the step's layers and styles saved as one file named after the step, rebuilt (replaced) on a rebuild, listed on a page in build order | the operator cannot audit the chronology of the steps later |
| V11 | **Two layer orders** the operator switches: by build (chronological) and by feature, then who made it | one order only |
| V12 | **Reload a layer whose file changed on disk** | the viewer shows an old result until reopened |

**Test before calling a viewer adapter ready:** a request for each layer kind and style (status `shown`, drawn as
the palette says); the heartbeat present and current; a code change taken in place (V5); a second window refused
(V4); for V8, a decision made in the viewer arrives in the panel.

**Reference adapters:** QGIS: the bridge `common\viewers\view_bridge.py` (requests in `view_requests\`), the starter
`qgis_listener_boot.py` and the listener `qgis_listener.py` (V1-V12; method 03). Browser 3D viewer: `potree_view.py`
(V1 by `goto.json` / `clouds.json`, V2, V3 by its server's `alive` answer, V6, V9, V12 (the page re-reads every 10 s);
method 04). **Not met yet: V5** (the 3D server does not register with code sync; restart it by hand after a change to
`potree_view.py`). QT Modeler: started with files on its command line (V1
partly, V6; no V3, V5, V8: the request waits for the AI agent where it cannot load something itself).

## 2. Engine (builds a result)

An engine is any program that makes a result from inputs: a script, a command-line tool, a call to a library.

| Id | MUST | Why |
|---|---|---|
| E1 | **Runs from the command line with no window and no question:** all settings from the project's config and arguments; exits 0 on success, not 0 on failure, with the reason in its output | the AI agent runs it through the controller; a headless batch can run many scenarios |
| E2 | **Writes its results to the paths the catalog names** (and only there); a result file's time moves only when the engine wrote it | the controller records a build by the file times that moved during the run |
| E3 | **One catalog entry per result:** id, title, Block and step, path, inputs (other results), who uses it, how to rebuild it | status by lineage: what is out of date, what to rerun, what an approval covers |
| E4 | **Never writes the operator's source data or models** except through a step the operator presses (Register / Write), with a backup and a record | source data stays read-only; a model change is the operator's |
| E5 | **A log a person can read:** what it read, what it did, the checks with OK / WARN / FAIL and the numbers, where it wrote | the panel and the report show it; the AI agent explains it |
| E6 | **Repeatable:** the same inputs and settings give the same result; random choices are seeded; a rerun replaces its own results only | a rerun proves nothing changed, or shows what did |

| Id | SHOULD | What is lost without it |
|---|---|---|
| E7 | **A check mode** that reads and reports without writing (what it would do) | the operator sees the effect only after it is done |
| E8 | **A short test mode** (one item, a small area, a short time) | every test costs a full run |
| E9 | **Reuse:** skips a part whose inputs are unchanged, and says so | slow reruns of what is already done |
| E10 | **A result summary in a small file** (counts, checks, the verdict) the panel reads | the panel parses logs |

**Test before calling an engine ready:** run it through the controller twice on the same inputs (E1, E2, E6: the
second run records a build with the same result); delete an input and see it fail with a reason (E1); the status
script shows its result current after the run and out of date after an input changes (E3).

**Reference engines:** every `*.py` under `dsm\tools\` and `flood\` that the catalogs (`dsm_catalog.py`,
`flood_catalog.py`) name; the controller `common\status\controller.py run`.

## 3. Model application (a large program the workflow feeds and reads)

A model application is a program with its own project files, its own window and long computations: a hydraulic model,
photogrammetry software, a classification package, a GIS server.

| Id | MUST | Why |
|---|---|---|
| M1 | **Driven through its files and its command line (or its scripting interface), never its window** | the AI agent operates it; the operator is not asked to click through it |
| M2 | **Its file formats are known and written safely:** read and written as the application itself writes them (encoding, line ends, key names checked against files it wrote); unknown keys found by making the same edit in its editor and reading the file | a hand-written file it misreads is worse than none |
| M3 | **New beside old:** new inputs are added under the next free numbers or names; nothing of the operator's is overwritten; the project's current settings restored after a run | the operator's model stays as it was |
| M4 | **Closed while its files are written;** never started, quit or probed while it computes | corrupted projects and lost runs |
| M5 | **A run from the command line with no window,** its success read from its own output files (not from the screen), its messages read back | headless runs, many scenarios |
| M6 | **Results read back** into files the workflow's viewers show (a grid, a layer, a table), with the numbers the checks need (stability, balance, errors) | the operator sees the result in the workflow's viewers, not only in the application |

| Id | SHOULD | What is lost without it |
|---|---|---|
| M7 | **A preprocess or validate-only mode** that fails fast with an error list | each data error costs a full run |
| M8 | **The application's editors opened for the operator** with the values filled in, to check and save | the operator types values by hand |
| M9 | **An instruction card** for what only its window can do (window, menu, file, manual page) | the operator guesses where to click |
| M10 | **Its manual in the project's manuals folder,** organised by topic | the AI agent guesses keys and limits |

**Test before calling a model adapter ready:** write a copy of the base project's inputs, run it headless, read its
results and messages (M1, M2, M5, M6); check the current settings are as before (M3); a deliberate data error gives
the error list (M7).

**Reference adapter:** HEC-RAS 7.0.1: files written with `flood\mountain_city_bc\mcbc.py`, runs `Ras.exe -c`, results
read from the plan HDF, the controller COM interface for its editors (the worked example's methods 07 and 08, `..\examples\flood_dsm\methods\` (in the reference project's `methodology\`, not in the standard repository); skill `hecras-headless`).

## 4. Panel toolkit (draws the panels)

The panel standard defines what a panel shows and how its buttons behave; a toolkit is how it is drawn (a desktop
window library, a web page).

| Id | MUST | Why |
|---|---|---|
| P1 | **Draws from the record and the rules table only:** a button's state comes from the table's answer for the recorded state; nothing is decided in the drawing code | one source for every state (Panel Standard §6g) |
| P2 | **Regions, Block contract and colours of the standard** (steps a, b, c with "I do it" / "AI may do it", the attention frame, the AI agent's pointer, Approve last, the console, the to-do box) | every panel reads the same way |
| P3 | **Writes what it drew** (the last drawing: states, active buttons) and its events (every press) | the status script compares; the dry run and the audit check it |
| P4 | **Can be built hidden** for the situation test and the button dry run, without leaving marks | buttons are checked against the table without the operator |
| P5 | **Registers with code sync** and shows an "older code" line with Reopen | a kit change does not leave a panel deciding from old code |
| P6 | **Can be operated by the AI agent** for the screen check (clicks reach its buttons) | the screen check is done by operating, not by reading code |

**Reference toolkit:** Python and Tk, `common\cowork_ui\` (`step_panel.py`, `panel_common.py`, `rules_engine.py`).

## 5. The adapter card (one per tool, written before the first Block)

```
Tool:            <name and version>            Contract: viewer | engine | model application | panel toolkit
Used for:        <which Blocks and steps>
Meets:           <ids, each with how: e.g. V1 by request files in <folder>, read by <plugin/script>>
Does not meet:   <ids, each with what replaces it and what the operator loses; operator's OK for any MUST>
Code sync:       <how it registers and reacts to a code change, or "starts per use">
Test:            <the contract's test, its date and result>
Manual:          <where its manual is kept>
```

Keep the cards in the project (`docs\adapters\<tool>.md`) and list them in the project's guide. A tool changed
later gets a new card and the contract's test again.

**Example (a project digitizing vector maps from aerial images):** the viewer may still be a desktop GIS (V1-V12 by a
plugin like the reference listener) or a web map (V1 by a request endpoint, V3 by the page's own heartbeat, V8 by
clicks on features); the orthorectification and classification engines are command-line tools or scripts (E1-E10);
photogrammetry software is a model application (M1-M10: its project file or its scripting interface, a validate-only
alignment, results exported as images and point clouds).
