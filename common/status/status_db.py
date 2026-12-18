r"""
The central status register (2026-12-06, operator: "what other dependent relationships can be built to be central
status and help keep actions from being forgotten - point clouds built for Potree, each DSM as output for input
to the next ... I don't know how you are keeping the status if not in a table or small DB").

One table of everything the DSM workflow makes, what each is built from, who uses it and whether it is current:

    artifact   the surfaces, point classes, vector layers, the 3D (Potree) and QT Modeler copies, the HEC-RAS
               terrain, the QField package ... (CATALOG below: id, title, producing step / block, file, inputs,
               users, how to rebuild)
    status     current · out of date (an input is newer, or the DSM chain says so) · not built yet · missing
    owed       every artifact that is out of date or missing while its step is under way or approved: an action
               that must not be forgotten (shown on the overview: "Owed actions (N)")

Stored in <out_dir>\status.db (SQLite, WAL: the panels, QGIS, the 3D server and the AI agent can read it at the
same time): table `artifact` (the last status of each), `build` (every recorded build: who, when, from what),
`check` (each status run). Builders record a build with record(cfg, id, by, note) - chain.stamp and the 3D copy
build do; the rest is read from the files (their time) and the existing records (chain.json, clouds.json,
register.json), so nothing has to be rebuilt for the register to work.

    python status_db.py --config sites\<site>\dsm_site.json status      the table + owed actions
    python status_db.py --config ... write                             + ..\..\docs\artifacts.md (handover)
    python status_db.py --config ... record <id> [--note ...]          record a build by hand

Status rules: an artifact is OUT OF DATE when one of its inputs (files) is newer than it by more than 60 s, or,
for a DSM-chain surface, when chain.py says so (decisions count there, not only file times); a 3D copy when
clouds.json's source time differs from the source. NOT BUILT when its file is not there and its step has not
been approved; MISSING when its step is approved and the file is not there. Every rule's reason is in the table.
"""
import argparse
import glob
import json
import os
import sqlite3
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))       # common\ (Phase 2 shared base, 2026-12-06)
import cowork_paths  # noqa: E402
cowork_paths.setup()
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
SLACK_S = 60.0
_DIRCACHE = {}


def _o(cfg, *p):
    return os.path.join(cfg["out_dir"], *p)


def _read(p, default=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def _mtime(p):
    """A file's time; a folder's newest file (cached 60 s); None if not there."""
    if not p:
        return None
    if p.startswith("glob:"):                     # several files (e.g. the 3D copy's blocks): the newest
        ts = [os.path.getmtime(q) for q in glob.glob(p[5:])]
        return max(ts) if ts else None
    p = p.split("|")[0]
    if os.path.isfile(p):
        return os.path.getmtime(p)
    if os.path.isdir(p):
        c = _DIRCACHE.get(p)
        if c and time.time() - c[0] < 60:
            return c[1]
        m = None
        try:
            for e in os.scandir(p):
                if e.is_file():
                    t = e.stat().st_mtime
                    m = t if m is None or t > m else m
        except OSError:
            pass
        _DIRCACHE[p] = (time.time(), m)
        return m
    return None


def _when(t):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(t)) if t else ""


def _approved(cfg, folder):
    return os.path.exists(_o(cfg, folder, "approval.json"))


def workflow_key(cfg):
    """The config's workflow key (cowork_project.json, SP2)."""
    return cowork_paths.workflow_key(cfg)


def catalog(cfg):
    r"""[(id, title, step, block, folder of the step, path, [input ids], users, how to rebuild)] - the workflow's
    artifacts in order, from the workflow's own catalog module (cowork_project.json 'catalog', SP3)."""
    mod = cowork_paths.catalog_module(cfg)
    return mod.catalog(cfg) if mod else []


def _decl(cfg, attr, default=None):
    """A declaration of the config's workflow's catalog module (HOOKED, EXCLUDE, CHAIN_ARTIFACTS ...)."""
    try:
        mod = cowork_paths.catalog_module(cfg)
    except Exception:  # noqa: BLE001
        mod = None
    return getattr(mod, attr, default) if mod else default


def hooked(cfg):
    """The artifacts whose builders must record each build themselves (who, from what); the step layers added in
    the audit are recorded by the safety net in save() ("seen by the register")."""
    return set(_decl(cfg, "HOOKED", set()) or set())


# files in a step folder that are not artifacts, and why (audit 2026-12-06; a workflow adds its own: EXCLUDE in its catalog)
EXCLUDE = [
    (r"\.json$", "a record or decision file (step state: approval, blocks, marks, AI suggestions, reports); "
                  "decisions count in a rebuild chain"),
    (r"_\d{6}\.tif$|_before|_renumbered|_kept|_old|_backup|_proposed", "a kept earlier copy or a proposal"),
]


def relations(cfg):
    """What the catalog rows cannot say, declared by the workflow (Cowork Standard 2026-12-09: the kit names no ids):
    optional  {artifact: {inputs used only when they exist}}
    link_steps {step: what it is} - rows that are another workflow's products, seen through a link
    back_links {(artifact, input): reason} - dependencies against the step / block order, on purpose
    accepted {(artifact, input): reason} - built on that input AS IT IS: the input must exist, its own out-of-date state
                (from an earlier step) does not make the artifact red; it is out of date only when the input is built again"""
    out = {"optional": {}, "link_steps": {}, "back_links": {}, "accepted": {}}
    mod = cowork_paths.catalog_module(cfg)
    for k, attr in (("optional", "OPTIONAL"), ("link_steps", "LINK_STEPS"), ("back_links", "BACK_LINKS"),
                    ("accepted", "ACCEPTED")):
        out[k] = dict(getattr(mod, attr, {}) or {})
    return out


def excluded(name, cfg=None):
    """The reason a step-folder file is not an artifact, or None (the kit's generic patterns, then the workflow's)."""
    import re as _re
    for pat, why in EXCLUDE + (list(_decl(cfg, "EXCLUDE", []) or []) if cfg else []):
        if _re.search(pat, name, _re.I):
            return why
    return None


def _potree_state(cfg, layer, src_path):
    """(built time, reason or None) of a 3D copy from clouds.json's records."""
    try:
        import potree_view as pv
        cj = _read(pv.paths(cfg)["manifest"]) or {}
    except Exception:  # noqa: BLE001
        return None, "the 3D viewer's manifest cannot be read"
    b = (cj.get("built") or {}).get(layer)
    if not b:
        return None, None
    t = time.mktime(time.strptime(b["date"], "%Y-%m-%d %H:%M")) if b.get("date") else None
    sm = _mtime(src_path)
    if b.get("src_mtime") and sm and abs(float(b["src_mtime"]) - sm) > 2:
        return t, f"built from the source of {_when(float(b['src_mtime']))}; the source is now {_when(sm)}"
    return t, None


def status(cfg, sync_by=None, events=True):
    """[{id, title, step, block, path, built, state, why, users, action, owed}] in catalog order. events (2026-12-08):
    the state comes from the event table (controller.py: lineage, set-asides) - file times only for existence and
    for builds nobody recorded (recorded as 'seen', or as `sync_by`'s when a panel job just ended)."""
    cat = catalog(cfg)
    by = {c[0]: c for c in cat}
    try:
        import chain
        ch = chain.state(cfg) or {}
    except Exception:  # noqa: BLE001
        ch = {}
    CHAIN = dict(_decl(cfg, "CHAIN_ARTIFACTS", {}) or {})       # artifacts whose state also follows the rebuild chain
    out, res = [], {}
    # evaluate in dependency order (audit 2026-12-06: an input listed after its user was silently ignored);
    # rows come back in catalog order
    order, seen = [], set()

    def visit(a, stack=()):
        if a in seen or a not in by:
            return
        if a in stack:
            raise ValueError(f"status register: a loop in the links at {a}")
        for i in by[a][6]:
            visit(i, stack + (a,))
        seen.add(a)
        order.append(a)
    for c in cat:
        visit(c[0])
    for aid in order:
        _, title, step, block, folder, path, inputs, users, action = by[aid]
        if path and path.startswith("potree:"):
            src = by[inputs[0]][5] if inputs else None
            t, why = _potree_state(cfg, path.split(":", 1)[1], src)
        else:
            t, why = _mtime(path), None
        appr = _approved(cfg, folder)
        if t is None:
            state = "missing" if appr else "not built"
            why = why or ("no file" + (f": {path}" if path and not path.startswith("potree:") else "")
                          if path else "no path known (not configured)")
        elif why:
            state = "out of date"
        else:
            state, why = "current", ""
            c_ = ch.get(CHAIN.get(aid)) if aid in CHAIN else None
            if isinstance(c_, dict) and c_.get("current") is False:      # chain.state: {"current", "reasons"}
                state, why = "out of date", "DSM chain: " + ("; ".join(map(str, c_.get("reasons") or [])) or "not current")
            else:
                late = [(i, res[i]["built"]) for i in inputs if i in res and res[i]["built"] and t
                        and res[i]["built"] - t > SLACK_S]
                stale_in = [i for i in inputs if i in res and res[i]["state"] in ("out of date", "missing")]
                if late:
                    state = "out of date"
                    why = "; ".join(f"{by[i][1]} is newer ({_when(b)}) than this ({_when(t)})" for i, b in late)
                elif stale_in:
                    state = "out of date"
                    why = "built from " + ", ".join(by[i][1] for i in stale_in) + ", which is itself not current"
        started = appr or any(os.path.exists(_o(cfg, folder, f)) for f in ("blocks.json", "blocks_shown.json"))
        owed = state in ("out of date", "missing") or (state == "not built" and started and appr)
        r = {"id": aid, "title": title, "step": step, "block": block, "path": path, "built": t, "state": state,
             "why": why, "users": users, "action": action, "owed": owed, "inputs": inputs}
        res[aid] = r
    out = [res[c[0]] for c in cat]
    if events:
        try:
            import controller
            out = controller.overlay(cfg, out, by=sync_by)
        except Exception as e:  # noqa: BLE001 - the file-time state stays when the table cannot be read
            for r in out:
                r.setdefault("why", "")
            print(f"(status register: events not read: {e})")
    return out


def owed(cfg):
    return [r for r in status(cfg) if r["owed"]]


# ---------------------------------------------------------------- the database
def db_path(cfg):
    return _o(cfg, "status.db")


def _db(cfg):
    con = sqlite3.connect(db_path(cfg), timeout=10)
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript("""
        CREATE TABLE IF NOT EXISTS artifact (id TEXT PRIMARY KEY, title TEXT, step TEXT, block TEXT, path TEXT,
            inputs TEXT, users TEXT, action TEXT, built TEXT, state TEXT, why TEXT, owed INTEGER, checked TEXT);
        CREATE TABLE IF NOT EXISTS build (id INTEGER PRIMARY KEY AUTOINCREMENT, artifact TEXT, at TEXT, by TEXT,
            note TEXT, inputs TEXT);
        CREATE TABLE IF NOT EXISTS "check" (at TEXT, n INTEGER, current INTEGER, owed INTEGER);
    """)
    return con


def save(cfg, rows=None):
    """Write the present status into status.db (the overview and the check call this)."""
    rows = rows if rows is not None else status(cfg)
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    con = _db(cfg)
    try:
        # the safety net (audit 2026-12-06): a file whose time changed since the last check without a recorded
        # build gets one, "seen by the register" - so the history is complete even for a builder with no hook
        prev = dict(con.execute("SELECT id, built FROM artifact").fetchall())
        for r in rows:
            b = _when(r["built"])
            if b and r["id"] in prev and prev[r["id"]] and prev[r["id"]] != b:
                last = con.execute("SELECT at FROM build WHERE artifact=? ORDER BY id DESC LIMIT 1",
                                   (r["id"],)).fetchone()
                if not last or last[0][:16] < b:
                    con.execute("INSERT INTO build (artifact, at, by, note, inputs) VALUES (?,?,?,?,?)",
                                (r["id"], b + ":00", "seen by the register", "file time changed; no builder record",
                                 json.dumps({i: "" for i in r["inputs"]})))
        con.executemany("INSERT OR REPLACE INTO artifact VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        [(r["id"], r["title"], r["step"], r["block"], r["path"], json.dumps(r["inputs"]), r["users"],
                          r["action"], _when(r["built"]), r["state"], r["why"], int(r["owed"]), now) for r in rows])
        con.execute('INSERT INTO "check" VALUES (?,?,?,?)', (now, len(rows),
                                                              sum(r["state"] == "current" for r in rows),
                                                              sum(r["owed"] for r in rows)))
        con.commit()
    finally:
        con.close()
    return rows


def record(cfg, aid, by="", note=""):
    """A builder made `aid`: one row in `build` with the inputs' times (chain.stamp and the 3D copy build call
    this; failures never stop the builder)."""
    try:
        cat = {c[0]: c for c in catalog(cfg)}
        ins = {i: _when(_mtime(cat[i][5])) for i in (cat.get(aid, [None] * 7)[6] or []) if i in cat}
        con = _db(cfg)
        try:
            con.execute("INSERT INTO build (artifact, at, by, note, inputs) VALUES (?,?,?,?,?)",
                        (aid, time.strftime("%Y-%m-%d %H:%M:%S"), by, note, json.dumps(ins)))
            con.commit()
        finally:
            con.close()
    except Exception:  # noqa: BLE001
        pass
    try:                       # audit fix 2026-12-09: the controller's event table is the one that decides status;
        import controller      # a builder's record goes there too, with its lineage (was only in `build`)
        controller.record(cfg, "built", [aid], by or "builder", note)
    except Exception:  # noqa: BLE001
        pass


def history(cfg, aid=None, n=20):
    con = _db(cfg)
    try:
        q = "SELECT artifact, at, by, note FROM build" + (" WHERE artifact=?" if aid else "") + " ORDER BY id DESC LIMIT ?"
        return con.execute(q, ((aid, n) if aid else (n,))).fetchall()
    finally:
        con.close()


# ---------------------------------------------------------------- the table for handovers
def write_md(cfg, rows=None, path=None):
    rows = rows or save(cfg)
    w = cowork_paths.workflow(cfg)
    path = path or os.path.join(ROOT, "docs", w.get("artifacts_md") or f"artifacts_{w.get('key', 'workflow')}.md")
    ow = [r for r in rows if r["owed"]]
    L = ["# Artifacts and their status — " + (w.get("title") or w.get("key", "")), "",
         "Generated by `common\\status\\status_db.py write` from the files and `status.db` (do not edit by hand). "
         "Read with every handover, with `docs\\panel_capabilities.md` and `docs\\viewer_features.md`.", "",
         f"Site: `{cfg['out_dir']}` · checked {time.strftime('%Y-%m-%d %H:%M')} · {len(rows)} artifacts, "
         f"{sum(r['state'] == 'current' for r in rows)} current, {len(ow)} owed.", "",
         "## Owed actions", ""]
    L += [f"- **{r['title']}** ({r['step']} {r['block']}): {r['state']} — {r['why']}. Do: {r['action']}." for r in ow] \
        or ["- none"]
    L += ["", "## All artifacts (in workflow order)", "",
          "| Step | Artifact | Built | Status | Built from | Used by | Rebuild with |", "|---|---|---|---|---|---|---|"]
    t = {r["id"]: r["title"] for r in rows}
    for r in rows:
        st = r["state"] + (f": {r['why']}" if r["why"] and r["state"] != "current" else "")
        L.append(f"| {r['step']} {r['block']} | {r['title']} | {_when(r['built'])} | {st} | "
                 f"{', '.join(t.get(i, i) for i in r['inputs']) or '-'} | {r['users']} | {r['action']} |")
    L += ["", "## Links not tracked yet", ""] + [f"- {x}" for x in (_decl(cfg, "NOT_TRACKED", []) or [])] + \
        ["- Review lists in QGIS (`review*.gpkg`) refresh themselves when their panel opens: not listed."]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    open(path, "w", encoding="utf-8").write("\n".join(L) + "\n")
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("write")
    r = sub.add_parser("record")
    r.add_argument("id")
    r.add_argument("--note", default="")
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding="utf-8"))
    if a.cmd == "record":
        record(cfg, a.id, "by hand", a.note)
        print("recorded", a.id)
        return
    rows = save(cfg)
    for r in rows:
        print(f"{r['step']:3s} {r['block']:2s} {r['state']:12s} {'OWED ' if r['owed'] else '     '}{r['title']}"
              + (f"  - {r['why']}" if r["why"] and r["state"] != "current" else ""))
    if a.cmd == "write":
        print("written", write_md(cfg, rows))


if __name__ == "__main__":
    main()
