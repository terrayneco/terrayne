"""Terrayne borough indexes, built from the public data files already in data/ (no downloads).

1. London Delivery Index: how good each borough is at turning planning into finished homes.
   Components (each scored 0-100 as a percentile rank across boroughs, higher = better for delivery):
     planning_speed   time from valid application to decision vs London, same-size schemes (timeline.json)  15%
     majors_on_time   share of major applications decided on time, last 2 years (MHCLG PS2, official.json)     15%
     housing_approval share of all major applications approved, last 2 years (MHCLG PS2; the housing-only
                      count is too small in some boroughs to rank on)                                         10%
     start_rate       share of approved schemes started within 3 years (timeline.json)                        20%
     build_speed      time from start to completion vs London, same-size schemes (timeline.json)            15%
     hdt              Housing Delivery Test measurement (MHCLG)                                                15%
     net_additions    net additional homes per 1,000 residents, average of the last 3 years (MHCLG LT122)    10%
2. London Construction Activity Index: how much building is happening now.
     new_homes        new homes given an energy certificate in the last 4 quarters, per 1,000 residents       45%
     new_homes_trend  change on the 4 quarters before                                                          20%
     approvals        homes approved in the last 4 quarters, per 1,000 residents (pipeline.json)              35%
     (street licences from DfT Street Manager are shown for context, not scored: reporting is patchy)
A component a borough has no data for is left out and the weights are re-scaled; the confidence shows how many
were used. Scores are relative to other London boroughs, not absolute. The City of London is left out (too few residents
for per-resident measures). Writes data/indexes.json and appends a
weekly line to data/indexes-history.json (never overwritten). Run by pages.write_all() and the weekly jobs.
"""
import json, datetime as dt, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = ROOT / "data"
LADS = {"E09000001": "City of London", "E09000002": "Barking and Dagenham", "E09000003": "Barnet", "E09000004": "Bexley",
        "E09000005": "Brent", "E09000006": "Bromley", "E09000007": "Camden", "E09000008": "Croydon", "E09000009": "Ealing",
        "E09000010": "Enfield", "E09000011": "Greenwich", "E09000012": "Hackney", "E09000013": "Hammersmith and Fulham",
        "E09000014": "Haringey", "E09000015": "Harrow", "E09000016": "Havering", "E09000017": "Hillingdon", "E09000018": "Hounslow",
        "E09000019": "Islington", "E09000020": "Kensington and Chelsea", "E09000021": "Kingston upon Thames", "E09000022": "Lambeth",
        "E09000023": "Lewisham", "E09000024": "Merton", "E09000025": "Newham", "E09000026": "Redbridge", "E09000027": "Richmond upon Thames",
        "E09000028": "Southwark", "E09000029": "Sutton", "E09000030": "Tower Hamlets", "E09000031": "Waltham Forest",
        "E09000032": "Wandsworth", "E09000033": "Westminster"}
DELIVERY = {"planning_speed": 0.15, "majors_on_time": 0.15, "housing_approval": 0.10, "start_rate": 0.20, "build_speed": 0.15,
            "hdt": 0.15, "net_additions": 0.10}
ACTIVITY = {"new_homes": 0.45, "new_homes_trend": 0.20, "approvals": 0.35}
# Street licences (scaffolding, hoarding, cranes, compounds) are shown but not scored: only about half of the
# boroughs record them in Street Manager, and some record only cranes, so ranking on them would rank reporting.
LABELS = {"planning_speed": "Planning decision speed", "majors_on_time": "Major decisions on time", "housing_approval": "Major applications approved",
          "start_rate": "Schemes started within 3 years", "build_speed": "Build speed", "hdt": "Housing Delivery Test",
          "net_additions": "Net new homes per 1,000 residents", "new_homes": "New homes certified per 1,000 residents",
          "new_homes_trend": "Change in new homes certified", "approvals": "Homes approved per 1,000 residents",
          "street_licences": "Building-work street licences per 1,000 residents"}
LOWER_BETTER = {"planning_speed", "build_speed"}


def key(n):
    n = re.sub(r"[^a-z]", "", str(n or "").lower().replace("&", "and"))
    n = n.replace("londonborough", "").replace("royalborough", "")
    for c, b in LADS.items():
        k = re.sub(r"[^a-z]", "", b.lower())
        if n == k or n.startswith(k) or k.startswith(n) and len(n) > 5:
            return c
    return {"kingston": "E09000021", "richmond": "E09000027"}.get(n)


def load(name):
    p = D / name
    return json.loads(p.read_text()) if p.exists() else {}


def by_code(d):
    out = {}
    for k, v in (d or {}).items():
        c = k if k in LADS else key(k)
        if c:
            out[c] = v
    return out


def score(raw, weights):
    rows = {}
    for comp in weights:
        vals = sorted(v[comp] for v in raw.values() if v.get(comp) is not None)
        if len(vals) < 8:
            continue
        for c, v in raw.items():
            x = v.get(comp)
            if x is None:
                continue
            below = sum(1 for y in vals if y < x)
            equal = sum(1 for y in vals if y == x)
            pct = (below + 0.5 * equal) / len(vals) * 100
            if comp in LOWER_BETTER:
                pct = 100 - pct
            rows.setdefault(c, {})[comp] = {"value": round(x, 3) if isinstance(x, float) else x, "pct": round(pct)}
    out = []
    for c, comps in rows.items():
        used = {k: w for k, w in weights.items() if k in comps}
        if len(used) < max(3, len(weights) // 2 + 1):
            continue
        tw = sum(used.values())
        s = sum(comps[k]["pct"] * w for k, w in used.items()) / tw
        cf = "H" if len(used) == len(weights) else "M" if len(used) >= len(weights) - 2 else "L"
        out.append({"code": c, "name": LADS[c], "score": round(s), "cf": cf, "used": len(used), "of": len(weights), "components": comps})
    out.sort(key=lambda r: -r["score"])
    for i, r in enumerate(out, 1):
        r["rank"] = i
    return out


def size_adjusted(t, london_bands, st):
    """Borough's typical time for a stage relative to London, schemes of the same size compared with each other:
    the n-weighted average over size bands of (borough median / London median). 1.0 = London typical, below 1 = faster.
    Big inner boroughs build more large and tall schemes, which take longer anywhere; this keeps them comparable."""
    num = den = 0.0
    for bd, g in (t.get("bands") or {}).items():
        b, L = (g or {}).get(st) or {}, (london_bands.get(bd) or {}).get(st) or {}
        if b.get("n", 0) >= 5 and L.get("p50"):
            num += b["n"] * b["p50"] / L["p50"]
            den += b["n"]
    return round(num / den, 3) if den >= 15 else None


def main():
    today = dt.date.today().isoformat()
    tl, off, bor, pipe, sw = load("timeline.json"), load("official.json"), load("borough.json"), load("pipeline.json"), load("streetworks.json")
    T, O, B = by_code(tl.get("boroughs")), by_code(off.get("boroughs")), (bor.get("boroughs") or {})
    P, S = by_code(pipe.get("boroughs")), by_code(sw.get("boroughs"))
    pop = {c: (B.get(c) or {}).get("pop_now") for c in LADS}
    dlv, act, extra = {}, {}, {}
    for c in LADS:
        if c == "E09000001":  # City of London: about 9,000 residents, so per-resident measures don't compare
            continue
        t, o, p, s, n = T.get(c) or {}, O.get(c) or {}, P.get(c) or {}, S.get(c), pop.get(c)
        r = {}
        for comp, st in (("planning_speed", "planning"), ("build_speed", "build")):
            ratio = size_adjusted(t, tl.get("bands") or {}, st)
            if ratio is not None:
                r[comp] = ratio
        if t.get("start_rate_n", 0) >= 20 and t.get("start_rate_3y") is not None:
            r["start_rate"] = t["start_rate_3y"]
        am = o.get("all_majors_2y") or {}
        if am.get("decided", 0) >= 10 and am.get("in_time") is not None:
            r["majors_on_time"] = am["in_time"]
        if am.get("decided", 0) >= 10 and am.get("approval") is not None:
            r["housing_approval"] = am["approval"]
        if (o.get("hdt") or {}).get("measurement") is not None:
            r["hdt"] = o["hdt"]["measurement"]
        na = o.get("net_additions") or []
        if n and len(na) >= 3:
            r["net_additions"] = round(sum(na[-3:]) / 3 / n * 1000, 2)
        dlv[c] = r
        a = {}
        eh = o.get("epc_new_homes") or {}
        if n and eh.get("last_4q") is not None:
            a["new_homes"] = round(eh["last_4q"] / n * 1000, 2)
        if eh.get("prev_4q"):
            a["new_homes_trend"] = round(eh["last_4q"] / eh["prev_4q"] - 1, 3)
        ap = (p.get("approved") or [])
        if n and len(ap) >= 4:
            a["approvals"] = round(sum(ap[-4:]) / n * 1000, 2)
        act[c] = a
        if s and s.get("total"):
            extra.setdefault(c, {})["street"] = s
    delivery, activity = score(dlv, DELIVERY), score(act, ACTIVITY)
    for r in activity:
        if r["code"] in extra:
            r["street"] = extra[r["code"]]["street"]
    out = {"generated": today, "labels": LABELS,
           "delivery": {"weights": DELIVERY, "lower_better": sorted(LOWER_BETTER), "boroughs": delivery,
                        "sources": ["GLA Planning London Datahub (London Development Database)", "MHCLG planning statistics PS2",
                                    "MHCLG Housing Delivery Test", "MHCLG Live Table 122", "GLA population projections"]},
           "activity": {"weights": ACTIVITY, "boroughs": activity, "street_months": sw.get("months") or [],
                        "sources": ["MHCLG energy performance certificates, new dwellings (NB1)", "GLA Planning London Datahub",
                                    "DfT Street Manager open data", "GLA population projections"]}}
    (D / "indexes.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    hp = D / "indexes-history.json"
    hist = json.loads(hp.read_text()) if hp.exists() else []
    line = {"date": today, "delivery": {r["code"]: r["score"] for r in delivery}, "activity": {r["code"]: r["score"] for r in activity}}
    # one line a week: the daily page rebuild replaces this week's line rather than adding a new one
    if hist and (dt.date.fromisoformat(today) - dt.date.fromisoformat(hist[-1]["date"])).days < 6:
        hist[-1] = dict(line, date=hist[-1]["date"]) if hist[-1]["date"] != today else line
    else:
        hist.append(line)
    hist.sort(key=lambda h: h["date"])
    hp.write_text(json.dumps(hist, separators=(",", ":")))
    return out


if __name__ == "__main__":
    o = main()
    print("delivery", [(r["name"], r["score"], r["cf"]) for r in o["delivery"]["boroughs"][:5]], len(o["delivery"]["boroughs"]))
    print("activity", [(r["name"], r["score"], r["cf"]) for r in o["activity"]["boroughs"][:5]], len(o["activity"]["boroughs"]))
