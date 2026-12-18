r"""
Kit purity (rows docs\block_rows\KIT_split_rows.md SP7, 2026-12-18; operator 2026-12-09: "no project ids in the kit"):
the shared kit (common\) must carry no id of the project that uses it, so that it can live in its own repository
(the cowork block panel standard) and serve any workflow.

It reads the string literals of every kit .py file (not comments, not docstrings) and fails on:
    - a step / Block id of the project's workflows (from each workflow's step list and catalog: F1, D2, N1b ...),
      also as a folder prefix (D2_ground, F6_city_bc);
    - a workflow key or folder of cowork_project.json (flood, dsm\tools) and a site file name (dsm_site.json);
    - the old fixed names (G:\..., own-your-venv, Thung / Thungsong).
A literal is allowed when its line carries "# kit-ok: <why>" (e.g. an example in a help text).

    python common\checks\kit_purity.py                 the findings, exit 1 when any
    python common\checks\kit_purity.py --list          every finding, grouped by file
"""
import argparse
import ast
import io
import json
import os
import re
import sys
import tokenize

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import cowork_paths  # noqa: E402

KIT = cowork_paths.COMMON
FIXED = [r"[A-Z]:\\\\[A-Za-z]", r"own-your-venv", r"(?i)thung", r"(?i)thungs"]  # kit-ok: the patterns themselves


def project_ids():
    """{id: where it comes from} - the project's step ids, workflow keys and folders, site file names."""
    ids = {}
    P = cowork_paths.project()
    for w in P.get("workflows") or []:
        ids[w["key"]] = "workflow key"
        ids[w.get("site_file", "")] = "site file"
        f = (w.get("folder") or "").replace("\\", "/")
        if f:
            ids[f] = "workflow folder"
    # the step ids, from the step lists of each workflow (as the panels and the register know them)
    try:
        cowork_paths.setup()
        for cp in _configs():
            cfg = json.load(open(cp, encoding="utf-8"))
            for row in cowork_paths.catalog_module(cfg).catalog(cfg):
                if len(row) > 2 and row[2]:
                    ids.setdefault(str(row[2]), "step id")
            cowork_paths.load_workflow(cfg)                      # and every step of its step list
            from cowork_ui import workflow as wf
            for s in getattr(wf, "STEPS", None) or []:
                ids.setdefault(str(s[0]), "step id")
    except Exception:  # noqa: BLE001
        pass
    ids.pop("", None)
    return ids


def _configs():
    return cowork_paths.configs()


def _docstring_lines(tree):
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body:
            b = n.body[0]
            if isinstance(b, ast.Expr) and isinstance(getattr(b, "value", None), ast.Constant) \
                    and isinstance(b.value.value, str):
                out.update(range(b.lineno, (b.end_lineno or b.lineno) + 1))
    return out


def patterns(ids):
    pats = []
    steps = sorted((k for k, v in ids.items() if v == "step id"), key=len, reverse=True)
    if steps:
        # the id alone, or as a folder prefix (D2_ground), not inside a longer word (D2x / abcD2)
        alt = "|".join(re.escape(s) for s in steps)
        pats.append(("step id", re.compile(r"(?<![A-Za-z0-9])(?:" + alt + r")(?![A-Za-z0-9])")))
    for k, v in ids.items():
        if v in ("site file", "workflow folder") and k != "site.json":      # site.json: the kit's generic name
            pats.append((v, re.compile(re.escape(k).replace("/", r"[\\/]+"))))
    pats += [("fixed name", re.compile(p)) for p in FIXED]
    return pats


def scan(pats):
    found = []
    for dp, dn, fn in os.walk(KIT):
        dn[:] = [d for d in dn if d not in ("__pycache__", "_archive")]
        for f in sorted(fn):
            if not f.endswith(".py"):
                continue
            p = os.path.join(dp, f)
            src = open(p, encoding="utf-8").read()
            try:
                docs = _docstring_lines(ast.parse(src))
            except SyntaxError:
                docs = set()
            lines = src.splitlines()
            for t in tokenize.generate_tokens(io.StringIO(src).readline):
                if t.type != tokenize.STRING or t.start[0] in docs:
                    continue
                if "# kit-ok" in (lines[t.start[0] - 1] if t.start[0] - 1 < len(lines) else ""):
                    continue
                for what, rx in pats:
                    m = rx.search(t.string)
                    if m:
                        found.append((os.path.relpath(p, cowork_paths.ROOT), t.start[0], what, m.group(0),
                                      t.string[:90]))
                        break
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    ids = project_ids()
    found = scan(patterns(ids))
    per = {}
    for f, ln, what, hit, s in found:
        per.setdefault(f, []).append((ln, what, hit, s))
    print(f"kit purity: {len(found)} project id(s) in {len(per)} kit file(s)"
          f" (ids checked: {sum(1 for v in ids.values() if v == 'step id')} step ids, the workflow folders, "
          "the site files, the old fixed names)")
    for f, xs in sorted(per.items(), key=lambda kv: -len(kv[1])):
        print(f"  {len(xs):4}  {f}")
        if a.list:
            for ln, what, hit, s in xs:
                print(f"        {ln}: {what} '{hit}'  {s}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
