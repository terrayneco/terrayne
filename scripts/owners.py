#!/usr/bin/env python3
"""Likely land owners for London development sites, from HM Land Registry's company ownership data.

  python3 scripts/owners.py [--probe | --dry-run]

Reads the two free HM Land Registry datasets through the Use land and property data API (GitHub secret LR_API_KEY):
  CCOD  UK companies that own property in England and Wales (the monthly full file)
  OCOD  Overseas companies that own property in England and Wales (the monthly full file)
keeps titles in Greater London, and matches each live permission of 10+ homes from the site engine (private
sites/stalled.json and sites/pipeline.json, written by scripts/sites.py) to the company titles at its address:
  - candidates: freehold titles of whole properties (never flats, units, floors or leases) at the site's own postcode,
    or at postcodes whose centre is within 150 m (OS Code-Point Open);
  - an owner is kept only when independent evidence agrees (see match_site): the site's own name words in the title
    address (not just the street or area), house numbers that agree, the owner named after the site; a nearby postcode
    needs two of the site's name words. Anything weaker is dropped, so fewer sites get an owner but those shown hold up.
Each owning company is checked at Companies House (CH_API_KEY): status, insolvency, overdue filings and the lenders
holding outstanding charges. Writes private sites/owners.json ({"lpa|ref": [owner, ...]}), adds `owners` to private sites/stalled.json (sites.py
carries them over each week), and public data/owners.json with counts only.

Honest limits: these datasets list company and corporate owners only (no private individuals, who are never shown);
matching is by address, so every owner is "likely", with its title number and how it matched; the title register
(HM Land Registry, £7 a title) is the legal word. Title boundaries with title numbers are in the paid National Polygon
Service, which Terrayne doesn't use. Standard library only, apart from the shared helpers.
"""
import csv, io, json, math, os, re, sys, time, zipfile, pathlib, datetime as dt, urllib.request, urllib.error

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
API = "https://use-land-property-data.service.gov.uk/api/v1"
CACHE = ROOT / ".cache" / "lr"
PRIV = ROOT / ".cache" / "private"
ATTR = ("Contains HM Land Registry data © Crown copyright and database right "
        f"{dt.date.today().year}, used under HM Land Registry's licence for this data.")

GENERIC = set("""land site sites plot plots part parts former rear adjoining adjacent to the of and at on in by with
road rd street st lane ln avenue ave way place pl close gardens gdns garden square sq hill park terrace grove crescent
drive walk row court ct mews yard parade green view rise gate end side north south east west upper lower new old
london greater england house houses building buildings block blocks estate centre center unit units flat flats floor
ground first second third basement land/buildings known as being lying formerly comprising including bounded between
car parking garages garage depot works industrial premises property properties freehold leasehold title
ltd limited llp plc inc incorporated company co holdings investments investment developments development management group
spv propco uk nominee nominees trustee trustees services""".split())


def norm_pc(p):
    return re.sub(r"\s+", "", (p or "").upper())


def words(s):
    s = (s or "").lower().replace("&", " and ")
    return re.findall(r"[a-z][a-z']+|\d+[a-z]?", s)


def distinctive(s):
    return {w for w in words(s) if not w[0].isdigit() and w not in GENERIC and len(w) >= 3}


def numbers(s):
    """House numbers in an address, expanding short ranges like 12-14."""
    out = set()
    for a, b in re.findall(r"\b(\d{1,4})[a-z]?(?:\s*(?:-|to|–)\s*(\d{1,4}))?\b", (s or "").lower()):
        a = int(a)
        if b and 0 < int(b) - a <= 60:
            out.update(range(a, int(b) + 1))
        else:
            out.add(a)
    return out


def km(a, b, c, d):
    r = math.radians
    x = r(d - b) * math.cos(r((a + c) / 2))
    return 6371 * math.hypot(x, r(c - a))


# ---------- HM Land Registry API ----------
def api(path):
    key = os.environ.get("LR_API_KEY", "")
    if not key:
        raise SystemExit("LR_API_KEY is not set (GitHub secret).")
    req = urllib.request.Request(f"{API}{path}", headers={"Authorization": key, "Accept": "application/json",
                                                          "User-Agent": "Terrayne/1.0 (+https://terrayne.co; hello@terrayne.co)"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            body = e.read()[:400].decode("utf-8", "replace")
            if e.code >= 500 and attempt < 4:  # Land Registry's gateway has brief outages: wait and retry
                time.sleep(30 * (attempt + 1))
                continue
            raise SystemExit(f"Land Registry API {path}: HTTP {e.code}: {body}")
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt < 4:
                time.sleep(30 * (attempt + 1))
                continue
            raise SystemExit(f"Land Registry API {path}: {e}")


def full_file(ds):
    """Download the latest full file of a dataset (ccod / ocod) into .cache/lr; reuse it for 20 days."""
    CACHE.mkdir(parents=True, exist_ok=True)
    meta = api(f"/datasets/{ds}")["result"]
    res = [x for x in meta.get("resources", []) if "FULL" in (x.get("file_name") or "").upper()]
    if not res:
        raise RuntimeError(f"{ds}: no full file listed ({[x.get('file_name') for x in meta.get('resources', [])]})")
    name = sorted(res, key=lambda x: x["file_name"])[-1]["file_name"]
    p = CACHE / name
    if p.exists() and time.time() - p.stat().st_mtime < 20 * 86400:
        return p, name
    url = api(f"/datasets/{ds}/{name}")["result"]["download_url"]  # signed, valid for 10 seconds: start at once
    tmp = p.with_suffix(".part")
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Terrayne/1.0 (+https://terrayne.co)"}), timeout=600) as r, open(tmp, "wb") as f:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
    tmp.rename(p)
    print(f"{ds}: downloaded {name} ({p.stat().st_size / 1e6:.0f} MB)", file=sys.stderr)
    return p, name


def rows(path):
    z = zipfile.ZipFile(path)
    n = next(x for x in z.namelist() if x.lower().endswith(".csv"))
    yield from csv.DictReader(io.TextIOWrapper(z.open(n), encoding="utf-8-sig", errors="replace", newline=""))


HOLD = {}  # company number -> London titles it holds (all tenures)


def london_titles(overseas=False, path=None):
    """{postcode: [title, ...]} for Greater London titles in one file."""
    out, n = {}, 0
    for r in rows(path):
        if (r.get("Region") or "").upper() != "GREATER LONDON":
            continue
        pc = norm_pc(r.get("Postcode"))
        if not pc:
            continue
        props = []
        for i in range(1, 5):
            nm = (r.get(f"Proprietor Name ({i})") or "").strip()
            if nm:
                props.append({"name": nm, "co": (r.get(f"Company Registration No. ({i})") or "").strip().upper(),
                              "cat": (r.get(f"Proprietorship Category ({i})") or "").strip(),
                              "country": (r.get(f"Country Incorporated ({i})") or "").strip() if overseas else ""})
        if not props:
            continue
        for pr in props:
            if pr["co"]:
                HOLD[pr["co"]] = HOLD.get(pr["co"], 0) + 1
        pp = re.sub(r"[^0-9]", "", r.get("Price Paid") or "")
        out.setdefault(pc, []).append({"t": (r.get("Title Number") or "").strip(), "ten": (r.get("Tenure") or "").strip(), "p": int(pp) if pp else None,
                                       "a": (r.get("Property Address") or "").strip(), "d": (r.get("Date Proprietor Added") or "").strip(),
                                       "props": props, "os": overseas})
        n += 1
    print(f"{'OCOD' if overseas else 'CCOD'}: {n:,} London titles at {len(out):,} postcodes", file=sys.stderr)
    return out


# ---------- matching ----------
SUFFIX = set("""road rd street st lane ln avenue ave way place pl close gardens gdns square sq hill park terrace grove crescent
drive walk row parade rise gate broadway mews green vale passage embankment approach""".split())
PLACES = set("""london barking dagenham barnet bexley brent bromley camden croydon ealing enfield greenwich hackney hammersmith fulham
haringey harrow havering hillingdon hounslow islington kensington chelsea kingston thames lambeth lewisham merton newham redbridge
richmond southwark sutton tower hamlets waltham forest wandsworth westminster city stratford tottenham wembley leyton leytonstone
walthamstow hornsey brixton streatham peckham deptford woolwich eltham sidcup erith romford ilford hayes uxbridge southall acton
chiswick hanwell feltham twickenham wimbledon mitcham morden tooting battersea clapham balham putney hampstead kilburn willesden
harlesden kingsbury edgware hendon finchley hornchurch upminster chingford edmonton dalston bow poplar canary wharf isle dogs
whitechapel shoreditch holloway highbury archway kentish town catford norwood penge beckenham orpington barking dagenham surbiton
elephant castle kenton cricklewood southgate selsdon colindale fortune temple golders hackney bethnal nine elms vauxhall pimlico
thornton heath purley coulsdon greenford northolt ruislip wood green muswell crouch end forest gate east west north south ham""".split())


def street_words(s):
    """Words that are part of a street name in an address: the one to three words before Road, Street, Way..."""
    out = set()
    for seg in re.split(r"[,;()\n]", s or ""):
        w = words(seg)
        for i, x in enumerate(w):
            if x in SUFFIX and i > 0:
                for y in reversed(w[max(0, i - 3):i]):
                    if y[0].isdigit() or y in SUFFIX or y in ("the", "and", "of", "off", "at", "to", "land", "rear"):
                        break
                    out.add(y)
    return out


def whole(addr):
    """False for titles that are only part of a building: a flat, unit, floor, suite or 'part of'."""
    return not re.match(r"\s*(flat|apartment|unit|suite|room|shop|kiosk|store|office|offices|part|parts|ground|first|second|third|fourth|fifth|"
                        r"lower|upper|basement|floor|car\s*park(ing)?\s*space|parking|garage|the\s+(ground|first|second|third|basement)|\d+(st|nd|rd|th)\s+floor)\b",
                        addr or "", re.I)


def match_site(s, titles, near):
    """Owners of one site, only where several independent pieces of evidence agree (else nothing).

    Evidence counted: the same postcode; building or site-name words in the title address that aren't the street or
    the area ("Hambrough Tavern", "Police Station"); house numbers that agree; the owner's own name containing the
    site's words (development companies are often named after their site). Freehold titles of whole properties only:
    flats, units, floors and leases are never taken as the owner of a development site."""
    own_pc = norm_pc(s.get("postcode"))
    site = s.get("site") or ""
    dw, nums, sw = distinctive(site), numbers(site), street_words(site)
    if not dw:
        return []
    named = dw - sw - PLACES  # the site's own name words
    lead = " ".join(w for w in words(site)[:3] if w != "the")  # e.g. "griffin house"
    pcs = {own_pc} if own_pc else set()
    pcs |= set(near(s.get("lat"), s.get("lon")))
    cands = []
    for pc in pcs:
        for t in titles.get(pc, []):
            if t["ten"].lower() == "freehold" and whole(t["a"]) and dw & distinctive(t["a"]):
                cands.append((pc, t))
    # a word found in many nearby titles is the street or area ("Temple Fortune", "Addington"): never a site name
    df = {}
    for _, t in cands:
        for w in distinctive(t["a"]) & dw:
            df[w] = df.get(w, 0) + 1
    weak = {w for w, n in df.items() if n >= 4 and n / len(cands) >= 0.25}
    found = []
    for pc, t in cands:
        same = bool(own_pc) and pc == own_pc
        tw = distinctive(t["a"])
        common = dw & tw
        tn = numbers(t["a"])
        if nums and tn and not (nums & tn):
            continue  # both give house numbers and none agree: a neighbour, not the site
        if not nums and re.match(r"\s*(land|site|development|former|part)\b", site, re.I) and re.match(r"\s*\d", t["a"]):
            continue  # an unaddressed piece of land isn't the numbered house next to it
        num_ok = bool(nums and nums & tn)
        name_w = common & named - street_words(t["a"]) - weak
        street_ok = bool(common & sw)
        phrase = len(lead.split()) >= 2 and lead in " ".join(words(t["a"]))
        for p in t["props"]:
            in_name = bool(distinctive(p["name"]) & name_w)
            if same:
                ok = len(name_w) >= 2 or (name_w and num_ok) or (street_ok and num_ok) or (name_w and in_name and phrase)
            else:  # a nearby postcode needs more: two of the site's own name words
                ok = len(name_w) >= 2
            if not ok:
                continue
            ev = (["same postcode"] if same else ["postcode within 150 m"]) + \
                 ([f"site name ({', '.join(sorted(name_w))})"] if name_w else []) + \
                 ([f"street ({', '.join(sorted(common & sw))})"] if street_ok else []) + (["house number"] if num_ok else []) + \
                 (["owner named after the site"] if in_name else [])
            found.append((len(ev) + len(name_w), ev, t, p))
    if not found:
        return []
    best = max(f[0] for f in found)
    if len({re.sub(r"\W+", " ", f[3]["name"].upper()) for f in found if f[0] == best}) > 2:
        return []  # several different owners fit equally well (a business park, a parade): too uncertain to name one
    owners = {}
    for score, ev, t, p in sorted(found, key=lambda x: -x[0]):
        k = re.sub(r"\W+", " ", p["name"].upper()).strip()
        o = owners.setdefault(k, {"name": p["name"], "co": p["co"], "cat": p["cat"], "country": p["country"], "overseas": t["os"],
                                  "conf": "high", "how": ", ".join(ev), "score": score, "titles": []})
        if len(o["titles"]) < 5 and t["t"] not in [x["t"] for x in o["titles"]]:
            o["titles"].append({"t": t["t"], "ten": t["ten"], "a": t["a"][:160], "d": t["d"]})
    top = max(o["score"] for o in owners.values())
    out = sorted([o for o in owners.values() if o["score"] >= top - 1], key=lambda o: -o["score"])[:3]
    for o in out:
        o.pop("score", None)
        if o["co"]:
            o["ch"] = f"https://find-and-update.company-information.service.gov.uk/company/{o['co']}"
            o["london_titles"] = HOLD.get(o["co"], 0)
    return out


def nearby_fn():
    try:
        import signals
        pts = signals.postcode_points()
    except Exception as e:  # noqa: BLE001
        print("postcode points unavailable, own postcode only:", e, file=sys.stderr)
        return lambda lat, lon: []
    grid = {}
    for pc, (la, lo) in pts.items():
        grid.setdefault((round(la, 2), round(lo, 2)), []).append((pc, la, lo))

    def near(lat, lon):
        if lat is None or lon is None:
            return []
        out = []
        for dla in (-0.01, 0, 0.01):
            for dlo in (-0.01, 0, 0.01):
                for pc, la, lo in grid.get((round(lat + dla, 2), round(lon + dlo, 2)), []):
                    if km(lat, lon, la, lo) <= 0.15:
                        out.append(pc)
        return out
    return near


def companies(out):
    """Companies House for each owning company (CH_API_KEY): status, insolvency, overdue filings, and the lenders
    holding outstanding charges, i.e. who has lent against the company. A charge may not relate to this site."""
    if not os.environ.get("CH_API_KEY"):
        print("CH_API_KEY not set: owners kept without Companies House checks", file=sys.stderr)
        return
    import early_warning as EW
    ch, seen = EW.Companies(), {}
    for lst in out.values():
        for o in lst:
            n = re.sub(r"\s+", "", o.get("co") or "").upper()
            if not n:
                continue
            if n.isdigit():
                n = n.zfill(8)
            if not re.fullmatch(r"[A-Z0-9]{8}", n):
                continue
            if n not in seen:
                prof = ch.get(f"/company/{n}")
                info = None
                if prof:
                    acc, cs = prof.get("accounts") or {}, prof.get("confirmation_statement") or {}
                    chg = (ch.get(f"/company/{n}/charges?items_per_page=100") or {}).get("items", [])
                    outst = [c for c in chg if c.get("status") == "outstanding"]
                    lenders = []
                    for c in sorted(outst, key=lambda c: c.get("created_on") or "", reverse=True):
                        for pe in c.get("persons_entitled") or []:
                            nm = (pe.get("name") or "").strip()
                            if nm and nm.upper() not in [x.upper() for x in lenders]:
                                lenders.append(nm)
                    info = {"status": prof.get("company_status"), "insolvency": bool(prof.get("has_insolvency_history")),
                            "accounts_overdue": bool(acc.get("overdue")), "confirmation_overdue": bool(cs.get("overdue")),
                            "created": prof.get("date_of_creation"), "charges_outstanding": len(outst), "lenders": lenders[:4],
                            "latest_charge": (outst[0].get("created_on") if outst else None)}
                seen[n] = info
            if seen[n]:
                o["co"], o["ch"] = n, f"https://find-and-update.company-information.service.gov.uk/company/{n}"
                o["company"] = seen[n]
    bad = sum(1 for v in seen.values() if v and (v["status"] not in ("active", None) or v["insolvency"]))
    print(f"companies house: {len(seen)} owning companies checked, {bad} not active or with insolvency history", file=sys.stderr)


def private(name):
    import private_data
    raw = private_data.download_file(name, folder="sites")
    if raw is None:
        p = PRIV / f"sites-{name}"
        raw = p.read_bytes() if p.exists() else None
    return json.loads(raw) if raw else None


def main():
    probe, dry = "--probe" in sys.argv, "--dry-run" in sys.argv
    if probe:
        for ds in ("ccod", "ocod"):
            meta = api(f"/datasets/{ds}")["result"]
            print(ds, [x.get("file_name") for x in meta.get("resources", [])])
        p, _ = full_file("ccod")
        r = next(rows(p))
        print("columns:", list(r.keys()))
        return
    (pc_c, name_c), (pc_o, name_o) = full_file("ccod"), full_file("ocod")
    titles = london_titles(False, pc_c)
    for pc, ts in london_titles(True, pc_o).items():
        titles.setdefault(pc, []).extend(ts)
    near = nearby_fn()
    stalled = private("stalled.json") or {"sites": []}
    pipe = (private("pipeline.json") or {}).get("schemes", [])
    sites = {}
    for s in stalled.get("sites", []) + pipe:
        if s.get("ref") and s.get("lpa"):
            sites.setdefault(f"{s['lpa']}|{s['ref']}", s)
    out, hi = {}, 0
    for k, s in sites.items():
        o = match_site(s, titles, near)
        if o:
            out[k] = o
            hi += any(x["conf"] == "high" for x in o)
    sk = {f"{s['lpa']}|{s['ref']}" for s in stalled.get("sites", [])}
    st_m = sum(1 for k in out if k in sk)
    print(f"owners: {len(out):,} of {len(sites):,} live permissions matched ({hi:,} high confidence); stalled {st_m:,} of {len(sk):,}", file=sys.stderr)
    for k in (list(out) if "--all" in sys.argv else list(out)[:8]):
        print("  ", k, "|", sites[k].get("site"), "|", sites[k].get("postcode"), "->", "; ".join(f"{o['name']} ({o['conf']}, {o['how']}; {o['titles'][0]['a']})" for o in out[k]), file=sys.stderr)
    if dry:
        return
    companies(out)
    today = dt.date.today().isoformat()
    body = {"generated": today, "source": f"HM Land Registry {name_c}, {name_o}", "attribution": ATTR, "owners": out}
    PRIV.mkdir(parents=True, exist_ok=True)
    (PRIV / "sites-owners.json").write_text(json.dumps(body, separators=(",", ":"), ensure_ascii=False))
    for s in stalled.get("sites", []):
        o = out.get(f"{s['lpa']}|{s['ref']}")
        s["reasons"] = [r for r in s.get("reasons", []) if not r.startswith("Land owner ")]
        if o:
            s["owners"] = o
            for x in o:
                c = x.get("company") or {}
                st = (c.get("status") or "").replace("-", " ")
                if c and (st not in ("active", "") or c.get("insolvency")):
                    s["reasons"].append(f"Land owner {x['name'].title()} is {'recorded as ' + st if st not in ('active', '') else 'active but has an insolvency history'} at Companies House: the site may come to market.")
                elif c.get("accounts_overdue"):
                    s["reasons"].append(f"Land owner {x['name'].title()} is late filing its accounts at Companies House.")
        else:
            s.pop("owners", None)
    (PRIV / "sites-stalled.json").write_text(json.dumps(stalled, separators=(",", ":"), ensure_ascii=False))
    import private_data
    for n in ("owners.json", "stalled.json"):
        try:
            private_data.upload_file(PRIV / f"sites-{n}", n, folder="sites")
        except Exception as e:  # noqa: BLE001
            print(f"private upload of {n} failed:", e, file=sys.stderr)
    ov = sum(1 for o in out.values() if any(x["overseas"] for x in o))
    pub = {"generated": today, "source": "HM Land Registry: UK and overseas companies that own property (monthly)", "attribution": ATTR,
           "live_permissions": len(sites), "matched": len(out), "high": hi, "stalled": len(sk), "stalled_matched": st_m, "overseas_owned": ov}
    (ROOT / "data" / "owners.json").write_text(json.dumps(pub, separators=(",", ":"), ensure_ascii=False))


if __name__ == "__main__":
    main()
