"""GLA affordable housing programme: homes started and completed by London borough and financial year.

Source: GLA Housing Starts on Site and Completions (London Datastore, dataset 2o8xd), Table 2 by local authority.
Finds the newest spreadsheet in the dataset via the data.gov.uk CKAN mirror, falls back to the known file.
Writes public data/affordable.json; shown on /signals/. Run weekly by .github/workflows/sitedata.yml.
"""
import io, json, re, sys, datetime as dt, urllib.request, pathlib
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
UA = {"User-Agent": "terrayne.co data bot (hello@terrayne.co)"}
FALLBACK = "https://data.london.gov.uk/download/2o8xd/0ff48fbb-5119-4af1-9692-d0fa57093371/Affordable%20Housing%20Starts%20and%20Completions%20-%20end%20of%20March%202025.xlsx"


def fetch(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300) as r:
        return r.read()


def num(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0


def main():
    url = FALLBACK
    try:
        d = json.loads(fetch("https://ckan.publishing.service.gov.uk/api/3/action/package_search?rows=3&q=GLA%20Affordable%20Housing%20Programme%20Outturn"))
        for p in d["result"]["results"]:
            xs = [r["url"] for r in p.get("resources", []) if str(r.get("url", "")).lower().endswith(".xlsx") and "rest of england" not in r["url"].lower()]
            if xs and "2o8xd" in xs[0]:
                url = xs[0]
                break
    except Exception as e:  # noqa: BLE001
        print("CKAN lookup failed, using fallback:", e, file=sys.stderr)
    x = pd.ExcelFile(io.BytesIO(fetch(url)))
    sheet = next(s for s in x.sheet_names if "by la" in s.lower() or "local authority" in s.lower())
    df = pd.read_excel(x, sheet_name=sheet, header=None)
    years, year = {}, None
    for _, r in df.iterrows():
        c0, c1 = str(r.iloc[0]).strip(), str(r.iloc[1]).strip()
        if re.fullmatch(r"\d{4}-\d{2}", c0):
            year = c0
            continue
        if year and c0.startswith("E09"):
            years.setdefault(year, {})[c1] = {"starts": num(r.iloc[7]), "social_starts": num(r.iloc[3]), "completions": num(r.iloc[15]),
                                              "social_completions": num(r.iloc[11]), "all_starts": num(r.iloc[9]), "all_completions": num(r.iloc[17])}
    if not years:
        print("No years parsed; not writing", file=sys.stderr)
        sys.exit(1)
    london = {y: {k: sum(b[k] for b in v.values()) for k in ("starts", "social_starts", "completions", "social_completions")} for y, v in years.items()}
    (ROOT / "data" / "affordable.json").write_text(json.dumps({"generated": dt.date.today().isoformat(), "source": "GLA Housing Starts on Site and Completions (London Datastore)",
                                                               "file": url, "london": london, "boroughs": years}, separators=(",", ":")))
    print(json.dumps({"years": sorted(years), "latest": london[sorted(years)[-1]]}))


if __name__ == "__main__":
    main()
