#!/usr/bin/env python3
"""Terrayne Early Warning: a daily check of every site in a lender's loan book (Team and data-licence accounts).

  python3 scripts/early_warning.py [--dry-run] [--no-email]

For each saved place (with its deal details from Monitor: homes, stage, loan, the lender's own finish date, the
planning reference and the borrower's Companies House number, all optional) it:
  1. matches the site to its permission in the site engine's records (scripts/sites.py, private storage): by the
     planning reference if given, otherwise the nearest approved scheme of a similar size within 200 m;
  2. checks the permission: start or completion recorded, expiry with no start recorded, superseded or lapsed,
     the developer's own intended start passed;
  3. checks the programme: Terrayne's expected and worst-case finish against the lender's finish date, and grade moves;
  4. checks the site: every application made on or next to it in the last year (conditions discharged, changes,
     reserved matters, a lawful-start certificate, a new scheme), committee dates and appeals;
  5. reads the likely land owner (HM Land Registry company data, scripts/owners.py) and whether it is the borrower;
  5b. checks the borrower (Companies House): status, overdue accounts or confirmation statement, insolvency, new or
     satisfied charges, director resignations, and Gazette insolvency notices;
  6. reads exit pressure (beta): for-sale homes forecast to finish within 1.5 km around the same time, per year of
     new-build sales in that area, with the largest competing schemes named.
Results go to `site_checks` (one row per place) and dated, sourced warnings to `site_warnings` (kept while true,
cleared when not). New "act" and "watch" warnings are emailed once via the send-briefs Edge Function ({early}).
Needs SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY; CH_API_KEY for borrower checks; CRON_SECRET to email.
Standard library only. Every warning says where it came from; nothing inferred is presented as fact.
"""
import base64, json, math, os, re, sys, time, pathlib, datetime as dt, urllib.request, urllib.parse, urllib.error

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import sites as S  # noqa: E402

SB, KEY = os.environ.get("SUPABASE_URL", "").rstrip("/"), os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
CH = "https://api.company-information.service.gov.uk"
TODAY = dt.date.today()
LEVELS = ("act", "watch", "info", "good")


def sb(method, path, body=None, headers=None):
    h = {"apikey": KEY, "Authorization": f"Bearer {KEY}", "Content-Type": "application/json"}
    h.update(headers or {})
    req = urllib.request.Request(f"{SB}{path}", json.dumps(body).encode() if body is not None else None, h, method=method)
    with urllib.request.urlopen(req, timeout=60) as r:
        t = r.read().decode()
        return json.loads(t) if t else None


def private(name):
    import private_data
    raw = private_data.download_file(name, folder="sites")
    if raw is None:
        p = ROOT / ".cache" / "private" / f"sites-{name}"
        raw = p.read_bytes() if p.exists() else None
    return json.loads(raw) if raw else None


_OWN = None


def owners():
    global _OWN
    if _OWN is None:
        _OWN = (private("owners.json") or {}).get("owners") or {}
    return _OWN


def ago(iso):
    return (TODAY - dt.date.fromisoformat(iso[:10])).days


def norm_ref(r):
    return re.sub(r"[^A-Z0-9]", "", (r or "").upper())


# ---------- matching ----------
def match(pl, recs, by_ref):
    if pl.get("planning_ref"):
        hits = by_ref.get(norm_ref(pl["planning_ref"]), [])
        if pl.get("borough"):
            hits = [h for h in hits if h["lpa"] == pl["borough"]] or hits
        if hits:
            return max(hits, key=lambda r: r["decision"]), "exact", 0
    best = None
    for r in recs:
        if r["lat"] is None:
            continue
        dm = S.km(pl["lat"], pl["lon"], r["lat"], r["lon"]) * 1000
        if dm > 200:
            continue
        size = abs(math.log(max(10, pl["homes"]) / r["homes"])) if pl.get("homes") else 0.3
        sc = dm / 120 + size * 1.5 - (0.3 if not r["superseded"] else 0) - min(0.4, (r["decision"] > "2019") * 0.2)
        if best is None or sc < best[0]:
            best = (sc, r, dm, size)
    if not best:
        return None, None, None
    sc, r, dm, size = best
    conf = "strong" if dm <= 60 and size <= 0.25 else "likely" if dm <= 120 and size <= 0.6 else "possible"
    return r, conf, round(dm)


# ---------- Companies House ----------
class Companies:
    def __init__(self):
        k = os.environ.get("CH_API_KEY")
        self.auth = {"Authorization": "Basic " + base64.b64encode((k + ":").encode()).decode(), "User-Agent": "terrayne.co early warning"} if k else None
        self.cache = {}

    def get(self, path):
        if not self.auth:
            return None
        for i in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(CH + path, headers=self.auth), timeout=60) as r:
                    time.sleep(0.55)
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return None
                if e.code == 429:
                    time.sleep(60); continue
                if i == 2:
                    return None
            except Exception:  # noqa: BLE001
                if i == 2:
                    return None
                time.sleep(3)
        return None

    def check(self, num):
        if num in self.cache:
            return self.cache[num]
        out = {"number": num, "warnings": []}
        prof = self.get(f"/company/{num}")
        if not prof:
            out["error"] = "not found" if self.auth else "no key"
            self.cache[num] = out
            return out
        name = prof.get("company_name", "")
        url = f"https://find-and-update.company-information.service.gov.uk/company/{num}"
        out.update({"name": name, "status": prof.get("company_status"), "created": prof.get("date_of_creation"), "url": url})
        W = out["warnings"]
        st = (prof.get("company_status") or "").lower()
        if st and st != "active":
            W.append(("act", f"ch:status:{st}", f"Borrower’s company status is “{st.replace('-', ' ')}”", f"{name} ({num}) is no longer recorded as active at Companies House.", url, None))
        if prof.get("has_insolvency_history"):
            W.append(("act", "ch:insolvency", "Insolvency history at Companies House", f"{name} has an insolvency case recorded.", url + "/insolvency", None))
        acc = prof.get("accounts") or {}
        if acc.get("overdue"):
            W.append(("watch", "ch:accounts", "Borrower’s accounts are overdue", f"Accounts were due by {((acc.get('next_accounts') or {}).get('due_on') or acc.get('next_due') or '?')}.", url + "/filing-history", (acc.get("next_accounts") or {}).get("due_on")))
        cs = prof.get("confirmation_statement") or {}
        if cs.get("overdue"):
            W.append(("watch", "ch:confirmation", "Borrower’s confirmation statement is overdue", f"It was due by {cs.get('next_due', '?')}.", url + "/filing-history", cs.get("next_due")))
        ch = self.get(f"/company/{num}/charges?items_per_page=100") or {}
        items = ch.get("items", [])
        out["charges"] = {"total": len(items), "outstanding": sum(1 for c in items if c.get("status") == "outstanding")}
        for c in items:
            who = ", ".join(p.get("name", "") for p in (c.get("persons_entitled") or [])[:2]) or "a lender"
            cid = c.get("charge_code") or c.get("id") or c.get("created_on")
            if c.get("created_on") and ago(c["created_on"]) <= 180:
                W.append(("info", f"ch:charge:{cid}", f"New charge registered to {who}", "A new charge (usually security for a loan) was registered against the borrower. It may or may not relate to this site.", url + "/charges", c["created_on"]))
            if c.get("satisfied_on") and ago(c["satisfied_on"]) <= 180:
                W.append(("info", f"ch:satisfied:{cid}", f"Charge to {who} satisfied", "A charge against the borrower was marked as satisfied (repaid or released).", url + "/charges", c["satisfied_on"]))
        off = self.get(f"/company/{num}/officers?items_per_page=50") or {}
        for o in off.get("items", []):
            if o.get("resigned_on") and ago(o["resigned_on"]) <= 180 and o.get("officer_role") in ("director", "corporate-director"):
                W.append(("watch", f"ch:resigned:{o.get('name')}:{o['resigned_on']}", f"Director resigned: {o.get('name', '').title()}", "A director of the borrower resigned in the last six months.", url + "/officers", o["resigned_on"]))
        self.cache[num] = out
        return out


# ---------- exit pressure (beta), same method as /exit/ ----------
class Exit:
    def __init__(self):
        p = ROOT / "data" / "exit.json"
        self.e = json.loads(p.read_text()) if p.exists() else None
        self.pipe = (private("pipeline.json") or {}).get("schemes", [])

    def read(self, lat, lon, finish, own_ref=None, own_sale=0):
        e = self.e
        if not e or not finish:
            return None
        qs = e["quarters"]
        qk = S.qkey(finish)
        if qk not in qs:
            qi = 0 if qk < qs[0] else len(qs) - 1
        else:
            qi = qs.index(qk)
        comp = started = 0.0
        for c in e["cells"]:
            if S.km(lat, lon, c["lat"], c["lon"]) <= 1.5:
                for i, v in c["q"].items():
                    if abs(int(i) - qi) <= 4:
                        comp += v[0] + v[1]; started += v[0]
        comp = max(0.0, comp - own_sale)
        sold = sum(s[2] for s in e["sectors"].values() if s[2] and S.km(lat, lon, s[0], s[1]) <= 1.5) / (1 if e.get("sales_basis") == "per year" else 2)
        b = e.get("bands") or {}
        ratio = comp / sold if sold >= 10 else None
        band = None if ratio is None else "low" if ratio <= (b.get("p50") or 1) else "moderate" if ratio <= (b.get("p75") or 2) else "high" if ratio <= (b.get("p90") or 3) else "very high"
        lo, hi = dt.date.fromisoformat(finish) - dt.timedelta(days=365), dt.date.fromisoformat(finish) + dt.timedelta(days=365)
        named = sorted([{"ref": p["ref"], "lpa": p["lpa"], "site": p["site"], "sale": p["sale"], "exp": p["exp"], "state": p["state"],
                         "km": round(S.km(lat, lon, p["lat"], p["lon"]), 2)}
                        for p in self.pipe if p["ref"] != own_ref and p["sale"] >= 10 and S.km(lat, lon, p["lat"], p["lon"]) <= 1.5
                        and lo.isoformat() <= p["exp"] <= hi.isoformat()], key=lambda x: -x["sale"])[:6]
        prices = [s for s in e["sectors"].values() if s[2] and s[3] and S.km(lat, lon, s[0], s[1]) <= 1.5]
        nbmed = sorted(s[3] for s in prices)[len(prices) // 2] if prices else None
        res = sorted(s[5] for s in prices if s[5])[len([s for s in prices if s[5]]) // 2] if any(s[5] for s in prices) else None
        return {"finish": finish, "competing": round(comp), "started": round(started), "sold_per_year": round(sold), "ratio": round(ratio, 2) if ratio is not None else None,
                "band": band, "named": named, "nb_median": nbmed, "resale_median": res, "beta": True}


# ---------- one place ----------
def check(pl, recs, by_ref, comp, ex, committee, appeals_refs, gazette, stage_fn, rate_fn):
    W = []

    def warn(level, key, area, title, detail="", source="", url=None, dated=None):
        W.append({"level": level, "key": key, "area": area, "title": title[:200], "detail": (detail or "")[:600], "source": source[:120],
                  "url": url if url and re.match(r"https?://", url) else None, "dated": dated})
    r, conf, dm = match(pl, recs, by_ref)
    m = None
    if r:
        m = {k: r.get(k) for k in ("ref", "lpa", "site", "postcode", "homes", "type", "status", "decision", "expiry", "expiry_src", "start",
                                   "complete", "intended_start", "intended_finish", "superseded_by", "ownership", "sale", "rent", "affordable_pct", "desc")}
        m.update({"confidence": conf, "distance_m": dm})
        src = f"{r['lpa']} planning record, ref {r['ref']} (GLA Planning London Datahub)"
        link = "https://www.google.com/search?q=" + urllib.parse.quote(f"{r['ref']} {r['lpa']} planning")
        if conf == "possible":
            warn("info", "match:possible", "permission", "We’re not sure which permission this site is",
                 f"The nearest approved scheme is {r['site']} ({r['ref']}, {r['homes']} homes, {dm} m away). Add the planning reference to the deal so we check the right one.", src, link)
        exp = dt.date.fromisoformat(r["expiry"])
        left = (exp - TODAY).days
        exp_word = "recorded expiry" if r["expiry_src"] == "recorded" else "estimated expiry (3 years from the decision)"
        if r["complete"]:
            warn("good", "perm:complete", "permission", f"Completion recorded on {r['complete']}", "The borough records this scheme as completed.", src, link, r["complete"])
        elif r["start"]:
            warn("good", "perm:start", "permission", f"Start on site recorded on {r['start']}", "The borough records a start, so the permission has been implemented.", src, link, r["start"])
        elif r["superseded"]:
            warn("info", "perm:superseded", "permission", "A later permission replaces this one" + (f" ({r['superseded_by']})" if r["superseded_by"] else ""),
                 "Ask the borrower which permission is being built and add its reference to the deal.", src, link)
        elif r["lapsed"] or left < 0:
            warn("act", "perm:expired", "permission", f"Permission {exp_word} passed on {r['expiry']} with no start recorded",
                 "It may have lapsed, or started without the borough recording it. Ask the borrower for evidence of a lawful start (the CIL commencement notice, building control initial notice, or a lawful development certificate).", src, link, r["expiry"])
        elif left <= 183:
            warn("act", "perm:expiry6", "permission", f"Permission expires within 6 months ({r['expiry']}), no start recorded",
                 f"Based on the {exp_word}. Confirm the borrower’s plan to start lawfully before then.", src, link, r["expiry"])
        elif left <= 365:
            warn("watch", "perm:expiry12", "permission", f"Permission expires within 12 months ({r['expiry']}), no start recorded", f"Based on the {exp_word}.", src, link, r["expiry"])
        if not r["start"] and not r["complete"] and r.get("intended_start") and r["intended_start"] < (TODAY - dt.timedelta(days=183)).isoformat():
            warn("watch", "perm:intended", "programme", f"The developer’s intended start ({r['intended_start'][:7]}) has passed",
                 "The intended start date given in the planning record has passed by more than six months with no start recorded.", src, link)
        # readiness: applications that name this permission (condition discharges, reserved matters, amendments)
        rd = r.get("readiness")
        if rd:
            m["readiness"] = rd
            lab = {"discharge": "Condition details", "reserved": "Reserved matters", "amend": "Change to the permission"}
            for it in rd.get("items") or []:
                if not it.get("date") or ago(it["date"]) > 120:
                    continue
                lvl = "watch" if (it["state"] == "refused" or it["k"] == "amend") else "good" if it["state"] == "approved" else "info"
                cs = f" (condition{'s' if len(it['conds']) > 1 else ''} {', '.join(it['conds'][:6])})" if it.get("conds") else ""
                warn(lvl, f"site:{it['ref']}", "site", f"{lab[it['k']]} {it['state']}{cs}: {it['ref']}", it.get("text", ""),
                     f"{r['lpa']} planning record (GLA Planning London Datahub)", "https://www.google.com/search?q=" + urllib.parse.quote(f"{it['ref']} {r['lpa']} planning"), it["date"])
            if not r["start"] and not r["complete"]:
                if rd["stage"] == "ready":
                    warn("good", "ready:cleared", "permission", "Pre-start conditions look cleared",
                         f"Approved condition discharges cover the {rd['pre']} pre-start conditions we can see in the permission.", src, link)
                elif rd["stage"] == "none" and ago(r["decision"]) > 365:
                    warn("watch" if left <= 365 else "info", "ready:none", "permission", "No conditions discharged yet",
                         f"No application to discharge conditions names {r['ref']}, {round(ago(r['decision']) / 30.44)} months after approval. Most permissions need some conditions cleared before a lawful start.", src, link)
        # site activity since approval (on or next to the site; items already linked to the permission are skipped)
        acts = S.activity(r, max(dt.date.fromisoformat(r["decision"]), TODAY - dt.timedelta(days=365))) or []
        seen_refs = {it["ref"] for it in (rd or {}).get("items") or []}
        acts = [a for a in acts if a["ref"] not in seen_refs]
        for a in acts:
            if ago(a["date"]) > 120:
                continue
            lvl = {"lawful": "info", "discharge": "good", "reserved": "good", "amend": "watch", "new": "watch"}[a["k"]]
            warn(lvl, f"site:{a['ref']}", "site", f"{a['label']}: {a['ref']}", a["text"], f"{r['lpa']} planning record (GLA Planning London Datahub)",
                 "https://www.google.com/search?q=" + urllib.parse.quote(f"{a['ref']} {r['lpa']} planning"), a["date"])
        m["activity"] = acts[:8]
        cm = committee.get(f"{r['lpa']}|{r['ref']}")
        if cm and cm.get("date", "") >= TODAY.isoformat():
            warn("info", f"site:committee:{cm.get('date')}", "site", f"On a planning committee agenda: {cm.get('date')}", cm.get("committee", ""), f"{r['lpa']} committee papers", cm.get("page") or cm.get("url"), cm.get("date"))
        ap = appeals_refs.get(f"{r['lpa']}|{r['ref']}")
        if ap:
            m["appeal"] = {"allowed": bool(ap[0]), "date": ap[1]}
    # programme: Terrayne expected and worst case vs the lender's finish date
    homes = pl.get("homes") or (r["homes"] if r else None)
    fin = None
    lpa = (r["lpa"] if r else None) or pl.get("borough")
    if homes and lpa:
        bd = S.band(homes)
        bld, pre = stage_fn(lpa, bd, "build"), stage_fn(lpa, bd, "prestart")
        if bld:
            if r and r["complete"]:
                fin = None
            elif (r and r["start"]) or pl.get("stage") in ("construction", "started", "build"):
                base = dt.date.fromisoformat(r["start"]) if r and r["start"] else TODAY
                p50, var = bld[0], (bld[1] - bld[0]) ** 2
                e_ = base + dt.timedelta(days=round(p50)); w_ = base + dt.timedelta(days=round(p50 + var ** .5))
                if e_ < TODAY:
                    e_, w_ = TODAY + dt.timedelta(days=120), max(w_, TODAY + dt.timedelta(days=240))
                fin = {"exp": e_.isoformat(), "worst": w_.isoformat(), "from": "start"}
            elif pre:
                base = max(dt.date.fromisoformat(r["decision"]) + dt.timedelta(days=round(pre[0])), TODAY) if r else TODAY + dt.timedelta(days=round(pre[0]))
                p50, var = bld[0], (bld[1] - bld[0]) ** 2 + (pre[1] - pre[0]) ** 2
                fin = {"exp": (base + dt.timedelta(days=round(p50))).isoformat(), "worst": (base + dt.timedelta(days=round(p50 + var ** .5))).isoformat(), "from": "approval"}
    if fin and pl.get("finish"):
        mine = pl["finish"]
        gap = (dt.date.fromisoformat(fin["exp"]) - dt.date.fromisoformat(mine)).days / 30.44
        if mine < fin["exp"]:
            warn("watch" if gap < 9 else "act", "prog:finish", "programme", f"Your finish date ({mine[:7]}) is {round(gap)} months earlier than the typical London scheme like this",
                 f"Terrayne’s expected finish is {fin['exp'][:7]} and the worst case {fin['worst'][:7]}, from what similar schemes in {lpa} actually took.", "Terrayne Timeline (GLA London Development Database)", "https://terrayne.co/timeline/")
        elif mine >= fin["worst"]:
            warn("good", "prog:finish", "programme", "Your finish date allows for Terrayne’s worst case", f"Expected {fin['exp'][:7]}, worst case {fin['worst'][:7]}.", "Terrayne Timeline", "https://terrayne.co/timeline/")
    order = "ABCD"
    if pl.get("grade") and pl.get("grade_prev") and pl["grade"] in order and pl["grade_prev"] in order and order.index(pl["grade"]) > order.index(pl["grade_prev"]):
        warn("watch", f"prog:grade:{pl['grade_prev']}{pl['grade']}", "programme", f"Terrayne Grade moved from {pl['grade_prev']} to {pl['grade']}",
             "The timeline risk for this kind of scheme in this borough has worsened with the latest records.", "Terrayne Grades", "https://terrayne.co/products/timeline/#grades", (pl.get("grade_at") or "")[:10] or None)
    if rate_fn and lpa and not (r and (r["start"] or r["complete"])):
        br = rate_fn(lpa)
        if br and br < 0.6:
            warn("info", "prog:borough", "programme", f"{lpa}: only {round(br * 100)}% of approved schemes start within 3 years",
                 "A borough-wide pattern, not a judgement on this scheme.", "Terrayne Timeline (GLA London Development Database)", f"https://terrayne.co/borough/")
    # borrower
    bor = None
    num = (pl.get("company_number") or "").strip().upper()
    if re.fullmatch(r"[A-Z0-9]{8}", num):
        bor = comp.check(num)
        for lvl, key, title, detail, url, dated in bor.get("warnings", []):
            warn(lvl, key, "borrower", title, detail, "Companies House", url, dated)
        nm = re.sub(r"\W+", " ", (bor.get("name") or pl.get("borrower") or "")).strip().upper()
        if nm:
            for g in gazette:
                if re.sub(r"\W+", " ", g["name"]).strip().upper() == nm:
                    n0 = g["notices"][0]
                    warn("act", f"gazette:{n0.get('url')}", "borrower", f"Gazette notice: {n0['type']}", f"{g['name'].title()} appears in The Gazette’s insolvency notices.", "The Gazette", n0.get("url"), n0.get("date"))
        bor = {k: bor.get(k) for k in ("number", "name", "status", "created", "url", "charges", "error")}
    # land owner (HM Land Registry company ownership data, matched by address in scripts/owners.py)
    own = None
    if r:
        own = owners().get(f"{r['lpa']}|{r['ref']}")
        if own:
            src = "HM Land Registry company ownership data"
            o0 = own[0]
            oc = o0.get("company") or {}
            ost = (oc.get("status") or "").replace("-", " ")
            if oc and (ost not in ("active", "") or oc.get("insolvency")) and (o0.get("co") or "") != num:
                warn("watch", "owner:status", "site", f"Land owner {o0['name'].title()}: {ost if ost not in ('active', '') else 'insolvency history'} at Companies House",
                     "The company that appears to own the site isn't in good standing. Check who can deliver the land.", "Companies House", o0.get("ch"))
            if re.fullmatch(r"[A-Z0-9]{8}", num) and o0.get("co"):
                if any((o.get("co") or "").upper() == num for o in own):
                    warn("good", "owner:borrower", "borrower", "The borrower appears as the registered owner of the land",
                         f"{o0['name'].title()} holds title {o0['titles'][0]['t']} ({o0['titles'][0]['ten'].lower()}). Evidence: {o0['how']}.", src)
                else:
                    warn("watch", "owner:other", "borrower", f"The land looks to be owned by {o0['name'].title()}, not the borrower",
                         f"HM Land Registry lists {o0['name'].title()} (company {o0['co']}) on title {o0['titles'][0]['t']} at this address. It may be a group company or the land may be under contract: check the title register and the facility documents.",
                         src, o0.get("ch"))
            else:
                warn("info", "owner:likely", "site", f"Likely land owner: {o0['name'].title()}",
                     f"Evidence: {o0['how']}; freehold title {o0['titles'][0]['t']}. The title register is the legal record.", src, o0.get("ch"))
    # exit (beta)
    exr = None
    finish = pl.get("finish") or (fin and fin["exp"])
    if finish and not (r and r["complete"]):
        own = 0
        if r:
            own = r["sale"] or 0
        elif homes:
            own = round(homes * 0.6)
        exr = ex.read(pl["lat"], pl["lon"], finish, r["ref"] if r else None, own)
        if exr and exr["band"] in ("high", "very high"):
            warn("watch", f"exit:{exr['band']}", "exit", f"Exit pressure {exr['band']} (beta): {exr['competing']:,} competing for-sale homes due nearby",
                 f"Within 1.5 km, about {exr['competing']:,} for-sale homes are forecast to finish within a year of {finish[:7]}, against about {exr['sold_per_year']:,} new-build sales a year in the area. Beta: see the published test.",
                 "Terrayne Exit Intelligence (beta): GLA records + HM Land Registry", "https://terrayne.co/exit/")
    lv = {k: sum(1 for w in W if w["level"] == k) for k in LEVELS}
    return {"match": m, "programme": fin, "borrower": bor, "owners": own, "exit": exr, "summary": lv}, W


def main():
    dry, no_email = "--dry-run" in sys.argv, "--no-email" in sys.argv
    if not (SB and KEY):
        sys.exit("SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY not set")
    try:
        places = sb("GET", "/rest/v1/saved_places?select=id,owner,label,postcode,lat,lon,homes,stage,tall,loan,rate,borough,grade,grade_prev,grade_at,borrower,company_number,planning_ref,finish") or []
    except urllib.error.HTTPError as e:
        print(f"Early Warning is waiting for its database update (run supabase/2026-12-early-warning.sql): {e}")
        return
    plans, lic = {}, {p["id"]: p.get("api_access") for p in (sb("GET", "/rest/v1/profiles?select=id,api_access") or [])}
    keep = []
    for pl in places:
        if not (pl.get("lat") and 51.25 < pl["lat"] < 51.72):
            continue
        o = pl["owner"]
        if o not in plans:
            plans[o] = sb("POST", "/rest/v1/rpc/effective_plan", {"uid": o})
        if plans[o] == "enterprise" or lic.get(o):
            keep.append(pl)
    print(f"early warning: {len(keep)} sites on Team or licence accounts (of {len(places)} saved places)")
    if not keep:
        return
    recs = (private("schemes.json") or {}).get("schemes", [])
    if not recs:
        print("No site engine records in private storage yet (run the Timeline workflow, mode build or sites).")
        return
    by_ref = {}
    for r in recs:
        by_ref.setdefault(norm_ref(r["ref"]), []).append(r)
    stage_fn, rate_fn, _ = S.model()
    comp, ex = Companies(), Exit()
    load = lambda n: json.loads((ROOT / "data" / n).read_text()) if (ROOT / "data" / n).exists() else {}  # noqa: E731
    committee = load("committee.json").get("items", {})
    appeals_refs = load("appeals-refs.json")
    gazette = load("insolvency.json").get("recent", [])
    new_by_place = {}
    for pl in keep:
        try:
            res, W = check(pl, recs, by_ref, comp, ex, committee, appeals_refs, gazette, stage_fn, rate_fn)
        except Exception as e:  # noqa: BLE001
            print(f"place {pl['id']} failed: {type(e).__name__}: {e}", file=sys.stderr)
            continue
        print(f"  {pl['id']} {pl.get('label') or pl['postcode']}: {res['summary']} match={(res['match'] or {}).get('ref')} ({(res['match'] or {}).get('confidence')})")
        if dry:
            for w in W:
                print("     ", w["level"], w["area"], w["title"])
            continue
        now = dt.datetime.utcnow().isoformat() + "Z"
        sb("POST", "/rest/v1/site_checks?on_conflict=place_id", [{"place_id": pl["id"], "checked_at": now, **res}],
           {"Prefer": "resolution=merge-duplicates,return=minimal"})
        old = {w["key"]: w for w in (sb("GET", f"/rest/v1/site_warnings?select=id,key,level,cleared_at,emailed_at,first_seen&place_id=eq.{pl['id']}") or [])}
        rows = []
        for w in W:
            o = old.get(w["key"])
            row = {"place_id": pl["id"], **w, "last_seen": now, "cleared_at": None, "first_seen": now if (not o or o.get("cleared_at")) else o["first_seen"]}
            if not o or o.get("cleared_at"):
                if w["level"] in ("act", "watch"):
                    new_by_place.setdefault(pl["id"], []).append(w)
            rows.append(row)
        if rows:
            sb("POST", "/rest/v1/site_warnings?on_conflict=place_id,key", rows, {"Prefer": "resolution=merge-duplicates,return=minimal"})
        gone = [o["id"] for k, o in old.items() if k not in {w["key"] for w in W} and not o.get("cleared_at")]
        if gone:
            sb("PATCH", f"/rest/v1/site_warnings?id=in.({','.join(map(str, gone))})", {"cleared_at": now}, {"Prefer": "return=minimal"})
    if dry or no_email or not new_by_place or not os.environ.get("CRON_SECRET"):
        print(f"new warnings to email: {sum(len(v) for v in new_by_place.values())} (email {'skipped' if (dry or no_email or not os.environ.get('CRON_SECRET')) else 'sent'})")
        return
    body = {"early": [{"place_id": k, "items": v} for k, v in new_by_place.items()]}
    req = urllib.request.Request(f"{SB}/functions/v1/send-briefs", json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "x-cron-secret": os.environ["CRON_SECRET"]}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            print("emails:", r.read().decode())
        ids = ",".join(str(k) for k in new_by_place)
        sb("PATCH", f"/rest/v1/site_warnings?place_id=in.({ids})&emailed_at=is.null&level=in.(act,watch)", {"emailed_at": dt.datetime.utcnow().isoformat() + "Z"}, {"Prefer": "return=minimal"})
    except Exception as e:  # noqa: BLE001
        print("email failed:", e, file=sys.stderr)


if __name__ == "__main__":
    main()
