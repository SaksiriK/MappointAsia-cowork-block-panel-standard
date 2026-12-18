# Panel capabilities - what every panel and block offers (coverage table)

**Rule:** an improvement made for one panel or block is a requirement for every panel and block where it applies; a
change is finished when every row it touches is filled for every column with **yes**, **n/a (why)** or **missing
(planned where)**.

| Feature | Shared code | X1-X2 | Notes |
|---|---|---|---|
| Blocks a, b with "I do it" / "AI may do it" | `cowork_ui\step_panel.py` | yes | |
| Builds (engine runs, recorded) | `step_panel.py` `builds` | yes | |
| Buttons from the record through the rules table | `cowork_ui\rules_engine.py` | yes | |
| Show in QGIS | `viewers\` | n/a (no GIS layer in the example) | |
| 3D (Potree) | `viewers\potree_view.py` | n/a (no point cloud) | |
| Approve, the operator's alone | `step_panel.approve_block` | yes | |
