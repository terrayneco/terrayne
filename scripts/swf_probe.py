"""Probe: DfE school capacity CSV (one-off check)."""
import urllib.request, io
import pandas as pd
UA = {"User-Agent": "Terrayne/1.0 (+https://terrayne.co)"}
u = "https://explore-education-statistics.service.gov.uk/data-catalogue/data-set/d99443e1-1258-4894-b705-5bfb51751a37/csv"
with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300) as r:
    b = r.read()
print("bytes", len(b))
cp = pd.read_csv(io.BytesIO(b), low_memory=False)
print(cp.shape, cp.dtypes.head(12).to_dict())
print(cp["region_code"].astype(str).value_counts().head(12))
print(cp["time_period"].value_counts().head())
print(cp[cp["new_la_code"].astype(str).str.startswith("E09")].shape)
