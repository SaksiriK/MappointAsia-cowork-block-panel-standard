"""Which button needs the operator's attention (Cowork Look and Feel, "Attention").

2026-12-09, operator: "review the button and color usage in the panels and make it more relevant by putting dark
frame over the buttons that need attentions and use color changes like red means must do now. I am not getting
enough assistance from AI on what buttons are important." Agreed "as proposed":

    must do now   red fill, white bold text, thick black frame - one per panel: a result that went out of date or a
                  block to redo (later steps wait on it), or the Approve that the next steps wait for (Approve
                  keeps its bright green - green already means "press it" - with the thick black frame); the Next
                  line and the block's frame are red
    do this next  thick black frame on the button's own colour - the next button on the path in the open block;
                  the Next line is yellow, the block's frame black
    the AI agent  thick black frame on the button; the Next line (with the AI agent's reason) and the block's frame
                  are PURPLE - the AI agent points at a button (workflow CLI 'point'); purple says whose advice it is

The button's frame is a solid 3 px border (relief solid): on Windows, Tk does not draw a button's highlight colour.
    (normal)      as before;  greyed: not available now (the reason on hover / under the button)

The panel picks the target itself (StepBlocks.attention: the register's out-of-date rows, the block states, the
block's 'next' declaration) and shows it in the "Next:" line at the top of the blocks. Every block panel gets it
through StepBlocks; no project ids here.
"""
import json
import os
import re
import time

NOW = ("#d32f2f", "#ffffff", "#111111")       # red fill, white bold text, near-black frame
FRAME = "#111111"                             # do this next: near-black frame
AI = "#8e24aa"                                # the AI agent's pointer: purple frame (BTN["ai"] border)
APPROVE_NOW_FRAME = "#d32f2f"                 # Approve as the must-do: its green fill, a thick red frame
THICK = 3                                     # frame width (px) of a marked button (solid border, black)
LEVELS = {"now": "must do now", "next": "do this next", "ai": "the AI agent points here"}


# ---------------------------------------------------------------------------------------------- marking a button
def mark(w, level):
    """Mark a tk.Button (or an Approve box with .button) at a level ('now', 'next', 'ai'); None clears it."""
    b = getattr(w, "button", w)
    try:
        if not b.winfo_exists():
            return
        if not hasattr(b, "_attn_orig"):
            b._attn_orig = {k: b.cget(k) for k in ("bg", "fg", "font", "relief", "bd", "activebackground")}
        o = b._attn_orig
        approve = hasattr(w, "refresh") and w is not b           # the Approve widget keeps its own colours
        b.attn = level                                           # approve_widget reads it at each repaint
        if level is None:
            b.config(**({k: o[k] for k in ("relief", "bd")} if approve else o))
            return
        b.config(relief="solid", bd=THICK)
        if level == "now" and not approve:
            b.config(bg=NOW[0], fg=NOW[1], activebackground="#b71c1c", font=("Segoe UI", 9, "bold"))
        elif not approve:
            b.config(bg=o["bg"], fg=o["fg"], font=o["font"], activebackground=o["activebackground"])
    except Exception:  # noqa: BLE001 - attention never takes the panel down
        pass


def label_of(w):
    b = getattr(w, "button", w)
    try:
        return re.sub(r"^[^\w(]+", "", str(b.cget("text"))).strip()
    except Exception:  # noqa: BLE001
        return ""


def buttons_in(frame):
    """Every enabled, visible tk.Button (and Approve box) under a frame, in screen order."""
    out = []

    def walk(w):
        for c in w.winfo_children():
            if hasattr(c, "button") and hasattr(c, "refresh"):   # an Approve box
                out.append(c)
                continue
            if c.winfo_class() in ("Button", "Menubutton"):     # Menubutton: 'Mark all shown ▾' (kmenu)
                out.append(c)
            walk(c)
    try:
        walk(frame)
    except Exception:  # noqa: BLE001
        pass

    def usable(w):
        b = getattr(w, "button", w)
        try:
            return str(b.cget("state")) != "disabled" and b.winfo_ismapped()
        except Exception:  # noqa: BLE001
            return False
    return [w for w in out if usable(w)]


def find(buttons, wanted):
    """The first button whose label contains `wanted` (case and punctuation ignored)."""
    if not wanted:
        return None
    norm = lambda s: re.sub(r"[^a-z0-9 ]", "", s.lower())  # noqa: E731
    w_ = norm(wanted)
    for w in buttons:
        if w_ and w_ in norm(label_of(w)):
            return w
    return None


def quoted(text):
    """The button label quoted in a register 'how' / 'next' text: "F3 a 'Find the gauges'" -> 'Find the gauges'."""
    m = re.search(r"'([^']{3,})'", text or "")
    return m.group(1) if m else None


# ---------------------------------------------------------------------------------------------- the AI agent's pointers
def hints_path(agent_dir):
    return os.path.join(agent_dir, "pointers.json")


def hints(agent_dir):
    try:
        with open(hints_path(agent_dir), encoding="utf-8") as fh:
            return json.load(fh) or {}
    except (OSError, ValueError):
        return {}


def point(agent_dir, step, block, button, why):
    """The AI agent points at a button of a step's block (one pointer per step; replaced by the next)."""
    h = hints(agent_dir)
    h[step] = {"block": block, "button": button, "why": why, "date": time.strftime("%Y-%m-%d %H:%M")}
    _save(agent_dir, h)
    return h[step]


def unpoint(agent_dir, step):
    h = hints(agent_dir)
    gone = h.pop(step, None)
    _save(agent_dir, h)
    return gone


def _save(agent_dir, h):
    p = hints_path(agent_dir)
    with open(p + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(h, fh, indent=1, ensure_ascii=False)
    os.replace(p + ".tmp", p)
