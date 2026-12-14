"""One page per London planning authority: /borough/<slug>/ and the list at /borough/.

Built every week by products.py (called from pages.py) from public data files only:
data/official.json (MHCLG planning statistics, Housing Delivery Test, new-home certificates, net additions),
data/indexes.json (Delivery and Construction Activity indexes), data/timeline.json (planning, pre-start and build times,
3-year start rate), data/classma.json (office-to-home), data/appeals.json (Planning Inspectorate), data/live.json
(pending schemes and approval odds), data/feed.json (latest filings) and data/borough.json (housing market).
No paid data appears here.

Names differ between sources ("Barking & Dagenham", "Kingston upon Thames", "LLDC"); key() maps them all to one slug.
"""
import json
import pathlib
import re
import html as H

ROOT = pathlib.Path(__file__).resolve().parent.parent

# slug -> display name, in the order of the GLA list
NAMES = {
    "barking-and-dagenham": "Barking and Dagenham", "barnet": "Barnet", "bexley": "Bexley", "brent": "Brent", "bromley": "Bromley",
    "camden": "Camden", "city-of-london": "City of London", "croydon": "Croydon", "ealing": "Ealing", "enfield": "Enfield",
    "greenwich": "Greenwich", "hackney": "Hackney", "hammersmith-and-fulham": "Hammersmith and Fulham", "haringey": "Haringey",
    "harrow": "Harrow", "havering": "Havering", "hillingdon": "Hillingdon", "hounslow": "Hounslow", "islington": "Islington",
    "kensington-and-chelsea": "Kensington and Chelsea", "kingston-upon-thames": "Kingston upon Thames", "lambeth": "Lambeth",
    "lewisham": "Lewisham", "merton": "Merton", "newham": "Newham", "redbridge": "Redbridge", "richmond-upon-thames": "Richmond upon Thames",
    "southwark": "Southwark", "sutton": "Sutton", "tower-hamlets": "Tower Hamlets", "waltham-forest": "Waltham Forest",
    "wandsworth": "Wandsworth", "westminster": "Westminster",
    "lldc": "London Legacy Development Corporation", "opdc": "Old Oak and Park Royal Development Corporation",
}
ALIAS = {"kingston": "kingston-upon-thames", "richmond": "richmond-upon-thames", "london-legacy-development-corporation": "lldc",
         "old-oak-and-park-royal-development-corporation": "opdc", "london": "city-of-london", "city": "city-of-london"}


def key(name):
    s = str(name or "").lower().replace("&", " and ")
    s = re.sub(r"^(london borough of|royal borough of|lb|rb)\s+", "", s.strip())
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return ALIAS.get(s, s)


def url(name):
    k = key(name)
    return f"/borough/{k}/" if k in NAMES else None


def link(name, style=""):
    """A borough name as a link to its page (plain text if it isn't a London planning authority)."""
    u = url(name)
    t = H.escape(str(name))
    return f'<a href="{u}" class="blk"{(" style=" + chr(34) + style + chr(34)) if style else ""}>{t}</a>' if u else t


def labels_to_slugs(label):
    """'RB Greenwich / LB Bexley' -> {'greenwich', 'bexley'}"""
    return {key(re.sub(r"^(LB|RB)\s+", "", x.strip())) for x in str(label or "").split("/")}


def _load(f):
    p = ROOT / "data" / f
    try:
        return json.loads(p.read_text())
    except Exception:  # noqa: BLE001
        return None


def _by(d, field=None):
    """dict or list of records -> {slug: record}"""
    out = {}
    if not d:
        return out
    items = d.items() if isinstance(d, dict) else ((r.get(field) or r.get("name") or r.get("borough"), r) for r in d)
    for k, v in items:
        out[key(k)] = v
    return out


def pct(v, d=0):
    return "–" if v is None else f"{v * 100:.{d}f}%"


def months(days, f=1.0):
    return "–" if days is None else f"{days * f / 30.44:.0f} months"


def nf(v):
    try:
        return f"{int(round(v)):,}"
    except (TypeError, ValueError):
        return "–"


def cmp_word(a, b, higher_good=True, close=0.03):
    if a is None or b is None:
        return ""
    if abs(a - b) <= close * max(abs(b), 1e-9):
        return "about the same as London"
    better = (a > b) == higher_good
    return ("better than" if better else "worse than") + " London"


def build(pages_mod, css=""):
    e = pages_mod.e
    off, ix, tl = _load("official.json") or {}, _load("indexes.json") or {}, _load("timeline.json") or {}
    cm, ap, lv = _load("classma.json") or {}, _load("appeals.json") or {}, _load("live.json") or {}
    fd, bo = _load("feed.json") or {}, _load("borough.json") or {}
    stl, exd = _load("stalled.json") or {}, _load("exit.json") or {}
    prj = _load("precedent.json") or {}
    mk = _load("markets.json") or {}
    rents = (mk.get("rents") or {}).get("boroughs") or {}
    rlon = (mk.get("rents") or {}).get("london") or {}
    PRB = {key(k): v for k, v in (prj.get("boroughs") or {}).items()}
    PLB = prj.get("labels") or {}
    STB = {key(b.get("lpa")): b for b in (stl.get("boroughs") or [])}
    EXB = {key(k): v for k, v in (exd.get("boroughs") or {}).items()}
    O, T, C, A = _by(off.get("boroughs")), _by(tl.get("boroughs")), _by(cm.get("boroughs"), "borough"), _by(ap.get("boroughs"))
    DI = _by((ix.get("delivery") or {}).get("boroughs"), "name")
    AI = _by((ix.get("activity") or {}).get("boroughs"), "name")
    BO = {key(v.get("name")): v for v in (bo.get("boroughs") or {}).values()} if isinstance(bo.get("boroughs"), dict) else _by(bo.get("boroughs"), "name")
    nD, nA = len(DI), len(AI)
    f = (tl.get("calibration") or {}).get("p50_factor", 1.0)
    TL_L, OL, CL, AL = tl.get("london") or {}, off.get("london") or {}, cm.get("london") or {}, ap.get("london") or {}
    areas = getattr(pages_mod, "AREAS", [])
    gen = max(x for x in [off.get("generated"), ix.get("generated"), tl.get("generated"), cm.get("generated")] if x) if any([off, ix, tl, cm]) else ""
    out, rows = {}, []
    # London-wide share of major decisions on time, weighted by decisions, when the file has no London figure
    _w = [((v.get("all_majors_2y") or {}).get("decided") or 0, (v.get("all_majors_2y") or {}).get("in_time")) for v in O.values()]
    _w = [(n, r) for n, r in _w if n and r is not None]
    LAM = sum(n * r for n, r in _w) / sum(n for n, _ in _w) if _w else None

    for slug, name in NAMES.items():
        o, t, c, a, d, ac, b = O.get(slug) or {}, T.get(slug) or {}, C.get(slug), A.get(slug), DI.get(slug), AI.get(slug), BO.get(slug) or {}
        md = o.get("major_dwellings_2y") or {}
        am = o.get("all_majors_2y") or {}
        hdt = o.get("hdt") or {}
        lmd = (OL.get("major_dwellings_2y") or {}).get("approval")
        lam = (OL.get("all_majors_2y") or {}).get("in_time") if (OL.get("all_majors_2y") or {}).get("in_time") is not None else LAM
        tp = (t.get("planning") or {}).get("p50")
        sr = t.get("start_rate_3y")
        # --- headline cards
        cards = []
        if d:
            cards.append((f'{d["score"]}<small>/100</small>', f'London Delivery Index · ranked {d["rank"]} of {nD}', "/delivery-index/"))
        if ac:
            cards.append((f'{ac["score"]}<small>/100</small>', f'Construction Activity Index · ranked {ac["rank"]} of {nA}', "/activity-index/"))
        if md.get("decided"):
            cards.append((pct(md.get("approval")), f'major housing applications approved (2 years) · London {pct(lmd)}', None))
        if am.get("in_time") is not None:
            cards.append((pct(am.get("in_time")), f'major decisions made on time · London {pct(lam)}', None))
        if tp:
            cards.append((months(tp, f), f'typical planning time, 10+ homes · London {months((TL_L.get("planning") or {}).get("p50"), f)}', "/timeline/"))
        if sr is not None:
            cards.append((pct(sr), f'of approved schemes start within 3 years · London {pct(TL_L.get("start_rate_3y"))}', "/timeline/"))
        kcards = "".join(f'<div{" class=lnk" if u else ""}>{"<a href=" + chr(34) + u + chr(34) + ">" if u else ""}<b>{v}</b><span>{e(l)}</span>{"</a>" if u else ""}</div>' for v, l, u in cards)

        # --- plain-English summary
        bits = []
        if d:
            bits.append(f"{name} ranks {d['rank']} of {nD} on the London Delivery Index, which measures how reliably planning turns into finished homes.")
        if md.get("decided"):
            bits.append(f"Over two years it approved {pct(md.get('approval'))} of {md['decided']} major housing applications ({cmp_word(md.get('approval'), lmd)}).")
        if tp and (TL_L.get("planning") or {}).get("p50"):
            bits.append(f"Planning decisions on schemes of 10+ homes typically take {months(tp, f)}, against {months(TL_L['planning']['p50'], f)} across London.")
        if hdt.get("measurement") is not None:
            pres = "presumption" in str(hdt.get("consequence", "")).lower()
            bits.append(f"In the {hdt.get('year')} Housing Delivery Test it delivered {pct(hdt['measurement'])} of the homes it needed"
                        + (", so the presumption in favour of sustainable development applies and housing schemes are harder to refuse." if pres else "."))
        summary = " ".join(bits) or f"Planning and delivery data for {name}."

        # --- sections
        sec = []
        if o:
            ap1 = o.get("applications_1y") or {}
            ov = o.get("appeals_overturned_2y") or {}
            li = []
            if md.get("decided"):
                li.append(f"<li><b>{md.get('granted', 0)} of {md['decided']}</b> major housing applications approved over two years ({pct(md.get('approval'))}; London {pct(lmd)})</li>")
            if am.get("decided"):
                li.append(f"<li><b>{am['decided']}</b> major decisions of all kinds, {pct(am.get('approval'))} approved and {pct(am.get('in_time'))} on time</li>")
            if ap1.get("received"):
                li.append(f"<li><b>{nf(ap1['received'])}</b> planning applications received and {nf(ap1.get('decided'))} decided in the year to {e(ap1.get('quarter', ''))}</li>")
            if ov.get("pct") is not None:
                li.append(f"<li><b>{ov['pct']:.1f}%</b> of major decisions overturned at appeal</li>")
            if hdt.get("measurement") is not None:
                li.append(f"<li>Housing Delivery Test {e(hdt.get('year'))}: <b>{pct(hdt['measurement'])}</b> of the homes needed ({nf(hdt.get('delivered'))} delivered against {nf(hdt.get('required'))} required). Consequence: {e(hdt.get('consequence') or 'none')}</li>")
            sec.append(("The official planning record", f"Government planning statistics for {e(off.get('ps2_period', 'the latest two years'))}.", '<ul class="bl">' + "".join(li) + "</ul>"))
        if t:
            def st(k, lbl):
                v, lv_ = (t.get(k) or {}).get("p50"), (TL_L.get(k) or {}).get("p50")
                w = min(100, round((v or 0) / max(v or 1, lv_ or 1) * 100))
                wl = min(100, round((lv_ or 0) / max(v or 1, lv_ or 1) * 100))
                return (f'<div class="tb"><span>{lbl}</span><i><b style="width:{w}%"></b></i><em>{months(v, f)}</em></div>'
                        f'<div class="tb lo"><span>London</span><i><b style="width:{wl}%"></b></i><em>{months(lv_, f)}</em></div>')
            body = st("planning", "Planning: valid to decision") + st("prestart", "Approval to start on site") + st("build", "Build: start to finish")
            body += (f'<p class="pd-note">From {nf(t.get("schemes"))} schemes of 10+ homes decided since 2010 ({nf(t.get("homes"))} homes). Typical (median) times, calibrated on schemes the model never saw. '
                     f'<a href="/timeline/">Run a scheme through the Timeline calculator →</a></p>')
            sec.append(("How long schemes take", "Typical times for London schemes of 10+ homes in this borough, next to London.", body))
        if c:
            ar = "too few decisions to rate" if c.get("approval_rate") is None or (c.get("decided_24m") or 0) < 5 else f"{pct(c['approval_rate'])} approved"
            body = (f'<ul class="bl"><li><b>{nf(c.get("filed_12m"))}</b> office-to-home (Class MA) applications in the last 12 months, proposing <b>{nf(c.get("homes_12m"))}</b> homes</li>'
                    f'<li><b>{ar}</b> over 24 months (London {pct(CL.get("approval_rate"))}){", median decision " + str(c["median_days"]) + " days" if c.get("median_days") else ""}</li>'
                    f'<li><b>{nf(c.get("pending"))}</b> waiting for a decision</li></ul>'
                    '<p class="pd-note"><a href="/class-ma/">Every borough in the Class MA tracker →</a></p>')
            sec.append(("Office-to-home (Class MA)", "Prior approvals to turn offices into homes.", body))
        if a:
            body = (f'<ul class="bl"><li><b>{nf(a.get("appeals"))}</b> planning appeals decided ({e(ap.get("window", "recent years"))}), <b>{pct(a.get("allowed"))}</b> allowed (London {pct(AL.get("allowed"))})</li>'
                    + (f'<li><b>{a["major_housing"]}</b> major housing appeals, {pct(a.get("major_allowed")) if a.get("major_allowed") is not None else "rate not available"} allowed</li>' if a.get("major_housing") else "")
                    + (f'<li>Median {a["median_weeks"]:.0f} weeks from appeal to decision</li>' if a.get("median_weeks") else "") + "</ul>")
            sec.append(("Planning appeals", "Decisions by the Planning Inspectorate.", body))
        en = o.get("epc_new_homes") or {}
        na = o.get("net_additions") or []
        if en.get("last_4q") or na:
            li = []
            if en.get("last_4q"):
                ch = en.get("change")
                li.append(f"<li><b>{nf(en['last_4q'])}</b> new homes given an energy certificate in the last four quarters"
                          + (f" ({'up' if ch > 0 else 'down'} {abs(ch) * 100:.0f}% on the four before)" if ch is not None else "") + "</li>")
            if na:
                yrs = (off.get("net_additions") or {}).get("years") or []
                li.append(f"<li><b>{nf(na[-1])}</b> net additional homes in {e(yrs[-1]) if yrs else 'the latest year'}"
                          + (f" (five-year average {nf(sum(na[-5:]) / len(na[-5:]))})" if len(na) >= 5 else "") + "</li>")
            if ac and ac.get("street") and ac["street"].get("total") is not None:
                li.append(f"<li><b>{nf(ac['street']['total'])}</b> street licences for building work in the last three months</li>")
            sec.append(("New homes being finished", "The most recent official counts.", '<ul class="bl">' + "".join(li) + '</ul><p class="pd-note"><a href="/signals/">London pipeline: approved, started and completed →</a></p>'))
        # pending schemes with odds
        pend = sorted([s for s in (lv.get("schemes") or []) if key(s.get("lpa")) == slug], key=lambda s: -(s.get("homes") or 0))[:5]
        if pend:
            li = "".join(f'<li><b>{e(s.get("site") or "Site")}</b><span>{nf(s.get("homes"))} homes · {e(s.get("type", ""))} application · ref {e(s.get("ref", ""))}</span>'
                         f'<em style="color:{"#3DDC97" if s.get("odds", 0) >= .8 else "#F5B544" if s.get("odds", 0) >= .6 else "#FF8A7A"}">{round(s.get("odds", 0) * 100)}%</em></li>' for s in pend)
            sec.append(("Biggest schemes waiting for a decision", "With Terrayne’s approval odds (beta).", f'<ul class="sl">{li}</ul><p class="pd-note"><a href="/live/">All pending schemes and how the odds work →</a></p>'))
        sb_ = STB.get(slug)
        if sb_ and sb_.get("sites"):
            free = [x for x in (stl.get("free") or []) if key(x.get("lpa")) == slug]
            li = (f'<li><b>{nf(sb_["sites"])}</b> approved schemes of 10+ homes with no start recorded ({nf(sb_["homes"])} homes)</li>'
                  f'<li><b>{nf(sb_["expiring12"])}</b> of them expire within 12 months</li>'
                  f'<li><b>{nf(sb_["high"])}</b> high priority: expiring soon with nothing applied for since approval</li>'
                  + "".join(f'<li><b>{e(x.get("site") or x.get("ref"))}</b>: {nf(x.get("homes"))} homes, expires {e(x.get("expiry"))}</li>' for x in free[:3]))
            sec.append(("Stalled sites", "Permissions with no start recorded. No start recorded doesn’t always mean not started.",
                        f'<ul class="bl">{li}</ul><p class="pd-note"><a href="/stalled-sites/">Every stalled site in London →</a></p>'))
        pb = PRB.get(slug)
        if pb and pb.get("decided"):
            top = sorted(pb["themes"].items(), key=lambda kv: -kv[1])[:4]
            li = f'<li><b>{nf(pb["refused"])}</b> of {nf(pb["decided"])} decisions on 10+ homes refused in the last five years</li>'
            li += "".join(f'<li>{e(PLB.get(k, k))}: cited in <b>{nf(v)}</b> refusal{"s" if v != 1 else ""}</li>' for k, v in top)
            if pb.get("appealed"):
                li += f'<li><b>{nf(pb["allowed"])}</b> of {nf(pb["appealed"])} appealed refusals were overturned</li>'
            sec.append(("Why schemes are refused here", f'Reasons recorded for {nf(pb["with_reasons"])} of {nf(pb["refused"])} refusals.',
                        f'<ul class="bl">{li}</ul><p class="pd-note"><a href="/precedent/">Find precedents for a site →</a></p>'))
        if EXB.get(slug):
            sec.append(("Homes for sale finishing soon", "From Terrayne Exit Intelligence (beta).",
                        f'<ul class="bl"><li><b>{nf(EXB[slug])}</b> for-sale homes forecast to finish in the next two years (approved schemes weighted by the borough’s start rate)</li></ul>'
                        f'<p class="pd-note"><a href="/exit/">Check exit pressure for a site →</a> · <a href="/supply/?borough={e(name)}">Supply Outlook for {e(name)} →</a></p>'))
        fresh = [r for r in (fd.get("rows") or []) if key(r.get("borough")) == slug][:5]
        if fresh:
            li = "".join(f'<li><b>{e(r.get("site", "Site"))}</b><span>{e(r.get("summary", ""))} Filed {e(r.get("valid", ""))} · {e(r.get("status", ""))}</span></li>' for r in fresh)
            sec.append(("Latest significant applications", "New filings in the last two months.", f'<ul class="sl">{li}</ul><p class="pd-note"><a href="/planning.html#feed">The London planning feed →</a></p>'))
        if b:
            li = []
            if b.get("price"):
                li.append(f"<li>Average home price <b>£{nf(b['price'])}</b>" + (f" ({b['price_12m']:+.1f}% on a year earlier, {e(b.get('price_month', ''))})" if b.get("price_12m") is not None else "") + "</li>")
            if b.get("new_price"):
                li.append(f"<li>Average new-build price <b>£{nf(b['new_price'])}</b></li>")
            if b.get("land_res_ha"):
                li.append(f"<li>Residential land value about <b>£{b['land_res_ha'] / 1e6:.0f}m</b> per hectare (government estimate)</li>")
            if b.get("vacant"):
                li.append(f"<li><b>{nf(b['vacant'])}</b> empty homes ({nf(b.get('vacant_long'))} empty for 6+ months, {e(b.get('vacant_year', ''))})</li>")
            if b.get("waiting_list"):
                li.append(f"<li><b>{nf(b['waiting_list'])}</b> households on the housing waiting list ({e(b.get('waiting_year', ''))})</li>")
            rr = rents.get(name)
            if rr and rr.get("rent"):
                beds = ", ".join(f"{lbl} £{nf(rr[k])}" for k, lbl in (("one", "1-bed"), ("two", "2-bed"), ("three", "3-bed")) if rr.get(k))
                vs = f"; London £{nf(rlon['rent'])}" if rlon.get("rent") else ""
                li.append(f"<li>Average private rent <b>£{nf(rr['rent'])}</b> a month" + (f" ({rr['change']:+.1f}% on a year earlier)" if rr.get("change") is not None else "") +
                          (f": {beds}" if beds else "") + f"{vs} (ONS, {e((mk.get('rents') or {}).get('month', ''))}, official statistics in development)</li>")
            if b.get("pop_now") and b.get("pop_10y"):
                py = b.get("pop_years") or ["now", "in 10 years"]
                li.append(f"<li>Population <b>{nf(b['pop_now'])}</b>, projected <b>{nf(b['pop_10y'])}</b> by {e(py[-1])}</li>")
            if li:
                sec.append(("Homes and people", "Official housing market and population figures.", '<ul class="bl">' + "".join(li) + "</ul>"))
        nb = [m for m in areas if slug in labels_to_slugs(m[2])]
        if nb:
            sec.append(("Momentum Index neighbourhoods here", "Regeneration areas Terrayne scores every week.",
                        '<div class="alist">' + "".join(f'<a href="/london/{m[5]}/"><b>{e(m[1])}</b><span>{e(m[2])}</span></a>' for m in nb) + "</div>"))

        secs = "".join(f'<div class="apc bsec"><div class="eyebrow">{e(h)}</div><p class="pd-note" style="margin:4px 0 12px">{sub}</p>{bd}</div>' for h, sub, bd in sec)
        title = f"{name}: planning approvals, delivery and timelines"
        html_ = f'''<section class="pd-h"><div class="wrap"><div class="crumb"><a href="/">Terrayne</a> › <a href="/borough/">Boroughs</a> › {e(name)}</div>
<div class="eyebrow">London planning authority · updated {e(gen)}</div><h1>{e(name)}</h1><p class="ap-lead">{e(summary)}</p></div></section>
<section class="ap-s" style="padding-top:6px"><div class="wrap"><div class="bk">{kcards}</div>
<div class="bgrid">{secs}</div>
<div class="ap-cta" style="margin-top:20px"><a class="btn" href="/#check">Check a postcode in {e(name)}</a><a class="btn ghost" href="/timeline/">Timeline calculator</a></div>
<p class="pd-note" style="margin-top:16px">Sources: MHCLG planning statistics and Housing Delivery Test, GLA Planning London Datahub, Planning Inspectorate, HM Land Registry, ONS and others (<a href="/sources/">all data sources</a>). Contains public sector information licensed under the Open Government Licence v3.0. Information, not advice.</p>
</div></section>'''
        out[f"/borough/{slug}/"] = pages_mod.page(f"{title} | Terrayne",
                                                  f"{name}: major housing approval rate, decisions on time, typical planning and build times, Class MA, appeals and the biggest pending schemes. Updated weekly from official data.",
                                                  f"/borough/{slug}/", css + BCSS + html_)
        rows.append((name, slug, d, md.get("approval"), tp, c))

    # --- the list of boroughs
    lis = "".join(
        f'<a class="br" href="/borough/{s}/"><b>{e(n)}</b><span>{("Delivery Index " + str(d["score"]) + " (#" + str(d["rank"]) + ")") if d else "Delivery Index –"}</span>'
        f'<span>{("Major housing approved " + pct(ap_)) if ap_ is not None else ""}</span><span>{("Planning " + months(tp, f)) if tp else ""}</span></a>'
        for n, s, d, ap_, tp, c in sorted(rows, key=lambda r: r[0]))
    html_ = f'''<section class="pd-h"><div class="wrap"><div class="crumb"><a href="/">Terrayne</a> › Boroughs</div>
<div class="eyebrow">London’s {len(rows)} planning authorities · updated {e(gen)}</div><h1>Every London borough, one page each.</h1>
<p class="ap-lead">How each borough decides, how long schemes take, how many start and finish, office-to-home approvals, appeals and the biggest schemes waiting for a decision. From official data, updated every week.</p></div></section>
<section class="ap-s" style="padding-top:6px"><div class="wrap"><div class="blist">{lis}</div>
<p class="pd-note" style="margin-top:16px">Compare all boroughs side by side in the <a href="/delivery-index/">London Delivery Index</a> and the <a href="/activity-index/">Construction Activity Index</a>.</p></div></section>'''
    out["/borough/"] = pages_mod.page("London boroughs: planning approvals, delivery and timelines | Terrayne",
                                      "One page for each of London’s planning authorities: approval rates, decisions on time, planning and build times, Class MA, appeals and pending schemes.",
                                      "/borough/", css + BCSS + html_)
    return out


BCSS = """<style>
.bk{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
.bk>div{background:#101E35;border:1px solid #24365A;border-radius:14px;padding:16px 18px}
.bk>div a{display:block;color:inherit;text-decoration:none}.bk>div.lnk:hover{border-color:var(--accent)}
.bk b{display:block;font-family:"JetBrains Mono",monospace;font-size:26px;color:#fff;font-weight:600}.bk b small{font-size:14px;color:#9FB0C8;margin-left:2px}
.bk span{display:block;color:#C9D3E3;font-size:13.5px;margin-top:4px;line-height:1.45}
.bgrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin-top:14px}
.bsec ul{list-style:none!important;margin:0;padding:0!important}.bsec li{padding-left:0!important}.bsec li::before,.bsec li::marker{content:none!important;display:none!important}.bsec .bl{list-style:none;margin:0;padding:0}.bsec .bl li{padding:8px 0;border-top:1px solid #1E2C46;color:#C9D3E3;font-size:14.5px;line-height:1.5}.bsec .bl li:first-child{border-top:0}.bsec .bl b{color:#fff;font-family:"JetBrains Mono",monospace;font-weight:600}
.bsec .sl{list-style:none;margin:0;padding:0}.bsec .sl li{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 12px;padding:9px 0;border-top:1px solid #1E2C46}.bsec .sl li:first-child{border-top:0}
.bsec .sl b{color:#fff;font-size:14.5px}.bsec .sl span{grid-column:1;color:#9FB0C8;font-size:13px;line-height:1.45}.bsec .sl em{grid-column:2;grid-row:1/3;align-self:center;font-style:normal;font-family:"JetBrains Mono",monospace;font-size:18px;font-weight:600}
.bsec .tb{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1.4fr) 84px;gap:10px;align-items:center;font-size:14px;color:#C9D3E3;padding:6px 0 0}
.bsec .tb i{height:8px;background:#16264A;border-radius:9px;overflow:hidden}.bsec .tb i b{display:block;height:100%;background:#F5B544;border-radius:9px}
.bsec .tb em{font-style:normal;text-align:right;font-family:"JetBrains Mono",monospace;color:#fff}
.bsec .tb.lo{padding:2px 0 10px;border-bottom:1px solid #1E2C46;font-size:12.5px;color:#9FB0C8}.bsec .tb.lo i b{background:#8FA3C4}.bsec .tb.lo em{color:#9FB0C8}
.bsec .alist{display:grid;gap:8px}.bsec a{color:var(--accent)}
.blist{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
.blist .br{display:flex;flex-direction:column;gap:3px;background:#101E35;border:1px solid #24365A;border-radius:12px;padding:14px 16px;color:inherit;text-decoration:none}
.blist .br:hover{border-color:var(--accent)}.blist .br b{color:#fff;font-size:15.5px}.blist .br span{color:#9FB0C8;font-size:12.5px;font-family:"JetBrains Mono",monospace}
@media(max-width:900px){.bk,.blist{grid-template-columns:repeat(2,minmax(0,1fr))}.bgrid{grid-template-columns:1fr}}
@media(max-width:560px){.bk,.blist{grid-template-columns:1fr}.bsec .tb{grid-template-columns:minmax(0,1fr) 64px;}.bsec .tb i{display:none}}
</style>"""
