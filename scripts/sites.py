"""Terrayne site engine: one record of every London permission of 10+ homes, behind three products.

  python3 scripts/sites.py [--dry-run]

Source: GLA Planning London Datahub (the London Development Database fields every borough fills in): status, decision
date, the permission's recorded lapse (expiry) date, recorded starts and completions (for the scheme and for each home),
the developer's intended start and finish (phasing), unit tenures (market sale, market rent, affordable), ownership
status (private / public / mixed), and applications made since on the same spot.

Outputs
  Stalled Sites   every approved scheme of 10+ homes with no recorded start, not superseded, whose permission
                  has not lapsed more than 12 months ago, with its expiry, the activity on site since approval
                  (conditions discharged, amendments, reserved matters, a lawful-start certificate, a fresh
                  application) and a plain-English read.
                    data/stalled.json                 public: counts by borough and stage, plus the free top 10
                    private-data/sites/stalled.json   the full list (Pro and Team, via the `sites` Edge Function)
  Exit (beta)     where London's for-sale homes are forecast to finish, by quarter, against how many new homes
                  each area actually sells (HM Land Registry).
                    data/exit.json                    public: ~1 km grid of forecast for-sale completions by quarter
                                                      (aggregates only), postcode-sector new-build sales and the
                                                      published test (data/exit-test.json, scripts/exit_test.py)
                    private-data/sites/pipeline.json  scheme-level forecast (named competing schemes for paid users)
  Early Warning   scripts/early_warning.py matches saved places to these records every day.
                    private-data/sites/schemes.json   every record (approved since 2013), for matching

Honesty rules, shown on every page: "no start recorded" never means "not started" (a lawful start can be small, and
boroughs record starts late); expiry is the borough's recorded lapse date where it has one, otherwise 3 years from
the decision, and the decision notice is the legal word; owners are not in this data.
Standard library only. Run in GitHub Actions (the Datahub host isn't reachable from every network).
"""
import json, sys, os, re, math, time, pathlib, statistics, datetime as dt, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
API = "https://planningdata.london.gov.uk/api-guest/applications/_search"
HEAD = {"Content-Type": "application/json", "X-API-AllowRequest": "be2rmRnt&"}
RES = "application_details.residential_details."
PROP, EXIST = RES + "total_no_proposed_residential_units", RES + "total_no_existing_residential_units"
UNITS = RES + "residential_units"
SKIP_TYPES = ["Removal/Variation of a condition", "Approval of reserved matters", "Non-Material Amendment", "S73 Minor Material Amendment",
              "Approval of details reserved by a condition (discharge)", "Lawful development: Existing use", "Lawful development: Proposed use"]
FIELDS = ["lpa_app_no", "lpa_name", "status", "valid_date", "decision_date", "actual_commencement_date", "actual_completion_date",
          "lapsed_date", "application_type_full", "site_name", "street_name", "postcode", "centroid", "description",
          PROP, EXIST, RES + "affordable_percentage", RES + "total_no_proposed_residential_affordable_units",
          UNITS + ".tenure", UNITS + ".change_type", UNITS + ".actual_commencement_date", UNITS + ".actual_completion_date",
          UNITS + ".superseded_by_lpa_app_no", "application_details.phasing_details", "application_details.ownership_status",
          "application_details.s106_agreement", "application_details.commencement_notice_received",
          "application_details.building_details", "decision_conditions"]
DEAD = re.compile(r"refus|withdrawn|dismiss|not required|closed|invalid|under consideration|received|in progress|pending|unknown", re.I)
SALE = {"market for sale", "discount market sale"}
RENT = {"market for rent"}
PRIV = ROOT / ".cache" / "private"


def q(body, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(API, json.dumps(body).encode(), HEAD), timeout=180) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                raise
            print("retry", type(e).__name__, e, file=sys.stderr); time.sleep(5 * (i + 1))


def d(s):
    if not s:
        return None
    s = str(s).strip()
    for f in ("%d/%m/%Y", "%Y-%m-%d", "%m/%Y"):
        try:
            return dt.datetime.strptime(s[:10] if f != "%m/%Y" else s[:7], f).date()
        except ValueError:
            pass
    return None


def get(src, path):
    cur = src
    for k in path.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(k)
    return cur


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def km(a, b, c, e):
    r = math.pi / 180
    x, y = (e - b) * r * math.cos((a + c) / 2 * r), (c - a) * r
    return math.hypot(x, y) * 6371


def band(n):
    return "10-49" if n < 50 else "50-149" if n < 150 else "150-499" if n < 500 else "500+"


def kind(t):
    t = (t or "").lower()
    if "prior approval" in t:
        return "Prior approval (office-to-home)" if "office" in t else "Prior approval"
    if "outline" in t:
        return "Outline"
    if "full" in t:
        return "Full"
    return t[:40].capitalize() or "Full"


# ---------- fetch ----------
def months(a, b):
    y, m = a.year, a.month
    while (y, m) <= (b.year, b.month):
        s = dt.date(y, m, 1)
        y2, m2 = (y + 1, 1) if m == 12 else (y, m + 1)
        yield s, dt.date(y2, m2, 1) - dt.timedelta(days=1)
        y, m = y2, m2


def fetch(since):
    f = lambda x: x.strftime("%d/%m/%Y")  # noqa: E731
    rows = []
    for a, b in months(since, dt.date.today()):
        body = {"size": 2000, "_source": FIELDS, "query": {"bool": {
            "filter": [{"range": {"decision_date": {"gte": f(a), "lte": f(b), "format": "dd/MM/yyyy"}}}, {"range": {PROP: {"gte": 10}}}],
            "must_not": [{"terms": {"application_type_full.raw": SKIP_TYPES}}, {"match_phrase": {"description": "variation of condition"}},
                         {"match_phrase": {"description": "section 73"}}]}}}
        r = q(body)
        hits = r.get("hits", {}).get("hits", [])
        rows += [h["_source"] for h in hits]
        print(f"{a:%Y-%m}: {len(hits)}", file=sys.stderr)
    return rows


def record(s, today):
    """One clean record per permission, or None if it isn't an approval of 10+ net new homes."""
    try:
        homes = int(num(get(s, PROP)) or 0) - int(num(get(s, EXIST)) or 0)
    except (TypeError, ValueError):
        return None
    status = (s.get("status") or "").strip()
    if homes < 10 or (DEAD.search(status) and not re.search(r"appeal allowed|allowed", status, re.I)):
        return None
    dec = d(s.get("decision_date"))
    if not dec or dec > today:
        return None
    units = get(s, UNITS) or []
    gain = [u for u in units if isinstance(u, dict) and (u.get("change_type") or "Gain") == "Gain"]
    ten = [(u.get("tenure") or "").strip().lower() for u in gain]
    sale, rent = sum(t in SALE for t in ten), sum(t in RENT for t in ten)
    known = sum(1 for t in ten if t)
    ustart = [x for x in (d(u.get("actual_commencement_date")) for u in gain) if x]
    udone = [x for x in (d(u.get("actual_completion_date")) for u in gain) if x]
    sup = next((u.get("superseded_by_lpa_app_no") for u in gain if u.get("superseded_by_lpa_app_no")), None)
    st, co = d(s.get("actual_commencement_date")), d(s.get("actual_completion_date"))
    start = min([x for x in [st] + ustart if x and x >= dec - dt.timedelta(days=30)], default=None)
    complete = co if (co and (not gain or len(udone) >= 0.9 * len(gain))) else (max(udone) if gain and len(udone) >= 0.9 * len(gain) else None)
    ph = get(s, "application_details.phasing_details") or []
    ist = [x for x in (d(p.get("intended_commencement_date")) for p in ph if isinstance(p, dict)) if x]
    ifi = [x for x in (d(p.get("intended_completion_date")) for p in ph if isinstance(p, dict)) if x]
    lap = d(s.get("lapsed_date"))
    exp_src = "recorded" if lap and dec < lap < dec + dt.timedelta(days=11 * 365) else "estimated"
    expiry = lap if exp_src == "recorded" else dt.date(dec.year + 3, dec.month, min(dec.day, 28))
    storeys = 0
    for bd in get(s, "application_details.building_details") or []:
        try:
            storeys = max(storeys, int(float(bd.get("no_storeys") or 0)))
            if float(bd.get("max_height") or 0) >= 18:
                storeys = max(storeys, 7)
        except (TypeError, ValueError, AttributeError):
            pass
    c = s.get("centroid") or {}
    lat, lon = num(c.get("lat")), num(c.get("lon"))
    if lat is None or not (51.25 < lat < 51.72 and -0.55 < (lon or 0) < 0.35):
        lat = lon = None
    aff = num(get(s, RES + "affordable_percentage"))
    cond = conditions(s.get("decision_conditions"))
    return {
        "ref": s.get("lpa_app_no"), "lpa": s.get("lpa_name"), "site": re.sub(r"\s*[\r\n]+\s*", ", ", (s.get("site_name") or s.get("street_name") or "").strip())[:120],
        "postcode": (s.get("postcode") or "").strip().upper()[:9], "lat": lat, "lon": lon, "homes": homes, "band": band(homes),
        "type": kind(s.get("application_type_full")), "status": status, "decision": dec.isoformat(),
        "valid": (d(s.get("valid_date")) or dec).isoformat(), "expiry": expiry.isoformat(), "expiry_src": exp_src,
        "start": start and start.isoformat(), "complete": complete and complete.isoformat(),
        "started_units": len(ustart), "done_units": len(udone), "units": len(gain),
        "sale": sale, "rent": rent, "tenure_known": known, "affordable_pct": round(aff, 1) if aff is not None else None,
        "intended_start": min(ist).isoformat() if ist else None, "intended_finish": max(ifi).isoformat() if ifi else None,
        "superseded": bool(sup) or status.lower() == "superseded", "superseded_by": sup,
        "ownership": get(s, "application_details.ownership_status"), "s106": get(s, "application_details.s106_agreement"),
        "notice": get(s, "application_details.commencement_notice_received"), "storeys": storeys or None, "tall": storeys >= 7,
        "lapsed": status.lower() == "lapsed", "desc": re.sub(r"\s+", " ", s.get("description") or "")[:420],
        "conditions": cond,
    }


# ---------- Readiness: the paperwork between permission and a start ----------
PRE = re.compile(r"prior to (the )?(commencement|start|implementation)|before (any )?(development|works?|demolition)( \w+)? (commences?|begins?|starts?|takes? place)|no (development|works?|demolition)( \w+){0,6} shall (take place|commence|begin|be (carried out|undertaken))( \w+){0,4} until", re.I)
YEARS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ten": 10}


def conditions(raw):
    """The permission's own conditions, where the borough has recorded their text (about a quarter of schemes):
    how many there are, how many must be met before work starts, and the time limit as written."""
    if not raw:
        return None
    items = raw if isinstance(raw, list) else [raw]
    out = []
    for it in items:
        t = str(it or "")
        parts = re.split(r"(?=Condition\s*:?\s*\d+\s*[-–:])", t) if re.search(r"Condition\s*:?\s*\d+\s*[-–:]", t) else [t]
        out += [p.strip() for p in parts if len(p.strip()) > 25 and not re.match(r"^\s*(reason|informative)", p.strip(), re.I)]
    if not out:
        return None
    text = " ".join(out)
    m = re.search(r"(begun|commenced|started)[^.]{0,80}?(expiration|end|expiry) of (\w+) years?", text, re.I) or re.search(r"within (\w+) years? (of|from) the date", text, re.I)
    yrs = None
    if m:
        w = m.group(3) if m.re.groups >= 3 and m.lastindex >= 3 else m.group(1)
        yrs = YEARS.get(w.lower()) or (int(w) if w.isdigit() else None)
    return {"n": len(out), "pre": sum(1 for c in out if PRE.search(c)), "years": yrs, "partial": len(out) < 4}


LINKED_TYPES = {"Approval of details reserved by a condition (discharge)": "discharge", "Approval of reserved matters": "reserved",
                "Non-Material Amendment": "amend", "S73 Minor Material Amendment": "amend", "Removal/Variation of a condition": "amend"}
CNUM = re.compile(r"conditions?\s*((?:(?:[A-Z]{1,3}\s?)?\d{1,3}[a-z]?(?:\s*\([a-z0-9]+\))?(?:\s*(?:,|and|&|to|-)\s*)?)+)", re.I)


def linked(r):
    """Applications that name this permission in their description: condition discharges, reserved matters and amendments."""
    ref = r.get("ref") or ""
    if len(ref) < 4:
        return None
    body = {"size": 100, "_source": ["lpa_app_no", "application_type_full", "description", "valid_date", "decision_date", "status"],
            "query": {"bool": {"filter": [{"match_phrase": {"description": ref}}, {"match_phrase": {"lpa_name": r["lpa"]}}]}},
            "sort": [{"valid_date": {"order": "desc"}}]}
    try:
        hits = q(body, tries=2).get("hits", {}).get("hits", [])
    except Exception:  # noqa: BLE001
        return None
    out = []
    for h in hits:
        x = h["_source"]
        if x.get("lpa_app_no") == ref:
            continue
        t = (x.get("application_type_full") or "").strip()
        desc = re.sub(r"\s+", " ", x.get("description") or "")
        k = LINKED_TYPES.get(t) or ("discharge" if re.search(r"discharge|pursuant to condition|details (reserved|pursuant)|submission of details", desc, re.I) else
                                    "amend" if re.search(r"non[- ]material amendment|section 73|variation of condition|minor material", desc, re.I) else None)
        if not k:
            continue
        st = (x.get("status") or "").lower()
        state = "approved" if re.search(r"approv|grant|allow|discharg|complete", st) else "refused" if re.search(r"refus|dismiss", st) else \
                "withdrawn" if "withdraw" in st else "pending"
        nums = set()
        if k == "discharge":
            for m in CNUM.finditer(desc):
                nums |= set(re.findall(r"(?:[A-Z]{1,3}\s?)?\d{1,3}[a-z]?", m.group(1)))
        v = d(x.get("valid_date"))
        out.append({"k": k, "ref": x.get("lpa_app_no"), "date": v and v.isoformat(), "state": state, "conds": sorted(nums)[:20], "text": desc[:200]})
    return out


def readiness(r, links):
    """A plain read of how far a permission is from a lawful start, from its linked applications and its conditions."""
    links = links or []
    dis = [x for x in links if x["k"] == "discharge"]
    ok = [x for x in dis if x["state"] == "approved"]
    cited = set(c for x in dis for c in x["conds"])
    cited_ok = set(c for x in ok for c in x["conds"])
    cond = r.get("conditions") or {}
    pre = cond.get("pre") if cond and not cond.get("partial") else None
    if r.get("start") or r.get("complete"):
        stage, label = "started", "Started: a start is recorded"
    elif not dis:
        stage, label = "none", "No conditions discharged yet"
    elif pre and len(cited_ok) >= pre:
        stage, label = "ready", "Pre-start conditions look cleared"
    elif ok:
        stage, label = "progress", "Clearing conditions"
    else:
        stage, label = "submitted", "Condition details submitted, none approved yet"
    last = max((x["date"] for x in links if x["date"]), default=None)
    return {"stage": stage, "label": label, "discharges": len(dis), "approved": len(ok), "refused": sum(1 for x in dis if x["state"] == "refused"),
            "pending": sum(1 for x in dis if x["state"] == "pending"), "cited": len(cited), "cited_ok": len(cited_ok), "pre": pre,
            "conditions": cond.get("n") if cond else None, "time_limit": cond.get("years") if cond else None,
            "reserved": sum(1 for x in links if x["k"] == "reserved"), "amend": sum(1 for x in links if x["k"] == "amend"),
            "s106": r.get("s106"), "gateway2": bool(r.get("tall")), "last": last, "items": links[:15]}


def rsum(rd):
    return {k: rd[k] for k in ("stage", "label", "discharges", "approved", "refused", "pending", "cited", "cited_ok", "pre", "conditions",
                               "time_limit", "reserved", "amend", "s106", "gateway2", "last")} if rd else None


# ---------- Supply Outlook: London's new homes, forecast by quarter ----------
def _district(pc):
    pc = (pc or "").upper().strip()
    m = re.match(r"^([A-Z]{1,2}\d[A-Z\d]?)\s*\d[A-Z]{2}$", pc)
    return m.group(1) if m else None


def backtest_supply(recs, stage, rate, today):
    """Learn a calibration factor on an older three-year window (records now mature), then test it on the most recent
    mature window: forecasts made as at each window's start, from the records before it, against completions since
    recorded for the same schemes. Recorded completions run late, so both are floors; the factor absorbs that too."""
    def window(C, end):
        pred, act, pb, ab, n = 0.0, 0, {}, {}, 0
        for r in recs:
            if r["decision"] >= C.isoformat() or (r["complete"] and r["complete"] < C.isoformat()):
                continue
            r2 = dict(r, start=r["start"] if (r["start"] and r["start"] < C.isoformat()) else None, superseded=False, lapsed=False)
            fc = forecast(r2, stage, rate, C)
            if not fc or fc["overdue"]:
                continue
            n += 1
            w = 1 if fc["state"] == "started" else fc["w"]
            if C.isoformat() <= fc["exp"] < end.isoformat():
                pred += r["homes"] * w; pb[r["lpa"]] = pb.get(r["lpa"], 0) + r["homes"] * w
            if r["complete"] and C.isoformat() <= r["complete"] < end.isoformat():
                act += r["homes"]; ab[r["lpa"]] = ab.get(r["lpa"], 0) + r["homes"]
        return pred, act, pb, ab, n
    def bfac(pb, ab, f, m=1500):
        """Each borough's own delivery factor, pulled towards London's where its record is thin (m homes of prior)."""
        return {b: (ab.get(b, 0) + m * f) / (pb[b] + m) for b in pb}

    def berr(pb, ab, fac):
        e = sorted(abs(pb.get(b, 0) * fac(b) - ab[b]) / ab[b] for b in ab if ab[b] >= 300)
        return e[len(e) // 2] if e else None
    # Energy certificates for new homes (MHCLG/EPC table NB1, data/official.json epc_history) are recorded within weeks,
    # so a borough's recent certified homes say how much it has really been finishing. Borough figures blend the
    # pipeline's share of London's total with each borough's share of recent certificates; London's total stays the
    # pipeline's (it tested within about 1%). The blend weight is chosen on an earlier window, then tested.
    try:
        _eh = json.loads((ROOT / "data" / "official.json").read_text()).get("epc_history") or {}
    except Exception:  # noqa: BLE001
        _eh = {}
    EQ = [dt.date(int(q[:4]), 3 * int(q[-1]) - 2, 1) for q in _eh.get("quarters", [])]

    def epc(b, a, e):
        v = (_eh.get("boroughs") or {}).get(b)
        return sum(n for d, n in zip(EQ, v) if a <= d < e) if v else None

    def blend(pb, C, w, prev=None):
        """Borough factors that keep London's pipeline total but share it out by w x pipeline + (1-w) x certificates.
        With prev (recorded completions in 10+ schemes over the previous three years), each borough's certificates are
        scaled by how many of its certified homes came from such schemes then, pulled towards London's ratio."""
        if w >= 1 or not EQ:
            return {}
        three = dt.timedelta(days=round(3 * 365.25))
        E = {b: epc(b, C - three, C) for b in pb}
        if prev is not None:
            R = sum(prev.get(b, 0) for b in E if E[b]) / max(1, sum(v for v in E.values() if v))
            E = {b: (v * (prev.get(b, 0) + 2000 * R) / (v + 2000) if v else v) for b, v in E.items()}
        have = [b for b in pb if E[b] and pb[b] > 0]
        tp, te = sum(pb[b] for b in have), sum(E[b] for b in have)
        if not tp or not te:
            return {}
        return {b: (w * pb[b] / tp + (1 - w) * E[b] / te) * tp / pb[b] for b in have}

    WS = (1.0, 0.75, 0.5, 0.25, 0.0, "0.5a", "0.0a")  # "a": certificates scaled by the borough's share from 10+ schemes

    def wv(w):
        return float(str(w).rstrip("a"))
    try:
        y = lambda k: today - dt.timedelta(days=round(k * 365.25))  # noqa: E731
        # choose the method on an earlier pair of windows, before looking at the test window
        p0, a0, pb0, ab0, _ = window(y(10), y(7))
        p1, a1, pb1, ab1, _ = window(y(7), y(4))
        f0 = (a0 / p0) if p0 else 1.0
        val = {}
        for w in WS:
            m = blend(pb1, y(7), wv(w), ab0 if str(w).endswith("a") else None)
            val[w] = berr(pb1, ab1, lambda b: f0 * m.get(b, 1.0))
        okw = [w for w in WS if val[w] is not None]
        w_best = min(okw, key=lambda w: val[w]) if okw else 1.0  # ties keep the earlier, simpler option
        print(f"supply borough check (learn {y(10)}..{y(7)}, check {y(7)}..{y(4)}): " +
              ", ".join(f"pipeline weight {w}: {val[w]}" for w in WS), file=sys.stderr)
        pA, aA, pbA, abA, nA = p1, a1, pb1, ab1, len(recs)
        f = (aA / pA) if pA else 1.0
        pB, aB, pbB, abB, nB = window(y(4), y(1))
        tests = {}
        for w in WS:
            m = blend(pbB, y(4), wv(w), ab1 if str(w).endswith("a") else None)
            tests[w] = berr(pbB, abB, lambda b: f * m.get(b, 1.0))
        mB = blend(pbB, y(4), wv(w_best), ab1 if str(w_best).endswith("a") else None)
        fb = (lambda b: f * mB.get(b, 1.0))
        predB = sum(v * fb(b) for b, v in pbB.items())
        errs = sorted(abs(pbB.get(b, 0) * fb(b) - abB[b]) / abB[b] for b in abB if abB[b] >= 300)
        raw = sorted(abs(pbB.get(b, 0) - abB[b]) / abB[b] for b in abB if abB[b] >= 300)
        print(f"supply borough test ({y(4)}..{y(1)}): " + ", ".join(f"pipeline weight {w}: {tests[w]}" for w in WS) +
              f"; chosen {w_best}", file=sys.stderr)
        # the live forecast uses the same weight, with certificates from the last three years
        pF, _, pbF, _, _ = window(today, today + dt.timedelta(days=round(3 * 365.25)))
        mF = blend(pbF, today, wv(w_best), abB if str(w_best).endswith("a") else None)
        bf = {b: f * v for b, v in mF.items()}
        return ({"learn": {"from": y(7).isoformat(), "to": y(4).isoformat(), "forecast": round(pA), "recorded": aA, "schemes": nA},
                 "test": {"from": y(4).isoformat(), "to": y(1).isoformat(), "schemes": nB, "forecast_raw": round(pB), "forecast": round(predB), "recorded": aB,
                          "london_error_pct": round((predB - aB) / aB * 100, 1) if aB else None,
                          "london_error_raw_pct": round((pB - aB) / aB * 100, 1) if aB else None,
                          "borough_median_error_pct": round(errs[len(errs) // 2] * 100, 1) if errs else None,
                          "borough_median_error_pipeline_only_pct": round(tests[1.0] * 100, 1) if tests.get(1.0) is not None else None,
                          "borough_median_error_raw_pct": round(raw[len(raw) // 2] * 100, 1) if raw else None, "boroughs_tested": len(errs)},
                 "factor": round(f, 3), "method": "london" if w_best == 1.0 else "certificates",
                 "pipeline_weight": wv(w_best), "certificates_scaled": str(w_best).endswith("a"),
                 "weights_checked": {str(w): (round(val[w] * 100, 1) if val[w] is not None else None) for w in WS},
                 "weights_tested": {str(w): (round(tests[w] * 100, 1) if tests[w] is not None else None) for w in WS},
                 "borough_factors": {b: round(v, 3) for b, v in bf.items()},
                 "note": "London's total comes from the pipeline, calibrated on the older window and tested on the newer one it never saw. "
                         "Borough figures share that total out using each borough's recent energy certificates for new homes, with the mix "
                         "chosen on an earlier window. Boroughs record completions late, so recorded figures are floors; read the error as indicative."}, (bf, f))
    except Exception as e:  # noqa: BLE001
        print("supply test skipped:", e, file=sys.stderr)
        return None, ({}, 1.0)


def supply_outlook(pipe, recs, stage, rate, today, qs):
    """Forecast completions by quarter for London, each borough (public) and each postcode district (private):
    for sale, build-to-rent and affordable, split into schemes already under construction (counted in full) and
    approved schemes not yet started (counted at the borough's 3-year start rate). Plus a back-test: forecast from four
    years ago, using only what was recorded before then, against what boroughs have since recorded as completed."""
    def blank():
        return [[0, 0, 0, 0, 0, 0] for _ in qs]
    lon, bor, dis = blank(), {}, {}
    overdue = sum(p["sale"] + p["rent"] + p["aff"] for p in pipe if p.get("overdue"))
    test, (bf, f0) = backtest_supply(recs, stage, rate, today)
    for p in pipe:
        if p.get("overdue"):
            continue   # past its expected finish with no completion recorded: most of these are built but not yet recorded
        k = qkey(p["exp"])
        if k not in qs:
            continue
        i, w = qs.index(k), (1 if p["state"] == "started" else p["w"])
        f = bf.get(p["lpa"], f0)
        off = 0 if p["state"] == "started" else 1
        for arr in (lon, bor.setdefault(p["lpa"], blank()), dis.setdefault(_district(p["postcode"]) or "?", blank())):
            arr[i][0 + off] += p["sale"] * w * f; arr[i][2 + off] += p["rent"] * w * f; arr[i][4 + off] += p["aff"] * w * f
    rnd = lambda a: [[round(x) for x in q] for q in a]  # noqa: E731
    public = {"generated": today.isoformat(), "quarters": qs, "fields": ["sale started", "sale approved (weighted)", "rent started", "rent approved (weighted)",
              "affordable started", "affordable approved (weighted)"], "london": rnd(lon), "boroughs": {b: rnd(v) for b, v in bor.items()},
              "test": test, "calibration": round(f0, 3), "borough_calibration": bool(bf), "overdue_homes": overdue, "schemes": len(pipe),
              "notes": "Terrayne Timeline forecasts for every approved or started London scheme of 10+ homes. Schemes under construction count in "
                       "full; approved schemes count at their borough's 3-year start rate; totals are then scaled by a calibration factor learned from an older period (see the test). Schemes past their expected finish with no completion recorded are left out (most are built but not yet recorded). Tenure from the borough's unit records (estimated "
                       "from the affordable share where missing). Homes in schemes not yet approved are not included, so later quarters understate supply."}
    return {"public": public, "districts": {k: rnd(v) for k, v in dis.items() if k != "?"}, "test": test}


# ---------- Planning Precedent: what was approved or refused nearby, and why ----------
THEMES = [
    ("height", "Height, scale and massing", r"height|tall|storey|scale|massing|bulk|overbearing|townscape|skyline|dominant"),
    ("design", "Design and character", r"design|character|appearance|layout|over-?development|density|context|visual"),
    ("heritage", "Heritage", r"heritage|conservation|listed|setting of"),
    ("neighbours", "Effect on neighbours", r"daylight|sunlight|overlook|privacy|outlook|noise|enclosure|neighbour|residential amenity"),
    ("quality", "Quality of the new homes", r"space standard|substandard|sub-standard|internal amenity|amenity space|aspect|housing mix|unit mix|family|play space|accommodation"),
    ("affordable", "Affordable housing", r"affordable|viability"),
    ("obligations", "No legal agreement (section 106)", r"legal agreement|s\.?106|section 106|planning obligation|absence of a|unilateral undertaking"),
    ("transport", "Transport and parking", r"highway|parking|car park|servicing|\bcar\b|cycle (parking|storage)|vehicular|traffic|trip generation|public transport|pedestrian safety|road safety"),
    ("environment", "Trees, ecology and open land", r"\btrees?\b|ecolog|biodivers|green belt|metropolitan open land|\bmol\b|open space|flood|drainage|air quality"),
    ("employment", "Loss of employment land", r"employment|industrial|\bsil\b|loss of (office|commercial|business)"),
    ("principle", "Principle and land use", r"principle|land use|loss of (a )?(family|dwelling|3 ?bed|housing)|inappropriate (use|location)"),
    ("energy", "Energy and sustainability", r"sustainab|energy|carbon|overheating|net zero"),
    ("fire", "Fire safety", r"fire"),
]
THEME_RX = [(k, lbl, re.compile(rx, re.I)) for k, lbl, rx in THEMES]


def reasons(raw):
    items = raw if isinstance(raw, list) else [raw] if raw else []
    txt = [re.sub(r"\s+", " ", str(x or "")).strip() for x in items]
    txt = [t for t in txt if len(t) >= 3]
    joined = " | ".join(txt)
    return [k for k, _, rx in THEME_RX if rx.search(joined)], joined[:700]


def decisions(since):
    """Every London decision on 10+ net new homes since `since`, approved or refused, with refusal reasons and appeal result."""
    f = lambda x: x.strftime("%d/%m/%Y")  # noqa: E731
    out, a = [], since
    while a <= dt.date.today():
        b = min(dt.date(a.year + (a.month + 2) // 12, (a.month + 2) % 12 + 1, 1) - dt.timedelta(days=1), dt.date.today())
        body = {"size": 5000, "_source": ["lpa_app_no", "lpa_name", "decision", "status", "decision_date", "application_type_full", "site_name", "street_name",
                                          "centroid", "description", PROP, EXIST, "application_details.building_details", "decision_conditions"],
                "query": {"bool": {"filter": [{"range": {"decision_date": {"gte": f(a), "lte": f(b), "format": "dd/MM/yyyy"}}}, {"range": {PROP: {"gte": 10}}}],
                                   "must_not": [{"terms": {"application_type_full.raw": SKIP_TYPES}}]}}}
        try:
            hits = q(body).get("hits", {}).get("hits", [])
        except Exception as e:  # noqa: BLE001
            print("decisions", a, e, file=sys.stderr); hits = []
        for h in hits:
            x = h["_source"]
            dec = (x.get("decision") or "").strip().lower()
            outcome = "approved" if dec.startswith(("approv", "grant", "allow")) or dec == "parg" else "refused" if dec.startswith(("refus", "ref")) else None
            if not outcome:
                continue
            try:
                homes = int(num(get(x, PROP)) or 0) - int(num(get(x, EXIST)) or 0)
            except (TypeError, ValueError):
                continue
            c = x.get("centroid") or {}
            lat, lon = num(c.get("lat")), num(c.get("lon"))
            if homes < 10 or lat is None or not (51.25 < lat < 51.72):
                continue
            storeys = 0
            for bd in get(x, "application_details.building_details") or []:
                try:
                    storeys = max(storeys, int(float(bd.get("no_storeys") or 0)))
                except (TypeError, ValueError, AttributeError):
                    pass
            st = (x.get("status") or "").lower()
            appeal = "allowed" if "allowed" in st else "dismissed" if "dismiss" in st else "in progress" if "appeal" in st else None
            th, why = reasons(x.get("decision_conditions")) if outcome == "refused" else ([], "")
            dd = d(x.get("decision_date"))
            out.append({"ref": x.get("lpa_app_no"), "lpa": x.get("lpa_name"), "outcome": outcome, "date": dd and dd.isoformat(), "homes": homes,
                        "storeys": storeys or None, "tall": storeys >= 7, "type": kind(x.get("application_type_full")), "lat": round(lat, 5), "lon": round(lon, 5),
                        "site": re.sub(r"\s*[\r\n]+\s*", ", ", (x.get("site_name") or x.get("street_name") or "").strip())[:120],
                        "desc": re.sub(r"\s+", " ", x.get("description") or "")[:300], "themes": th, "reasons": why, "appeal": appeal})
        a = b + dt.timedelta(days=1)
    return out


def precedent_summary(decs, today):
    """Public aggregates: refusal themes by borough (last 5 years) and how each theme fared at appeal (London)."""
    since = (today - dt.timedelta(days=5 * 365)).isoformat()
    recent = [x for x in decs if (x["date"] or "") >= since]
    lbl = {k: l for k, l, _ in THEME_RX}
    bor = {}
    for x in recent:
        b = bor.setdefault(x["lpa"], {"decided": 0, "refused": 0, "with_reasons": 0, "themes": {}, "appealed": 0, "allowed": 0})
        b["decided"] += 1
        if x["outcome"] == "refused":
            b["refused"] += 1
            if x["themes"]:
                b["with_reasons"] += 1
            for t in x["themes"]:
                b["themes"][t] = b["themes"].get(t, 0) + 1
            if x["appeal"] in ("allowed", "dismissed"):
                b["appealed"] += 1; b["allowed"] += x["appeal"] == "allowed"
    lon = {}
    for x in recent:
        if x["outcome"] != "refused":
            continue
        for t in x["themes"]:
            v = lon.setdefault(t, {"refusals": 0, "appealed": 0, "allowed": 0})
            v["refusals"] += 1
            if x["appeal"] in ("allowed", "dismissed"):
                v["appealed"] += 1; v["allowed"] += x["appeal"] == "allowed"
    ref = [x for x in recent if x["outcome"] == "refused"]
    return {"generated": today.isoformat(), "since": since, "decided": len(recent), "refused": len(ref), "with_reasons": sum(1 for x in ref if x["themes"]),
            "appealed": sum(1 for x in ref if x["appeal"] in ("allowed", "dismissed")), "allowed": sum(1 for x in ref if x["appeal"] == "allowed"),
            "labels": lbl, "london": lon, "boroughs": bor,
            "notes": "London decisions on 10+ net new homes in the last five years (GLA Planning London Datahub). Refusal reasons are recorded for "
                     "about a third of refusals, sometimes in full and sometimes as topic labels; themes are read from that text. Appeal results come "
                     "from the scheme's recorded status."}


# ---------- activity on site since approval ----------
ACT = [  # (key, label, test on application type + description), first match wins
    ("lawful", "Lawful start certificate applied for", re.compile(r"(lawful|certificate).{0,200}(commence|implement|material (start|operation)|works? (have|has) (begun|started))|(commence|implement).{0,120}(lawful|certificate)", re.I)),
    ("discharge", "Conditions being discharged (getting ready to start)", re.compile(r"discharge|details (reserved|pursuant)|pursuant to condition|approval of details|condition\s*\d+.*(details|submission)", re.I)),
    ("reserved", "Reserved matters submitted", re.compile(r"reserved matters", re.I)),
    ("amend", "Changes to the permission applied for", re.compile(r"non[- ]material amendment|minor material amendment|section 73|s\.?73|variation of condition|removal of condition", re.I)),
    ("new", "A new scheme applied for on the site", re.compile(r"erection|construction|redevelopment|demolition|change of use|prior approval|full planning|outline", re.I)),
]


def activity(r, since):
    """Applications made since the decision within ~60 m of the site (not the permission itself)."""
    if r["lat"] is None:
        return []
    body = {"size": 40, "_source": ["lpa_app_no", "application_type_full", "description", "valid_date", "status", "decision_date"],
            "query": {"bool": {"filter": [{"geo_distance": {"distance": "60m", "centroid": {"lat": r["lat"], "lon": r["lon"]}}},
                                          {"range": {"valid_date": {"gte": since.strftime("%d/%m/%Y"), "format": "dd/MM/yyyy"}}}]}},
            "sort": [{"valid_date": {"order": "desc"}}]}
    try:
        hits = q(body, tries=2).get("hits", {}).get("hits", [])
    except Exception:  # noqa: BLE001
        return None
    out = []
    for h in hits:
        s = h["_source"]
        if s.get("lpa_app_no") == r["ref"]:
            continue
        text = f'{s.get("application_type_full") or ""} {s.get("description") or ""}'
        v = d(s.get("valid_date"))
        if not v:
            continue
        for k, lbl, rx in ACT:
            if rx.search(text):
                if k == "new" and not re.search(r"\d+\s*(no\.?\s*)?(residential|dwelling|flat|home|unit|apartment)|redevelopment|demolition", text, re.I):
                    break  # small works (a shopfront, a sign) aren't a new scheme
                out.append({"k": k, "label": lbl, "ref": s.get("lpa_app_no"), "date": v.isoformat(),
                            "status": (s.get("status") or "")[:30], "text": re.sub(r"\s+", " ", s.get("description") or "")[:180]})
                break
    return out[:12]


# ---------- the Timeline model, for forecast finishes ----------
def model():
    t = json.loads((ROOT / "data" / "timeline.json").read_text())
    cal = t.get("calibration") or {}
    f, k = cal.get("p50_factor", 1) or 1, cal.get("spread_factor", 1) or 1

    def stage(lpa, bd, st):
        b = ((t.get("boroughs") or {}).get(lpa) or {}).get("bands", {}).get(bd, {}).get(st)
        g = b if b and (b.get("n") or 0) >= 8 else (t.get("bands") or {}).get(bd, {}).get(st)
        if not g or g.get("p50") is None:
            return None
        return g["p50"] * f, f * (g["p50"] + k * ((g.get("p90") or g["p50"]) - g["p50"]))

    def rate(lpa):
        b = (t.get("boroughs") or {}).get(lpa) or {}
        return b.get("start_rate_3y") if (b.get("start_rate_n") or 0) >= 20 else (t.get("london") or {}).get("start_rate_3y", 0.7)
    return stage, rate, t


def forecast(r, stage, rate, today):
    """Expected (and worst-case) finish for a scheme not yet completed, and the weight it carries as competing supply
    (1 if started; the borough's 3-year start rate if only approved, halved inside the last 6 months of the permission)."""
    bld = stage(r["lpa"], r["band"], "build")
    if not bld:
        return None
    exp_d = dt.date.fromisoformat(r["expiry"])
    if r["start"]:
        base, p50, var, w, state = dt.date.fromisoformat(r["start"]), bld[0], (bld[1] - bld[0]) ** 2, 1.0, "started"
        if (today - base).days > 7 * 365:
            return None  # almost certainly finished, just not recorded
    else:
        if exp_d < today or r["superseded"] or r["lapsed"]:
            return None
        pre = stage(r["lpa"], r["band"], "prestart")
        if not pre:
            return None
        dec = dt.date.fromisoformat(r["decision"])
        base = max(dec + dt.timedelta(days=round(pre[0])), today)
        p50, var, state = bld[0], (bld[1] - bld[0]) ** 2 + (pre[1] - pre[0]) ** 2 * 0.5, "approved"
        w = rate(r["lpa"]) or 0.7
        if (exp_d - today).days < 183:
            w *= 0.5
    exp = base + dt.timedelta(days=round(p50))
    worst = base + dt.timedelta(days=round(p50 + var ** 0.5))
    overdue = exp < today
    if overdue:
        exp = today + dt.timedelta(days=120)
    return {"exp": exp.isoformat(), "worst": max(worst, exp).isoformat(), "w": round(w, 3), "state": state, "overdue": overdue}


def qkey(x):
    x = dt.date.fromisoformat(x) if isinstance(x, str) else x
    return f"{x.year}-Q{(x.month - 1) // 3 + 1}"


def quarters(today, n=24):
    y, qn = today.year, (today.month - 1) // 3 + 1
    out = []
    for _ in range(n):
        out.append(f"{y}-Q{qn}")
        qn += 1
        if qn == 5:
            y, qn = y + 1, 1
    return out


# ---------- Stalled Sites read ----------
def read(r, acts, today, rate):
    exp = dt.date.fromisoformat(r["expiry"])
    left = (exp - today).days / 30.44
    since = (today - dt.date.fromisoformat(r["decision"])).days / 30.44
    ks = {a["k"] for a in acts or []}
    rd = r.get("readiness") or {}
    if rd.get("discharges") or rd.get("reserved"):
        ks.add("discharge")
    if rd.get("amend"):
        ks.add("amend")
    if left < 0:
        stage = "expired"
    elif left <= 6:
        stage = "6m"
    elif left <= 12:
        stage = "12m"
    elif left <= 24:
        stage = "24m"
    else:
        stage = "later"
    if "lawful" in ks:
        sig, label = "claimed", "Start claimed: a lawful-start certificate was applied for"
    elif "discharge" in ks or "reserved" in ks:
        sig, label = "readying", "Being readied: conditions or reserved matters submitted since approval"
    elif "new" in ks or "amend" in ks:
        sig, label = "replanning", "Being re-planned: a new or amended application since approval"
    elif acts is None:
        sig, label = "unknown", "Activity on site not checked this week"
    else:
        sig, label = "quiet", "No applications on the site since approval"
    reasons = []
    if stage == "expired":
        reasons.append(f"The permission’s {'recorded' if r['expiry_src'] == 'recorded' else 'estimated'} expiry passed {abs(round(left))} months ago with no start recorded. It may have lapsed, or started without the borough recording it.")
    else:
        lt = f"{(exp - today).days} days" if left < 1 else f"{round(left)} months"
        reasons.append(f"{lt} left on the permission ({'the borough’s recorded lapse date' if r['expiry_src'] == 'recorded' else 'estimated as 3 years from the decision'}), approved {round(since)} months ago, with no start recorded.")
    if r.get("intended_start") and r["intended_start"] < (today - dt.timedelta(days=183)).isoformat():
        reasons.append(f"The developer’s own intended start ({r['intended_start'][:7]}) has passed.")
    br = rate(r["lpa"])
    if br:
        reasons.append(f"In {r['lpa']}, {round(br * 100)}% of approved schemes of 10+ homes start within 3 years.")
    if r.get("ownership") in ("Public", "Mixed"):
        reasons.append("Recorded as on public or part-public land, so a disposal would usually go through the council or a public body.")
    if rd.get("discharges"):
        reasons.append(f"Paperwork: {rd['discharges']} application{'s' if rd['discharges'] != 1 else ''} to discharge conditions"
                       + (f" ({rd['approved']} approved)" if rd["approved"] else "") + (f", latest {rd['last'][:7]}" if rd.get("last") else "") + ".")
    elif rd:
        reasons.append("Paperwork: no application to discharge conditions names this permission yet.")
    if r["type"].startswith("Outline"):
        reasons.append("Outline permission: reserved matters must be approved before a start, and time limits differ.")
    priority = "high" if (sig == "quiet" and stage in ("6m", "12m", "expired") and r["homes"] >= 20) else \
               "medium" if (sig in ("quiet", "unknown") and stage in ("6m", "12m", "24m", "expired")) or (sig == "replanning" and stage != "later") else "low"
    return {"stage": stage, "months_left": round(left, 1), "months_since": round(since, 1), "signal": sig, "signal_label": label,
            "priority": priority, "reasons": reasons}


def main():
    dry = "--dry-run" in sys.argv
    today = dt.date.today()
    raw = fetch(dt.date(2013, 1, 1))
    seen, recs = set(), []
    for s in raw:
        key = (s.get("lpa_name"), s.get("lpa_app_no"))
        if key in seen:
            continue
        seen.add(key)
        r = record(s, today)
        if r:
            recs.append(r)
    print(f"records: {len(recs)} approved schemes of 10+ homes since 2013 (from {len(raw)} rows)", file=sys.stderr)
    stage, rate, tl = model()

    # Stalled: approved, nothing recorded as started or finished, not superseded, decided 9+ months ago, not lapsed > 12 months ago.
    cands = [r for r in recs if not r["start"] and not r["complete"] and not r["superseded"] and not r["started_units"]
             and (today - dt.date.fromisoformat(r["decision"])).days >= 274
             and dt.date.fromisoformat(r["expiry"]) >= today - dt.timedelta(days=365)
             and r["status"].lower() not in ("commenced", "completed", "superseded")]
    near = cands
    print(f"stalled candidates: {len(cands)}; scanning activity on each site", file=sys.stderr)
    # Readiness: applications naming each live permission (approved since 2019, not completed)
    live = [r for r in recs if not r["complete"] and r["decision"] >= "2019-01-01"]
    t0 = time.time()
    with ThreadPoolExecutor(8) as ex:
        for r, l in zip(live, ex.map(linked, live)):
            r["readiness"] = readiness(r, l) if l is not None else None
    rs = [r["readiness"] for r in live if r.get("readiness")]
    print(f"readiness: {len(live)} live permissions in {time.time() - t0:.0f}s; {sum(1 for x in rs if x['discharges'])} with condition discharges, "
          f"{sum(1 for x in rs if x['stage'] == 'ready')} look cleared; conditions text on {sum(1 for r in live if r.get('conditions'))}", file=sys.stderr)
    acts = {}
    t0 = time.time()
    with ThreadPoolExecutor(8) as ex:
        for r, a in zip(near, ex.map(lambda r: activity(r, dt.date.fromisoformat(r["decision"])), near)):
            acts[(r["lpa"], r["ref"])] = a
    print(f"activity scan: {time.time() - t0:.0f}s, {sum(1 for v in acts.values() if v is None)} failed", file=sys.stderr)
    stalled = []
    for r in cands:
        a = acts.get((r["lpa"], r["ref"]))
        stalled.append(dict(r, **read(r, a, today, rate), activity=a or []))
    order = {"high": 0, "medium": 1, "low": 2}
    stalled.sort(key=lambda x: (order[x["priority"]], x["months_left"] if x["months_left"] >= 0 else 99 + abs(x["months_left"]), -x["homes"]))

    # Exit: forward pipeline of for-sale homes (aggregated on a ~1 km grid) and new-build sales by postcode sector.
    qs = quarters(today)
    sale_share = None
    known = [r for r in recs if r["tenure_known"] >= 0.8 * max(1, r["units"]) and r["units"]]
    if known:
        tot = sum(r["units"] for r in known)
        sale_share = sum(r["sale"] for r in known) / tot if tot else None
    pipe, cells = [], {}
    for r in recs:
        if r["complete"] or r["lat"] is None:
            continue
        fc = forecast(r, stage, rate, today)
        if not fc:
            continue
        if r["tenure_known"] >= 0.8 * max(1, r["units"]) and r["units"]:
            remaining = max(0, r["units"] - r["done_units"])
            frac = remaining / r["units"]
            sale, rent, est = round(r["sale"] * frac), round(r["rent"] * frac), False
            affh = max(0, round((r["units"] - r["sale"] - r["rent"]) * frac))
        else:
            aff = (r["affordable_pct"] or 35) / 100
            sale, rent, est = round(r["homes"] * (1 - aff) * (sale_share / (1 - 0.35) if sale_share else 0.75)), 0, True
            sale = min(sale, r["homes"])
            affh = max(0, r["homes"] - sale)
        if sale <= 0 and rent <= 0 and affh <= 0:
            continue
        p = {"ref": r["ref"], "lpa": r["lpa"], "site": r["site"], "postcode": r["postcode"], "lat": r["lat"], "lon": r["lon"],
             "homes": r["homes"], "sale": sale, "rent": rent, "aff": affh, "est": est, "intended_finish": r["intended_finish"], **fc}
        pipe.append(p)
        qk = qkey(fc["exp"])
        if qk not in qs:
            continue
        ck = f"{round(r['lat'] / 0.01)}_{round(r['lon'] / 0.015)}"
        c = cells.setdefault(ck, {"lat": round(round(r["lat"] / 0.01) * 0.01, 3), "lon": round(round(r["lon"] / 0.015) * 0.015, 4), "q": {}})
        v = c["q"].setdefault(qs.index(qk), [0, 0, 0])
        if fc["state"] == "started":
            v[0] += sale
        else:
            v[1] = round(v[1] + sale * fc["w"], 1)
        v[2] += rent

    supply = supply_outlook(pipe, recs, stage, rate, today, qs[:20])
    print("supply:", json.dumps(supply.get("test") or {})[:400], file=sys.stderr)

    # sector centroids for the absorption side (OS Code-Point Open via signals.py) + new-build sales (newbuild.json)
    sectors = {}
    try:
        import signals
        if hasattr(signals, "configure"):
            signals.configure("london")
        pts = signals.postcode_points()
        acc = {}
        for pc, (la, lo) in pts.items():
            sec = (pc[:-3] + " " + pc[-3]) if len(pc) >= 5 else None
            if sec:
                a = acc.setdefault(sec, [0, 0, 0])
                a[0] += la; a[1] += lo; a[2] += 1
        es = ROOT / "data" / "exit-sales.json"
        if es.exists():   # mature years from scripts/exit_test.py: [lat, lon, new-build sales/yr, nb median, resales/yr, resale median]
            ed = json.loads(es.read_text())
            sectors = {k: v for k, v in ed["sectors"].items()}
            nb_window, nb_latest = ed.get("years"), ed.get("generated")
        else:             # fallback: the latest (under-registered) 24 months from newbuild.json, per year
            nb = json.loads((ROOT / "data" / "newbuild.json").read_text())
            for sec, (la, lo, n) in acc.items():
                v = nb["sectors"].get(sec)
                sectors[sec] = [round(la / n, 4), round(lo / n, 4)] + ([round(v[0] / 2, 1), v[1], v[2], v[3]] if v else [0, None, 0, None])
            nb_window, nb_latest = nb.get("window"), nb.get("latest_sale")
    except Exception as e:  # noqa: BLE001
        print("sector centroids skipped:", type(e).__name__, e, file=sys.stderr)
        nb_window = nb_latest = None

    # London-wide distribution of the exit ratio (competing for-sale homes within 1.5 km over ±12 months, per year of
    # local new-build sales) across this pipeline, for the bands. Same calculation the /exit/ page runs in the browser.
    def ratio(lat, lon, qi):
        comp = 0.0
        for c in cells.values():
            if km(lat, lon, c["lat"], c["lon"]) <= 1.5:
                for i, v in c["q"].items():
                    if abs(int(i) - qi) <= 4:
                        comp += v[0] + v[1]
        sold = sum(s[2] for s in sectors.values() if s[2] and km(lat, lon, s[0], s[1]) <= 1.5)
        return comp, sold
    dist = []
    for p in pipe[:: max(1, len(pipe) // 600)]:
        qk = qkey(p["exp"])
        if qk in qs and sectors:
            comp, sold = ratio(p["lat"], p["lon"], qs.index(qk))
            if sold >= 10:
                dist.append(comp / sold)
    dist.sort()
    pc = lambda xs, f: round(xs[min(len(xs) - 1, int(f * len(xs)))], 2) if xs else None  # noqa: E731

    # borough totals
    bor = {}
    for x in stalled:
        b = bor.setdefault(x["lpa"], {"lpa": x["lpa"], "sites": 0, "homes": 0, "expiring12": 0, "high": 0})
        b["sites"] += 1; b["homes"] += x["homes"]
        b["expiring12"] += x["stage"] in ("6m", "12m"); b["high"] += x["priority"] == "high"
    for p in pipe:
        b = bor.setdefault(p["lpa"], {"lpa": p["lpa"], "sites": 0, "homes": 0, "expiring12": 0, "high": 0})
        qk = qkey(p["exp"])
        if qk in qs[:8]:
            b["sale_2y"] = round(b.get("sale_2y", 0) + (p["sale"] * (1 if p["state"] == "started" else p["w"])))
    stages = {k: {"sites": 0, "homes": 0} for k in ("6m", "12m", "24m", "later", "expired")}
    sigs = {k: 0 for k in ("quiet", "readying", "replanning", "claimed", "unknown")}
    for x in stalled:
        stages[x["stage"]]["sites"] += 1; stages[x["stage"]]["homes"] += x["homes"]; sigs[x["signal"]] += 1

    def public_row(x):
        return {k: x[k] for k in ("ref", "lpa", "site", "postcode", "lat", "lon", "homes", "type", "decision", "expiry", "expiry_src",
                                  "months_left", "stage", "signal", "signal_label", "priority", "reasons", "ownership", "tall",
                                  "affordable_pct", "intended_start")} | {"activity": x["activity"][:4], "readiness": rsum(x.get("readiness"))}
    free = [x for x in stalled if x["stage"] in ("6m", "12m") and x["priority"] in ("high", "medium") and x["homes"] >= 20][:10]
    pub = {"generated": today.isoformat(), "source": "GLA Planning London Datahub (London Development Database fields)",
           "totals": {"sites": len(stalled), "homes": sum(x["homes"] for x in stalled),
                      "expiring12": sum(1 for x in stalled if x["stage"] in ("6m", "12m")),
                      "expiring12_homes": sum(x["homes"] for x in stalled if x["stage"] in ("6m", "12m")),
                      "high": sum(1 for x in stalled if x["priority"] == "high"), "checked": len(near)},
           "stages": stages, "signals": sigs, "boroughs": sorted(bor.values(), key=lambda b: -b["homes"]), "free": [public_row(x) for x in free],
           "notes": "Approved schemes of 10+ net new homes decided since 2013 with no start or completion recorded by the borough, not "
                    "superseded by a later permission, and not lapsed more than 12 months ago. No start recorded does not mean not "
                    "started: a lawful start can be small, and boroughs record starts late. Expiry is the borough’s recorded lapse "
                    "date where it has one, otherwise 3 years from the decision; the decision notice is the legal word."}
    stg = {}
    for r in live:
        k = (r.get("readiness") or {}).get("stage")
        if k:
            stg[k] = stg.get(k, 0) + 1
    pub["readiness"] = {"permissions": len(live), "stages": stg, "with_conditions_text": sum(1 for r in live if r.get("conditions"))}
    ex = {"generated": today.isoformat(), "quarters": qs, "cells": list(cells.values()), "sectors": sectors,
          "sale_share": round(sale_share, 3) if sale_share else None, "nb_window": nb_window, "nb_latest": nb_latest,
          "bands": {"p25": pc(dist, .25), "p50": pc(dist, .5), "p75": pc(dist, .75), "p90": pc(dist, .9), "n": len(dist)},
          "pipeline": {"schemes": len(pipe), "sale": sum(p["sale"] for p in pipe), "rent": sum(p["rent"] for p in pipe),
                       "started": sum(1 for p in pipe if p["state"] == "started")},
          "boroughs": {b["lpa"]: b.get("sale_2y", 0) for b in bor.values()},
          "sales_basis": "per year",
          "notes": "For-sale homes from the borough’s unit tenures (market sale and discount market sale; build-to-rent and affordable "
                   "homes are counted separately or left out). Finish dates are Terrayne Timeline forecasts; schemes not yet started "
                   "count at the borough’s 3-year start rate. New-build sales are HM Land Registry standard sales per year over the latest mature years (recent months are under-registered)."}
    tpath = ROOT / "data" / "exit-test.json"
    if tpath.exists():
        ex["test"] = json.loads(tpath.read_text())
    print(json.dumps({"stalled": pub["totals"], "stages": stages, "signals": sigs, "pipeline": ex["pipeline"], "cells": len(cells),
                      "sectors": len(sectors), "bands": ex["bands"], "sale_share": ex["sale_share"]}, indent=1))
    for x in stalled[:8]:
        print(" ", x["priority"], x["stage"], x["lpa"], x["ref"], x["homes"], x["site"][:40], "|", x["signal_label"], "|", [a["k"] for a in x["activity"]])
    if dry:
        print("supply london next 8 quarters:", [sum(q) for q in supply["public"]["london"][:8]], "test:", supply["test"])
        return
        decs = decisions(dt.date(2016, 1, 1)); prec = precedent_summary(decs, today)
        print("precedent:", len(decs), {k: prec[k] for k in ("decided", "refused", "with_reasons", "appealed", "allowed")})
        print(json.dumps(prec["london"], indent=0)[:1500])
        for x in [x for x in decs if x["outcome"] == "refused" and x["themes"]][:6]:
            print("  ", x["lpa"], x["ref"], x["homes"], x["themes"], x["appeal"], "|", x["reasons"][:140])
        return
    (ROOT / "data" / "stalled.json").write_text(json.dumps(pub, separators=(",", ":"), ensure_ascii=False))
    (ROOT / "data" / "exit.json").write_text(json.dumps(ex, separators=(",", ":"), ensure_ascii=False))
    try:
        decs = decisions(dt.date(2016, 1, 1))
        prec = precedent_summary(decs, today)
        print(f"precedent: {len(decs)} decisions since 2016; last 5 years {prec['decided']} decided, {prec['refused']} refused, "
              f"{prec['with_reasons']} with reasons, {prec['appealed']} appealed ({prec['allowed']} allowed)", file=sys.stderr)
        (ROOT / "data" / "precedent.json").write_text(json.dumps(prec, separators=(",", ":"), ensure_ascii=False))
    except Exception as e:  # noqa: BLE001
        print("precedent skipped:", type(e).__name__, e, file=sys.stderr); decs = None
    PRIV.mkdir(parents=True, exist_ok=True)
    try:  # keep last month's likely owners (scripts/owners.py, HM Land Registry) on each stalled site
        import private_data
        _ow = (json.loads(private_data.download_file("owners.json", folder="sites") or b"null") or {}).get("owners") or {}
        for x in stalled:
            if _ow.get(f"{x['lpa']}|{x['ref']}"):
                x["owners"] = _ow[f"{x['lpa']}|{x['ref']}"]
    except Exception as e:  # noqa: BLE001
        print("owners carry-over skipped:", e, file=sys.stderr)
    files = {"stalled.json": {"generated": today.isoformat(), "sites": stalled},
             "pipeline.json": {"generated": today.isoformat(), "quarters": qs, "schemes": pipe},
             "schemes.json": {"generated": today.isoformat(), "schemes": recs}}
    if decs:
        files["decisions.json"] = {"generated": today.isoformat(), "decisions": decs}
    (ROOT / "data" / "supply.json").write_text(json.dumps(supply["public"], separators=(",", ":"), ensure_ascii=False))
    files["supply.json"] = {"generated": today.isoformat(), "quarters": supply["public"]["quarters"], "districts": supply["districts"],
                            "schemes": [{k: p[k] for k in ("ref", "lpa", "site", "postcode", "homes", "sale", "rent", "aff", "est", "exp", "worst", "w", "state", "intended_finish")} for p in pipe]}
    import private_data
    for name, body in files.items():
        (PRIV / f"sites-{name}").write_text(json.dumps(body, separators=(",", ":"), ensure_ascii=False))
        try:
            private_data.upload_file(PRIV / f"sites-{name}", name, folder="sites")
        except Exception as e:  # noqa: BLE001
            print(f"private upload of {name} failed:", e, file=sys.stderr)


if __name__ == "__main__":
    main()
