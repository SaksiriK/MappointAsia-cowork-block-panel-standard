r"""
"Open in HEC-RAS editor" for the cowork panels (Phase 2 shared base, 2026-12-06; methodology 07): HEC-RAS is opened
through its own controller (COM `RAS701.HECRASController`) on a project, with a plan made current and, if asked,
one editor open - so the operator lands where the block's instruction card says, without the AI agent driving the
window. The AI agent never clicks in HEC-RAS; the operator works there and closes it.

Rules (lessons 2026-12-06):
  - never while a model computes: refused if a run is going (RasUnsteady / RasGeomPreprocess / RasProcess, or a
    Ras.exe started with -c); a QuitRas() probe once killed a running test
  - never a second HEC-RAS on the same project: refused while a HEC-RAS window is open (it could save over files
    the tools wrote)
  - the controller is held by a small PowerShell helper (no extra Python package): HEC-RAS stays open while the
    helper runs; the helper ends when HEC-RAS is closed

    actions: "show" (HEC-RAS on the project), "plan" (plan editor), "unsteady" (unsteady flow editor),
             "geometry" (geometry editor), "rasmapper" (RAS Mapper)

    python hecras_open.py --prj <project.prj> [--plan "<plan title>"] [--action plan] [--check]

Status: built 2026-12-06, not yet tried live with the operator (the handover's next-work item 1: try it together,
never while a run computes). Run --check first: it only reports whether HEC-RAS may be opened now.
"""
import argparse
import os
import subprocess
import sys
import tempfile

PROGID = "RAS701.HECRASController"
COMPUTING = ("rasunsteady", "rasgeompreprocess", "rassteady", "rasprocess")
EDIT = {"show": "", "plan": "$r.Edit_PlanData()", "unsteady": "$r.Edit_UnsteadyFlowData()",
        "geometry": "$r.Edit_GeometricData()", "rasmapper": "$r.ShowRasMapper()"}


def _procs():
    """[(name, command line)] of the HEC-RAS processes now (PowerShell CIM; no extra Python package)."""
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^Ras' } | "
          "ForEach-Object { $_.Name + '|' + $_.CommandLine }")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=30,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:  # noqa: BLE001
        return None
    out = []
    for ln in r.stdout.splitlines():
        if "|" in ln:
            n, c = ln.split("|", 1)
            out.append((n.strip(), c.strip()))
    return out


def blocked():
    """None when HEC-RAS may be opened now, else the reason (in plain words)."""
    ps = _procs()
    if ps is None:
        return "could not list the running programs; open HEC-RAS yourself"
    comp = [n for n, c in ps if n.lower().split(".")[0] in COMPUTING
            or (n.lower() == "ras.exe" and (" -c " in f" {c.lower()} " or c.lower().rstrip().endswith(" -c")))]
    if comp:
        return ("a HEC-RAS run is computing now (" + ", ".join(sorted(set(comp))) + "): wait until it has finished - "
                "HEC-RAS is never opened or driven while a model computes")
    gui = [n for n, c in ps if n.lower() in ("ras.exe", "rasmapper.exe")]
    if gui:
        return ("HEC-RAS is already open (" + ", ".join(sorted(set(gui))) + "): use that window, or close it "
                "(without saving if the tools changed files since you opened it) and press the button again")
    return None


def open_editor(prj, plan=None, action="show"):
    """Start the helper; returns (True, what) or (False, why)."""
    why = blocked()
    if why:
        return False, why
    if not os.path.exists(prj):
        return False, f"no project file {prj}"
    act = EDIT.get(action, "")
    q = lambda s: s.replace("'", "''")  # noqa: E731
    ps = f"""$ErrorActionPreference = 'Stop'
try {{
  $r = New-Object -ComObject {PROGID}
  $r.Project_Open('{q(os.path.abspath(prj))}') | Out-Null
  {"$r.Plan_SetCurrent('" + q(plan) + "') | Out-Null" if plan else ""}
  $r.ShowRas() | Out-Null
  {act}
  # HEC-RAS stays open while this helper holds the controller; end when the operator closes it
  while ($true) {{ Start-Sleep -Seconds 3; try {{ $null = $r.CurrentProjectFile() }} catch {{ break }}
                  if (-not (Get-Process -Name Ras -ErrorAction SilentlyContinue)) {{ break }} }}
}} catch {{ $_ | Out-File -FilePath '{q(os.path.join(tempfile.gettempdir(), "hecras_open_error.txt"))}' }}
"""
    fd, path = tempfile.mkstemp(prefix="hecras_open_", suffix=".ps1")
    with os.fdopen(fd, "w", encoding="utf-8-sig") as f:
        f.write(ps)
    subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", path],
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) | 0x00000008)
    return True, (f"HEC-RAS opens on {os.path.basename(prj)}" + (f", plan '{plan}'" if plan else "") +
                  (f", {action} editor" if act else "") + ". Close HEC-RAS when you are done (save there if you "
                  "changed something).")


def button(parent, prj_of, plan_of=None, action="show", text="Open in HEC-RAS editor", lock=None):
    """A panel button (kind 'look'): prj_of() / plan_of() give the project and plan when pressed."""
    from tkinter import messagebox
    from cowork_ui import panel_common as pc

    def go():
        prj = prj_of() if callable(prj_of) else prj_of
        plan = plan_of() if callable(plan_of) else plan_of
        if not prj:
            messagebox.showinfo("HEC-RAS", "No HEC-RAS project for this block yet.", parent=parent)
            return
        ok, msg = open_editor(prj, plan, action)
        (messagebox.showinfo if ok else messagebox.showwarning)("HEC-RAS", msg, parent=parent)
    b = pc.kbutton(parent, text, "look", go)
    if lock:
        lock(b)
    return b


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prj")
    ap.add_argument("--plan")
    ap.add_argument("--action", default="show", choices=sorted(EDIT))
    ap.add_argument("--check", action="store_true", help="only say whether HEC-RAS may be opened now")
    a = ap.parse_args()
    if a.check or not a.prj:
        print(blocked() or "HEC-RAS may be opened now (nothing computing, no HEC-RAS window open)")
        return
    ok, msg = open_editor(a.prj, a.plan, a.action)
    print(msg)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
