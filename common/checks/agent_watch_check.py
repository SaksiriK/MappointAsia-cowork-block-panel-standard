"""AW9 (rows docs/block_rows/KIT_agent_watch_rows.md): situation tests of the AI agent's watchdog, on a temporary
folder (no site files touched).

    python common/checks/agent_watch_check.py
"""
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from cowork_ui import agent_watch as aw  # noqa: E402


def _req(adir, rid, status="queued", age_s=0, block="c"):
    d = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - age_s))
    json.dump(dict(id=rid, date=d, step="Z1", block=block, action="do it", status=status),
              open(os.path.join(adir, "requests", rid + ".json"), "w", encoding="utf-8"))


def connected(adir):
    p = os.path.join(adir, "agent.alive")
    return os.path.exists(p) and time.time() - os.path.getmtime(p) < 120     # = workflow.agent_connected


def main():
    fails, n = [], 0

    def ok(cond, what):
        nonlocal n
        n += 1
        if not cond:
            fails.append(what)

    with tempfile.TemporaryDirectory() as adir:
        os.makedirs(os.path.join(adir, "requests"))
        ok(not connected(adir), "AW6: no heartbeat -> not connected")
        _req(adir, "old1", age_s=3600)
        _req(adir, "gone", status="revoked")
        st = dict(seen=set(), t0=time.time(), since="t", last=None)
        aw.beat(adir, st)
        ok(connected(adir), "AW2: heartbeat -> connected")
        lines = aw.scan(adir, st)
        ok(lines == ["QUEUED BEFORE THE WATCH old1 Z1 block c: do it"], f"AW4: old request listed once as before: {lines}")
        ok(not any("gone" in x for x in lines), "AW5: a revoked request is not reported")
        _req(adir, "new1")
        lines = aw.scan(adir, st)
        ok(lines == ["NEW REQUEST new1 Z1 block c: do it"], f"AW3: new request reported: {lines}")
        ok(aw.scan(adir, st) == [], "AW3: reported once")
        ok(st["last"] == "new1", "AW2: the heartbeat names the last request handed over")
        c, txt = aw.label(adir)
        ok(c and "watchdog since" in txt, f"AW7: label while running: {txt}")
        old = time.time() - 600
        os.utime(os.path.join(adir, "agent.alive"), (old, old))
        ok(not connected(adir), "AW6: an old heartbeat -> not connected")
        c, txt = aw.label(adir)
        ok(not c and "last beat" in txt, f"AW7: label after the watchdog stopped: {txt}")
        # AW1: a second watchdog for the same folder is refused while one runs
        p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        try:
            json.dump(dict(pid=p.pid, since="t", beat="t", beat_t=time.time()),
                      open(os.path.join(adir, "agent.alive"), "w", encoding="utf-8"))
            ok(aw.other_watch(adir) == p.pid, "AW1: a live watchdog is seen")
            ok(aw.watch(adir, once=True) == 2, "AW1: a second watchdog is refused")
        finally:
            p.kill()
        p.wait()
        ok(aw.other_watch(adir) is None, "AW1: a dead watchdog's record does not block a new one")
        ok(aw.watch(adir, once=True) == 0, "AW1: a new watchdog starts when the old one is gone")
    print(f"agent watch check: {n} cases, {len(fails)} failed")
    for f in fails:
        print("  FAIL", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
