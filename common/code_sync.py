"""Code sync (rows docs/block_rows/KIT_code_sync_rows.md CS1, CS2, CS8): does a running program run older code than
the files on disk?

A program's code identity is the list of the project's source files it has loaded (every module in sys.modules whose
file is under the project folder, plus its own script), each with its size and modified time, taken at start. No
version number is kept by hand. Standard library only: QGIS's Python imports this too.

    register(kind)            at a program's start, after its imports: writes %LOCALAPPDATA%\\cowork\\running\\<pid>.json
    changed()                 -> '' or the first file that changed since register() (this process)
    unregister()              at a clean exit
    python common\\code_sync.py list     every live program and whether its code is older than the files
"""
import json
import os
import sys
import time

ROOT = os.path.normcase(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))    # the project folder
FOLDER = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "cowork", "running")
_ME = {"files": None, "path": None}


def _stat(p):
    try:
        s = os.stat(p)
        return [s.st_size, int(s.st_mtime)]
    except OSError:
        return None


def loaded_files(extra=()):
    """CS1: {file: [size, mtime]} of the project's source files this process has loaded (+ extra files)."""
    out = {}
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", None)
        if not f:
            continue
        f = os.path.normcase(os.path.abspath(f))
        if f.endswith(".pyc"):
            f = f[:-1]
        if f.startswith(ROOT + os.sep) and os.sep + "__pycache__" + os.sep not in f:
            out[f] = _stat(f)
    for f in extra:
        if f:
            f = os.path.normcase(os.path.abspath(f))
            out[f] = _stat(f)
    return {k: v for k, v in out.items() if v}


def register(kind, extra=(), argv=None):
    """CS2: record this program and the files it runs. Safe to call more than once (the list is taken again)."""
    script = os.path.abspath(sys.argv[0]) if sys.argv and sys.argv[0] else ""
    files = loaded_files(list(extra) + ([script] if script.endswith(".py") else []))
    _ME["files"] = files
    rec = {"pid": os.getpid(), "kind": kind, "script": script, "argv": list(argv if argv is not None else sys.argv),
           "python": sys.executable, "cwd": os.getcwd(), "started": time.strftime("%Y-%m-%d %H:%M:%S"),
           "files": files}
    try:
        os.makedirs(FOLDER, exist_ok=True)
        p = os.path.join(FOLDER, f"{os.getpid()}.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(rec, f)
        _ME["path"] = p
    except OSError:
        pass
    return rec


def _diff(files):
    for f, st in (files or {}).items():
        now = _stat(f)
        if now != st:
            when = time.strftime("%m-%d %H:%M", time.localtime(now[1])) if now else "removed"
            return f"{os.path.basename(f)} ({when})"
    return ""


def changed():
    """CS5 / CS6: '' when the files this process loaded are unchanged, else the first changed one 'name (mm-dd HH:MM)'."""
    return _diff(_ME["files"]) if _ME["files"] else ""


def unregister():
    try:
        if _ME["path"]:
            os.remove(_ME["path"])
    except OSError:
        pass


def _alive(pid):
    if os.name == "nt":
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))       # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
        ctypes.windll.kernel32.CloseHandle(h)
        return code.value == 259                                                # STILL_ACTIVE
    try:
        os.kill(int(pid), 0)
        return True
    except OSError:
        return False


def running():
    """CS2 / CS8: [record + 'old': '' or the changed file] of every live program; dead ones' files are removed."""
    out = []
    if not os.path.isdir(FOLDER):
        return out
    for n in sorted(os.listdir(FOLDER)):
        p = os.path.join(FOLDER, n)
        try:
            r = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not _alive(r.get("pid", 0)):
            try:
                os.remove(p)
            except OSError:
                pass
            continue
        r["old"] = _diff(r.get("files"))
        out.append(r)
    return out


def old_lines():
    """CS8: one line per live program that runs older code ([] when none)."""
    return [f"OLD CODE RUNNING: {r['kind']} {os.path.basename(r.get('script') or '?')} pid {r['pid']} "
            f"(started {r.get('started', '?')[5:16]}; {r['old']} changed since)" for r in running() if r.get("old")]


def main():
    rs = running()
    if not rs:
        print("no registered program is running")
    for r in rs:
        print(f"{'OLD ' if r['old'] else 'ok  '} {r['kind']:9} pid {r['pid']:>6}  started {r.get('started', '?')[5:16]}  "
              f"{os.path.basename(r.get('script') or '?')}" + (f"  - {r['old']} changed since" if r["old"] else ""))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "list":
        main()
    else:
        print(__doc__)
