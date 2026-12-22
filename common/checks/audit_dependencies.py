r"""
The dependency and status audit (2026-12-09, operator: "Audit it to confirm that the methodology and mechanism to
keep each block's dependency to previous block and its status at each step within a block are rigorously implemented
using relationship tables and db as required").

It checks the relationship tables (the artifact catalog: inputs / users, the step / block that makes each one) and the
database (status.db: table `event`, with lineage) against the step definitions and the panels' own block checks:

  C  catalog     every input is in the catalog; no loops; no input from a LATER step or a later block of the
                 same step; every artifact's step / block exists in the step definitions
  B  blocks      every block that makes something has its artifact(s) in the catalog (Approve, review-only and
                 decision blocks are listed with why they have none)
  L  lineage     every built artifact has a build event; how many builds were recorded by the code that made them
                 ('built') and how many only noticed afterwards by the safety net ('seen by the register'); a build
                 recorded without its inputs' versions
  S  status      a block the panel shows green while the register says one of its artifacts is out of date / missing
                 / set aside (the panel would then be wrong), and an approved step that owes an action
  P  panels      which workflows' panels read the register (block state from lineage) and which still decide from
                 file checks only

Each run keeps its findings in docs\audits\last_<flood|dsm>.json and prints what is NEW and RESOLVED since the run
before, so a periodic audit reports only the difference (CLAUDE.md "Dependency audit").

    python common\checks\audit_dependencies.py --config pipeline\site.json            the audit (flood)
    python common\checks\audit_dependencies.py --config <workflow>\sites\<site>\<site file>.json   (city DSM)
    ... --md docs\audits\dependency_audit_<date>.md                                    + a report for the operator

Exit code 0 = no FAIL (WARNs may remain), 1 = FAIL. Reads only; changes nothing.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import cowork_paths  # noqa: E402

# blocks that by design make no artifact of their own (the decision is in approval.json / blocks.json)
NO_ARTIFACT_WORDS = ("approve", "review", "check", "decide", "accept", "look", "confirm", "explain", "choose")


def audit(cfg, cfg_path):
    cowork_paths.setup(dsm=False)
    import status_db
    import controller
    W = cowork_paths.workflow(cfg)               # rows KIT_split_rows.md SP2: the project file says which workflow
    wfk = W.get("key", "")
    rel = status_db.relations(cfg)              # the workflow's declarations: optional inputs, links, back links
    res = []                                    # (code, level, where, text)

    def add(code, level, where, text):
        res.append((code, level, where, text))

    cat = status_db.catalog(cfg)
    by = {c[0]: c for c in cat}
    cowork_paths.load_workflow(cfg)              # sets it on the shared engine (or COWORK_WORKFLOW's variant)
    from cowork_ui import workflow as wf
    try:
        step_ids = list(wf.ids())
    except Exception:  # noqa: BLE001
        step_ids = sorted({c[2] for c in cat})
    rank = {s: i for i, s in enumerate(step_ids)}
    try:                                        # the workflow interface (Workflow.block_defs): {step: [blocks]}
        blocks = wf.DEF.block_defs(cfg) or {}
    except Exception as e:  # noqa: BLE001
        blocks = {}
        add("B", "WARN", "workflow", f"its blocks could not be read: {e}")

    # ---------------------------------------------------------------- C catalog
    ids = [c[0] for c in cat]
    for d in sorted({i for i in ids if ids.count(i) > 1}):
        add("C", "FAIL", d, "the id is in the catalog twice")
    for c in cat:
        aid, step, block, inputs = c[0], c[2], c[3], c[6]
        for i in inputs:
            if i not in by:
                add("C", "FAIL", aid, f"input '{i}' is not in the catalog (the link points nowhere)")
                continue
            si, bi = by[i][2], by[i][3]
            if (aid, i) in rel.get("accepted", {}):
                add("C", "INFO", aid, f"built on '{i}' as it is, accepted: {rel['accepted'][(aid, i)]}")
            back = rel["back_links"].get((aid, i))
            if si in rel["link_steps"]:                      # another workflow's product, seen through a link
                continue
            if back:
                add("C", "INFO", aid, f"built from '{i}' against the order, declared: {back}")
            elif step in rank and si in rank and rank[si] > rank[step]:
                add("C", "FAIL", aid, f"built from '{i}' of a LATER step ({si} > {step}): the step order and the "
                                      "dependency disagree (redoing the later step makes this earlier one out of date)")
            elif (si == step and bi not in ("-", "", None) and block not in ("-", "", None) and bi > block
                  and not controller.is_view_copy(
                    {"path": by[i][5], "action": by[i][8]})):
                add("C", "WARN", aid, f"built from '{i}' of a later block of the same step ({step} {bi} > {block}); "
                                      "declare it in the catalog's BACK_LINKS with its reason, or fix the order")
        if blocks and step in blocks:
            bids = [b["id"] for b in blocks[step]]
            if block in ("-", "", None):
                add("C", "WARN", aid, f"made by {step} but names no block: no block's bar follows it")
            elif bids and block not in bids:
                add("C", "FAIL", aid, f"made by {step} block '{block}', which the step does not have ({', '.join(bids)})")
        elif blocks and step not in blocks and step not in rel["link_steps"]:
            add("C", "WARN", aid, f"made by step '{step}', which has no block definitions")
    # C-chain (Panel Standard §3e, cumulative building; 2026-12-17): a workflow that declares its kept surfaces in order
    # (Workflow.surface_chain = [(step, artifact), ...]) must build each one on the one before; a step added later is
    # put into the chain, never run beside it
    chain = list(getattr(wf.DEF, "surface_chain", None) or [])
    for k, (st, art) in enumerate(chain):
        if art not in by:
            add("C", "FAIL", art, f"surface chain: '{art}' ({st}) is not in the catalog")
            continue
        if by[art][2] != st:
            add("C", "FAIL", art, f"surface chain: '{art}' is made by {by[art][2]}, the chain says {st}")
        if step_ids and st not in step_ids:
            add("C", "FAIL", art, f"surface chain: {st} is not on the workflow's path")
        if k and chain[k - 1][1] not in by[art][6]:
            add("C", "FAIL", art, f"surface chain: '{art}' ({st}) is not built on the surface before it, "
                                  f"'{chain[k - 1][1]}' ({chain[k - 1][0]}): the chain is broken here")
        others = [c2 for _, c2 in chain[:max(k - 1, 0)] if c2 in by[art][6]]
        if k and others and chain[k - 1][1] in by[art][6]:
            add("C", "INFO", art, f"surface chain: also reads the earlier surface(s) {', '.join(others)} (masks, checks)")
        if k > 0 and step_ids and chain[k - 1][0] in rank and st in rank and rank[chain[k - 1][0]] > rank[st]:
            add("C", "FAIL", art, f"surface chain: {st} comes before {chain[k - 1][0]} on the path")
    if chain:
        add("C", "INFO", "surface chain", " -> ".join(f"{s} {a}" for s, a in chain))
    try:
        status_db.status(cfg, events=False)     # raises on a loop
    except ValueError as e:
        add("C", "FAIL", "catalog", str(e))

    # ---------------------------------------------------------------- B blocks
    made = {}
    for c in cat:
        made.setdefault((c[2], c[3]), []).append(c[0])
    for sid, bl in blocks.items():
        for b in bl:
            if made.get((sid, b["id"])):
                continue
            mk = b.get("makes")                       # a block may declare 'makes': "n/a: why" (no artifact, on purpose)
            if isinstance(mk, str) and mk.lower().startswith("n/a"):
                add("B", "INFO", f"{sid} {b['id']}", f"'{b['title']}': no artifact, declared: {mk}")
                continue
            if b.get("manual"):                       # the standard's manual block: work in another program, the
                add("B", "INFO", f"{sid} {b['id']}",  # operator's 'Mark done'; strict order keeps it in line
                    f"'{b['title']}': a manual block (work in another program, then 'Mark done'); it loses its green "
                    "while an earlier block of the step is not green")
                continue
            t = b.get("title", "").lower()
            if b.get("ai") is False and t.startswith("approve"):
                continue                                         # Approve: approval.json, the workflow's record
            if any(w in t for w in NO_ARTIFACT_WORDS):
                add("B", "INFO", f"{sid} {b['id']}", f"'{b['title']}': no artifact (a decision / review block)")
            else:
                add("B", "WARN", f"{sid} {b['id']}", f"'{b['title']}' makes something but has no artifact in the "
                                                    "catalog: its status is the block's own file check only, and "
                                                    "nothing later is marked out of date when it changes")

    # ---------------------------------------------------------------- L lineage (the event table)
    con = controller._con(cfg)
    reg = controller.status(cfg)
    n_built = n_seen = n_noin = 0
    seen_only, legacy = [], []
    # the register's start: the first event recorded by something other than the safety net; builds older than that
    # could not have been recorded (history, not a gap)
    first = con.execute("SELECT MIN(at) FROM event WHERE action <> 'seen'").fetchone()[0]
    for aid, r in reg.items():
        if r["built"] is None:
            continue
        evs = con.execute("SELECT action, by, inputs FROM event WHERE artifact=? AND action IN ('built','seen') "
                          "ORDER BY at DESC, id DESC", (aid,)).fetchall()
        if not evs:
            add("L", "FAIL", aid, "built, but there is no build event (status by file time only)")
            continue
        last = evs[0]
        if last[0] == "seen" or "seen by the register" in (last[1] or ""):
            n_seen += 1
            if not any(e[0] == "built" for e in evs):
                t_last = con.execute("SELECT MAX(at) FROM event WHERE artifact=? AND action IN ('built','seen')",
                                     (aid,)).fetchone()[0]
                (legacy if (not first or (t_last and t_last < first)) else seen_only).append(aid)
        else:
            n_built += 1
        if by[aid][6] and not (last[2] or "").strip("{} "):
            n_noin += 1
            add("L", "WARN", aid, "its last build event has no input versions (lineage cannot be checked)")
    if legacy:
        add("L", "INFO", f"{len(legacy)} artifacts", "built before the register existed (" + ", ".join(legacy[:12]) +
            ("..." if len(legacy) > 12 else "") + "): recorded when first seen; the next build records them properly")
    for aid in seen_only:
        add("L", "WARN", aid, f"{by[aid][2]} {by[aid][3]}: never recorded by the code that builds it, only noticed "
                              "by the safety net ('seen by the register') since the register exists: run it from "
                              "its panel or with 'controller.py run' so the build and its inputs are recorded")

    # ---------------------------------------------------------------- S status: panel vs register
    for sid, bl in blocks.items():
        stored = wf.blocks(cfg, sid)
        for b in bl:
            try:
                st, _line = b["check"](stored.get(b["id"], {}))
            except Exception as e:  # noqa: BLE001
                add("S", "WARN", f"{sid} {b['id']}", f"the block's check fails: {e}")
                continue
            cst, cwhy = controller.block_state(reg, sid, b["id"])
            rows = controller.block_artifacts(reg, sid, b["id"])
            miss = [r for r in rows if r["state"] == "missing"]
            if st == "done" and miss:
                add("S", "FAIL", f"{sid} {b['id']}", "the block's check says done but the register says missing: "
                                                    + ", ".join(r["title"] for r in miss))
            elif st == "done" and cst:
                add("S", "INFO", f"{sid} {b['id']}", f"check done, register '{cst}' (the panel shows the register's: "
                                                    f"{cwhy[:120]})")
            elif (st == "redo" and controller.block_current(reg, sid, b["id"])
                  and not _line.startswith("The last run failed")
                  and not b["title"].lower().startswith("approve")):
                # 2026-12-10 (operator: F3 d red, nothing to press): the block's own check and the register disagree;
                # the panel shows amber and asks the AI agent - the check (or the engine) is to be fixed
                add("S", "WARN", f"{sid} {b['id']}", "the block's check says redo but the register says its results "
                                                    f"are current (the check is to be fixed): {_line[:140]}")
    owed = [r for r in reg.values() if r.get("owed")]
    for r in owed:
        add("S", "WARN", r["id"], f"OWED ({r['step']} {r['block']}): {r['state']} - {r.get('why', '')[:140]}")

    # ---------------------------------------------------------------- K the step packages (rows KIT_step_package_rows.md SP7)
    try:
        for s_ in wf.STEPS:
            sid, fold = s_[0], os.path.join(cfg["out_dir"], s_[1])
            if not os.path.exists(os.path.join(fold, "approval.json")):
                continue
            q = os.path.join(fold, f"{sid}.qgz")
            if not os.path.exists(q):
                add("K", "WARN", sid, "approved, but no QGIS package yet (make it with the panel's 'QGIS package' "
                                      f"button or step_package.py --step {sid})")
                continue
            newer = [r["title"][:50] for r in reg.values() if r.get("step") == sid and r.get("path")
                     and not str(r["path"]).endswith(".qgz") and os.path.exists(str(r["path"]).split("|")[0])
                     and os.path.getmtime(str(r["path"]).split("|")[0]) > os.path.getmtime(q) + 60]
            if newer:
                add("K", "WARN", sid, f"the QGIS package is out of date ({len(newer)} result(s) newer, e.g. "
                                      f"{newer[0]}): make it again")
    except Exception as e:  # noqa: BLE001 - never stops an audit
        add("K", "INFO", "packages", f"the package check did not run: {e}")

    # ---------------------------------------------------------------- P panels
    if not blocks:
        add("B", "WARN", "workflow", "the workflow gives no block definitions (Workflow.block_defs): blocks vs "
                                     "catalog and panel vs register are not checked (earlier-generation panels "
                                     "define their blocks inside the panel code)")
    add("P", "INFO", W.get("title") or wfk,
        "the panels read the register (StepBlocks.register, in the background since 2026-12-09): a block is made "
        "less done when one of its artifacts is out of date or set aside")
    ev = dict(con.execute("SELECT action, count(*) FROM event GROUP BY action").fetchall())
    summary = {"artifacts": len(cat), "blocks": sum(len(v) for v in blocks.values()),
               "events": ev, "last_build_by_code": n_built, "last_build_seen_only": n_seen,
               "without_input_versions": n_noin, "seen_before_register": len(legacy),
               "seen_since_register": len(seen_only), "owed": len(owed)}
    return res, summary


def to_md(cfg_path, res, summary):
    L = [f"# Dependency and status audit - {time.strftime('%Y-%m-%d %H:%M')}", "",
         f"Config: `{cfg_path}`. Read only; nothing was changed.", "",
         "| | |", "|---|---|"]
    for k, v in summary.items():
        L.append(f"| {k} | {v} |")
    names = {"C": "Catalog (relationship table)", "B": "Blocks covered by the catalog",
             "L": "Lineage (event table)", "S": "Status: panel vs register", "P": "Panels reading the register"}
    for code, name in names.items():
        rows = [r for r in res if r[0] == code]
        L += ["", f"## {code}. {name}", ""]
        if not rows:
            L.append("No findings.")
            continue
        L += ["| Level | Where | Finding |", "|---|---|---|"]
        for _, lev, where, text in sorted(rows, key=lambda r: ("FAIL", "WARN", "INFO").index(r[1])):
            L.append(f"| {lev} | {where} | {text.replace('|', '/')} |")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--md", default=None, help="write the report here (markdown)")
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding="utf-8"))
    res, summary = audit(cfg, a.config)
    for k, v in summary.items():
        print(f"{k:24s} {v}")
    for lev in ("FAIL", "WARN", "INFO"):
        rows = [r for r in res if r[1] == lev]
        print(f"\n{lev}: {len(rows)}")
        for code, _, where, text in rows:
            print(f"  [{code}] {where}: {text}")
    # what changed since the last audit (docs\audits\last_<workflow>.json): the operator is told the difference
    last_p = os.path.join(cowork_paths.ROOT, "docs", "audits",
                          f"last_{cowork_paths.workflow_key(json.load(open(a.config, encoding='utf-8')))}"
                          f"{'_' + os.environ['COWORK_WORKFLOW'] if os.environ.get('COWORK_WORKFLOW') else ''}.json")
    key = lambda r: f"{r[1]}|{r[0]}|{r[2]}|{r[3][:60]}"  # noqa: E731
    now = {key(r) for r in res if r[1] != "INFO"}
    try:
        prev = json.load(open(last_p, encoding="utf-8"))
    except (OSError, ValueError):
        prev = None
    if prev is not None:
        new, gone = sorted(now - set(prev["findings"])), sorted(set(prev["findings"]) - now)
        print(f"\nSince the last audit ({prev['date']}): {len(new)} new, {len(gone)} resolved")
        for k in new:
            print("  NEW      " + k)
        for k in gone:
            print("  RESOLVED " + k)
    os.makedirs(os.path.dirname(last_p), exist_ok=True)
    json.dump({"date": time.strftime("%Y-%m-%d %H:%M"), "summary": summary, "findings": sorted(now)},
              open(last_p, "w", encoding="utf-8"), indent=1)
    if a.md:
        os.makedirs(os.path.dirname(os.path.abspath(a.md)), exist_ok=True)
        open(a.md, "w", encoding="utf-8").write(to_md(a.config, res, summary))
        print("\nwritten", a.md)
    sys.exit(1 if any(r[1] == "FAIL" for r in res) else 0)


if __name__ == "__main__":
    main()
