r"""
A cowork workflow as data: its steps and their status (read from the step folders, never typed in), the
remarks and recommendations, and the AI agent's permissions and activity. Shared by every cowork workflow
(the flood study's Steps 1-7: flood\flood_workflow.py; the city DSM's D0-D9: dsm\tools\workflow.py). Each
workflow describes itself in a Workflow object and calls use() before anything else; the overview panel
(overview_panel.py), the step panels (panel_common.py) and the AI agent's command line all read it.

Status of a step, from disk:
    not built     no panel yet (a later milestone)
    not started   built, nothing run yet
    in progress   a job of the step is running (a log written in the last 90 s)
    awaiting approval   results exist, no approval.json
    approved      approval.json exists;  "needs redo" when an earlier step was approved after it
    (a workflow may add its own, e.g. "samples only")
Gating: approved steps and the next step open fully; later steps open "look ahead" (explanation only).

Files (in the workflow's site folder):
    <remarks file>              remarks and recommendations (EN/TH), open / done / not now, with the operator's comment
    agent\agent.alive           written by the AI agent's watchdog (agent_watch.py) every 30 s while a session runs it (connected indicator)
    agent\requests\*.json       "Let the AI agent do it": action, scope, status queued -> working -> done / failed / revoked
    agent\activity.jsonl        what the AI agent ran: time, step, what, command, status, result, log
    <step folder>\blocks.json   the step's blocks a, b, c ... (who does each, done / accepted)

The AI agent's side (through the workflow's own script, e.g. flood\flood_workflow.py --config ...):
    status [--json] | pending | claim <id> | done <id> --result "..." [--failed]
    act start --step 1 --what "..." [--cmd "..."] [--log path]   -> activity id;   act end <id> --status done|failed
    remark add --step 1 --kind recommendation --en "..." --th "..." [--panel 1] [--hint "..."]
    block <step> <block id> --result "..." [--verdict "..."] [--pictures p] [--layer f]... [--rid <request>]
"""
import argparse
import glob
import json
import os
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ALIVE_S = 120          # the agent's watcher touches agent.alive at least every minute



def _attention():
    """attention.py, whether this module was imported as cowork_ui.<name> or on its own (older panels)."""
    try:
        from cowork_ui import attention
    except ImportError:
        import attention
    return attention

class Workflow:
    """What makes one workflow different from another. Hooks get (cfg, sid, folder) and return None for
    'no opinion' so the generic rule applies."""
    name = "Cowork workflow"           # overview window title starts with this
    steps = []                         # (id, folder, name, what it does, panel script or None, milestone)
    panel_dir = HERE                   # where the step panel scripts are
    docs_dir = HERE                    # docs\steps\<folder>.md (+ _th.md): "What is this step?"
    overview_doc = "workflow"          # the overview's own explanation page
    remarks_file = "remarks.json"
    win_prefix = "{sid} - "            # a step panel's window title starts with this
    end_box = None                     # (label) of a last box in the flow strip after the steps, or None
    cwd = None                         # working folder for started panels
    overview_script = None             # the workflow's own overview launcher (a .py taking --config), or None

    def site_dir(self, cfg):
        return cfg["out_dir"]

    def label(self, cfg):
        return cfg.get("site", "")

    def folder(self, cfg, sid, sub):
        return os.path.join(self.site_dir(cfg), sub)

    def summary(self, cfg, sid, folder):
        return ""

    def status(self, cfg, sid, folder):
        """None, or a dict overriding the status from disk: {"status", "approved", "followed", "summary"}."""
        return None

    def report_path(self, cfg, sid, lang="en"):
        return None

    def issues(self, cfg):
        return []

    def open_step(self, cfg_path, sid, mode):
        """Start a step's panel in a way of its own (an older panel); True if done here."""
        return False

    def mode_for(self, s):
        """None, or 'work' / 'reference' for this step in the overview."""
        return None

    def block_defs(self, cfg):
        """{step id: [block dicts]} read without a window (Cowork Standard 2026-12-09: the checks and the dependency
        audit read every workflow's blocks through this; step_panel.headless_blocks does it for StepDef steps).
        {} = the workflow's blocks are not readable yet (panels of the earlier generation)."""
        return {}


DEF = Workflow()
STEPS = []
STATUS_COLOR = {"not built": "#d9d9d9", "not started": "#ffffff", "in progress": "#9ecae1",
                "samples only": "#c6dbef", "awaiting approval": "#fff4c2", "approved": "#a1d99b",
                "needs redo": "#fdae6b", "to redo": "#fdae6b", "in its own workflow": "#c6dbef"}


def use(defn):
    """Make `defn` the workflow of this process (call once, before anything else)."""
    global DEF, STEPS
    DEF = defn
    STEPS = list(defn.steps)
    return defn


def site_dir(cfg):
    return DEF.site_dir(cfg)


def agent_dir(cfg):
    d = os.path.join(site_dir(cfg), "agent")
    os.makedirs(os.path.join(d, "requests"), exist_ok=True)
    return d


def _read(p, default=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return default


def _write(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    for i in range(20):                  # Windows: a reader (panel, QGIS) may hold the file for a moment
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            time.sleep(0.1)
    os.replace(tmp, p)


# ------------------------------------------------------------------ steps

def ids():
    return [s[0] for s in STEPS]


def after(a, b):
    """True when step a comes after step b in the workflow's order."""
    i = ids()
    return i.index(a) > i.index(b)


def pid_alive(pid):
    import ctypes
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, int(pid))          # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    code = ctypes.c_ulong()
    ok = k.GetExitCodeProcess(h, ctypes.byref(code))
    k.CloseHandle(h)
    return bool(ok) and code.value == 259                # STILL_ACTIVE


def _running(folder):
    """A panel job still running (its <log>.running marker with a live process), or a log written in the
    last 90 s (a run started outside a panel)."""
    for m in glob.glob(os.path.join(folder, "*.log.running")) + glob.glob(os.path.join(folder, "*", "*.log.running")):
        j = _read(m) or {}
        if j.get("pid") and pid_alive(j["pid"]):
            log = m[:-len(".running")]
            try:
                last = [s.strip() for s in open(log, encoding="utf-8", errors="replace").read().splitlines() if s.strip()]
            except OSError:
                last = []
            return {"log": log, "last": (last[-1][:140] if last else j.get("what", "")),
                    "what": j.get("what", ""), "since": j.get("since", "")}
    now = time.time()
    logs = glob.glob(os.path.join(folder, "*.log")) + glob.glob(os.path.join(folder, "*", "*.log"))
    hot = [p for p in logs if now - os.path.getmtime(p) < 90]
    if not hot:
        return None
    p = max(hot, key=os.path.getmtime)
    try:
        last = [s.strip() for s in open(p, encoding="utf-8", errors="replace").read().splitlines() if s.strip()]
    except OSError:
        last = []
    return {"log": p, "last": last[-1][:140] if last else ""}


_REG = {}


def _register(cfg, max_age_s=15):
    """The status register's rows for this workflow (controller.status), cached for max_age_s; None when there is no
    register (then the overview keeps the order-of-approvals rule)."""
    key = str(cfg.get("out_dir") or cfg.get("site_dir") or id(cfg))
    t, rows = _REG.get(key, (0.0, None))
    if time.time() - t > max_age_s:
        try:
            import cowork_paths
            cowork_paths.setup(dsm=False)
            import controller
            rows = controller.status(cfg)
        except Exception:  # noqa: BLE001 - no register: the older rule
            rows = None
        _REG[key] = (time.time(), rows)
    return rows


def steps(cfg):
    """Status of every step, from the step folders (and the workflow's own rules)."""
    out, approvals = [], []
    for sid, sub, name, func, panel, ms in STEPS:
        folder = DEF.folder(cfg, sid, sub)
        a = _read(os.path.join(folder, "approval.json"))
        run = _running(folder) if folder and os.path.isdir(folder) else None
        summ = DEF.summary(cfg, sid, folder) or ""
        approved, followed = (a.get("date") if a else None), (a.get("followed_recommendation") if a else None)
        if panel is None:
            st = "not built"
        elif run:
            st = "in progress"
        elif a:
            st = "approved"
        elif summ:
            st = "awaiting approval"
        else:
            st = "not started"
        o = DEF.status(cfg, sid, folder)
        if o:
            st = o.get("status", st)
            approved = o.get("approved", approved)
            followed = o.get("followed", followed)
            summ = o.get("summary", summ)
        redo = o.get("redo") if o else None
        if approved and st in ("approved",):
            reg = _register(cfg)               # 2026-12-10 (operator: "F4a is all approved, but main panel shows the
            mine = [r for r in (reg or {}).values() if r.get("step") == sid]   # block diagram not to be green"):
            if mine:                           # the register's lineage decides, as in the step's own panel: needs
                try:                           # redo only when a result of the step is out of date or was built
                    import controller          # after the approval (an earlier step approved again with the same
                    why = controller.approval_stale(reg, sid, os.path.join(folder, "approval.json"))   # results
                except Exception:  # noqa: BLE001                                                     # is not)
                    why = ""
                if why:
                    st, redo = "needs redo", why
            elif approvals:                    # a step the register does not know: the order of the approvals
                later = [s for s, d in approvals if d > approved]
                if later:
                    st, redo = "needs redo", f"{', '.join(later)} changed after it was approved"
        if approved:
            approvals.append((sid, approved))
        out.append({"id": sid, "folder": folder, "doc": sub, "name": name, "function": func, "panel": panel, "milestone": ms,
                    "status": st, "approved": approved, "followed": followed, "summary": summ,
                    "running": run, "redo": redo, "open": False})
    nxt = None
    for s in out:                       # gating: approved steps + the first not-approved built step
        if s["status"] == "not built":
            continue
        if getattr(DEF, "provisional_passes", False) and str(s["status"]).startswith("accepted (provisional"):
            s["open"] = True            # opt-in (network-first DSM, 2026-12-12): a step accepted provisionally by the
            continue                    # AI agent at the operator's request lets the next step open: not "you are here"
        if s["status"] in ("approved", "needs redo"):
            s["open"] = True
            if s["status"] == "needs redo" and nxt is None and getattr(DEF, "next_on_redo", False):
                nxt = s["id"]           # opt-in (DSM, 2026-12-04): a step that needs a look comes first
            continue
        if nxt is None:
            nxt = s["id"]
            s["open"] = True
        elif s["status"] != "not started":
            s["open"] = True            # worked on already
    return out, nxt


def step_mode(cfg, sid):
    """'work' for the step the operator is on (or one being redone), 'reference' for an approved step."""
    st, nxt = steps(cfg)
    s = next(x for x in st if x["id"] == sid)
    # opt-in (DSM, 2026-12-05): the step the overview sends you to ("Next") opens for work, also when it was
    # approved and now needs you again (e.g. D7's HEC-RAS blocks after its approval)
    if getattr(DEF, "next_on_redo", False) and sid == nxt and s["status"] == "needs redo":
        return "work"
    # rows KIT activation section 11 W6 (operator, 2026-12-15): an approved step with a block waiting for the operator
    # (the AI agent's result to accept) opens for work, so its Accept is not grey
    if s["status"] in ("approved", "needs redo") and waiting_blocks(cfg, sid):
        return "work"
    return "reference" if s["status"] in ("approved", "needs redo") else "work"


def waiting_blocks(cfg, sid):
    """The blocks of a step with the AI agent's result waiting for the operator's Accept (stored state 'review')."""
    try:
        return [k for k, v in blocks(cfg, sid).items() if isinstance(v, dict) and v.get("state") == "review"]
    except Exception:  # noqa: BLE001 - a step with no blocks file has none
        return []


def prev_step(sid):
    i = ids().index(sid)
    return STEPS[i - 1] if i > 0 else None


def report_path(cfg, sid, lang="en"):
    p = DEF.report_path(cfg, sid, lang)
    return p if p and os.path.exists(p) else None


# ------------------------------------------------------------------ windows (one per step)

def find_window(prefix):
    """Handle of a visible top-level window whose title starts with prefix (e.g. 'D1 - '), else None."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(h, _l):
        if u.IsWindowVisible(h):
            n = u.GetWindowTextLengthW(h)
            buf = ctypes.create_unicode_buffer(n + 1)
            u.GetWindowTextW(h, buf, n + 1)
            if buf.value.startswith(prefix):
                found.append((h, buf.value))
        return True
    u.EnumWindows(cb, 0)
    return found[0] if found else None


def bring_to_front(h):
    import ctypes
    u = ctypes.windll.user32
    if u.IsIconic(h):
        u.ShowWindow(h, 9)                       # SW_RESTORE
    u.SetForegroundWindow(h)


def start_script(path, args, cwd=None):
    import subprocess
    import sys
    exe = sys.executable
    w = os.path.join(os.path.dirname(exe), "pythonw.exe")
    subprocess.Popen([w if os.path.exists(w) else exe, path, *args],
                     cwd=cwd or DEF.cwd or os.path.dirname(DEF.panel_dir), env=dict(os.environ, PYTHONIOENCODING="utf-8"),
                     creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))


def win_prefix(sid):
    return DEF.win_prefix.format(sid=sid)


def open_panel(cfg_path, sid, mode=None):
    """Bring the step's panel to the front if it is open (any mode), else start it in `mode`
    (work / reference; None = from the step's status). Returns 'front' or 'started'."""
    w = find_window(win_prefix(sid))
    if w:
        bring_to_front(w[0])
        return "front"
    if DEF.open_step(cfg_path, sid, mode):
        return "started"
    panel = next(s[4] for s in STEPS if s[0] == sid)
    start_script(os.path.join(DEF.panel_dir, panel), ["--config", cfg_path] + (["--mode", mode] if mode else []))
    return "started"


def open_overview(cfg_path):
    w = find_window(DEF.name)
    if w:
        bring_to_front(w[0])
    else:
        start_script(DEF.overview_script, ["--config", cfg_path])


def open_panels():
    """{step id: 'work' | 'reference'} for the step panels open now (from their window titles)."""
    out = {}
    for sid, *_ in STEPS:
        w = find_window(win_prefix(sid))
        if w:
            out[sid] = "reference" if "(reference" in w[1] or "[DEMO" in w[1] else "work"
    return out


# ------------------------------------------------------------------ remarks

def remarks_path(cfg):
    return os.path.join(site_dir(cfg), DEF.remarks_file)


def remarks(cfg):
    """Remarks (with auto-done for 'done_if_exists') + the workflow's logged issues as closed items."""
    items = _read(remarks_path(cfg), []) or []
    changed = False
    for r in items:
        paths = r.get("done_if_exists") or []
        if r.get("status") == "open" and paths and all(os.path.exists(p) for p in paths):
            r.update(status="done", closed=time.strftime("%Y-%m-%d %H:%M"), comment="done (found on disk)")
            changed = True
    if changed:
        _write(remarks_path(cfg), items)
    return items + list(DEF.issues(cfg) or [])


def add_remark(cfg, step, kind, en, th="", panel=None, hint=None, done_if_exists=None):
    items = _read(remarks_path(cfg), []) or []
    r = {"id": "R" + uuid.uuid4().hex[:6], "date": time.strftime("%Y-%m-%d %H:%M"), "step": step, "kind": kind,
         "en": en, "th": th, "status": "open", "action": {"panel": panel, "hint": hint} if panel else None,
         "done_if_exists": done_if_exists or []}
    items.append(r)
    _write(remarks_path(cfg), items)
    return r


def close_remark(cfg, rid, status, comment=""):
    items = _read(remarks_path(cfg), []) or []
    for r in items:
        if r["id"] == rid:
            r.update(status=status, closed=time.strftime("%Y-%m-%d %H:%M"), comment=comment, closed_by="operator")
    _write(remarks_path(cfg), items)


# ------------------------------------------------------------------ the AI agent

def agent_connected(cfg):
    p = os.path.join(agent_dir(cfg), "agent.alive")
    return os.path.exists(p) and time.time() - os.path.getmtime(p) < ALIVE_S


def request_agent(cfg, step, action, scope, note="", remark=None, block=None):
    rid = time.strftime("%Y%m%d_%H%M%S")
    r = {"id": rid, "date": time.strftime("%Y-%m-%d %H:%M:%S"), "step": step, "action": action,
         "scope": scope, "note": note, "remark": remark, "status": "queued", "allowed_by": "operator"}
    if block:
        r["block"] = block
    _write(os.path.join(agent_dir(cfg), "requests", rid + ".json"), r)
    return r


def stop_all_agent(cfg):
    """Revoke every queued or running permission (the overview's 'Stop all AI agent work')."""
    n = 0
    for r in agent_requests(cfg):
        if r["status"] in ("queued", "working"):
            set_request(cfg, r["id"], status="revoked", result="stopped by the operator (Stop all)")
            n += 1
    return n


def agent_requests(cfg):
    out = []
    for p in sorted(glob.glob(os.path.join(agent_dir(cfg), "requests", "*.json"))):
        r = _read(p)
        if r:
            r["_file"] = p
            out.append(r)
    return out


def set_request(cfg, rid, **kw):
    p = os.path.join(agent_dir(cfg), "requests", rid + ".json")
    r = _read(p)
    r.update(kw, status_date=time.strftime("%Y-%m-%d %H:%M:%S"))
    _write(p, r)
    return r


# ------------------------------------------------------------------ step blocks (a, b, c ... inside a step)

def blocks_path(cfg, sid):
    sub = next(s[1] for s in STEPS if s[0] == sid)
    return os.path.join(DEF.folder(cfg, sid, sub), "blocks.json")


def blocks(cfg, sid):
    """{block id: {"me": bool, "ai": bool, "state": ..., "by", "date", "result", "verdict", ...}}.
    Stored states: done (operator marked or accepted), review (the AI agent finished, waiting for the
    operator's Accept), todo (reopened / sent back). Other states are worked out by the panel."""
    return _read(blocks_path(cfg, sid), {}) or {}


def set_block(cfg, sid, bid, **kw):
    b = blocks(cfg, sid)
    e = b.setdefault(bid, {})
    hist = e.setdefault("history", [])
    if "state" in kw:
        hist.append({"date": time.strftime("%Y-%m-%d %H:%M:%S"), "state": kw["state"],
                     "by": kw.get("by", ""), "note": kw.get("note", "")})
        del hist[:-30]
    e.update(kw)
    _write(blocks_path(cfg, sid), b)
    return e


def point_check(cfg, step, bid, button):
    """(ok, why): does block <bid> of <step> show a button labelled <button> now? From blocks_shown.json (the panel's
    last refresh: states and the enabled buttons of each drawn block) and the stored block (a result just posted shows
    'Accept' once the panel refreshes). Unknown (block never drawn) = ok."""
    norm = lambda t: " ".join(str(t).replace("…", "").replace("...", "").lower().split())  # noqa: E731
    want = norm(button)
    try:
        shown = json.load(open(os.path.join(os.path.dirname(blocks_path(cfg, step)), "blocks_shown.json"),
                               encoding="utf-8"))
    except (OSError, ValueError):
        shown = {}
    stored = (blocks(cfg, step) or {}).get(bid, {})
    if want.startswith("accept") or want.startswith("send back"):
        if stored.get("state") == "review" or shown.get("states", {}).get(bid) == "review":
            return True, ""
        return False, (f"block {bid} has no result waiting for Accept (shown: {shown.get('states', {}).get(bid)}); "
                       "post one with `block` first")
    labels = (shown.get("buttons") or {}).get(bid)
    if labels is None:
        return True, ""
    if any(norm(x).startswith(want) or want in norm(x) for x in labels):
        return True, ""
    return False, f"block {bid} shows no button '{button}' now; it shows: " + "; ".join(labels)


def block_requests(cfg, sid, bid):
    return [r for r in agent_requests(cfg) if r.get("step") == sid and r.get("block") == bid]


def activity(cfg, n=200):
    p = os.path.join(agent_dir(cfg), "activity.jsonl")
    if not os.path.exists(p):
        return []
    rows = {}
    for line in open(p, encoding="utf-8"):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        rows.setdefault(e["id"], {}).update(e)
    return sorted(rows.values(), key=lambda e: e.get("start", ""))[-n:]


def act(cfg, **e):
    with open(os.path.join(agent_dir(cfg), "activity.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(e, ensure_ascii=False) + "\n")


def _eta(since, pct):
    """', about N min left' from the average rate since the job started (estimate)."""
    if not since or not pct:
        return ""
    try:
        start = time.mktime(time.strptime(since, "%Y-%m-%d %H:%M:%S"))
    except ValueError:
        return ""
    p = int(pct.group(1))
    el = time.time() - start
    if p <= 0 or p >= 100 or el < 60:
        return ""
    left = el * (100 - p) / p
    return f", about {left / 60:.0f} min left (~{time.strftime('%H:%M', time.localtime(time.time() + left))})"


def now_state(cfg, st, nxt):
    """One line for the top of the overview: (state, text)."""
    work = [a for a in activity(cfg, 50) if a.get("status") == "running"]
    if work:
        a = work[-1]
        return "agent", f"AI agent working: {a['step']}: {a['what']} (since {a['start'][11:16]})"
    run = [s for s in st if s["running"]]
    if run:
        s = run[0]
        r = s["running"]
        import re
        pct = re.search(r"\((\d+)% done\)", r.get("last", ""))
        return "background", (f"Running in the background: {s['id']} {s['name']}: {r.get('what') or r['last']}"
                              + (f", {pct.group(1)}% done" if pct else "") + _eta(r.get("since"), pct)
                              + (f" (since {r['since'][11:16]})" if r.get("since") else "") + ". Wait, or carry on "
                              "with another step.")
    q = [r for r in agent_requests(cfg) if r["status"] in ("queued", "working")]
    if q:
        return "agent", f"Waiting for the AI agent: {q[0]['step']}: {q[0]['action']} ({q[0]['status']})"
    if nxt:
        s = next(x for x in st if x["id"] == nxt)
        if s["status"] == "awaiting approval":
            return "you", f"Waiting for you: {s['id']} {s['name']}: review and approve in its panel"
        return "you", f"Next: {s['id']} {s['name']}: open its panel"
    return "idle", "Idle: nothing running, nothing waiting"


# ------------------------------------------------------------------ CLI (the AI agent's side)

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status")
    s.add_argument("--json", action="store_true")
    sub.add_parser("pending")
    c = sub.add_parser("claim")
    c.add_argument("rid")
    d = sub.add_parser("done")
    d.add_argument("rid")
    d.add_argument("--result", default="")
    d.add_argument("--failed", action="store_true")
    a = sub.add_parser("act")
    a.add_argument("phase", choices=("start", "end"))
    a.add_argument("aid", nargs="?")
    a.add_argument("--step", default="")
    a.add_argument("--what", default="")
    a.add_argument("--cmd", dest="command", default="")
    a.add_argument("--log", default="")
    a.add_argument("--status", default="done")
    a.add_argument("--result", default="")
    r = sub.add_parser("remark")
    r.add_argument("op", choices=("add",))
    r.add_argument("--step", required=True)
    r.add_argument("--kind", default="recommendation", choices=("recommendation", "remark", "warning", "issue"))
    r.add_argument("--en", required=True)
    r.add_argument("--th", default="")
    r.add_argument("--panel")
    r.add_argument("--hint")
    r.add_argument("--done-if-exists", action="append")
    k = sub.add_parser("block", help="the AI agent posts a block's result for the operator to accept")
    k.add_argument("step")
    k.add_argument("bid")
    k.add_argument("--state", default="review", choices=("review", "todo"))
    k.add_argument("--result", default="", help="what was done and found (short)")
    k.add_argument("--verdict", default="", help="the AI agent's verdict, e.g. 'OK to approve'")
    k.add_argument("--pictures", default="", help="folder or picture to open")
    k.add_argument("--layer", action="append", default=[], help="file to show in QGIS (repeat)")
    k.add_argument("--rid", default="", help="the request this answers (marked done)")
    pt = sub.add_parser("point", help="the AI agent points at a button: a purple frame and its reason in the panel")
    pt.add_argument("step")
    pt.add_argument("bid", nargs="?", default="")
    pt.add_argument("button", nargs="?", default="", help="the button's label (or part of it)")
    pt.add_argument("--why", default="", help="why this button, in plain words")
    pt.add_argument("--clear", action="store_true", help="take the pointer away")
    ac = sub.add_parser("accept", help="AA4 / AD7: the AI agent presses a block's Accept as the operator, ONLY on the "
                                       "operator's word in chat (quoted in --word)")
    ac.add_argument("step")
    ac.add_argument("bid")
    ac.add_argument("--word", required=True, help="the operator's own words that told the AI agent to do it")
    o = ap.parse_args(argv)
    cfg = json.load(open(o.config, encoding="utf-8"))
    if o.cmd == "status":
        st, nxt = steps(cfg)
        if o.json:
            print(json.dumps({"next": nxt, "steps": st, "now": now_state(cfg, st, nxt)}, indent=1, ensure_ascii=False))
        else:
            print(now_state(cfg, st, nxt)[1])
            for x in st:
                print(f"  {x['id']:<3} {x['name']:<24} {x['status']:<18} {x['summary']}")
    elif o.cmd == "pending":
        for x in agent_requests(cfg):
            if x["status"] in ("queued", "working"):
                print(f"{x['id']}  {x['status']:<8} {x['step']}" + (f" block {x['block']}" if x.get("block") else "")
                      + f": {x['action']}  [scope: {x['scope']}]"
                      + (f"  note: {x['note']}" if x.get("note") else ""))
    elif o.cmd == "claim":
        print(set_request(cfg, o.rid, status="working")["status"])
    elif o.cmd == "done":
        print(set_request(cfg, o.rid, status="failed" if o.failed else "done", result=o.result)["status"])
    elif o.cmd == "act":
        if o.phase == "start":
            aid = "A" + time.strftime("%Y%m%d_%H%M%S")
            act(cfg, id=aid, start=time.strftime("%Y-%m-%d %H:%M:%S"), step=o.step, what=o.what, cmd=o.command,
                log=o.log, status="running")
            print(aid)
        else:
            act(cfg, id=o.aid, end=time.strftime("%Y-%m-%d %H:%M:%S"), status=o.status, result=o.result)
    elif o.cmd == "remark":
        print(add_remark(cfg, o.step, o.kind, o.en, o.th, o.panel, o.hint, o.done_if_exists)["id"])
    elif o.cmd == "point":                       # 2026-12-09 (attention.py): one pointer per step, gone when done
        attention = _attention()
        if o.clear:
            print("cleared" if attention.unpoint(agent_dir(cfg), o.step) else "no pointer")
        else:
            ok_, why_ = point_check(cfg, o.step, o.bid, o.button)   # 2026-12-10: never a pointer at a button the
            if not ok_:                                              # block does not show (it framed nothing)
                print("NOT pointed: " + why_)
                return 1
            print(attention.point(agent_dir(cfg), o.step, o.bid, o.button, o.why))
    elif o.cmd == "accept":                      # AD7 (rows KIT_accept_rows.md, 2026-12-20)
        word = " ".join(str(o.word).split())
        if len(word) < 2:
            print("NOT accepted: quote the operator's words (--word)")
            return 1
        try:
            shown = json.load(open(os.path.join(os.path.dirname(blocks_path(cfg, o.step)), "blocks_shown.json"),
                                   encoding="utf-8"))
        except (OSError, ValueError):
            shown = {}
        st_ = (shown.get("states") or {}).get(o.bid)
        if st_ != "review":
            print(f"NOT accepted: block {o.step} {o.bid} is '{st_}' in the panel's last refresh, not 'to accept' "
                  "(an Accept that runs an action of its own is pressed on screen)")
            return 1
        by = f"AI agent acting as the operator, on the operator's word: {word}"
        prev = (blocks(cfg, o.step) or {}).get(o.bid, {})
        set_block(cfg, o.step, o.bid, state="done", by="agent" if prev.get("state") == "review" else "operator",
                  accepted=time.strftime("%Y-%m-%d %H:%M"), accepted_t=time.time(), accepted_by=by)
        try:
            from cowork_ui import panel_common as _pc
        except ImportError:
            import panel_common as _pc
        _pc.record_accept(cfg, o.step, o.bid, by)
        print(f"accepted {o.step} {o.bid} - {by}")
    elif o.cmd == "block":
        ab = lambda p: os.path.abspath(p).replace("\\", "/") if p else p  # noqa: E731 - 2026-12-09: absolute, the
        #                                                    viewers run in other folders (QGIS could not open it)
        e = set_block(cfg, o.step, o.bid, state=o.state, by="agent", date=time.strftime("%Y-%m-%d %H:%M"),
                      result=o.result, verdict=o.verdict, pictures=ab(o.pictures), layers=[ab(x) for x in o.layer])
        if o.rid:
            set_request(cfg, o.rid, status="done", result=o.result)
        print(e["state"])
        try:                                  # rows KIT activation section 11 W5: what the operator will see
            s_ = next(x for x in steps(cfg)[0] if x["id"] == o.step)
            if e["state"] == "review" and s_["status"] in ("approved", "needs redo"):
                print(f"{o.step} is approved: its panel opens (or switches) to work mode, with 'WAITING FOR YOU: block "
                      f"{o.bid}', so the operator can Accept. Point at 'Accept' (not at a press before it).")
        except Exception:  # noqa: BLE001
            pass
