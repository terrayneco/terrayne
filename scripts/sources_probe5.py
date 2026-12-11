"""Probe the new GOV.UK EPC API (Get energy performance of buildings data). Prints only; never prints the token."""
import os, json, urllib.request, urllib.error
T = os.environ.get("EPC_TOKEN") or os.environ.get("EPC_API_KEY") or ""
print("from:", "EPC_TOKEN" if os.environ.get("EPC_TOKEN") else "EPC_API_KEY")
print("token present:", bool(T), len(T))
B = "https://api.get-energy-performance-data.communities.gov.uk"
for path in ["/api/non-domestic/search?date_start=2026-10-01&date_end=2026-10-03&page_size=2",
             "/api/non-domestic/search?date_start=2026-10-01&date_end=2026-10-31&council[]=City%20of%20London&page_size=2",
             "/api/non-domestic/search?date_start=2026-10-01&date_end=2026-10-31&council=City%20of%20London&page_size=2",
             "/api/non-domestic/search?postcode=EC2V7HH&page_size=2",
             "/api/non-domestic/search?postcode=E14%205AB&page_size=2",
             "/api/domestic/search?postcode=CR0%201LF&page_size=2",
             "/api/non-domestic/search?from_date=2026-10-01&to_date=2026-10-03&page_size=2"]:
    try:
        req = urllib.request.Request(B + path, headers={"Authorization": "Bearer " + T, "Accept": "application/json", "User-Agent": "terrayne.co"})
        with urllib.request.urlopen(req, timeout=60) as r:
            b = r.read(2500).decode("utf-8", "replace"); print("\n###", path, r.status, r.headers.get("Content-Type")); print(b)
    except urllib.error.HTTPError as e:
        print("\n###", path, "HTTP", e.code, e.read(600).decode("utf-8", "replace"))
    except Exception as e:  # noqa: BLE001
        print("\n###", path, "ERR", e)
