# Starting a new project: from nothing to the first approved Block (2026-12-22)

How an AI agent starts a new cowork workflow with an operator: a data product made in stages, where the operator
decides and the AI agent prepares, runs and explains. It comes before `Building a block panel.md` (how one Block is
built) and uses the rest of the standard.

**Read first:** `standard\Cowork AI Agent Operating Rules.md` (how you work with the operator),
`standard\Cowork Adapter Contracts.md` (what each tool must offer), `standard\Cowork Standard - Overview.md`.
**Start from:** the standard repository (the kit `common\`, this `methodology\`, the skills, and `example\`, the
smallest complete workflow: two Blocks on the kit).

**The order is the method.** Each phase ends with something the operator agrees to; nothing in a later phase is built
before the earlier one is agreed. The phases are short for a small project, but none is skipped. A worked sketch for a
different kind of project (digitizing vector maps from aerial images) runs through the phases at the end.

---

## Phase 0. Set up (half a day)

1. Clone the standard repository into the project folder (or add `common\` and `methodology\` as subtrees). The
   project keeps its own workflows beside them; it never edits the kit for a project's sake (Operating Rules 30).
2. Install the kit's environment (a Python with its packages) and run the kit's checks on `example\`
   (the repository README, "Try it"). They must pass before you build anything of your own: then a later failure is
   yours, not the kit's.
3. Open the example's panel and press through it once, as the operator would. You will build the same thing.

## Phase 1. The brief: ask the operator (one conversation, written down)

Ask in plain words, one subject at a time, and write the answers into `docs\project_brief.md`. Offer your
recommendation where you have one.

| Ask | Why it matters |
|---|---|
| **The product:** what is delivered at the end, to whom, in what format, at what accuracy | it decides the last Block and its checks |
| **The sources:** which data exists, where, in what format, its licence; which must be bought or fetched | the first Blocks, and the downloads to ask about |
| **The decisions that are theirs:** what they want to choose or check themselves (thresholds, classes, which items to keep) | each becomes a step with an Accept, a review list, or a choice with a recommendation |
| **What the AI agent may do:** decide by class, propose items, run engines; what must stay theirs | the "AI may do it" defaults and the operator-only blocks |
| **The tools:** which viewers and applications they have, know, or want; the machine (system, disk, internet) | the adapter cards (Phase 2) |
| **The language** of panels and reports; what the AI agent is called in reports | panel texts, report templates |
| **Done:** how they will know the product is right (a field check, a comparison, a client's acceptance) | the final checks |
| **Constraints:** budget for outside services, data that may not leave the machine, deadlines | what needs their OK before each send |
| **Several runs?** one product, or many scenarios run the same way later | engines must run headless and by scenario (E1) |

End the phase by reading the brief back to them and asking for their OK.

## Phase 2. The tools: one adapter card per tool

For each viewer, engine family, model application and the panel toolkit, fill in the adapter card
(`standard\Cowork Adapter Contracts.md` §5) in `docs\adapters\<tool>.md`: which contract items it meets and how,
which it cannot, and what replaces them. Run the contract's test where the tool is installed.

- A **MUST** item a tool cannot meet goes to the operator before work starts: another tool, a workaround, or a loss
  they accept.
- Where the reference adapters fit (a desktop GIS like the reference project's, a browser 3D viewer), reuse them; where
  they do not, write the adapter first and test it alone, before any Block uses it.
- Put each tool's manual in the project's manuals folder (Operating Rules 25).

## Phase 3. The chain of Blocks (a table, agreed before any code)

Write `docs\workflow_plan.md`: one row per Block, in the order the product is made.

| Column | What to write |
|---|---|
| Id and name | short ids in the order of the chain (the reference project used D0, D1 ... and N1, N2 ...; a step's number follows its place in the chain) |
| Purpose | one sentence: what it does and why the product needs it |
| Reads | the earlier results it starts from (cumulative building: the previous step's version, Panel Standard §3e) |
| Makes | its results (each becomes catalog entries in Phase 4) |
| The operator decides | the choices, the review lists, the Accepts, the Approve |
| The AI agent may do | by default; what stays the operator's |
| Checks | the numbers that tell whether it worked (OK / WARN / FAIL) |
| Shown in | the viewers, by layer (or "n/a: why") |
| Test first | the small test before a full run (one item, a small area, a short time) |

Rules for the chain:
- **Each Block's product is built on the one before, kept** (Panel Standard §3e). Two Blocks working in parallel from
  the same input is a fault; a Block added later goes into the chain and the next Block reads it.
- **A Block is one stage the operator approves as a whole;** inside it the steps a, b, c are what they do and accept
  in order. Prefer fewer Blocks with clear products to many small ones.
- **The first Block is the sources** (what came in, checked and shown), the last is the hand-over (the product
  written where it is used, with the operator's Register).
- Mark which Blocks need a model application or an outside service; their adapters come first.

Show the table to the operator with a picture of the chain, change it until they agree, and record the agreement.

## Phase 4. The catalog and the project's declaration

1. **The catalog** (the relationship table): one entry per result of every Block, with its inputs, who uses it and how
   it is rebuilt (Adapter Contracts E3). Write it now, for all Blocks, even those not built: it is what the status by
   lineage, the gating and the dependency audit read. Run the dependency audit on it (no loops, no input from a later
   Block).
2. **Copy `example\` to the workflow's folder** and rename: the step list (id, folder, name, what it does, panel
   script, milestone), the Workflow object, the StepDef module, the catalog module, the site file, the step pages.
3. **Declare it** in `cowork_project.json` (key, folder, modules, the keys that recognise its site file, its configs,
   `activation`: its buttons come from the rules table) and give it a `cowork_panel_table.json` for its rows: the code
   files of each Block (`rows_code`), agreed exceptions, and its own button labels (`role_labels`). The kit's purity
   check must still pass: no project id goes into `common\`.
4. **The operator's records:** the workflow's state file, the findings file, the handover folder, the reports folder.

## Phase 5. The overview, before any Block

Open the workflow's overview with every Block listed as "not built yet": the chain, the order, the owed actions
(empty), the link to each Block's page. Show it to the operator; it is the map of the work and their way into every
panel from now on. Fix the names and the order there, not later.

## Phase 6. One Block end to end

Build the first Block with `Building a block panel.md`, completely, before starting the second:
rows (with "Standard sections applied"), agreed → situation rows → the engine (E1-E6, run through the controller) →
the panel on the kit → the checks (Panel Table audit, situations, button dry run, dependency audit, code sync) → the
screen check by operating it → As built.

Then **work it with the operator for real:** they press through it on their data, you explain each step, and every
miss becomes a row and a check, not only a fix. It is approved only when they approve it.

What this Block teaches about the tools, the operator's style (`operator_style.md` in the step-builder skill) and the
standard is written down the same day; the next Blocks start from it.

## Phase 7. The other Blocks, one at a time

- In chain order; each starts from the approved result of the one before.
- **An improvement found in one Block is made in the kit and reaches every Block** (Operating Rules 29); decide each time
  whether it belongs to the project or the standard (rule 30), and update the standard the same turn.
- Run the dependency audit after every change to a Block's definition or the catalog, and before each approval.
- At each natural break, write a handover.

## Phase 8. Running the workflow

The operator runs it through the overview; you work by the Operating Rules (state from the status script, runs through
the controller, the request watchdog, findings recorded). A later correction to an approved Block goes through the
change register (method 06) and reruns what depends on it, never around it. For many scenarios, run the engines
headless through the controller, one scenario folder each.

## What goes back to the standard

At the end of each Block, list what was learned that holds for any project: a missing contract item, a rule, a check,
a panel element, a lesson about a kind of tool. It goes into the standard's documents and the kit (with its rows), and
to the standard repository when the operator asks to sync.

---

## Worked sketch: digitizing vector maps from aerial images

Not a design, only how the phases apply. The operator's brief: building footprints, roads and water bodies as vector
layers, from new aerial photographs, for a city's base map.

| Phase | What it gives here |
|---|---|
| 1 Brief | product: three vector layers, positional accuracy against control points; the operator decides the class list, checks each class, accepts the topology |
| 2 Tools | viewer: a desktop GIS (the reference listener fits) or a web map (its own adapter: request endpoint, heartbeat, click to decide); engines: orthorectification and classification as command-line tools; model application: the photogrammetry software, driven by its project file or scripting interface, with a validate-only alignment (M7) |
| 3 Chain | G0 sources (images, camera data, control points, the old map) → G1 orthorectification (alignment, ortho mosaic; checks: control point error) → G2 classification (training samples the operator marks, the AI agent's class proposal, the accuracy table the operator accepts) → G3 digitizing by layer (proposals by class; review lists by area; the operator's marks) → G4 topology and attributes (overlaps, gaps, slivers; checks by rule) → G5 hand-over (written into the city's database on the operator's Register) |
| 4 Catalog | mosaic ← images, camera, control; classes ← mosaic, samples; each layer ← classes, mosaic, the operator's marks; the checked layers ← the layers; the delivered map ← the checked layers |
| 6 First Block | G0 then G1: one image block first (test first), the control-point error shown on the map, the operator's Accept, then the mosaic |
| Cumulative | G3 reads G2's classes, G4 reads G3's layers; a late correction in G3 marks G4 and G5 out of date |
