"""Site data for any London location: planning constraints, designations and public transport access.

Sources (all open, Open Government Licence unless noted):
- planning.data.gov.uk (MHCLG): conservation areas, Article 4 directions, listed buildings, flood risk zones, green belt,
  brownfield land, tree preservation zones, scheduled monuments, registered parks and gardens, air quality management areas.
- London Datastore (GLA): Opportunity Areas, Housing Zones, Central Activities Zone, Strategic Industrial Land.
- TfL PTAL 2015 grid (100 m squares), via the London Datastore.

Output: data/site/<x>_<y>.json, one file per zoom-13 map tile (the same tiling as data/pts/), holding simplified shapes
clipped to the tile, listed buildings and brownfield sites as points, and PTAL grid values. data/site/index.json lists
the layers, counts, sources and the build date. assets/site.js reads these files for the postcode check and reports.

Run by .github/workflows/sitedata.yml (weekly). Needs geopandas, shapely, pyproj.
"""
import io, json, math, re, sys, time, zipfile, urllib.request, urllib.parse, datetime as dt, pathlib

import geopandas as gpd
from shapely.geometry import shape, box
from shapely import make_valid
from pyproj import Transformer

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "site"
UA = {"User-Agent": "terrayne.co data bot (hello@terrayne.co)"}
W, S, E, N = -0.52, 51.28, 0.34, 51.70
BBOX = f"POLYGON(({W} {S},{E} {S},{E} {N},{W} {N},{W} {S}))"
Z = 13

# key: (planning.data dataset, label, kind, simplify tolerance in degrees)
PD = {
    "ca": ("conservation-area", "Conservation area", "poly", 0.00003),
    "a4": ("article-4-direction-area", "Article 4 direction", "poly", 0.00003),
    "fz": ("flood-risk-zone", "Flood zone", "poly", 0.00006),
    "gb": ("green-belt", "Green belt", "poly", 0.00006),
    "tpz": ("tree-preservation-zone", "Tree preservation zone", "poly", 0.00004),
    "sm": ("scheduled-monument", "Scheduled monument", "poly", 0.00002),
    "pg": ("park-and-garden", "Registered park or garden", "poly", 0.00003),
    "aq": ("air-quality-management-area", "Air quality management area", "poly", 0.0001),
    "lb": ("listed-building", "Listed building", "point", 0),
    "bf": ("brownfield-land", "Brownfield land register site", "point", 0),
    "mol": ("metropolitan-open-land", "Metropolitan Open Land", "poly", 0.00004),
    "pv": ("protected-view", "Protected view", "poly", 0.00004),
    "lgs": ("local-green-space", "Local green space", "poly", 0.00003),
    "sssi": ("site-of-special-scientific-interest", "Site of Special Scientific Interest", "poly", 0.00004),
    "lnr": ("local-nature-reserve", "Local nature reserve", "poly", 0.00004),
    "aw": ("ancient-woodland", "Ancient woodland", "poly", 0.00004),
    "har": ("heritage-at-risk", "Heritage at risk", "point", 0),
}
LVMF = "https://data.london.gov.uk/download/2r4o4/34bd1965-6fca-4a37-898a-5ff08c9b586f/Protected_Vistas_ExtensionCLIPPED_region.zip"
LAEI_NO2 = "https://data.london.gov.uk/download/e758q/f9f70e47-5683-4430-86e2-ffa2a50b31b1/LAEI2019-Concentrations-Data-CSV.zip"
STREET = "https://opendata.manage-roadworks.service.gov.uk/activity/{y}/{m:02d}.zip"
GLA = {
    "oa": ("https://data.london.gov.uk/download/2jxjl/ee968643-f5c4-49ff-84d4-ddb68fd46fa5/Opportunity_Areas.gpkg", "Opportunity Area"),
    "hz": ("https://data.london.gov.uk/download/24yxz/3239c52f-0c34-41a3-bf18-1408ee53010f/Housing_Zones.gpkg", "Housing Zone"),
    "caz": ("https://data.london.gov.uk/download/23jxk/0a89db50-b158-4c87-9139-4dd9f887cf15/caz_lp_2021.gpkg", "Central Activities Zone"),
    "sil": ("https://data.london.gov.uk/download/2y5xy/b0616b02-d392-4564-b45a-eeb2945e5df9/Strategic_Industrial_Land.gpkg", "Strategic Industrial Land"),
}
SHLAA = "https://data.london.gov.uk/download/20gq8/k0j/Appendix%20I%20-%20SHLAA%20sites%20with%20capacity.ods"
PTAL_ZIP = "https://data.london.gov.uk/download/24rz6/514d2847-94a8-4b9d-8a70-fdded01719a0/2015%20%20PTALs%20Grid%20Values.zip"


def fetch(url, timeout=180, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                raise
            print(f"  retry {url[:90]}: {e}", file=sys.stderr)
            time.sleep(3 * (i + 1))


def tile_xy(lat, lon):
    n = 2 ** Z
    return int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)


def tile_box(x, y):
    n = 2 ** Z
    lon0, lon1 = x / n * 360 - 180, (x + 1) / n * 360 - 180
    lat0 = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1) / n))))
    lat1 = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    return box(lon0, lat0, lon1, lat1)


def rnd(c):
    return [round(c[0], 5), round(c[1], 5)]


def rings(g):
    """Polygon/MultiPolygon -> list of polygons, each a list of rings of [lon, lat]."""
    out = []
    polys = [g] if g.geom_type == "Polygon" else [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon"]
    for p in polys:
        rs = [[rnd(c) for c in p.exterior.coords]] + [[rnd(c) for c in i.coords] for i in p.interiors]
        if len(rs[0]) >= 4:
            out.append(rs)
    return out


def _pd_box(dataset, wkt, limit):
    feats, offset = [], 0
    while True:
        q = urllib.parse.urlencode({"dataset": dataset, "geometry": wkt, "geometry_relation": "intersects",
                                    "limit": limit, "offset": offset})
        d = json.loads(fetch("https://www.planning.data.gov.uk/entity.geojson?" + q, tries=2))
        fs = d.get("features") or []
        feats += fs
        if len(fs) < limit or offset > 60000:
            return feats
        offset += limit


def pd_features(dataset):
    """Whole London in one query; if the API refuses (big or complex shapes), split London into smaller boxes."""
    try:
        return _pd_box(dataset, BBOX, 500)
    except Exception as e:  # noqa: BLE001
        print(f"  {dataset}: whole-London query failed ({e}); splitting", file=sys.stderr)
    seen, feats, n = set(), [], 6
    for i in range(n):
        for j in range(n):
            w, e_ = W + (E - W) * i / n, W + (E - W) * (i + 1) / n
            s_, nn = S + (N - S) * j / n, S + (N - S) * (j + 1) / n
            wkt = f"POLYGON(({w} {s_},{e_} {s_},{e_} {nn},{w} {nn},{w} {s_}))"
            try:
                fs = _pd_box(dataset, wkt, 100)
            except Exception as ex:  # noqa: BLE001
                print(f"  {dataset} box {i},{j} failed: {ex}", file=sys.stderr)
                continue
            for f in fs:
                k = (f.get("properties") or {}).get("entity")
                if k not in seen:
                    seen.add(k)
                    feats.append(f)
    if not feats:
        raise RuntimeError("no features from any box")
    return feats


def main():
    today = dt.date.today().isoformat()
    tiles, meta, errors = {}, {}, []

    def put(x, y, kind, key, item):
        t = tiles.setdefault(f"{x}_{y}", {})
        t.setdefault(kind, {}).setdefault(key, []).append(item)

    def add_poly(key, label, geom, name, extra=None, tol=0.00003):
        try:
            g = make_valid(geom)
            if tol:
                g = make_valid(g.simplify(tol, preserve_topology=True))
            g = g.buffer(0) if g.geom_type in ("Polygon", "MultiPolygon") else g
        except Exception:  # noqa: BLE001
            return
        if g.is_empty:
            return
        x0, y1 = tile_xy(g.bounds[1], g.bounds[0])
        x1, y0 = tile_xy(g.bounds[3], g.bounds[2])
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                tb = tile_box(x, y)
                try:
                    if not g.intersects(tb):
                        continue
                    part = g.intersection(tb.buffer(0.0005))
                except Exception:  # noqa: BLE001
                    continue
                rs = rings(part) if not part.is_empty else []
                if rs:
                    put(x, y, "poly", key, {"n": name, "g": rs, **(extra or {})})

    # 1. planning.data.gov.uk
    for key, (ds, label, kind, tol) in PD.items():
        try:
            feats = pd_features(ds)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{ds}: {e}")
            print(f"{ds}: FAILED {e}", file=sys.stderr)
            continue
        n = 0
        for f in feats:
            p = f.get("properties") or {}
            if p.get("end-date"):
                continue
            g = f.get("geometry")
            if not g:
                continue
            try:
                geom = shape(g)
            except Exception:  # noqa: BLE001
                continue
            name = (p.get("name") or p.get("reference") or "").strip()[:90]
            if kind == "point":
                c = geom if geom.geom_type == "Point" else geom.representative_point()
                if not (W < c.x < E and S < c.y < N):
                    continue
                x, y = tile_xy(c.y, c.x)
                if key == "lb":
                    item = [round(c.y, 5), round(c.x, 5), (p.get("listed-building-grade") or "").replace("Grade ", ""), name]
                elif key == "har":
                    item = [round(c.y, 5), round(c.x, 5), name]
                else:
                    item = [round(c.y, 5), round(c.x, 5), name, p.get("hectares") or "", p.get("maximum-net-dwellings") or "",
                            p.get("planning-permission-status") or ""]
                put(x, y, "pt", key, item)
            else:
                extra = {}
                if key == "fz":
                    lvl = str(p.get("flood-risk-level") or p.get("flood-risk-type") or "")
                    extra = {"z": lvl}
                    name = ("Flood zone " + lvl) if lvl else "Flood zone"
                if key == "a4":
                    extra = {"d": (p.get("description") or p.get("notes") or "")[:160]}
                add_poly(key, label, geom, name, extra, tol)
            n += 1
        meta[key] = {"label": label, "count": n, "source": "planning.data.gov.uk", "dataset": ds}
        print(f"{ds}: {n} features (props sample: {sorted((feats[0].get('properties') or {}).keys())[:25] if feats else []})",
              file=sys.stderr)

    # 2. GLA designations
    import pyogrio
    for key, (url, label) in GLA.items():
        try:
            path = OUT.parent / f".{key}.gpkg"
            path.write_bytes(fetch(url))
            layers = [l for l in pyogrio.list_layers(path) if "polygon" in str(l[1]).lower()] or list(pyogrio.list_layers(path))
            print(f"{label}: layers {[tuple(l) for l in pyogrio.list_layers(path)]}", file=sys.stderr)
            frames = [gpd.read_file(path, layer=l[0]) for l in layers]
            g = gpd.GeoDataFrame(__import__("pandas").concat(frames, ignore_index=True), crs=frames[0].crs)
            path.unlink()
            try:
                g = g.to_crs(4326)
            except Exception:  # noqa: BLE001  (missing OSTN15 grid on the runner: fall back to the plain EPSG:27700 transform)
                g = g.set_crs(27700, allow_override=True).to_crs(4326)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{label}: {e}")
            print(f"{label}: FAILED {e}", file=sys.stderr)
            continue
        namecol = next((c for c in g.columns if c.lower() in ("name", "oa_name", "sitename", "site_name", "hz_name", "zone_name",
                                                               "location", "sil_name", "title", "address")), None)
        print(f"{label}: {len(g)} rows, columns {list(g.columns)[:15]}", file=sys.stderr)
        for _, r in g.iterrows():
            if r.geometry is None:
                continue
            add_poly(key, label, r.geometry, str(r[namecol])[:90] if namecol else label, None, 0.00005)
        meta[key] = {"label": label, "count": int(len(g)), "source": "London Datastore (GLA)"}

    # 3. PTAL grid
    tr = Transformer.from_crs(27700, 4326, always_xy=True)
    try:
        z = zipfile.ZipFile(io.BytesIO(fetch(PTAL_ZIP)))
        names = z.namelist()
        print("PTAL zip:", names[:10], file=sys.stderr)
        name = next(n for n in names if n.lower().endswith((".xlsx", ".csv", ".txt")))
        import pandas as pd
        raw = z.read(name)
        df = pd.read_excel(io.BytesIO(raw)) if name.lower().endswith(".xlsx") else pd.read_csv(io.BytesIO(raw))
        df.columns = [str(c).strip().lower() for c in df.columns]
        print("PTAL columns:", list(df.columns), len(df), file=sys.stderr)
        cx = next(c for c in df.columns if c in ("x", "easting", "x_coord"))
        cy = next(c for c in df.columns if c in ("y", "northing", "y_coord"))
        cp = next(c for c in df.columns if c.startswith("ptal"))
        txt = ["x,y,p"] + [f"{a},{b},{c}" for a, b, c in zip(df[cx], df[cy], df[cp])]
        ix, iy, ip = 0, 1, 2
        n = 0
        for line in txt[1:]:
            c = [v.strip().strip('"') for v in line.split(",")]
            try:
                lon, lat = tr.transform(float(c[ix]), float(c[iy]))
            except (ValueError, IndexError):
                continue
            if not (W < lon < E and S < lat < N):
                continue
            x, y = tile_xy(lat, lon)
            tiles.setdefault(f"{x}_{y}", {}).setdefault("ptal", []).append([round(lat, 4), round(lon, 4), c[ip]])
            n += 1
        meta["ptal"] = {"label": "Public transport access (PTAL)", "count": n, "source": "TfL via London Datastore", "year": 2015}
    except Exception as e:  # noqa: BLE001
        errors.append(f"PTAL: {type(e).__name__} {e}")
        print(f"PTAL: FAILED {type(e).__name__} {e}", file=sys.stderr)

    # 4. GLA 2026 SHLAA sites (sites the London Plan counts on for new homes, with capacity)
    try:
        import pandas as pd
        df = pd.read_excel(io.BytesIO(fetch(SHLAA)), engine="odf")
        df.columns = [str(c).strip() for c in df.columns]
        print("SHLAA columns:", list(df.columns)[:40], file=sys.stderr)
        cap = next((c for c in ("Remaining Net Units", "Net Units", "Design Led Capacity", "System-Calculated Capacity (After Constraints)") if c in df.columns), None)
        n = 0
        for _, r in df.iterrows():
            try:
                lon, lat = tr.transform(float(r["Easting"]), float(r["Northing"]))
            except (ValueError, TypeError, KeyError):
                continue
            if not (W < lon < E and S < lat < N):
                continue
            homes = r.get(cap) if cap else None
            try:
                homes = int(float(homes)) if homes == homes and homes is not None else ""
            except (ValueError, TypeError):
                homes = ""
            x, y = tile_xy(lat, lon)
            put(x, y, "pt", "sh", [round(lat, 5), round(lon, 5), str(r.get("Site Name") or "")[:90], homes,
                                  str(r.get("Source type") or "")[:40], r.get("Site Area (ha)") if r.get("Site Area (ha)") == r.get("Site Area (ha)") else ""])
            n += 1
        meta["sh"] = {"label": "London Plan housing sites (SHLAA 2026)", "count": n, "source": "GLA 2026 London SHLAA, Appendix I"}
    except Exception as e:  # noqa: BLE001
        errors.append(f"SHLAA: {type(e).__name__} {e}")
        print(f"SHLAA: FAILED {type(e).__name__} {e}", file=sys.stderr)

    # 6. LVMF protected vistas (extended background, GLA)
    try:
        path = OUT.parent / ".lvmf.zip"
        path.write_bytes(fetch(LVMF))
        g = gpd.read_file(f"zip://{path}")
        path.unlink()
        try:
            g = g.to_crs(4326)
        except Exception:  # noqa: BLE001
            g = g.set_crs(27700, allow_override=True).to_crs(4326)
        namecol = next((c for c in g.columns if c.lower() in ("name", "view", "view_name", "vista", "title", "descriptio")), None)
        for _, r in g.iterrows():
            if r.geometry is not None:
                add_poly("lv", "LVMF protected vista", r.geometry, str(r[namecol])[:90] if namecol else "London View Management Framework vista", None, 0.00005)
        meta["lv"] = {"label": "LVMF protected vista", "count": int(len(g)), "source": "GLA London View Management Framework"}
    except Exception as e:  # noqa: BLE001
        errors.append(f"LVMF: {type(e).__name__} {e}")
        print(f"LVMF: FAILED {type(e).__name__} {e}", file=sys.stderr)

    # 7. NO2 concentrations (LAEI 2019, 2025 projection, 20 m grid averaged to 200 m)
    try:
        import pandas as pd
        path = OUT.parent / ".laei.zip"
        path.write_bytes(fetch(LAEI_NO2, timeout=900))
        z = zipfile.ZipFile(path)
        name = next(n for n in z.namelist() if "2025" in n and n.endswith("_NO2.csv"))
        df = pd.read_csv(z.open(name), usecols=["x", "y", "conc"])
        path.unlink()
        df["cx"], df["cy"] = (df["x"] // 200) * 200 + 100, (df["y"] // 200) * 200 + 100
        agg = df.groupby(["cx", "cy"])["conc"].mean().reset_index()
        n = 0
        for cx, cy, v in agg.itertuples(index=False):
            lon, lat = tr.transform(float(cx), float(cy))
            if not (W < lon < E and S < lat < N):
                continue
            x, y = tile_xy(lat, lon)
            tiles.setdefault(f"{x}_{y}", {}).setdefault("no2", []).append([round(lat, 4), round(lon, 4), round(float(v), 1)])
            n += 1
        meta["no2"] = {"label": "NO2 (annual mean, µg/m³, 2025 projection)", "count": n, "source": "GLA London Atmospheric Emissions Inventory 2019"}
    except Exception as e:  # noqa: BLE001
        errors.append(f"NO2: {type(e).__name__} {e}")
        print(f"NO2: FAILED {type(e).__name__} {e}", file=sys.stderr)

    # 8. Street works activities (DfT Street Manager open data): scaffolding, hoarding, cranes, compounds, skips, last 3 months
    try:
        kinds = {"scaffolding": "s", "hoarding": "h", "crane_mobile_platform": "c", "compound": "k", "skips": "p"}
        seen, n = set(), 0
        today = dt.date.today()
        for back in range(1, 4):
            mth = (today.replace(day=1) - dt.timedelta(days=28 * back)).replace(day=1)
            try:
                raw = fetch(STREET.format(y=mth.year, m=mth.month), timeout=600)
            except Exception as e:  # noqa: BLE001
                print(f"street works {mth}: {e}", file=sys.stderr)
                continue
            z = zipfile.ZipFile(io.BytesIO(raw))
            for nm in z.namelist():
                try:
                    j = json.loads(z.read(nm))
                except Exception:  # noqa: BLE001
                    continue
                od = j.get("object_data") or {}
                kd = kinds.get(od.get("activity_type"))
                ref = od.get("activity_reference_number")
                if not kd or j.get("event_type") != "ACTIVITY_CREATED" or ref in seen or od.get("cancelled") == "Yes":
                    continue
                m_ = re.search(r"\(([\d.]+) ([\d.]+)", od.get("activity_coordinates") or "")
                if not m_:
                    continue
                lon, lat = tr.transform(float(m_.group(1)), float(m_.group(2)))
                if not (W < lon < E and S < lat < N):
                    continue
                seen.add(ref)
                x, y = tile_xy(lat, lon)
                put(x, y, "pt", "sw", [round(lat, 5), round(lon, 5), kd, (od.get("start_date") or "")[:10]])
                n += 1
        meta["sw"] = {"label": "Street works activities (scaffolding, hoarding, cranes, compounds, skips)", "count": n,
                      "source": "DfT Street Manager open data", "months": 3}
    except Exception as e:  # noqa: BLE001
        errors.append(f"Street works: {type(e).__name__} {e}")
        print(f"Street works: FAILED {type(e).__name__} {e}", file=sys.stderr)

    # 5. Schools (DfE Get Information About Schools, open establishments in London)
    try:
        import pandas as pd
        raw = None
        for back in range(0, 10):
            d = (dt.date.today() - dt.timedelta(days=back)).strftime("%Y%m%d")
            try:
                raw = fetch(f"https://ea-edubase-api-prod.azurewebsites.net/edubase/downloads/public/edubasealldata{d}.csv", tries=1)
                break
            except Exception:  # noqa: BLE001
                continue
        df = pd.read_csv(io.BytesIO(raw), encoding="latin-1", low_memory=False)
        df = df[df["EstablishmentStatus (name)"].astype(str).str.startswith("Open")]
        capm, capinfo = {}, None
        try:  # DfE school capacity survey (Explore Education Statistics): places and pupils on roll, by URN
            cp = pd.read_csv(io.BytesIO(fetch("https://explore-education-statistics.service.gov.uk/data-catalogue/data-set/d99443e1-1258-4894-b705-5bfb51751a37/csv", tries=2)), low_memory=False)
            cp = cp[cp["new_la_code"].astype(str).str.startswith("E09")]  # London boroughs (regions here are Inner/Outer London)
            cp = cp[cp["time_period"] == cp["time_period"].max()]
            for _, c in cp.iterrows():
                try:
                    capm[int(c["school_urn"])] = (int(float(c["school_places"])), int(float(c["pupils_on_roll_count"])))
                except (ValueError, TypeError):
                    continue
            capinfo = {"source": "DfE school capacity survey", "year": str(cp["time_period"].max()), "schools": len(capm)}
        except Exception as e:  # noqa: BLE001
            errors.append(f"School capacity: {type(e).__name__} {e}")
        ofc = next((c for c in df.columns if c.lower().startswith("ofstedrating")), None)
        n = 0
        for _, r in df.iterrows():
            try:
                lon, lat = tr.transform(float(r["Easting"]), float(r["Northing"]))
            except (ValueError, TypeError):
                continue
            if not (W < lon < E and S < lat < N):
                continue
            ph = str(r.get("PhaseOfEducation (name)") or "")
            ph = "p" if "Primary" in ph else "s" if "Secondary" in ph or "All-through" in ph else "o"
            of = str(r.get(ofc) or "") if ofc else ""
            x, y = tile_xy(lat, lon)
            try:
                cpv = capm.get(int(r["URN"]))
            except (ValueError, TypeError, KeyError):
                cpv = None
            put(x, y, "pt", "sc", [round(lat, 5), round(lon, 5), str(r.get("EstablishmentName") or "")[:80], ph, "" if of == "nan" else of] + (list(cpv) if cpv else []))
            n += 1
        meta["sc"] = {"label": "Schools", "count": n, "source": "DfE Get Information About Schools", "capacity": capinfo}
    except Exception as e:  # noqa: BLE001
        errors.append(f"Schools: {type(e).__name__} {e}")
        print(f"Schools: FAILED {type(e).__name__} {e}", file=sys.stderr)

    if len(tiles) < 50:
        print(f"Only {len(tiles)} tiles built; refusing to overwrite data/site", file=sys.stderr)
        sys.exit(1)
    if OUT.exists():
        for f in OUT.glob("*.json"):
            f.unlink()
    OUT.mkdir(parents=True, exist_ok=True)
    size = 0
    for k, v in tiles.items():
        s = json.dumps(v, ensure_ascii=False, separators=(",", ":"), default=str)
        size += len(s)
        (OUT / f"{k}.json").write_text(s)
    (OUT / "index.json").write_text(json.dumps({"generated": today, "zoom": Z, "tiles": sorted(tiles), "layers": meta,
                                                "errors": errors}, ensure_ascii=False, separators=(",", ":"), default=str))
    print(json.dumps({"tiles": len(tiles), "mb": round(size / 1e6, 1), "layers": {k: v["count"] for k, v in meta.items()},
                      "errors": errors}, indent=1))


if __name__ == "__main__":
    main()
