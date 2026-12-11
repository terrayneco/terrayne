"""Probe the new GOV.UK EPC API (Get energy performance of buildings data). Prints only; never prints the token."""
import os, json, urllib.request, urllib.error
T = os.environ.get("EPC_TOKEN") or os.environ.get("EPC_API_KEY") or ""
print("from:", "EPC_TOKEN" if os.environ.get("EPC_TOKEN") else "EPC_API_KEY")
print("token present:", bool(T), len(T))
B = "https://api.get-energy-performance-data.communities.gov.uk"
for path in ["/api/non-domestic/search?page_size=2", "/api/non-domestic/search?local_authority=E09000001&page_size=2",
             "/api/non-domestic/search?postcode=EC2V%207HH&page_size=2", "/api/domestic/search?postcode=SE1%207PB&page_size=2",
             "/api/info", "/api/files", "/api", "/api/non-domestic/search?council=E09000001&page_size=2"]:
    try:
        req = urllib.request.Request(B + path, headers={"Authorization": "Bearer " + T, "Accept": "application/json", "User-Agent": "terrayne.co"})
        with urllib.request.urlopen(req, timeout=60) as r:
            b = r.read(2500).decode("utf-8", "replace"); print("\n###", path, r.status, r.headers.get("Content-Type")); print(b)
    except urllib.error.HTTPError as e:
        print("\n###", path, "HTTP", e.code, e.read(600).decode("utf-8", "replace"))
    except Exception as e:  # noqa: BLE001
        print("\n###", path, "ERR", e)
