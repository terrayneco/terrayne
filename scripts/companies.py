"""Developer companies behind London planning appeals, matched to Companies House (needs CH_API_KEY).

Takes the companies that appealed on London schemes of 5+ homes (data/appeals.json "appellants", from the Planning
Inspectorate casework database), finds each one on Companies House (exact name match after normalising), and reads
its status, incorporation date and registered charges (mortgages and debentures): how many are outstanding, the latest
charge date and who holds it (the lender). Writes public data/developers.json; shown on /signals/.
Companies House data is public under the Open Government Licence. Rate limit: 600 requests / 5 minutes; we pause.
Run weekly by .github/workflows/sitedata.yml.
"""
import base64, json, os, re, sys, time, datetime as dt, urllib.request, urllib.parse, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
API = "https://api.company-information.service.gov.uk"


def norm(n):
    n = re.sub(r"[^a-z0-9 ]", " ", str(n or "").lower())
    n = re.sub(r"\b(limited|ltd|plc|llp|the|co|company)\b", " ", n)
    return re.sub(r"\s+", " ", n).strip()


def main():
    key = os.environ.get("CH_API_KEY")
    if not key:
        print("CH_API_KEY missing; skipping", file=sys.stderr)
        return
    auth = {"Authorization": "Basic " + base64.b64encode((key + ":").encode()).decode(), "User-Agent": "terrayne.co data bot"}

    def get(path):
        for i in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(API + path, headers=auth), timeout=60) as r:
                    time.sleep(0.55)
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return None
                if e.code == 429:
                    time.sleep(60)
                    continue
                if i == 2:
                    raise
            except Exception:  # noqa: BLE001
                if i == 2:
                    raise
                time.sleep(3)
        return None

    ap = json.loads((ROOT / "data" / "appeals.json").read_text())
    out = []
    for a in ap.get("appellants", [])[:250]:
        res = get("/search/companies?items_per_page=5&q=" + urllib.parse.quote(a["name"])) or {}
        hit = next((c for c in res.get("items", []) if norm(c.get("title")) == norm(a["name"])), None)
        if not hit:
            continue
        num = hit.get("company_number")
        prof = get(f"/company/{num}") or {}
        ch = get(f"/company/{num}/charges?items_per_page=100") or {}
        items = ch.get("items", [])
        outstanding = [c for c in items if c.get("status") == "outstanding"]
        latest = max(items, key=lambda c: c.get("created_on") or "", default=None)
        lender = ", ".join((latest or {}).get("persons_entitled", [{}])[0].get("name", "").split(",")[:1]) if latest and latest.get("persons_entitled") else ""
        out.append({"name": hit.get("title"), "number": num, "status": prof.get("company_status", ""),
                    "since": prof.get("date_of_creation", ""), "sic": (prof.get("sic_codes") or [])[:2],
                    "appeals": a["appeals"], "allowed": a["allowed"], "homes": a["homes"], "boroughs": a["boroughs"], "last_appeal": a["last"],
                    "charges": len(items), "outstanding": len(outstanding),
                    "latest_charge": (latest or {}).get("created_on", ""), "lender": lender[:80]})
    if len(out) < 10:
        print(f"Only {len(out)} companies matched; not writing", file=sys.stderr)
        return
    (ROOT / "data" / "developers.json").write_text(json.dumps({"generated": dt.date.today().isoformat(),
        "source": "Planning Inspectorate casework database + Companies House", "companies": out}, ensure_ascii=False, separators=(",", ":")))
    print(json.dumps({"matched": len(out), "with_charges": sum(1 for c in out if c["charges"])}))


if __name__ == "__main__":
    main()
