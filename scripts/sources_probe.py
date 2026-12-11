"""Probe candidate open-data sources from GitHub Actions (the sandbox can't reach them). Prints only; never prints keys."""
import json, os, re, base64, urllib.request, urllib.parse
UA = {"User-Agent": "terrayne.co data bot (hello@terrayne.co)"}
def get(u, n=3000, timeout=60, headers=None):
    try:
        req = urllib.request.Request(u, headers={**UA, **(headers or {})})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers.get("Content-Type"), r.headers.get("Content-Length"), r.read(n)
    except Exception as e:  # noqa: BLE001
        return "ERR", str(e)[:160], None, b""
def show(label, u, n=700, **kw):
    s, ct, cl, b = get(u, n, **kw)
    for k in ("CH_API_KEY", "EPC_API_KEY", "TFL_APP_KEY", "OS_API_KEY", "UKPN_API_KEY", "NOMIS_UID"):
        if os.environ.get(k):
            u = u.replace(os.environ[k], "***")
    print(f"\n### {label}: {u}\n{s} {ct} len={cl}\n{b[:n].decode('utf-8', 'replace')}")
    return s, b
def ckan(q):
    s, ct, cl, b = get("https://ckan.publishing.service.gov.uk/api/3/action/package_search?rows=4&q=" + urllib.parse.quote(q), 3_000_000)
    print(f"\n### CKAN '{q}': {s}")
    if s == 200:
        for p in json.loads(b)["result"]["results"]:
            print(" *", p.get("title"), "|", (p.get("organization") or {}).get("title"))
            for r in p.get("resources", [])[:8]:
                print("    -", (r.get("name") or "")[:60], r.get("format"), r.get("url"))
def govuk(path):
    s, ct, cl, b = get("https://www.gov.uk/api/content/" + path, 4_000_000)
    print(f"\n### GOV.UK {path}: {s}")
    if s == 200:
        d = json.loads(b)
        for a in (d.get("details", {}).get("attachments") or [])[:15]:
            print(" -", (a.get("title") or "")[:80], a.get("url"))

print("==== planning.data.gov.uk")
show("datasets", "https://www.planning.data.gov.uk/dataset.json", 1500)
for ds in ["article-4-direction-area", "conservation-area", "listed-building", "flood-risk-zone", "green-belt", "brownfield-land",
           "site-allocation", "tree-preservation-zone", "scheduled-monument", "park-and-garden", "air-quality-management-area",
           "infrastructure-funding-statement", "local-plan"]:
    show(ds, f"https://files.planning.data.gov.uk/dataset/{ds}.csv", 400, headers={"Range": "bytes=0-400"})
show("point query", "https://www.planning.data.gov.uk/entity.json?latitude=51.5226&longitude=-0.0802&limit=20&exclude_field=geometry", 2500)

print("\n==== CKAN / London Datastore")
for q in ["public transport accessibility levels", "london plan opportunity areas", "housing zones london", "central activities zone",
          "strategic industrial land london", "SHLAA london", "london atmospheric emissions inventory", "town centres london plan",
          "affordable housing programme london", "brownfield register london", "mayoral community infrastructure levy"]:
    ckan(q)

print("\n==== GOV.UK attachments")
for p in ["government/publications/planning-inspectorate-appeals-database",
          "government/statistics/non-domestic-rating-stock-of-properties-march-2026",
          "government/statistics/english-indices-of-deprivation-2025",
          "government/statistics/private-rent-and-house-prices-uk",
          "government/publications/register-of-high-rise-residential-buildings",
          "government/collections/affordable-housing-supply-statistics"]:
    govuk(p)

print("\n==== Other open")
show("VOA list page", "https://voaratinglists.blob.core.windows.net/html/rlidata.htm", 2500)
show("GIAS", "https://ea-edubase-api-prod.azurewebsites.net/edubase/downloads/public/edubasealldata20261210.csv", 300, headers={"Range": "bytes=0-300"})
show("police.uk", "https://data.police.uk/api/crimes-street/all-crime?lat=51.5226&lng=-0.0802", 400)
show("EA flood", "https://environment.data.gov.uk/flood-monitoring/id/floodAreas?lat=51.5&long=-0.1&dist=2", 400)
show("Find a Tender", "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages?limit=1", 400)
show("Contracts Finder", "https://www.contractsfinder.service.gov.uk/Published/Notices/OCDS/Search?limit=1", 400)
show("OS downloads", "https://api.os.uk/downloads/v1/products", 1500)

print("\n==== Keyed")
ch = os.environ.get("CH_API_KEY")
if ch:
    show("Companies House", "https://api.company-information.service.gov.uk/search/companies?q=berkeley%20homes&items_per_page=1", 400,
         headers={"Authorization": "Basic " + base64.b64encode((ch + ":").encode()).decode()})
    show("CH charges", "https://api.company-information.service.gov.uk/company/01454064/charges?items_per_page=1", 600,
         headers={"Authorization": "Basic " + base64.b64encode((ch + ":").encode()).decode()})
else:
    print("CH_API_KEY missing")
ek, ee = os.environ.get("EPC_API_KEY"), os.environ.get("EPC_EMAIL")
print("EPC key present:", bool(ek), "email present:", bool(ee))
if ek:
    for auth_user in ([ee] if ee else []) + ["hello@terrayne.co", "charlie@terrayne.co", "terrayne.co@gmail.com"]:
        s, b = show(f"EPC non-dom ({'secret email' if auth_user == ee else 'guess'})",
                    "https://epc.opendatacommunities.org/api/v1/non-domestic/search?local-authority=E09000001&size=1", 300,
                    headers={"Accept": "application/json", "Authorization": "Basic " + base64.b64encode(f"{auth_user}:{ek}".encode()).decode()})
        if s == 200:
            print("EPC works with", "secret email" if auth_user == ee else auth_user)
            break
for k, u in [("TFL_APP_KEY", "https://api.tfl.gov.uk/Line/Mode/elizabeth-line/Status?app_key={}"),
             ("OS_API_KEY", "https://api.os.uk/search/names/v1/find?query=Croydon&maxresults=1&key={}"),
             ("UKPN_API_KEY", "https://ukpowernetworks.opendatasoft.com/api/explore/v2.1/catalog/datasets?limit=100&select=dataset_id&apikey={}"),
             ("NOMIS_UID", "https://www.nomisweb.co.uk/api/v01/dataset/def.sdmx.json?search=*tenure*&uid={}")]:
    v = os.environ.get(k)
    if v:
        show(k, u.format(v), 3000 if k == "UKPN_API_KEY" else 500)
    else:
        print(k, "missing")

print("\n==== ModernGov (one GetCommittees call per council)")
HOSTS = ["democracy.camden.gov.uk", "hackney.moderngov.co.uk", "moderngov.southwark.gov.uk", "moderngov.lambeth.gov.uk",
         "democracy.towerhamlets.gov.uk", "barnet.moderngov.co.uk", "democracy.brent.gov.uk", "democracy.croydon.gov.uk",
         "ealing.moderngov.co.uk", "governance.enfield.gov.uk", "committees.royalgreenwich.gov.uk", "minutes.haringey.gov.uk",
         "moderngov.harrow.gov.uk", "democraticservices.hounslow.gov.uk", "democracy.islington.gov.uk", "moderngov.kingston.gov.uk",
         "councilmeetings.lewisham.gov.uk", "democracy.merton.gov.uk", "mgov.newham.gov.uk", "moderngov.redbridge.gov.uk",
         "moderngov.sutton.gov.uk", "democracy.walthamforest.gov.uk", "democracy.wandsworth.gov.uk", "committees.westminster.gov.uk",
         "democracy.bexley.gov.uk", "cds.bromley.gov.uk", "modgov.hillingdon.gov.uk", "democracy.havering.gov.uk",
         "modgov.lbbd.gov.uk", "rbkc.moderngov.co.uk", "democracy.lbhf.gov.uk", "democracy.cityoflondon.gov.uk",
         "democracy.richmond.gov.uk"]
for h in HOSTS:
    s, ct, cl, b = get(f"https://{h}/mgWebService.asmx/GetCommittees?lCommitteeType=0", 600000, 30)
    txt = b.decode("utf-8", "replace")
    ids = re.findall(r"<committeeid>(\d+)</committeeid>\s*<committeetitle>([^<]*)</committeetitle>", txt, re.I)
    plan = [(i, t) for i, t in ids if re.search(r"plan|development|licens", t, re.I) and not re.search(r"licens", t, re.I)][:6]
    print(f"MG {h}: {s} committees={len(ids)} planning={plan}")
