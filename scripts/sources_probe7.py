"""Probe 7: details for the third batch (sample records, file URLs). Prints only."""
import io, json, re, zipfile, urllib.request, urllib.parse
UA = {"User-Agent": "terrayne.co data bot (hello@terrayne.co)"}
def get(u, n=None, h=None, t=120):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={**UA, **(h or {})}), timeout=t) as r:
            return r.status, r.read(n) if n else r.read()
    except Exception as e:  # noqa: BLE001
        return "ERR " + str(e)[:150], b""
def att(path, pat=""):
    s, b = get("https://www.gov.uk/api/content" + path)
    print(f"\n### GOV.UK {path}: {s}")
    if s == 200:
        for a in json.loads(b).get("details", {}).get("attachments") or []:
            if re.search(pat, (a.get("title") or "") + a.get("url", ""), re.I):
                print(" -", (a.get("title") or "")[:100], a.get("url"))
# Street Manager sample event
s, b = get("https://opendata.manage-roadworks.service.gov.uk/permit/2026/11.zip", t=300)
print("### SM permit zip", s, len(b))
if b:
    z = zipfile.ZipFile(io.BytesIO(b)); names = z.namelist(); print(len(names), names[:3])
    ev = json.loads(z.read(names[0])); print(json.dumps(ev)[:2500])
    kinds = {}
    for n in names[:3000]:
        k = re.sub(r"^\d+-\d+_|_\d{4}-.*$", "", n); kinds[k] = kinds.get(k, 0) + 1
    print(kinds)
s, b = get("https://opendata.manage-roadworks.service.gov.uk/?list-type=2&delimiter=/")
print("### SM prefixes", re.findall(r"<Prefix>([^<]+)</Prefix>", b.decode("utf-8", "replace"))[:40])
# Gazette sample
s, b = get("https://www.thegazette.co.uk/insolvency/notice/data.json?results-page-size=2&categorycode=G205010000")
print("\n### Gazette", s); print(b.decode("utf-8", "replace")[:3500])
# planning.data dataset names
s, b = get("https://www.planning.data.gov.uk/dataset.json")
if s == 200:
    names = [d.get("dataset") for d in json.loads(b).get("datasets", [])]
    print("\n### PD datasets matching:", [n for n in names if re.search(r"nature|wood|metropolitan|scientific|heritage|view|tall|heat|green|open-space|protected|special|ramsar|nature", n or "")])
# ONS construction output price index timeseries
s, b = get("https://api.beta.ons.gov.uk/v1/search?q=construction%20output%20price%20indices%20all%20new%20work&limit=8")
if s == 200:
    for it in json.loads(b).get("items", [])[:8]:
        print("ONS", it.get("type"), it.get("title"), it.get("uri"), it.get("cdid"))
# MHCLG / DESNZ attachments
att("/government/statistical-data-sets/live-tables-on-dwelling-stock-including-vacants", "615|vacant|empty")
att("/government/statistical-data-sets/local-authority-housing-statistics-open-data", "")
att("/government/statistical-data-sets/live-tables-on-homelessness", "TA|temporary|detailed")
att("/government/publications/land-value-estimates-for-policy-appraisal-2023", "")
att("/government/publications/heat-network-zoning-maps", "")
# School capacity (explore education statistics)
s, b = get("https://www.gov.uk/api/content/government/statistics/school-capacity-in-england-academic-year-2024-to-2025")
if s == 200:
    d = json.loads(b); print("\n### school cap", json.dumps(d.get("details", {}))[:800])
# NHS GP registrations page
s, b = get("https://digital.nhs.uk/data-and-information/publications/statistical/patients-registered-at-a-gp-practice")
print("\n### NHS GP", s, re.findall(r'href="(/data-and-information/publications/statistical/patients-registered-at-a-gp-practice/[^"]+)"', b.decode("utf-8", "replace"))[:4])
# LAEI 2019 full resources
s, b = get("https://ckan.publishing.service.gov.uk/api/3/action/package_search?rows=3&q=" + urllib.parse.quote("London Atmospheric Emissions Inventory (LAEI) 2019"))
if s == 200:
    for p in json.loads(b)["result"]["results"]:
        if "2019" in p["title"]:
            for r in p["resources"]:
                print("LAEI19", r.get("name"), r.get("url"))
# Noise OGC count in London bbox, Lden >= 65
s, b = get("https://environment.data.gov.uk/spatialdata/road-noise-lden-england-round-3/ogc/features/v1/collections")
print("\n### noise collections", s, b.decode("utf-8", "replace")[:1200])
