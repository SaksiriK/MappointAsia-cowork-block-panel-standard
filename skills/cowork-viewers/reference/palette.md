# Palette — one file, one meaning per colour

- File: `palette.json` in the shared code; helper `palette.load()`, `palette.rgb(hex)`.
- Keys (reference implementation): `channel` (blue, channels only), `channel_dropped`, `status` {yours,
  provisional, waiting, field, dropped} + `status_label`, `channel_style` (text), `height_scale` [[metres, colour]],
  `height_legend`, `change` {lowered_far, lowered_near, same, raised_near, raised_far}, `change_legend`,
  `height_above_ground_ramp`, `class_water`, `layer` {single-colour layer keys}.
- Consumers: the QGIS listener (env `COWORK_PALETTE`), the 3D server (manifest legends, vector colours), builders
  that bake point colours (rebuild after a colour change), panel pictures.
- Adding a colour: put it here first; check it does not reuse a reserved colour; regenerate the viewer table; its
  check lists colours used in viewer code but missing from the palette.
- Decide explicitly when a convention conflicts with a reservation (e.g. water depth in blues vs blue = channels).
