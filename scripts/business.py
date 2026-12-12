"""New businesses by London postcode sector, from the Companies House free bulk download (BasicCompanyData).

Counts companies registered in each London postcode sector (e.g. "SE1 7") whose incorporation date is in the last 12
months, the 12 months before, and all live companies. Addresses with more than AGENT_LIMIT companies are skipped:
those are formation agents, accountants and virtual offices, not real business activity.
Writes public data/business.json; assets/site.js shows the postcode's sector. Run weekly by sitedata.yml (the file
changes monthly). Companies House data, Open Government Licence.
"""
import csv, io, json, re, sys, zipfile, datetime as dt, urllib.request, pathlib, collections

ROOT = pathlib.Path(__file__).resolve().parent.parent
UA = {"User-Agent": "terrayne.co data bot (hello@terrayne.co)"}
LONDON = re.compile(r"^(E|EC|N|NW|SE|SW|W|WC|BR|CR|DA|EN|HA|IG|KT|RM|SM|TW|UB)\d")
AGENT_LIMIT = 150


def main():
    page = urllib.request.urlopen(urllib.request.Request("https://download.companieshouse.gov.uk/en_output.html", headers=UA), timeout=120).read().decode("utf-8", "replace")
    files = sorted(set(re.findall(r'href="(BasicCompanyDataAsOneFile-[\d-]+\.zip)"', page)))
    if not files:
        raise SystemExit("no bulk file link found")
    url = "https://download.companieshouse.gov.uk/" + files[-1]
    print("downloading", url, file=sys.stderr)
    path = ROOT / ".cache" / "ch.zip"
    path.parent.mkdir(exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=1800) as r, open(path, "wb") as f:
        while True:
            b = r.read(1 << 22)
            if not b:
                break
            f.write(b)
    z = zipfile.ZipFile(path)
    today = dt.date.today()
    y1, y2 = today - dt.timedelta(days=365), today - dt.timedelta(days=730)
    by_addr = collections.Counter()
    rows = []
    with z.open(z.namelist()[0]) as fh:
        rd = csv.reader(io.TextIOWrapper(fh, encoding="utf-8", errors="replace"))
        head = [h.strip() for h in next(rd)]
        ipc, ist, iinc, ia1 = head.index("RegAddress.PostCode"), head.index("CompanyStatus"), head.index("IncorporationDate"), head.index("RegAddress.AddressLine1")
        top = max(ipc, ist, iinc, ia1)
        for r in rd:
            if len(r) <= top:
                continue
            pc = r[ipc].strip().upper()
            if not LONDON.match(pc) or " " not in pc or r[ist] != "Active":
                continue
            key = (pc, r[ia1].strip().upper()[:40])
            by_addr[key] += 1
            try:
                inc = dt.datetime.strptime(r[iinc], "%d/%m/%Y").date()
            except ValueError:
                inc = None
            rows.append((key, pc[:-2].strip(), inc))
    path.unlink()
    sectors = {}
    skipped = 0
    for key, sec, inc in rows:
        if by_addr[key] > AGENT_LIMIT:
            skipped += 1
            continue
        s = sectors.setdefault(sec, [0, 0, 0])
        s[0] += 1
        if inc and inc >= y1:
            s[1] += 1
        elif inc and inc >= y2:
            s[2] += 1
    tot = [sum(v[i] for v in sectors.values()) for i in range(3)]
    (ROOT / "data" / "business.json").write_text(json.dumps({"generated": today.isoformat(), "file": files[-1], "fields": ["live", "new_12m", "new_prev_12m"],
        "london": tot, "skipped_agent_addresses": skipped, "sectors": sectors}, separators=(",", ":")))
    print(json.dumps({"sectors": len(sectors), "london": tot, "skipped": skipped}))


if __name__ == "__main__":
    main()
