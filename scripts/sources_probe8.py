import io, json, re, zipfile, urllib.request
UA = {"User-Agent": "terrayne.co data bot (hello@terrayne.co)"}
def get(u, t=300):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r:
        return r.read()
b = get("https://www.thegazette.co.uk/insolvency/notice/data.json?results-page-size=2&categorycode=G205010000")
d = json.loads(b); print("GAZ keys", list(d.keys())); e = (d.get("entry") or [None])[0]; print(json.dumps(e)[:3000])
try:
    b = get("https://opendata.manage-roadworks.service.gov.uk/activity/2026/11.zip")
    z = zipfile.ZipFile(io.BytesIO(b)); n = z.namelist(); print("\nACT", len(n), len(b)); print(z.read(n[0])[:1500].decode())
    kinds = {}
    for x in n[:50000]:
        j = json.loads(z.read(x)); od = j.get("object_data", {})
        k = (j.get("event_type"), od.get("activity_type"))
        kinds[k] = kinds.get(k, 0) + 1
    print(sorted(kinds.items(), key=lambda kv: -kv[1])[:30])
except Exception as ex: print("ACT ERR", ex)
b = get("https://data.london.gov.uk/download/e758q/f9f70e47-5683-4430-86e2-ffa2a50b31b1/LAEI2019-Concentrations-Data-CSV.zip")
z = zipfile.ZipFile(io.BytesIO(b)); print("\nLAEI", len(b), z.namelist()); n = [x for x in z.namelist() if "no2" in x.lower()][:1]
if n: print(z.read(n[0])[:300].decode())
b = get("https://assets.publishing.service.gov.uk/media/6a2bf079c39255c595b507d2/LAHS_open_data_1978-79_to_2024-25.csv")
print("\nLAHS", b[:600].decode("latin-1")); print([c for c in b[:20000].decode("latin-1").splitlines()[0].split(",") if re.search("wait|list|a1", c, re.I)][:20])
import pandas as pd
x = pd.ExcelFile(io.BytesIO(get("https://assets.publishing.service.gov.uk/media/69b2d95f912f3f96bf687b1c/Land_value_estimates_for_policy_appraisal_2023.xlsx")))
print("\nLV sheets", x.sheet_names)
for s in x.sheet_names[:4]:
    print("--", s); print(pd.read_excel(x, s, header=None, nrows=8).to_string()[:1500])
x = pd.ExcelFile(io.BytesIO(get("https://data.london.gov.uk/download/2zp76/q43/gla_2024_housing_led_central_msoa_la_level.xlsx")))
print("\nPROJ sheets", x.sheet_names)
print(pd.read_excel(x, x.sheet_names[0], header=None, nrows=6).to_string()[:1200])
print(pd.read_excel(io.BytesIO(get("https://assets.publishing.service.gov.uk/media/6a2bf816e50716856ed4afdd/Live_Table_615.ods")), engine="odf", header=None, nrows=8).to_string()[:1500])
