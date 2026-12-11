"""Probe: ONS private rents (PIPR), GLA affordable housing starts/completions, BSR high-rise register. Prints only."""
import io, json, urllib.request, urllib.parse
import pandas as pd
UA = {"User-Agent": "terrayne.co data bot (hello@terrayne.co)"}
def fetch(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300) as r:
        return r.read()
for q in ["price index of private rents", "register of high-rise residential buildings", "private rental market summary statistics"]:
    try:
        d = json.loads(fetch("https://www.gov.uk/api/search.json?count=5&q=" + urllib.parse.quote(q)))
        print("\nGOVUK", q); [print(" ", r.get("title"), r.get("link")) for r in d.get("results", [])]
    except Exception as e: print("ERR", q, e)
try:
    d = json.loads(fetch("https://api.beta.ons.gov.uk/v1/datasets?limit=200"))
    for r in d.get("items", []):
        if "rent" in (r.get("title") or "").lower() or "rent" in r.get("id", ""):
            print("ONS", r.get("id"), r.get("title"), (r.get("links") or {}).get("latest_version", {}).get("href"))
except Exception as e: print("ERR ons", e)
try:
    b = fetch("https://data.london.gov.uk/download/2o8xd/0ff48fbb-5119-4af1-9692-d0fa57093371/Affordable%20Housing%20Starts%20and%20Completions%20-%20end%20of%20March%202025.xlsx")
    x = pd.ExcelFile(io.BytesIO(b)); print("\nAHP sheets", x.sheet_names)
    for sh in x.sheet_names[:4]:
        df = pd.read_excel(x, sheet_name=sh, nrows=12); print("--", sh); print(df.to_string()[:1500])
except Exception as e: print("ERR ahp", e)
