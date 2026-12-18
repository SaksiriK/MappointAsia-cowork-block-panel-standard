# X1 - Read the points: block rows (example workflow)

| Row | What | How | Why |
|---|---|---|---|
| X11 | block a builds the points | engine `ex_x1_read.py`, a build with seq "Make the points list", artifact `x1_points` | X2 is built on them |
| X12 | block a's state from the record | `file_check`: not run = todo; the source file newer than the output = redo; else done with the line | the panel never decides a state itself |
| X13 | block b, Approve, is the operator's alone | `approve_block`; "AI may do it" off | approval is a decision |

## Standard sections applied
§3 blocks (a build, b Approve), §3a builds (no bare run buttons), §6g buttons from the record through the table,
§7 checks: situation rows in `example\ex_situations.py`.

## Situation tests
EX-1 (todo), EX-2 (done, the count), EX-3 (redo after the source changed).

## As built (2026-12-18)
As the rows.
- 2026-12-18: block a's button is "Make the points list" (a label must carry a role: S8).
- 2026-12-18: the map's colour scale is said in its title (a colour bar was added at every redraw).
