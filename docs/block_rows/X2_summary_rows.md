# X2 - Summary: block rows (example workflow)

| Row | What | How | Why |
|---|---|---|---|
| X21 | block a builds the summary | engine `ex_x2_summary.py`, a build with seq "Make the summary", artifact `x2_summary` | the product |
| X22 | block a's state from the record | `file_check`: not run = todo; X1's points or X1's approval newer than the output = redo; else done with the line | the panel never decides a state itself |
| X23 | block b, Approve, is the operator's alone | `approve_block`; "AI may do it" off | approval is a decision |

## Standard sections applied
§3 blocks (a build, b Approve), §3a builds (no bare run buttons), §6g buttons from the record through the table,
§7 checks: situation rows in `example\ex_situations.py`.

## Situation tests
EX-4 (redo when X1 is approved again), EX-5 (Approve is the operator's).

## As built (2026-12-18)
As the rows.
- 2026-12-18: unchanged (ex_steps.py changed for X1 only).
- 2026-12-18 (later): unchanged by the X1 map fix in ex_steps.py.
