"""The Approve block's state: ONE function of the recorded events (Cowork Panel Table, rules R-S2 to R-S4).

No panel decides this by itself. The inputs are facts read from the events: when the step was approved (approval.json),
when it was approved ahead (approval_pending.json), the state of every block before the Approve, whether any result of
the step is newer than the approval (the register's built times), whether the panel is a reference view. The answer
is one of the table's `approve_states`, with the line the panel shows and whether the button is on.

Stale is never a stored flag: an approval is stale only when an event or dataset of the step is newer than it.
"""

STATES = ("not yet", "can approve", "approve ahead", "approved ahead", "approved ahead, waiting for your Accept",
          "approved ahead, counted", "approved", "approval stale", "reference")


def newer_than(t_approval, rows, slack_s=5):
    """'' when nothing of the step is newer than the approval, else why not (R-S2). rows: dicts with title, built
    (epoch s), state, why. A row 'out of date' counts: its input has a newer event. `t_approval` None = no approval."""
    if t_approval is None:
        return ""
    for r in rows or ():
        if r.get("state") == "out of date":
            return f"{r.get('title', '?')} is out of date ({r.get('why', '')})"
        if (r.get("built") or 0) > t_approval + slack_s:
            return f"{r.get('title', '?')} was built again after the approval"
    return ""


AI_STATES = ("todo", "ready_ai", "ai_wait", "running", "redo")


def approve_state(approved_at=None, approved_imported=False, pending_at=None, left=(), stale_why="",
                  reference=False):
    """-> dict(state, text, on, write): the Approve block's state (one of STATES), the line, whether the Approve
    button is on, and whether an approval made ahead is now to be written (counted).

    approved_at / pending_at: event times (any comparable, e.g. epoch s) or None. left: [(block id, block state,
    ai_may_do_it)] of every block before the Approve that is not 'done'. stale_why: '' or the reason from newer_than.
    """
    if pending_at is not None and (approved_at is None or pending_at > approved_at):
        ahead = True                              # the approval made ahead is the newest event: it replaces an older
        approved_at = None                        # (stale) one
    else:
        ahead = False
    if ahead:
        if not left:
            return dict(state="approved ahead, counted", on=False, write=True,
                        text="Approved by you; counted: every block before it is done")
        mine = [b for b, st, _ai in left if st in ("review", "waiting")]
        if mine:
            return dict(state="approved ahead, waiting for your Accept", on=False, write=False,
                        text=f"Approved by you; waiting for YOUR Accept of block{'s' if len(mine) > 1 else ''} "
                             f"{', '.join(mine)}: press Accept there and this turns green by itself")
        return dict(state="approved ahead", on=False, write=False,
                    text=f"Approved by you; counts once the AI agent has finished block"
                         f"{'s' if len(left) > 1 else ''} {', '.join(b for b, _s, _a in left)}")
    if reference:
        return dict(state="reference", on=False, write=False,
                    text="An approved step, opened to look back: 'Redo this step' to change it.")
    if approved_at is not None and not approved_imported:
        if stale_why:
            return dict(state="approval stale", on=not left, write=False, text=f"Approve again: {stale_why}")
        return dict(state="approved", on=False, write=False, text="Approved. 'Redo this step' to change it.")
    if not left:
        return dict(state="can approve", on=True, write=False,
                    text="Imported approval (from the earlier workflow): approve again on this panel when the "
                         "blocks above are green." if approved_at is not None else "")
    if all(ai and st in AI_STATES for _b, st, ai in left):
        return dict(state="approve ahead", on=True, write=False,
                    text=f"Block{'s' if len(left) > 1 else ''} {', '.join(b for b, _s, _a in left)} left to the AI "
                         "agent: approve now and the approval counts once it has finished.")
    wait = any(st in ("waiting", "review", "redo") for _b, st, _ai in left)
    return dict(state="not yet", on=False, write=False,
                text=f"Not yet: block{'s' if len(left) > 1 else ''} {', '.join(b for b, _s, _a in left)} not done"
                     + (" - waiting for you" if wait else ""))
