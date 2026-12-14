"""Probe: Environment Agency surface-water WMS colours (one-off check)."""
import urllib.request, io, collections, re
from PIL import Image
UA = {"User-Agent": "Terrayne/1.0 (+https://terrayne.co)"}
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120) as r:
        return r.read()
base = "https://environment.data.gov.uk/spatialdata/nafra2-risk-of-flooding-from-surface-water/wms"
cap = get(base + "?service=WMS&request=GetCapabilities").decode("utf-8", "replace")
i = cap.find("<Name>rofsw</Name>"); print(cap[i:i+2500])
for lay in ["rofsw"]:
    u = base + f"?service=WMS&version=1.3.0&request=GetMap&layers={lay}&styles=&crs=EPSG:27700&bbox=531000,164000,534000,167000&width=300&height=300&format=image/png&transparent=true"
    b = get(u); im = Image.open(io.BytesIO(b)).convert("RGBA")
    c = collections.Counter(im.getdata()); print(lay, im.size, c.most_common(12))
    lg = base + f"?service=WMS&version=1.3.0&request=GetLegendGraphic&layer={lay}&format=image/png"
    try:
        L = Image.open(io.BytesIO(get(lg))).convert("RGBA"); print("legend", L.size, collections.Counter(L.getdata()).most_common(10))
    except Exception as e: print("legend fail", e)
    fi = base + f"?service=WMS&version=1.3.0&request=GetFeatureInfo&layers={lay}&query_layers={lay}&styles=&crs=EPSG:27700&bbox=531000,164000,534000,167000&width=300&height=300&i=150&j=150&info_format=application/json"
    try: print("info", get(fi)[:800])
    except Exception as e: print("info fail", e)
