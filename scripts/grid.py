"""Electricity network capacity near London sites, from UK Power Networks open data (needs UKPN_API_KEY).

Reads the Long Term Development Statement capacity heatmap (ukpn-capacity-heatmap): one row per substation with its
location and demand and generation headroom. Keeps substations in Greater London and writes public data/grid.json:
[{name, voltage, lat, lon, demand headroom (MVA), generation headroom (MVA), RAG colour}] plus the build date.
assets/site.js shows the nearest substations and their demand headroom for any postcode.
Run weekly by .github/workflows/sitedata.yml. Data © UK Power Networks, shared under its open data licence.
"""
import json, os, sys, datetime as dt, urllib.request, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
UA = {"User-Agent": "terrayne.co data bot (hello@terrayne.co)"}
W, S, E, N = -0.52, 51.28, 0.34, 51.70
DS = "ukpn-capacity-heatmap"


def fetch(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300) as r:
        return r.read()


def num(v):
    try:
        return round(float(v), 1)
    except (TypeError, ValueError):
        return None


def main():
    k = os.environ.get("UKPN_API_KEY")
    if not k:
        print("UKPN_API_KEY missing; skipping grid layer", file=sys.stderr)
        return
    rows = json.loads(fetch(f"https://ukpowernetworks.opendatasoft.com/api/explore/v2.1/catalog/datasets/{DS}/exports/json?apikey={k}"))
    print(f"{DS}: {len(rows)} rows; fields {sorted(rows[0].keys()) if rows else []}", file=sys.stderr)
    if rows:
        print("sample:", json.dumps(rows[0])[:900], file=sys.stderr)
    keys = sorted(rows[0].keys()) if rows else []
    name_k = next((c for c in keys if c.lower() in ("substation", "substation_name", "sitename", "site_name", "name", "substationname")), None) \
        or next((c for c in keys if "name" in c.lower()), None)
    volt_k = next((c for c in keys if "voltage" in c.lower()), None)
    dem_k = "demandavailablecapacity" if "demandavailablecapacity" in keys else next((c for c in keys if "demand" in c.lower() and ("headroom" in c.lower() or "available" in c.lower())), None)
    gen_k = "generationavailablecapacity" if "generationavailablecapacity" in keys else next((c for c in keys if "gen" in c.lower() and ("headroom" in c.lower() or "available" in c.lower())), None)
    rag_k = "demandconstraint" if "demandconstraint" in keys else next((c for c in keys if "rag" in c.lower() or "colour" in c.lower()), None)
    volt_k = "voltages" if "voltages" in keys else volt_k
    geo_k = next((c for c in keys if c.lower() in ("geopoint", "geo_point_2d", "location", "spatial_coordinates", "geo_point", "coordinates")), None)
    out = []
    for r in rows:
        g = r.get(geo_k) if geo_k else None
        lat = lon = None
        if isinstance(g, dict):
            lat, lon = g.get("lat"), g.get("lon")
        elif isinstance(g, str) and "," in g:
            lat, lon = (float(x) for x in g.split(",")[:2])
        if lat is None:
            lat, lon = num(r.get("latitude") or r.get("lat")), num(r.get("longitude") or r.get("lon"))
        if lat is None or not (W < lon < E and S < lat < N):
            continue
        out.append({"n": str(r.get(name_k) or "")[:60], "v": (f'{r.get(volt_k):g} kV' if isinstance(r.get(volt_k), (int, float)) else str(r.get(volt_k) or "")), "t": str(r.get("type") or ""), "lat": round(lat, 5), "lon": round(lon, 5),
                    "d": num(r.get(dem_k)) if dem_k else None, "g": num(r.get(gen_k)) if gen_k else None,
                    "rag": str(r.get(rag_k) or "") if rag_k else ""})
    if len(out) < 20:
        print(f"Only {len(out)} London substations parsed (fields: name={name_k} demand={dem_k} geo={geo_k}); not writing", file=sys.stderr)
        return
    (ROOT / "data" / "grid.json").write_text(json.dumps({"generated": dt.date.today().isoformat(), "source": "UK Power Networks LTDS capacity heatmap",
                                                         "fields": {"name": name_k, "demand": dem_k, "generation": gen_k, "rag": rag_k},
                                                         "substations": out}, separators=(",", ":")))
    print(json.dumps({"substations": len(out), "demand_field": dem_k}))


if __name__ == "__main__":
    main()
