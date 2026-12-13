"""Exit Intelligence (beta) test: did lots of competing new homes finishing nearby come before weaker new-build prices?

  python3 scripts/exit_test.py [--force]

The /exit/ page and Early Warning read an area's exit pressure as: for-sale homes forecast to finish within 1.5 km
around the same time, per year of new homes that area actually sells. This script checks, on the past, whether that
pressure has meant anything, before anyone relies on it.

For every London postcode sector (centroids from OS Code-Point Open) and every year Y from 2014 to the latest year with
mature Land Registry data:
  pressure  = homes completed within 1.5 km in year Y (GLA records, schemes of 10+ homes)
              / new-build sales registered within 1.5 km in year Y-1 (HM Land Registry, standard sales)
  outcome   = change in the median new-build price from Y to Y+1 within 1.5 km, minus the change in the median
              resale price over the same area and years (so London-wide market swings cancel out)
Only sector-years with 15+ new-build sales in both years and 30+ resales are used. We report the rank correlation,
the outcome by fifth of pressure, and the gap between the highest and lowest fifth with a 95% bootstrap interval.
Nearby sectors overlap, so observations aren't independent: the interval is resampled by year to be cautious.
Writes data/exit-test.json (public). Runs monthly from sitedata.yml (skips if the last test is under 28 days old).
"""
import csv, json, sys, math, random, statistics, datetime as dt, pathlib, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
CACHE = ROOT / ".cache"
OUT = ROOT / "data" / "exit-test.json"
BASE = "http://prod.publicdata.landregistry.gov.uk.s3-website-eu-west-1.amazonaws.com"
R_KM = 1.5


def km(a, b, c, e):
    r = math.pi / 180
    return math.hypot((e - b) * r * math.cos((a + c) / 2 * r), (c - a) * r) * 6371


def pp(y):
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"pp-{y}.csv"
    if not f.exists() or f.stat().st_size < 1_000_000:
        req = urllib.request.Request(f"{BASE}/pp-{y}.csv", headers={"User-Agent": "terrayne.co data bot"})
        with urllib.request.urlopen(req, timeout=900) as r, open(f, "wb") as o:
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                o.write(b)
    return f


def spearman(x, y):
    def rank(v):
        o = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v)
        i = 0
        while i < len(o):
            j = i
            while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
                j += 1
            for k in range(i, j + 1):
                r[o[k]] = (i + j) / 2
            i = j + 1
        return r
    rx, ry = rank(x), rank(y)
    mx, my = statistics.fmean(rx), statistics.fmean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den else 0.0


def main():
    if OUT.exists() and "--force" not in sys.argv:
        age = (dt.date.today() - dt.date.fromisoformat(json.loads(OUT.read_text()).get("generated", "2000-01-01"))).days
        if age < 28:
            print(f"exit test is {age} days old; skipping (use --force)"); return
    import private_data, signals
    signals.configure("london")
    raw = private_data.download_file("timeline-schemes.json")
    if raw is None:
        p = ROOT / ".cache" / "private" / "timeline-schemes.json"
        raw = p.read_bytes() if p.exists() else None
    if raw is None:
        sys.exit("no scheme list (private storage not reachable)")
    schemes = [s for s in json.loads(raw)["schemes"] if s.get("complete") and s.get("lat") and s.get("lon")]
    pts = signals.postcode_points()
    acc = {}
    for pc, (la, lo) in pts.items():
        if len(pc) >= 5:
            a = acc.setdefault(pc[:-3] + " " + pc[-3], [0.0, 0.0, 0])
            a[0] += la; a[1] += lo; a[2] += 1
    cent = {k: (v[0] / v[2], v[1] / v[2]) for k, v in acc.items() if v[2] >= 5}
    secs = list(cent)
    nbr = {s: [t for t in secs if km(*cent[s], *cent[t]) <= R_KM] for s in secs}
    print(f"{len(schemes)} completed schemes, {len(secs)} sectors", file=sys.stderr)

    this_year = dt.date.today().year
    last_mature = this_year - 2          # Land Registry new-build registrations take well over a year to fill in
    years = list(range(2013, last_mature + 2))
    nb, rs = {}, {}                      # (sector, year) -> [prices]
    for y in years:
        try:
            f = pp(y)
        except Exception as e:  # noqa: BLE001
            print(f"pp-{y}: {e}", file=sys.stderr); continue
        for r in csv.reader(open(f, encoding="latin-1")):
            if len(r) < 15 or r[13] != "GREATER LONDON" or r[14] != "A" or r[4] == "O" or len(r[3].strip()) < 5:
                continue
            pc = r[3].upper().strip()
            sec = pc[:-2].strip()
            (nb if r[5] == "Y" else rs).setdefault((sec, int(r[2][:4])), []).append(int(r[1]))
        print(f"pp-{y} read", file=sys.stderr)

    # Mature new-build sales per sector (the last three years Land Registry has largely filled in), written for the live
    # Exit read: the recent 12 months are badly under-registered, so the live tool uses these instead.
    mat = list(range(last_mature - 2, last_mature + 1))
    med = lambda v: int(statistics.median(v)) if v else None  # noqa: E731
    sales = {}
    for sec in secs:
        n = [p for y in mat for p in nb.get((sec, y), [])]
        r = [p for y in mat for p in rs.get((sec, y), [])]
        if n or r:
            sales[sec] = [round(cent[sec][0], 4), round(cent[sec][1], 4), round(len(n) / len(mat), 1), med(n), round(len(r) / len(mat), 1), med(r)]
    (ROOT / "data" / "exit-sales.json").write_text(json.dumps({"generated": dt.date.today().isoformat(), "years": f"{mat[0]}–{mat[-1]}",
        "source": "HM Land Registry Price Paid Data (standard sales); OS Code-Point Open sector centroids",
        "fields": ["lat", "lon", "new-build sales per year", "new-build median £", "resales per year", "resale median £"], "sectors": sales}, separators=(",", ":")))
    print(f"exit-sales.json: {len(sales)} sectors, {mat[0]}–{mat[-1]}", file=sys.stderr)

    done = {}
    for s in schemes:
        try:
            la, lo = float(s["lat"]), float(s["lon"])
        except (TypeError, ValueError):
            continue
        done.setdefault(int(s["complete"][:4]), []).append((la, lo, s["homes"]))

    def area(d, sec, y):
        out = []
        for t in nbr[sec]:
            out += d.get((t, y), [])
        return out
    rows = []
    for y in range(2014, last_mature):
        comp_y = done.get(y, [])
        for sec in secs:
            la, lo = cent[sec]
            sold_prev = len(area(nb, sec, y - 1))
            if sold_prev < 15:
                continue
            n0, n1 = area(nb, sec, y), area(nb, sec, y + 1)
            r0, r1 = area(rs, sec, y), area(rs, sec, y + 1)
            if len(n0) < 15 or len(n1) < 15 or len(r0) < 30 or len(r1) < 30:
                continue
            comp = sum(h for a, b, h in comp_y if km(la, lo, a, b) <= R_KM)
            pressure = comp / sold_prev
            out = (statistics.median(n1) / statistics.median(n0)) - (statistics.median(r1) / statistics.median(r0))
            rows.append((y, sec, pressure, out))
    if len(rows) < 200:
        res = {"generated": dt.date.today().isoformat(), "n": len(rows), "verdict": "insufficient",
               "summary": "Not enough sector-years with both new-build and resale sales to test yet."}
        OUT.write_text(json.dumps(res)); print(res); return
    xs, ys = [r[2] for r in rows], [r[3] for r in rows]
    rho = spearman(xs, ys)
    order = sorted(range(len(rows)), key=lambda i: xs[i])
    fifths = []
    for k in range(5):
        idx = order[k * len(order) // 5:(k + 1) * len(order) // 5]
        fifths.append({"from": round(xs[idx[0]], 2), "to": round(xs[idx[-1]], 2), "n": len(idx),
                       "rel_change_pts": round(statistics.fmean(ys[i] for i in idx) * 100, 2)})
    gap = fifths[4]["rel_change_pts"] - fifths[0]["rel_change_pts"]
    by_year = {}
    for r in rows:
        by_year.setdefault(r[0], []).append(r)
    yrs = sorted(by_year)
    lo_cut, hi_cut = xs[order[len(order) // 5]], xs[order[4 * len(order) // 5]]
    random.seed(7)
    boots = []
    for _ in range(600):
        sample = [r for yy in (random.choice(yrs) for _ in yrs) for r in by_year[yy]]
        lo = [r[3] for r in sample if r[2] <= lo_cut]; hi = [r[3] for r in sample if r[2] >= hi_cut]
        if lo and hi:
            boots.append((statistics.fmean(hi) - statistics.fmean(lo)) * 100)
    boots.sort()
    ci = [round(boots[int(.025 * len(boots))], 2), round(boots[int(.975 * len(boots)) - 1], 2)] if boots else None
    if ci and ci[1] < 0:
        verdict, summary = "supports", (f"Yes, so far. Where the most competing homes finished (top fifth), new-build prices over the next year did "
                                        f"{abs(gap):.1f} points worse against local resales than where the fewest did (95% range {ci[0]} to {ci[1]}).")
    elif ci and ci[0] > 0:
        verdict, summary = "contradicts", (f"No. Where the most competing homes finished, new-build prices did {gap:.1f} points better against local "
                                           f"resales, the opposite of what Exit assumes (95% range {ci[0]} to {ci[1]}). Treat Exit reads with care.")
    else:
        verdict, summary = "inconclusive", (f"Not clearly. The top fifth by competing supply did {gap:+.1f} points against local resales compared with "
                                            f"the bottom fifth, but the 95% range ({ci[0] if ci else '?'} to {ci[1] if ci else '?'}) includes no effect.")
    res = {"generated": dt.date.today().isoformat(), "years": f"{yrs[0]}–{yrs[-1] + 1}", "n": len(rows), "sectors": len({r[1] for r in rows}),
           "spearman": round(rho, 3), "fifths": fifths, "gap_pts": round(gap, 2), "ci95": ci, "verdict": verdict, "summary": summary,
           "method": "Pressure = homes completed within 1.5 km in a year (GLA, schemes of 10+ homes, all tenures) per new-build sale "
                     "registered within 1.5 km the year before (HM Land Registry). Outcome = change in median new-build price over the "
                     "next year minus change in median resale price, same area. Interval resampled by year; nearby sectors overlap."}
    OUT.write_text(json.dumps(res, separators=(",", ":"), ensure_ascii=False))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
