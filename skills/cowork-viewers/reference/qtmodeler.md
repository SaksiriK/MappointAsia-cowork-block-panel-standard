# QT Modeler — point clips and markers

- **No "go to" from outside:** QT Modeler opens zoomed to what it loads. So cut what to show around the spot and
  open that file.
- **Clips:** 80 m of the classified points around an item (`clip_for_qtm`, named by the item's number); or a
  "spot" clip: 300 m of the DSM so far + the points (`view_bridge qtm-spot x y --label --step`); D6-type comparisons:
  our DSM + the contractor's DSM / DTM as points (surfaces as points: QT Modeler refused our DSM as a surface after
  point clouds in one window).
- **One clip window at a time:** remember the QT Modeler process id; close the previous clip window before opening
  the next (`close_qtm(pid)`).
- **Markers:** export items as CSV / KML; the operator imports them (Markers > Import Markers > from CSV) — the clip
  opened from an item carries the same number.
- **Full-cloud copies** for QT Modeler (e.g. 1-in-4 decimated `.qtc`) are built once in the data-check step.
- **Colours:** QT Modeler picks its own class colours per file; do not promise palette colours there.
- **Licence:** a trial licence may lapse — say so in the step's remarks; the 3D browser viewer is the fallback.
- In the viewer table, each layer's QT Modeler counterpart is "points + DSM at the spot" or "n/a: why".
