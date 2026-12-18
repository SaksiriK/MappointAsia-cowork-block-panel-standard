"""The Approve button of every cowork panel (standard: Cowork Panel Standard, "The Approve button").

2026-12-09, operator: "make Approve button stand out with brighter color for all panels. Make it active only if it
can be clicked on, OTW gray out. If possible to be clicked on with AI finishing up prior steps, then make it active."

    bright green, white bold   it can be pressed now
    bright blue, white bold    it can be pressed now; the blocks left are the AI agent's - the approval counts once
                               it has finished them
    grey                       not yet; the reason is written under the button

Standalone (tkinter only), so the earlier single-window panels use it too; the block panels use
panel_common.approve_button, which adds the blocks' gate on top of this.
"""
import tkinter as tk

APPROVE_ON = ("#16a34a", "#ffffff", "#0f7a37")       # bright green, white bold text
APPROVE_AI = ("#0ea5e9", "#ffffff", "#0369a1")       # bright blue: approve now, the AI agent finishes the rest
APPROVE_OFF = ("#d9d9d9", "#8c8c8c", "#c4c4c4")      # grey: not yet



def _attention():
    """attention.py, whether this module was imported as cowork_ui.<name> or on its own (older panels)."""
    try:
        from cowork_ui import attention
    except ImportError:
        import attention
    return attention

def button(parent, text, command, can=None, every_ms=1500, side=None, padx=4):
    """A frame with the Approve button and its reason line; returns the frame (.button, .refresh()).
    can() -> (ok, why): ok True / "ai" / False. command(ok) runs on a click only when can() allows it at that moment
    (a command without an argument is called without one)."""
    import inspect
    try:
        takes_ok = len(inspect.signature(command).parameters) >= 1
    except (TypeError, ValueError):
        takes_ok = False
    box = tk.Frame(parent)
    b = tk.Button(box, text="✔  " + text, relief="flat", bd=0, highlightthickness=2, padx=16, pady=5,
                  font=("Segoe UI", 10, "bold"), cursor="hand2")
    b.pack(anchor="w")
    why_l = tk.Label(box, text="", fg="#666", font=("Segoe UI", 8), wraplength=560, justify="left")
    why_l.pack(anchor="w")
    box.button, box.why = b, why_l
    state = {"ok": False}

    def check():
        try:
            return can() if can else (True, "")
        except Exception as ex:  # noqa: BLE001 - the button never takes the panel down
            return False, f"(could not check: {ex})"

    def show():
        ok, why = check()
        state["ok"] = ok
        bg, fg, bd = APPROVE_AI if ok == "ai" else (APPROVE_ON if ok else APPROVE_OFF)
        b.config(state="normal" if ok else "disabled", bg=bg, fg=fg, activebackground=bd, activeforeground="#fff",
                 disabledforeground=fg, highlightbackground=bd, highlightcolor=bd, cursor="hand2" if ok else "arrow")
        attn = getattr(b, "attn", None) if ok else None   # 2026-12-09: the attention frame survives the repaint
        b.config(relief="solid" if attn else "flat", bd=_attention().THICK if attn else 0)
        why_l.config(text=why or "", fg="#0369a1" if ok == "ai" else "#666")
        if not why:
            why_l.pack_forget()
        elif not why_l.winfo_ismapped():
            why_l.pack(anchor="w")

    def loop():
        try:
            if not b.winfo_exists():
                return
            show()
            b.after(every_ms, loop)
        except tk.TclError:
            pass

    def click():
        show()
        if not state["ok"]:
            return
        if takes_ok:
            command(state["ok"])
        else:
            command()
        show()
    b.config(command=click)
    box.refresh = show
    if side:
        box.pack(side=side, anchor="w", padx=padx, pady=2)
    show()
    b.after(every_ms, loop)
    return box
