"""Second probe: file layouts for appeals, VOA floorspace, SHLAA 2026 sites, UKPN datasets, EPC. Prints only."""
import io, os, re, json, zipfile, urllib.request
import pandas as pd
UA = {"User-Agent": "terrayne.co data bot (hello@terrayne.co)"}
def fetch(u, headers=None, timeout=300):
    with urllib.request.urlopen(urllib.request.Request(u, headers={**UA, **(headers or {})}), timeout=timeout) as r:
        return r.read()
def sec(t): print("\n\n==========", t)
try:
    sec("PINS casework")
    b = fetch("https://assets.publishing.service.gov.uk/media/6afc62401ac98ad124e088e3/Casework_Database_-_2611.xlsx")
    x = pd.ExcelFile(io.BytesIO(b)); print("sheets", x.sheet_names)
    for sh in x.sheet_names[:4]:
        df = x.parse(sh, nrows=5); print("--", sh, list(df.columns)); print(df.head(3).to_string()[:2500])
except Exception as e: print("ERR", e)
try:
    sec("VOA stock by area zip")
    z = zipfile.ZipFile(io.BytesIO(fetch("https://assets.publishing.service.gov.uk/media/69f9bdfaa96f4d06cda76fc0/ndr_stock_oa_2026.zip")))
    print(z.namelist()[:30])
    for n in z.namelist()[:6]:
        if n.lower().endswith(".csv"):
            print("--", n); print(z.read(n)[:1200].decode("utf-8", "replace"))
except Exception as e: print("ERR", e)
try:
    sec("SHLAA 2026 sites ods")
    b = fetch("https://data.london.gov.uk/download/20gq8/k0j/Appendix%20I%20-%20SHLAA%20sites%20with%20capacity.ods")
    x = pd.ExcelFile(io.BytesIO(b), engine="odf"); print("sheets", x.sheet_names)
    for sh in x.sheet_names[:3]:
        df = x.parse(sh, nrows=8); print("--", sh, list(df.columns)); print(df.head(6).to_string()[:2500])
except Exception as e: print("ERR", e)
k = os.environ.get("UKPN_API_KEY")
if k:
    sec("UKPN datasets")
    d = json.loads(fetch(f"https://ukpowernetworks.opendatasoft.com/api/explore/v2.1/catalog/datasets?limit=100&offset=0&select=dataset_id,metas&apikey={k}"))
    d2 = json.loads(fetch(f"https://ukpowernetworks.opendatasoft.com/api/explore/v2.1/catalog/datasets?limit=100&offset=100&select=dataset_id,metas&apikey={k}"))
    for r in d["results"] + d2["results"]:
        t = ((r.get("metas") or {}).get("default") or {}).get("title", "")
        print(r["dataset_id"], "|", t)
ek, ee = os.environ.get("EPC_API_KEY"), os.environ.get("EPC_EMAIL")
if ek:
    import base64
    sec("EPC")
    for u in ["https://epc.opendatacommunities.org/api/v1/non-domestic/search?local-authority=E09000001&size=1",
              "https://epc.opendatacommunities.org/api/v1/domestic/search?local-authority=E09000001&size=1"]:
        try:
            req = urllib.request.Request(u, headers={**UA, "Accept": "application/json", "Authorization": "Basic " + base64.b64encode(f"{ee}:{ek}".encode()).decode()})
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read(); print(u, r.status, r.headers.get("Content-Type"), r.geturl())
                t = b.decode("utf-8", "replace"); print(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))[:900])
        except Exception as e: print("ERR", u, e)
