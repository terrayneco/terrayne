"""Corporate insolvency notices from The Gazette (official public record), for property and construction companies.

Reads corporate insolvency notices (winding-up, liquidation, administration) published in the last DAYS days via the
Gazette's open data feed, keeps companies whose names look like property, construction or development businesses,
and flags any that appear in data/developers.json (developers active at London planning appeals).
Writes public data/insolvency.json; shown on /signals/ and in the developers table. Run weekly by sitedata.yml.
Contains public sector information from The Gazette, Open Government Licence.
"""
import json, re, sys, time, datetime as dt, urllib.request, urllib.parse, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
UA = {"User-Agent": "terrayne.co data bot (hello@terrayne.co)", "Accept": "application/json"}
DAYS = 120
PROP = re.compile(r"\b(homes?|housing|developments?|developers?|construction|constructors?|builders?|building|build|properties|property|"
                  r"estates?|land|regeneration|contractors?|interiors|refurbishment|scaffolding|groundworks|civils?)\b", re.I)


def norm(n):
    n = re.sub(r"[^a-z0-9 ]", " ", str(n or "").lower())
    n = re.sub(r"\b(limited|ltd|plc|llp|the|co|company|in liquidation|in administration)\b", " ", n)
    return re.sub(r"\s+", " ", n).strip()


def fetch(u):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90) as r:
                return json.loads(r.read())
        except Exception as e:  # noqa: BLE001
            if i == 3:
                print("failed", u[:120], e, file=sys.stderr)
                return None
            time.sleep(5 * (i + 1))


def main():
    start = (dt.date.today() - dt.timedelta(days=DAYS)).isoformat()
    out, page = {}, 1
    while page <= 150:
        q = urllib.parse.urlencode({"categorycode": "G205000000", "start-publish-date": start, "results-page-size": 100, "results-page": page})
        d = fetch("https://www.thegazette.co.uk/insolvency/notice/data.json?" + q)
        es = (d or {}).get("entry") or []
        if isinstance(es, dict):
            es = [es]
        for e in es:
            name = e.get("title") or ""
            if not PROP.search(name):
                continue
            link = next((l.get("@href") for l in (e.get("link") or []) if "/notice/" in l.get("@href", "") and "data." not in l.get("@href", "")
                         and "/id/" not in l.get("@href", "")), "")
            code = str(e.get("f:notice-code") or "")
            kind = {"2441": "winding-up petition", "2442": "winding-up petition", "2443": "administration", "2452": "winding-up order",
                    "2410": "liquidator appointed", "2431": "liquidator appointed", "2432": "creditors' winding-up"}.get(code, "insolvency notice")
            out.setdefault(norm(name), {"name": name, "notices": []})["notices"].append(
                {"date": (e.get("published") or e.get("updated") or "")[:10], "type": kind, "code": code, "url": link})
        if len(es) < 100:
            break
        page += 1
        time.sleep(0.5)
    dev = ROOT / "data" / "developers.json"
    flagged = []
    if dev.exists():
        names = {norm(c["name"]): c["name"] for c in json.loads(dev.read_text()).get("companies", [])}
        flagged = [{"company": names[k], **out[k]} for k in names if k in out]
    items = sorted(out.values(), key=lambda v: max(n["date"] for n in v["notices"]), reverse=True)
    (ROOT / "data" / "insolvency.json").write_text(json.dumps({"generated": dt.date.today().isoformat(), "days": DAYS,
        "source": "The Gazette, corporate insolvency notices", "count": len(items), "developers_flagged": flagged,
        "recent": items[:60]}, ensure_ascii=False, separators=(",", ":")))
    print(json.dumps({"pages": page, "property_construction_companies": len(items), "developers_flagged": len(flagged)}))


if __name__ == "__main__":
    main()
