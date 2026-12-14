"""Probe the Environment Agency surface-water flood services and the DfE school capacity file (one-off checks)."""
import urllib.request, re, sys, io, zipfile
UA = {"User-Agent": "Terrayne/1.0 (+https://terrayne.co)"}
def get(u, n=None):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120) as r:
        return r.read(n) if n else r.read()
base = "https://environment.data.gov.uk/spatialdata/nafra2-risk-of-flooding-from-surface-water"
for u in [base + "/wfs?service=WFS&request=GetCapabilities", base + "/ogc/features/v1/collections?f=json", base + "/wms?service=WMS&request=GetCapabilities"]:
    try:
        b = get(u, 400000).decode("utf-8", "replace")
        print("OK", u, len(b)); print(re.findall(r"<(?:wfs:)?Name>([^<]+)</", b)[:20] or re.findall(r'"id"\s*:\s*"([^"]+)"', b)[:20])
    except Exception as e:
        print("FAIL", u, e)
# a small Croydon box in BNG
bbox = "532000,165000,533000,166000"
for t in ["Risk_of_Flooding_from_Surface_Water", "nafra2-risk-of-flooding-from-surface-water:Risk_of_Flooding_from_Surface_Water"]:
    u = base + f"/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames={t}&bbox={bbox},EPSG:27700&count=5&outputFormat=application/json"
    try:
        b = get(u, 300000).decode("utf-8", "replace"); print("FEAT", t, len(b), b[:600])
    except Exception as e:
        print("FEAT FAIL", t, e)
try:
    b = get("https://explore-education-statistics.service.gov.uk/data-catalogue/data-set/d99443e1-1258-4894-b705-5bfb51751a37/csv", 2000).decode("utf-8", "replace")
    print("SCHOOLS", b[:1500])
except Exception as e:
    print("SCHOOLS FAIL", e)
