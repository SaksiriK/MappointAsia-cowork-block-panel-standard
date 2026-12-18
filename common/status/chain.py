r"""
The DSM chain, stage 1 (2026-12-02; design: docs\steps\workflow.md "The DSM chain"): which surface each step takes
in and puts out, which of its decisions shape that output, and whether the output is CURRENT (built from today's
input and today's decisions) or OUT OF DATE (and why).

    python chain.py --config sites\<site>\dsm_site.json status          the chain, step by step
    python chain.py --config ... stamp D2                                 record a build (the builders do this)
    python chain.py --config ... bootstrap                                stamps for outputs built before stamps

Each surface-building step keeps Dn_folder\chain.json, written when its output is built:
    output      the file, its size / time, checksum
    input       the producing step's output checksum at build time (None for the base DTM)
    decisions   one content checksum per decision part (what the step decided: crossing marks, drawn
                corrections, building types, D5 edits, D7 marks ...) - the content, not the file date
    stale_at_bootstrap   for outputs built before stamps existed: what was already known to be out of date

A step is out of date when its output changed after its stamp, its input is no longer the producing step's
present output, a decision part's content differs from the stamp, or an earlier step is out of date. Steps that
do not build a surface (D3, D6, D8, D9) pass their input on; they are out of date when their input is.

Today's files (stage 1): D2 ground -> D2_ground\ground_conditioned_0p5m.tif; D4 -> D6_assemble\dsm_city_v0.tif
(ground + buildings); D5 -> D6_assemble\dsm_city_v1.tif (+ D5 edits); D7 -> the terrain registered in HEC-RAS
(register.json). The DSM chain's stage 2 moves these to each step's own folder.
"""
import argparse
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))       # common\ (Phase 2 shared base, 2026-12-06)
import cowork_paths  # noqa: E402
cowork_paths.setup()

_CACHE = {}          # (path, mtime, size, kind) -> checksum
_STATE = {}          # out_dir -> (time, state)


def _o(cfg, *p):
    return os.path.join(cfg["out_dir"], *p)


def _read(p, default=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def _fsig(p):
    """(mtime, size) of a file, or None."""
    try:
        s = os.stat(p)
        return [round(s.st_mtime, 1), s.st_size]
    except OSError:
        return None


def _when(p):
    s = _fsig(p)
    return time.strftime("%m-%d %H:%M", time.localtime(s[0])) if s else "missing"


def _cached(p, kind, fn):
    s = _fsig(p)
    if s is None:
        return None
    k = (os.path.normcase(p), s[0], s[1], kind)
    if k not in _CACHE:
        _CACHE[k] = fn(p)
    return _CACHE[k]


def _h(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:16]


def file_hash(p):
    """Full content checksum of a file (rasters at build time)."""
    def f(p_):
        h = hashlib.sha256()
        with open(p_, "rb") as fh:
            for b in iter(lambda: fh.read(1 << 22), b""):
                h.update(b)
        return h.hexdigest()[:16]
    return _cached(p, "file", f)


def json_hash(p, pick=None):
    """Checksum of a json file's content (rewriting the same content keeps it); pick(obj) -> the part that counts."""
    def f(p_):
        d = _read(p_)
        return _h(pick(d) if pick else d)
    return _cached(p, "json" + (pick.__name__ if pick else ""), f)


def vector_hash(p):
    """Checksum of every layer's features (geometry + attributes) of a gpkg / shp - not the file bytes, which
    SQLite rewrites on open."""
    def f(p_):
        import fiona
        h = hashlib.sha256()
        for lay in fiona.listlayers(p_):
            with fiona.open(p_, layer=lay) as src:
                for ft in src:
                    h.update(json.dumps([dict(ft["properties"]), ft["geometry"]["coordinates"] if ft["geometry"]
                                         else None], sort_keys=True, default=str).encode())
        return h.hexdigest()[:16]
    return _cached(p, "vector", f)


# ------------------------------------------------------------------ the workflow's chain (SP4, 2026-12-18)
def _wf(cfg):
    """The config's workflow's catalog module, which declares the chain (cowork_project.json; rows KIT_split_rows.md
    SP4: chain_links, chain_base, chain_parts, chain_part_hash); None when it has none."""
    try:
        import cowork_paths
        return cowork_paths.catalog_module(cfg)
    except Exception:  # noqa: BLE001
        return None


def _parts(cfg, step):
    mod = _wf(cfg)
    return mod.chain_parts(cfg, step) if mod is not None and hasattr(mod, "chain_parts") else []


def _part_hash(cfg, label, path, kind):
    if kind.startswith("cfg:"):
        return _h(cfg.get(kind[4:]))
    if not path or not os.path.exists(path):
        return None
    mod = _wf(cfg)
    if mod is not None and hasattr(mod, "chain_part_hash"):        # the workflow's own kinds (SP4)
        r = mod.chain_part_hash(cfg, label, path, kind, json_hash, _read, _cached, _fsig, _h)
        if r is not NotImplemented:
            return r
    if kind == "json":
        return json_hash(path)
    if kind == "sig":                                # a big raster: its date and size
        return _h(_fsig(path))
    if kind == "vector":
        return vector_hash(path)
    return file_hash(path)


def decisions(cfg, step):
    """{part label: {"hash", "path", "when"}} - the step's decisions as they are now."""
    out = {}
    for label, path, kind in _parts(cfg, step):
        out[label] = {"hash": _part_hash(cfg, label, path, kind), "path": path,
                      "when": _when(path) if path else ""}
    return out


# ------------------------------------------------------------------ the chain
def links(cfg):
    """The steps in order: (step, folder, output file or None = passes its input on, input step or None = the
    base surface) - declared by the workflow (chain_links); [] when it has no chain."""
    mod = _wf(cfg)
    return mod.chain_links(cfg) if mod is not None and hasattr(mod, "chain_links") else []


def base_dtm(cfg):
    mod = _wf(cfg)
    return mod.chain_base(cfg) if mod is not None and hasattr(mod, "chain_base") else None


def stamp_path(cfg, step):
    folder = next(f for s, f, _o_, _i in links(cfg) if s == step)
    return _o(cfg, folder, "chain.json")


def _producer_output(cfg, step):
    """The surface step `step` passes on (its own output, or what it passes through)."""
    L = {s: (out, inp) for s, _f, out, inp in links(cfg)}
    while step and not L[step][0]:
        step = L[step][1]
    return (step, L[step][0]) if step else (None, base_dtm(cfg))


def stamp(cfg, step, note=""):
    """Record a build of `step`'s output: called by the builder when the output is written."""
    L = {s: (out, inp) for s, _f, out, inp in links(cfg)}
    out, inp = L[step]
    if not out or not os.path.exists(out):
        raise SystemExit(f"{step}: no output to stamp ({out})")
    pstep, pout = _producer_output(cfg, inp) if inp else (None, base_dtm(cfg))
    rec = {"step": step, "date": time.strftime("%Y-%m-%d %H:%M"), "note": note,
           "output": {"path": out, "sig": _fsig(out), "hash": file_hash(out)},
           "input": {"step": pstep, "path": pout, "sig": _fsig(pout), "hash": file_hash(pout) if pout and
                     os.path.exists(pout) else None},
           "decisions": {k: {"hash": v["hash"], "when": v["when"]} for k, v in decisions(cfg, step).items()}}
    json.dump(rec, open(stamp_path(cfg, step), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    _STATE.pop(cfg["out_dir"], None)
    try:                                           # 2026-12-06: the central status register (status_db.py)
        import status_db
        art = {s: a for a, s in (status_db._decl(cfg, "CHAIN_ARTIFACTS", {}) or {}).items()}   # step -> artifact
        status_db.record(cfg, art.get(step, step), "chain.stamp", note)
    except Exception:  # noqa: BLE001
        pass
    return rec


def bootstrap(cfg):
    """Stamps for the outputs built before stamps existed (stage 1, from today's files). What the files' dates
    already show as out of date is kept as stale_at_bootstrap (an input rebuilt after the output; a drawn layer
    changed after it); decisions kept in json files carry no reliable date, so they are recorded as they are now
    and checked from here on."""
    done = []
    for step, _f, out, inp in links(cfg):
        if not out or not os.path.exists(out) or os.path.exists(stamp_path(cfg, step)):
            continue
        rec = stamp(cfg, step, note="bootstrap: built before stamps; decisions recorded as on the stamp date")
        stale = []
        if rec["input"]["sig"] and rec["output"]["sig"] and rec["input"]["sig"][0] > rec["output"]["sig"][0] + 60:
            stale.append(f"its input ({rec['input']['step'] or 'base DTM'}) was rebuilt "
                         f"{_when(rec['input']['path'])}, after this output ({_when(out)})")
        for label, path, kind in _parts(cfg, step):
            if kind == "vector" and path and os.path.exists(path) and _fsig(path)[0] > rec["output"]["sig"][0] + 60:
                stale.append(f"{label} changed {_when(path)}, after this output ({_when(out)})")
        rec["stale_at_bootstrap"] = stale
        json.dump(rec, open(stamp_path(cfg, step), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        done.append((step, stale))
    _STATE.pop(cfg["out_dir"], None)
    return done


def _earlier(st, inp):
    """'an earlier step is out of date (D2: <its first own reason>)' - the root cause, not just the step."""
    s = st.get(inp, {})
    own = [r for r in s.get("reasons", []) if not r.startswith("an earlier step")]
    if own:
        return f"an earlier step is out of date ({inp}: {own[0]})"
    up = next((r for r in s.get("reasons", []) if r.startswith("an earlier step")), None)
    return up or f"an earlier step is out of date ({inp})"


def state(cfg, max_age=5.0):
    """{step: {"current": bool, "reasons": [...], "output", "built", "input_step", "input_path"}} for the whole
    chain (cached a few seconds: the panels and the overview ask often)."""
    t, st = _STATE.get(cfg["out_dir"], (0, None))
    if st is not None and time.time() - t < max_age:
        return st
    st = {}
    for step, _f, out, inp in links(cfg):
        reasons = []
        if out is None:                                         # passes its input on
            if inp and not st.get(inp, {}).get("current", True):
                reasons.append(_earlier(st, inp))
            ps, pout = _producer_output(cfg, inp) if inp else (None, base_dtm(cfg))
            st[step] = {"current": not reasons, "reasons": reasons, "output": None, "built": None,
                        "input_step": ps, "input_path": pout, "passes_on": True}
            continue
        rec = _read(stamp_path(cfg, step))
        if not os.path.exists(out):
            st[step] = {"current": False, "reasons": ["not built yet"], "output": out, "built": None,
                        "input_step": inp, "input_path": None}
            continue
        if not rec:
            reasons.append("built before the chain records (no stamp yet)")
        else:
            reasons += rec.get("stale_at_bootstrap") or []
            if _fsig(out) != rec["output"]["sig"]:
                reasons.append(f"its output was rewritten {_when(out)} without a stamp")
            if inp:
                if not st.get(inp, {}).get("current", True):
                    reasons.append(_earlier(st, inp))
                ps, pout = _producer_output(cfg, inp)
                prec = _read(stamp_path(cfg, ps)) if ps else None
                ph = (prec or {}).get("output", {}).get("hash")
                if ph and rec["input"].get("hash") and ph != rec["input"]["hash"]:
                    reasons.append(f"{ps}'s output was rebuilt ({_when(pout)}) after this one was built")
            now = decisions(cfg, step)
            for label, v in now.items():
                if label not in (rec.get("decisions") or {}):     # a part added after this build: recorded at the
                    continue                                       # next build, not a reason now (2026-12-04)
                was = (rec.get("decisions") or {}).get(label, {}).get("hash")
                if v["hash"] != was:
                    reasons.append(f"{label} changed ({v['when']}) since this output was built")
        ps, pout = _producer_output(cfg, inp) if inp else (None, base_dtm(cfg))
        st[step] = {"current": not reasons, "reasons": reasons, "output": out,
                    "built": _when(out), "input_step": ps, "input_path": pout}
    _STATE[cfg["out_dir"]] = (time.time(), st)
    return st


def input_of(cfg, step):
    """(path, label) of the DSM a step works on (its input), with the input's own state - for the panels and QGIS."""
    st = state(cfg)
    s = st.get(step)
    if not s:
        return None, ""
    ps, p = s["input_step"], s["input_path"]
    if not p or not os.path.exists(p):
        return None, ""
    src = st.get(ps, {}) if ps else {"current": True, "built": _when(p)}
    ok = src.get("current", True)
    why = "; ".join(src.get("reasons") or [])
    return p, (f"Input DSM: {ps + ' output' if ps else 'base DTM'} {os.path.basename(p)} (built {src.get('built') or _when(p)})"
               + (" - current" if ok else f" - OUT OF DATE: {why}"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("what", choices=["status", "stamp", "bootstrap"])
    ap.add_argument("step", nargs="?")
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding="utf-8"))
    if a.what == "stamp":
        print(json.dumps(stamp(cfg, a.step), indent=1, ensure_ascii=False))
        return
    if a.what == "bootstrap":
        for s, stale in bootstrap(cfg):
            print(s, "stamped" + (": already out of date - " + "; ".join(stale) if stale else ""))
    for s, v in state(cfg, 0).items():
        print(f"{s}: {'current' if v['current'] else 'OUT OF DATE'}"
              + (f" (passes {v['input_step'] or 'base'} on)" if v.get("passes_on") else f" - {v['output']}")
              + "".join(f"\n      - {r}" for r in v["reasons"]))


if __name__ == "__main__":
    main()
