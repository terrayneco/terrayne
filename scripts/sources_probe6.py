"""Probe batch 3 sources (approved by Charlie 12 Dec 2026). Prints only."""
import json, urllib.request, urllib.parse
UA = {"User-Agent": "terrayne.co data bot (hello@terrayne.co)"}
def get(u, n=3000, h=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={**UA, **(h or {})}), timeout=90) as r:
            return r.status, r.headers.get("Content-Type"), r.headers.get("Content-Length"), r.read(n)
    except Exception as e:  # noqa: BLE001
        return "ERR", str(e)[:150], None, b""
def show(label, u, n=800, h=None):
    s, ct, cl, b = get(u, n, h); print(f"\n### {label}: {u}\n{s} {ct} len={cl}\n{b[:n].decode('utf-8','replace')}")
def ckan(q, rows=4):
    s, ct, cl, b = get("https://ckan.publishing.service.gov.uk/api/3/action/package_search?rows=%d&q=%s" % (rows, urllib.parse.quote(q)), 4_000_000)
    print(f"\n### CKAN '{q}': {s}")
    if s == 200:
        for p in json.loads(b)["result"]["results"]:
            print(" *", p.get("title"), "|", (p.get("organization") or {}).get("title"))
            for r in p.get("resources", [])[:8]:
                print("    -", (r.get("name") or "")[:60], r.get("format"), r.get("url"))
def govuk_search(q, n=5):
    s, ct, cl, b = get("https://www.gov.uk/api/search.json?count=%d&q=%s" % (n, urllib.parse.quote(q)), 2_000_000)
    print(f"\n### GOV.UK search '{q}': {s}")
    if s == 200:
        for r in json.loads(b).get("results", []):
            print("  ", r.get("title"), "https://www.gov.uk" + r.get("link", ""))
def govuk(path):
    s, ct, cl, b = get("https://www.gov.uk/api/content" + path, 4_000_000)
    print(f"\n### GOV.UK {path}: {s}")
    if s == 200:
        for a in (json.loads(b).get("details", {}).get("attachments") or [])[:20]:
            print(" -", (a.get("title") or "")[:90], a.get("url"))
print("==== Street Manager")
show("opendata home", "https://opendata.manage-roadworks.service.gov.uk/", 1500)
show("permit nov", "https://opendata.manage-roadworks.service.gov.uk/permit/2026/11.zip", 200, {"Range": "bytes=0-200"})
ckan("street manager permits open data")
print("==== Gazette")
show("gazette insolvency json", "https://www.thegazette.co.uk/insolvency/notice/data.json?results-page-size=3&text=developments%20limited", 2500)
show("gazette feed", "https://www.thegazette.co.uk/all-notices/notice/data.feed?categorycode=G205000000&results-page-size=2", 1500)
print("==== GLA")
for q in ["london view management framework", "metropolitan open land", "sites of importance for nature conservation", "london atmospheric emissions inventory 2022", "gla population projections", "housing led population projections"]:
    ckan(q, 3)
print("==== Natural England / DESNZ / MHCLG")
for q in ["biodiversity gain sites register", "heat network zoning", "land value estimates for policy appraisal", "infrastructure funding statements", "school capacity", "patients registered at a gp practice", "live tables on dwelling stock including vacants", "local authority housing statistics", "statutory homelessness live tables", "construction output price indices", "uk house price index"]:
    govuk_search(q, 4)
show("planning.data IFS", "https://files.planning.data.gov.uk/dataset/infrastructure-funding-statement.csv", 800, {"Range": "bytes=0-800"})
show("BoE bank rate", "https://www.bankofengland.co.uk/boeapps/database/_iadb-fromshowcolumns.asp?csv.x=yes&Datefrom=01/Jan/2024&Dateto=now&SeriesCodes=IUDBEDR&CSVF=TN&UsingCodes=Y&VPD=Y&VFD=N", 600)
show("ONS cost index", "https://api.beta.ons.gov.uk/v1/search?q=construction%20output%20price%20index&limit=3", 1500)
show("CH bulk page", "https://download.companieshouse.gov.uk/en_output.html", 2500)
show("LR UK HPI", "https://publicdata.landregistry.gov.uk/market-trend-data/house-price-index-data/UK-HPI-full-file-2026-09.csv", 300, {"Range": "bytes=0-300"})
show("LR PPD monthly", "http://prod.publicdata.landregistry.gov.uk.s3-website-eu-west-1.amazonaws.com/pp-monthly-update-new-version.csv", 300, {"Range": "bytes=0-300"})
show("Defra noise", "https://environment.data.gov.uk/api/file/download?fileDataSetId=", 200)
ckan("road noise lden england round 4", 3)
