r"""
The cowork process record of a step (2026-12-07, operator: "prepare what you think is necessary to document this
cowork process"): who did what, when, with what result, in which viewer - written from the step's own files, so it
is complete without anyone keeping notes. Shared by every workflow (DSM D0-D9, flood F1-F7).

Read (never written): the step's blocks.json (states, ticks, who, history, AI results / verdicts), blocks_shown.json,
its review lists' marks*.json / ai_marks*.json (the decisions, yours and the AI agent's provisional ones), the AI agent's
requests and activity, the viewer requests (view_requests\*.json: what was looked at, in QGIS / 3D / QT Modeler),
the runs' logs (*.log: command, time, result), approval.json, the step's remarks, and the status register's rows.

    python common\cowork_ui\process_record.py --workflow flood --config pipeline\site.json --step F1 [--open]
    python common\cowork_ui\process_record.py --workflow dsm --config dsm\sites\thung_song\dsm_site.json --step D5

Writes reports\cowork_records\<step folder>_process.md (+ .html with --open). The step report (EN + TH) says what
the result is; this record says how it was reached (the cowork process), for the operator, a reviewer and the next
project.
"""
import argparse
import glob
import json
import os
import sys
import time

COMMON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(COMMON)
sys.path.insert(0, COMMON)
import cowork_paths  # noqa: E402



def _read(p, default=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _t(p):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(p))) if os.path.exists(p) else ""


def load_workflow(cfg):
    """The config's workflow (cowork_project.json; rows KIT_split_rows.md SP2), set on the shared engine."""
    cowork_paths.setup()
    cowork_paths.load_workflow(cfg)
    from cowork_ui import workflow as wf
    return wf


def runs(folder):
    """[(log, command, start, end, result)] of the step's run logs."""
    out = []
    for lg in sorted(glob.glob(os.path.join(folder, "*.log")) + glob.glob(os.path.join(folder, "*", "*.log")),
                     key=os.path.getmtime):
        try:
            lines = [x.rstrip() for x in open(lg, encoding="utf-8", errors="replace").read().splitlines() if x.strip()]
        except OSError:
            continue
        cmd = next((x[2:] for x in lines if x.startswith("> ")), "")
        bad = any("Traceback" in x or "FAILED" in x for x in lines[-10:])
        first = next((x[:8] for x in lines if x[:2].isdigit() and x[2:3] == ":"), "")
        out.append((os.path.relpath(lg, folder), cmd, first, _t(lg), ("FAILED: " if bad else "") +
                    (lines[-1][:140] if lines else "")))
    return out


def decisions(folder):
    """{list name: {"mine": {key: mark}, "ai": {key: {mark, why}}}} from the step's marks files."""
    out = {}
    for p in sorted(glob.glob(os.path.join(folder, "marks*.json"))):
        name = os.path.basename(p)[5:-5].lstrip("_") or "list"
        mine = _read(p, {}) or {}
        ai = _read(os.path.join(folder, "ai_" + os.path.basename(p)), {}) or {}
        out[name] = {"mine": mine, "ai": ai}
    return out


def viewer_requests(cfg, sid):
    rows = []
    qs = [os.path.join(cfg["out_dir"], "view_requests")]
    for q in qs:
        for p in sorted(glob.glob(os.path.join(q, "*.json"))):
            r = _read(p) or {}
            step = str((r.get("view") or {}).get("step") or r.get("step") or "")
            if step.split(" ")[0] != sid and not str(r.get("block", "")).startswith(sid + " "):
                continue
            rows.append((r.get("date", ""), r.get("viewer", ""), (r.get("view") or {}).get("title") or r.get("note", ""),
                         r.get("block", ""), r.get("status", ""), r.get("status_note", "")))
    return rows


def record(wf, cfg, sid):
    st, nxt = wf.steps(cfg)
    s = next(x for x in st if x["id"] == sid)
    folder = s["folder"]
    bl = wf.blocks(cfg, sid)
    shown = (_read(os.path.join(folder, "blocks_shown.json"), {}) or {})
    titles = shown.get("titles") or {}
    a = _read(os.path.join(folder, "approval.json"))
    L = [f"# {sid} {s['name']} — cowork process record", "",
         f"*Written {time.strftime('%Y-%m-%d %H:%M')} by `common\\cowork_ui\\process_record.py` from the step's files "
         "(not by hand). The step report says what the result is; this record says how it was reached: who did "
         "what, when, with which tools, and what was decided.*", "",
         f"- Step folder: `{folder}`",
         f"- Status: **{s['status']}**" + (f" — {s['redo']}" if s.get("redo") else "") +
         (f" · {s['summary']}" if s.get("summary") else ""),
         "- Approval: " + (f"{a.get('date')} by {a.get('approved_by')}" + (" (imported from the earlier panel)" if
                                                                          a.get("imported") else "") +
                           (f"; followed the recommendation: {a.get('followed_recommendation')}"
                            if "followed_recommendation" in a else "") if a else "not approved yet"), "",
         "## 1. Blocks — who did each, and its state", "",
         "| Block | Title | Shown state | Ticks (I / AI) | Done by | When | Result / note |", "|---|---|---|---|---|---|---|"]
    ids = list(titles) or sorted(bl)
    for b in ids:
        e = bl.get(b, {})
        L.append(f"| {b} | {titles.get(b, '')} | {(shown.get('states') or {}).get(b, '')} | "
                 + (f"{'I' if e.get('me') else '-'} / {'AI' if e.get('ai') else '-'}" if ("me" in e or "ai" in e)
                    else "as set up") + f" | {e.get('by', '') or ('from its files' if (shown.get('states') or {}).get(b) == 'done' else '')} | "
                 f"{e.get('accepted') or e.get('date', '')} | {str(e.get('result') or e.get('note') or '')[:120]} |")
    hist = [(h.get("date", ""), b, h.get("state", ""), h.get("by", ""), h.get("note", ""))
            for b, e in bl.items() for h in (e.get("history") or [])]
    if hist:
        L += ["", "Block history:", ""] + [f"- {d} — {b}: {st_} ({by})" + (f" — {n}" if n else "")
                                          for d, b, st_, by, n in sorted(hist)]
    L += ["", "## 2. Decisions (the review lists)", ""]
    dec = decisions(folder)
    if not dec:
        L.append("- No item decisions recorded yet.")
    for name, d in dec.items():
        mine, ai = d["mine"], d["ai"]
        prov = {k: v for k, v in ai.items() if k not in mine}
        counts = {}
        for v in mine.values():
            m = v.get("mark") if isinstance(v, dict) else v
            counts[m] = counts.get(m, 0) + 1
        L.append(f"- **{name}**: {len(mine)} decided by you ({', '.join(f'{k} {n}' for k, n in sorted(counts.items(), key=str))})"
                 f"; {len(prov)} provisional by the project technical consultant (purple, until you accept them)")
    L += ["", "## 3. The project technical consultant (the AI agent) — what it was asked and what it did", ""]
    reqs = [r for r in wf.agent_requests(cfg) if r.get("step") == sid]
    if not reqs:
        L.append("- No requests to the project technical consultant for this step.")
    for r in reqs:
        L.append(f"- {r.get('date', '')} · block {r.get('block', '-')} · **{r.get('status')}** · {r.get('action', '')}"
                 + (f"  \n  Result: {r['result']}" if r.get("result") else ""))
    act = [e for e in wf.activity(cfg, 500) if e.get("step") == sid]
    if act:
        L += ["", "Activity log:", ""] + [f"- {e.get('start', '')} {e.get('what', '')}: {e.get('status', '')} "
                                          f"{e.get('result', '')}" for e in act]
    L += ["", "## 4. Runs (engines started from the panel or by the project technical consultant)", "",
          "| Log | Command | Started | Finished | Last line |", "|---|---|---|---|---|"]
    for lg, cmd, t0, t1, last in runs(folder):
        L.append(f"| {lg} | `{cmd[-110:]}` | {t0} | {t1} | {last} |")
    L += ["", "## 5. What was looked at (viewer requests)", "",
          "| When | Viewer | View | Block | Status |", "|---|---|---|---|---|"]
    for d, v, title, blk, stt, note in viewer_requests(cfg, sid):
        L.append(f"| {d} | {v} | {title} | {blk} | {stt} {note} |")
    L += ["", "## 6. Remarks and recommendations of this step", ""]
    rem = [r for r in wf.remarks(cfg) if str(r.get("step")) == sid]
    L += [f"- {r.get('date', '')} [{r.get('status')}] {r.get('en', '')}" for r in rem] or ["- none"]
    L += ["", "## 7. Owed actions (central status register)", ""]
    try:
        import status_db
        rows = [r for r in status_db.status(cfg) if r["step"] == sid]
        L += [f"- {r['title']}: {r['state']}" + (f" — {r['why']}" if r["why"] else "") for r in rows] or ["- none listed"]
    except Exception as e:  # noqa: BLE001
        L.append(f"- the status register could not be read: {e}")
    return folder, "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workflow", default=None, help="ignored: the config says which workflow (kept for old callers)")
    ap.add_argument("--config", required=True)
    ap.add_argument("--step", required=True)
    ap.add_argument("--open", action="store_true")
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding="utf-8"))
    wf = load_workflow(cfg)
    folder, md = record(wf, cfg, a.step)
    out_dir = os.path.join(ROOT, "reports", "cowork_records")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"{a.step}_{os.path.basename(folder)}_process.md")
    open(out, "w", encoding="utf-8").write(md)
    print("written", out)
    if a.open:
        import report_html
        html = out[:-3] + ".html"
        body = report_html.convert(md, out_dir)
        open(html, "w", encoding="utf-8").write(f"<!doctype html><html><head><meta charset='utf-8'><title>{a.step} "
                                                f"process record</title><style>{report_html.CSS}</style></head>"
                                                f"<body>{body}</body></html>")
        os.startfile(html)


if __name__ == "__main__":
    main()
