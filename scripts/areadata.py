"""Neighbourhood facts for every London LSOA (small area of about 1,500 people), for the postcode check and reports.

Sources (all open, Open Government Licence):
- English Indices of Deprivation 2025 (MHCLG, GOV.UK): overall decile and the crime, income, living-environment and
  barriers-to-housing domain deciles (1 = most deprived 10% of England, 10 = least).
- Census 2021 tenure (ONS via Nomis, table TS054): share owned, socially rented and privately rented.
- VOA non-domestic rating stock (GOV.UK): number of office, shop and industrial properties now and ten years ago.

Output: data/area/<LAD code>.json keyed by LSOA 2021 code, plus data/area/index.json. assets/site.js shows them.
Also prints UK Power Networks dataset ids (for the grid capacity layer). Run weekly by .github/workflows/sitedata.yml.
"""
import io, csv, json, os, sys, zipfile, urllib.request, datetime as dt, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "area"
UA = {"User-Agent": "terrayne.co data bot (hello@terrayne.co)"}
IMD_PAGE = "https://www.gov.uk/api/content/government/statistics/english-indices-of-deprivation-2025"
VOA_PAGE = "https://www.gov.uk/api/content/government/statistics/non-domestic-rating-stock-of-properties-march-2026"


def fetch(u, timeout=300):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=timeout) as r:
        return r.read()


def attachments(page):
    return json.loads(fetch(page))["details"]["attachments"]


def main():
    areas, meta, errors = {}, {}, []

    # 1. IMD 2025, file 7 (all ranks, scores, deciles)
    try:
        url = next(a["url"] for a in attachments(IMD_PAGE) if str(a.get("title", "")).startswith("File 7"))
        rows = list(csv.DictReader(io.StringIO(fetch(url).decode("utf-8-sig", "replace"))))
        cols = list(rows[0].keys())
        print("IMD columns:", cols[:12], "...", len(cols), file=sys.stderr)

        def col(*words):
            return next(c for c in cols if all(w.lower() in c.lower() for w in words))
        c_lsoa, c_lad = col("LSOA code"), col("Local Authority District code")
        want = {"imd": col("Index of Multiple Deprivation", "Decile"), "income": col("Income", "Decile"),
                "crime": col("Crime", "Decile"), "env": col("Living Environment", "Decile"),
                "housing": col("Barriers to Housing", "Decile")}
        n = 0
        for r in rows:
            if not r[c_lad].startswith("E09"):
                continue
            a = areas.setdefault(r[c_lsoa], {"lad": r[c_lad]})
            for k, c in want.items():
                try:
                    a[k] = int(float(r[c]))
                except (ValueError, TypeError):
                    pass
            n += 1
        meta["imd"] = {"count": n, "source": "English Indices of Deprivation 2025 (MHCLG)"}
    except Exception as e:  # noqa: BLE001
        errors.append(f"IMD: {type(e).__name__} {e}")
        print("IMD FAILED", e, file=sys.stderr)

    # 2. Census 2021 tenure by LSOA (TS054), London LSOAs via Nomis
    try:
        uid = os.environ.get("NOMIS_UID", "")
        url = ("https://www.nomisweb.co.uk/api/v01/dataset/NM_2072_1.data.csv?geography=2013265927TYPE151"
               "&measures=20100&select=geography_code,c2021_tenure_9_name,obs_value" + (f"&uid={uid}" if uid else ""))
        rows = list(csv.DictReader(io.StringIO(fetch(url).decode("utf-8-sig", "replace"))))
        print("Tenure rows:", len(rows), rows[:3], file=sys.stderr)
        tot = {}
        for r in rows:
            code, cat, v = r["GEOGRAPHY_CODE"], r["C2021_TENURE_9_NAME"].lower(), float(r["OBS_VALUE"] or 0)
            t = tot.setdefault(code, {"all": 0, "own": 0, "social": 0, "private": 0})
            if cat.startswith("total"):
                t["all"] = v
            elif cat.startswith("owned:") or cat.startswith("shared ownership"):
                t["own"] += v
            elif cat.startswith("social rented:"):
                t["social"] += v
            elif cat.startswith("private rented:"):
                t["private"] += v
        for code, t in tot.items():
            if t["all"] and code in areas:
                areas[code].update({"own": round(t["own"] / t["all"] * 100), "social": round(t["social"] / t["all"] * 100),
                                    "prs": round(t["private"] / t["all"] * 100), "hh": int(t["all"])})
        meta["tenure"] = {"count": len(tot), "source": "Census 2021 TS054 via Nomis (ONS)"}
    except Exception as e:  # noqa: BLE001
        errors.append(f"Tenure: {type(e).__name__} {e}")
        print("Tenure FAILED", e, file=sys.stderr)

    # 3. VOA stock of non-domestic properties by LSOA
    try:
        url = next(a["url"] for a in attachments(VOA_PAGE) if "local authority district and m" in str(a.get("title", "")).lower()
                   or "ndr_stock_oa" in str(a.get("url", "")))
        z = zipfile.ZipFile(io.BytesIO(fetch(url)))
        for key, fname in (("off", "SOP_OA_counts_offices.csv"), ("shop", "SOP_OA_counts_retail.csv"), ("ind", "SOP_OA_counts_industry.csv")):
            rows = list(csv.DictReader(io.StringIO(z.read(fname).decode("utf-8-sig", "replace"))))
            years = [c for c in rows[0].keys() if c.isdigit()]
            last, first = years[-1], years[-11] if len(years) >= 11 else years[0]
            n = 0
            for r in rows:
                if r["geography"] != "LSOA" or r["area_code"] not in areas:
                    continue
                v1, v0 = r[last], r[first]
                areas[r["area_code"]][key] = int(v1) if v1.isdigit() else None
                areas[r["area_code"]][key + "0"] = int(v0) if v0.isdigit() else None
                n += 1
            meta[key] = {"count": n, "years": [first, last], "source": "VOA non-domestic rating stock of properties"}
    except Exception as e:  # noqa: BLE001
        errors.append(f"VOA: {type(e).__name__} {e}")
        print("VOA FAILED", e, file=sys.stderr)

    if len(areas) < 4000:
        print(f"Only {len(areas)} London LSOAs; refusing to overwrite data/area", file=sys.stderr)
        sys.exit(1)
    OUT.mkdir(parents=True, exist_ok=True)
    by = {}
    for code, a in areas.items():
        by.setdefault(a.pop("lad"), {})[code] = a
    for lad, d in by.items():
        (OUT / f"{lad}.json").write_text(json.dumps(d, separators=(",", ":")))
    (OUT / "index.json").write_text(json.dumps({"generated": dt.date.today().isoformat(), "lads": sorted(by), "layers": meta,
                                                "errors": errors}, separators=(",", ":")))
    print(json.dumps({"lsoas": len(areas), "lads": len(by), "layers": meta, "errors": errors}, indent=1))

    # UK Power Networks catalogue, printed for building the grid layer
    k = os.environ.get("UKPN_API_KEY")
    if k:
        try:
            for off in (0, 100):
                d = json.loads(fetch(f"https://ukpowernetworks.opendatasoft.com/api/explore/v2.1/catalog/datasets?limit=100&offset={off}&apikey={k}"))
                for r in d.get("results", []):
                    print("UKPN", r.get("dataset_id"), "|", ((r.get("metas") or {}).get("default") or {}).get("title", ""), file=sys.stderr)
        except Exception as e:  # noqa: BLE001
            print("UKPN list failed", e, file=sys.stderr)


if __name__ == "__main__":
    main()
