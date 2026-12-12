"""Borough facts for London, from official open data. Writes public data/borough.json keyed by LAD code.

- Residential land value per hectare (MHCLG Land value estimates for policy appraisal 2023)
- Vacant and long-term vacant homes (MHCLG Live Table 615)
- Households on the council housing waiting list (MHCLG Local Authority Housing Statistics, a1a)
- Population now and in ten years (GLA 2024-based housing-led projections, central)
- House prices: average, 12-month change, new-build average and sales (HM Land Registry UK House Price Index)
- Heat network zoning pilot maps (DESNZ) and the latest Infrastructure Funding Statement link (planning.data.gov.uk)
- London-wide: Bank of England Bank Rate now and a year ago.
Each part is optional: if a source fails it is skipped and listed under "errors". Run weekly by sitedata.yml.
"""
import io, csv, json, re, sys, datetime as dt, urllib.request, pathlib
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
UA = {"User-Agent": "terrayne.co data bot (hello@terrayne.co)"}
LADS = {"E09000001": "City of London", "E09000002": "Barking and Dagenham", "E09000003": "Barnet", "E09000004": "Bexley",
        "E09000005": "Brent", "E09000006": "Bromley", "E09000007": "Camden", "E09000008": "Croydon", "E09000009": "Ealing",
        "E09000010": "Enfield", "E09000011": "Greenwich", "E09000012": "Hackney", "E09000013": "Hammersmith and Fulham",
        "E09000014": "Haringey", "E09000015": "Harrow", "E09000016": "Havering", "E09000017": "Hillingdon", "E09000018": "Hounslow",
        "E09000019": "Islington", "E09000020": "Kensington and Chelsea", "E09000021": "Kingston upon Thames", "E09000022": "Lambeth",
        "E09000023": "Lewisham", "E09000024": "Merton", "E09000025": "Newham", "E09000026": "Redbridge", "E09000027": "Richmond upon Thames",
        "E09000028": "Southwark", "E09000029": "Sutton", "E09000030": "Tower Hamlets", "E09000031": "Waltham Forest",
        "E09000032": "Wandsworth", "E09000033": "Westminster"}
NAME2CODE = {re.sub(r"[^a-z]", "", v.lower()): k for k, v in LADS.items()}


def code_for(name):
    n = re.sub(r"[^a-z]", "", str(name or "").lower().replace("&", "and"))
    n = n.replace("londonborough", "").replace("royalborough", "").replace("cityof", "cityof").replace("council", "")
    for k, c in NAME2CODE.items():
        if n == k or n.endswith(k) or (k in n and len(k) > 5):
            return c
    if "kingston" in n:
        return "E09000021"
    if "richmond" in n:
        return "E09000027"
    return None


def fetch(u, timeout=300):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=timeout) as r:
        return r.read()


def attachments(path):
    return json.loads(fetch("https://www.gov.uk/api/content" + path))["details"]["attachments"]


def num(v):
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None


def main():
    B = {c: {"name": n} for c, n in LADS.items()}
    london, errors = {}, []

    def part(label, fn):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            errors.append(f"{label}: {type(e).__name__} {e}")
            print(f"{label}: FAILED {type(e).__name__} {e}", file=sys.stderr)

    def land_values():
        url = next(a["url"] for a in attachments("/government/publications/land-value-estimates-for-policy-appraisal-2023") if a["url"].endswith(".xlsx"))
        df = pd.read_excel(io.BytesIO(fetch(url)), sheet_name="Residential", header=None)
        hdr = next(i for i in range(15) if any("£/ha" in str(v) for v in df.iloc[i]))
        cols = [str(v) for v in df.iloc[hdr]]
        ci = next(i for i, v in enumerate(cols) if "£/ha" in v)
        n = 0
        for _, r in df.iloc[hdr + 1:].iterrows():
            for v in r.tolist():
                c = code_for(v) if isinstance(v, str) else (str(v) if str(v) in LADS else None)
                if c and num(r.iloc[ci]):
                    B[c]["land_res_ha"] = int(num(r.iloc[ci]))
                    n += 1
                    break
        print("land values:", n, file=sys.stderr)
    part("Land values", land_values)

    def vacants():
        url = next(a["url"] for a in attachments("/government/statistical-data-sets/live-tables-on-dwelling-stock-including-vacants") if "615" in a["url"])
        x = pd.ExcelFile(io.BytesIO(fetch(url)), engine="odf")
        print("vacants sheets:", x.sheet_names, file=sys.stderr)
        yr = lambda v: (re.fullmatch(r"(?:\d{2}/\d{2}/)?(20[0-3]\d)(?:\.0)?", str(v).strip()) or [None, None])[1]
        done = set()
        for sh in x.sheet_names:
            low = sh.lower()
            key = "vacant_long" if "long" in low else "vacant" if ("all" in low or "total" in low or sh == x.sheet_names[0]) else None
            if not key or key in done:
                continue
            df = pd.read_excel(x, sh, header=None)
            best = max(range(min(60, len(df))), key=lambda i: sum(1 for v in df.iloc[i] if yr(v)))
            years = [(i, yr(v)) for i, v in enumerate(df.iloc[best]) if yr(v)]
            if len(years) < 5:
                continue
            last_i, last_y = years[-1]
            n = 0
            for _, r in df.iloc[best + 1:].iterrows():
                c = next((str(v).strip() for v in r.tolist()[:6] if str(v).strip() in LADS), None)
                if c and num(r.iloc[last_i]) is not None and num(r.iloc[last_i]) == num(r.iloc[last_i]):
                    B[c][key] = int(num(r.iloc[last_i]))
                    B[c]["vacant_year"] = last_y
                    n += 1
            if n:
                done.add(key)
            print(f"vacants {sh}: {key} {n} boroughs, year {last_y}", file=sys.stderr)
    part("Vacant homes", vacants)

    def waiting():
        url = next(a["url"] for a in attachments("/government/statistical-data-sets/local-authority-housing-statistics-open-data") if a["url"].endswith(".csv"))
        rows = list(csv.DictReader(io.StringIO(fetch(url).decode("latin-1"))))
        latest = {}
        for r in rows:
            c = r.get("LAD24CD") or r.get("local_authority_code")
            if c in LADS and num(r.get("a1a")) is not None:
                if r["Year"] > latest.get(c, ("", 0))[0]:
                    latest[c] = (r["Year"], int(num(r["a1a"])))
        for c, (y, v) in latest.items():
            B[c]["waiting_list"], B[c]["waiting_year"] = v, y
    part("Waiting lists", waiting)

    def projections():
        x = pd.ExcelFile(io.BytesIO(fetch("https://data.london.gov.uk/download/2zp76/q43/gla_2024_housing_led_central_msoa_la_level.xlsx")))
        df = pd.read_excel(x, "totals")
        df.columns = [str(c).strip() for c in df.columns]
        gc = next(c for c in df.columns if c.lower() in ("gss_code", "la_code", "code", "lad_code", "gss_code_borough"))
        yrs = sorted(int(c) for c in df.columns if re.fullmatch(r"20\d\d", c))
        now, later = dt.date.today().year, dt.date.today().year + 10
        if now in yrs and later in yrs:
            agg = df.groupby(gc)[[str(now), str(later)]].sum()
            for c, r in agg.iterrows():
                if c in LADS:
                    B[c]["pop_now"], B[c]["pop_10y"], B[c]["pop_years"] = int(r[str(now)]), int(r[str(later)]), [now, later]
    part("Population projections", projections)

    def hpi():
        for back in range(0, 4):
            m = (dt.date.today().replace(day=1) - dt.timedelta(days=31 * back))
            url = f"https://publicdata.landregistry.gov.uk/market-trend-data/house-price-index-data/UK-HPI-full-file-{m:%Y-%m}.csv"
            try:
                raw = fetch(url, timeout=600)
                break
            except Exception:  # noqa: BLE001
                raw = None
        if not raw:
            raise RuntimeError("no UK HPI file in the last 4 months")
        df = pd.read_csv(io.BytesIO(raw), low_memory=False)
        df = df[df["AreaCode"].isin(list(LADS) + ["E12000007"])]
        df["Date"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce")
        for code, g in df.sort_values("Date").groupby("AreaCode"):
            r = g.iloc[-1]
            new = g.dropna(subset=["NewPrice"]).iloc[-1] if g["NewPrice"].notna().any() else None
            g = g.dropna(subset=["AveragePrice"])
            if not len(g):
                continue
            r = g.iloc[-1]
            iv = lambda v: int(v) if num(v) is not None and num(v) == num(v) else None
            d = {"price": iv(r["AveragePrice"]), "price_12m": num(r["12m%Change"]) if num(r["12m%Change"]) == num(r["12m%Change"]) else None,
                 "price_month": r["Date"].strftime("%Y-%m"), "sales": iv(r["SalesVolume"])}
            if new is not None:
                d.update({"new_price": iv(new["NewPrice"]), "new_sales": iv(new["NewSalesVolume"]), "new_month": new["Date"].strftime("%Y-%m")})
            (B[code] if code in B else london).update(d)
    part("House prices", hpi)

    def heat():
        for a in attachments("/government/publications/heat-network-zoning-maps"):
            c = code_for(a.get("title", "").replace("Heat network zoning map:", ""))
            if c:
                B[c]["heat_zone_map"] = a["url"]
    part("Heat network zones", heat)

    def ifs():
        orgs = {r["organisation"]: r for r in csv.DictReader(io.StringIO(fetch("https://files.planning.data.gov.uk/organisation-collection/dataset/organisation.csv").decode("utf-8")))}
        rows = list(csv.DictReader(io.StringIO(fetch("https://files.planning.data.gov.uk/dataset/infrastructure-funding-statement.csv").decode("utf-8"))))
        for r in rows:
            o = orgs.get(r.get("organisation") or "") or {}
            c = o.get("statistical-geography") or o.get("local-authority-district") or ""
            if c in LADS and r.get("document-url"):
                if (r.get("period-end-date") or r.get("entry-date") or "") >= B[c].get("ifs_date", ""):
                    B[c]["ifs"], B[c]["ifs_date"] = r["document-url"], (r.get("period-end-date") or r.get("entry-date") or "")
    part("Infrastructure funding statements", ifs)

    def bank_rate():
        raw = fetch("https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01/Jan/2024&Dateto=now"
                    "&SeriesCodes=IUDBEDR&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N").decode("utf-8", "replace").splitlines()[1:]
        pts = [(dt.datetime.strptime(l.split(",")[0], "%d %b %Y").date(), float(l.split(",")[1])) for l in raw if "," in l]
        now = pts[-1]
        ago = min(pts, key=lambda p: abs((p[0] - (now[0] - dt.timedelta(days=365))).days))
        london["bank_rate"], london["bank_rate_date"], london["bank_rate_1y"] = now[1], now[0].isoformat(), ago[1]
    part("Bank Rate", bank_rate)

    (ROOT / "data" / "borough.json").write_text(json.dumps({"generated": dt.date.today().isoformat(), "london": london,
                                                            "boroughs": B, "errors": errors}, ensure_ascii=False, separators=(",", ":")))
    have = {k: sum(1 for b in B.values() if k in b) for k in ("land_res_ha", "vacant", "waiting_list", "pop_now", "price", "heat_zone_map", "ifs")}
    print(json.dumps({"have": have, "london": london, "errors": errors}, indent=1))


if __name__ == "__main__":
    main()
