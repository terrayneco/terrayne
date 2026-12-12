"""New-build home sales in London by postcode sector, from HM Land Registry Price Paid Data (open, no key).

For each postcode sector (e.g. "CR0 1"): new-build sales and median price in the 12 months ending six months before the latest recorded sale (recent new-build sales are registered late),
the same for the 12 months before, and the median resale price nearby for the new-build premium. Standard
sales only (category A). Writes data/newbuild.json, shown in the neighbourhood panel (assets/site.js). Run weekly
by sitedata.yml. Land Registry records sales a few weeks to months after completion, so recent months are thin.
"""
import csv, json, sys, statistics, datetime as dt, pathlib, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache"
LAG = 183  # days
BASE = "http://prod.publicdata.landregistry.gov.uk.s3-website-eu-west-1.amazonaws.com"


def fetch(y):
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"pp-{y}.csv"
    if not f.exists() or (y == dt.date.today().year and (dt.datetime.now().timestamp() - f.stat().st_mtime) > 5 * 86400):
        req = urllib.request.Request(f"{BASE}/pp-{y}.csv", headers={"User-Agent": "terrayne.co data bot"})
        with urllib.request.urlopen(req, timeout=900) as r, open(f, "wb") as o:
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                o.write(b)
    return f


def main():
    today = dt.date.today()
    early = today - dt.timedelta(days=1000)
    rows, latest = [], dt.date(1900, 1, 1)
    for y in sorted({early.year, early.year + 1, today.year}):
        try:
            f = fetch(y)
        except Exception as e:  # noqa: BLE001
            print(f"pp-{y}: {e}", file=sys.stderr)
            continue
        for r in csv.reader(open(f, encoding="latin-1")):
            if len(r) < 15 or r[13] != "GREATER LONDON" or r[14] != "A" or r[4] == "O" or not r[3].strip():
                continue
            d = dt.date.fromisoformat(r[2][:10])
            if d < early:
                continue
            latest = max(latest, d)
            pc = r[3].upper().strip()
            rows.append((pc[:-2].strip(), int(r[1]), d, r[5] == "Y"))
    if not rows:
        raise SystemExit("no sales read")
    # New-build sales reach the register months after completion (first registrations are slow), so the latest
    # months are badly incomplete. Use the 12 months ending LAG days before the latest recorded sale.
    end = latest - dt.timedelta(days=LAG)
    cut1, cut0 = end - dt.timedelta(days=365), end - dt.timedelta(days=730)
    acc = {}
    for sec, pr, d, nb in rows:
        if d <= cut0 or d > end:
            continue
        a = acc.setdefault(sec, ([], [], []))
        if nb:
            a[0 if d > cut1 else 1].append(pr)
        elif d > cut1:
            a[2].append(pr)
    med = lambda v: int(statistics.median(v)) if v else None  # noqa: E731
    out, ln = {}, ([], [], [])
    for sec, (n1, n0, re1) in acc.items():
        for i, v in enumerate((n1, n0, re1)):
            ln[i].extend(v)
        if n1 or n0:
            # [new-build sales over the two years, their median, resales in the later year, resale median]
            # (no year-on-year trend: late registration makes the later year look weaker than it is)
            out[sec] = [len(n1) + len(n0), med(n1 + n0), len(re1), med(re1)]
    london = {"n24": len(ln[0]) + len(ln[1]), "med24": med(ln[0] + ln[1]), "resale_med": med(ln[2])}
    (ROOT / "data" / "newbuild.json").write_text(json.dumps({"generated": today.isoformat(), "latest_sale": latest.isoformat(),
        "window": f"{(cut0 + dt.timedelta(days=1)).isoformat()} to {end.isoformat()}", "source": "HM Land Registry Price Paid Data",
        "london": london, "sectors": out}, separators=(",", ":")))
    print(json.dumps({"sectors": len(out), "latest": latest.isoformat(), "london": london}))


if __name__ == "__main__":
    main()
