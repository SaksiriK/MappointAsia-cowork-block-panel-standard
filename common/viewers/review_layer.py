r"""
The step's review list as a QGIS layer (2026-12-01): every panel with a list of items to decide (D3-D9) writes
<step folder>\review.gpkg, layer "review", one feature per item (doubtful or already marked), with the item's own
shape (points and lines as small areas), in map order. In QGIS (the listener's review mode) the operator hovers
for the details, right-clicks for the step's choices and left-clicks one; the decision is written straight
into the layer (no edit mode). The panel reads it back:

    fields  key, num, label, why, sugg, doubt, details, ord      the item (read only)
            decision, by, when, note                             the operator's decision (QGIS or panel)
            panel_mark                                           the panel's mark when the layer was last synced

sync(S): a decision changed in QGIS (decision != panel_mark) is taken into the panel's marks, unless the panel's
mark also changed since the last sync to something else (a conflict: the panel's mark stays, listed); then the
layer is brought up to date with the panel (new items added undecided, items no longer listed dropped and
reported). Keys unchanged -> only the decision columns are updated in place (QGIS may keep the layer open);
otherwise the file is rewritten (QGIS reloads it).
"""
import json
import os
import sqlite3
import time

LAYER = "review"
CELL_M = 200.0              # map order: rows of this height, north to south, alternating direction


def path(S):
    return os.path.join(S.out, getattr(S, "rev_file", "review") + ".gpkg")


def spec_path(S):
    return os.path.join(S.out, getattr(S, "rev_file", "review") + ".json")


def _code(m):
    if isinstance(m, dict):
        m = m.get("mark")
    return None if m in (None, "") else str(m)


def _area(g, x, y):
    from shapely.geometry import Point
    if g is None or g.is_empty:
        return Point(x, y).buffer(4)
    if g.geom_type in ("Point", "MultiPoint"):
        return g.buffer(4)
    if g.geom_type in ("LineString", "MultiLineString"):
        return g.buffer(1.5)
    return g


def _order(items):
    def k(it):
        row = int(-it["y"] // CELL_M)
        return row, it["x"] if row % 2 == 0 else -it["x"]
    return {it["key"]: i + 1 for i, it in enumerate(sorted(items, key=k))}


def _env(blob):
    """The envelope (minx, maxx, miny, maxy) and empty flag stored in a GeoPackage geometry blob's header."""
    import struct
    if not blob or blob[:2] != b"GP":
        return None, True
    fl = blob[3]
    e = (fl >> 1) & 7
    end = "<" if fl & 1 else ">"
    if e == 0:
        return None, bool(fl & 16)
    return struct.unpack(end + "4d", blob[8:40]), bool(fl & 16)


def _connect(p):
    """sqlite3 on the GeoPackage with the ST_ functions its R-tree triggers call (an attribute update fires them;
    the values come from each blob's own envelope, so the index stays as it is)."""
    con = sqlite3.connect(p, timeout=10)
    for i, n in enumerate(("ST_MinX", "ST_MaxX", "ST_MinY", "ST_MaxY")):
        con.create_function(n, 1, lambda b, i=i: (_env(b)[0] or (None,) * 4)[i], deterministic=True)
    con.create_function("ST_IsEmpty", 1, lambda b: int(_env(b)[1] or _env(b)[0] is None), deterministic=True)
    return con


def _read_layer(p):
    if not os.path.exists(p):
        return {}
    con = sqlite3.connect(p)
    try:
        rows = con.execute(f'SELECT key, decision, panel_mark, "by", "when", note FROM "{LAYER}"').fetchall()
    except sqlite3.Error:
        return {}
    finally:
        con.close()
    return {r[0]: {"decision": r[1], "panel_mark": r[2], "by": r[3], "when": r[4], "note": r[5]} for r in rows}


def _has_col(p, col):
    con = sqlite3.connect(p)
    try:
        return any(r[1] == col for r in con.execute(f'PRAGMA table_info("{LAYER}")'))
    except sqlite3.Error:
        return False
    finally:
        con.close()


def _group_order(items):
    """Order for 'group by group' (2026-12-02): the groups as their first item comes (items give grp_rank), then
    each group's items by grp_ord (e.g. a canal from its top to its outlet)."""
    k = sorted(items, key=lambda it: (it.get("grp_rank", 10 ** 6), str(it.get("grp") or "~"),
                                      it.get("grp_ord") if it.get("grp_ord") is not None else 10 ** 9))
    return {it["key"]: i + 1 for i, it in enumerate(k)}


def listed(S, items, marks):
    return [it for it in items if it.get("doubt") or _code(S.mark_of(it, marks))]


# ---- one order for the panel's list and the QGIS list (2026-12-05) ----
# The panel chooses it (its "Order:" box); it is kept in the step's review .json ("order"), and the QGIS list
# (listener v35) follows it. The layer carries one rank column per order, so changing it rewrites nothing:
#   map  ord   map order (200 m rows, north to south, alternating)      num   ordn  by the item's number
#   kind ordk  by kind (items that give "kind"), then number            grp   ord2  group by group (steps with groups)
ORDER_COL = {"map": "ord", "num": "ordn", "kind": "ordk", "grp": "ord2"}
ORDER_NAME = {"map": "Map order", "num": "By number", "kind": "By kind"}


def _nat(s):
    import re
    return tuple((0, int(t), "") if t.isdigit() else (1, 0, t) for t in re.findall(r"\d+|\D+", str(s)))


def _rank(items, key):
    return {it["key"]: i + 1 for i, it in enumerate(sorted(items, key=key))}


def _read_spec(S):
    try:
        with open(spec_path(S), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _cols(S):
    p = path(S)
    if not os.path.exists(p):
        return set()
    con = sqlite3.connect(p)
    try:
        return {r[1] for r in con.execute(f'PRAGMA table_info("{LAYER}")')}
    except sqlite3.Error:
        return set()
    finally:
        con.close()


def order_choices(S):
    """[(code, name)] the step offers: map and number always, kind / group when its layer has them."""
    cols = _cols(S)
    out = [("map", ORDER_NAME["map"]), ("num", ORDER_NAME["num"])]
    if "ordk" in cols:
        out.append(("kind", ORDER_NAME["kind"]))
    if "ord2" in cols:
        out.append(("grp", getattr(S, "group_label", None) or _read_spec(S).get("grouped") or "Group by group"))
    return out


def get_order(S):
    o = _read_spec(S).get("order")
    return o if o in dict(order_choices(S)) else "map"


def set_order(S, mode):
    """Keep the chosen order in the step's review .json (the QGIS list follows it within a few seconds)."""
    spec = _read_spec(S)
    spec["order"] = mode
    spec["order_name"] = dict(order_choices(S)).get(mode, mode)
    tmp = spec_path(S) + ".tmp"
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(spec, f, indent=1, ensure_ascii=False)
    os.replace(tmp, spec_path(S))


def ranks(S, mode=None):
    """{key: rank} of the items in the QGIS layer, in the chosen order (as the QGIS list shows them)."""
    mode = mode or get_order(S)
    p = path(S)
    col = ORDER_COL.get(mode, "ord")
    if not os.path.exists(p) or col not in _cols(S):
        col = "ord"
    if not os.path.exists(p) or col not in _cols(S):
        return {}
    con = sqlite3.connect(p)
    try:
        rows = con.execute(f'SELECT key, "{col}" FROM "{LAYER}"').fetchall()
    except sqlite3.Error:
        return {}
    finally:
        con.close()
    rows.sort(key=lambda r: (r[1] if r[1] is not None else 10 ** 9))
    return {k: i + 1 for i, (k, _) in enumerate(rows)}


def arrange(S, items, mode=None):
    """(items in the chosen order, {key: position}). The position is the one the QGIS list shows (the item's
    place in the whole review layer); items not in the layer (not doubtful, not marked) come after, by number."""
    rk = ranks(S, mode)
    out = sorted(items, key=lambda it: (0, rk[it["key"]], ()) if it["key"] in rk
                 else (1, 0, _nat(it.get("num") or it.get("label") or it["key"])))
    return out, rk


def order_box(parent, S_of, on_change):
    """The panel's 'Order:' box (a ttk frame to pack): the choices of the step; a change is saved for QGIS too."""
    import tkinter as tk
    from tkinter import ttk
    fr = ttk.Frame(parent)
    ttk.Label(fr, text="Order:").pack(side="left")
    var = tk.StringVar()
    cb = ttk.Combobox(fr, textvariable=var, state="readonly", width=24)
    cb.pack(side="left", padx=4)

    def load():
        S = S_of()
        ch = order_choices(S)
        cb["values"] = [n for _, n in ch]
        var.set(dict(ch).get(get_order(S), ch[0][1]))

    def picked(_e=None):
        S = S_of()
        code = {n: c for c, n in order_choices(S)}.get(var.get(), "map")
        set_order(S, code)
        if ORDER_COL.get(code) not in _cols(S) and os.path.exists(path(S)):
            try:                                # a layer from before 2026-12-05: add the rank columns now
                sync(S, log=lambda *a: None)
            except Exception:  # noqa: BLE001
                pass
        on_change()
    cb.bind("<<ComboboxSelected>>", picked)
    cb.bind("<Button-1>", lambda e: load(), add="+")       # choices may grow once the layer is written
    load()
    fr.reload = load
    return fr


def _register_late(S, applied, by_key, log=print):
    """2026-12-06 (cross-panel audit): a decision taken in from QGIS (its review layer, or the right-click on any
    feature) on a step that is already approved goes into the change register, as a click in the panel does -
    for every list (D1 f, D2 c/d/e, D3-D9)."""
    if not applied:
        return
    try:
        if not str(S.sid).startswith("D"):     # the flood workflow has no change register yet (design: later)
            return
        from cowork_ui import workflow as wf_   # the workflow of this process (shared base, 2026-12-06)
        sid2 = str(S.sid)[:2]
        folder = next(s_[1] for s_ in wf_.STEPS if s_[0] == sid2)
        if not os.path.exists(os.path.join(S.cfg["out_dir"], folder, "approval.json")):
            return
        import change_register as cr
        for a_ in applied:
            it = by_key.get(a_["key"]) or {}
            b_ = a_.get("before")
            cr.add_mark_change(S.cfg, sid2, a_.get("num") or a_["key"], b_ if isinstance(b_, str) else str(b_ or ""),
                               a_.get("mark") or "", it.get("x"), it.get("y"), made_in=sid2)
        log(f"{S.sid}: {len(applied)} decision(s) from QGIS after approval -> the change register")
    except Exception as e:  # noqa: BLE001
        log(f"{S.sid}: change register not updated ({e})")


def sync(S, items=None, log=print):
    """Take the QGIS decisions into the panel, then bring the layer up to date. -> summary dict."""
    import geopandas as gpd
    import pandas as pd
    items = S.items() if items is None else items
    marks = S.get_marks()
    p = path(S)
    old = _read_layer(p)
    by_key = {it["key"]: it for it in items}
    applied, conflicts = [], []
    try:                                       # marks.json of plain codes: one write for many (the steps the
        import cowork_paths                    # workflow declares, BULK_MARK_STEPS; SP5)
        _m = cowork_paths.catalog_module(S.cfg)
        bulk = S.sid in tuple(getattr(_m, "BULK_MARK_STEPS", ()) or ())
    except Exception:  # noqa: BLE001
        bulk = False
    m_all = S.get_marks() if bulk else None
    for k, r in old.items():
        it = by_key.get(k)
        dec, pm = _code(r["decision"]), _code(r["panel_mark"])
        if it is None or dec == pm:
            continue
        cur = _code(S.mark_of(it, marks))
        if cur != pm and cur != dec:            # changed on both sides: the panel's mark stays
            conflicts.append({"key": k, "num": it["num"], "qgis": dec, "panel": cur})
            continue
        if cur == dec:
            continue
        if bulk:
            if dec:
                m_all[k] = dec
            else:
                m_all.pop(k, None)
        elif getattr(S, "takes_note", False):
            S.set_mark(it, dec, note=r.get("note"))
        else:
            S.set_mark(it, dec)
        applied.append({"key": k, "num": it["num"], "mark": dec, "before": cur})
    if bulk and applied:
        tmp = S.marks_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(m_all, f, indent=1, ensure_ascii=False)
        os.replace(tmp, S.marks_path())
    marks = S.get_marks()
    refused = []                                # v22: a choice that does not fit the item (e.g. D5 'accept' on a hump)
    if not bulk:
        for a_ in list(applied):
            cur = _code(S.mark_of(by_key[a_["key"]], marks))
            if cur != a_["mark"]:
                applied.remove(a_)
                refused.append(dict(a_, kept=cur))
    _register_late(S, applied, by_key, log)
    its = listed(S, items, marks)
    keys = [it["key"] for it in its]
    gone = [k for k in old if k not in set(keys)]
    new = [k for k in keys if k not in old]
    now = time.strftime("%Y-%m-%d %H:%M")
    rows = {}
    for it in its:
        c = _code(S.mark_of(it, marks))
        o = old.get(it["key"], {})
        rows[it["key"]] = {"decision": c, "panel_mark": c, "note": o.get("note"),
                           "by": o.get("by") if c and c == _code(o.get("decision")) else ("panel" if c else None),
                           "when": o.get("when") if c and c == _code(o.get("decision")) else (now if c else None)}
    grouped = any(it.get("grp") not in (None, "") for it in its)
    ord2 = _group_order(its) if grouped else {}
    rewritten = False
    kinds = any(it.get("kind") not in (None, "") for it in its)
    if old and not gone and not new and (not grouped or _has_col(p, "ord2")) and _has_col(p, "ordn")             and (not kinds or _has_col(p, "ordk")) \
            and (not any(it.get("kcol") for it in its) or _has_col(p, "kcol")):
        con = _connect(p)
        try:
            nm = dict(S.marks)            # the suggestion and the text can change with a new analysis: keep them current
            sg = {it["key"]: (str(it.get("sugg") or ""), nm.get(it.get("sugg"), str(it.get("sugg") or "")),
                              str(it.get("why", ""))[:300],
                              "\n".join(str(x) for x in it.get("details", []))[:2000]) for it in its}
            con.executemany(f'UPDATE "{LAYER}" SET decision=?, panel_mark=?, "by"=?, "when"=?, sugg=?, sugg_txt=?, '
                            'why=?, details=? WHERE key=?',
                            [(r["decision"], r["panel_mark"], r["by"], r["when"], *sg[k], k) for k, r in rows.items()])
            con.commit()
        finally:
            con.close()
    else:
        order = _order(its)
        ordn = _rank(its, lambda it: (_nat(it.get("num") if it.get("num") not in (None, "") else it["key"]),
                                      order[it["key"]]))
        ordk = _rank(its, lambda it: (str(it.get("kind") or "~"), _nat(it.get("num") or it["key"]))) if kinds else {}
        names = dict(S.marks)
        recs = [{
            "key": it["key"], "num": str(it["num"]), "label": str(it.get("label", ""))[:200],
            "why": str(it.get("why", ""))[:300], "sugg": str(it.get("sugg") or ""),
            "sugg_txt": names.get(it.get("sugg"), str(it.get("sugg") or "")), "doubt": int(bool(it.get("doubt"))),
            "details": "\n".join(str(x) for x in it.get("details", []))[:2000], "ord": order[it["key"]],
            "ordn": ordn[it["key"]], **({"kind": str(it.get("kind") or ""), "ordk": ordk[it["key"]]} if kinds else {}),
            **({"kcol": str(it.get("kcol"))} if it.get("kcol") else {}),
            "x": round(float(it["x"]), 1), "y": round(float(it["y"]), 1), **rows[it["key"]],
            **({"grp": str(it.get("grp") or "-"), "ord2": ord2[it["key"]]} if grouped else {}),
            "geometry": _area(it.get("geom"), it["x"], it["y"])} for it in its]
        if recs:
            g = gpd.GeoDataFrame(recs, geometry="geometry", crs=f"EPSG:{S.cfg['epsg']}")
        else:                                   # nothing listed (e.g. D8 before its runs): an empty layer
            g = gpd.GeoDataFrame({"key": pd.Series([], dtype=str), "decision": pd.Series([], dtype=str),
                                  "ord": pd.Series([], dtype=int)},
                                 geometry=gpd.GeoSeries([], crs=f"EPSG:{S.cfg['epsg']}"), crs=f"EPSG:{S.cfg['epsg']}")
        import gpkg_io
        sc = ORDER_COL.get(_read_spec(S).get("order"), "ord")    # rows in the chosen order (QGIS's table too)
        sc = sc if sc in g else "ord"
        gpkg_io.write_layer(g.sort_values(sc) if sc in g else g, p, LAYER)
        rewritten = True
    spec = {"step": S.sid, "title": S.title, "gpkg": p, "layer": LAYER, "choices": [list(c) for c in S.marks],
            "date": now, "items": len(its), "undecided": sum(1 for r in rows.values() if not r["decision"]),
            "group": getattr(S, "group", S.sid), "title_short": getattr(S, "title_short", S.sid),
            "name": f"{getattr(S, 'title_short', S.sid)} review: right-click an item to decide",
            "qtm": getattr(S, "qtm", "full"), "grouped": getattr(S, "group_label", None) if grouped else None}
    prev = _read_spec(S)                        # the operator's order (the panel's "Order:" box) stays
    if prev.get("order"):
        spec["order"], spec["order_name"] = prev["order"], prev.get("order_name")
    with open(spec_path(S), "w", encoding="utf-8") as f:
        json.dump(spec, f, indent=1, ensure_ascii=False)
    res = {"items": len(its), "undecided": spec["undecided"], "applied": applied, "conflicts": conflicts,
           "refused": refused,
           "new": len(new) if old else 0, "gone": gone, "rewritten": rewritten}
    if applied or conflicts or gone:
        log(f"{S.sid} review layer: {len(applied)} QGIS decision(s) taken in, {len(conflicts)} conflict(s), "
            f"{len(gone)} item(s) no longer listed")
    return res


def extra_layers(cfg, S=None):
    """Opened with a review (2026-12-02): the step's own layers (what its 'Show in QGIS' sends; unticked), and from
    D2 on the DSM built so far (D6, newest version; unticked, as relief) and YOUR corrections layer (the file
    itself: toggle editing, draw, pick the type in the form, save)."""
    # (the workflow's layers: its catalog module's review_layers, SP5)
    out = []
    own = []
    try:
        keep = set(getattr(S, "own_visible", None) or ())
        own = [dict(x, visible=x.get("id") in keep) for x in (S.qgis_layers() if S is not None and hasattr(S, "qgis_layers") else [])
               if x.get("kind") not in ("pointcloud",)]
    except Exception:  # noqa: BLE001
        own = []
    try:                                 # the workflow's own review layers (SP5: its corrections layer, the
        import cowork_paths              # step's input surface...), declared by its catalog module
        _m = cowork_paths.catalog_module(cfg)
        out += _m.review_layers(cfg, S) if _m is not None and hasattr(_m, "review_layers") else []
    except Exception:  # noqa: BLE001
        pass
    seen = {os.path.normcase(x["path"]) for x in out}
    return out + [x for x in own if os.path.normcase(str(x.get("path"))) not in seen
                  and not seen.add(os.path.normcase(str(x.get("path"))))]




def request_qgis(S, cfg, start_key=None):
    """Ask the QGIS listener to open the review layer with the right-click choices, the step bar, the item list,
    the DSM so far and YOUR corrections layer."""
    import sys
    import view_bridge as vb
    rid = time.strftime("%Y%m%d_%H%M%S_") + f"{int(time.time() * 1000) % 1000:03d}{os.urandom(2).hex()}_qgis"
    spec = json.load(open(spec_path(S), encoding="utf-8"))
    import cowork_paths
    cp = os.path.join(cfg["out_dir"], cowork_paths.site_file(cfg))
    spec["helper"] = {"python": sys.executable, "config": cp if os.path.exists(cp) else None,
                      "bridge": os.path.join(os.path.dirname(os.path.abspath(__file__)), "view_bridge.py")}
    req = {"id": rid, "date": time.strftime("%Y-%m-%d %H:%M:%S"), "step": S.sid, "viewer": "qgis",
           "action": "review", "review": spec, "start_key": start_key,
           "layers": extra_layers(cfg, S), "status": "queued"}
    sid = str(S.sid)
    if len(sid) == 2 and vb.current_block().startswith(sid + " "):   # v32: the block whose list this is
        req["block"] = vb.current_block()
    vb._write(os.path.join(vb.queue_dir(cfg), rid + ".json"), vb._stacked(cfg, req))
    vb.ensure_qgis(cfg)
    return rid


def main():
    import argparse
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import cowork_paths
    cowork_paths.setup()
    import review_panel as rp
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--step", required=True)
    ap.add_argument("--open", action="store_true", help="also open it in QGIS")
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding="utf-8"))
    S = rp.STEPS[a.step](cfg)
    r = sync(S)
    print(json.dumps({k: v if not isinstance(v, list) else v[:10] for k, v in r.items()}, indent=1))
    if a.open:
        print(request_qgis(S, cfg))


if __name__ == "__main__":
    main()
