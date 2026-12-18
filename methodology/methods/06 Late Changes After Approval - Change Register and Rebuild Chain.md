# Late Changes After Approval — a Change Register and a Rebuild Chain

**For AI agents.** How a step-by-step workflow handles a decision changed **after** a step was approved, without
losing the approval, silently changing outputs or forgetting downstream work. Written 2026-12-06 from the Thung
Song DSM workflow.

---

## 1. The problem

Real work is not linear: a bridge is drawn in step 7 that belongs to step 2; a field answer changes a culvert;
the operator re-marks an item after approving. Each changes an earlier step's output and everything after it.
Without a mechanism, either approvals are thrown away (everything turns red) or outputs go stale unnoticed.

## 2. Two parts

| Part | Answers |
|---|---|
| **Rebuild chain** (`chain.json` per surface-building step) | is each output built from today's input **and today's decisions**? |
| **Change register** (`changes\register.json`) | which changes were made after approval, where, by whom, with what effect, and are they built yet? |

## 3. The rebuild chain

- **Links:** the steps in data order: (step, output file or "passes its input on", input step).
- **Stamp** (written by the builder when the output is written): `output` (path, size/time, checksum),
  `input` (the producing step's output checksum at build time), `decisions` (one **content** checksum per decision
  part: crossing marks, drawn corrections, building types, edits…).
- **State:** a step is out of date when its output changed without a stamp, its input is no longer the producing
  step's present output, a decision part's checksum differs from the stamp, or an earlier step is out of date.
  Steps that build no output pass their input on.
- **Count what changes the output, not the file.** Hash only the content that affects the output:
  - JSON decision files: only the decision fields (e.g. crossing marks), not timestamps;
  - a drawn corrections layer: its *effective* content (features recorded as "no effect" left out);
  - a detected list (dead ends): only the members that are burned into the output (others go to another product).
  Lesson: counting a whole dead-end list made the chain flip between rebuilds while the output did not change.
- **Every data input that is not a decision is a part too** (e.g. a canopy count used to grade channel beds).
  Lesson: missing it left the chain "current" after a recount; a status register comparing file times found it.
- A part added later is skipped for outputs built before it (recorded at the next build) — or, when the value at
  build time is known (a kept copy), record that value in the stamp so the chain sees the real change.

## 4. The change register

- **Entry:** `id` (C001…), `when`, `by`, `made_in` (the step where it was made), `belongs_to` (the step that owns it),
  `item`, `kind` (mark / drawn feature), `before`, `after`, `effect` (changes a decision / no effect / …), `state`
  (waiting / built / no effect), geometry, `fkey` (the feature's key + geometry hash for drawn features).
- **Sources:** a mark changed in a panel after approval; a decision taken in from QGIS after approval; a scan of
  drawn layers against a snapshot (content signatures in nanoseconds, including the GeoPackage `-wal` file).
- **No effect:** a change that changes nothing in the output (a bridge drawn on a crossing already a 2D bridge) is
  recorded "no effect"; the chain ignores it (effective checksum).
- **Window:** a timeline of changes with Undo (writes the old value back, also inside GeoPackages), a report with
  clips (the change in its state's colour, and after a rebuild where the output moved near it), "Show in QGIS / 3D".
- **After a rebuild:** waiting changes are marked built; effect areas and items touched are written as layers.

## 5. "Rebuild and return"

1. Snapshot of every step's items.
2. Run the builders in data order (each a panel job with a running marker the panels follow; one master log).
3. Compare: where the output changed (places, hectares), which items are new or changed since each step's approval
   — near a change they come back for a look; elsewhere approvals are kept.
4. The change register marks the waiting changes built.
5. Downstream work outside the chain (re-registering in the model, rerunning a test) is listed as owed by the status
   register until done.
6. If a detection after the rebuild changes a chain part again (a fixed point not yet reached), run once more; if it
   never settles, the part counts the wrong thing (see §3).

## 6. Operator's view

- The rebuild square ("R") next to each step shows waiting late changes; the step keeps its colour when only late
  decision changes are waiting.
- A "+N" badge on the step square for late changes that belong to it.
- The "Rebuild and return" strip is at the bottom of every panel, bright, in the same place.

## 7. Reference implementation

Thung Song (2026): `dsm\tools\chain.py`, `change_register.py`, `rerun_chain.py`, `rebuild_return.py`;
`dsm\docs\change_register.md`.
