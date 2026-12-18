# Example workflow - operator manual

The operator decides; the AI agent prepares, runs and explains. Open the overview:
`python example\ex_workflow.py --config example\site\site.json` (or a step's panel with `example\ex_panel.py`).

## X1 - Read the points
Block a reads the source points (you may tick "AI may do it"); look at the map, accept; block b, Approve, is yours.

## X2 - Summary
Opens fully once X1 is approved. Block a makes the summary; accept; approve in block b. When X1 is read or approved
again, X2 turns "needs redo" and its block a red: make the summary again.
