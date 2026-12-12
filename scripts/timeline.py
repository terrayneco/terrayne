"""Terrayne Timeline: how long London development schemes actually take.

Source: GLA Planning London Datahub (public guest endpoint; London Development Database fields), which records
for each permission the validation date, decision date, actual commencement (start on site) date and actual
completion date, with proposed homes and building heights.

For every scheme of 10+ proposed homes decided since 2010 we measure:
  planning   = valid date -> decision date            (all decided applications)
  prestart   = decision (approval) -> recorded start   (approved schemes with a recorded start)
  build      = recorded start -> recorded completion   (schemes with both)
  start rate = share of approvals decided 3+ years ago with a recorded start within 3 years of the decision
Durations under 14 days or over 15 years, and starts recorded before the decision, are treated as recording
errors and dropped. Bands: 10-49, 50-149, 150-499, 500+ homes; "tall" = 7+ storeys or 18 m+ (the Building
Safety Act's higher-risk threshold; Gateway 2 applies to starts from October 2023).

Outputs
  data/timeline.json                       public aggregates only (percentiles and counts), powering the Timeline beta
  .cache/private/timeline-schemes.json     every matched scheme (git-ignored; uploaded to private storage if
                                           SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY are set)
Standard library only. Run in GitHub Actions (the Datahub host is not reachable from every network).
"""
import json, sys, os, datetime as dt, urllib.request, pathlib, statistics, time

ROOT = pathlib.Path(__file__).resolve().parent.parent
API = "https://planningdata.london.gov.uk/api-guest/applications/_search"
HEAD = {"Content-Type": "application/json", "X-API-AllowRequest": "be2rmRnt&"}
RES = "application_details.residential_details."
PROP, EXIST = RES + "total_no_proposed_residential_units", RES + "total_no_existing_residential_units"
SKIP_TYPES = ["Removal/Variation of a condition", "Approval of reserved matters", "Non-Material Amendment",
              "Approval of details reserved by a condition (discharge)", "Lawful development: Existing use",
              "Lawful development: Proposed use"]
BANDS = [(10, 49, "10-49"), (50, 149, "50-149"), (150, 499, "150-499"), (500, 10 ** 9, "500+")]
FIELDS = ["lpa_app_no", "lpa_name", "status", "valid_date", "decision_date", "actual_commencement_date",
          "actual_completion_date", "lapsed_date", "application_type_full", "development_type", "site_name",
          "street_name", "postcode", "centroid", "appeal_decision", PROP, EXIST,
          "application_details.building_details"]
APPROVED = ("approved", "commenced", "completed", "granted", "allowed", "lapsed")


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
    if not s:
        return None
    for f in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(str(s)[:10], f).date()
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


def months(start, end):
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        a = dt.date(y, m, 1)
        y2, m2 = (y + 1, 1) if m == 12 else (y, m + 1)
        yield a, dt.date(y2, m2, 1) - dt.timedelta(days=1)
        y, m = y2, m2


def fetch(since=dt.date(2010, 1, 1), until=None):
    until = until or dt.date.today()
    f = lambda x: x.strftime("%d/%m/%Y")
    rows = []
    for a, b in months(since, until):
        body = {"size": 2000, "_source": FIELDS, "query": {"bool": {
            "filter": [{"range": {"decision_date": {"gte": f(a), "lte": f(b), "format": "dd/MM/yyyy"}}},
                       {"range": {PROP: {"gte": 10}}}],
            "must_not": [{"terms": {"application_type_full.raw": SKIP_TYPES}},
                         {"match_phrase": {"description": "variation of condition"}},
                         {"match_phrase": {"description": "section 73"}}]}}}
        r = q(body)
        hits = r.get("hits", {}).get("hits", [])
        tot = r.get("hits", {}).get("total", {})
        tot = tot.get("value", len(hits)) if isinstance(tot, dict) else tot
        if tot > len(hits):
            print(f"warning {a:%Y-%m}: {tot} matches, {len(hits)} fetched", file=sys.stderr)
        rows += [h["_source"] for h in hits]
        print(f"{a:%Y-%m}: {len(hits)}", file=sys.stderr)
    return rows


def tall(src):
    for b in get(src, "application_details.building_details") or []:
        try:
            if float(b.get("no_storeys") or 0) >= 7 or float(b.get("max_height") or 0) >= 18:
                return True
        except (TypeError, ValueError):
            pass
    return False


def band(n):
    return next(lbl for lo, hi, lbl in BANDS if lo <= n <= hi)


def clean(rows):
    out, seen = [], set()
    for s in rows:
        ref = (s.get("lpa_name"), s.get("lpa_app_no"))
        if ref in seen:
            continue
        seen.add(ref)
        try:
            homes = int(float(get(s, PROP) or 0)) - int(float(get(s, EXIST) or 0))
        except (TypeError, ValueError):
            continue
        if homes < 10:
            continue
        v, de, st, co = d(s.get("valid_date")), d(s.get("decision_date")), d(s.get("actual_commencement_date")), d(s.get("actual_completion_date"))
        status = (s.get("status") or "").lower()
        ok = lambda a, b: a and b and 14 <= (b - a).days <= 15 * 365
        approved = any(w in status for w in APPROVED) or bool(st or co)
        refused = "refus" in status or "dismiss" in status
        c = s.get("centroid") or {}
        out.append({
            "ref": s.get("lpa_app_no"), "lpa": s.get("lpa_name"), "homes": homes, "band": band(homes), "tall": tall(s),
            "status": s.get("status"), "approved": approved, "refused": refused,
            "valid": v and v.isoformat(), "decision": de and de.isoformat(),
            "start": st and st.isoformat() if (st and de and st >= de) else None,
            "complete": co and co.isoformat() if (co and st and co > st) else None,
            "planning_d": (de - v).days if ok(v, de) else None,
            "prestart_d": (st - de).days if (approved and ok(de, st)) else None,
            "build_d": (co - st).days if ok(st, co) else None,
            "site": s.get("site_name") or s.get("street_name"), "lat": c.get("lat"), "lon": c.get("lon"),
        })
    return out


def pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return None
    k = (len(xs) - 1) * p / 100
    f = int(k)
    return round(xs[f] + (xs[min(f + 1, len(xs) - 1)] - xs[f]) * (k - f))


def summ(ss, today):
    def stage(key):
        xs = [s[key] for s in ss if s[key] is not None]
        if len(xs) < 5:
            return {"n": len(xs)}
        return {"n": len(xs), "p25": pct(xs, 25), "p50": pct(xs, 50), "p75": pct(xs, 75), "p90": pct(xs, 90)}
    old = [s for s in ss if s["approved"] and s["decision"] and (today - dt.date.fromisoformat(s["decision"])).days >= 3 * 365]
    started3 = [s for s in old if s["start"] and (dt.date.fromisoformat(s["start"]) - dt.date.fromisoformat(s["decision"])).days <= 3 * 365]
    decided = [s for s in ss if s["approved"] or s["refused"]]
    return {"schemes": len(ss), "homes": sum(s["homes"] for s in ss),
            "planning": stage("planning_d"), "prestart": stage("prestart_d"), "build": stage("build_d"),
            "start_rate_3y": round(len(started3) / len(old), 3) if len(old) >= 10 else None, "start_rate_n": len(old),
            "approval_rate": round(sum(1 for s in decided if s["approved"]) / len(decided), 3) if len(decided) >= 10 else None}


def build(schemes, today=None):
    today = today or dt.date.today()
    groups = {"london": summ(schemes, today), "bands": {}, "tall": {}, "boroughs": {}}
    for _, _, lbl in BANDS:
        groups["bands"][lbl] = summ([s for s in schemes if s["band"] == lbl], today)
    for t in (True, False):
        groups["tall"]["tall" if t else "not_tall"] = summ([s for s in schemes if s["tall"] == t], today)
    for lpa in sorted({s["lpa"] for s in schemes if s["lpa"]}):
        sub = [s for s in schemes if s["lpa"] == lpa]
        if len(sub) < 15:
            continue
        g = summ(sub, today)
        g["bands"] = {lbl: summ(b, today) for _, _, lbl in BANDS if len(b := [s for s in sub if s["band"] == lbl]) >= 8}
        groups["boroughs"][lpa] = g
    # recent cohort: decided in the last 5 years, to show whether timelines are lengthening
    recent = [s for s in schemes if s["decision"] and (today - dt.date.fromisoformat(s["decision"])).days <= 5 * 365]
    groups["recent_5y"] = summ(recent, today)
    return groups


def quarter(iso):
    y, m = int(iso[:4]), int(iso[5:7])
    return f"{y}-Q{(m - 1) // 3 + 1}"


def pipeline(schemes, today):
    """Quarterly London pipeline for Signals: homes approved (decision), started and completed, London and by borough.
    The latest eight quarters are provisional: boroughs often record starts and completions a year or more late."""
    first = 2012
    qs = [f"{y}-Q{q}" for y in range(first, today.year + 1) for q in range(1, 5) if (y, q) <= (today.year, (today.month - 1) // 3 + 1)]
    def series(sub):
        out = {k: {q: 0 for q in qs} for k in ("approved", "started", "completed")}
        for s in sub:
            for key, date in (("approved", s["decision"] if s["approved"] else None), ("started", s["start"]), ("completed", s["complete"])):
                if date and date[:4] >= str(first):
                    q = quarter(date)
                    if q in out[key]:
                        out[key][q] += s["homes"]
        return {k: [v[q] for q in qs] for k, v in out.items()}
    lon = series(schemes)
    bor = {}
    for lpa in sorted({s["lpa"] for s in schemes if s["lpa"]}):
        sub = [s for s in schemes if s["lpa"] == lpa]
        if len(sub) >= 30:
            bor[lpa] = series(sub)
    def last4(xs, off=8):  # sum of the four quarters before the provisional ones
        return sum(xs[-(4 + off):-off]) if len(xs) >= 4 + off else None
    def prev4(xs, off=8):
        return sum(xs[-(8 + off):-(4 + off)]) if len(xs) >= 8 + off else None
    movers = []
    for lpa, sr in bor.items():
        a, b = last4(sr["started"]), prev4(sr["started"])
        if a is not None and b and b >= 200:
            movers.append({"lpa": lpa, "started_12m": a, "started_prev_12m": b, "change": round(a / b - 1, 3)})
    movers.sort(key=lambda m: m["change"])
    return {"quarters": qs, "provisional": qs[-8:], "london": lon, "boroughs": bor, "starts_movers": movers}


def backtest(schemes):
    """Honest back-test and calibration.
    Predict decision-to-completion for schemes that later recorded a completion, using only schemes decided before
    2016 (same borough and size band where there are 8+, else London size band): typical = P50 pre-start + P50 build,
    spread = root-sum-square of each stage's (P90 - P50).
    Calibration: learn a typical-time factor f (so about half finish by f x typical) and a spread factor k (so about
    90% finish by f x (typical + k x spread)) from schemes decided in 2016-17; check it on 2018 decisions it never saw.
    The calculator, report, Monitor and homepage apply f and k (timeline.json "calibration")."""
    def fit(train):
        g = {}
        for key in ("prestart_d", "build_d"):
            xs = [x[key] for x in train if x[key] is not None]
            if len(xs) >= 8:
                g[key] = (pct(xs, 50), pct(xs, 90))
        return g if len(g) == 2 else None
    old = [x for x in schemes if x["decision"] and x["decision"] < "2016-01-01"]
    lon = {b: fit([x for x in old if x["band"] == b]) for _, _, b in BANDS}
    def predict(sub):
        out = []
        for x in sub:
            m = fit([y for y in old if y["lpa"] == x["lpa"] and y["band"] == x["band"]]) or lon.get(x["band"])
            if not m:
                continue
            p50 = m["prestart_d"][0] + m["build_d"][0]
            spread = ((m["prestart_d"][1] - m["prestart_d"][0]) ** 2 + (m["build_d"][1] - m["build_d"][0]) ** 2) ** 0.5
            out.append((x["prestart_d"] + x["build_d"], p50, spread))
        return out
    done = lambda lo, hi: [x for x in schemes if x["decision"] and lo <= x["decision"] < hi and x["prestart_d"] is not None and x["build_d"] is not None]
    fit_set, test_set = predict(done("2016-01-01", "2018-01-01")), predict(done("2018-01-01", "2019-01-01"))
    if len(fit_set) < 50 or len(test_set) < 30:
        return None, {"p50_factor": 1.0, "spread_factor": 1.0}
    def calib(rows, q50=0.5, q90=0.9):
        f = round(sorted(a / p for a, p, _ in rows)[min(len(rows) - 1, int(len(rows) * q50))], 3)
        k = 1.0
        while k < 6 and sum(1 for a, p, sp in rows if a <= f * (p + k * sp)) / len(rows) < q90:
            k = round(k + 0.05, 2)
        return f, k
    f16, _ = calib(predict(done("2016-01-01", "2017-01-01")))
    f17, k17 = calib(predict(done("2017-01-01", "2018-01-01")))
    variants = {"2016-17 median": calib(fit_set), "2017 only": (f17, k17), "2016-17 cautious (60%/95%)": calib(fit_set, 0.6, 0.95),
                "2017 + one more year of trend": (round(f17 * f17 / f16, 3), calib(predict(done("2017-01-01", "2018-01-01")))[1])}
    for name, (fv, kv) in variants.items():
        n = len(test_set)
        print(f"calibration {name}: f={fv} k={kv} -> 2018: by typical {sum(1 for a,p,_ in test_set if a <= fv*p)/n:.2f}, within worst {sum(1 for a,p,sp in test_set if a <= fv*(p+kv*sp))/n:.2f}", file=sys.stderr)
    # chosen: carry the recent trend forward one more year (timelines have lengthened every year), spread fitted to 90%
    f, k = variants["2017 + one more year of trend"]
    def score(rows, f, k):
        n = len(rows)
        return {"tested": n, "within_p50": round(sum(1 for a, p, _ in rows if a <= f * p) / n, 3),
                "within_worst": round(sum(1 for a, p, sp in rows if a <= f * (p + k * sp)) / n, 3),
                "median_abs_error_months": round(sorted(abs(a - f * p) for a, p, _ in rows)[n // 2] / 30.44, 1)}
    bt = {"trained_before": "2016-01-01", "calibrated_on": "decided 2016-2017 (trend carried forward one year)", "test_decided": "2018",
          "before": score(test_set, 1.0, 1.0), "after": score(test_set, f, k),
          "note": "Only schemes with a recorded completion can be checked, which favours faster schemes; treat as indicative."}
    bt.update(bt["after"])
    return bt, {"p50_factor": f, "spread_factor": k}


def forecast_log(schemes, model, cal, today):
    """Permanent forecast history (never overwritten): for every approved London scheme of 10+ homes without a recorded
    completion, log the expected and worst-case completion dates we would publish today, keep the first forecast and
    each revision, and record the actual completion when boroughs report it. The log is private (scheme-level); a
    public summary goes into timeline.json "forward" and /track-record/."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import private_data
    priv = ROOT / ".cache" / "private"
    priv.mkdir(parents=True, exist_ok=True)
    raw = private_data.download_file("timeline-forecast-log.json") if hasattr(private_data, "download_file") else None
    if raw is None and (priv / "timeline-forecast-log.json").exists():
        raw = (priv / "timeline-forecast-log.json").read_bytes()
    log = json.loads(raw) if raw else {}
    f, k = cal.get("p50_factor", 1) or 1, cal.get("spread_factor", 1) or 1

    def stage(lpa, bd, st):
        b = ((model.get("boroughs") or {}).get(lpa) or {}).get("bands", {}).get(bd, {}).get(st)
        g = b if b and b.get("n", 0) >= 8 else (model.get("bands") or {}).get(bd, {}).get(st)
        if not g or g.get("p50") is None:
            return None
        return g["p50"] * f, f * (g["p50"] + k * ((g.get("p90") or g["p50"]) - g["p50"]))

    wk = today.isoformat()
    for s in schemes:
        if not (s.get("approved") and s.get("decision")):
            continue
        key = f'{s["lpa"]}|{s["ref"]}'
        e = log.get(key)
        if s.get("complete"):
            if e and "actual" not in e:
                e["actual"] = s["complete"]
            continue
        dec = dt.date.fromisoformat(s["decision"])
        if (today - dec).days > 6 * 365:
            continue
        pre, bld = stage(s["lpa"], s["band"], "prestart"), stage(s["lpa"], s["band"], "build")
        if not bld or (not s.get("start") and not pre):
            continue
        if s.get("start"):
            base, p50, var = dt.date.fromisoformat(s["start"]), bld[0], (bld[1] - bld[0]) ** 2
        else:
            base, p50, var = dec, pre[0] + bld[0], (pre[1] - pre[0]) ** 2 + (bld[1] - bld[0]) ** 2
        exp = (base + dt.timedelta(days=round(p50))).isoformat()
        worst = (base + dt.timedelta(days=round(p50 + var ** 0.5))).isoformat()
        fc = [wk, exp, worst, "started" if s.get("start") else "approved"]
        if not e:
            log[key] = {"homes": s["homes"], "lpa": s["lpa"], "decision": s["decision"], "first": fc, "last": fc, "revisions": []}
        elif e["last"][1:3] != fc[1:3]:
            e["revisions"] = (e.get("revisions") or [])[-11:] + [e["last"]]
            e["last"] = fc
    (priv / "timeline-forecast-log.json").write_text(json.dumps(log, separators=(",", ":")))
    if hasattr(private_data, "upload_file"):
        try:
            private_data.upload_file(priv / "timeline-forecast-log.json", "timeline-forecast-log.json")
        except Exception as ex:  # noqa: BLE001
            print("forecast log upload failed:", ex, file=sys.stderr)
    done = [e for e in log.values() if e.get("actual") and e["first"][0] < e["actual"]]
    out = {"since": min((e["first"][0] for e in log.values()), default=wk), "logged": len(log), "completed": len(done)}
    if done:
        errs = sorted(abs((dt.date.fromisoformat(e["actual"]) - dt.date.fromisoformat(e["first"][1])).days) / 30.44 for e in done)
        out.update({"within_worst": round(sum(1 for e in done if e["actual"] <= e["first"][2]) / len(done), 3),
                    "median_abs_error_months": round(errs[len(errs) // 2], 1)})
    return out


def main():
    today = dt.date.today()
    raw = fetch()
    schemes = clean(raw)
    model = build(schemes, today)
    out = {"generated": today.isoformat(), "source": "GLA Planning London Datahub (London Development Database fields)",
           "method": "https://terrayne.co/products/timeline/", "units": "days",
           "notes": "Schemes of 10+ net new homes decided since 2010. Start and completion are as recorded by London boroughs; "
                    "a scheme with no recorded start may have started without it being recorded. Durations under 14 days or over "
                    "15 years are treated as recording errors.", **model}
    (ROOT / "data").mkdir(exist_ok=True)
    out["backtest"], out["calibration"] = backtest(schemes)
    try:
        out["forward"] = forecast_log(schemes, model, out["calibration"] or {}, today)
    except Exception as e:  # noqa: BLE001
        print("forecast log failed:", e, file=sys.stderr)
    (ROOT / "data" / "timeline.json").write_text(json.dumps(out, separators=(",", ":")))
    pipe = pipeline(schemes, today)
    (ROOT / "data" / "pipeline.json").write_text(json.dumps({"generated": today.isoformat(), "source": out["source"], "units": "net new homes in schemes of 10+",
        "notes": "Homes approved, started and completed per quarter, as recorded by London boroughs. The latest eight quarters are provisional because boroughs often record starts and completions a year or more late.", **pipe}, separators=(",", ":")))
    (ROOT / "data" / "timeline.json").write_text(json.dumps(out, separators=(",", ":")))
    priv = ROOT / ".cache" / "private"
    priv.mkdir(parents=True, exist_ok=True)
    (priv / "timeline-schemes.json").write_text(json.dumps({"generated": today.isoformat(), "schemes": schemes}, separators=(",", ":")))
    L = model["london"]
    print(json.dumps({"raw": len(raw), "schemes": len(schemes), "london": L, "boroughs": len(model["boroughs"])}, indent=1))
    try:
        sys.path.insert(0, str(ROOT / "scripts"))
        import private_data
        if hasattr(private_data, "upload_file"):
            private_data.upload_file(priv / "timeline-schemes.json", "timeline-schemes.json")
    except Exception as e:  # noqa: BLE001
        print("private upload skipped:", e, file=sys.stderr)


if __name__ == "__main__":
    main()
