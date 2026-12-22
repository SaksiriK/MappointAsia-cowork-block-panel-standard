"""The Cowork Panel Table: the written table every Block and step is built from and audited against.

Operator, 2026-12-10: "I want development to be based on a written table which I can also request to see. Each time
we add a block or step ... you will refer to the panel standard table ... as each block is developed, it can be used
to audit to make sure nothing gets forgotten to be included. The look and feel should be a standard along with the
table."

The table is data: common\\cowork_ui\\panel_table.json (elements every Block / step must have, button roles, the
interface rules: step, Approve and Block states, the rules, the change log). This tool:

    python common\\checks\\panel_table.py standard [--check]
        writes (or checks) methodology\\standard\\Cowork Panel Table.md from the JSON - the standard, readable
    python common\\checks\\panel_table.py audit --config <site or dsm_site json> [--block F3] [--md <out>]
        the audit matrix: every Block (B elements) and step (S elements) of the workflow, yes / NO / n/a / ? / todo,
        then the gaps with what to do. Default output docs\\panel_table_<flood|dsm>.md in the project.
    python common\\checks\\panel_table.py record --config <cfg> <Block or 'Block step'> <element> [--na "why"] [--note]
        records a manual element (B10 seen live, with today's date) or an n/a with its reason
        (docs\\panel_table_records.json)

Nothing in a panel or a step folder is changed. Words: Block = F0, F1 ... / D0 ... ; step = a, b, c inside a Block.
"""
import argparse
import glob
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
COMMON = os.path.dirname(HERE)
sys.path.insert(0, COMMON)
import cowork_paths  # noqa: E402

TABLE = os.path.join(COMMON, "cowork_ui", "panel_table.json")
OUT = os.path.join(cowork_paths.STANDARD, "Cowork Panel Table.md")
RECORDS = os.path.join(cowork_paths.ROOT, "docs", "panel_table_records.json")
SCREEN = os.path.join(cowork_paths.ROOT, "docs", "panel_screen_checks.json")     # S12: the AI agent's screen checks




def results_drawn(fn):
    """Rows F4 12.1 A5 (2026-12-10 PM): the results tables and charts a step body draws (a Treeview, a plot canvas, a
    results-table helper) - they belong in the report. Reads the body's source, and that of the module-level helpers
    it calls."""
    import inspect
    if fn is None:
        return []
    try:
        src = inspect.getsource(fn)
    except (OSError, TypeError):
        return []
    mod = inspect.getmodule(fn)
    for name in set(re.findall(r"\b([a-z_][a-z0-9_]*)\(", src)):
        g = getattr(mod, name, None) if mod else None
        if inspect.isfunction(g) and g.__module__ == getattr(mod, "__name__", None):
            try:
                src += inspect.getsource(g)
            except (OSError, TypeError):
                pass
    hits = [w for w, pat in (("a table", r"ttk\.Treeview\("), ("a chart", r"FigureCanvasTkAgg\("))
            if re.search(pat, src)]
    return hits


def bare_runs(fn):
    """S11: the bare run buttons a step's body draws (StepPanel.run_body, or a button of role 'run'), read from its
    code (nested functions and lambdas too): their labels, or ['run_body'] when the labels are not constants."""
    code = getattr(fn, "__code__", None)
    if code is None:
        return []
    found, stack = [], [code]
    while stack:
        c = stack.pop()
        names = set(c.co_names)
        consts = [k for k in c.co_consts if isinstance(k, str)]
        if "run_body" in names:
            labs = [k for k in consts if len(k) > 6 and k[0].isupper() and " " in k and not k.startswith("F")]
            found += labs[:3] or ["run_body"]
        if "button" in names and "run" in consts:
            found.append("a 'run' button")
        stack += [k for k in c.co_consts if hasattr(k, "co_code")]
    return found
def accept_state(b, approve, S, n_arts, labels=None, grey=None):
    """S16 (2026-12-20, rows KIT_accept_rows.md AD8): (value, why) - an Accept after the block's action: the kit's
    rule R-S16 when the block is not exempt and has artifacts in the register (it sees the action)."""
    from cowork_ui import panel_common as _pc
    if approve:
        return ("n/a", "the Approve block (its Approve is the acceptance)")
    ex = _pc.accept_exempt(b)
    if ex:
        return (("yes" if ex == "its own Accept" or "sequence" in ex or "Mark done" in ex else "n/a"), ex)
    acting = bool(b.get("builds") or bare_runs(b.get("body")) or S.get("S3", ("",))[0] == "yes" or b.get("shows")
                  or "review" in str(b.get("title", "")).lower())
    if not acting:
        return ("n/a", "no action")
    if n_arts:
        drawn = list(labels or []) + list(grey or [])
        if labels is not None and grey is not None and not any(str(x).startswith("Accept") for x in drawn):
            return ("NO", "no Accept button drawn (AA1 / AD10: always there, grey with the reason)")
        return ("yes", f"the kit's Accept after the action (R-S16; {n_arts} artifact(s) in the register)"
                + ("" if grey is not None else "; drawn not known yet"))
    return ("NO", "no artifact in the register: the Accept cannot see the action (declare what it makes)")


NO_ARTIFACT_WORDS = ("approve", "review", "check", "decide", "accept", "look", "confirm", "explain", "choose",
                     "compare", "hand-over", "card", "in ras mapper", "hotspots")


def load(kit_only=False):
    """The panel table: the kit's standard with the project's rows over it (rows_code, exceptions,
    legacy_bare_runs: cowork_panel_table.json, SP6); kit_only: the standard alone (the standard document)."""
    from cowork_ui import rules_engine as E
    return E.kit_table() if kit_only else json.loads(json.dumps(E.table()))


# ------------------------------------------------------------------ the standard document
def standard(T):
    L = [f"# {T['title']} (version {T['version']}, {T['date']})", "",
         "Generated from `common\\cowork_ui\\panel_table.json` by `common\\checks\\panel_table.py standard`; do not "
         "edit by hand. The look and feel that goes with it: `Cowork Look and Feel.md` (generated from the code). "
         "The rules behind it: `Cowork Panel Standard.md`; the method: `methodology\\methods\\01`, section 11, and `methodology\\Building a block panel.md`.", "",
         T["purpose"], "", "## Words", "", "| Word | Meaning |", "|---|---|"]
    L += [f"| {a} | {b} |" for a, b in T["words"]]
    L += ["", "## Marks in the audit", "", "| Mark | Meaning |", "|---|---|"]
    L += [f"| {a} | {b} |" for a, b in T["marks"]]
    for key, head in (("block_elements", "What every Block must have"), ("step_elements", "What every step must have")):
        L += ["", f"## {head}", "", "| Id | Element | What | Checked | Since |", "|---|---|---|---|---|"]
        for e in T[key]:
            how = {"auto": "by the tool", "todo": "check not built yet", "record": "recorded by the AI agent"}.get(
                e["check"].split(":")[0], e["check"])
            L.append(f"| {e['id']} | {e['name']} | {e['what']} | {how} | {e['since']} |")
    L += ["", "## Button roles", "", "Every button has exactly one role; its state comes from the rules below by role.",
          "", "| Role | What it does | Buttons whose label starts with / contains |", "|---|---|---|"]
    L += [f"| {r['id']} | {r['what']} | {', '.join(repr(m.strip()) for m in r['match'])} |" for r in T["roles"]]
    L += ["", "## Interface rules: step states", "",
          "| State | When | Shows | Active roles | Framed | Next line |", "|---|---|---|---|---|---|"]
    L += [f"| {s['state']} | {s['when']} | {s['show']} | {', '.join(s['active'])} | {s['framed']} | {s['next']} |"
          for s in T["step_states"]]
    L += ["", "## Interface rules: the Approve step (always the operator's)", "",
          "| State | When | Shows | Framed |", "|---|---|---|---|"]
    L += [f"| {s['state']} | {s['when']} | {s['show']} | {s['framed']} |" for s in T["approve_states"]]
    L += ["", "## Interface rules: the Block (panel header and overview, one state)", "",
          "| State | When | Panel | Overview |", "|---|---|---|---|"]
    L += [f"| {s['state']} | {s['when']} | {s['panel']} | {s['overview']} |" for s in T["block_states"]]
    L += ["", "## Rules", ""] + [f"{i}. {r}" for i, r in enumerate(T["rules"], 1)]
    if T.get("decide"):
        L += ["", "## The rules engine: its rules, in the order it takes them", "",
              "`common\\cowork_ui\\rules_engine.py` runs each group in this order; 'first': the first rule that "
              "applies decides; 'each': every rule that applies, in turn. A rule marked 'planned' has no code yet.", "",
              "| Group | Pick | Rule | When | Result |", "|---|---|---|---|---|"]
        for g in T["decide"]:
            for r in g["rules"]:
                L.append(f"| {g['group']} | {g['pick']} | {r['id']}" + (" (planned)" if r.get("status") == "planned"
                                                                        else "") + f" | {r['when']} | {r['result']} |")
    if T.get("exceptions"):
        L += ["", "## Exceptions (each agreed by the operator; without one, the rule decides)", "",
              "| Id | Where | Overrides | Instead | Why | Used by | Agreed | Until |", "|---|---|---|---|---|---|---|---|"]
        L += [f"| {x['id']} | {', '.join(x['scope'])} | {x['overrides']} | {x['instead']} | {x['why']} | "
              f"{x.get('used_by', '')} | {x.get('agreed', 'proposed')} | {x.get('until', '')} |" for x in T["exceptions"]]
    if T.get("standard_sections"):
        L += ["", "## The standard's sections and how each is checked", "",
              "Building or changing a panel starts from `Cowork Panel Standard.md`. What code cannot check, the AI "
              "agent checks on screen and records (S12).", "", "| Section | Checked by |", "|---|---|"]
        L += [f"| {x['section']} | {x['check']} |" for x in T["standard_sections"]]
    L += ["", "## How to use it", "",
          "- **Building or changing a Block or step:** first the rows here (and in the catalog), agreed with the "
          "operator; then the code; then `panel_table.py audit --config <cfg> --block <Block>`. It is done when the "
          "Block shows no NO (or each NO has a plan), the dependency audit has no FAIL and the look and feel check "
          "passes.",
          "- **Seeing it:** the operator asks for \"the panel table\" (this document) or \"the panel table audit\" "
          "(the project's `docs\\panel_table_<workflow>.md`).",
          "- **Improving it:** a new kind of element or state found while working is added to the JSON first, logged "
          "in the changes, and the standard regenerated.",
          "", "## Changes", "", "| Date | Change | Why |", "|---|---|---|"]
    L += [f"| {c['date']} | {c['change']} | {c['why']} |" for c in T["changes"]]
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------ the audit
def role_of(label, T):
    """The rules engine's R-A1 (one matcher for the panels and the audit)."""
    from cowork_ui import rules_engine as E
    return E.role_of(label, T)


def covered(header_cols, bid):
    m = re.match(r"([A-Z])(\d+)", bid)
    if not m:
        return False
    for c in header_cols:
        c = c.replace("–", "-").strip()
        if c == bid:
            return True
        r = re.match(r"([A-Z])(\d+)[a-z]?\s*-\s*([A-Z])(\d+)", c)
        if r and r.group(1) == m.group(1) and int(r.group(2)) <= int(m.group(2)) <= int(r.group(4)):
            return True
    return False


def script_state(cfg, cfg_path, step_id, bid, cache):
    """S17: (value, why) - the block's state from block_status.step (the calculation the panel draws from), and, for
    an open panel, whether its last drawing agrees."""
    from cowork_ui import block_status as _bs
    from cowork_ui import workflow as _wf
    if step_id not in cache:
        try:
            cache[step_id] = {x["bid"]: x for x in _bs.step(cfg, os.path.abspath(cfg_path), step_id)}
        except KeyError:
            cache[step_id] = None
        except Exception as ex:  # noqa: BLE001
            cache[step_id] = str(ex)[:100]
    got = cache[step_id]
    if got is None:
        return ("n/a", "a panel without blocks: its step status only")
    if isinstance(got, str):
        return ("NO", "the status script fails on this step: " + got)
    x = got.get(bid)
    if x is None:
        return ("NO", "the status script does not see this block")
    folder = os.path.dirname(_wf.blocks_path(cfg, step_id))
    try:
        import time as _t
        if _t.time() - os.path.getmtime(os.path.join(folder, "panel.alive")) < 120:
            d = (json.load(open(os.path.join(folder, "blocks_shown.json"), encoding="utf-8")).get("states") or {}
                 ).get(bid)
            if d is not None and d != x["st"]:
                return ("NO", f"the open panel drew '{d}', the status script says '{x['st']}'")
    except (OSError, ValueError):
        pass
    return ("yes", f"block_status: {x['label']}")


def audit(cfg, cfg_path, only=None):
    _bs_cache = {}
    T = load()
    cowork_paths.setup(dsm=False)
    import status_db
    import controller
    W = cowork_paths.workflow(cfg)               # rows KIT_split_rows.md SP2: the project file says which workflow
    wfk = W.get("key", "")
    cowork_paths.load_workflow(cfg)              # sets it on the shared engine (or COWORK_WORKFLOW's variant)
    from cowork_ui import workflow as wf
    reg = controller.status(cfg)
    try:
        cat_rows = status_db.catalog(cfg) if W.get("model_writers") else []
    except Exception:  # noqa: BLE001
        cat_rows = []
    try:
        defs = wf.DEF.block_defs(cfg) or {}
    except Exception:  # noqa: BLE001
        defs = {}
    steps, _ = wf.steps(cfg)
    rec = {}
    try:
        rec = json.load(open(RECORDS, encoding="utf-8")).get(wfk, {})
    except (OSError, ValueError):
        pass
    try:                                         # the dependency audit's findings (FAIL per Block)
        sys.path.insert(0, HERE)
        import audit_dependencies as AD
        dres, _sum = AD.audit(cfg, cfg_path)
    except Exception as ex:  # noqa: BLE001
        dres = [("X", "FAIL", "audit", f"the dependency audit failed: {ex}")]
    try:
        import look_and_feel as LF
        cur = open(LF.OUT, encoding="utf-8").read().replace("\r\n", "\n")
        look_ok = cur == LF.build()
    except Exception:  # noqa: BLE001
        look_ok = None
    cap = os.path.join(cowork_paths.ROOT, "docs", "panel_capabilities.md")
    try:
        hdr = next(ln for ln in open(cap, encoding="utf-8") if ln.startswith("| Feature"))
        cap_cols = [c.strip() for c in hdr.strip().strip("|").split("|")][2:-1]
    except (OSError, StopIteration):
        cap_cols = []
    manuals = [p for p in glob.glob(os.path.join(cowork_paths.ROOT, "**", "*Operator_Manual*.md"), recursive=True)
               if "_archive" not in p and "_previous" not in p]
    mtext = "".join(open(p, encoding="utf-8", errors="replace").read() for p in manuals)
    pages = [p for p in glob.glob(os.path.join(cowork_paths.ROOT, "**", "steps", "*.md"), recursive=True)
             if "_archive" not in p]
    by_step = {}
    for r in reg.values():
        by_step.setdefault(r["step"], []).append(r)

    rows_b, rows_s, gaps = [], [], []
    try:
        scr = json.load(open(SCREEN, encoding="utf-8")).get(wfk, {})
    except (OSError, ValueError):
        scr = {}

    def mark(where, eid, val, why=""):
        r_ = rec.get(where, {}).get(eid)
        if isinstance(r_, str) and r_.lower().startswith("n/a"):
            return ("n/a", r_)
        if isinstance(r_, dict) and val == "NO" and r_.get("plan"):
            return ("plan", f"{why} - planned: {r_['plan']}")
        if isinstance(r_, dict) and val in ("NO", "?", "todo") and r_.get("date") and not r_.get("plan"):
            return ("yes", f"recorded {r_['date']}" + (f": {r_.get('note')}" if r_.get("note") else ""))
        return (val, why)

    for s in steps:
        bid = s["id"]
        if only and bid != only:
            continue
        if s.get("panel") is None:
            continue
        bl = defs.get(bid)
        B = {}
        B["B1"] = ("yes", s["name"])
        B["B2"] = ("yes", f"{len(bl)} steps") if bl else ("NO", "the steps are only inside the panel code")
        if bl:
            last = bl[-1]
            B["B3"] = (("yes", last["title"]) if last["title"].lower().startswith("approve") and
                       not (last.get("default") or (True, False))[1] else ("NO", f"last step: {last['title']}"))
        else:
            B["B3"] = ("?", "steps not readable")
        doc = s.get("doc") or ""
        pg = [p for p in pages if os.path.basename(p).startswith((bid + "_", doc + ".", doc + "_"))]
        th = [p for p in pg if p.endswith("_th.md")]
        B["B4"] = (("yes", ", ".join(os.path.basename(p) for p in pg)) if pg and th else
                   ("NO", ("no Thai page: " + ", ".join(os.path.basename(p) for p in pg)) if pg else "no step page"))
        B["B5"] = (("yes", "named in the manual") if re.search(r"\b" + re.escape(bid) + r"\b", mtext) else
                   ("NO", "the manual does not name it"))
        B["B6"] = ("yes", "") if covered(cap_cols, bid) else ("NO", "no column covers it in panel_capabilities.md")
        fails = [d for d in dres if d[1] == "FAIL" and (str(d[2]).startswith(bid + " ") or str(d[2]) == bid or
                 reg.get(str(d[2]), {}).get("step") == bid)]
        B["B7"] = ("yes", "no FAIL") if not fails else ("NO", "; ".join(d[3][:90] for d in fails[:2]))
        B["B8"] = (("yes", "matches") if look_ok else ("NO", "the look and feel document is out of date")
                   if look_ok is False else ("?", "could not check"))
        # 2026-12-10: the situation test's results (panel_states_check.py, state level so far)
        try:
            sres = json.load(open(os.path.join(cowork_paths.ROOT, "docs", f"situations_{wfk}"
                                                                         ".json"), encoding="utf-8"))
        except (OSError, ValueError):
            sres = {}
        mine = [v for v in sres.values() if v.get("block") == bid]
        if not mine:
            B["B9"] = ("todo", "no situation rows for this Block yet")
        elif all(v.get("result") == "PASS" for v in mine):
            B["B9"] = ("yes", f"{len(mine)} situations pass (state level, {max(v['date'] for v in mine)}); the "
                              "panel level (buttons, locks, Approve) is the next version")
        else:
            B["B9"] = ("NO", "failing: " + ", ".join(k for k, v in sres.items() if v.get("block") == bid and
                                                     v.get("result") != "PASS"))
        B["B10"] = ("?", "not recorded")
        sc_of = getattr(wf.DEF, "scope", None)         # 2026-12-10 (table B11): per site or per scenario, declared
        try:
            sc_ = sc_of(cfg, bid) if sc_of else None
        except Exception:  # noqa: BLE001
            sc_ = None
        B["B11"] = ("yes", sc_) if sc_ else ("NO", "the workflow does not declare the Block's scope (scope())")
        # 2026-12-10 (B12, operator: "when building each panel, it should refer to the panel standard ... routine and
        # forced"): the rows document names the standard sections the Block applies
        rows_docs = [p for p in glob.glob(os.path.join(cowork_paths.ROOT, "docs", "block_rows", "*.md"))
                     if re.search(r"(^|[_ ])" + re.escape(bid) + r"([_ .]|run|$)", os.path.basename(p))]
        if not rows_docs:
            B["B12"] = ("?", "no rows document yet (docs\\block_rows\\); written before the Block is next changed")
        else:
            has = [p for p in rows_docs if re.search(r"^#+ .*Standard sections applied", open(p, encoding="utf-8")
                                                     .read(), re.M | re.I)]
            B["B12"] = (("yes", os.path.basename(has[0])) if has else
                        ("NO", "the rows (" + os.path.basename(rows_docs[0]) + ") do not name the standard sections"))
        # 2026-12-12 (table B14, operator: "you are making changes to the table rows also. Correct? I should not have to
        # ask"): the rows document is not older than the Block's code
        codes = (load().get("rows_code") or {}).get(bid)
        if not codes:
            B["B14"] = ("?", "no code files listed for this Block (panel_table.json rows_code)")
        elif not rows_docs:
            B["B14"] = ("NO", "no rows document")
        else:
            newest_code = max((os.path.getmtime(os.path.join(cowork_paths.ROOT, c)) for c in codes
                               if os.path.exists(os.path.join(cowork_paths.ROOT, c))), default=0)
            newest_rows = max(os.path.getmtime(p_) for p_ in rows_docs)
            B["B14"] = (("yes", "rows " + time.strftime("%m-%d %H:%M", time.localtime(newest_rows))) if newest_rows >= newest_code
                        else ("NO", "the rows (" + os.path.basename(rows_docs[0]) + ", " +
                              time.strftime("%m-%d %H:%M", time.localtime(newest_rows)) + ") are older than the code (" +
                              time.strftime("%m-%d %H:%M", time.localtime(newest_code)) + "): update the rows, before and after the change"))
        # 2026-12-10 (table B13, F5 rows P1 / D1): one Block writes into the city model; the others hand it a package
        writers = set(W.get("model_writers") or [])
        city_dir = os.path.normcase(os.path.abspath((cfg.get(W.get("model_key") or "-") or {}).get("folder") or "?"))
        wr = [r for r in cat_rows if r[2] == bid and r[5] and os.path.normcase(os.path.abspath(r[5])).startswith(city_dir)]
        B["B13"] = (("yes", "no result of this Block lies in the model's folder") if not wr or bid in writers
                    else ("NO", "writes into the model: " + ", ".join(r[0] for r in wr) +
                          " (only " + ", ".join(sorted(writers)) + " may; others hand over a package)")) if writers \
            else ("n/a", "this workflow writes no model (cowork_project.json model_writers)")
        # 2026-12-15 (table B15, standard §6g, operator: "the panel and the table row of the block should be
        # connected"): every button's state from the record through the table, no other switch
        try:
            from cowork_ui import rules_engine as _re15
            on15 = _re15.activation_on(cfg)
        except Exception:  # noqa: BLE001
            on15 = False
        B["B15"] = (("yes", "the rules engine sets every button (R-A1-R-A10)") if on15 else
                    ("n/a", "no block panel") if not bl else
                    ("NO", "buttons switched by the panel's own code (footer test, window mode, lock list), not by "
                           "the table: switch the workflow to the table's activation (dry run first, §6g)"))
        for k in list(B):
            B[k] = mark(bid, k, *B[k])
        rows_b.append((bid, s["name"], B))
        for k, (v, why) in B.items():
            if v in ("NO",):
                gaps.append((bid, k, why))

        stored = wf.blocks(cfg, bid) if bl else {}
        try:
            shown = json.load(open(os.path.join(os.path.dirname(wf.blocks_path(cfg, bid)), "blocks_shown.json"),
                                   encoding="utf-8"))
        except (OSError, ValueError, Exception):  # noqa: BLE001
            shown = {}
        for b in bl or []:
            sid = b["id"]
            where = f"{bid} {sid}"
            approve = b["title"].lower().startswith("approve")
            S = {}
            S["S1"] = ("yes", "") if (b.get("why") and b.get("gives")) else ("NO", "why / gives not written")
            S["S2"] = ("yes", "") if callable(b.get("check")) else ("NO", "no check")
            arts = [r for r in controller.block_artifacts(reg, bid, sid)]
            if approve:
                for k in ("S3", "S4", "S5", "S6", "S7"):
                    S[k] = ("n/a", "the Approve step")
            else:
                low = b["title"].lower()
                decide = any(w in low for w in NO_ARTIFACT_WORDS) or b.get("manual")
                mk = str(b.get("makes") or "")
                S["S3"] = (("yes", ", ".join(r["id"] for r in arts)) if arts else
                           ("n/a", mk[4:].strip(" :")[:90]) if mk.lower().startswith("n/a") else
                           ("n/a", "decides / reviews / a card") if decide else ("NO", "makes nothing in the catalog"))
                if arts:
                    noin = [r["id"] for r in arts if not r.get("inputs")]
                    S["S4"] = ("yes", "") if not noin else ("n/a", "a source (no inputs): " + ", ".join(noin))
                    ev = [(r["id"], (r.get("event") or {}).get("action")) for r in arts
                          if r.get("inputs")]               # 2026-12-15: a delivered source is never built, only seen
                    seen = [i for i, a in ev if a and a != "built"]
                    none = [i for i, a in ev if not a]
                    S["S5"] = (("NO", "only seen by the register: " + ", ".join(seen)) if seen else
                               ("?", "not built yet: " + ", ".join(none)) if none else ("yes", ""))
                else:
                    S["S4"] = ("n/a", "no result")
                    S["S5"] = ("n/a", "no result")
                v = b.get("views")
                S["S6"] = (("n/a", str(v)[:80]) if isinstance(v, str) and v.lower().startswith("n/a") else
                           ("yes", "") if v else ("yes", "per build (builds)") if b.get("builds") else
                           ("NO", "no viewers declared"))
                S["S7"] = (("yes", b["ai_action"][:60]) if b.get("ai_action") else
                           ("n/a", "AI never") if b.get("ai") is False else ("NO", "no ai_action text"))
            labels = (shown.get("buttons") or {}).get(sid)
            if labels is None:
                S["S8"] = ("?", "panel not drawn since 12-10")
            else:
                bad = [x for x in labels if role_of(x, T) is None]
                S["S8"] = ("yes", f"{len(labels)} buttons") if not bad else ("NO", "no role: " + "; ".join(bad))
            try:
                st, line = b["check"](stored.get(sid, {}))
            except Exception as ex:  # noqa: BLE001
                st, line = "?", str(ex)
            if st == "redo" and not approve and controller.block_current(reg, bid, sid) \
                    and not str(line).startswith("The last run failed"):
                S["S9"] = ("NO", f"check says redo, register current: {str(line)[:80]}")
            else:
                S["S9"] = ("yes", "")
            # 2026-12-10 (table S10): a step that makes results shows them; 'shows' says what, else its check line
            # must carry the numbers (a line that only names a file is not enough)
            if approve or S["S3"][0] != "yes":
                S["S10"] = ("n/a", "makes no result")
            elif b.get("ways"):                                    # T7 (rewritten 2026-12-10 PM, rows F4 12):
                w_ = b["ways"]                                     # report, viewer, review; no table / chart in
                miss = [k for k in ("report", "viewer", "review") if not w_.get(k)]          # the panel
                drawn = results_drawn(b.get("body"))
                S["S10"] = (("NO", "the ways in miss: " + ", ".join(miss)) if miss else
                            ("NO", "results drawn in the panel (" + ", ".join(drawn) + "): they belong in the report")
                            if drawn else
                            ("NO", "no results sequence (results_seq)") if not b.get("results_seq") else
                            ("yes", "report, viewer, review, sequence: " + str(b.get("shows", ""))[:50]))
            elif b.get("shows"):
                S["S10"] = ("yes", str(b["shows"])[:80])
            elif re.search(r"\d", re.sub(r"\d\d-\d\d \d\d:\d\d|\d{4}-\d\d-\d\d", "", str(line))):
                S["S10"] = ("yes", "the check line: " + str(line)[:70])
            else:
                S["S10"] = ("NO", "shows no result in the panel (declare 'shows')")
            # S11 (2026-12-10, §3a): an engine run is a build, never a bare run button in the body
            bare = bare_runs(b.get("body"))
            x11 = next((x["id"] for x in T.get("exceptions", []) if x.get("overrides") == "S11" and
                        (where in x.get("scope", []) or ("legacy_bare_runs" in x.get("scope", []) and
                                                         where in (T.get("legacy_bare_runs") or [])))), None)
            if approve or not bare:
                S["S11"] = ("yes" if b.get("builds") else "n/a",
                            "builds" if b.get("builds") else ("no engine run" + (f" (exception {x11})" if x11 else "")))
            elif where in (T.get("legacy_bare_runs") or []):
                S["S11"] = ("plan", "built before the rule: converted to builds when the Block is detailed"
                            + (f" (exception {x11})" if x11 else ""))
            else:
                S["S11"] = ("NO", "bare run button(s) in the body (" + ", ".join(bare) + "): declare builds (§3a)")
            # S12 (2026-12-10): looked at on screen against the screen-only rules, recorded
            sc = scr.get(where)
            S["S12"] = (("yes", f"{sc['date']}: {sc.get('note', '')}"[:90]) if sc and sc.get("ok") else
                        ("NO", f"on screen {sc['date']}: {sc.get('note', '')}"[:90]) if sc else
                        ("?", "not checked on screen yet (panel_table.py screen)"))
            # S13 (2026-12-14): a build the register refuses because of ANOTHER step's input needs a person outside the block
            ids13 = [r["id"] for r in arts]
            if approve or not b.get("builds") or not ids13:
                S["S13"] = ("n/a", "no build")
            else:
                ok13, why13 = controller.may(cfg, "run", ids13, reg=reg)
                if ok13:
                    S["S13"] = ("yes", "the builds may run")
                else:
                    own13 = set(ids13)
                    oth = [f"{reg[i].get('title', i)} ({reg[i].get('step')})" for r in arts for i in r["inputs"]
                           if i not in own13 and i in reg and reg[i]["state"] != "current" and reg[i].get("step") != bid]
                    S["S13"] = (("NO", "blocked by another step: " + "; ".join(sorted(set(oth)))[:120] +
                                 " (accept it as an input or fix that step)") if oth else
                                ("yes", "waits for an earlier block of this step"))
            # S14 (2026-12-15, §6g): the buttons the step last drew active match the table for its recorded state
            S["S14"] = drawn_vs_table(T, sid, (shown.get("states") or {}).get(sid), labels, stored.get(sid, {}),
                                      approve, gated=(shown.get("gated") or {}).get(sid),
                                      ref=shown.get("mode") == "reference", known="gated" in shown)
            # S15 (2026-12-15, §3c, rows KIT_standard_audit_rows.md P1-P4): the picture follows the block
            S["S15"] = picture_state(bid, sid, b, approve)
            # S16 (2026-12-20, rows KIT_accept_rows.md AA1-AA7): an Accept after the action
            S["S16"] = accept_state(b, approve, S, len(controller.block_artifacts(reg, bid, sid)) if reg else 0,
                                    labels, (shown.get("grey") or {}).get(sid) if "grey" in shown else None)
            # S17 (2026-12-20, rows KIT_status_script_rows.md BS1-BS9): the state comes from the one status script
            S["S17"] = script_state(cfg, cfg_path, bid, sid, _bs_cache)
            # S18 (2026-12-22, rows KIT_code_sync_rows.md CS1-CS8): an open panel of the step runs the code on disk
            S["S18"] = code_state(bid)
            for k in list(S):
                S[k] = mark(where, k, *S[k])
            rows_s.append((where, b["title"], S))
            for k, (v, why) in S.items():
                if v == "NO":
                    gaps.append((where, k, why))
    return T, rows_b, rows_s, gaps, W


def code_state(sid):
    """S18: (value, why). The open panels of a step (code_sync's register) and whether their code is older than the files."""
    try:
        import code_sync
    except ImportError:
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        import code_sync
    mine = []
    for r in code_sync.running():
        if r.get("kind") != "panel":
            continue
        argv = [str(x) for x in r.get("argv") or []]
        name = os.path.basename(r.get("script") or "").lower()
        if (name.startswith(sid.lower() + "_") or
                any(x == "--step" and i + 1 < len(argv) and argv[i + 1] == sid for i, x in enumerate(argv))):
            mine.append(r)
    if not mine:
        return "n/a", "no panel of this step open"
    old = [r for r in mine if r.get("old")]
    if old:
        return "NO", f"open panel (pid {old[0]['pid']}) runs older code: {old[0]['old']} changed since; Reopen it"
    return "yes", f"{len(mine)} open panel(s) on the code on disk"


def drawn_vs_table(T, sid, st, labels, entry, approve, gated=None, ref=False, known=True):
    """S14: (value, why). The step's drawn active buttons against the table's answer for its recorded state. Grey
    buttons are not recorded, so the reverse is checked for the one press a state waits for (Accept for 'review')."""
    if approve:
        return "n/a", "the Approve box (R-A8)"
    if labels is None or st is None:
        return "?", "panel not drawn since 12-10"
    from cowork_ui import rules_engine as _re
    if not known and st == "review":
        return "?", "drawn before the panel recorded its locks (12-15): open the panel again"
    ans = _re.activation(dict(bid=sid, st=st, gated=gated or None, prov=None, line="", disagree=False,
                              set_aside=False, before=None, seq=None, results=False), ref=ref)
    wrong = []
    for x in labels:
        v = _re.button_state(ans, x)
        if v is not None and not v[0] and v[2] != "R-A7":        # R-A7 (no role) is S8's gap
            wrong.append(f"{x} ({v[1]})")
    miss = []
    if st == "review" and not gated and not ref and not any(str(x).strip().lower().startswith("accept") for x in labels):
        miss.append("Accept (the record waits for it)")
    if not wrong and not miss:
        return "yes", f"{len(labels)} active, as the table for '{ans['state']}'"
    return "NO", ("; ".join(["active, table greys: " + ", ".join(wrong)] if wrong else []) +
                  ("; " if wrong and miss else "") + ("; ".join(["not drawn active: " + ", ".join(miss)] if miss else [])))[:160]


DRY = re.compile(r"(\d+) buttons, (\d+) would change, (\d+) labels with no role, (\d+) errors")


def activation_result(mode, text):
    """AC2 / AC3 (rows KIT_activation_rows.md section 6) from the dry run's last line: [(FAIL | OK, text)]."""
    m = DRY.search(text or "")
    if not m:
        return [("FAIL", f"AC2 the activation dry run ({mode}) gave no result line")]
    n, ch, nr, er = (int(x) for x in m.groups())
    return [("FAIL" if (ch or er or not n) else "OK",
             f"AC2 activation dry run ({mode}): {n} buttons, {ch} differ from the engine, {er} errors"),
            ("FAIL" if nr else "OK", f"AC3 buttons with no role ({mode}): {nr}")]


def activation_audit(cfg_path):
    """Builds every flood step panel hidden, in each mode, in its own process (the dry run patches Tk)."""
    import subprocess
    out = []
    for mode in ("work", "reference"):
        try:
            p = subprocess.run([sys.executable, os.path.join(HERE, "activation_dry_run.py"), "--config",
                                os.path.abspath(cfg_path), "--mode", mode], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=300)
            out += activation_result(mode, p.stdout)
        except Exception as ex:  # noqa: BLE001
            out.append(("FAIL", f"AC2 the activation dry run ({mode}) failed: {ex}"))
    return out


_ENGINE = {}


def engine_audit(cfg_path=None, dry_run=False):
    """The rules engine (rows KIT_rules_engine_rows.md section 7): [(FAIL | WARN | INFO | OK, text)]. Cached per run.
    dry_run: also the activation dry run of the workflow's panels (cowork_project.json 'dry_run')."""
    key = (cfg_path, dry_run)
    if key not in _ENGINE:
        _ENGINE[key] = _engine_audit(cfg_path, dry_run)
    return _ENGINE[key]


def _engine_audit(cfg_path, dry_run):
    out = []
    try:                                   # SP7 (rows KIT_split_rows.md): no project ids in the kit
        sys.path.insert(0, HERE)
        import kit_purity as KP
        found = KP.scan(KP.patterns(KP.project_ids()))
        out.append(("FAIL" if found else "OK", f"SP7 kit purity: {len(found)} project id(s) in the kit"
                    + (": " + ", ".join(f"{f}:{ln} '{h}'" for f, ln, _w, h, _s in found[:5]) if found else "")))
    except Exception as ex:  # noqa: BLE001
        out.append(("FAIL", f"SP7 kit purity could not run: {ex}"))
    if dry_run and cfg_path:
        out += activation_audit(cfg_path)
    try:
        sys.path.insert(0, HERE)
        import inspect
        import rules_engine_check as RC
        from cowork_ui import rules_engine as E
        from cowork_ui import panel_common as pc
        res, untested, untested_x = RC.run()
        bad = [r for r in res if r[3] == "FAIL"]
        out.append(("FAIL" if bad else "OK", f"A1/A6 situation cases: {len(res)}, {len(bad)} failed"
                    + (": " + ", ".join(r[0] for r in bad) if bad else "")))
        if untested or untested_x:
            out.append(("FAIL", f"A1 rules or exceptions with no case: {', '.join(untested + untested_x)}"))
        a, b = E.coverage()
        out.append(("FAIL" if (a or b) else "OK", "table rules with no code: " + (", ".join(a) or "none")
                    + "; code with no table row: " + (", ".join(b) or "none")))
        src = "".join(inspect.getsource(getattr(pc.StepBlocks, m)) for m in ("refresh", "_target", "_second",
                                                                               "_sequence"))
        dec = re.findall(r'^\s*(?:st|st, line|self\.states\[[^]]+\])\s*=\s*"[a-z_]+"', src, re.M)
        out.append(("FAIL" if dec else "OK", "A4 decisions in the panel code outside the engine: "
                    + (str(len(dec)) + " (" + "; ".join(d.strip() for d in dec[:3]) + ")" if dec else "none")))
        probs = E.exception_problems()
        out += [(lv, "A5/A7 " + t) for lv, t in probs]
        if not probs:
            out.append(("OK", f"A5 exceptions: {len(E.table().get('exceptions', []))}, all agreed, none expired or "
                              "in conflict"))
    except Exception as ex:  # noqa: BLE001
        out.append(("FAIL", f"the engine audit failed: {ex}"))
    return out


def _stepdef_class(bid):
    """The StepDef class of a Block (N / D on the N base, flood F), or None (earlier panels)."""
    for mod in ("n_steps", "f_steps"):
        m = sys.modules.get(mod)
        if m is not None and bid in getattr(m, "STEPS", {}):
            return m.STEPS[bid]
    return None


def picture_state(bid, sid, b, approve):
    """S15 (§3c): (value, why) - the block's own picture, the step's draw naming it, n/a, or NO."""
    import inspect
    if approve:
        return ("n/a", "the Approve block")
    pic = b.get("picture")
    if callable(pic):
        return ("yes", "its own picture")
    if isinstance(pic, str) and pic.startswith("n/a"):
        return ("n/a", pic[4:].strip(" :") or pic)
    cls = _stepdef_class(bid)
    if cls is None:
        return ("?", "panel of the earlier generation (no StepDef)")
    try:
        src = inspect.getsource(cls.draw)
    except (TypeError, OSError, AttributeError):
        src = ""
    if "active_block" in src and re.search(r"[\'\"]" + re.escape(sid) + r"[\'\"]", src):
        return ("yes", "the step's draw shows it (active_block)")
    return ("NO", "no picture of its own (§3c): declare 'picture' (ax, P) or 'n/a: why'")


STYLE = os.path.join(cowork_paths.ROOT, ".claude", "skills", "cowork-step-builder", "operator_style.md")
PANEL_STANDARD = os.path.join(cowork_paths.STANDARD, "Cowork Panel Standard.md")


def std_coverage(T):
    """A-std (2026-12-15, rows KIT_standard_audit_rows.md SA1-SA2): every section of the Panel Standard has a check in
    standard_sections (FAIL when not); every operator requirement in operator_style.md names its check (WARN)."""
    out = []
    try:
        text = open(PANEL_STANDARD, encoding="utf-8").read()
    except OSError as ex:
        return [("FAIL", f"A-std: the Panel Standard cannot be read: {ex}")]
    heads = re.findall(r"^#{2,3} (\d+[a-z]?)\. (.+)$", text, re.M)
    have = {x.get("id") for x in T.get("standard_sections", [])}
    miss = [f"{i} {t.strip()[:50]}" for i, t in heads if i not in have]
    out.append(("FAIL" if miss else "OK", f"A-std standard sections with a check: {len(heads) - len(miss)} of "
                f"{len(heads)}" + ("; with no check: " + "; ".join(miss) if miss else "")))
    try:
        rows = [ln for ln in open(STYLE, encoding="utf-8").read().splitlines() if re.match(r"^\| 20\d\d-", ln)]
    except OSError:
        rows = []
    weak = []
    for ln in rows:
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        chk = cells[-1] if cells else ""
        if re.search(r"no check yet|by hand", chk, re.I) or not re.search(
                r"\b[BS]\d+\b|§|[Ss]tandard \d|--check|\.py|audit|test", chk):
            weak.append(f"{cells[0]} \"{cells[1][:60]}\" ({chk[:40]})")
    out.append(("WARN" if weak else "OK", f"A-std operator requirements with a check: {len(rows) - len(weak)} of "
                f"{len(rows)}" + ("; with none: " + "; ".join(weak) if weak else "")))
    return out


def to_md(cfg_path, T, rows_b, rows_s, gaps, W):
    be = [e["id"] for e in T["block_elements"]]
    se = [e["id"] for e in T["step_elements"]]
    names = {e["id"]: e["name"] for e in T["block_elements"] + T["step_elements"]}
    L = [f"# Panel table audit - {W.get('title') or W.get('key', '')} - {time.strftime('%Y-%m-%d %H:%M')}", "",
         f"Config `{cfg_path}`. The table: `methodology\\standard\\Cowork Panel Table.md` (version {T['version']}). "
         "Read only; nothing was changed.", "",
         f"**{len(gaps)} gaps (NO)** in {len(rows_b)} Blocks and {len(rows_s)} steps; "
         f"{sum(1 for _w, _t, X in rows_b + rows_s for v, _ in X.values() if v == 'plan')} planned (plan).", "",
         "## Standard coverage (A-std: the panel audited against the standard)", ""]
    L += [f"- **{lv}** {t}" for lv, t in std_coverage(T)]
    L += ["", "## Blocks", "", "| Block | " + " | ".join(f"{k} {names[k]}" for k in be) + " |",
         "|---|" + "---|" * len(be)]
    for bid, name, B in rows_b:
        L.append(f"| **{bid}** {name} | " + " | ".join(B[k][0] for k in be) + " |")
    L += ["", "## Steps", "", "| Step | " + " | ".join(f"{k} {names[k]}" for k in se) + " |",
          "|---|" + "---|" * len(se)]
    for where, title, S in rows_s:
        L.append(f"| **{where}** {title[:50]} | " + " | ".join(S[k][0] for k in se) + " |")
    L += ["", "## Gaps: what to do", "", "| Where | Element | Found | What it needs |", "|---|---|---|---|"]
    what = {e["id"]: e["what"] for e in T["block_elements"] + T["step_elements"]}
    for where, k, why in gaps:
        L.append(f"| {where} | {k} {names[k]} | {why} | {what[k]} |")
    L += ["", "## The rules engine and its exceptions", ""]
    L += [f"- **{lv}** {t}" for lv, t in engine_audit(cfg_path, bool(W.get("dry_run")))]
    L += ["", "## Notes per cell (not yes)", ""]
    for where, _t, X in [(b, n, B) for b, n, B in rows_b] + rows_s:
        notes = [f"{k}: {v} - {w}" for k, (v, w) in X.items() if v != "yes" and w]
        if notes:
            L.append(f"- **{where}**: " + "; ".join(notes))
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s1 = sub.add_parser("standard")
    s1.add_argument("--check", action="store_true")
    s1.add_argument("--out", default=OUT)
    s2 = sub.add_parser("audit")
    s2.add_argument("--config", required=True)
    s2.add_argument("--block")
    s2.add_argument("--md")
    s3 = sub.add_parser("record")
    s3.add_argument("--config", required=True)
    s3.add_argument("where")
    s3.add_argument("element")
    s3.add_argument("--na")
    s3.add_argument("--plan", help="a gap with its plan: what makes it yes, and when")
    s3.add_argument("--note", default="")
    s4 = sub.add_parser("screen", help="S12: record that the AI agent looked at a drawn step on screen")
    s4.add_argument("--config", required=True)
    s4.add_argument("where", help="e.g. '<Block> <step>'")
    s4.add_argument("--ok", action="store_true", help="it meets the screen-only rules")
    s4.add_argument("--note", required=True, help="what was looked at; what is wrong when not --ok")
    a = ap.parse_args()
    if a.cmd == "standard":
        text = standard(load(kit_only=True))
        if a.check:
            try:
                cur = open(a.out, encoding="utf-8").read().replace("\r\n", "\n")
            except OSError:
                cur = ""
            ok = cur == text
            print("panel table: " + ("the document matches the table" if ok else "OUT OF DATE: run panel_table.py "
                                                                                  "standard"))
            sys.exit(0 if ok else 1)
        open(a.out, "w", encoding="utf-8", newline="\r\n").write(text)
        print("written", a.out)
        return
    cfg = json.load(open(a.config, encoding="utf-8"))
    cowork_paths.setup(dsm=False)
    import status_db
    wfk = cowork_paths.workflow_key(cfg)
    if a.cmd == "screen":
        try:
            allr = json.load(open(SCREEN, encoding="utf-8"))
        except (OSError, ValueError):
            allr = {}
        allr.setdefault(wfk, {})[a.where] = {"date": time.strftime("%Y-%m-%d %H:%M"), "ok": a.ok, "note": a.note}
        os.makedirs(os.path.dirname(SCREEN), exist_ok=True)
        json.dump(allr, open(SCREEN, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        print("screen check recorded", wfk, a.where, "ok" if a.ok else "NOT ok", "-", a.note)
        return
    if a.cmd == "record":
        try:
            allr = json.load(open(RECORDS, encoding="utf-8"))
        except (OSError, ValueError):
            allr = {}
        e = allr.setdefault(wfk, {}).setdefault(a.where, {})
        e[a.element] = (a.na if a.na else {"date": time.strftime("%Y-%m-%d %H:%M"), "plan": a.plan} if a.plan else
                        {"date": time.strftime("%Y-%m-%d %H:%M"), "note": a.note})
        os.makedirs(os.path.dirname(RECORDS), exist_ok=True)
        json.dump(allr, open(RECORDS, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        print("recorded", wfk, a.where, a.element, e[a.element])
        return
    T, rb, rs, gaps, W = audit(cfg, a.config, a.block)
    out = a.md or os.path.join(cowork_paths.ROOT, "docs", f"panel_table_{wfk}.md")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    open(out, "w", encoding="utf-8", newline="\r\n").write(to_md(a.config, T, rb, rs, gaps, W))
    print(f"{len(rb)} Blocks, {len(rs)} steps, {len(gaps)} gaps (NO) -> {out}")
    for lv, t in std_coverage(T):
        if lv != "OK":
            print(f"  STANDARD {lv}: {t[:400]}")
    for lv, t in engine_audit(a.config, bool(W.get("dry_run"))):
        if lv != "OK":
            print(f"  ENGINE {lv}: {t}")
    for where, k, why in gaps[:40]:
        print(f"  NO  {where:8s} {k:4s} {why[:110]}")


if __name__ == "__main__":
    main()
