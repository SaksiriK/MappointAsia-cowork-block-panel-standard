"""The panel watchdog (rules R-W1..R-W3, rows docs\\block_rows\\KIT_watchdog_rows.md; operator, 2026-12-10).

    python common\\status\\panel_watch.py --config pipeline\\site.json            follow, one line per new event
    python common\\status\\panel_watch.py --config pipeline\\site.json --since 30 what happened in the last 30 minutes
    python common\\status\\panel_watch.py --config ... --state                   what each step's panel shows now

Reads the panels' `panel_events.jsonl` (presses, issues, clears) and `blocks_shown.json`. It only REPORTS: it never
presses a button, approves, or changes a block's state. The AI agent runs it under its Monitor tool, so each press and
each disagreement of a panel with itself arrives as a line; then the table row or the logic that reads it is fixed.
"""
import argparse
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "common"))
FILE = "panel_events.jsonl"
SKIP = {".git", "figures", "graphs", "report", "_archive", "potree", "tiles", "__pycache__"}


def find_dirs(root, depth=5):
    out = []
    base = os.path.abspath(root).count(os.sep)
    for d, names, files in os.walk(root):
        names[:] = [n for n in names if n not in SKIP]
        if d.count(os.sep) - base >= depth:
            names[:] = []
        if FILE in files or "blocks_shown.json" in files:
            out.append(d)
    return out


def fmt(ev, d):
    t = ev.get("t", "")[11:]
    s = ev.get("step", "?")
    k = ev.get("kind")
    if k == "press":
        mark = "as the sequence wanted" if ev.get("expected") else "OUT OF SEQUENCE" if ev.get("wanted") else "no sequence"
        w = ev.get("wanted") or {}
        return f"[{s}] {t} PRESSED '{ev.get('button')}' ({mark}; wanted now: {w or 'nothing'})"
    if k == "open":
        return f"[{s}] {t} PANEL OPENED (process {ev.get('pid')})"
    if k == "close":
        return f"[{s}] {t} PANEL CLOSED (process {ev.get('pid')})"
    if k == "issue":
        return f"[{s}] {t} ISSUE {ev.get('text')}"
    if k == "clear":
        return f"[{s}] {t} cleared: {ev.get('text')}"
    return f"[{s}] {t} {k}"


def alive(d):
    try:
        i = json.load(open(os.path.join(d, "panel.alive"), encoding="utf-8"))
    except (OSError, ValueError):
        return False, None
    return time.time() - float(i.get("t", 0)) < 20, i


def old_code(info):
    """R-W5: text naming the code changed since the panel started, or ''."""
    from cowork_ui import panel_events as E
    ch = E.code_changes(ROOT, float(info.get("started") or 0))
    if not ch:
        return ""
    names = ", ".join(f"{os.path.basename(p)} ({time.strftime('%H:%M', time.localtime(m))})" for p, m in ch[:4])
    return f"{len(ch)} file(s) changed since: {names}" + (" ..." if len(ch) > 4 else "")


def read(p):
    try:
        return [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]
    except (OSError, ValueError):
        return []


def state(dirs):
    for d in dirs:
        try:
            sh = json.load(open(os.path.join(d, "blocks_shown.json"), encoding="utf-8"))
        except (OSError, ValueError):
            sh = {}                      # a folder with only a heartbeat (the overview's)
            if not os.path.exists(os.path.join(d, "panel.alive")):
                continue
        up, info = alive(d)
        print(f"{d}\n  panel: " + (f"OPEN ({info.get('step')}, process {info.get('pid')}, heartbeat {info.get('date')})"
                                  if up else "not open" + (f" (last heartbeat {info.get('date')})" if info else "")))
        if up and info.get("started"):
            ch = old_code(info)
            if ch:
                print(f"  RUNS OLD CODE (started {info.get('started_date')}): {ch}")
        print(f"  shown {sh.get('date')}: " + ", ".join(f"{k}={v}" for k, v in (sh.get("states") or {}).items()))
        op = [e for e in read(os.path.join(d, FILE)) if e.get("kind") == "issue"]
        clr = {e["key"] for e in read(os.path.join(d, FILE)) if e.get("kind") == "clear"}
        live = {}
        for e in read(os.path.join(d, FILE)):
            if e["kind"] == "issue":
                live[e["key"]] = e["text"]
            elif e["kind"] == "clear":
                live.pop(e["key"], None)
        for k, t in live.items():
            print("  OPEN ISSUE:", t)
        del op, clr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--since", type=float, help="minutes back, then stop")
    ap.add_argument("--state", action="store_true")
    ap.add_argument("--poll", type=float, default=2.0)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = json.load(open(a.config, encoding="utf-8"))
    root = cfg.get("out_dir") or os.path.dirname(os.path.abspath(a.config))
    dirs = find_dirs(root)
    if a.state:
        state(dirs)
        return
    if a.since is not None:
        lim = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - a.since * 60))
        evs = sorted((e for d in dirs for e in read(os.path.join(d, FILE)) if e.get("t", "") >= lim),
                     key=lambda e: e["t"])
        for e in evs:
            print(fmt(e, ""))
        print(f"{len(evs)} events in the last {a.since:g} min")
        return
    seen = {}
    was_up = {}
    old_said = {}
    first = True
    print(f"panel watchdog: following {len(dirs)} step folders (reports only; never presses or approves)", flush=True)
    while True:
        if not first and int(time.time()) % 30 < a.poll:
            dirs = find_dirs(root)
        for d in dirs:
            p = os.path.join(d, FILE)
            if not os.path.exists(p):
                continue
            n = seen.get(p)
            evs = read(p)
            if n is None:
                if first:
                    seen[p] = len(evs)        # what happened before the watch started is not replayed
                    continue
                n = 0                         # a file that appeared since: all of it is new
            for e in evs[n:]:
                print(fmt(e, d), flush=True)
            seen[p] = len(evs)
        for d in dirs:                   # R-W4: a heartbeat that went stale with no close event = the panel stopped
            up, info = alive(d)
            if info and was_up.get(d) and not up:
                print(f"[{info.get('step')}] {time.strftime('%H:%M:%S')} PANEL STOPPED without closing (no heartbeat "
                      f"since {info.get('date')}, process {info.get('pid')})", flush=True)
            was_up[d] = up
            if up and info.get("started"):       # R-W5: a panel that started before the code last changed
                ch = old_code(info)
                newest = max((m for _p, m in __import__("cowork_ui.panel_events", fromlist=["x"]).code_changes(
                    ROOT, float(info["started"]))), default=0)
                if ch and newest > old_said.get(info["pid"], 0) + 120:
                    old_said[info["pid"]] = newest
                    print(f"[{info.get('step')}] {time.strftime('%H:%M:%S')} PANEL RUNS OLD CODE: process {info.get('pid')} "
                          f"started {info.get('started_date')}; {ch}. Reopen it to see the current rules.", flush=True)
        first = False
        time.sleep(a.poll)


if __name__ == "__main__":
    main()
