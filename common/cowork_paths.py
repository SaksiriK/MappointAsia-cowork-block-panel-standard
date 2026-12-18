r"""
Where the shared cowork code lives (Phase 2, 2026-12-06: the shared base lifted out of dsm\tools, used by the city
DSM workflow D0-D9 and the flood workflow F1-F7).

    common\cowork_ui\   the engine, overview, step panel parts, palette, generic block step panel
    common\viewers\     viewer bridge (QGIS / QT Modeler / 3D), QGIS listener, review lists, Potree 3D viewer,
                        HEC-RAS controller hook
    common\status\      central status register, rebuild chain, change register
    common\checks\      capability / viewer / register checks for both workflows

A module moved here keeps a forwarding stub of the same name in dsm\tools (it runs this file under the stub's
name), so `import chain` and `python dsm\tools\chain.py ...` work unchanged. The shared modules still import some
DSM tools lazily (inside functions that only run for D-steps); dsm\tools is on the path for that, after the shared
folders.

    import cowork_paths; cowork_paths.setup()        # every shared module and launcher calls this first
    cowork_paths.script("potree_view.py")            # the real file of a shared or DSM script
"""
import importlib
import importlib.util
import json
import os
import sys

COMMON = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(COMMON)
SHARED = [os.path.join(COMMON, d) for d in ("status", "viewers", "checks")]
PROJECT_FILE = os.path.join(ROOT, "cowork_project.json")     # rows KIT_split_rows.md SP1: the project's workflows
PALETTE = os.path.join(COMMON, "cowork_ui", "palette.json")
# 2026-12-15 (operator): the cowork standard and methods live in the project, kept with the kit (was E:\AI cowork
# methodology and E:\AI methodologies)
METHODOLOGY = os.path.join(ROOT, "methodology")
STANDARD = os.path.join(METHODOLOGY, "standard")
METHODS = os.path.join(METHODOLOGY, "methods")


_PROJECT = None


def project():
    """The project's workflow declarations (cowork_project.json at the project root, SP1); {} when there is none."""
    global _PROJECT
    if _PROJECT is None:
        try:
            _PROJECT = json.load(open(PROJECT_FILE, encoding="utf-8"))
        except (OSError, ValueError):
            _PROJECT = {}
    return _PROJECT


def workflows():
    return list(project().get("workflows") or [])


def folders():
    """The workflows' code folders, in the project file's order (each once)."""
    out = []
    for w in workflows():
        d = os.path.normpath(os.path.join(ROOT, w.get("folder", "")))
        if w.get("folder") and d not in out:
            out.append(d)
    return out


def workflow(cfg):
    """The declaration of the workflow a config belongs to (SP2): the first whose detect_keys it has, else the default."""
    ws = workflows()
    for w in ws:
        if any(k in (cfg or {}) for k in w.get("detect_keys") or []):
            return w
    return next((w for w in ws if w.get("default")), ws[0] if ws else {})


def workflow_key(cfg):
    return workflow(cfg).get("key", "")


def _on_path(w):
    d = os.path.normpath(os.path.join(ROOT, w.get("folder", "")))
    if w.get("folder") and d not in sys.path:
        sys.path.insert(0, d)


def load_workflow(cfg, variant=None):
    """Import the config's workflow module (it sets the shared engine's steps) - or the variant named in
    COWORK_WORKFLOW when it is one of this workflow's - and return the module name used."""
    w = workflow(cfg)
    _on_path(w)
    v = variant if variant is not None else os.environ.get("COWORK_WORKFLOW")
    name = v if v and v in (w.get("variants") or {}) else w.get("module")
    if name:
        importlib.import_module(name)
    return name or ""


def catalog_module(cfg):
    """The module with the config's workflow's artifact catalog and declarations (status register, SP3)."""
    w = workflow(cfg)
    _on_path(w)
    return importlib.import_module(w["catalog"]) if w.get("catalog") else None


def configs(key=None):
    """[path] of the project's site files (cowork_project.json workflows[].configs, globs from the project folder);
    one workflow's with key."""
    import glob
    out = []
    for w in workflows():
        if key and w.get("key") != key:
            continue
        for g in w.get("configs") or []:
            out += sorted(glob.glob(os.path.join(ROOT, *g.split("/"))))
    return out


def viewer_table(name):
    """The project's table for a viewer (cowork_project.json viewers.<name>: a module on the workflows' folders, e.g.
    the 3D layers for Potree, SP5); None when the project declares none."""
    mod = (project().get("viewers") or {}).get(name)
    if not mod:
        return None
    for d in folders():
        if d not in sys.path:
            sys.path.append(d)
    try:
        return importlib.import_module(mod)
    except ImportError:
        return None


def site_file(cfg):
    """The file name of the config's workflow's site file (e.g. the one a viewer re-reads from out_dir)."""
    return workflow(cfg).get("site_file") or "site.json"


def setup(dsm=True):
    """The shared folders first on sys.path (and common\\ for the cowork_ui package); the project's workflow folders
    last (dsm=False: not them)."""
    for d in reversed([COMMON] + SHARED):
        if d not in sys.path:
            sys.path.insert(0, d)
    if dsm:
        for d in folders():
            if d not in sys.path:
                sys.path.append(d)


def script(name):
    """The real path of a script by file name: a shared one, else a workflow's (project file order)."""
    for d in SHARED + [os.path.join(COMMON, "cowork_ui")] + folders():
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    return os.path.join((folders() or [COMMON])[0], name)


def forward(stub_name, stub_file, real):
    """Run the shared module `real` (a path) under the stub's module name (`__main__` when run as a script), so
    the stub and the shared module are one module object."""
    spec = importlib.util.spec_from_file_location(stub_name, real)
    mod = importlib.util.module_from_spec(spec)
    if stub_name == "__main__":
        # run as a script: like `python <real file>` - multiprocessing's spawn then re-imports the real file by its
        # path in the workers (with a spec named __main__ it found no main module and the workers hung)
        mod.__spec__ = None
    sys.modules[stub_name] = mod
    spec.loader.exec_module(mod)
    return mod
