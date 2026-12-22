"""The AI agent's watchdog (rows docs/block_rows/KIT_agent_watch_rows.md AW1-AW9, 2026-12-20).

Started by the Claude session working in the folder, in its background (the Monitor tool), once per session:

    python common/cowork_ui/agent_watch.py --config <site.json>            # the watch (runs until stopped)
    python common/cowork_ui/agent_watch.py --config <site.json> status     # is one running? its last beat

Every 30 s it writes agent\\agent.alive (pid, since, beat, last request handed over), so the panels show the AI agent
connected for exactly as long as it runs (AW2, AW6), and prints one line per new queued request (AW3) - that line
wakes the AI agent. Requests queued before it started are listed once as such (AW4). It runs nothing and changes no
request, state, approval or result (AW8).
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if os.path.dirname(HERE) not in sys.path:
    sys.path.insert(0, os.path.dirname(HERE))

BEAT_S = 30


def _read(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _pid_alive(pid):
    try:
        from cowork_ui.workflow import pid_alive
        return pid_alive(pid)
    except Exception:  # noqa: BLE001
        return False


def other_watch(adir, me=None):
    """The pid of another live watchdog for this folder, or None (AW1)."""
    h = _read(os.path.join(adir, "agent.alive")) or {}
    pid = h.get("pid")
    if pid and pid != (me or os.getpid()) and str(pid) != os.environ.get("COWORK_WATCH_PARENT", "") and time.time() - float(h.get("beat_t") or 0) < 120 and _pid_alive(pid):
        return pid
    return None


def beat(adir, state):
    """AW2: write the heartbeat (atomic)."""
    p = os.path.join(adir, "agent.alive")
    d = dict(pid=os.getpid(), since=state["since"], beat=time.strftime("%Y-%m-%d %H:%M:%S"), beat_t=time.time(),
             last_request=state.get("last"), watchdog="agent_watch.py")
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(d, fh, indent=1)
    os.replace(tmp, p)


def scan(adir, state):
    """AW3-AW5: the lines to print for the requests not reported yet. state: {seen: set, t0: start time}."""
    out = []
    for p in sorted(os.listdir(os.path.join(adir, "requests")) if os.path.isdir(os.path.join(adir, "requests"))
                    else []):
        if not p.endswith(".json"):
            continue
        r = _read(os.path.join(adir, "requests", p))
        if not r or r.get("status") != "queued":
            continue
        rid = r.get("id") or p[:-5]
        if rid in state["seen"]:
            continue
        state["seen"].add(rid)
        try:
            made = time.mktime(time.strptime(r.get("date", "")[:19], "%Y-%m-%d %H:%M:%S"))
        except ValueError:
            made = 0
        what = f"{rid} {r.get('step', '')}" + (f" block {r['block']}" if r.get("block") else "") + \
               f": {str(r.get('action', ''))[:160]}"
        if made and made < state["t0"] - 5:
            out.append("QUEUED BEFORE THE WATCH " + what)
        else:
            out.append("NEW REQUEST " + what)
            state["last"] = rid
    return out


def watch(adir, once=False, beat_s=BEAT_S):
    if other_watch(adir):
        print(f"REFUSED: another watchdog runs for this folder (pid {other_watch(adir)})", flush=True)
        return 2
    state = dict(seen=set(), t0=time.time(), since=time.strftime("%Y-%m-%d %H:%M:%S"), last=None)
    print(f"WATCHDOG STARTED {state['since']} pid {os.getpid()}: heartbeat every {beat_s} s, new requests "
          "printed here", flush=True)
    cs = None
    if not once:
        try:                                        # CS6 (rows KIT_code_sync): restart when this code changes
            sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            import code_sync as cs
            cs.register("watchdog")
        except Exception:  # noqa: BLE001
            cs = None
    while True:
        beat(adir, state)
        for line in scan(adir, state):
            print(line, flush=True)
        if once:
            return 0
        if cs is not None and cs.changed():
            print(f"WATCHDOG CODE CHANGED ({cs.changed()}): restarting with the new code in this output", flush=True)
            import subprocess
            cs.unregister()
            env = dict(os.environ, COWORK_WATCH_PARENT=str(os.getpid()))
            return subprocess.call([sys.executable, "-u"] + sys.argv, env=env)
        time.sleep(beat_s)


def status(adir):
    h = _read(os.path.join(adir, "agent.alive"))
    if not h:
        try:
            t = os.path.getmtime(os.path.join(adir, "agent.alive"))
            return f"no watchdog record (agent.alive touched {time.strftime('%m-%d %H:%M', time.localtime(t))})"
        except OSError:
            return "no watchdog has run"
    age = time.time() - float(h.get("beat_t") or 0)
    live = age < 120 and _pid_alive(h.get("pid") or 0)
    return (f"{'RUNNING' if live else 'NOT RUNNING'}: pid {h.get('pid')}, since {h.get('since')}, last beat "
            f"{h.get('beat')} ({age:.0f} s ago), last request handed over {h.get('last_request') or '-'}")


def label(adir):
    """AW7: the overview's text (connected?, the text)."""
    h = _read(os.path.join(adir, "agent.alive")) or {}
    try:
        age = time.time() - os.path.getmtime(os.path.join(adir, "agent.alive"))
    except OSError:
        return False, "AI agent not connected - connect..."
    if age < 120:
        return True, "AI agent connected" + (f" (watchdog since {str(h['since'])[11:16]})" if h.get("since") else "")
    return False, "AI agent not connected - connect..." + (f" (last beat {str(h.get('beat', ''))[5:16]})"
                                                           if h.get("beat") else "")


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("what", nargs="?", default="watch", choices=("watch", "status", "once"))
    o = ap.parse_args(argv)
    import cowork_paths
    cowork_paths.setup(dsm=False)
    cfg = json.load(open(o.config, encoding="utf-8"))
    cowork_paths.load_workflow(cfg)
    from cowork_ui import workflow as wf
    adir = wf.agent_dir(cfg)
    if o.what == "status":
        print(status(adir))
        return 0
    return watch(adir, once=(o.what == "once"))


if __name__ == "__main__":
    sys.exit(main())
