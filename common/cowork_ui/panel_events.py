"""The panel watchdog's record (rules R-W1..R-W3, rows docs\\block_rows\\KIT_watchdog_rows.md; operator, 2026-12-10).

A panel appends one JSON line per event to `panel_events.jsonl` next to the step's `blocks_shown.json`:
  press   a button was pressed: its label, the states and the sequence's wanted button at that moment, and whether the
          press was the one the sequence wanted
  issue   the panel disagrees with itself (the sequence wants a button that is off or missing, a block waits for an AI
          agent that is not connected): written once when it starts
  clear   an issue that no longer holds
The watchdog (common\\status\\panel_watch.py) tails these files and tells the AI agent. It only reports: it never presses,
approves or changes a block's state.
"""
import json
import os
import time

FILE = "panel_events.jsonl"
ALIVE = "panel.alive"
ALIVE_S = 20                      # a heartbeat older than this: the panel is closed or stopped (R-W4)


def log(folder, kind, **kw):
    """Append one event (never raises: a log must not stop a panel)."""
    try:
        ev = dict(t=time.strftime("%Y-%m-%d %H:%M:%S"), kind=kind, **kw)
        with open(os.path.join(folder, FILE), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
    except OSError:
        pass


STARTED = time.time()             # when this process (the panel) started: R-W5 compares it with the code's changes


def beat(folder, step):
    """R-W4: the panel's heartbeat (pid, step, time, start), touched every few seconds while it is open."""
    try:
        with open(os.path.join(folder, ALIVE), "w", encoding="utf-8") as fh:
            json.dump(dict(pid=os.getpid(), step=step, t=time.time(), date=time.strftime("%Y-%m-%d %H:%M:%S"),
                           started=STARTED, started_date=time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(STARTED))), fh)
    except OSError:
        pass


def alive(folder, now=None):
    """(open?, info) from the heartbeat file: open when it was touched less than ALIVE_S ago."""
    try:
        d = json.load(open(os.path.join(folder, ALIVE), encoding="utf-8"))
    except (OSError, ValueError):
        return False, None
    return ((now or time.time()) - float(d.get("t", 0)) < ALIVE_S), d


def unbeat(folder):
    try:
        os.remove(os.path.join(folder, ALIVE))
    except OSError:
        pass


def register(top, after, folder, name):
    """R-W4 for any window (a step panel or an overview): an open event, a heartbeat every 5 s, a close event when the
    window is destroyed. top = the window, after = its after(ms, fn), folder = where its events go, name = its label."""
    log(folder, "open", step=name, pid=os.getpid())
    beat(folder, name)
    state = {"closed": False}

    def closed(e=None):
        if e is not None and e.widget is not top:
            return
        if not state["closed"]:
            state["closed"] = True
            log(folder, "close", step=name, pid=os.getpid())
            unbeat(folder)
    top.bind("<Destroy>", closed, add="+")

    def tick():
        if not state["closed"]:
            beat(folder, name)
            after(5000, tick)
    after(5000, tick)


def code_changes(root, since):
    """R-W5: [(path, mtime)] of the kit / panel code changed after `since` (a panel started at `since` runs the old
    version of them). Watches common\\cowork_ui, common\\status, common\\viewers, flood\\*.py, dsm\\tools\\*.py."""
    out = []
    try:                                         # the kit's folders and the project's workflow folders (SP2)
        import cowork_paths
        wfd = [os.path.relpath(d, root).replace(os.sep, "/") for d in cowork_paths.folders()]
    except Exception:  # noqa: BLE001
        wfd = []
    spots = [("common/cowork_ui", 0), ("common/status", 0), ("common/viewers", 0)] + [(w, 0) for w in wfd]
    for sub, _ in spots:
        d = os.path.join(root, *sub.split("/"))
        try:
            names = os.listdir(d)
        except OSError:
            continue
        for n in names:
            if n.endswith(".py") and n not in ("situations.py", "panel_watch.py"):
                p = os.path.join(d, n)
                try:
                    m = os.path.getmtime(p)
                except OSError:
                    continue
                if m > since + 2:
                    out.append((p, m))
    return sorted(out, key=lambda x: -x[1])


def issues(rows):
    """R-W2: what is wrong with the panel as drawn. rows = [dict(bid, st, gated, wanted, buttons=[(label, enabled)],
    connected)]. Returns {key: text}. A pure function of what the panel shows (situation F-W2)."""
    out = {}
    for r in rows:
        bid, st, w = r["bid"], r.get("st"), r.get("wanted")
        if r.get("gated"):
            continue
        if w and w != "Approve" and st in ("waiting", "review", "redo"):
            low = w.lower()
            hit = [(lab, on) for lab, on in r.get("buttons", ()) if str(lab).strip().lower().startswith(low)]
            if not hit:
                out[f"{bid}:missing:{w}"] = f"block {bid}: the sequence wants '{w}' but no such button is drawn"
            elif not any(on for _l, on in hit):
                out[f"{bid}:off:{w}"] = f"block {bid}: the sequence wants '{w}' but the button is off"
        if st in ("ai_wait", "ready_ai") and r.get("connected") is False and r.get("ai_ticked", True):
            out[f"{bid}:noagent"] = f"block {bid}: waits for the AI agent and none is connected"
    return out
