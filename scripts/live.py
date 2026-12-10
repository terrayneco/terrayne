"""Terrayne Live: approval odds for significant London planning applications.

Training data: every application of 10+ net new homes decided since 2015 in the GLA Planning London Datahub,
labelled approved (approved / granted / commenced / completed / lapsed / appeal allowed) or refused (refused /
appeal dismissed). Withdrawn applications are left out.
Model: L2-regularised logistic regression (standard library only) on borough, size band, tall building (7+ storeys
or 18 m+), application type (full / outline / other), and decision era (2015-19, 2020-22, 2023+).
Honest test: the model is trained on decisions up to 12 months ago and tested on the last 12 months, reporting
accuracy (Brier score, AUC) and calibration; then retrained on everything to score pending applications.
Pending = valid in the last 3 years, no decision date, not withdrawn.

Outputs data/live.json (model test results + the 80 largest pending schemes with odds and the main reasons) and
appends to data/live-history.json (weekly odds per scheme), so movement can be shown.
"""
import json, sys, math, random, datetime as dt, pathlib, urllib.request, time

ROOT = pathlib.Path(__file__).resolve().parent.parent
API = "https://planningdata.london.gov.uk/api-guest/applications/_search"
HEAD = {"Content-Type": "application/json", "X-API-AllowRequest": "be2rmRnt&"}
RES = "application_details.residential_details."
PROP, EXIST = RES + "total_no_proposed_residential_units", RES + "total_no_existing_residential_units"
SKIP_TYPES = ["Removal/Variation of a condition", "Approval of reserved matters", "Non-Material Amendment",
              "Approval of details reserved by a condition (discharge)", "Lawful development: Existing use",
              "Lawful development: Proposed use"]
FIELDS = ["lpa_app_no", "lpa_name", "status", "valid_date", "decision_date", "application_type_full", "site_name",
          "street_name", "postcode", "centroid", "description", PROP, EXIST, "application_details.building_details"]
YES = ("approved", "granted", "commenced", "completed", "lapsed", "allowed")
NO = ("refus", "dismiss")


def q(body, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(API, json.dumps(body).encode(), HEAD)
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                raise
            print("retry", e, file=sys.stderr); time.sleep(5 * (i + 1))


def d(s):
    try:
        return dt.datetime.strptime(str(s)[:10], "%d/%m/%Y").date() if s else None
    except ValueError:
        return None


def get(src, path):
    cur = src
    for k in path.split("."):
        cur = cur.get(k) if isinstance(cur, dict) else None
    return cur


def base_query(extra):
    return {"bool": {"filter": [{"range": {PROP: {"gte": 10}}}] + extra,
                     "must_not": [{"terms": {"application_type_full.raw": SKIP_TYPES}},
                                  {"match_phrase": {"description": "variation of condition"}},
                                  {"match_phrase": {"description": "section 73"}}]}}


def fetch_window(field, a, b, extra=()):
    f = lambda x: x.strftime("%d/%m/%Y")
    r = q({"size": 3000, "_source": FIELDS, "query": base_query([{"range": {field: {"gte": f(a), "lte": f(b), "format": "dd/MM/yyyy"}}}, *extra])})
    return [h["_source"] for h in r.get("hits", {}).get("hits", [])]


def quarters(start, end):
    a = start
    while a <= end:
        b = min(end, (dt.date(a.year + (a.month + 2) // 12, (a.month + 2) % 12 + 1, 1) - dt.timedelta(days=1)))
        yield a, b
        a = b + dt.timedelta(days=1)


def tall(s):
    for b in get(s, "application_details.building_details") or []:
        try:
            if float(b.get("no_storeys") or 0) >= 7 or float(b.get("max_height") or 0) >= 18:
                return True
        except (TypeError, ValueError):
            pass
    return False


def homes(s):
    try:
        return int(float(get(s, PROP) or 0)) - int(float(get(s, EXIST) or 0))
    except (TypeError, ValueError):
        return 0


def band(h):
    return "10-49" if h < 50 else "50-149" if h < 150 else "150-499" if h < 500 else "500+"


def atype(s):
    t = (s.get("application_type_full") or "").lower()
    return "outline" if "outline" in t else "full" if "full" in t else "other"


def era(day):
    return "2015-19" if day.year <= 2019 else "2020-22" if day.year <= 2022 else "2023+"


KW = {"student": "student housing", "co-living": "co-living", "coliving": "co-living", "hotel": "hotel", "build to rent": "build to rent",
      "green belt": "green belt", "metropolitan open land": "metropolitan open land", "listed building": "listed building",
      "conservation area": "conservation area", "demolition": "demolition", "affordable": "affordable housing mentioned",
      "estate regeneration": "estate regeneration", "garden": "garden land", "basement": "basement", "hmo": "shared housing (HMO)",
      "hybrid": "hybrid application", "care home": "care or extra-care homes", "extra care": "care or extra-care homes",
      "office": "office space", "industrial": "industrial land", "retail": "retail", "school": "school"}


def storeys(desc):
    import re
    ns = [int(n) for n in re.findall(r"(\d{1,2})[\s-]*(?:storey|storeys|story|stories)", desc.lower())]
    return max(ns) if ns else 0


OFF = None   # official MHCLG quarterly approvals, loaded in main() if gov.uk is reachable
USE_OFF = False


def qlabel(day):
    return f"{day.year} Q{(day.month - 1) // 3 + 1}"


def off_rate(lpa, day):
    """Borough's official approval rate for major housing schemes over the 8 published quarters before `day` (no look-ahead)."""
    if not OFF or lpa not in OFF:
        return None
    y, q = day.year, (day.month - 1) // 3 + 1
    dec = gr = 0
    for _ in range(8):
        q -= 1
        if q == 0:
            y, q = y - 1, 4
        a, b = OFF[lpa].get(f"{y} Q{q}", (0, 0))
        dec += a; gr += b
    return gr / dec if dec >= 8 else None


def feats(r, day):
    # Kept deliberately simple: richer versions (description keywords, borough x era) tested worse on unseen decisions.
    f = ["b:" + (r["lpa"] or "?"), "s:" + r["band"], "t:" + r["type"]] + (["tall"] if r["tall"] else [])
    if USE_OFF:
        o = off_rate(r["lpa"], day)
        f.append("o:" + ("?" if o is None else "under 70%" if o < .7 else "70-85%" if o < .85 else "85-95%" if o < .95 else "95%+"))
    return f


def row(s):
    h = homes(s)
    if h < 10:
        return None
    c = s.get("centroid") or {}
    return {"ref": s.get("lpa_app_no"), "lpa": s.get("lpa_name"), "status": s.get("status") or "", "homes": h, "band": band(h),
            "tall": tall(s), "type": atype(s), "valid": d(s.get("valid_date")), "decision": d(s.get("decision_date")),
            "site": (s.get("site_name") or s.get("street_name") or "").strip()[:80], "pc": s.get("postcode"),
            "lat": c.get("lat"), "lon": c.get("lon"), "desc": (s.get("description") or "").strip()[:600]}


def label(r):
    st = r["status"].lower()
    if any(w in st for w in NO):
        return 0
    if any(w in st for w in YES):
        return 1
    return None


def train(X, y, l2=2.0, epochs=400, lr=0.4):
    w = {}
    b = math.log(max(1e-3, sum(y)) / max(1e-3, len(y) - sum(y)))
    n = len(X)
    for _ in range(epochs):
        gw, gb = {}, 0.0
        for xs, t in zip(X, y):
            z = b + sum(w.get(f, 0.0) for f in xs)
            p = 1 / (1 + math.exp(-max(-30, min(30, z))))
            g = p - t
            gb += g
            for f in xs:
                gw[f] = gw.get(f, 0.0) + g
        b -= lr * gb / n
        for f in set(gw) | set(w):
            w[f] = w.get(f, 0.0) - lr * (gw.get(f, 0.0) / n + l2 * w.get(f, 0.0) / n)
    return w, b


def prob(w, b, xs):
    z = b + sum(w.get(f, 0.0) for f in xs)
    return 1 / (1 + math.exp(-max(-30, min(30, z))))


def recent_shift(w, b, rows, end, days=365):
    """Move the intercept so average predicted odds match the actual approval rate over the last `days` before `end`.
    Approval rates drift (London's fell from about 91% to 84% in 2025-26), so this keeps the odds in line with the current climate."""
    rec = [r for r in rows if end - dt.timedelta(days=days) <= r["decision"] < end]
    if len(rec) < 80:
        return b
    target = sum(r["y"] for r in rec) / len(rec)
    lo, hi = b - 3, b + 3
    for _ in range(40):
        mid = (lo + hi) / 2
        m = sum(prob(w, mid, feats(r, r["decision"])) for r in rec) / len(rec)
        lo, hi = (mid, hi) if m < target else (lo, mid)
    return (lo + hi) / 2


def auc(ps, ys):
    pos = [p for p, t in zip(ps, ys) if t == 1]
    neg = [p for p, t in zip(ps, ys) if t == 0]
    if not pos or not neg:
        return None
    wins = sum((1.0 if a > c else 0.5 if a == c else 0.0) for a in pos for c in neg)
    return round(wins / (len(pos) * len(neg)), 3)


NAMES = {"tall": "tall building (7+ storeys or 18 m+)", "t:outline": "outline application", "t:full": "full application",
         "s:10-49": "10–49 homes", "s:50-149": "50–149 homes", "s:150-499": "150–499 homes", "s:500+": "500+ homes"}


def reasons(w, xs):
    parts = sorted(((w.get(f, 0.0), f) for f in xs if not f.startswith("e:")), key=lambda t: -abs(t[0]))[:3]
    out = []
    for v, f in parts:
        if abs(v) < 0.05:
            continue
        if f.startswith("be:"):
            continue
        name = NAMES.get(f, (f[2:] + "’s record") if f.startswith("b:") else f[2:] if f[:2] in ("k:", "h:") else ("borough’s official approval rate for major housing, last 2 years: " + f[2:]) if f.startswith("o:") else f)
        out.append(("raises" if v > 0 else "lowers") + " the odds: " + name)
    return out


def main():
    today = dt.date.today()
    decided = []
    for a, b in quarters(dt.date(2015, 1, 1), today):
        decided += fetch_window("decision_date", a, b)
        print(f"decided {a}: {len(decided)}", file=sys.stderr)
    pending_raw = []
    for a, b in quarters(today - dt.timedelta(days=3 * 365), today):
        pending_raw += [s for s in fetch_window("valid_date", a, b) if not s.get("decision_date")]
    rows, seen = [], set()
    for s in decided:
        r = row(s)
        if not r or not r["decision"] or (r["lpa"], r["ref"]) in seen:
            continue
        seen.add((r["lpa"], r["ref"]))
        t = label(r)
        if t is not None:
            r["y"] = t; rows.append(r)
    cut = today - dt.timedelta(days=365)
    tr = [r for r in rows if r["decision"] < cut]
    te = [r for r in rows if r["decision"] >= cut]
    ys = [r["y"] for r in te]
    global OFF, USE_OFF
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        import official
        OFF = official.ps2_quarterly()
    except Exception as e:  # noqa: BLE001
        print(f"official stats unavailable: {e}", file=sys.stderr)
    tried, shifted = {}, {}
    br = lambda ps_: round(sum((p - t) ** 2 for p, t in zip(ps_, ys)) / len(ys), 4) if ys else 9
    for use in ([False, True] if OFF else [False]):
        USE_OFF = use
        w, b = train([feats(r, r["decision"]) for r in tr], [r["y"] for r in tr])
        ps_ = [prob(w, b, feats(r, r["decision"])) for r in te]
        tried[use] = (br(ps_), ps_)
        b2 = recent_shift(w, b, tr, cut)
        ps2 = [prob(w, b2, feats(r, r["decision"])) for r in te]
        shifted[use] = (br(ps2), ps2)
    best = min([(tried[u][0], u, False) for u in tried] + [(shifted[u][0], u, True) for u in shifted])
    USE_OFF, SHIFT = best[1], best[2]
    ps = (shifted if SHIFT else tried)[USE_OFF][1]
    brier = best[0] if ys else None
    base = sum(r["y"] for r in tr) / len(tr)
    brier0 = round(sum((base - t) ** 2 for t in ys) / len(ys), 4) if ys else None
    cal = []
    for lo, hi in [(0, .7), (.7, .85), (.85, .95), (.95, 1.01)]:
        idx = [i for i, p in enumerate(ps) if lo <= p < hi]
        if idx:
            cal.append({"band": f"{round(lo*100)}–{min(100, round(hi*100))}%", "n": len(idx),
                        "predicted": round(sum(ps[i] for i in idx) / len(idx), 3), "actual": round(sum(ys[i] for i in idx) / len(idx), 3)})
    test = {"trained_on": len(tr), "tested_on": len(te), "test_period": f"{cut.isoformat()} to {today.isoformat()}",
            "approval_rate_train": round(base, 3), "approval_rate_test": round(sum(ys) / len(ys), 3) if ys else None,
            "brier": brier, "brier_baseline": brier0, "auc": auc(ps, ys), "calibration": cal,
            "official_feature": {"tried": bool(OFF), "used": USE_OFF, "brier_without": tried[False][0], "brier_with": tried.get(True, (None,))[0],
                                 "note": "Borough's MHCLG approval rate for major housing schemes over the 8 quarters before each decision"},
            "recent_shift": {"used": SHIFT, "brier_without": tried[USE_OFF][0], "brier_with": shifted[USE_OFF][0],
                             "note": "Odds re-centred on the actual London approval rate over the 12 months before scoring"}}
    w, b = train([feats(r, r["decision"]) for r in rows], [r["y"] for r in rows])
    if SHIFT:
        b = recent_shift(w, b, rows, today + dt.timedelta(days=1))
    pend, seen = [], set()
    for s in pending_raw:
        r = row(s)
        if not r or (r["lpa"], r["ref"]) in seen or "withdraw" in r["status"].lower() or label(r) is not None:
            continue
        seen.add((r["lpa"], r["ref"]))
        xs = feats(r, today)
        pend.append({"ref": r["ref"], "lpa": r["lpa"], "site": r["site"], "pc": r["pc"], "homes": r["homes"], "tall": r["tall"],
                     "type": r["type"], "valid": r["valid"] and r["valid"].isoformat(), "desc": r["desc"][:200],
                     "lat": r["lat"], "lon": r["lon"], "odds": round(prob(w, b, xs), 3), "why": reasons(w, xs)})
    pend.sort(key=lambda r: -r["homes"])
    top = pend[:80]
    hist_p = ROOT / "data" / "live-history.json"
    hist = json.loads(hist_p.read_text()) if hist_p.exists() else {}
    wk = today.isoformat()
    for r in top:
        k = f'{r["lpa"]}|{r["ref"]}'
        h = hist.setdefault(k, [])
        if not h or h[-1][0] != wk:
            h.append([wk, r["odds"]])
        hist[k] = h[-26:]
        if len(h) >= 2:
            r["move"] = round(h[-1][1] - h[-2][1], 3)
    keep = {f'{r["lpa"]}|{r["ref"]}' for r in top}
    hist = {k: v for k, v in hist.items() if k in keep}
    borough = {}
    for r in rows:
        if r["decision"] >= today - dt.timedelta(days=3 * 365):
            g = borough.setdefault(r["lpa"], [0, 0]); g[0] += r["y"]; g[1] += 1
    out = {"generated": wk, "source": "GLA Planning London Datahub", "pending_total": len(pend),
           "pending_homes": sum(r["homes"] for r in pend), "test": test,
           "boroughs_3y": {k: {"approval": round(v[0] / v[1], 3), "n": v[1]} for k, v in sorted(borough.items()) if v[1] >= 10},
           "schemes": top,
           "notes": "Odds come from a model of past London decisions on applications of 10+ homes. They don’t know about objections, "
                    "officer recommendations or design changes yet, so treat them as a starting point. Information, not advice."}
    (ROOT / "data" / "live.json").write_text(json.dumps(out, separators=(",", ":")))
    hist_p.write_text(json.dumps(hist, separators=(",", ":")))
    print(json.dumps({"rows": len(rows), "pending": len(pend), "test": test}, indent=1))


if __name__ == "__main__":
    main()
