#!/usr/bin/env python3
"""Construction costs and private rents, from the ONS, for Timeline, Monitor, Supply Outlook, Exit and borough pages.

  python3 scripts/markets.py [--probe]

  - Construction output price indices (OPIs), new housing: how fast building costs are rising. Used to add build-cost
    inflation to the cost of delay (Timeline calculator, Timeline Report, Monitor stress test).
  - Price Index of Private Rents (PIPR): average private rent and its annual change by London borough. Used on borough
    pages, Supply Outlook and Exit Intelligence (build-to-rent), and in the neighbourhood panel.
Finds the newest file on each ONS dataset page itself. Writes public data/markets.json. Official statistics, Open
Government Licence v3.0. PIPR is "official statistics in development": shown with that label.
"""
import io, json, re, sys, pathlib, datetime as dt, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
UA = {"User-Agent": "Terrayne/1.0 (+https://terrayne.co)"}
PAGES = {"opi": "https://www.ons.gov.uk/businessindustryandtrade/constructionindustry/datasets/interimconstructionoutputpriceindices",
         "pipr": "https://www.ons.gov.uk/economy/inflationandpriceindices/datasets/priceindexofprivaterentsukmonthlypricestatistics"}


def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120) as r:
        return r.read()


def latest(page):
    html = get(page).decode("utf-8", "replace")
    m = re.findall(r'href="(/file\?uri=[^"]+\.xlsx?)"', html)
    if not m:
        raise RuntimeError(f"no file link on {page}")
    cur = [x for x in m if "/current/" in x]  # the current edition, not a dated older one
    return "https://www.ons.gov.uk" + (cur or m)[0].replace("&amp;", "&")


def probe():
    import pandas as pd
    for k, p in PAGES.items():
        u = latest(p)
        print("==", k, u)
        x = pd.read_excel(io.BytesIO(get(u)), sheet_name=None, header=None)
        for name, df in x.items():
            print("-- sheet", name, df.shape)
            print(df.head(14).to_string(max_cols=14, max_colwidth=28))


def num(v):
    try:
        f = float(v)
        return None if f != f else f
    except (TypeError, ValueError):
        return None


MON = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}


def opi(out):
    """New housing construction prices (ONS OPI, 2015=100), monthly: level, 12-month change, 3-year average yearly rise."""
    import pandas as pd
    u = latest(PAGES["opi"])
    out["sources"]["opi"] = u
    x = pd.read_excel(io.BytesIO(get(u)), sheet_name="New work", header=None)
    hdr = [str(v) for v in x.iloc[4]]
    ci = next(i for i, h in enumerate(hdr) if h.startswith("Housing") and "index" in h.lower())
    rows, year = [], None
    for _, r in x.iloc[5:].iterrows():
        t = str(r[0]).strip()
        m = re.match(r"^(\d{4})\s+([A-Z][a-z]{2})$", t)
        if m:
            year, mon = int(m.group(1)), MON.get(m.group(2))
        elif t in MON and year:
            mon = MON[t]
        else:
            continue
        v = num(r[ci])
        if v is not None and mon:
            rows.append((f"{year}-{mon:02d}", v))
    rows.sort()
    last, v = rows[-1]
    by = dict(rows)
    def ago(k):
        y, m = map(int, last.split("-"))
        y, m = (y - (k // 12), m - (k % 12)) if m > k % 12 else (y - k // 12 - 1, m + 12 - k % 12)
        return by.get(f"{y}-{m:02d}")
    a12, a36 = ago(12), ago(36)
    out["build_costs"] = {"series": "ONS construction output price index, new housing (public and private), 2015=100",
                          "latest": last, "index": round(v, 1),
                          "change_12m_pct": round((v / a12 - 1) * 100, 1) if a12 else None,
                          "yearly_avg_3y_pct": round(((v / a36) ** (1 / 3) - 1) * 100, 1) if a36 else None,
                          "history": [[k, round(x, 1)] for k, x in rows[-60:]],
                          "note": "UK-wide prices for new housing work. Used to add build-cost inflation to the cost of delay; it is a national figure, not a quote for any scheme."}


def pipr(out):
    """Average private rent and annual change by London borough (ONS Price Index of Private Rents)."""
    import pandas as pd
    sys.path.insert(0, str(ROOT / "scripts"))
    from official import name
    u = latest(PAGES["pipr"])
    out["sources"]["pipr"] = u
    x = pd.read_excel(io.BytesIO(get(u)), sheet_name="Table 1", header=2)
    x.columns = [str(c).strip() for c in x.columns]
    want = {"rent": "Rental price", "change": "Annual change", "one": "Rental price one bed", "two": "Rental price two bed",
            "three": "Rental price three bed", "flat": "Rental price flat maisonette"}
    cols = {k: c for k, c in want.items() if c in x.columns}
    x = x[x["Area code"].astype(str).str.match(r"^E09\d{6}$|^E12000007$")]
    x["Time period"] = pd.to_datetime(x["Time period"], errors="coerce")
    latest_t = x["Time period"].max()
    out["rents"] = {"month": latest_t.strftime("%Y-%m"), "boroughs": {}, "london": None,
                    "note": "ONS Price Index of Private Rents, official statistics in development: average monthly rent paid on new and existing tenancies, and its change on a year earlier."}
    for code, g in x.groupby("Area code"):
        g = g.sort_values("Time period")
        r = g.iloc[-1]
        row = {k: (round(num(r[c]), 1) if k == "change" else (round(num(r[c])) if num(r[c]) is not None else None)) for k, c in cols.items()}
        hist = [[t.strftime("%Y-%m"), round(num(v))] for t, v in zip(g["Time period"], g[cols["rent"]]) if num(v) is not None][-36:]
        row["history"] = hist
        if code == "E12000007":
            out["rents"]["london"] = row
        else:
            out["rents"]["boroughs"][name(r["Area name"])] = row


def main():
    out = {"generated": dt.date.today().isoformat(), "sources": {}, "errors": []}
    for f in (opi, pipr):
        try:
            f(out)
        except Exception as e:  # noqa: BLE001
            out["errors"].append(f"{f.__name__}: {type(e).__name__}: {e}")
            print(f.__name__, "failed:", e, file=sys.stderr)
    p = ROOT / "data" / "markets.json"
    if not out.get("build_costs") and not out.get("rents") and p.exists():
        print("nothing new; keeping the old file", file=sys.stderr)
        return
    old = json.loads(p.read_text()) if p.exists() else {}
    for k in ("build_costs", "rents"):  # keep the last good part if one source failed
        if k not in out and k in old:
            out[k] = old[k]
    p.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False))
    bc, rn = out.get("build_costs") or {}, out.get("rents") or {}
    print(f"build costs {bc.get('latest')}: {bc.get('change_12m_pct')}% a year (3-year avg {bc.get('yearly_avg_3y_pct')}%); "
          f"rents {rn.get('month')}: {len(rn.get('boroughs', {}))} boroughs, London {(rn.get('london') or {}).get('rent')}", file=sys.stderr)


if __name__ == "__main__":
    if "--probe" in sys.argv:
        probe()
    else:
        main()
