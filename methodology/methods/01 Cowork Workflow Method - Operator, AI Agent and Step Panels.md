# Cowork Workflow Method — an Operator, an AI Agent and Step Panels

**For AI agents.** How to build and run a "cowork" process: a data product (a terrain model, a flood model, a
survey, an analysis) made step by step by a human operator and an AI agent together, inside the industry
applications the operator already trusts (QGIS, a point-cloud viewer, a hydraulic model). Written 2026-12-06 from
the Thung Song city DSM workflow (steps D0–D9) and its flood workflow (F1–F7). Companion documents:
"02 Shared State and Synchronization Method" (the mechanism) and "13 Quality Gates for Multi-Panel Tools".

---

## 1. When to use this method

Use it when all of these hold:
- the product is built in **several dependent steps** (each step's output is the next step's input);
- many **items need a human judgement** (is this a building, is this crossing a culvert, keep this pond?);
- the operator works in **GIS / 3D / modelling applications**, not in code;
- the work runs over **days or weeks** and must survive interruptions, reruns and late corrections;
- an AI agent can do much of the running and suggesting, but **must not decide** for the operator.

Do not use it for a one-off script or a single analysis with no human decisions.

## 2. Roles

| Role | Does | Never does |
|---|---|---|
| **Operator** | decides every item that matters; approves each step; draws in QGIS; looks in the viewers; works in the modelling application's GUI where only the GUI can do it | — |
| **AI agent** | runs the tools; prepares a recommendation with its reason; works on request; marks items **provisionally**; explains results in plain words; keeps the records and the documents; **leads** steps that need specialist know-how the operator does not have (e.g. testing the product in the hydraulic model) | approve a step; edit source data; drive an application's window (click / type in QGIS, HEC-RAS…) unless explicitly allowed; decide for the operator |
| **Panels** (small desktop windows, e.g. Python/tkinter) | show where the work stands; enforce the order; carry every decision to files | keep state only in memory |
| **Industry apps** | QGIS (maps, drawing, deciding by right-click), point-cloud viewers (QT Modeler, Potree), the model (HEC-RAS / RAS Mapper) | — |

## 3. Principles (keep all of them)

1. **The operator decides.** Every step opens with the recommendation applied and its reason shown; the operator
   accepts, changes or rejects. Nothing is approved for them.
2. **Source data is read-only.** Every fix is a row in an edit layer or a decision file applied to a copy.
3. **Strict order, visible state.** Steps run in order (a step opens for work only when the one before is approved
   or provisionally accepted); blocks inside a step run in order. State is in files, never only in a panel.
4. **One colour language** everywhere (see §5).
5. **Every decision is recorded and replayable:** who, when, what, why. Decisions made after approval go into a
   change register and a rebuild chain, never silently into the output.
6. **The AI agent works on request** (or within a permission the operator gave), shows its work live, and its
   marks are provisional until accepted.
7. **One improvement → every panel where it applies.** Shared code first; coverage tables checked after every
   change.
8. **Document the same day:** findings and decisions in a handover file; the method in method documents.
9. **A step is tested without later steps' data** (e.g. a terrain is tested with synthetic rain, not with the
   flood scenario that comes later).

## 4. Structure of a cowork project

The panel's required layout, block contract, viewers and acceptance checklist are a **standard**: the Cowork Panel Standard
(`methodology\standard\Cowork Panel Standard.md`, the only copy). Follow it; this section only sketches it.

```
START <workflow>.bat ─► overview panel: the steps as squares with block letters underneath, the step list,
                         the AI agent's requests and activity, "Changes (all steps)", "Owed actions (N)"
                          │
                          ▼
                     step panel: blocks a, b, c … each with
                        - a colour for where it stands and a one-line result
                        - ticks "I do it" / "AI may do it" (and "(recommended)" where the AI should lead)
                        - when opened: why this block, what it gives the next steps, its tools
                        - "Ask the AI agent to do it / to check it" / "Stop the AI agent on this"
                        - "Mark done" (manual blocks) — the last block is always "Approve" (operator only)
                      + a console that follows the AI agent's work live
                      + a review list (the step's doubtful items, with order, filters, positions)
                      + a bottom strip: "Rebuild and return" (bright, same place in every panel)
```

Typical block pattern of a step: **a. run** (the engine) → **b. review** (the doubtful items: the operator marks
each, in the panel or in QGIS) → **c. approve**. Steps with modelling work add blocks that open the modelling
application with an instruction card.

## 5. The colour language

| Colour | Meaning (squares, blocks, list rows) |
|---|---|
| grey | not started |
| blue | running |
| orange / amber | waiting for you (a block to do, an item to look at, the AI agent's result to accept) |
| red | redo (the output is out of date, or a check failed) |
| purple | provisional (decided by a rule or the AI agent, not yet accepted by the operator) |
| green | fully yours: done and accepted |

The step square shows the weakest of its status, its blocks and its rebuild state. A "+N" badge shows late
changes belonging to the step.

## 6. How a step is worked (the operator's view)

1. Open the step from the overview (work mode when it is the next step; reference mode to look back).
2. Block a: run it yourself, or tick "AI may do it" and press "Ask the AI agent to do it". The console shows the
   agent's work.
3. Block b: the review list. Each item shows why it is listed and the suggestion (★). Decide in the panel, or in
   QGIS by right-click on the item (the same choices). Look in 3D / QT Modeler from the item's buttons.
4. "Accept provisionally" is possible when the operator wants to go on with the AI's marks and check later; the
   step shows purple.
5. Approve (the last block). The approval records whether the recommendation was followed or changed.
6. A later correction (after approval) is recorded in the change register; "Rebuild and return" rebuilds and
   brings back only the items new or changed near the change.

## 7. How the AI agent works inside it

- **Requests** arrive as files (`agent\requests\<id>.json`: step, block, action, note, status queued). A session
  of the agent runs a watcher that sees new requests, marks them working, runs the tools, writes the result and
  logs to `activity.jsonl`. The panel's console follows the log.
- **Heartbeat:** the watcher touches `agent\agent.alive`; the overview shows "AI agent connected" when it is fresh.
  Re-arm the watcher when it times out.
- **Provisional marks:** the agent writes `ai_mark` / `ai_marks.json` with a reason; the operator's mark always
  wins; "Agree with the AI" copies a suggestion into the operator's mark explicitly.
- **Where the AI leads** (block option `ai_recommended`): a yellow "Recommended: let the AI agent do it" banner;
  the agent sets parameters, runs, explains; the operator decides the resulting items and approves. Before
  starting the agent says what it will run, how long it takes and why.
- **Before any outward or hard-to-reverse action** (deleting, committing, running a long model, closing an app)
  the agent asks; it never approves.

## 8. Building a new cowork process — checklist

1. **Cut the product into steps** (D0…Dn / F1…Fn): for each step its input, its output (an artifact), the decisions
   that shape the output, and who looks at what in which application. Write it as a short design note and get the
   operator's agreement before coding.
2. **Site config** (`sites\<site>\<x>_site.json`): every path, the CRS, application locations. No path in code.
3. **Shared state first** (see document 02): palette, status register catalog, viewer bridge + named styles,
   review lists.
4. **A workflow definition** on the shared engine: the step table and the hooks (palette, tile state,
   provisional, owed actions, changes window).
5. **Each step a panel of blocks**; review lists for item decisions; viewer buttons from the shared code.
6. **Chain and registers:** stamp each output with its input and decision checksums; add every artifact to the
   status register; late changes to the change register.
7. **Tables before panels (section 11):** the relationship table and the interface rules table are agreed with the
   operator before panel code; the panel only looks them up.
8. **Quality gates:** the situation test, the coverage checks (document 13) and the dependency audit after every
   change.
9. **Test on a scratch copy** before touching real decisions; check panels on screen before telling the operator
   something works.
10. **Handover** written the same day.

## 9. Lessons (from the Thung Song build)

- Build the shared state (palette, status register, viewer bridge, review lists) **before** the panels; building
  them later meant revisiting every panel several times.
- An operator rarely knows run times or test procedures of a numerical model: the AI agent must lead those parts
  and bring only decisions.
- A long session degrades: hand over to a fresh session at a natural break, with a written handover.
- Leftover background loops can lock folders on Windows: every watcher needs a self-exit.
- Never write temporary files into the project; use a scratch folder.

## 10. Worked example

Thung Song (southern Thailand), city DSM workflow D0 data check → D1 point classes → D2 ground and drainage → D3
building footprints → D4 building volumes → D5 hydro-enforcement check → D6 assemble the DSM → D7 HEC-RAS terrain →
D8 terrain test in HEC-RAS → D9 field survey; then the flood workflow F1 watershed → F2 frontier lines → F3 rain →
F4a mountain ground → F4 mountain model → F5 city boundary conditions → F6a city DSM (the D workflow) → F6b city
geometry → F6 city run → F7 results. Reference implementation (2026): `E:\HECRAS projects\thung_song\` —
`common\cowork_ui\` (engine, panels, overview, palette), `dsm\tools\` (steps, viewers, registers).

## 11. The table method: panels are the interface of the tables (2026-12-10)

Agreed with the operator after a day of "random" panel errors. Each error was a place where code decided a state by
itself instead of reading it from the tables:
- a step's own file check made a step red while the register said current;
- an approval made ahead waited for "no approval at all" and locked Approve;
- the overview used the order of approvals while the panels used lineage;
- the AI agent pointed at a button from memory, and the button was not there.

The operator's words: the panels "are just physical interface of the table run status for blocks and steps"; "have
concrete table reference rather than leaving it to your thinking and memory".

**Words.** The operator calls the boxes of the main diagram (F0, F1, ... / D0, D1, ...) **Blocks**, and a, b, c...
inside a Block's panel **steps**. In the code and the older documents it is the other way round ("steps" F0...,
"blocks" a, b...). Use the operator's words with the operator; renaming the code and documents is a planned change.

**Four tables, one interface:**

| Table | Holds | Who writes it |
|---|---|---|
| 1. **Relationship table** (catalog) | every result: the Block and step that make it, its inputs, its users, how to rebuild it | the developer, with the operator's agreement, before any code |
| 2. **Event table** (lineage) | every build, approval and set-aside, with the versions of the inputs it started from | the code that builds (the controller records it) |
| 3. **State table** (derived) | for each step and Block: one state and its reason | one function only, from tables 1 and 2 |
| 4. **Interface rules table** | for each state: colour and label, which button roles are active, which button is framed and how, the Next line | the developer, with the operator's agreement; the panel only looks it up |

**Rules:**
1. **One state function.** The panels, the overview, the audit and the AI agent's commands all read the same state.
   A step's own check (files, logs) may add a detail line; it never sets the colour against the register.
2. **Every button has a role** (run, look, accept, send back, ask the AI agent, rerun, approve, redo the Block...). Its
   active / framed state comes from table 4 by role, never from code written for that button.
3. **Development order:**
   1. A new behaviour is first a row or a column in table 1 or 4, agreed with the operator.
   2. Then a row in the situation test.
   3. Then the code, which reads the tables.
4. **"Panel ready"** means the situation test, the capability check and the dependency audit pass; their results
   are reported to the operator in plain words. Not a judgement of the developer.
5. **What stays judgement:** the content - what a result means, what to suggest, which storm to run. Activation,
   colour and framing never are.

**The situation test** plays every row of table 4 on every panel. It builds each panel off-screen on a copy of the
Block's folder, puts it in that state and compares what it shows with the table. A button with no role, or a state
with no row, fails. Test lesson: a panel built in a hidden or too small window draws nothing, and every button
looks "not there"; show the test window, large enough, inside the panel's own scrolling frame.

Thung Song status (2026-12-15):
- tables 1-2 exist (`status.db`) and are audited (`audit_dependencies.py`);
- table 3 is one state function (the rules engine, `common\cowork_ui\rules_engine.py`), read by the panels, the
  overview, the audit and the AI agent's commands;
- table 4 and the elements every Block (B1-B15) and step (S1-S14) must have are the **Cowork Panel Table**
  (`common\cowork_ui\panel_table.json`, readable as `methodology\standard\Cowork Panel Table.md`, audited per Block by
  `common\checks\panel_table.py audit`);
- every Block has a rows document (`docs\block_rows\`), agreed before the code and "as built" after (B12, B14);
- **one source for button states** (Panel Standard §6g, operator 2026-12-15): every action writes the record and only
  the rules engine's activation sets a button; on for the flood panels, the network-first panels after their dry run;
- the situation test is played by hidden panels (the activation dry run, probes per step); the one tool over every
  state of every panel is still to be built.
The procedure that puts this together: `methodology\Building a block panel.md`.

## Lifting shared code out of a working workflow (learned 2026-12-06, Thung Song Phase 2)
- Move each shared module to `common\<area>\` and leave a **forwarding stub** of the same name where it was: the
  stub runs the shared file under its own module name (`importlib.util.spec_from_file_location(stub_name, real)`,
  `sys.modules[stub_name] = mod`), so `import x` and `python old\path\x.py` keep working and there is one module
  object. As a script, set `mod.__spec__ = None`, or multiprocessing workers cannot find the main module and hang.
- One path helper (`cowork_paths.setup()`): the shared folders first on `sys.path`, the old workflow's folder
  last (for its lazy, workflow-specific imports); `script(name)` resolves a script's real file for subprocesses.
- Before a move loop, check which files git tracks (`git ls-files`): `git mv` refuses an untracked file and a loop
  that then writes the stub overwrites the original. If it happens, a file can be rebuilt from the session records
  (Write + patch scripts replayed) and verified against `__pycache__` (source size + identical code object).
- Gate after every move: the workflow's own audit, chain, status register and capability checks must give the
  same result as before the move.
- A generic block panel (`step_panel.py`) with a few block kinds - run, card (another program + "Open in
  <app>"), link (another workflow's product, changed since taken?), review (item list shared with QGIS), approve -
  lets a second workflow's steps be described as data (one StepDef per step).

## Discovery runs: finding what causes an error in the data (operator, 2026-12-11)

**This is not part of the workflow.** A workflow step is built, run and approved by the operator in its panel. A
discovery run is the way to find out *why* a step's data fails in the industry application, when the application's
own error list does not say. Nothing it makes is a result, an approval or a step output.

- **When:** the application rejects the data (for HEC-RAS: the geometry preprocessor stops on a mesh or structure
  error) and the cause is not clear from the message. Doing it by hand each round (build, open the application,
  click, save the error text) is slow; the AI agent may run the application itself, headless, in a loop.
- **The AI agent proposes it when this happens,** says what it would run, how often and why, and waits for the
  operator's OK in chat. The OK covers the named runs only (for example: preprocess only, on a test plan, test
  geometries g19 onward, never the full run). It does not carry over to other runs.
- **How:** work on copies (test geometries and a test plan, never the study's own plan or geometry); change one thing
  per round (bisect: halve the set that fails); run the smallest thing that shows the error (HEC-RAS: preprocessor
  only, `Run UNet=0`, `Run PostProcess=0` in the test plan, `Ras.exe -c` on that plan, error list in
  `<plan>.data_errors.txt`, about 20 s for a failing round); keep the application closed for the operator meanwhile;
  read the errors and the output files, not the screen.
- **Record:** every round (what was in it, the error, the verdict) in `pipeline\FINDINGS.md`. When the cause is
  found, the fix goes into the tool that makes the data and into the step's checks; the test copies are removed
  with the operator's OK.
- **Example (2026-12-11):** a city geometry with 83 structures failed with "1 cell(s) with more than 8 sides" and
  every bridge flagged. Rounds with subsets of the bridges, no breaklines, boundary lines fitted to the perimeter,
  separated the cause in a few minutes each.
