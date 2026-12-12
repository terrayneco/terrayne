"""Street licences for building work by London borough, from DfT Street Manager open data (no key needed).

Counts scaffolding, hoarding, crane / mobile platform and site compound licences created in the last three full
months, by highway authority (London boroughs only; TfL red routes are left out). Writes data/streetworks.json,
used by scripts/indexes.py for the Construction Activity Index. Some boroughs don't record these licences in
Street Manager; they appear with no count rather than zero.
"""
import io, json, sys, zipfile, datetime as dt, urllib.request, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
UA = {"User-Agent": "terrayne.co data bot (hello@terrayne.co)"}
URL = "https://opendata.manage-roadworks.service.gov.uk/activity/{y}/{m:02d}.zip"
KINDS = {"scaffolding": "scaffolding", "hoarding": "hoarding", "crane_mobile_platform": "crane", "compound": "compound"}
BOROUGHS = ["Barking and Dagenham", "Barnet", "Bexley", "Brent", "Bromley", "Camden", "City of London", "Croydon", "Ealing", "Enfield",
            "Greenwich", "Hackney", "Hammersmith and Fulham", "Haringey", "Harrow", "Havering", "Hillingdon", "Hounslow", "Islington",
            "Kensington and Chelsea", "Kingston upon Thames", "Lambeth", "Lewisham", "Merton", "Newham", "Redbridge",
            "Richmond upon Thames", "Southwark", "Sutton", "Tower Hamlets", "Waltham Forest", "Wandsworth", "Westminster"]


def borough(ha):
    h = str(ha or "").upper().replace("&", "AND")
    for b in BOROUGHS:
        if b.upper() in h:
            return b
    if "KINGSTON" in h:
        return "Kingston upon Thames"
    if "RICHMOND" in h and "YORK" not in h:
        return "Richmond upon Thames"
    if "CITY OF WESTMINSTER" in h:
        return "Westminster"
    return None


def main():
    today = dt.date.today()
    first = today.replace(day=1)
    months = []
    for i in range(1, 4):
        m = (first - dt.timedelta(days=1))
        for _ in range(i - 1):
            m = (m.replace(day=1) - dt.timedelta(days=1))
        months.append((m.year, m.month))
    counts, seen, got = {}, set(), []
    for y, m in months:
        try:
            with urllib.request.urlopen(urllib.request.Request(URL.format(y=y, m=m), headers=UA), timeout=600) as r:
                z = zipfile.ZipFile(io.BytesIO(r.read()))
        except Exception as e:  # noqa: BLE001
            print(f"{y}-{m:02d}: {e}", file=sys.stderr)
            continue
        got.append(f"{y}-{m:02d}")
        for nm in z.namelist():
            try:
                j = json.loads(z.read(nm))
            except Exception:  # noqa: BLE001
                continue
            od = j.get("object_data") or {}
            k = KINDS.get(od.get("activity_type"))
            ref = od.get("activity_reference_number")
            if not k or j.get("event_type") != "ACTIVITY_CREATED" or ref in seen or od.get("cancelled") == "Yes":
                continue
            b = borough(od.get("highway_authority"))
            if not b:
                continue
            seen.add(ref)
            c = counts.setdefault(b, {"total": 0, "scaffolding": 0, "hoarding": 0, "crane": 0, "compound": 0})
            c["total"] += 1
            c[k] += 1
    (ROOT / "data" / "streetworks.json").write_text(json.dumps({"generated": today.isoformat(), "months": got,
        "source": "DfT Street Manager open data, activities", "boroughs": counts}, separators=(",", ":")))
    print(json.dumps({"months": got, "boroughs_reporting": len(counts), "total": sum(c["total"] for c in counts.values())}))


if __name__ == "__main__":
    main()
