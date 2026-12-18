"""The QGIS layer order (b), by feature then creation agent (rows KIT LO11-LO17, 2026-12-16): the plan only, pure
Python, so the situation tests and the QGIS listener (v53) use the same rules.

Operator: "2 type of order of layers a) chronological b) by feature by creation agent in chronological order"."""
GEO = {"point": 3, "line": 2, "polygon": 1}


def rank_key(r):
    """A build rank [step place, block, depth, id] as a sortable key; none = the lowest."""
    if not r:
        return (-9, "", 0)
    return (r[0] if isinstance(r[0], (int, float)) else -9, str(r[1] or ""),
            r[2] if len(r) > 2 and isinstance(r[2], (int, float)) else 0)


def plan(items):
    """items: [{id, feature, agent, rank, geo ('point' / 'line' / 'polygon')}] -> [(feature, [(agent, [ids])])], top
    first: points above lines above areas, then the group with the newer newest layer above (LO14); inside a group the
    agents newest first, inside an agent the layers newest first (LO11)."""
    F = {}
    for x in items:
        F.setdefault(x.get("feature") or "Other", {}).setdefault(x.get("agent") or "build", []).append(x)

    def newest(xs):
        return max(rank_key(x.get("rank")) for x in xs)
    feats = sorted(F, key=lambda f: (max(GEO.get(x.get("geo"), 0) for a in F[f].values() for x in a),
                                     newest([x for a in F[f].values() for x in a])), reverse=True)
    out = []
    for f in feats:
        ags = sorted(F[f], key=lambda a: newest(F[f][a]), reverse=True)
        out.append((f, [(a, [x["id"] for x in sorted(F[f][a], key=lambda x: rank_key(x.get("rank")), reverse=True)])
                        for a in ags]))
    return out
