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
    return "https://www.ons.gov.uk" + m[0].replace("&amp;", "&")


def probe():
    import pandas as pd
    for k, p in PAGES.items():
        u = latest(p)
        print("==", k, u)
        x = pd.read_excel(io.BytesIO(get(u)), sheet_name=None, header=None)
        for name, df in x.items():
            print("-- sheet", name, df.shape)
            print(df.head(14).to_string(max_cols=14, max_colwidth=28))


if __name__ == "__main__":
    if "--probe" in sys.argv:
        probe()
