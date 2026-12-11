"""Terrayne Odds: approval odds for significant London planning applications.

Training data: every application of 10+ net new homes decided since 2022 in the GLA Planning London Datahub (earlier
years hold almost only approvals, so they are used only as context),
labelled approved (approved / granted / commenced / completed / lapsed / appeal allowed) or refused (refused /
appeal dismissed). Withdrawn applications are left out.
Model: L2-regularised logistic regression (standard library only) on borough, size band, tall building (7+ storeys
or 18 m+), application type (full / outline / other), plus optional extras (borough's recent approval rate, earlier
refusal on the site, garden land, homes lost, public ownership, official MHCLG rate) kept only if they help on three
validation years before the test year. Optional Platt recalibration, same rule.
Honest test: the model is trained on decisions up to 12 months ago and tested on the last 12 months, reporting
accuracy (Brier score, AUC) and calibration; then retrained on everything to score pending applications.
Pending = valid in the last 3 years, no decision date, not withdrawn.

Outputs data/live.json (model test results + the 80 largest pending schemes with odds and the main reasons) and
appends to data/live-history.json (weekly odds per scheme), so movement can be shown.
"""
import json, sys, math, datetime as dt, pathlib, urllib.request, time

ROOT = pathlib.Path(__file__).resolve().parent.parent
API = "https://planningdata.london.gov.uk/api-guest/applications/_search"
HEAD = {"Content-Type": "application/json", "X-API-AllowRequest": "be2rmRnt&"}
RES = "application_details.residential_details."
PROP, EXIST = RES + "total_no_proposed_residential_units", RES + "total_no_existing_residential_units"
SKIP_TYPES = ["Removal/Variation of a condition", "Approval of reserved matters", "Non-Material Amendment",
              "Approval of details reserved by a condition (discharge)", "Lawful development: Existing use",
              "Lawful development: Proposed use"]
FIELDS = ["lpa_app_no", "lpa_name", "status", "valid_date", "decision_date", "application_type_full", "site_name",
          "street_name", "postcode", "centroid", "description", PROP, EXIST, "application_details.building_details",
          "uprn", "application_details.garden_land_lost", "application_details.ownership_status"]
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


CONTEXT_FROM = dt.date(2021, 1, 1)
TRAIN_FROM = dt.date(2022, 1, 1)
EXTRA = set()   # optional features, chosen in main() on a validation year (never on the test year)
CANDIDATES = ["rate", "prev_refused", "garden", "homes_lost", "public", "shift",
              "conservation", "listed", "flood", "green_belt", "industrial", "opportunity", "ptal", "committee"]
SITE = {}
APPEALS = {}
COMMITTEE = {}


def _tile(lat, lon, z=13):
    n = 2 ** z
    return int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)


def _in_ring(lon, lat, r):
    c, j = False, len(r) - 1
    for i in range(len(r)):
        xi, yi, xj, yj = r[i][0], r[i][1], r[j][0], r[j][1]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            c = not c
        j = i
    return c


def norm_lpa(n):
    n = str(n or "").replace("&", "and")
    return {"Kingston": "Kingston upon Thames", "Richmond": "Richmond upon Thames"}.get(n, n)


def site_facts(lat, lon):
    """Constraints at a point from data/site (scripts/sitedata.py): designations it falls inside, a listed building
    within 40 m, and the PTAL band. Known before any decision."""
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return {}
    k = "%d_%d" % _tile(lat, lon)
    if k not in SITE:
        p = ROOT / "data" / "site" / f"{k}.json"
        SITE[k] = json.loads(p.read_text()) if p.exists() else {}
    t, out = SITE[k], {}
    for key, polys in (t.get("poly") or {}).items():
        for o in polys:
            if any(_in_ring(lon, lat, rs[0]) and not any(_in_ring(lon, lat, h) for h in rs[1:]) for rs in o["g"]):
                out[key] = o.get("z") or True
                break
    cl = math.cos(math.radians(lat))
    for p in (t.get("pt") or {}).get("lb") or []:
        if ((p[0] - lat) * 111320) ** 2 + ((p[1] - lon) * 111320 * cl) ** 2 < 1600:
            out["lb"] = True
            break
    best, val = 1e9, None
    for p in t.get("ptal") or []:
        d = (p[0] - lat) ** 2 + ((p[1] - lon) * cl) ** 2
        if d < best:
            best, val = d, p[2]
    if val is not None and best < (0.0015 ** 2):
        out["ptal"] = val
    return out


def rate_band(v):
    return "?" if v is None else "under 70%" if v < .7 else "70-85%" if v < .85 else "85-95%" if v < .95 else "95%+"


def feats(r, day):
    # Kept deliberately simple: richer versions (description keywords, borough x era) tested worse on unseen decisions.
    f = ["b:" + (r["lpa"] or "?"), "s:" + r["band"], "t:" + r["type"]] + (["tall"] if r["tall"] else [])
    if USE_OFF:
        o = off_rate(r["lpa"], day)
        f.append("o:" + ("?" if o is None else "under 70%" if o < .7 else "70-85%" if o < .85 else "85-95%" if o < .95 else "95%+"))
    if "rate" in EXTRA:
        f.append("r:" + rate_band(r.get("rate")))
    if "prev_refused" in EXTRA and r.get("prev_refused"):
        f.append("prev_refused")
    if "garden" in EXTRA and r.get("garden"):
        f.append("garden")
    if "homes_lost" in EXTRA and r.get("lost"):
        f.append("homes_lost")
    if "public" in EXTRA and r.get("public"):
        f.append("public")
    sf = r.get("sf") or {}
    if "conservation" in EXTRA and sf.get("ca"):
        f.append("conservation")
    if "listed" in EXTRA and sf.get("lb"):
        f.append("listed")
    if "flood" in EXTRA and sf.get("fz"):
        f.append("flood")
    if "green_belt" in EXTRA and sf.get("gb"):
        f.append("green_belt")
    if "industrial" in EXTRA and sf.get("sil"):
        f.append("industrial")
    if "opportunity" in EXTRA and (sf.get("oa") or sf.get("hz")):
        f.append("opportunity")
    if "ptal" in EXTRA:
        v = str(sf.get("ptal") or "?")
        f.append("p:" + ("?" if v == "?" else "0-2" if v[:1] in "012" else "3-4" if v[:1] in "34" else "5-6"))
    if "committee" in EXTRA and r.get("cm") and (r.get("decision") is None or r["cm"]["date"] <= r["decision"].isoformat()):
        f.append("committee")
    if "appeal_site" in EXTRA and r.get("appeal_before"):
        f.append("appeal_site")
    return f


def add_context(rows, targets):
    """Facts known before each decision, from earlier decisions only (no look-ahead):
    rate = the borough's approval rate for 10+ home schemes over the 2 years before; prev_refused = a refusal on the same
    property (UPRN) or within 40 m in the 5 years before."""
    by_lpa = {}
    for r in sorted(rows, key=lambda r: r["decision"]):
        by_lpa.setdefault(r["lpa"], []).append(r)
    refs = [r for r in rows if r["y"] == 0]
    import bisect
    for t in targets:
        day = t.get("decision") or dt.date.today()
        ap = APPEALS.get(f'{norm_lpa(t["lpa"])}|{t["ref"]}')
        t["cm"] = COMMITTEE.get(f'{norm_lpa(t["lpa"])}|{str(t["ref"] or "").upper().strip()}')
        t["appeal_before"] = bool(ap and ap[1] < day.isoformat())
        hist = by_lpa.get(t["lpa"], [])
        ds = [h["decision"] for h in hist]
        i, j = bisect.bisect_left(ds, day - dt.timedelta(days=730)), bisect.bisect_left(ds, day)
        win = hist[i:j]
        t["rate"] = sum(h["y"] for h in win) / len(win) if len(win) >= 8 else None
        t["prev_refused"] = False
        for h in refs:
            if not (day - dt.timedelta(days=5 * 365) <= h["decision"] < day) or h is t:
                continue
            if t.get("uprn") and h.get("uprn") == t["uprn"]:
                t["prev_refused"] = True; break
            if t.get("lat") and h.get("lat") and abs(float(t["lat"]) - float(h["lat"])) < .0004 and abs(float(t["lon"]) - float(h["lon"])) < .0006:
                t["prev_refused"] = True; break


def row(s):
    h = homes(s)
    if h < 10:
        return None
    c = s.get("centroid") or {}
    return {"ref": s.get("lpa_app_no"), "lpa": s.get("lpa_name"), "status": s.get("status") or "", "homes": h, "band": band(h),
            "tall": tall(s), "type": atype(s), "valid": d(s.get("valid_date")), "decision": d(s.get("decision_date")),
            "site": (s.get("site_name") or s.get("street_name") or "").strip()[:80], "pc": s.get("postcode"),
            "lat": c.get("lat"), "lon": c.get("lon"), "desc": (s.get("description") or "").strip()[:600],
            "uprn": (str(s.get("uprn") or "").strip().lstrip("0") or None),
            "garden": str(get(s, "application_details.garden_land_lost")) == "True",
            "lost": _num(get(s, EXIST)) > 0,
            "public": str(get(s, "application_details.ownership_status") or "") in ("Public", "Mixed"),
            "sf": site_facts(c.get("lat"), c.get("lon"))}


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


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


def _logit(p):
    p = min(1 - 1e-6, max(1e-6, p))
    return math.log(p / (1 - p))


def platt(ps, ys, iters=3000, lr=0.05):
    """Fit p' = sigmoid(A * logit(p) + B) by gradient descent on log loss."""
    A, B = 1.0, 0.0
    xs = [_logit(p) for p in ps]
    n = max(1, len(xs))
    for _ in range(iters):
        ga = gb = 0.0
        for x, t in zip(xs, ys):
            q_ = 1 / (1 + math.exp(-max(-30, min(30, A * x + B))))
            ga += (q_ - t) * x; gb += (q_ - t)
        A -= lr * ga / n; B -= lr * gb / n
    return A, B


def recal(p, A, B):
    return 1 / (1 + math.exp(-max(-30, min(30, A * _logit(p) + B))))


def auc(ps, ys):
    pos = [p for p, t in zip(ps, ys) if t == 1]
    neg = [p for p, t in zip(ps, ys) if t == 0]
    if not pos or not neg:
        return None
    wins = sum((1.0 if a > c else 0.5 if a == c else 0.0) for a in pos for c in neg)
    return round(wins / (len(pos) * len(neg)), 3)


NAMES = {"conservation": "in a conservation area", "listed": "listed building on or next to the site", "flood": "in a flood risk zone",
         "green_belt": "in the green belt", "industrial": "on Strategic Industrial Land", "opportunity": "in an Opportunity Area or Housing Zone",
         "appeal_site": "earlier appeal on this application", "committee": "on a planning committee agenda", "prev_refused": "an earlier refusal on the same site", "garden": "building on garden land", "homes_lost": "existing homes lost",
         "public": "public or mixed land ownership", "tall": "tall building (7+ storeys or 18 m+)", "t:outline": "outline application", "t:full": "full application",
         "s:10-49": "10–49 homes", "s:50-149": "50–149 homes", "s:150-499": "150–499 homes", "s:500+": "500+ homes"}


def reasons(w, xs):
    parts = sorted(((w.get(f, 0.0), f) for f in xs if not f.startswith("e:")), key=lambda t: -abs(t[0]))[:3]
    out = []
    for v, f in parts:
        if abs(v) < 0.05:
            continue
        if f.startswith("be:"):
            continue
        name = NAMES.get(f, (f[2:] + "’s record") if f.startswith("b:") else f[2:] if f[:2] in ("k:", "h:") else ("borough’s official approval rate for major housing, last 2 years: " + f[2:]) if f.startswith("o:") else ("borough’s approval rate for big schemes, last 2 years: " + f[2:]) if f.startswith("r:") else ("public transport access (PTAL " + f[2:] + ")") if f.startswith("p:") else f)
        out.append(("raises" if v > 0 else "lowers") + " the odds: " + name)
    return out


def forward_log(pend, rows, wk):
    """Forward track record: every pending scheme's odds are logged the first time we score it and each week after, and
    never pruned. When a scheme is decided, its outcome is recorded against the last odds published BEFORE the decision.
    Only schemes first scored on or after LOG_START count, so the record is genuinely out-of-sample."""
    p = ROOT / "data" / "live-log.json"
    log = json.loads(p.read_text()) if p.exists() else {}
    for r in pend:
        k = f'{r["lpa"]}|{r["ref"]}'
        e = log.setdefault(k, {"first": [wk, r["odds"]], "homes": r["homes"]})
        e["last"] = [wk, r["odds"]]
    done = {f'{r["lpa"]}|{r["ref"]}': r for r in rows}
    for k, e in log.items():
        if "y" in e or k not in done:
            continue
        r = done[k]
        if e["first"][0] < r["decision"].isoformat():
            e["y"], e["decided"] = r["y"], r["decision"].isoformat()
            e["odds"] = e["last"][1] if e["last"][0] < e["decided"] else e["first"][1]
        else:
            e["y"], e["decided"], e["odds"] = r["y"], r["decision"].isoformat(), None   # decided before we first scored it
    p.write_text(json.dumps(log, separators=(",", ":")))
    res = [e for e in log.values() if e.get("odds") is not None]
    out = {"since": min((e["first"][0] for e in log.values()), default=wk), "logged": len(log), "decided": len(res)}
    if res:
        ps, ys = [e["odds"] for e in res], [e["y"] for e in res]
        base = sum(ys) / len(ys)
        out.update({"brier": round(sum((a - t) ** 2 for a, t in zip(ps, ys)) / len(ys), 4), "approved": round(base, 3),
                    "auc": auc(ps, ys) if 0 < sum(ys) < len(ys) else None,
                    "avg_predicted": round(sum(ps) / len(ps), 3)})
    return out


def main():
    today = dt.date.today()
    cp = ROOT / "data" / "committee.json"
    if cp.exists():
        COMMITTEE.update(json.loads(cp.read_text()).get("items", {}))
    ap = ROOT / "data" / "appeals-refs.json"
    if ap.exists():
        APPEALS.update(json.loads(ap.read_text()))
    decided = []
    for a, b in quarters(CONTEXT_FROM, today):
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
    by_year = {}
    for r in rows:
        g = by_year.setdefault(r["decision"].year, [0, 0]); g[0] += r["y"]; g[1] += 1
    by_year = {y: {"n": v[1], "approved": round(v[0] / v[1], 3)} for y, v in sorted(by_year.items())}
    print("by year:", by_year, file=sys.stderr)
    # The Datahub recorded almost only approvals before 2021 (approval rate 99-100% for 2015-2020), so those years
    # can't teach the model what gets refused. Train from TRAIN_FROM; use 2021 only as context (borough rates, past refusals).
    add_context(rows, rows)
    rows = [r for r in rows if r["decision"] >= TRAIN_FROM]
    cut = today - dt.timedelta(days=365)
    tr = [r for r in rows if r["decision"] < cut]
    te = [r for r in rows if r["decision"] >= cut]
    ys = [r["y"] for r in te]
    global OFF, USE_OFF, EXTRA
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        import official
        OFF = official.ps2_quarterly()
    except Exception as e:  # noqa: BLE001
        print(f"official stats unavailable: {e}", file=sys.stderr)
    brier_of = lambda ps_, ys_: round(sum((p - t) ** 2 for p, t in zip(ps_, ys_)) / len(ys_), 4) if ys_ else 9

    # 1. Choose features on VALIDATION years before the test year (rolling origin, 3 folds), never on the test year.
    #    London's approval rate swings year to year, so a feature must help on average AND in at least 2 of 3 folds.
    folds = []
    for k in (3, 2, 1):
        a_, b_ = cut - dt.timedelta(days=365 * k), cut - dt.timedelta(days=365 * (k - 1))
        ftr = [r for r in tr if r["decision"] < a_]
        fva = [r for r in tr if a_ <= r["decision"] < b_]
        if len(ftr) > 250 and len(fva) > 50:
            folds.append((ftr, fva, a_, b_))

    def fold_fit(ftr, fva):
        w_, b_ = train([feats(r, r["decision"]) for r in ftr], [r["y"] for r in ftr])
        if "shift" in EXTRA:
            b_ = recent_shift(w_, b_, ftr, fva[0]["decision"] if fva else today)
        return [prob(w_, b_, feats(r, r["decision"])) for r in fva]

    folds = [(f[0], sorted(f[1], key=lambda r: r["decision"]), f[2], f[3]) for f in folds]

    def val_scores():
        return [brier_of(fold_fit(f[0], f[1]), [r["y"] for r in f[1]]) for f in folds]

    def set_feat(c, on):
        global USE_OFF
        if c == "official":
            USE_OFF = on
        elif on:
            EXTRA.add(c)
        else:
            EXTRA.discard(c)

    USE_OFF, EXTRA = False, set()
    cur = val_scores()
    base_v = cur[:]
    cands = CANDIDATES + (["official"] if OFF else [])
    chosen = []
    while True:
        pick = None
        for c in cands:
            if c in chosen:
                continue
            set_feat(c, True)
            sc = val_scores()
            set_feat(c, False)
            wins = sum(1 for x, y_ in zip(sc, cur) if x < y_)
            gain = sum(cur) / len(cur) - sum(sc) / len(sc)
            if wins >= 2 and gain > 0.0005 and (pick is None or gain > pick[0]):
                pick = (gain, c, sc)
        if not pick:
            break
        set_feat(pick[1], True); chosen.append(pick[1]); cur = pick[2]
    best_v = cur
    print("features chosen on validation folds:", chosen, base_v, "->", best_v, file=sys.stderr)

    # 2. Recalibration (Platt scaling): learned on each fold's predictions from the earlier folds; kept only if it helps
    #    in at least 2 of the 3 folds out-of-sample.
    fold_ps = [(fold_fit(f[0], f[1]), [r["y"] for r in f[1]]) for f in folds]
    wins_c = 0
    for i in range(1, len(fold_ps)):
        A_, B_ = platt(sum((fold_ps[j][0] for j in range(i)), []), sum((fold_ps[j][1] for j in range(i)), []))
        ps_i, ys_i = fold_ps[i]
        if brier_of([recal(p, A_, B_) for p in ps_i], ys_i) < brier_of(ps_i, ys_i) - 0.0005:
            wins_c += 1
    use_cal = len(fold_ps) >= 3 and wins_c >= 2
    A, B = (platt(sum((f[0] for f in fold_ps), []), sum((f[1] for f in fold_ps), [])) if use_cal else (1.0, 0.0))

    # 3. Test once, on the last 12 months, with everything fixed in advance.
    w, b = train([feats(r, r["decision"]) for r in tr], [r["y"] for r in tr])
    if "shift" in EXTRA:
        b = recent_shift(w, b, tr, cut)
    raw = [prob(w, b, feats(r, r["decision"])) for r in te]
    ps = [recal(p, A, B) for p in raw] if use_cal else raw
    brier = brier_of(ps, ys) if ys else None
    base = sum(r["y"] for r in tr) / len(tr)
    brier0 = round(sum((base - t) ** 2 for t in ys) / len(ys), 4) if ys else None
    cal = []
    for lo, hi in [(0, .7), (.7, .85), (.85, .95), (.95, 1.01)]:
        idx = [i for i, p in enumerate(ps) if lo <= p < hi]
        if idx:
            cal.append({"band": f"{round(lo*100)}–{min(100, round(hi*100))}%", "n": len(idx),
                        "predicted": round(sum(ps[i] for i in idx) / len(idx), 3), "actual": round(sum(ys[i] for i in idx) / len(idx), 3)})
    NAMES_F = {"conservation": "being in a conservation area", "listed": "a listed building on or next to the site",
               "flood": "flood risk zone", "green_belt": "green belt", "industrial": "Strategic Industrial Land",
               "opportunity": "Opportunity Area or Housing Zone", "ptal": "public transport access (PTAL)",
               "appeal_site": "an earlier appeal on the application", "committee": "going to a planning committee (from council agendas)",
               "rate": "the borough’s approval rate over the 2 years before", "prev_refused": "an earlier refusal on the same site",
               "garden": "building on garden land", "homes_lost": "existing homes demolished or lost", "public": "public or mixed land ownership",
               "official": "the borough’s official MHCLG approval rate", "shift": "re-centring on London’s approval rate over the last 12 months"}
    test = {"trained_on": len(tr), "tested_on": len(te), "test_period": f"{cut.isoformat()} to {today.isoformat()}",
            "approval_rate_train": round(base, 3), "approval_rate_test": round(sum(ys) / len(ys), 3) if ys else None,
            "brier": brier, "brier_baseline": brier0, "by_year": by_year, "auc": auc(ps, ys), "calibration": cal,
            "brier_before_recalibration": brier_of(raw, ys) if ys else None, "recalibrated": use_cal,
            "features_used": ["borough", "size band", "application type", "tall building"] + [NAMES_F[f] for f in sorted(EXTRA)] + ([NAMES_F["official"]] if USE_OFF else []),
            "features_tried": [NAMES_F[c] for c in cands], "validation": {"period": f"{folds[0][2].isoformat()} to {cut.isoformat()}" if folds else "", "folds": len(folds), "brier_base": base_v, "brier_chosen": best_v},
            "official_feature": {"tried": bool(OFF), "used": USE_OFF, "brier_without": None, "brier_with": None,
                                 "note": "Borough's MHCLG approval rate for major housing schemes over the 8 quarters before each decision"}}
    # final model on everything; its recalibration learned on the test year it never trained on
    if use_cal:
        A, B = platt(raw, ys)
    w, b = train([feats(r, r["decision"]) for r in rows], [r["y"] for r in rows])
    if "shift" in EXTRA:
        b = recent_shift(w, b, rows, today + dt.timedelta(days=1))
    pend, seen = [], set()
    for s in pending_raw:
        r = row(s)
        if not r or (r["lpa"], r["ref"]) in seen or "withdraw" in r["status"].lower() or label(r) is not None:
            continue
        seen.add((r["lpa"], r["ref"]))
        add_context(rows, [r])
        xs = feats(r, today)
        pend.append({"ref": r["ref"], "lpa": r["lpa"], "site": r["site"], "pc": r["pc"], "homes": r["homes"], "tall": r["tall"],
                     "type": r["type"], "valid": r["valid"] and r["valid"].isoformat(), "desc": r["desc"][:200],
                     "lat": r["lat"], "lon": r["lon"], "odds": round(recal(prob(w, b, xs), A, B) if use_cal else prob(w, b, xs), 3), "why": reasons(w, xs),
                     **({"cm": {"date": r["cm"]["date"], "page": r["cm"].get("page", "")}} if r.get("cm") else {})})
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
    forward = forward_log(pend, rows, wk)
    borough = {}
    for r in rows:
        if r["decision"] >= today - dt.timedelta(days=3 * 365):
            g = borough.setdefault(r["lpa"], [0, 0]); g[0] += r["y"]; g[1] += 1
    out = {"generated": wk, "source": "GLA Planning London Datahub", "pending_total": len(pend),
           "pending_homes": sum(r["homes"] for r in pend), "test": test, "forward": forward,
           "boroughs_3y": {k: {"approval": round(v[0] / v[1], 3), "n": v[1]} for k, v in sorted(borough.items()) if v[1] >= 10},
           "schemes": top,
           "notes": "Odds come from a model of past London decisions on applications of 10+ homes. They don’t know about objections, "
                    "officer recommendations or design changes yet, so treat them as a starting point. Information, not advice."}
    (ROOT / "data" / "live.json").write_text(json.dumps(out, separators=(",", ":")))
    hist_p.write_text(json.dumps(hist, separators=(",", ":")))
    print(json.dumps({"rows": len(rows), "pending": len(pend), "test": test}, indent=1))


if __name__ == "__main__":
    main()
