"""London public-sector development opportunities from Find a Tender and Contracts Finder (OCDS APIs, open).

Reads notices published in the last DAYS days (merged with earlier runs, kept for 12 months), keeps those whose buyer is a London borough, the GLA group or a London
housing body, and whose title or description is about development: development partners, joint ventures, land or site
disposals, housing delivery, regeneration. Writes public data/tenders.json, shown on /developers/.
Run weekly by .github/workflows/sitedata.yml.
"""
import json, re, sys, time, datetime as dt, urllib.request, urllib.error, urllib.parse, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
MAX_SECONDS = 20 * 60   # stop paging after 20 minutes and save what we have; the next weekly run continues
DAYS = 120   # window per run; notices are kept in data/tenders.json and merged, so the list builds up to 12 months
UA = {"User-Agent": "terrayne.co data bot (hello@terrayne.co)", "Accept": "application/json"}
LONDON = re.compile(r"barking|barnet|bexley|brent|bromley|camden|city of london|croydon|ealing|enfield|greenwich|hackney|hammersmith|"
                    r"haringey|harrow|havering|hillingdon|hounslow|islington|kensington|kingston upon thames|lambeth|lewisham|merton|"
                    r"newham|redbridge|richmond upon thames|southwark|sutton|tower hamlets|waltham forest|wandsworth|westminster|"
                    r"greater london authority|mayor of london|transport for london|london legacy|old oak|london borough", re.I)
TOPIC = re.compile(r"development partner|joint venture|land disposal|disposal of (land|site)|sale of (land|site)|housing delivery|"
                   r"residential development|regeneration (partner|programme|scheme)|estate regeneration|mixed[- ]use development|"
                   r"build to rent|affordable homes|new homes|housing development|developer|site development", re.I)
NOT = re.compile(r"system|software|platform|cleaning|catering|software|insurance|legal services|recruitment|agency staff|vehicle|uniform|stationery|"
                 r"maintenance contract|repairs|gas servicing|lift|window cleaning", re.I)


def fetch(u):
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 429 and i < 5:
                wait = int(e.headers.get("Retry-After") or 60)
                time.sleep(min(max(wait, 20), 300))
                continue
            print(f"failed {u[:100]}: {e}", file=sys.stderr)
            return None
        except Exception as e:  # noqa: BLE001
            if i >= 2:
                print(f"failed {u[:100]}: {e}", file=sys.stderr)
                return None
            time.sleep(5 * (i + 1))


def keep(rel, src, out):
    buyer = ((rel.get("buyer") or {}).get("name") or "")
    t = rel.get("tender") or {}
    title, desc = t.get("title") or "", t.get("description") or ""
    if not LONDON.search(buyer) or not TOPIC.search(title + " " + desc) or NOT.search(title):
        return
    val = (t.get("value") or {}).get("amount")
    url = ""
    for d in t.get("documents") or []:
        if d.get("url"):
            url = d["url"]
            break
    out[(buyer.lower().strip() + "|" + title.lower().strip())[:200]] = {"buyer": buyer[:90], "title": title[:160], "summary": re.sub(r"\s+", " ", desc)[:280],
                                     "published": (rel.get("date") or "")[:10], "deadline": ((t.get("tenderPeriod") or {}).get("endDate") or "")[:10],
                                     "value": val, "source": src, "url": url or (f"https://www.find-tender.service.gov.uk/Notice/{rel.get('id', '')}" if src == "Find a Tender" else "")}


T0 = time.time()


def main():
    global T0
    T0 = time.time()
    since = (dt.datetime.utcnow() - dt.timedelta(days=DAYS)).strftime("%Y-%m-%dT%H:%M:%S")
    p = ROOT / "data" / "tenders.json"
    out = {}
    if p.exists():
        cut = (dt.date.today() - dt.timedelta(days=365)).isoformat()
        for t in json.loads(p.read_text()).get("items", []):
            if t.get("published", "") >= cut:
                out[(t["buyer"].lower().strip() + "|" + t["title"].lower().strip())[:200]] = t
    # Find a Tender: cursor-paged OCDS release packages
    url = "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages?" + urllib.parse.urlencode({"updatedFrom": since, "limit": 100})
    pages = 0
    while url and pages < 400 and time.time() - T0 < MAX_SECONDS:
        d = fetch(url)
        if not d:
            break
        for rel in d.get("releases", []):
            keep(rel, "Find a Tender", out)
        url = (d.get("links") or {}).get("next")
        pages += 1
        time.sleep(1.5)
    print(f"Find a Tender pages {pages}, kept {len(out)}", file=sys.stderr)
    # Contracts Finder (its own 20-minute budget)
    T0 = time.time()
    n0 = len(out)
    url = "https://www.contractsfinder.service.gov.uk/Published/Notices/OCDS/Search?" + urllib.parse.urlencode({"publishedFrom": since[:10], "limit": 100})
    pages = 0
    while url and pages < 400 and time.time() - T0 < MAX_SECONDS:
        d = fetch(url)
        if not d:
            break
        for rel in d.get("releases", []):
            keep(rel, "Contracts Finder", out)
        url = (d.get("links") or {}).get("next")
        pages += 1
        time.sleep(1.5)
    print(f"Contracts Finder pages {pages}, kept {len(out) - n0}", file=sys.stderr)
    items = sorted(out.values(), key=lambda r: r["published"], reverse=True)
    (ROOT / "data" / "tenders.json").write_text(json.dumps({"generated": dt.date.today().isoformat(),
        "source": "Find a Tender and Contracts Finder (Cabinet Office)", "items": items[:150]}, ensure_ascii=False, separators=(",", ":")))
    print(json.dumps({"tenders": len(items)}))


if __name__ == "__main__":
    main()
