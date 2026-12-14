#!/usr/bin/env python3
"""Surface-water flood risk for every London site tile, from the Environment Agency's Risk of Flooding from Surface
Water (RoFSW, national map updated 2026).

  python3 scripts/swf.py [--limit N]

The EA publishes RoFSW as a map service (WMS) only, not as downloadable features at this scale, so this asks the
service for a 512 x 512 picture of each zoom-13 tile in data/site/index.json and reads its legend colours back into
risk bands: 3 high (more than 3.3% chance a year), 2 medium (1% to 3.3%), 1 low (0.1% to 1%); very low and none are 0.
Each tile is kept as a 128 x 128 grid (about 24 m cells), run-length encoded, in data/swf/<x>_<y>.json, which
assets/site.js reads for the "Site constraints" panel. Indicative only, like the EA's own map: not for single
properties. Environment Agency data, Open Government Licence; © Environment Agency copyright and database right.
"""
import io, json, math, sys, time, pathlib, datetime as dt, urllib.request
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "swf"
WMS = "https://environment.data.gov.uk/spatialdata/nafra2-risk-of-flooding-from-surface-water/wms"
UA = {"User-Agent": "Terrayne/1.0 (+https://terrayne.co)"}
# legend colours (GetLegendGraphic, Nov 2026): high, medium, low; very low is grey and counts as none here
BANDS = [((85, 91, 157), 3), ((154, 159, 222), 2), ((195, 224, 255), 1), ((176, 179, 180), 0)]
R = 6378137.0
N = 128


def merc_bbox(x, y, z=13):
    n = 2 ** z
    size = 2 * math.pi * R / n
    x0 = -math.pi * R + x * size
    y1 = math.pi * R - y * size
    return x0, y1 - size, x0 + size, y1


def band(px):
    r, g, b, a = px
    if a < 200:
        return 0
    best, bd = 0, 1e9
    for (cr, cg, cb), v in BANDS:
        d = (r - cr) ** 2 + (g - cg) ** 2 + (b - cb) ** 2
        if d < bd:
            best, bd = v, d
    return best if bd < 1200 else 0


def fetch(x, y):
    a, b, c, d = merc_bbox(x, y)
    u = (f"{WMS}?service=WMS&version=1.3.0&request=GetMap&layers=rofsw&styles=&crs=EPSG:3857&bbox={a},{b},{c},{d}"
         f"&width=512&height=512&format=image/png&transparent=true")
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90) as r:
                return Image.open(io.BytesIO(r.read())).convert("RGBA")
        except Exception as e:  # noqa: BLE001
            if i == 2:
                raise
            time.sleep(3 * (i + 1))


def grid(im):
    """Worst band in each 4 x 4 pixel block; rows top to bottom."""
    px = im.load()
    out = []
    for gy in range(N):
        for gx in range(N):
            m = 0
            for yy in range(gy * 4, gy * 4 + 4):
                for xx in range(gx * 4, gx * 4 + 4):
                    v = band(px[xx, yy])
                    if v > m:
                        m = v
                        if m == 3:
                            break
                if m == 3:
                    break
            out.append(m)
    return out


def rle(a):
    s, prev, n = [], a[0], 0
    for v in a:
        if v == prev:
            n += 1
        else:
            s += [prev, n]
            prev, n = v, 1
    s += [prev, n]
    return s


def main():
    lim = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    idx = json.loads((ROOT / "data" / "site" / "index.json").read_text())
    tiles = idx["tiles"][:lim] if lim else idx["tiles"]
    if "--tiles" in sys.argv:
        tiles = sys.argv[sys.argv.index("--tiles") + 1].split(",")
    OUT.mkdir(parents=True, exist_ok=True)
    done, fail, hit = 0, 0, 0
    for k in tiles:
        x, y = map(int, k.split("_"))
        try:
            g = grid(fetch(x, y))
        except Exception as e:  # noqa: BLE001
            fail += 1
            print("tile", k, "failed:", e, file=sys.stderr)
            continue
        hit += any(g)
        (OUT / f"{k}.json").write_text(json.dumps({"n": N, "z": 13, "r": rle(g)}, separators=(",", ":")))
        done += 1
        time.sleep(0.3)
    meta = {"generated": dt.date.today().isoformat(), "tiles": done, "failed": fail, "with_risk": hit, "n": N, "zoom": 13,
            "bands": {"3": "High: more than 3.3% chance each year", "2": "Medium: 1% to 3.3%", "1": "Low: 0.1% to 1%"},
            "source": "Environment Agency, Risk of Flooding from Surface Water (WMS), Open Government Licence",
            "note": "Indicative, like the EA's own map: shows areas, not whether a single property will flood."}
    if done and "--tiles" not in sys.argv and not lim:
        (OUT / "index.json").write_text(json.dumps(meta, separators=(",", ":")))
    print(f"surface water: {done} tiles, {fail} failed, {hit} with some risk", file=sys.stderr)
    if fail > len(tiles) * 0.2:
        sys.exit(1)


if __name__ == "__main__":
    main()
