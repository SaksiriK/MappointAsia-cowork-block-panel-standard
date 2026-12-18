r"""
The cowork look and feel, written from the code (2026-12-09, operator: "we are also developing a standard of panels
relationships and look and feel to be used for future development of cowork projects").

The colours and faces of every panel live in the shared code; this writes them as the standard's look-and-feel
specification, so the document can never drift from what the panels draw:

    panel_common.BTN            the colour of a button = its job
    panel_common.StepBlocks.COL the colour of a block = its state
    approve_widget              the Approve button (green / blue / grey)
    panel_common.STATUS_BG      check rows (OK / WARN / MISSING / INFO)
    panel_common.SEQ_COL        the sequence row (every step's presses in order, §6c)
    viewer_actions.BUILD_COL / BUILD_BOX, report_review.LINE_COL   builds and the review's line
    palette.json                one palette for QGIS and the 3D viewer (status of decisions, channels, height scales)

    python common\checks\look_and_feel.py            writes methodology\standard\Cowork Look and Feel.md
    python common\checks\look_and_feel.py --check    exit 1 when the written document is not what the code draws
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import cowork_paths  # noqa: E402

OUT = os.path.join(cowork_paths.STANDARD, "Cowork Look and Feel.md")


def sw(h):
    return f"`{h}`"


def build():
    cowork_paths.setup(dsm=False)
    from cowork_ui import panel_common as pc
    from cowork_ui import approve_widget as aw
    from cowork_ui import attention as at
    from cowork_ui import palette
    P = palette.load()
    L = ["# Cowork Look and Feel - the colours and faces of every cowork panel", "",
         "**Generated from the shared code** (`common\\checks\\look_and_feel.py`); do not edit by hand. Change the code "
         "(`common\\cowork_ui\\`), then run the script: the panels and this document stay the same. Part of the "
         "Cowork Standard (see `Cowork Standard - Overview.md`); the layout and behaviour are in "
         "`Cowork Panel Standard.md`.", "",
         "**Goes with the Cowork Panel Table** (`Cowork Panel Table.md`, 2026-12-10): the table says what every Block "
         "and step must have, the button roles and which buttons are active and framed in each state; this document "
         "says how they look. Together they are the panel standard.", "",
         "## Principles", "",
         "- **A colour means one thing everywhere.** A button's colour is its job; a block's colour is its state; a "
         "decision's colour is the same in the panel, in QGIS and in the 3D viewer. **So is every feature's colour** "
         "(a class, a status, a layer): one entry in `palette.json`, read by the panel map, the QGIS style and the 3D "
         "viewer; where a viewer cannot show it, the table says why (operator, 2026-12-12).",
         "- **Blue is for water.** Channels are blue on every map and in 3D; the height scales leave blue out.",
         "- **The one action that matters stands out.** Approve is the only bright, filled button; everything else "
         "is pale with a coloured border. On top of that, **one** button per panel carries the attention mark: "
         "red = must do now, black frame = do this next, purple line = the AI agent points (see Attention).",
         "- **Grey means not now, and says why.** A disabled control has its reason beside it.",
         "- **Faces:** Segoe UI; titles 10-11 pt bold, body 9-10 pt, reasons 8 pt grey.", "",
         "## Block states (`StepBlocks.COL`)", "",
         "| State | Bar | Light | Text | Label |", "|---|---|---|---|---|"]
    for k, (bar, light, dark, label) in pc.StepBlocks.COL.items():
        L.append(f"| `{k}` | {sw(bar)} | {sw(light)} | {sw(dark)} | {label} |")
    pal = getattr(pc, "PALETTE", None)
    L += ["", "Provisional (decisions still the rule's or the AI agent's): purple "
          f"{sw(P['status']['provisional'])}. Reference mode (an approved step opened to look back): grey band "
          f"{sw(pc.GREY)}; needs redo: orange band `#fdae6b`; working: `#dbe9f6`.", "",
          "## Buttons: the colour is the job (`panel_common.BTN`)", "",
          "| Kind | Background | Text | Border | Used for |", "|---|---|---|---|---|"]
    uses = {k: v for k, v in getattr(pc, "BTN_KEY", [])}
    import inspect
    src = inspect.getsource(pc)
    for k, (bg, fg, bd) in pc.BTN.items():
        line = next((ln for ln in src.splitlines() if ln.strip().startswith(f'"{k}": (')), "")
        tail = line.split("),", 1)[1] if ")," in line else ""
        note = tail.split("#", 1)[1].strip() if "#" in tail else uses.get(k, "")
        L.append(f"| `{k}` | {sw(bg)} | {sw(fg)} | {sw(bd)} | {note} |")
    L += ["", "## The Approve button (`approve_widget`)", "",
          "| Look | Background | Text | Border | When |", "|---|---|---|---|---|",
          f"| bright green | {sw(aw.APPROVE_ON[0])} | {sw(aw.APPROVE_ON[1])} bold | {sw(aw.APPROVE_ON[2])} | it can be "
          "pressed now |",
          f"| bright blue | {sw(aw.APPROVE_AI[0])} | {sw(aw.APPROVE_AI[1])} bold | {sw(aw.APPROVE_AI[2])} | the "
          "blocks left are the AI agent's: approve ahead, it counts when they are done |",
          f"| grey | {sw(aw.APPROVE_OFF[0])} | {sw(aw.APPROVE_OFF[1])} | {sw(aw.APPROVE_OFF[2])} | not yet; the "
          "reason is written under it |", "",
          "Text \"✔  Approve <step>\", Segoe UI 10 bold, flat, 16 px side padding; the reason under it in 8 pt.", "",
          "## Attention: the button to press now (`attention.py`)", "",
          "| Level | Button | Frame | Next line / block frame | When |", "|---|---|---|---|---|",
          f"| must do now | {sw(at.NOW[0])} fill, {sw(at.NOW[1])} bold | {sw(at.NOW[2])} {at.THICK} px solid | "
          f"{sw(at.NOW[0])} | out of date / redo, the Approve the next steps wait for, Redo this step |",
          f"| do this next | its own colour | {sw(at.FRAME)} {at.THICK} px solid | #fff4c2 line, "
          f"{sw(at.FRAME)} frame | the next button on the path |",
          f"| the AI agent points | its own colour | {sw(at.FRAME)} {at.THICK} px solid | {sw(at.AI)} | the AI "
          "agent's pointer, with its reason |", "",
          "One target per panel, at most one red. The Next line sits under the block count; a click opens the block.",
          "",
          "**\"AI may do it\": the click sequence** (`StepBlocks._ai_sequence`, 2026-12-09). A block with \"AI may do it\" "
          "ticked (not done, not Approve) shows above its buttons, on #f6f0fb with a #d9c3ea line: **With the AI "
          "agent: ① " + pc.StepBlocks.AI_STEPS[0] + " → ② " + pc.StepBlocks.AI_STEPS[1] + " → ③ " +
          pc.StepBlocks.AI_STEPS[2] + "**. The current step is #fff4c2 with a 2 px black frame, earlier ones are "
          "ticked (✓, grey). The attention follows: ① framed (red when the block is to redo), ③ frames Accept.",
          "",
          "## The sequence row (`panel_common.SEQ_COL`, Cowork Panel Standard §6c)", "",
          "Every step's presses in order (builds, then report, review, Accept, Approve); the AI agent's clicks "
          "use the same row.", "", "| Role | Colour |", "|---|---|"]
    for k, v in pc.SEQ_COL.items():
        L.append(f"| {k} | {sw(v)} |")
    import viewer_actions as va
    from cowork_ui import report_review as rr
    L += ["", "## Builds (`viewer_actions.BUILD_COL`, `BUILD_BOX`, standard §3a)", "",
          "| State | Text | Background | Label |", "|---|---|---|---|"]
    for k, (fg, bg, lab) in va.BUILD_COL.items():
        L.append(f"| {k} | {sw(fg)} | {sw(bg)} | {lab} |")
    L += ["", "| Part | Colour |", "|---|---|"] + [f"| {k} | {sw(v)} |" for k, v in va.BUILD_BOX.items()]
    L += ["", "## The review's line (`report_review.LINE_COL`, T8)", "", "| State | Colour |", "|---|---|"]
    L += [f"| {k} | {sw(v)} |" for k, v in rr.LINE_COL.items()]
    L += ["", "## Check rows (`STATUS_BG`)", "", "| Status | Background |", "|---|---|"]
    for k, v in pc.STATUS_BG.items():
        L.append(f"| {k} | {sw(v)} |")
    L += ["", "## Maps and 3D: one palette (`palette.json`)", "",
          f"Channels {sw(P['channel'])} (dropped {sw(P['channel_dropped'])}).", "",
          "| Decision status | Colour | Meaning |", "|---|---|---|"]
    for k, v in P["status"].items():
        L.append(f"| `{k}` | {sw(v)} | {P.get('status_label', {}).get(k, '')} |")
    if P.get("channel_style"):
        L += ["", "| Channel line | Style |", "|---|---|"]
        for k, v in P["channel_style"].items():
            L.append(f"| `{k}` | {v} |")
    for key in [k for k in P if k.endswith("_scale")]:
        L += ["", f"**{key.replace('_', ' ')}:** " + " → ".join(f"{a:g} {sw(c)}" for a, c in P[key])]
    L += ["", "## What a block says when it cannot run, and surface colours (2026-12-14)", "",
          "- **A refused build** (the register says an input is not current): its run buttons are grey and the line under it "
          "says \"Blocked by another step: <what> (step X). Nothing to do in this block.\" or \"Waits for an earlier block: <why>\". "
          "Never a button that answers \"Not yet\" after the press (standard 6e).",
          "- **Surface layers** (QGIS and the step map): the step's own surface on top of the rasters, terrain ramp; blue is for "
          "channels only; decisions: AI agent purple, operator green, waiting amber, field red, kept grey.",
          "- **Classes of a surface step** (one colour per class, named in the legend with its count): buildings solid brown "
          "`#8d6e63`, open teal `#26a69a`, ignored grey `#bdbdbd`; anomalies: hole orange `#ef6c00`, false pit amber `#ffb300`, "
          "real hollow teal `#26a69a`, in a channel grey `#9e9e9e`, wide flat light teal `#80cbc4`, spike brown `#8d6e63`, "
          "no ground red `#c62828`; a building over a channel outlined amber `#ffb300`.",
          "- **The map follows the block** the operator opened last (one picture per block, standard 3c)."]
    L += ["", "## Using it in a new project", "",
          "Import the shared base (`common\\cowork_ui\\`): `kbutton(parent, text, kind, cmd)` for every button "
          "(pick the kind by its job), `approve_button(...)` for Approve, `StepBlocks` for the blocks, "
          "`palette.load()` for map and 3D styles. A new kind of job gets a new `BTN` entry (and a line in "
          "`BTN_KEY`), never a one-off colour in a panel; then run this script.", ""]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    text = build()
    if a.check:
        try:
            cur = open(a.out, encoding="utf-8").read().replace("\r\n", "\n")
        except OSError:
            cur = ""
        ok = cur == text
        print("look and feel: " + ("the document matches the code" if ok else "OUT OF DATE: run look_and_feel.py"))
        sys.exit(0 if ok else 1)
    open(a.out, "w", encoding="utf-8", newline="\r\n").write(text)
    print("written", a.out)


if __name__ == "__main__":
    main()
