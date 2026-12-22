r"""A QGIS package per step and the index page of every step's packages (rows docs\block_rows\KIT_step_package_rows.md,
SP1-SP11; Cowork Panel Standard §3d; operator 2026-12-22).

    python common\viewers\step_package.py --config <cfg> --step N1b        the step's <id>.gpkg + <id>.qgz, the index page
    python common\viewers\step_package.py --config <cfg> page              the index page only
    python common\viewers\step_package.py --config <cfg> serve             the page on localhost; its links open QGIS
    python common\viewers\step_package.py --config <cfg> open              start the helper if needed, open the page
                                                                            (the overview's "Step packages" button, SP12)

The layers are the step's declared QGIS layers (StepDef.layers()), prepared exactly as a live QGIS request
(view_bridge._stacked: split per agent, ranked, stacked by build order). The package itself is written by QGIS's own
Python (step_package_qgis.py, the listener's style functions); this side prepares the spec, keeps the earlier package
(SP10) and writes the page. The step's own files are only read.
"""
import argparse
import glob
import html
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import cowork_paths  # noqa: E402

PORT = 8766


def port_for(cfg):
    """One port per workflow (its out_dir), so the DSM's and the flood study's pages can both be served."""
    import zlib
    k = os.path.normcase(os.path.normpath(cfg["out_dir"])) + "|" + os.environ.get("COWORK_WORKFLOW", "")
    return PORT + zlib.crc32(k.encode("utf-8")) % 200


def page_path(cfg):
    """The workflow's page (a variant of the same site, e.g. the network-first DSM workflow, has its own)."""
    v = os.environ.get("COWORK_WORKFLOW", "")
    return os.path.join(cfg["out_dir"], PAGE.replace(".html", f"_{v}.html") if v else PAGE)
PAGE = "step_packages.html"
ARCHIVE = "_packages"


def _norm(p):
    return os.path.normcase(os.path.normpath(str(p or "").split("|")[0]))


def _qgis_python(cfg):
    import view_bridge as vb
    qbin, _ = vb.tools(cfg)
    return os.path.join(qbin, "python-qgis-ltr.bat"), os.path.join(qbin, "qgis-ltr.bat")


def _load(cfg):
    cowork_paths.setup(dsm=False)
    cowork_paths.load_workflow(cfg)
    from cowork_ui import workflow as wf
    return wf


def _folder(cfg, wf, sid):
    sub = next(s[1] for s in wf.STEPS if s[0] == sid)
    return os.path.join(cfg["out_dir"], sub)


def _title(wf, sid):
    s = next(s for s in wf.STEPS if s[0] == sid)
    return s[2] if len(s) > 2 else sid


def _read(p, default=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return default


def spec(cfg, cfg_path, sid):
    """SP2-SP4: the package's layers, groups and project settings (no QGIS needed)."""
    wf = _load(cfg)
    import view_bridge as vb
    D = wf.DEF.step_def(cfg, cfg_path, sid)
    folder = _folder(cfg, wf, sid)
    req = vb._stacked(cfg, {"viewer": "qgis", "layers": list(D.layers() or [])})
    inside = os.path.normcase(os.path.normpath(folder)) + os.sep
    out = []
    for x in req["layers"]:
        own = _norm(x["path"]).startswith(inside)
        rk = x.get("rank") or []
        blk = rk[1] if len(rk) > 1 and isinstance(rk[1], str) and rk[1] else ""
        if x.get("kind") in ("raster", "surface"):
            grp = "Surfaces" if own else "Inputs: surfaces"
        elif own:
            grp = f"{sid} {blk}" if blk else sid
        else:
            grp = "Inputs (earlier steps, delivered data)"
        out.append(dict(x, group=grp, copy=bool(own and x.get("kind") == "vector")))
    ap = _read(os.path.join(folder, "approval.json")) or {}
    stamp = time.strftime("%Y-%m-%d %H:%M")
    state = f"approved {ap.get('date', '')} by {ap.get('approved_by') or ap.get('by') or '?'}" if ap.get("date") else "working copy"
    return {"step": sid, "title": f"{sid} - {_title(wf, sid)} (package of {stamp}, {state})", "date": stamp,
            "state": state, "approved": bool(ap.get("date")), "epsg": cfg.get("epsg"), "folder": folder,
            "gpkg": os.path.join(folder, f"{sid}.gpkg"), "qgz": os.path.join(folder, f"{sid}.qgz"),
            "layers": out, "base": vb.base_layers(cfg),
            "palette": os.path.join(os.path.dirname(HERE), "cowork_ui", "palette.json"), "listener_dir": HERE}


def _locked(folder, sid):
    """The current package's files that another program (QGIS with the project open) holds: they cannot be replaced."""
    out = []
    for ext in (".gpkg", ".qgz"):
        p = os.path.join(folder, sid + ext)
        if os.path.exists(p):
            try:
                os.rename(p, p + ".lockcheck")
                os.rename(p + ".lockcheck", p)
            except OSError:
                out.append(os.path.basename(p))
    return out


def _archive(folder, sid):
    """SP10: the earlier package to _packages\\<its date>\\ (gpkg + spec; its project is written again there)."""
    meta = _read(os.path.join(folder, f"{sid}_package.json"))
    if not meta or not os.path.exists(os.path.join(folder, f"{sid}.gpkg")):
        return None
    d = os.path.join(folder, ARCHIVE, meta["date"].replace(":", "").replace(" ", "_").replace("-", ""))
    os.makedirs(d, exist_ok=True)
    for ext in (".gpkg", ".qgz", "_package.json"):
        src = os.path.join(folder, sid + ext)
        if os.path.exists(src):
            shutil.move(src, os.path.join(d, sid + ext))
    meta.update(gpkg=os.path.join(d, f"{sid}.gpkg"), qgz=os.path.join(d, f"{sid}.qgz"), archived=True)
    for x in meta.get("layers", []):
        if x.get("copied_as"):
            x["path"] = os.path.join(d, f"{sid}.gpkg") + "|layername=" + x["copied_as"]
    json.dump(meta, open(os.path.join(d, f"{sid}_package.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    return d, meta


def _run_qgis(cfg, sp, mode):
    py, _ = _qgis_python(cfg)
    js = os.path.join(sp["folder"], f"_{sp['step']}_package_spec.json") if mode == "build" else \
        os.path.join(os.path.dirname(sp["qgz"]), f"_{sp['step']}_package_spec.json")
    json.dump(dict(sp, mode=mode), open(js, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    r = subprocess.run([py, os.path.join(HERE, "step_package_qgis.py"), js], capture_output=True, text=True,
                       encoding="utf-8", errors="replace",
                       env=dict(os.environ, COWORK_PALETTE=sp["palette"], PYTHONIOENCODING="utf-8"))
    for ln in (r.stdout or "").splitlines():
        if ln.strip():
            print("  " + ln)
    if r.returncode:
        print((r.stderr or "")[-2000:])
    try:
        os.remove(js)
    except OSError:
        pass
    return "project written: " in (r.stdout or "")      # QGIS's exit code at shutdown is not reliable (SP8)


def build(cfg, cfg_path, sid):
    """SP1-SP6, SP10: the step's package; the earlier one kept; the record and the page."""
    sp = spec(cfg, cfg_path, sid)
    print(f"{sid}: {len(sp['layers'])} layer(s), {sum(1 for x in sp['layers'] if x['copy'])} copied into "
          f"{os.path.basename(sp['gpkg'])}")
    lk = _locked(sp["folder"], sid)
    if lk:
        raise SystemExit(f"{sid}: {', '.join(lk)} is open in another program (QGIS with the {sid} package open): close "
                         "that project in QGIS (or QGIS), then make the package again. Nothing was changed.")
    old = _archive(sp["folder"], sid)
    if old:
        d, meta = old
        ok = _run_qgis(cfg, dict(meta, palette=sp["palette"], listener_dir=HERE), "project")
        print(f"earlier package ({meta['date']}) kept in {d}" + ("" if ok else " (its project could not be rewritten)"))
    ok = _run_qgis(cfg, sp, "build")
    if not ok:
        raise SystemExit(f"{sid}: the package was not written (see above)")
    p = page(cfg)
    print(f"written {sp['gpkg']}\n        {sp['qgz']}\nindex page {p}")
    return sp


# ------------------------------------------------------------------ SP9: the index page

def packages(cfg):
    """Every step in the workflow's order with its packages, newest first."""
    wf = _load(cfg)
    rows = []
    for s in wf.STEPS:
        sid = s[0]
        try:
            folder = _folder(cfg, wf, sid)
        except StopIteration:
            continue
        pk = []
        cur = _read(os.path.join(folder, f"{sid}_package.json"))
        if cur:
            pk.append(cur)
        for m in sorted(glob.glob(os.path.join(folder, ARCHIVE, "*", f"{sid}_package.json")), reverse=True):
            x = _read(m)
            if x:
                pk.append(x)
        ap = _read(os.path.join(folder, "approval.json")) or {}
        rows.append({"step": sid, "title": _title(wf, sid), "approved": ap.get("date", ""), "by": ap.get("approved_by") or ap.get("by", ""),
                     "packages": pk, "folder": folder})
    return rows


def _stale(cfg, m):
    """Out of date (SP6): a file of the step's own layers is newer than the package."""
    try:
        t = time.mktime(time.strptime(m["date"], "%Y-%m-%d %H:%M"))
    except (KeyError, ValueError):
        return False
    for x in m.get("layers", []):
        src = x.get("source") or ""
        f = src.split("|")[0]
        if x.get("copied_as") and os.path.exists(f) and os.path.getmtime(f) > t + 60:
            return True
    return False


def page(cfg):
    rows = packages(cfg)
    out = page_path(cfg)
    e = html.escape
    h = ["<!DOCTYPE html><html><head><meta charset='utf-8'><title>Step packages - QGIS</title><style>",
         "body{font-family:Segoe UI,Arial;margin:24px;color:#222}h1{font-size:20px}table{border-collapse:collapse;"
         "width:100%}td,th{border-bottom:1px solid #ddd;padding:6px 8px;text-align:left;vertical-align:top;font-size:13px}"
         "th{background:#f3f3f3}.step{font-weight:bold;font-size:14px}.old{color:#777}.cur{background:#f6fbf4}"
         ".btn{background:#2f7d32;color:#fff;border:0;padding:5px 10px;border-radius:4px;cursor:pointer}"
         ".btn2{background:#eee;border:1px solid #bbb;padding:4px 8px;border-radius:4px;cursor:pointer}"
         ".warn{color:#b35900}#msg{margin:10px 0;padding:8px;background:#fff8d6;display:none}</style></head><body>",
         "<h1>Step packages: the record of each step in QGIS</h1>",
         f"<p>Every step of the workflow, in order. Each package is the step's layers as they were when it was made "
         f"(newest first); <b>Open in QGIS</b> opens that project. Page written {time.strftime('%Y-%m-%d %H:%M')}.</p>",
         "<div id='msg'></div><table><tr><th>Step</th><th>Approved</th><th>Package</th><th>State</th>"
         "<th>Layers</th><th></th></tr>"]
    for r in rows:
        pk = r["packages"]
        head = (f"<td class='step'>{e(r['step'])}<br><span style='font-weight:normal'>{e(r['title'])}</span></td>"
                f"<td>{e(r['approved'] or '-')}{('<br>' + e(r['by'])) if r['by'] else ''}</td>")
        if not pk:
            h.append(f"<tr>{head}<td colspan='4' class='old'>no package yet</td></tr>")
            continue
        for i, m in enumerate(pk):
            q = m.get("qgz", "")
            st = "earlier package" if m.get("archived") else ("<span class='warn'>out of date: make it again</span>"
                                                              if _stale(cfg, m) else "current")
            groups = sorted({x.get("group", "") for x in m.get("layers", [])})
            h.append(f"<tr class='{'old' if i else 'cur'}'>{head if i == 0 else '<td></td><td></td>'}"
                     f"<td>{e(m.get('date', ''))}<br>{e(m.get('state', ''))}</td><td>{st}</td>"
                     f"<td>{len(m.get('layers', []))} layers<br><span class='old'>{e(', '.join(groups))}</span></td>"
                     f"<td><button class='btn' onclick=\"openq('{e(q.replace(chr(92), '/'))}',this)\">Open in QGIS</button> "
                     f"<button class='btn2' onclick=\"copyp('{e(q.replace(chr(92), '/'))}')\">Copy path</button></td></tr>")
    h.append("</table><script>"
             "function msg(t){var m=document.getElementById('msg');m.style.display='block';m.innerHTML=t;}"
             f"function openq(p,b){{if(b){{b.disabled=true;setTimeout(()=>{{b.disabled=false}},90000);}}"
             f"fetch('http://127.0.0.1:{port_for(cfg)}/open?p='+encodeURIComponent(p)).then(r=>r.json())"
             ".then(j=>msg(j.ok?'QGIS is opening '+p+' - it takes about a minute and opens in a new window.':'Not opened: '+j.why)).catch(e=>msg('The helper that opens QGIS "
             "is not running: start <b>START step packages.bat</b> (in the project folder), or copy the path and open "
             "it in QGIS (Project, Open).'));}"
             "function copyp(p){navigator.clipboard.writeText(p.split('/').join('\\\\'));msg('Copied: '+p);}"
             "</script></body></html>")
    open(out, "w", encoding="utf-8").write("\n".join(h))
    return out


# ------------------------------------------------------------------ SP11: the local helper

def serve(cfg, port=None):
    port = port or port_for(cfg)
    """The page on 127.0.0.1; /open?p=<qgz> starts QGIS on a package of this workflow (only .qgz under out_dir)."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from urllib.parse import parse_qs, urlparse
    _, qgis = _qgis_python(cfg)
    root = os.path.normcase(os.path.normpath(cfg["out_dir"])) + os.sep
    started = {}                                            # SP15: package -> when its QGIS was started

    class H(BaseHTTPRequestHandler):
        def _send(self, code, body, ctype="application/json"):
            b = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype + "; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):  # noqa: N802
            u = urlparse(self.path)
            if u.path in ("/", "/" + PAGE):
                return self._send(200, open(page(cfg), encoding="utf-8").read(), "text/html")
            if u.path == "/open":
                p = os.path.normpath((parse_qs(u.query).get("p") or [""])[0])
                if not (p.lower().endswith(".qgz") and os.path.normcase(p).startswith(root) and os.path.exists(p)):
                    return self._send(200, json.dumps({"ok": False, "why": "not a package of this workflow"}))
                k = os.path.normcase(p)
                if time.time() - started.get(k, 0) < 90:
                    return self._send(200, json.dumps({"ok": False, "why": "already opening (started " + time.strftime(
                        "%H:%M:%S", time.localtime(started[k])) + ") - it takes about a minute, in a new window"}))
                started[k] = time.time()
                subprocess.Popen(f'"{qgis}" --project "{p}"', creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)
                                 | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
                print(time.strftime("%H:%M:%S"), "QGIS opened on", p, flush=True)
                return self._send(200, json.dumps({"ok": True}))
            return self._send(404, json.dumps({"ok": False, "why": "unknown"}))

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    print(f"step packages: http://127.0.0.1:{port}/  (close this window to stop)", flush=True)
    import threading
    sys.path.insert(0, os.path.dirname(HERE))
    import code_sync                                   # CS6 (rows KIT_code_sync): restart when this code changes
    code_sync.register("helper")
    restart = {"go": False}

    def watch_code():
        while True:
            time.sleep(10)
            if code_sync.changed():
                restart["go"] = True
                srv.shutdown()
                return
    threading.Thread(target=watch_code, daemon=True).start()
    srv.serve_forever()
    srv.server_close()
    code_sync.unregister()
    if restart["go"]:
        print(time.strftime("%H:%M:%S"), "code changed: restarting the helper", flush=True)
        subprocess.Popen([sys.executable] + sys.argv, cwd=os.getcwd(),
                         creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))


def open_page(cfg, cfg_path):
    """SP12: the page in the browser, served by the helper (started here when it is not running yet)."""
    import urllib.request
    import webbrowser
    url = f"http://127.0.0.1:{port_for(cfg)}/"

    def up():
        try:
            urllib.request.urlopen(url, timeout=2).read(10)
            return True
        except Exception:  # noqa: BLE001
            return False
    if not up():
        py = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        subprocess.Popen([py if os.path.exists(py) else sys.executable, os.path.abspath(__file__), "--config",
                          os.path.abspath(cfg_path), "serve"],
                         creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)
                         | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
        for _ in range(40):
            time.sleep(0.25)
            if up():
                break
    webbrowser.open(url)
    return url


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--step")
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("cmd", nargs="?", default="build", choices=["build", "page", "serve", "open"])
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding="utf-8"))
    if a.cmd == "serve":
        page(cfg)
        return serve(cfg, a.port)
    if a.cmd == "open":
        return print(open_page(cfg, a.config))
    if a.cmd == "page":
        return print(page(cfg))
    if not a.step:
        raise SystemExit("--step <id> is needed to build a package")
    build(cfg, a.config, a.step)


if __name__ == "__main__":
    main()
