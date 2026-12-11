"""Energy ratings of London's commercial buildings, from the GOV.UK "Get energy performance of buildings data" API.

Needs a bearer token (GitHub secret EPC_API_KEY). For each London council it reads non-domestic EPCs lodged in the last
five years, keeps the latest certificate per building (UPRN, or address + postcode), and counts by postcode sector
(e.g. "EC3M 7") how many are rated A–C, D, E and F–G. Commercial buildings rated F or G can't be newly let under the
minimum energy efficiency standards, so a high share marks offices and shops likely to be refurbished, sold or
converted (often office-to-home, Class MA). Writes public data/epc.json; assets/site.js shows the postcode's sector.
Run weekly by .github/workflows/sitedata.yml.
"""
import json, os, sys, time, datetime as dt, urllib.request, urllib.error, urllib.parse, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
API = "https://api.get-energy-performance-data.communities.gov.uk/api/non-domestic/search"
COUNCILS = ["Barking and Dagenham", "Barnet", "Bexley", "Brent", "Bromley", "Camden", "City of London", "Croydon", "Ealing", "Enfield",
            "Greenwich", "Hackney", "Hammersmith and Fulham", "Haringey", "Harrow", "Havering", "Hillingdon", "Hounslow", "Islington",
            "Kensington and Chelsea", "Kingston upon Thames", "Lambeth", "Lewisham", "Merton", "Newham", "Redbridge",
            "Richmond upon Thames", "Southwark", "Sutton", "Tower Hamlets", "Waltham Forest", "Wandsworth", "Westminster"]


def main():
    tok = os.environ.get("EPC_TOKEN") or os.environ.get("EPC_API_KEY")
    if not tok:
        print("No EPC token; skipping", file=sys.stderr)
        return
    hdr = {"Authorization": "Bearer " + tok, "Accept": "application/json", "User-Agent": "terrayne.co data bot (hello@terrayne.co)"}

    def get(params):
        url = API + "?" + urllib.parse.urlencode(params, doseq=True)
        for i in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=120) as r:
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return {"data": [], "pagination": {}}
                if e.code == 400:
                    body = e.read(300).decode("utf-8", "replace")
                    print(f"400 for {params}: {body}", file=sys.stderr)
                    if params.get("page_size", 0) > 100:
                        params = {**params, "page_size": params["page_size"] // 5}
                        url = API + "?" + urllib.parse.urlencode(params, doseq=True)
                        continue
                    return {"data": [], "pagination": {}}
                if e.code == 429:
                    time.sleep(int(e.headers.get("Retry-After") or 30))
                    continue
                if i == 3:
                    raise
                time.sleep(5)
            except Exception:  # noqa: BLE001
                if i == 3:
                    raise
                time.sleep(5)

    today = dt.date.today()
    latest = {}
    for council in COUNCILS:
        n = 0
        for y in range(5):
            a, b = today - dt.timedelta(days=365 * (y + 1)), today - dt.timedelta(days=365 * y)
            page = 1
            while True:
                d = get({"date_start": a.isoformat(), "date_end": b.isoformat(), "council[]": council, "page_size": 1000, "page": page})
                for c in d.get("data", []):
                    k = c.get("uprn") or f'{c.get("addressLine1")}|{c.get("addressLine2")}|{c.get("postcode")}'
                    if k not in latest or (c.get("registrationDate") or "") > latest[k][0]:
                        latest[k] = (c.get("registrationDate") or "", c.get("postcode") or "", c.get("currentEnergyEfficiencyBand") or "", council)
                    n += 1
                p = d.get("pagination") or {}
                if not p.get("nextPage") or page >= 200:
                    break
                page += 1
                time.sleep(0.4)
        print(f"{council}: {n} certificates", file=sys.stderr)
    sectors = {}
    for _, (date, pc, band, council) in latest.items():
        pc = pc.upper().strip()
        if " " not in pc or not band:
            continue
        sec = pc[:-2].strip()
        s = sectors.setdefault(sec, {"n": 0, "ac": 0, "d": 0, "e": 0, "fg": 0})
        s["n"] += 1
        s["ac" if band[0] in "ABC" or band.startswith("A+") else "d" if band[0] == "D" else "e" if band[0] == "E" else "fg"] += 1
    if len(sectors) < 200:
        print(f"Only {len(sectors)} sectors; not writing", file=sys.stderr)
        return
    tot = {k: sum(s[k] for s in sectors.values()) for k in ("n", "ac", "d", "e", "fg")}
    (ROOT / "data" / "epc.json").write_text(json.dumps({"generated": today.isoformat(), "years": 5,
        "source": "Get energy performance of buildings data (MHCLG), non-domestic EPCs", "london": tot, "sectors": sectors}, separators=(",", ":")))
    print(json.dumps({"buildings": len(latest), "sectors": len(sectors), "london": tot}))


if __name__ == "__main__":
    main()
