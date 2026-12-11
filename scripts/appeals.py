"""Planning appeals in London, from the Planning Inspectorate Casework Database (GOV.UK, Open Government Licence).

Downloads the current casework file (decisions in the last 5 years) and the older file (5-10 years), finds the
latest versions on the GOV.UK publication page, keeps planning appeals decided by the Inspectorate for London
planning authorities, and writes public data/appeals.json:
- per borough: planning appeals decided in the last 3 years, share allowed, and the same for schemes of 10+ homes
  (major housing), plus the median weeks from appeal start to decision;
- London totals by year;
- recent decisions on schemes of 10+ homes (site, homes, decision, date, council reference, appellant company).
Run weekly by .github/workflows/sitedata.yml. Needs pandas + openpyxl.
"""
import io, json, re, sys, datetime as dt, urllib.request, pathlib
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
UA = {"User-Agent": "terrayne.co data bot (hello@terrayne.co)"}
PAGE = "https://www.gov.uk/api/content/government/publications/planning-inspectorate-appeals-database"
BOROUGHS = ["Barking and Dagenham", "Barnet", "Bexley", "Brent", "Bromley", "Camden", "City of London", "Croydon", "Ealing",
            "Enfield", "Greenwich", "Hackney", "Hammersmith and Fulham", "Haringey", "Harrow", "Havering", "Hillingdon",
            "Hounslow", "Islington", "Kensington and Chelsea", "Kingston upon Thames", "Lambeth", "Lewisham", "Merton", "Newham",
            "Redbridge", "Richmond upon Thames", "Southwark", "Sutton", "Tower Hamlets", "Waltham Forest", "Wandsworth",
            "Westminster", "London Legacy Development Corporation", "Old Oak and Park Royal Development Corporation"]


def fetch(u, timeout=300):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=timeout) as r:
        return r.read()


def borough(name):
    n = str(name or "").replace("&", "and")
    for b in BOROUGHS:
        if re.search(r"\b" + re.escape(b) + r"\b", n, re.I):
            return b
    if re.search(r"\bKingston\b", n, re.I) and not re.search(r"hull", n, re.I):
        return "Kingston upon Thames"
    if re.search(r"\bRichmond\b", n, re.I) and re.search(r"thames|london", n, re.I):
        return "Richmond upon Thames"
    return None


def main():
    page = json.loads(fetch(PAGE))
    urls = [a["url"] for a in page["details"]["attachments"] if str(a.get("url", "")).lower().endswith(".xlsx")]
    print("files:", urls, file=sys.stderr)
    frames = []
    for u in urls:
        x = pd.ExcelFile(io.BytesIO(fetch(u)))
        sheet = next((s for s in x.sheet_names if "data" in s.lower()), x.sheet_names[0])
        frames.append(pd.read_excel(x, sheet_name=sheet))
    df = pd.concat(frames, ignore_index=True)
    df.columns = [str(c).strip() for c in df.columns]
    df["borough"] = df["LPA Name"].map(borough)
    df = df[df["borough"].notna()]
    df = df[df["Type of Casework"].astype(str).str.contains("Planning Appeal", case=False)]
    df["decided"] = pd.to_datetime(df["Decision Date"], errors="coerce")
    df["start"] = pd.to_datetime(df["Start Date"], errors="coerce")
    df = df[df["decided"].notna()].drop_duplicates("Case Number")
    dec = df["Decision"].astype(str).str.lower()
    df["allowed"] = dec.str.contains("allowed") & ~dec.str.contains("dismiss")
    df["outcome"] = dec.str.contains("allowed|dismissed|split")
    df = df[df["outcome"]]
    df["homes"] = pd.to_numeric(df["Number of Residences"], errors="coerce").fillna(0)
    df["weeks"] = (df["decided"] - df["start"]).dt.days / 7
    today = pd.Timestamp(dt.date.today())
    recent = df[df["decided"] >= today - pd.DateOffset(years=3)]

    def stats(d):
        m = d[d["homes"] >= 10]
        return {"appeals": int(len(d)), "allowed": round(float(d["allowed"].mean()), 3) if len(d) else None,
                "major_housing": int(len(m)), "major_allowed": round(float(m["allowed"].mean()), 3) if len(m) >= 3 else None,
                "median_weeks": round(float(d["weeks"].median()), 1) if d["weeks"].notna().any() else None}

    boroughs = {b: stats(g) for b, g in recent.groupby("borough")}
    years = {}
    for y, g in df.groupby(df["decided"].dt.year):
        m = g[g["homes"] >= 10]
        years[int(y)] = {"appeals": int(len(g)), "allowed": round(float(g["allowed"].mean()), 3),
                         "major_housing": int(len(m)), "major_allowed": round(float(m["allowed"].mean()), 3) if len(m) else None}
    big = recent[recent["homes"] >= 10].sort_values("decided", ascending=False)
    rows = []
    for _, r in big.head(120).iterrows():
        rows.append({"borough": r["borough"], "site": str(r.get("Site Address") or "")[:120], "homes": int(r["homes"]),
                     "decision": str(r["Decision"]), "allowed": bool(r["allowed"]), "date": r["decided"].date().isoformat(),
                     "ref": str(r.get("LPA Application Reference") or "").strip(), "case": str(r["Case Number"]),
                     "appellant": str(r.get("Appellant") or "")[:80] if re.search(r"ltd|limited|plc|llp|homes|developments|group|trust|association|council|properties|estates", str(r.get("Appellant") or ""), re.I) else "",
                     "procedure": str(r.get("Procedure") or "")})
    co = re.compile(r"\b(ltd|limited|plc|llp|homes|developments?|group|properties|estates|investments?|housing|regeneration)\b", re.I)
    apps = {}
    for _, r in df[(df["homes"] >= 5)].iterrows():
        nm = re.sub(r"\s+", " ", str(r.get("Appellant") or "")).strip()
        if not nm or nm.lower() == "nan" or not co.search(nm):
            continue
        a = apps.setdefault(nm.upper(), {"name": nm, "appeals": 0, "allowed": 0, "homes": 0, "boroughs": set(), "last": ""})
        a["appeals"] += 1
        a["allowed"] += int(r["allowed"])
        a["homes"] += int(r["homes"])
        a["boroughs"].add(r["borough"])
        a["last"] = max(a["last"], r["decided"].date().isoformat())
    appellants = sorted(({**a, "boroughs": sorted(a["boroughs"])} for a in apps.values()), key=lambda a: -a["homes"])[:300]
    out = {"generated": dt.date.today().isoformat(), "source": "Planning Inspectorate Casework Database (GOV.UK)",
           "window": "last 3 years", "london": stats(recent), "boroughs": boroughs, "years": years, "recent_major": rows, "appellants": appellants,
           }
    refs = {f'{r["borough"]}|{str(r.get("LPA Application Reference") or "").strip()}': [int(r["allowed"]), r["decided"].date().isoformat()]
                    for _, r in df.iterrows() if str(r.get("LPA Application Reference") or "").strip()}
    (ROOT / "data" / "appeals.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    # every London appeal decided, keyed borough|council reference, so live.py and pages can join on it
    (ROOT / "data" / "appeals-refs.json").write_text(json.dumps(refs, separators=(",", ":")))
    print(json.dumps({"london": out["london"], "years": years, "boroughs": len(boroughs), "major_rows": len(rows), "refs": len(refs)}, indent=1))


if __name__ == "__main__":
    main()
