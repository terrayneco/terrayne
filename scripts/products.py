import re
"""Product pages (/products/<slug>/) and the Solutions page (/solutions/), built by pages.py every Monday.

Seven products on one engine. Each page says honestly what is live today and what is still being built
(status chips: Live / Beta / In build), so nothing is sold before it exists. Figures come from the public
data files only (momentum.json top 10, classma.json, feed.json); no paid data appears here.
Edit PRODUCTS / STATUS here, never the generated HTML.
"""

HELLO = "hello@terrayne.co"
API_URL = "https://wpkfxynevyaxmiikzgsb.supabase.co/functions/v1/api"

# slug, name, status ("live" | "beta" | "build"), one-line promise
PRODUCTS = [
    ("property", "Terrayne Property", "live", "Where London is changing, and what’s planned around any site."),
    ("supply", "Terrayne Supply Outlook", "live", "London’s housing pipeline: homes approved, started and completed, and a forecast (beta) of what finishes next."),
    ("live", "Terrayne Odds", "beta", "Approval odds for London schemes, and the reasons they move."),
    ("timeline", "Terrayne Timeline", "live", "How long a London scheme will really take, what delay will cost, and an A to D grade."),
    ("stalled-sites", "Terrayne Stalled Sites", "live", "London sites with permission and no start, ranked by expiry."),
    ("monitor", "Terrayne Monitor & Early Warning", "live", "Your whole loan book, checked every morning, with sourced warnings and stress tests."),
    ("exit", "Terrayne Exit Intelligence", "beta", "Competing new homes when your scheme finishes, tested."),
    ("api", "Terrayne Index & API", "live", "The Momentum Index and Terrayne data, in your own systems."),
]
# Merged in Dec 2026; old addresses redirect to the section that now holds them
MERGED = {"/products/grades/": "/products/timeline/#grades", "/products/early-warning/": "/products/monitor/#early-warning",
          "/products/signals/": "/products/supply/#pipeline"}
STATUS = {"live": ("st-live", "Live"), "livebeta": ("st-live", "Live · forecast beta"), "beta": ("st-beta", "Beta"), "build": ("st-build", "In build")}

CSS = """<style>
.pd-h{padding:clamp(36px,7vh,80px) 0 10px}.pd-h h1{font-size:clamp(36px,6vw,66px);max-width:980px;margin:14px 0 18px;line-height:1.06}
.pd-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px}
.pd-card{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:22px;display:flex;flex-direction:column;gap:10px;min-width:0;color:inherit}
a.pd-card:hover{border-color:var(--accent)}
.pd-card .st-chip{align-self:flex-start}.pd-card h3{margin:0;font-size:21px}.pd-card p{margin:0;color:#c9d3e3;font-size:14.5px;line-height:1.6}
.pd-card .more{margin-top:auto;font-size:13px;color:var(--accent)}
.pd-two{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px}
.pd-list{list-style:none;padding:0;margin:8px 0 0}.pd-list li{padding:10px 0 10px 24px;position:relative;border-top:1px solid #1e2c46;color:#c9d3e3;line-height:1.55}
.pd-list li:first-child{border-top:0}.pd-list li::before{content:"";position:absolute;left:2px;top:18px;width:8px;height:8px;border-radius:2px;background:var(--accent)}
.pd-list.dim li::before{background:#3b5486}
.pd-k{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-top:6px}
.pd-k div{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px}
.pd-k b{display:block;font-family:var(--mono);font-size:28px;font-weight:500;color:#fff;letter-spacing:-.02em}
.pd-k span{display:block;color:var(--mute);font-size:13px;margin-top:6px;line-height:1.45}
.pd-scale{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.pd-scale div{border:1px solid var(--line);border-radius:14px;padding:16px;background:var(--panel)}
.pd-scale b{font-family:var(--serif);font-size:34px;color:#fff}.pd-scale p{margin:6px 0 0;font-size:13.5px;color:#c9d3e3;line-height:1.5}
.pd-code{background:#081120;border:1px solid var(--line);border-radius:12px;padding:16px;font-family:var(--mono);font-size:12.5px;line-height:1.6;color:#c9d3e3;overflow:auto;white-space:pre}
.pd-note{font-size:13px;color:var(--mute);line-height:1.6;margin-top:18px}
.sol{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.1fr);gap:18px;align-items:start;padding:28px 0;border-top:1px solid #1e2c46}
.sol:first-of-type{border-top:0}.sol h2{font-size:clamp(24px,3vw,34px);margin:8px 0 10px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.chips a{border:1px solid var(--line);border-radius:999px;padding:6px 12px;font-size:13px;color:#fff}.chips a:hover{border-color:var(--accent);color:var(--accent)}
@media(max-width:760px){.pd-two,.sol{grid-template-columns:1fr}.pd-scale{grid-template-columns:repeat(2,minmax(0,1fr))}}
</style>"""


def chip(st):
    c, t = STATUS[st]
    return f'<span class="st-chip {c}">{t}</span>'


def pct(v):
    return f"{v * 100:.1f}%" if v is not None else "–"


def ask(subject, label="Ask for early access", ghost=False):
    from urllib.parse import quote
    return f'<a class="btn{" ghost" if ghost else ""}" href="mailto:{HELLO}?subject={quote(subject)}" data-ev="early_access" data-evd="{subject}">{label}</a>'


def catalogue(e, current=None):
    cards = []
    for slug, name, st, line in PRODUCTS:
        if slug == current:
            continue
        cards.append(f'<a class="pd-card" href="/products/{slug}/">{chip(st)}<h3>{e(name)}</h3><p>{e(line)}</p><span class="more">Find out more →</span></a>')
    return f'<div class="pd-grid">{"".join(cards)}</div>'


def hero(e, slug, eyebrow, h1, lead, ctas):
    name, st = next((n, s) for sl, n, s, _ in PRODUCTS if sl == slug)
    return (f'<section class="pd-h"><div class="wrap"><div class="crumb"><a href="/">Terrayne</a> › <a href="/products/property/">Products</a> › {e(name)}</div>'
            f'{chip(st)} <span class="eyebrow" style="margin-left:10px">{eyebrow}</span><h1>{h1}</h1><p class="ap-lead">{lead}</p><div class="ap-cta">{ctas}</div></div></section>')


def today_next(today, nxt, title_today="Live today", title_next="Being built"):
    li = lambda xs, cls="": f'<ul class="pd-list {cls}">' + "".join(f"<li>{x}</li>" for x in xs) + "</ul>"
    return (f'<section class="ap-s" style="padding-top:12px"><div class="wrap pd-two">'
            f'<div class="apc"><div class="eyebrow">{title_today}</div>{li(today)}</div>'
            f'<div class="apc"><div class="eyebrow">{title_next}</div>{li(nxt, "dim")}</div></div></section>')


def more(e, slug):
    words = {6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}
    return f'<section class="ap-s"><div class="wrap"><h2>One engine, {words.get(len(PRODUCTS), len(PRODUCTS))} products</h2><p class="ap-sub">Every Terrayne product runs on the same official London data, read every week.</p>{catalogue(e, slug)}</div></section>'


# Questions shown on each product page (and as FAQPage data for search). Keep them true to what is live.
FAQS = {
    "/products/property/": [
        ("What can I use for free?", "Three postcode checks a month, London’s top 10 neighbourhoods and their pages, a preview of the planning feed and the office-to-home (Class MA) tracker, and a free sample Monday Brief. No card needed."),
        ("How often is it updated?", "Planning filings and decisions every Monday by 7am UK time. Station use, population and sale prices update when the government publishes them, from monthly to yearly."),
        ("What’s in Pro and Team?", "Pro (£29 a month) adds all 26 neighbourhoods with history and trends, unlimited postcode checks and reports, the Monday Brief and 10 saved places. Team (£99 a month, up to 5 people) adds same-day alerts, unlimited saved places, Planning Appraisals, Monitor, Timeline Reports and the API. <a href=\"/#pricing\">See pricing</a>."),
    ],
    "/products/timeline/": [
        ("Where do the timelines come from?", "From what London schemes actually took. Boroughs record each scheme’s validation, decision, start-on-site and completion dates in the GLA Planning London Datahub; Terrayne measures every scheme of 10+ homes decided since 2010, by borough, size and height. The tall-building approval (Gateway 2) time comes from the Building Safety Regulator’s latest published figures."),
        ("How accurate are they?", "Estimates are calibrated on how past schemes turned out, then tested on schemes the method never saw. The results, before and after calibration, are published on our <a href=\"/track-record/\">track record</a> page, good or bad."),
        ("What does the Timeline Report add?", "An A4 PDF for credit papers (£249, included in Team): the stage clock, worst case and delay cost, the borough’s official planning record, and the 10 nearest comparable completed schemes with their real dates and council references."),
        ("Is it advice?", "No. Timelines are statistical estimates from public records, a benchmark for your own judgement. A Terrayne Grade is a grade of timeline risk, not a credit rating."),
        ("How is a grade worked out?", "The scheme’s worst-case timeline is compared with London’s for schemes of the same size: A is shorter, B about average, C longer and D much longer or less certain. It drops one grade if the borough starts noticeably fewer approved schemes within 3 years than London does."),
        ("Where can I get a grade?", "Free on every result in the <a href=\"/timeline/\">Timeline calculator</a>, on every site in Monitor (Team), and in each Timeline Report."),
        ("Is a grade a credit rating?", "No. It describes a site’s timeline risk from public planning and building records. It says nothing about a borrower’s ability to repay and isn’t financial advice."),
    ],
    "/products/live/": [
        ("How are the odds worked out?", "A statistical model learns from London decisions on applications of 10+ homes since 2022 (earlier records hold almost only approvals): the borough, the scheme’s size, the type of application, whether it’s a tall building, and extras such as the borough’s recent approval rate when they’re shown to help. It’s retrained every week and scores the largest pending schemes."),
        ("How good are they?", "Each week the model is tested on the last 12 months of decisions it never saw, against simply guessing London’s average approval rate, and the result is published on the <a href=\"/live/\">odds page</a>, whatever it shows. On recent tests it hasn’t clearly beaten that simple guess, which is why Odds is in beta: use it to see what moves the odds, not as a forecast to rely on."),
        ("What doesn’t it know?", "Objections, officer recommendations, design changes and the politics of a committee. Treat the odds as a starting point and read the council record."),
        ("Does it cost anything?", "No. The odds, the test record and the office-to-home (Class MA) approval rates are free."),
    ],
    "/products/monitor/": [
        ("Who is Monitor for?", "Development lenders, funds and developers who need to keep an eye on many sites. It’s part of Team (£99 a month), and of a Terrayne licence for lenders."),
        ("How do I add sites?", "Save places one by one, or upload a CSV of up to 500 sites with homes, stage, tall building, loan and rate (there’s a template in your Dashboard). Each site gets a grade, expected finish, worst case and delay cost."),
        ("Who can see my loan details?", "Only you and the colleagues on your Team. Loan details are never shown publicly or shared."),
        ("How often does it update?", "Early Warning checks every site each morning. Grades and timelines refresh with the weekly data, with any grade change flagged and dated. Same-day alerts for big filings and decisions near your sites run every afternoon from Tuesday to Friday."),
        ("What does Early Warning check?", "Each loan’s own planning permission (expiry with no start, superseded, the developer’s intended start passed), applications on the site, Terrayne’s finish against yours, the borrower at Companies House and the Gazette, and exit pressure. Every warning shows its source and date."),
    ],
    "/products/supply/": [
        ("Where does the data come from?", "Homes approved, started and completed in schemes of 10+ homes come from London boroughs’ records in the GLA Planning London Datahub. The government’s counts of new homes certified each quarter (EPC register) and net additional homes each year (MHCLG Live Table 122) cover every new home."),
        ("Why are recent quarters marked provisional?", "Boroughs often record starts and completions a year or more late, and big schemes start in a single quarter, so recent figures rise later. Comparisons use settled years only."),
        ("How good is the forecast?", "It was calibrated on one period and tested on the next three years, which it never saw: London’s total came within about 1%. Borough figures are shared out by each borough’s recent energy certificates for new homes, which cut the typical borough miss from about 62% to 45%; that is still too rough to rely on, so the forecast stays in beta. The test is on the <a href=\"/supply/\">outlook page</a>."),
        ("Can I see it by developer?", "Not yet. The planning data doesn’t name applicants, so company-level pipelines need council records and Companies House. They’re being built."),
        ("Is it investment advice?", "No. Supply Outlook is data and analysis only and makes no recommendations to buy or sell any investment."),
    ],
    "/products/api/": [
        ("What’s free?", "The public top 10 of the Momentum Index, as open JSON updated every Monday, free to use with a credit to Terrayne."),
        ("Who can get an API key?", "Team members (£99 a month) and holders of a data licence. Create keys in your account under Profile."),
        ("What are the limits?", "1,000 calls a day per key, and up to 5 active keys. Keys are stored only in scrambled form, so copy yours when you create it."),
        ("Can we license the data?", "Yes. Licences for lenders, funds and data teams start from £6,000 a year and include Monitor, Timeline Reports for every deal and the API. <a href=\"mailto:charlie@terrayne.co?subject=Terrayne%20data%20licence\">Ask about a licence</a>."),
    ],
}


def build(pages_mod, pub, cm, feed, tline=None):
    """Return {path: html} for every product page and the Solutions page."""
    e, page0 = pages_mod.e, pages_mod.page

    def page(title, desc, path, body, *a, **k):
        qs = FAQS.get(path)
        if qs:
            sec = ('<section class="ap-s" style="padding-top:0"><div class="wrap"><div class="eyebrow">Questions</div><h2 style="margin:6px 0 14px">Good to know.</h2>'
                   + pages_mod.faq_html(qs) + '</div></section>')
            mark = '<section class="ap-s"><div class="wrap"><h2>One engine, '
            body = body.replace(mark, sec + mark, 1) if mark in body else body + sec
            if not a and "jsonld" not in k:
                k["jsonld"] = pages_mod.faq_ld(qs)
        return page0(title, desc, path, body, *a, **k)
    lon = cm.get("london", {})
    bs = sorted([b for b in cm.get("boroughs", []) if (b.get("decided_24m") or 0) >= 15 and b.get("approval_rate") is not None], key=lambda b: -b["approval_rate"])
    top = sorted(pub["areas"], key=lambda a: -a["s"])[:10]
    rows = feed.get("rows", [])
    big = [r for r in rows if (r.get("units") or r.get("homes") or 0) >= 50][:4]
    out = {}

    # ---------------- Property ----------------
    leader = top[0] if top else None
    body = hero(e, "property", "The shop window", "Where London is changing, and what’s planned around any site.",
                "The Momentum Index scores London’s regeneration neighbourhoods every week from planning, station use, population and sale prices. Check any postcode, follow your areas in the Monday Brief, and buy a one-off Postcode Report.",
                '<a class="btn" href="/#check">Check a postcode, free</a><a class="btn ghost" href="/london/">See the Index</a>')
    body += f'''<section class="ap-s" style="padding-top:8px"><div class="wrap"><div class="pd-k">
<div><b>{pub.get("tracked", 26)}</b><span>regeneration neighbourhoods tracked every week</span></div>
<div><b>{pub.get("tiles", 181)}</b><span>map squares across Greater London</span></div>
<div><b>7</b><span>official signals behind every score</span></div>
<div><b>{e(leader["s"]) if leader else "–"}</b><span>top score this week{(": " + e(leader["n"])) if leader else ""}</span></div></div></div></section>'''
    body += today_next(["<b>Momentum Index</b>: a 0 to 100 score for each neighbourhood, its trend and data confidence",
                        "<b>Postcode check</b>: every significant scheme within a 5, 10 or 20-minute walk, free",
                        "<b>Monday Brief</b> by 7am UK time every Monday, for your watchlist and saved places",
                        "<b>Postcode Report</b> (£12) and the TERRAYNE / AI <b>Planning Appraisal</b> (£99) as PDFs",
                        "<b>Planning tracker</b> and the <b>Class MA tracker</b>, updated weekly"],
                       ["Score history going back further, for every square on the map", "Manchester, as an experimental beta"], "Live today")
    body += more(e, "property")
    out["/products/property/"] = page("Terrayne Property: the Momentum Index, postcode checks and the Monday Brief | Terrayne",
                                      "Where London is changing and what’s planned around any site: the Momentum Index, free postcode checks, the Monday Brief and £12 Postcode Reports.",
                                      "/products/property/", CSS + body)

    # ---------------- Live ----------------
    brows = "".join(f'<div><b>{pct(b["approval_rate"])}</b><span>{e(b["borough"])} · {b["decided_24m"]} decided · median {b.get("median_days") or "–"} days</span></div>' for b in bs[:4])
    body = hero(e, "live", "Approval odds", "Will it get approved, and how fast?",
                "Terrayne Odds tracks how London boroughs decide: approval odds for every significant pending scheme, retrained every week on past London decisions and published with an honest test record, plus office-to-home (Class MA) approval rates by borough.",
                '<a class="btn" href="/live/" data-ev="live_open">See this week’s approval odds</a><a class="btn ghost" href="/class-ma/">Class MA tracker</a>')
    body += f'''<section class="ap-s" style="padding-top:8px"><div class="wrap"><div class="eyebrow">London office-to-home (Class MA), last 12 months</div><div class="pd-k">
<div><b>{pct(lon.get("approval_rate"))}</b><span>approved across London (decided in 24 months)</span></div>
<div><b>{lon.get("filed_12m", "–")}</b><span>applications filed</span></div>
<div><b>{lon.get("homes_12m", "–"):,}</b><span>homes proposed</span></div>
<div><b>{lon.get("median_days", "–")}</b><span>median days to a decision</span></div></div>
<div class="eyebrow" style="margin-top:22px">Highest approval rates (15+ decisions)</div><div class="pd-k">{brows}</div></div></section>''' if lon else ""
    body += today_next(["<b>Approval odds</b> (beta, free) for the largest pending schemes of 10+ homes, retrained weekly, with the main reasons",
                        "<b>A published test record</b>: accuracy on the last 12 months of decisions the model never saw",
                        "<b>Class MA approval rate and decision time</b> for every London borough",
                        "<b>Decided this week</b>: approvals and refusals of significant schemes near your areas"],
                       ["<b>Objections, officer recommendations and appeal history</b> in the model, to sharpen the odds",
                        "<b>Why it moved</b>: a plain-English reason every time a scheme’s odds change",
                        "<b>Odds alerts</b> for schemes near your saved places"], "Live in beta")
    body += more(e, "live")
    out["/products/live/"] = page("Terrayne Odds: approval odds for London planning applications | Terrayne",
                                  "How London boroughs decide: approval odds for significant pending schemes, with a published test record, and Class MA approval rates and decision times.",
                                  "/products/live/", CSS + body)

    # ---------------- Timeline (flagship) ----------------
    body = hero(e, "timeline", "The flagship · for lenders and developers", "How long will this scheme really take, and what will delay cost?",
                "The independent benchmark for London development timelines, built from what thousands of past schemes actually took: London boroughs record each scheme’s decision, start-on-site and completion dates in the GLA Planning London Datahub. For your site you get a likely finish, a worst case and the cost of every month of slippage. The calculator is free; the A4 Timeline Report with comparable schemes is £249, and included in Team. Lenders: a licence from £6,000 a year.",
                '<a class="btn" href="/timeline/" data-ev="timeline_open">Open the Timeline calculator</a>' + ask("Terrayne lender benchmark", "Join the free lender benchmark", True))
    body += '''<section class="ap-s" style="padding-top:8px"><div class="wrap pd-two">
<div class="apc"><div class="eyebrow">What a Timeline Report will show</div><ul class="pd-list">
<li><b>Expected finish</b> and <b>worst case</b> (the date only 1 in 10 similar schemes miss), in months from today</li>
<li><b>Each stage</b>: planning decision, pre-start conditions, Building Safety Regulator Gateway 2 for tall buildings, construction, completion</li>
<li><b>Delay cost per month</b> in £, from your loan, rate and costs, plus build-cost inflation on what is still to spend (ONS)</li>
<li><b>The main risks</b> behind the range, with the comparable schemes it rests on</li>
<li><b>A Terrayne Grade</b>, A to D, for the timeline risk</li></ul></div>
<div class="apc"><div class="eyebrow">Why it can be trusted</div><ul class="pd-list">
<li><b>Outcome data, not opinions</b>: what really happened on thousands of past London schemes</li>
<li><b>Published accuracy</b>: forecasts logged now and checked against what happens, on a public track-record page</li>
<li><b>Independent</b>: Terrayne doesn’t lend, build or broker</li>
<li><b>Sits beside your valuer and monitoring surveyor</b>, not instead of them</li></ul></div></div></section>
<section class="ap-s"><div class="wrap"><div class="apc"><div class="eyebrow">Free lender benchmark</div><h2 style="margin-top:6px">See how your book compares with the London market.</h2>
<p class="ap-sub">Share your past schemes’ timelines, anonymised, and get a free benchmark of how your loans compared with similar London schemes. Every lender who joins makes the forecasts sharper for all members. Individual lenders’ data is never shown to anyone else.</p>
<div class="ap-cta">''' + ask("Terrayne lender benchmark", "Join the benchmark") + '''</div></div></div></section>'''
    body += '''<section class="ap-s" id="grades" style="padding-top:8px"><div class="wrap"><div class="eyebrow">Terrayne Grades</div><h2 style="margin:6px 0 8px">One letter for a site’s timeline risk.</h2><p class="ap-sub">Every Timeline result carries a grade, A to D: how a scheme’s worst case compares with similar London schemes, one notch worse where its borough’s approved schemes start noticeably less often. Free on every calculator result, in Monitor and in every Timeline Report.</p><div class="pd-scale">
<div><b>A</b><p>Comparable schemes usually finish close to plan. Few known causes of delay.</p></div>
<div><b>B</b><p>Some slippage is normal here. Risks are known and manageable.</p></div>
<div><b>C</b><p>Delays are common for schemes like this. Plan contingency into the loan.</p></div>
<div><b>D</b><p>Long, uncertain timelines are likely: tall-building gateways, refusals, appeals or stalled neighbours.</p></div></div>
<p class="pd-note">A Terrayne Grade describes a site’s timeline risk from public planning and building records. It isn’t a credit rating, says nothing about a borrower’s ability to repay, and isn’t financial advice.  and the timeline forecasts behind each grade are tested on our <a href="/track-record/">track record</a>.</p></div></section>'''
    tl = tline.get("london", {}) if tline else {}
    if tl:
        m = lambda x: f"{x / 30.44:.0f}" if x else "–"
        body += f'''<section class="ap-s" style="padding-top:0"><div class="wrap"><div class="eyebrow">London, {tl["schemes"]:,} schemes of 10+ homes since 2010</div><div class="pd-k">
<div><b>{m(tl["planning"].get("p50"))} mo</b><span>typical planning decision (1 in 10 take {m(tl["planning"].get("p90"))}+)</span></div>
<div><b>{m(tl["prestart"].get("p50"))} mo</b><span>typical approval to start on site</span></div>
<div><b>{m(tl["build"].get("p50"))} mo</b><span>typical start to completion (1 in 10 take {m(tl["build"].get("p90"))}+)</span></div>
<div><b>{round((tl.get("start_rate_3y") or 0) * 100)}%</b><span>of approved schemes recorded as started within 3 years</span></div></div></div></section>'''
    body += today_next(["<b>Timeline calculator</b> (free): every London borough, by scheme size, with tall-building and delay-cost options",
                        "Planning, pre-start and construction times from borough records of decisions, starts and completions",
                        "A Terrayne Grade on every result",
                        "<b>Timeline Report</b> (£249, included in Team): an A4 PDF with the comparable past schemes behind it",
                        "Gateway 2 time for tall buildings from the Building Safety Regulator’s latest published figures",
                        "Each borough’s official planning record: approvals, decisions on time, appeals and the Housing Delivery Test",
                        "A published <a href=\"/track-record/\">track record</a> of forecasts against what happened"],
                       ["Gateway 3 (completion) waiting times, once the Regulator publishes enough of them",
                        "Timelines that allow for the approval odds of schemes still awaiting a decision"], "Live today", "Being built")
    body += more(e, "timeline")
    out["/products/timeline/"] = page("Terrayne Timeline: how long a London development will take, and delay cost | Terrayne",
                                      "The independent benchmark for London development timelines: likely finish, worst case and delay cost, from what thousands of past schemes actually took.",
                                      "/products/timeline/", CSS + body)

    # ---------------- Monitor ----------------
    body = hero(e, "monitor", "For development lenders and anyone watching sites", "Your whole London book, checked every morning.",
                "Upload a loan book, or save the sites you care about. Every site gets a grade, an expected and worst-case finish and a delay cost, Early Warning checks each one every morning, and a stress test shows what a late year would do to the whole book. Anyone can save places for the Monday Brief; the loan book is on Team and licences.",
                '<a class="btn" href="/demo/" data-ev="monitor_demo">Book a demo</a><a class="btn ghost" href="#early-warning">How Early Warning works</a><a class="btn ghost" href="/#pricing">See Team</a>')
    body += today_next(["<b>Loan-book upload</b> (Team): a CSV of sites with homes, stage, loan and rate",
                        "<b>One dashboard</b> for every loan: Terrayne Grade, expected and worst-case finish, delay cost per month",
                        "<b>Grade changes</b> flagged when a site’s timeline risk moves, plus CSV export for credit committees",
                        "<b>Same-day alerts</b> (Team) for big filings, approvals and refusals near every site, and the Monday Brief",
                        "<b>Early Warning</b> (Team): each loan matched to its own planning permission and checked every morning, with emailed warnings and a portfolio PDF. <a href=\"#early-warning\">More below</a>",
                        "<b>Likely land owner</b> on every matched site, from HM Land Registry, with a warning when it isn’t your borrower",
                        "<b>Stress test</b> (Team): every site 6 or 12 months late, the worst case everywhere, or tougher exits, in one click"],
                       ["<b>The owner’s lenders</b>: charges registered at Companies House against the company that owns each site"], "Live today")
    import radar_pages as _rp
    body += _rp.early_warning_section()
    body += more(e, "monitor")
    out["/products/monitor/"] = page("Terrayne Monitor and Early Warning: every London site or loan, checked daily | Terrayne",
                                     "Upload a loan book: every site's grade, expected finish and delay cost, Early Warning each morning with sources, stress tests and same-day planning alerts.",
                                     "/products/monitor/", CSS + _rp.SS_CSS + body)

    # ---------------- Index & API ----------------
    ex = top[0] if top else {"n": "Ilford", "s": 81, "c12": -6}
    code = ('GET https://terrayne.co/data/momentum.json\n\n{\n  "generated": "' + e(pub.get("generated", "")) + '",\n  "areas": [\n    { "n": "' + e(ex["n"]) + '", "s": ' + str(ex["s"])
            + ', "c12": ' + str(ex.get("c12") or 0) + ', "cf": ["' + e((ex.get("cf") or ["H"])[0]) + '", []] },\n    …\n  ]\n}')
    body = hero(e, "api", "For data teams", "The Momentum Index, in your own systems.",
                "The public top 10 of the Momentum Index is free to use with a credit, as open JSON updated every Monday. With an API key (Team, or a data licence for banks, funds, insurers and platforms) you get every neighbourhood, every map square, Timeline and Terrayne Odds.",
                '<a class="btn" href="#docs">Read the API docs</a>' + ask("Terrayne data licence", "Ask about a data licence", True))
    body += f'<section class="ap-s" style="padding-top:8px"><div class="wrap pd-two"><div class="apc"><div class="eyebrow">Free, with a credit</div><p style="color:#c9d3e3;line-height:1.6">The public top 10, updated every Monday by 7am UK time. Please credit “Terrayne Momentum Index” with a link to terrayne.co.</p><div class="pd-code">{code}</div></div>'
    body += '''<div class="apc"><div class="eyebrow">With an API key (Team or a data licence)</div><ul class="pd-list"><li>Every tracked neighbourhood with exact scores, signals, trends and confidence</li><li>Every map square with its exact score</li><li>Timeline aggregates and Terrayne Odds with their test record</li><li>Class MA approval rates by borough</li><li>1,000 calls a day per key, up to 5 keys</li></ul></div></div></section>
<section class="ap-s" id="docs" style="padding-top:0"><div class="wrap"><div class="apc"><div class="eyebrow">API docs</div><h2 style="margin:6px 0 10px">One endpoint, six resources.</h2>
<p style="color:#c9d3e3;line-height:1.6">Create a key in your account (Profile → API keys) and send it in the <code>x-api-key</code> header. Responses are JSON.</p>
<div class="pd-code">curl -H "x-api-key: ty_live_…" \\
  "''' + API_URL + '''?resource=index"

resource=index      every neighbourhood (city=london|manchester)
resource=tiles      every map square with exact scores (city=london|manchester)
resource=timeline   planning, pre-start and build times by borough and size
resource=live       approval odds for big pending schemes + the model’s test record
resource=classma    office-to-home (Class MA) approval rates by borough
resource=supply     Supply Outlook: forecast completions by quarter (London, borough, postcode district)
resource=usage      your calls today and your daily limit</div>
<p class="pd-note">Errors come back as {"error": "..."} with status 401 (key), 403 (plan), 429 (daily limit). Data updates weekly. Credit “Terrayne” when you publish figures.</p></div></div></section>'''
    body += more(e, "api")
    out["/products/api/"] = page("Terrayne Index & API: London Momentum Index data for your systems | Terrayne",
                                 "The public top 10 of the Momentum Index as free open JSON every Monday, and full Terrayne data under licence.",
                                 "/products/api/", CSS + body)

    # ---------------- Solutions ----------------
    def sol(id_, eyebrow, h, intro, jobs, ctas):
        cards = "".join(f'<a class="sj" href="{u}"><b>{q}</b><span>{a}</span><em>{t} →</em></a>' for q, a, t, u in jobs)
        cta = "".join(f'<a class="btn{"" if k == 0 else " ghost"}" href="{u}">{t}</a>' for k, (t, u) in enumerate(ctas))
        return (f'<div class="sol" id="{id_}"><div><div class="eyebrow">{eyebrow}</div><h2>{h}</h2><p class="sol-i">{intro}</p>'
                f'<div class="ap-cta" style="margin-top:14px">{cta}</div></div><div class="sjs">{cards}</div></div>')
    body = '''<section class="pd-h"><div class="wrap"><div class="crumb"><a href="/">Terrayne</a> › Solutions</div><div class="eyebrow">Who it’s for</div>
<h1>One engine, built around your decision.</h1><p class="ap-lead">Every Terrayne product runs on the same official London data. Pick who you are; each card answers one question.</p></div></section>
<style>.sol{gap:28px!important;padding:40px 0!important}.sol-i{color:#c9d3e3;line-height:1.6;margin:6px 0 0;font-size:16px;max-width:460px}
.sjs{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.sj{display:flex;flex-direction:column;gap:6px;background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px 16px 14px;color:inherit;text-decoration:none;transition:border-color .2s,transform .2s}
.sj:hover{border-color:var(--accent);transform:translateY(-2px)}.sj b{color:#fff;font-size:16px;line-height:1.3}.sj span{color:#9fb0c8;font-size:14px;line-height:1.5;flex:1}.sj em{font-style:normal;color:var(--accent);font-size:13.5px}
@media(max-width:820px){.sjs{grid-template-columns:1fr}}</style>
<section class="ap-s" style="padding-top:0"><div class="wrap">'''
    body += sol("lenders", "Development lenders", "Price and monitor timeline risk.", "Know how long each scheme will really take, what delay costs, and when something changes.", [
        ("Is the programme realistic?", "Likely and worst-case finish against similar London schemes, with the cost of each month of delay.", "Timeline calculator, free", "/timeline/"),
        ("What goes in the credit paper?", "An A–D timeline grade and an A4 report with the nearest completed comparables.", "Timeline Report and grades", "/products/timeline/#grades"),
        ("What’s changed on my book?", "Every site, land owner and borrower checked each morning, with dated, sourced warnings.", "Early Warning", "/products/monitor/#early-warning"),
        ("Will the homes sell?", "Competing for-sale homes finishing nearby when yours do.", "Exit check, beta", "/exit/")],
        [("The lenders page", "/lenders/"), ("Book a demo", "/demo/")])
    body += sol("developers", "Developers & planning consultants", "Find sites, judge the odds, plan the programme.", "From finding a site to getting it built, on the boroughs’ own records.", [
        ("Where are the sites?", "London permissions with no start recorded, ranked by how soon they expire, with the owning company where it can be confirmed.", "Stalled Sites", "/stalled-sites/"),
        ("Will it get approved?", "Odds for pending schemes, and what was approved or refused nearby and why.", "Odds and Precedent check", "/precedent/"),
        ("What’s blocking it?", "Conditions, discharges, reserved matters and section 106 for any permission.", "Readiness check, free", "/readiness/"),
        ("How long, and what do I tell the lender?", "A likely and worst-case finish and a grade lenders can read.", "Timeline calculator", "/timeline/")],
        [("How developers use Terrayne", "/developers/"), ("Planning Appraisal", "/planning-appraisal/")])
    body += sol("funds", "Funds & investors", "Read the London pipeline early.", "See where London’s new homes are coming, and where places are changing, before the market does.", [
        ("How many homes are coming, and when?", "New homes forecast by quarter for London and every borough, by tenure.", "Supply Outlook", "/supply/"),
        ("Where is London changing?", "A weekly score of how fast each neighbourhood is changing, with price headroom.", "Momentum Index", "/london/"),
        ("Which boroughs actually deliver?", "Planning speed, start rates and homes built, ranked.", "Delivery Index", "/delivery-index/"),
        ("Where are the opportunities?", "Permissions with no start, nearing expiry, and the company that owns the land.", "Stalled Sites", "/stalled-sites/")],
        [("Data and API", "/products/api/"), ("Book a demo", "/demo/")])
    body += sol("agents", "Estate & letting agents", "Know your patch better than anyone.", "Back up valuations and listings with what’s planned nearby, and hear about it first.", [
        ("What’s planned near this home?", "Every significant scheme within walking distance, with constraints.", "Postcode check, free", "/#check"),
        ("What’s new this week?", "New filings and decisions in your areas, by 7am every Monday.", "Monday Brief", "/monday-brief/"),
        ("What new homes are coming to my patch?", "Completions forecast by borough and quarter.", "Supply Outlook", "/supply/"),
        ("Something to hand a client?", "A one-off A4 report for any postcode, £12.", "Postcode Report", "/postcode-report/")],
        [("Start free", "/account.html?signup"), ("See plans", "/#pricing")])
    body += sol("retail", "Retail, leisure & services", "Open where customers are about to arrive.", "Count the homes and workspace coming near any site, years before people move in.", [
        ("How many people are coming?", "Homes and workspace planned within walking distance.", "Postcode check, free", "/#check"),
        ("When will they arrive?", "New homes forecast to finish by quarter in each borough.", "Supply Outlook", "/supply/"),
        ("Which areas are taking off?", "Neighbourhoods changing fastest, weekly.", "Momentum Index", "/london/"),
        ("Watch a shortlist", "Alerts when something big is filed or decided near your sites.", "Monitor", "/products/monitor/")],
        [("Start free", "/account.html?signup"), ("See plans", "/#pricing")])
    body += '</div></section>' + more(e, None)
    out["/solutions/"] = page("Solutions: Terrayne for lenders, developers, investors and agents | Terrayne",
                              "Terrayne for development lenders, developers and planning consultants, funds, agents and retailers: one engine on official London data.",
                              "/solutions/", CSS + body)
    out["/lenders/"] = lenders_page(pages_mod)
    out["/demo/"] = page("Book a demo | Terrayne", "Book a 20-minute Terrayne demo on your own London sites or loan book.", "/demo/", CSS + DEMO_BODY)
    out["/timeline/"] = timeline_tool(pages_mod)
    out["/live/"] = live_tool(pages_mod)
    out["/signals/"] = signals_tool(pages_mod)
    import json as _j, pathlib as _pl
    _lv = _pl.Path(__file__).resolve().parent.parent / "data" / "live.json"
    out["/track-record/"] = track_record(pages_mod, tline, _j.loads(_lv.read_text()) if _lv.exists() else None)
    try:
        import sys as _s
        _s.path.insert(0, str(_pl.Path(__file__).resolve().parent))
        import indexes as _ix
        _ix.main()
    except Exception as _e:  # noqa: BLE001
        print("indexes skipped:", _e)
    out["/sources/"] = sources_page(pages_mod)
    for _k, _u in (("delivery", "/delivery-index/"), ("activity", "/activity-index/")):
        _h = index_page(pages_mod, _k)
        if _h:
            out[_u] = _h
    try:  # Stalled Sites, Exit Intelligence (beta) and Early Warning: tool and product pages (scripts/radar_pages.py)
        import radar_pages
        import types
        _pm = types.SimpleNamespace(**{k: getattr(pages_mod, k) for k in dir(pages_mod) if not k.startswith("__")})
        _pm.page = page  # adds each product's questions
        out.update(radar_pages.build(_pm, CSS, LIVE_CSS, hero, today_next, more, e))
    except Exception as ex:  # noqa: BLE001
        import traceback; traceback.print_exc()
        print(f"site engine pages skipped: {ex}")
    for _old, _new in MERGED.items():  # merged products keep their old addresses working
        out[_old] = ('<!DOCTYPE html><html lang="en-GB"><head><meta charset="utf-8"><title>Moved | Terrayne</title>'
                     f'<meta name="robots" content="noindex"><link rel="canonical" href="https://terrayne.co{_new.split("#")[0]}">'
                     f'<meta http-equiv="refresh" content="0; url={_new}"></head><body style="background:#0B1628;color:#C9D3E3;font-family:sans-serif;padding:40px">'
                     f'<p>This page has moved: <a style="color:#F5B544" href="{_new}">continue</a>.</p></body></html>')
    try:  # one page per London planning authority, /borough/<slug>/
        import boroughs
        out.update(boroughs.build(pages_mod, CSS))
    except Exception as ex:  # noqa: BLE001
        import traceback; traceback.print_exc()
        print(f"borough pages skipped: {ex}")
    return out


TOOL_CSS = """<style>
.tt{display:grid;grid-template-columns:minmax(0,.9fr) minmax(0,1.4fr);gap:18px;align-items:start}
.tf{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:22px;display:grid;gap:14px}
.tf label{display:grid;gap:6px;font-size:13px;color:#c9d3e3}
.tf label[hidden]{display:none}
@media(max-width:480px){.tf .row2:first-of-type{grid-template-columns:1fr!important}}
.tf input,.tf select{background:#0b1628;border:1px solid #2c3f66;border-radius:8px;color:#fff;padding:11px 12px;font:inherit;font-size:15px;width:100%;box-sizing:border-box}
.tf .row2{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.tf .ck{display:flex;align-items:center;gap:10px;font-size:14px}.tf .ck input{width:auto}
.tf small{color:var(--mute);font-size:12px;line-height:1.45}
.to{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:22px;min-width:0}
.to .top{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}
.to .gr{display:flex;align-items:center;gap:14px}
.to .gl{width:64px;height:64px;border-radius:12px;display:grid;place-items:center;font-family:var(--serif);font-size:36px;border:1px solid}
.ttb2{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-top:18px}
.ttb2 div{background:#0b1628;border:1px solid #24365a;border-top:3px solid #3ddc97;border-radius:10px;padding:12px}
.ttb2 div.w{border-top-color:#F5B544}.ttb2 div.r{border-top-color:#ff8a7a}.ttb2 div.x{opacity:.45}
.ttb2 span{display:block;font-size:11.5px;color:#9fb0c8;min-height:2.6em;line-height:1.35}
.ttb2 b{display:block;font-family:var(--mono);font-weight:500;font-size:19px;color:#fff;margin-top:4px}
.ttb2 em{display:block;font-style:normal;font-family:var(--mono);font-size:11px;color:#9fb0c8;margin-top:3px}
.tk3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:16px;padding-top:14px;border-top:1px solid #24365a}
.tk3 span{display:block;font-size:12px;color:#9fb0c8}.tk3 b{font-family:var(--mono);font-weight:500;font-size:22px;color:#fff}
.why{list-style:none;padding:0;margin:16px 0 0}.why li{padding:8px 0;border-top:1px solid #1e2c46;font-size:14px;color:#c9d3e3;line-height:1.5}
.slip2{margin-top:14px;background:rgba(245,181,68,.08);border:1px solid rgba(245,181,68,.35);border-radius:10px;padding:12px 14px;font-size:14px;color:#e9dcc0}
.slip2 b{font-family:var(--mono);color:var(--accent)}
.off{margin-top:16px;border-top:1px solid #24365a;padding-top:14px}
.off h3{font-family:var(--sans);font-size:13px;font-weight:600;color:#fff;margin:0 0 10px;letter-spacing:.02em}
.offg{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.offg div{background:#0b1628;border:1px solid #24365a;border-radius:10px;padding:10px 12px}
.offg span{display:block;font-size:11.5px;color:#9fb0c8;line-height:1.35;min-height:2.6em}
.offg b{display:block;font-family:var(--mono);font-weight:500;font-size:18px;color:#fff;margin-top:3px}
.offg em{display:block;font-style:normal;font-family:var(--mono);font-size:11px;color:#9fb0c8;margin-top:2px}
.off p{font-size:12px;color:#9fb0c8;margin:10px 0 0;line-height:1.5}
@media(max-width:900px){.offg{grid-template-columns:1fr 1fr}}
@media(max-width:900px){.tt{grid-template-columns:1fr}.ttb2{grid-template-columns:repeat(2,minmax(0,1fr))}.tk3{grid-template-columns:1fr 1fr}}
</style>"""

TOOL_JS = r"""<script>
(function(){
var T=null,O=null,$=function(i){return document.getElementById(i)};
function pc(x){return x==null?"–":Math.round(x*100)+"%"}
function offHtml(b){var R=O&&O.boroughs&&O.boroughs[b];if(!R)return"";var L=O.london||{},md=R.major_dwellings_2y||{},am=R.all_majors_2y||{},ap=R.appeals_overturned_2y,h=R.hdt,cells=[];
 var a=md.approval!=null?md:am,lab=md.approval!=null?"major housing schemes":"all major schemes",La=(md.approval!=null?L.major_dwellings_2y:L.all_majors_2y)||{};
 cells.push('<div><span>Approved, '+lab+' (2 years)</span><b>'+pc(a.approval)+'</b><em>'+a.granted+' of '+a.decided+' · London '+pc(La.approval)+'</em></div>');
 if(am.in_time!=null)cells.push('<div><span>Major decisions made on time</span><b>'+pc(am.in_time)+'</b><em>13 weeks or agreed date</em></div>');
 if(ap)cells.push('<div><span>Major decisions overturned at appeal</span><b>'+ap.pct.toFixed(1)+'%</b><em>London median '+(L.appeals_overturned_median!=null?L.appeals_overturned_median.toFixed(1)+'%':'–')+'</em></div>');
 if(h&&h.measurement!=null)cells.push('<div><span>Housing Delivery Test '+h.year+'</span><b style="color:'+(h.measurement<0.75?'#ff8a7a':h.measurement<0.95?'#F5B544':'#3ddc97')+'">'+Math.round(h.measurement*100)+'%</b><em>'+(h.consequence&&h.consequence!=="None"?h.consequence:"no penalty")+'</em></div>');
 var notes=[];if(h&&/presumption/i.test(h.consequence||""))notes.push(b+" built "+Math.round(h.measurement*100)+"% of the homes it needed over three years, so the presumption in favour of sustainable development applies: housing schemes there are harder to refuse.");
 if(md.approval!=null&&La.approval!=null&&md.approval<La.approval-0.1)notes.push(b+" approved "+pc(md.approval)+" of major housing schemes in the last two years, well below London’s "+pc(La.approval)+".");
 return '<div class="off"><h3>Official planning record · '+b.replace(/[<>]/g,"")+'</h3><div class="offg">'+cells.join("")+'</div>'+(notes.length?'<p>'+notes.join(" ")+'</p>':'')+'<p>Source: MHCLG planning application statistics ('+(O.ps2_period||"")+') and Housing Delivery Test, via GOV.UK. Updated '+fd(O.generated)+'.</p></div>'}
function fd(x){var d=new Date(String(x).slice(0,10)+"T12:00:00Z");return isNaN(d)?String(x):d.toLocaleDateString("en-GB",{day:"numeric",month:"short",year:"numeric"})}
function g2w(){var G=O&&O.gateway2;return G?{p50:G.median_weeks,p90:G.worst_weeks}:{p50:20,p90:35}}
function mo(dd){return dd==null?null:dd/30.44}
function f1(x){return x==null?"–":(Math.round(x*10)/10).toFixed(x<10?1:0)}
function gbp(x){return "£"+(x>=10000?Math.round(x/1000)*1000:Math.round(x)).toLocaleString("en-GB")}
function bandOf(h){return h<50?"10-49":h<150?"50-149":h<500?"150-499":"500+"}
function pick(stage,b,bd,tall){ /* borough+band if enough data, else borough, else London band; tall uses the longer of that and London tall */
  var g=null,src="";
  var B=T.boroughs[b];
  if(B&&B.bands&&B.bands[bd]&&B.bands[bd][stage]&&B.bands[bd][stage].n>=8){g=B.bands[bd][stage];src=b+", "+bd+" homes"}
  else if(B&&B[stage]&&B[stage].n>=10){g=B[stage];src=b+", all sizes"}
  else if(T.bands[bd]&&T.bands[bd][stage]&&T.bands[bd][stage].n>=8){g=T.bands[bd][stage];src="London, "+bd+" homes"}
  else{g=T.london[stage];src="London, all schemes"}
  if(tall&&T.tall&&T.tall.tall&&T.tall.tall[stage]&&T.tall.tall[stage].n>=8&&T.tall.tall[stage].p50>g.p50){g=T.tall.tall[stage];src="London tall buildings (longer)"}
  return cal({p50:g.p50,p90:g.p90,n:g.n,src:src});
}
function cal(g){var C=(T&&T.calibration)||{},f=C.p50_factor||1,k=C.spread_factor||1;return{p50:g.p50*f,p90:f*(g.p50+k*(g.p90-g.p50)),n:g.n,src:g.src}}

function run(e){if(e)e.preventDefault();if(!T)return;
  var b=$("tb").value,h=Math.max(10,+$("th").value||10),tall=$("tt").checked,st=$("ts").value,
      loan=+$("tl").value||0,rate=(+$("tr").value||0)/100,oth=+$("to").value||0,bc=+(($("tbc")||{}).value)||0,g2=tall?(+$("tg").value||0)*7:0,bd=bandOf(h);
  var stages=[["planning","Planning decision"],["prestart","Pre-start (conditions, funding, contracts)"],["gw2","Gateway 2 (tall buildings)"],["build","Construction to completion"]];
  var skip={"pre":0,"approved":1,"building":3}[st];
  var P50=0,V=0,html="",why=[];
  stages.forEach(function(s,i){
    var on=i>=skip,x;
    if(s[0]==="gw2"){var gw=g2w();x=tall?{p50:g2,p90:Math.max(g2*1.5,gw.p90*7),src:"your allowance",n:0}:null}
    else x=pick(s[0],b,bd,tall);
    if(!on||!x||(s[0]==="gw2"&&!tall)){html+='<div class="x"><span>'+(i+1)+" · "+s[1]+'</span><b>'+(on?"not needed":"done")+'</b><em>&nbsp;</em></div>';return}
    if(s[0]==="build"&&st==="building")x={p50:x.p50/2,p90:x.p90/2,src:x.src+" (half remaining, assumed)",n:x.n};
    P50+=x.p50;V+=Math.pow(Math.max(0,x.p90-x.p50),2);
    var spread=x.p90/(x.p50||1),cls=s[0]==="gw2"?"w":spread>2.2?"r":spread>1.6?"w":"";
    html+='<div class="'+cls+'"><span>'+(i+1)+" · "+s[1]+'</span><b>'+f1(mo(x.p50))+' mo</b><em>worst '+f1(mo(x.p90))+' mo</em></div>';
    if(x.n)why.push(s[1]+": typical "+f1(mo(x.p50))+" months, 1 in 10 take "+f1(mo(x.p90))+"+ ("+x.src+", "+x.n+" schemes).");
  });
  $("clock").innerHTML=html;var P90=P50+Math.sqrt(V);
  var m50=mo(P50),m90=mo(P90),inf=(MK&&MK.build_costs&&MK.build_costs.change_12m_pct!=null)?MK.build_costs.change_12m_pct/100:0,infm=bc&&inf?bc*(Math.pow(1+inf,1/12)-1):0,cost=loan*rate/12+oth+infm;
  $("k50").textContent="Month "+Math.round(m50);$("k90").textContent="Month "+Math.round(m90);$("kc").textContent=cost?gbp(cost):"–";
  $("slip").innerHTML=cost?"If it runs to the worst case, the extra <b>"+f1(m90-m50)+" months</b> would cost about <b>"+gbp((m90-m50)*cost)+"</b> in interest and holding costs.":"Add your loan, rate and monthly costs to price each month of delay.";
  // Grade: this scheme's worst case against London's for the same size, then the borough's record of starting approved schemes
  var L50=0,LV=0,LI={planning:0,prestart:1,build:3};["planning","prestart","build"].forEach(function(k){if(LI[k]>=skip){var g=cal((T.bands[bd]&&T.bands[bd][k]&&T.bands[bd][k].n>=8)?T.bands[bd][k]:T.london[k]),h=(k==="build"&&st==="building")?.5:1;L50+=g.p50*h;LV+=Math.pow((g.p90-g.p50)*h,2)}});var L90=L50+Math.sqrt(LV);
  var r=L90?P90/L90:1,gi=r<=0.92?0:r<=1.08?1:r<=1.3?2:3;
  var B=T.boroughs[b],sr=B&&B.start_rate_3y,Lsr=T.london.start_rate_3y;
  if(st!=="building"&&sr!=null&&Lsr!=null&&sr<Lsr-0.1){gi=Math.min(3,gi+1);why.push(b+" records a start within 3 years for "+Math.round(sr*100)+"% of approved schemes, against "+Math.round(Lsr*100)+"% across London.")}
  else if(sr!=null)why.push(b+" records a start within 3 years for "+Math.round(sr*100)+"% of approved schemes (London "+Math.round((Lsr||0)*100)+"%).");
  if(tall){var G=O&&O.gateway2;why.push("Tall building: Building Safety Regulator Gateway 2 approval is needed before work starts. The statutory target is 12 weeks"+(G?"; the Regulator’s latest published median for new tall buildings is "+G.median_weeks+" weeks ("+Math.round(G.approval_rate*100)+"% approved, to "+fd(G.as_of)+"), and "+G.worst_weeks+" weeks for complex cases, used here as the worst case":"")+".")}
  var G=["A","B","C","D"][gi],C=["#3ddc97","#D8C9A3","#F5B544","#ff8a7a"][gi];
  $("gl").textContent=G;$("gl").style.color=C;$("gl").style.borderColor=C;$("gl").style.background=C+"14";
  $("gt").textContent=["Lower timeline risk than similar London schemes","About average for similar London schemes","Longer than similar London schemes","Much longer or less certain than similar schemes"][gi];
  $("why").innerHTML=why.map(function(w){return "<li>"+w.replace(/[<>]/g,"")+"</li>"}).join("");
  $("off").innerHTML=offHtml(b);
  $("out").hidden=false;
  try{if(window.tyTrack)tyTrack("timeline_run",b+"|"+bd)}catch(_){}
}
var MK=null;fetch("/data/markets.json",{cache:"no-cache"}).then(function(r){return r.ok?r.json():null}).then(function(d){MK=d;var b=d&&d.build_costs;if(b&&$("tbcs"))$("tbcs").textContent="New housing build prices rose "+b.change_12m_pct+"% in the 12 months to "+b.latest+" (ONS). Each month’s delay adds that inflation on what is still to spend.";if(T)run()}).catch(function(){});
var OF=fetch("/data/official.json",{cache:"no-cache"}).then(function(r){return r.ok?r.json():null}).then(function(d){O=d;if(d&&d.gateway2&&$("tg")&&!new URLSearchParams(location.search).get("g2")){$("tg").value=d.gateway2.median_weeks;$("tgs").textContent="The Building Safety Regulator’s latest median for new tall buildings is "+d.gateway2.median_weeks+" weeks (to "+fd(d.gateway2.as_of)+"); the statutory target is 12."}if(T)run()}).catch(function(){});
fetch("/data/timeline.json",{cache:"no-cache"}).then(function(r){return r.ok?r.json():null}).then(function(d){
  if(!d||!d.london){$("tmsg").textContent="The Timeline data is being built. Please check back shortly.";return}
  T=d;var bs=Object.keys(d.boroughs).sort();$("tb").innerHTML=bs.map(function(b){return '<option'+(b==="Croydon"?" selected":"")+'>'+b.replace(/[<>]/g,"")+'</option>'}).join("");
  $("tmeta").textContent=d.london.schemes.toLocaleString("en-GB")+" London schemes of 10+ homes since 2010 · "+bs.length+" boroughs · updated "+d.generated;
  var q=window.__tq||new URLSearchParams(location.search);if(q.get("b")&&bs.indexOf(q.get("b"))>=0)$("tb").value=q.get("b");if(q.get("h"))$("th").value=q.get("h");if(q.get("st"))$("ts").value=q.get("st");if(q.get("tall")==="1"){$("tt").checked=true;$("tgw").hidden=false}if(+q.get("loan"))$("tl").value=q.get("loan");if(+q.get("rate"))$("tr").value=q.get("rate");if(q.get("pc"))$("tpc").value=q.get("pc");
  $("tform").onsubmit=run;run();
}).catch(function(){$("tmsg").textContent="Couldn’t load the Timeline data. Please try again."});
$("tt")&&$("tt").addEventListener("change",function(){$("tgw").hidden=!this.checked});
var C=window.TERRAYNE||{};if(C.prices&&C.prices.timeline)$("tprice").textContent=C.prices.timeline;
/* prefill from a link (e.g. back from checkout) */
(function(){var q=new URLSearchParams(location.search);window.__tq=q})();
$("tbuy").onsubmit=async function(e){e.preventDefault();var pc=$("tpc").value.trim().toUpperCase(),m=$("tbmsg");
 if(!/^[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}$/.test(pc)){m.textContent="Please enter the site’s full postcode.";return}
 if(!C.supabaseUrl){m.textContent="Checkout isn’t available right now.";return}
 m.textContent="Opening secure checkout…";try{if(window.tyTrack)tyTrack("timeline_buy",$("tb").value)}catch(_){}
 var r=await fetch(C.supabaseUrl+"/functions/v1/create-report-checkout",{method:"POST",headers:{"Content-Type":"application/json",apikey:C.supabaseAnonKey,Authorization:"Bearer "+C.supabaseAnonKey},
  body:JSON.stringify({kind:"timeline",postcode:pc,borough:$("tb").value,homes:+$("th").value,stage:$("ts").value,tall:$("tt").checked,loan:+$("tl").value||0,rate:+$("tr").value||0})}).then(function(r){return r.json()}).catch(function(){return null});
 if(r&&r.url)location.href=r.url;else m.textContent=(r&&r.error)||"Checkout isn’t available right now.";};
})();
</script>"""


def timeline_tool(pages_mod):
    e, page = pages_mod.e, pages_mod.page
    body = '''<section class="pd-h"><div class="wrap"><div class="crumb"><a href="/">Terrayne</a> › <a href="/products/timeline/">Timeline</a> › Calculator</div>
<span class="st-chip st-live">Live · free calculator</span> <span class="eyebrow" style="margin-left:10px">Terrayne Timeline</span>
<h1>How long will this scheme take, and what will delay cost?</h1>
<p class="ap-lead">Built from what thousands of London schemes actually took, as recorded by London boroughs in the GLA Planning London Datahub. Pick a borough and size; add your loan to price each month of slippage.</p>
<p class="pd-note" style="margin-top:8px">Lending on this site? Turn the result into a Timeline Report for your credit paper, grade your whole book in Monitor, or <a href="/lenders/" style="color:var(--accent)">see everything for lenders →</a></p>
<p class="pd-note" id="tmeta" style="margin-top:8px"></p></div></section>
<section class="ap-s" style="padding-top:8px"><div class="wrap tt">
<form class="tf" id="tform">
<label>Borough<select id="tb"></select></label>
<div class="row2"><label>Net new homes<input id="th" type="number" min="10" value="120" inputmode="numeric"></label>
<label>Where is it now?<select id="ts"><option value="pre">Awaiting decision</option><option value="approved">Approved, not started</option><option value="building">Being built</option></select></label></div>
<label class="ck"><input id="tt" type="checkbox"> Tall building (7+ storeys or 18 m+)</label>
<label id="tgw" hidden>Gateway 2 allowance, weeks<input id="tg" type="number" min="0" value="20"><small id="tgs">Building Safety Regulator median for new tall buildings, latest published figure. Use your own if you expect longer.</small></label>
<div class="row2"><label>Loan (£)<input id="tl" type="number" min="0" step="10000" placeholder="e.g. 8000000" inputmode="numeric"></label>
<label>Interest rate (% a year)<input id="tr" type="number" min="0" step="0.1" placeholder="e.g. 9.5"></label></div>
<div class="row2"><label>Other holding costs (£ a month)<input id="to" type="number" min="0" step="1000" placeholder="optional" inputmode="numeric"></label>
<label>Build costs still to spend (£)<input id="tbc" type="number" min="0" step="10000" placeholder="optional" inputmode="numeric"><small id="tbcs">Adds build-cost inflation to the cost of each month’s delay.</small></label></div>
<button class="btn" type="submit">Work out the timeline</button>
<small>Information, not advice. Figures are the typical time for similar schemes, and a worst case that only the slowest 1 in 10 exceed. Not a credit rating.</small>
<p class="ckmsg" id="tmsg" role="status"></p>
</form>
<div class="to" id="out" hidden>
<div class="top"><div class="gr"><div class="gl" id="gl">–</div><div><div class="eyebrow" style="margin:0">Terrayne Grade</div><div id="gt" style="color:#fff;font-size:15px;margin-top:4px"></div></div></div>
<span class="exl" style="font-family:var(--mono);font-size:11px;color:#9fb0c8;border:1px solid #2c3f66;border-radius:6px;padding:3px 7px">TIME-TO-BUILD CLOCK</span></div>
<div class="ttb2" id="clock"></div>
<div class="tk3"><div><span>Expected finish</span><b id="k50">–</b></div><div><span>Worst case (1 in 10 take longer)</span><b id="k90" style="color:#ff8a7a">–</b></div><div><span>Delay cost / month</span><b id="kc" style="color:var(--accent)">–</b></div></div>
<div class="slip2" id="slip"></div>
<ul class="why" id="why"></ul>
<div id="off"></div>
<div class="slip2" id="report" style="margin-top:16px;display:flex;gap:12px;flex-wrap:wrap;align-items:center;justify-content:space-between"><div><b style="color:#fff;font-family:var(--sans)">Timeline Report · £<span id="tprice">249</span></b><br><span style="font-size:13px">An A4 PDF for credit papers, with the comparable past schemes behind it. Included in Team.</span></div>
<form id="tbuy" style="display:flex;gap:8px;flex-wrap:wrap"><input id="tpc" placeholder="Site postcode" maxlength="9" required style="background:#0b1628;border:1px solid #2c3f66;border-radius:8px;color:#fff;padding:10px 12px;font:inherit;width:150px;text-transform:uppercase"><button class="btn" type="submit">Get the report</button></form></div>
<p class="ckmsg" id="tbmsg" role="status"></p>
<p class="pd-note">Estimates are calibrated on how London schemes actually turned out (see our <a href="/track-record/">track record</a>): about half finish by the typical date and about 9 in 10 by the worst case. Delay cost assumes the whole loan is drawn for every extra month; development loans usually draw down during construction. Build-cost inflation, if you give the costs still to spend, uses the ONS construction output price index for new housing over the last 12 months: a national figure, not a quote. Start and completion dates are as recorded by boroughs; some schemes start without it being recorded. <a href="/products/timeline/">How Timeline works</a></p>
</div></div></section>'''
    return page("Timeline calculator: how long a London development will take, and delay cost | Terrayne",
                "Free: expected and worst-case timelines for London schemes from borough records, with the cost of each month of delay and an A to D timeline grade.",
                "/timeline/", CSS + TOOL_CSS + body + TOOL_JS)


LIVE_CSS = """<style>
.lv-k{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}
.lv-k div{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px}
.lv-k b{display:block;font-family:var(--mono);font-weight:500;font-size:26px;color:#fff}.lv-k span{display:block;color:var(--mute);font-size:13px;margin-top:6px;line-height:1.45}
.lv-bar{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:18px 0 12px}
.lv-bar select,.lv-bar input{background:#0b1628;border:1px solid #2c3f66;border-radius:8px;color:#fff;padding:10px 12px;font:inherit;font-size:14px}
.lv-list{display:grid;gap:10px}
.lv-d{background:var(--panel);border:1px solid var(--line);border-radius:12px}.lv-d[open]{border-color:#2c3f66}.lv-r{padding:16px;display:grid;grid-template-columns:minmax(0,1fr) 210px;gap:16px;align-items:center;cursor:pointer;list-style:none}.lv-r::-webkit-details-marker{display:none}.lv-r:hover h3{color:var(--accent)}.lv-c{display:inline-block;width:7px;height:7px;margin-left:10px;border-right:1.6px solid #9fb0c8;border-bottom:1.6px solid #9fb0c8;transform:translateY(-3px) rotate(45deg);transition:transform .2s}.lv-d[open] .lv-c{transform:translateY(1px) rotate(-135deg);border-color:var(--accent)}.lv-x{padding:0 16px 16px;border-top:1px solid var(--line)}.lv-x p{margin:12px 0 0;font-size:13.5px;color:#c9d3e3;line-height:1.55}.lv-h{margin:14px 0 2px;font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--accent)}@media(max-width:640px){.lv-r{grid-template-columns:1fr;gap:10px}}
.lv-r h3{margin:0;font-family:var(--sans);font-size:16px;font-weight:600;color:#fff}.lv-r p{margin:4px 0 0;font-size:13px;color:#9fb0c8;line-height:1.5}
.lv-r .ref{font-family:var(--mono);font-size:12px;color:#c9d3e3}
.lv-o b{font-family:var(--mono);font-weight:500;font-size:24px}.lv-o .tr{height:8px;border-radius:4px;background:#1b2b47;margin-top:6px;overflow:hidden}.lv-o .tr i{display:block;height:8px;border-radius:4px}
.lv-o small{display:block;font-size:12px;color:#9fb0c8;margin-top:6px}
.lv-why{margin:8px 0 0;padding:0;list-style:none;font-size:12.5px;color:#c9d3e3}.lv-why li::before{content:"· ";color:var(--accent)}
.cal{width:100%;border-collapse:collapse;font-size:14px;margin-top:10px}.cal td,.cal th{padding:8px 10px 8px 0;border-bottom:1px solid #1e2c46;text-align:left}.cal th{color:#9fb0c8;font-weight:500;font-size:12px}.cal td{font-family:var(--mono);color:#fff}
@media(max-width:700px){.lv-r{grid-template-columns:1fr}}
</style>"""

LIVE_JS = r"""<script>
(function(){var L=null,O=null,$=function(i){return document.getElementById(i)},E=function(t){return String(t==null?"":t).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})};
function col(p){return p>=.9?"#3ddc97":p>=.75?"#D8C9A3":p>=.6?"#F5B544":"#ff8a7a"}
function offl(b){var R=O&&O.boroughs&&O.boroughs[b];if(!R)return"";var m=R.major_dwellings_2y||{},h=R.hdt,t=[];
 if(m.approval!=null)t.push(Math.round(m.approval*100)+"% of major housing schemes approved in 2 years ("+m.granted+" of "+m.decided+")");
 if(h&&h.measurement!=null)t.push("Housing Delivery Test "+Math.round(h.measurement*100)+"%"+(/presumption/i.test(h.consequence||"")?", presumption in favour applies":""));
 return t.length?'<p class="ref" style="margin-top:6px">Official record, '+E(b)+': '+E(t.join(" · "))+'</p>':""}
function draw(){var b=$("lb").value,q=$("lq").value.toLowerCase(),rows=L.schemes.filter(function(r){return(!b||r.lpa===b)&&(!q||(r.site+" "+r.ref+" "+r.desc+" "+(r.pc||"")).toLowerCase().indexOf(q)>=0)});
 $("ll").innerHTML=rows.length?rows.map(function(r){var p=r.odds,mv=r.move?(r.move>0?' <span style="color:#3ddc97">▲'+Math.round(r.move*100)+'</span>':' <span style="color:#ff8a7a">▼'+Math.round(-r.move*100)+'</span>'):"";
  var bl=(window.tyBoroughLink?tyBoroughLink(r.lpa,E):E(r.lpa)),cmt=(r.cm&&/^https?:\/\//i.test(r.cm.page||"")?'<li>Planning committee: <a href="'+E(r.cm.page)+'" target="_blank" rel="noopener" style="color:var(--accent)">'+E(new Date(r.cm.date).toLocaleDateString("en-GB",{day:"numeric",month:"short",year:"numeric"}))+' →</a></li>':'');
  return '<details class="lv-d"><summary class="lv-r"><div><h3>'+E(r.site||"Site")+'<i class="lv-c" aria-hidden="true"></i></h3><p>'+bl+' · '+r.homes.toLocaleString("en-GB")+' homes'+(r.tall?' · tall building':'')+(cmt?' · committee date set':'')+'</p></div>'+
   '<div class="lv-o"><b style="color:'+col(p)+'">'+Math.round(p*100)+'%</b>'+mv+'<div class="tr"><i style="width:'+Math.round(p*100)+'%;background:'+col(p)+'"></i></div><small>approval odds</small></div></summary>'+
   '<div class="lv-x"><p>'+E(r.desc)+'</p>'+(r.why&&r.why.length?'<div class="lv-h">Why the odds are what they are</div><ul class="lv-why">'+r.why.map(function(w){return "<li>"+E(w)+"</li>"}).join("")+'</ul>':'')+
   '<div class="lv-h">The application</div><ul class="lv-why"><li>Reference <span class="ref">'+E(r.ref)+'</span> · '+E(r.type)+' application · valid from '+E(r.valid||"")+(r.pc?' · '+E(r.pc):'')+'</li>'+cmt+'<li><a href="https://www.google.com/search?q='+encodeURIComponent(r.ref+" "+r.lpa+" planning")+'" target="_blank" rel="noopener" style="color:var(--accent)">Search for the council’s record →</a> · <a href="/precedent/?ref='+encodeURIComponent(r.ref)+'&homes='+r.homes+'" style="color:var(--accent)">Precedents nearby →</a></li></ul>'+offl(r.lpa)+'</div></details>'}).join(""):'<p class="pd-note">No pending schemes match.</p>'}
fetch("/data/official.json",{cache:"no-cache"}).then(function(r){return r.ok?r.json():null}).then(function(d){O=d;if(L)draw()}).catch(function(){});
fetch("/data/live.json",{cache:"no-cache"}).then(function(r){return r.ok?r.json():null}).then(function(d){if(!d||!d.schemes){$("ll").innerHTML='<p class="pd-note">The odds are being calculated. Please check back shortly.</p>';return}L=d;
 var t=d.test||{};$("k1").textContent=(d.pending_total||0).toLocaleString("en-GB");$("k2").textContent=(d.pending_homes||0).toLocaleString("en-GB");
 $("k3").textContent=(t.trained_on||0).toLocaleString("en-GB");$("k4").textContent=t.auc!=null?t.auc.toFixed(2):"–";
 $("tst").innerHTML="Tested on "+(t.tested_on||0).toLocaleString("en-GB")+" decisions from "+E(t.test_period||"")+" that the model never saw. Error score (Brier) "+(t.brier!=null?t.brier:"–")+" against "+(t.brier_baseline!=null?t.brier_baseline:"–")+" for simply guessing London’s average approval rate; lower is better."+(t.official_feature&&t.official_feature.tried&&t.official_feature.brier_with!=null?(t.official_feature.used?" The borough’s official MHCLG approval rate (8 quarters before each decision) improved the test, so it’s in the model.":" Adding each borough’s official MHCLG approval rate was tested ("+t.official_feature.brier_with+" vs "+t.official_feature.brier_without+") and didn’t improve it, so it’s shown as context only."):"")+(t.recent_shift?(t.recent_shift.used?" Odds are re-centred on London’s actual approval rate over the last 12 months, which improved the test ("+t.recent_shift.brier_with+" vs "+t.recent_shift.brier_without+").":" Re-centring on the last 12 months’ approval rate was tested and didn’t help."):"")+(t.features_used?" What it uses: "+t.features_used.map(E).join(", ")+". Each extra feature was kept only if it improved results on the three years before the test year ("+E((t.validation||{}).period||"")+"), so the test year stayed unseen.":"")+(t.recalibrated!=null?(t.recalibrated?" Odds are recalibrated so each band matches how often schemes were actually approved (error score before recalibration "+t.brier_before_recalibration+").":" Recalibration was tested and didn’t help, so it isn’t applied."):"");
 var f=d.forward||{},bar=[["Error score at least 10% better than guessing the average",t.brier!=null&&t.brier_baseline?t.brier<=0.9*t.brier_baseline:false],["Tells approvals from refusals well (AUC score 0.70 or higher)",t.auc>=0.7],["Each odds band within 3 points of what actually happened",(t.calibration||[]).length>0&&(t.calibration||[]).every(function(c){return c.n<20||Math.abs(c.predicted-c.actual)<=0.03})],["300+ decisions tested",(t.tested_on||0)>=300],["Forward record: 100+ schemes scored before their decision",(f.decided||0)>=100]];
 $("bar").innerHTML=bar.map(function(b){return '<li style="margin:4px 0"><span style="color:'+(b[1]?"#3DDC97":"#9FB0C8")+'">'+(b[1]?"✓":"○")+"</span> "+b[0]+"</li>"}).join("");
 $("fwd").textContent=f.logged?("Forward record, logged since "+f.since+": "+(f.logged||0).toLocaleString("en-GB")+" pending schemes scored, "+(f.decided||0)+" decided so far"+(f.decided?" (error score "+f.brier+", "+Math.round((f.approved||0)*100)+"% approved vs "+Math.round((f.avg_predicted||0)*100)+"% predicted on average).":"."))+" These odds were published before each decision, so this is the real test.":"";
 $("cal").innerHTML="<tr><th>Predicted odds</th><th>Schemes</th><th>Average predicted</th><th>Actually approved</th></tr>"+(t.calibration||[]).map(function(c){return "<tr><td>"+E(c.band)+"</td><td>"+c.n+"</td><td>"+Math.round(c.predicted*100)+"%</td><td>"+Math.round(c.actual*100)+"%</td></tr>"}).join("");
 var bs={};d.schemes.forEach(function(r){bs[r.lpa]=1});$("lb").innerHTML='<option value="">All boroughs</option>'+Object.keys(bs).sort().map(function(b){return "<option>"+E(b)+"</option>"}).join("");
 $("lgen").textContent="Updated "+d.generated+" · the "+d.schemes.length+" largest pending schemes of 10+ homes";
 $("lb").onchange=draw;$("lq").oninput=draw;draw()}).catch(function(){$("ll").innerHTML='<p class="pd-note">Couldn’t load the odds.</p>'});
})();</script>"""


def _xrow(title, sub, body):
    """One tap-to-open row (styles .xd/.xs/.xb in theme.css)."""
    return (f'<details class="xd"><summary class="xs"><b>{title}</b><span>{sub}</span></summary>'
            f'<div class="xb">{body}</div></details>')


def _xdl(pairs):
    return '<dl class="xdl">' + "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in pairs if v not in (None, "", "–")) + "</dl>"


def _bl(name):
    import html as H
    try:
        import boroughs
        u = boroughs.url(name)
    except Exception:
        u = None
    return f'<a class="blk" href="{u}">{H.escape(name)}</a>' if u else H.escape(name)


def _gsearch(q):
    import urllib.parse
    return "https://www.google.com/search?q=" + urllib.parse.quote(q)


def lenders_page(pages_mod):
    """/lenders/: the page to send development lenders. Figures come from data/timeline.json and data/official.json."""
    import json, pathlib, html as H
    R = pathlib.Path(__file__).resolve().parent.parent / "data"
    t = json.loads((R / "timeline.json").read_text()) if (R / "timeline.json").exists() else {}
    L, bt, cal = t.get("london") or {}, (t.get("backtest") or {}).get("after") or {}, t.get("calibration") or {}
    f = cal.get("p50_factor", 1) or 1
    mo = lambda d: round(d * f / 30.44)
    plan, pre, build = (L.get("planning") or {}), (L.get("prestart") or {}), (L.get("build") or {})
    typ = mo(plan.get("p50", 0) + pre.get("p50", 0) + build.get("p50", 0)) if plan else None
    worst = (mo(plan.get("p50", 0) + pre.get("p50", 0) + build.get("p50", 0)
                + ((plan.get("p90", 0) - plan.get("p50", 0)) ** 2 + (pre.get("p90", 0) - pre.get("p50", 0)) ** 2 + (build.get("p90", 0) - build.get("p50", 0)) ** 2) ** .5)
             if plan else None)
    pc = lambda v: f"{round(v * 100)}%" if v is not None else "–"
    sch = f'{L.get("schemes", 0):,}' if L.get("schemes") else "thousands of"
    start = pc(L.get("start_rate_3y"))
    gen = H.escape(t.get("generated", ""))
    monthly = round(20_000_000 * 0.09 / 12 / 1000) * 1000
    body = f'''<section class="pd-h"><div class="wrap"><div class="crumb"><a href="/">Terrayne</a> › For lenders</div>
<span class="eyebrow">For development lenders and credit funds</span>
<h1>Underwrite the timeline, not just the site.</h1>
<p class="ap-lead">On a London development loan, time is the risk you carry: planning drags, starts slip, builds overrun, and interest keeps running. Terrayne prices that risk for every London scheme you lend on, from {sch} schemes London actually built, with every source dated.</p>
<div class="ap-cta"><a class="btn" href="/demo/" data-ev="lenders_demo">Book a demo</a><a class="btn ghost" href="mailto:charlie@terrayne.co?subject=Benchmark%20our%20London%20schemes" data-ev="lenders_benchmark">Benchmark your schemes, free</a><a class="btn ghost" href="/timeline/">Try the Timeline calculator</a></div></div></section>

<section class="ap-s" style="padding-top:0"><div class="wrap"><div class="lv-k" style="margin-top:10px">
<div><b>{sch}</b><span>London schemes of 10+ homes since 2010, timed from the boroughs’ own records</span></div>
<div><b>{f"{typ} months" if typ else "–"}</b><span>typical time from a valid application to completion in London</span></div>
<div><b>{f"{worst} months" if worst else "–"}</b><span>worst case we plan for, London-wide (each site is priced on its own borough and size)</span></div>
<div><b>£{monthly:,}</b><span>interest carry per month of delay on a £20m loan at 9%</span></div></div></div></section>

<section class="ap-s" style="padding-top:0"><div class="wrap"><h2>Where it fits in a loan</h2>
<div class="pd-grid lnd lnd4">
<div class="apc"><div class="eyebrow">1 · Screening</div><h3>Is the programme realistic, and will it sell?</h3><p>Run any site through Timeline: likely and worst-case finish by stage, against similar schemes in the same borough, with the cost of each month of delay on your loan. Then Exit (beta): the competing for-sale homes finishing nearby at the same time. Both free.</p><a href="/timeline/">Timeline calculator →</a> <a href="/exit/">Exit check →</a></div>
<div class="apc"><div class="eyebrow">2 · Credit paper</div><h3>A grade and the evidence behind it</h3><p>A Terrayne Grade (A to D) for timeline risk, and a Timeline Report as an A4 PDF: the stage clock, the 10 nearest completed comparable schemes, the borough’s official planning record, constraints and appeals. £249, or included on Team and licences.</p><a href="/products/timeline/#grades">Grades →</a></div>
<div class="apc"><div class="eyebrow">3 · Monitoring · Early Warning</div><h3>Your whole London book, checked every morning</h3><p>Upload your loan book as a CSV. Each site is matched to its own permission and checked daily: expiry with no start, applications on the site, your finish against ours, who owns the land, the borrower at Companies House and exit pressure. New warnings are emailed, with a portfolio PDF for committee.</p><a href="/products/monitor/#early-warning">Early Warning →</a></div>
<div class="apc"><div class="eyebrow">4 · Portfolio and data</div><h3>Into your own systems</h3><p>API keys and a written data licence for internal use: timelines, grades, the Momentum Index and official statistics, refreshed every week.</p><a href="/products/api/">Index &amp; API →</a></div>
</div></div></section>

<section class="ap-s" style="padding-top:0"><div class="wrap"><div class="apc"><div class="eyebrow">How accurate is it?</div>
<h3 style="margin:6px 0 8px">We publish the test, including where it misses.</h3>
<p>We predicted {bt.get("tested", "–")} London schemes decided in 2018 using only data from before 2016. <b>{pc(bt.get("within_worst"))}</b> finished within our worst-case date, and the typical error on the likely date was {round(bt["median_abs_error_months"]) if bt.get("median_abs_error_months") is not None else "–"} months. {start} of approved London schemes start on site within 3 years. Only schemes with a recorded completion can be checked, so treat the test as indicative. Every forecast we make now is logged and never overwritten, so the forward record builds week by week.</p>
<p><a href="/track-record/">Full track record →</a> · <a href="/methodology.html">The method →</a> · <a href="/sources/">Every data source →</a></p></div></div></section>

<section class="ap-s" style="padding-top:0"><div class="wrap"><div class="apc lnd-b"><div><div class="eyebrow">Start with your own schemes, free</div>
<h3 style="margin:6px 0 8px">Send us up to 20 London schemes.</h3>
<p>Postcode, homes and stage are enough. We send back each one’s expected and worst-case finish against similar London schemes, and its grade. Your data stays private and isn’t used for anything else.</p></div>
<div class="ap-cta"><a class="btn" href="mailto:charlie@terrayne.co?subject=Benchmark%20our%20London%20schemes" data-ev="lenders_benchmark">Benchmark your schemes</a><a class="btn ghost" href="/demo/">Book a demo</a></div></div></div></section>

<section class="ap-s" style="padding-top:0"><div class="wrap"><h2>Pricing</h2>
<div class="pd-grid lnd">
<div class="apc"><div class="eyebrow">Per deal</div><h3>Timeline Report <b class="mono" style="color:var(--accent)">£249</b></h3><p>One site, A4 PDF for the credit paper. No subscription.</p><a href="/timeline/">Get one from the calculator →</a></div>
<div class="apc"><div class="eyebrow">Small teams</div><h3>Team <b class="mono" style="color:var(--accent)">£99</b><small> a month</small></h3><p>Up to 5 people, Monitor for up to 500 sites, Timeline Reports included, CSV export.</p><a href="/#pricing">See plans →</a></div>
<div class="apc"><div class="eyebrow">Lenders and funds</div><h3>Institutional licence <small>from</small> <b class="mono" style="color:var(--accent)">£6,000</b><small> a year</small></h3><p>Your whole organisation, your book loaded and checked with you, quarterly reviews, API and a signed data licence.</p><a href="/demo/">Talk to us →</a></div>
</div></div></section>

<section class="ap-s" style="padding-top:0"><div class="wrap"><h2>Questions lenders ask</h2><div class="xl apc">
<details class="xd"><summary class="xs"><b>Is a Terrayne Grade a credit rating?</b></summary><div class="xb"><p>No. It grades timeline risk only: how a scheme’s worst-case programme compares with similar London schemes. It’s evidence for your credit paper, not a view on the borrower or the loan. Information, not advice.</p></div></details>
<details class="xd"><summary class="xs"><b>Where does the data come from?</b></summary><div class="xb"><p>Start and completion dates come from the London Development Database in the GLA Planning London Datahub, which every borough feeds. Alongside it: government planning statistics and the Housing Delivery Test, Building Safety Regulator Gateway 2 times, Planning Inspectorate appeals, Companies House and HM Land Registry. <a href="/sources/">Every source, with dates →</a></p></div></details>
<details class="xd"><summary class="xs"><b>What happens to our loan book?</b></summary><div class="xb"><p>It’s stored against your account only, protected by row-level security, and never shared or sold. You can export it or delete it at any time. <a href="/privacy.html">Privacy →</a></p></div></details>
<details class="xd"><summary class="xs"><b>Does it cover tall buildings and Gateway 2?</b></summary><div class="xb"><p>Yes. Schemes of 7+ storeys or 18 m+ are timed separately, and the calculator adds the Building Safety Regulator’s published Gateway 2 times (median and complex cases).</p></div></details>
<details class="xd"><summary class="xs"><b>Outside London?</b></summary><div class="xb"><p>Not yet. London is the only city with a full planning and completions record of this quality, so that’s where the numbers are reliable.</p></div></details>
</div></div></section>
<style>.lnd4{{grid-template-columns:repeat(2,minmax(0,1fr))!important}}@media(max-width:720px){{.lnd4{{grid-template-columns:1fr!important}}}}.lnd .apc{{display:flex;flex-direction:column;gap:6px}}.lnd h3{{margin:4px 0 2px;font-size:18px;color:#fff}}.lnd p{{margin:0;color:#c9d3e3;line-height:1.6;font-size:14.5px;flex:1}}.lnd a,.lnd-b a:not(.btn),.ap-s .apc p a{{color:var(--accent)}}.lnd small{{font-size:13px;color:#9fb0c8;font-weight:400}}
.lnd-b{{display:flex;gap:20px;align-items:center;justify-content:space-between;flex-wrap:wrap;border-color:rgba(245,181,68,.45)!important;background:rgba(245,181,68,.06)!important}}.lnd-b>div:first-child{{flex:1 1 420px}}.lnd-b p{{color:#c9d3e3;margin:0}}</style>
<p class="pd-note wrap" style="margin-top:0">Figures updated {gen}. Information, not advice.</p>'''
    return pages_mod.page("Terrayne for development lenders: London timeline risk, grades and monitoring | Terrayne",
                          "How long will a London scheme really take, what will delay cost, and will it sell? Timeline with grades, Monitor with Early Warning, and Exit for development lenders, from the boroughs’ own records.",
                          "/lenders/", CSS + LIVE_CSS + body)


DEMO_BODY = """<section class="pd-h"><div class="wrap"><div class="crumb"><a href="/">Terrayne</a> › Book a demo</div>
<span class="eyebrow">Book a demo</span><h1>See Terrayne on your own sites.</h1>
<p class="ap-lead">A 20-minute call, on your schemes or loan book, with Charlie Trigg, Terrayne’s co-founder. Tell us a little about what you do and we’ll reply within one working day with times.</p></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap"><div class="dm-g">
<form class="apc dm-f" id="dmf" novalidate>
<label>Your name<input name="name" autocomplete="name" required maxlength="120"></label>
<label>Work email<input name="email" type="email" autocomplete="email" required maxlength="200"></label>
<label>Firm<input name="company" autocomplete="organization" maxlength="150"></label>
<label>What best describes you?<select name="role"><option>Lender or credit fund</option><option>Developer</option><option>Investor</option><option>Planning or property consultant</option><option>Agent</option><option>Council or public body</option><option>Other</option></select></label>
<label>What would you like to see? <small>(optional)</small><textarea name="msg" rows="4" maxlength="1500" placeholder="For example: how long our Croydon scheme should take, or how Monitor works with our loan book"></textarea></label>
<label class="dm-hp" aria-hidden="true">Leave this empty<input name="web" tabindex="-1" autocomplete="off"></label>
<button class="btn" type="submit" id="dmb">Request a demo</button>
<p class="pd-note" id="dmm" role="status"></p>
<p class="pd-note">We use your details only to arrange the demo. <a href="/privacy.html">Privacy</a>. Prefer email? <a href="mailto:charlie@terrayne.co?subject=Terrayne%20demo">charlie@terrayne.co</a></p>
</form>
<div class="apc"><div class="eyebrow">In the call</div><ul class="dm-l">
<li><b>Your sites, timed.</b> Expected and worst-case finish for each scheme, from what thousands of London schemes actually took.</li>
<li><b>Monitor and Early Warning.</b> Upload a loan book as a CSV and see grades, delay cost and alerts on every site.</li>
<li><b>Approval odds and the planning record.</b> Pending schemes near you, with odds, committee dates and appeals.</li>
<li><b>Data and licences.</b> The API, team access and lender licences, if they fit.</li></ul>
<p class="pd-note">Prefer to look first? <a href="/timeline/">Try the free timeline calculator</a> or <a href="/solutions/">see the solutions</a>.</p></div>
</div></div></section>
<style>.dm-g{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,.9fr);gap:16px;align-items:start}@media(max-width:820px){.dm-g{grid-template-columns:1fr}}
.dm-f{display:grid;gap:14px}.dm-f label{display:grid;gap:6px;font-size:14px;color:#c9d3e3}.dm-f small{color:#9fb0c8}
.dm-f input,.dm-f select,.dm-f textarea{background:#0b1628;border:1px solid #2c3f66;border-radius:8px;color:#fff;padding:11px 12px;font:inherit;font-size:15px;width:100%;box-sizing:border-box}
.dm-f input:focus,.dm-f select:focus,.dm-f textarea:focus{outline:2px solid var(--accent);outline-offset:1px}.dm-f .btn{justify-self:start}
.dm-hp{position:absolute!important;left:-9999px!important;width:1px;height:1px;overflow:hidden}
.dm-l{list-style:none;padding:0;margin:10px 0 0;display:grid;gap:12px;color:#c9d3e3;font-size:14.5px;line-height:1.5}.dm-l b{color:#fff}.dm-g .pd-note a{color:var(--accent)}</style>
<script src="/assets/config.js"></script>
<script>(function(){var f=document.getElementById("dmf"),m=document.getElementById("dmm"),b=document.getElementById("dmb"),C=window.TERRAYNE||{};
f.addEventListener("submit",async function(e){e.preventDefault();var v=function(k){return (f.elements[k].value||"").trim()};
 if(v("web")){m.textContent="Thanks, we’ll be in touch.";return}
 if(!v("name")||!/^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$/.test(v("email"))){m.textContent="Please add your name and a valid email.";return}
 b.disabled=true;b.textContent="Sending…";m.textContent="";
 try{var r=await fetch(C.supabaseUrl+"/rest/v1/access_requests",{method:"POST",headers:{"Content-Type":"application/json",apikey:C.supabaseAnonKey,Authorization:"Bearer "+C.supabaseAnonKey,Prefer:"return=minimal"},
   body:JSON.stringify({name:v("name"),email:v("email"),company:v("company"),interest:("Demo · "+v("role")+(v("msg")?" · "+v("msg"):"")).slice(0,1990)})});
  if(!r.ok)throw new Error(await r.text());
  if(window.tyTrack)tyTrack("demo_request",v("role"));
  f.innerHTML='<div class="eyebrow">Request received</div><h2 style="margin:6px 0 8px">Thanks, '+v("name").split(" ")[0].replace(/[<>&"]/g,"")+'.</h2><p style="color:#c9d3e3;line-height:1.6;margin:0">We’ll reply to your email within one working day with a few times for the call.</p>'}
 catch(err){b.disabled=false;b.textContent="Request a demo";m.innerHTML='That didn’t send. Please email <a href="mailto:charlie@terrayne.co?subject=Terrayne%20demo">charlie@terrayne.co</a> instead.'}});})();</script>"""


def appeals_section():
    """Static block from data/appeals.json (scripts/appeals.py): London planning appeals, built with the page."""
    import json, pathlib, html as H
    p = pathlib.Path(__file__).resolve().parent.parent / "data" / "appeals.json"
    if not p.exists():
        return ""
    a = json.loads(p.read_text())
    L, b = a.get("london") or {}, a.get("boroughs") or {}
    pc = lambda v: "–" if v is None else f"{round(v * 100)}%"
    rows = "".join(f'<tr><td>{_bl(k)}</td><td>{v["appeals"]:,}</td><td>{pc(v["allowed"])}</td><td>{v["major_housing"]}</td><td>{pc(v["major_allowed"])}</td></tr>'
                   for k, v in sorted(b.items(), key=lambda kv: -kv[1]["appeals"]) if v["appeals"] >= 10)
    def _ap(r):
        col = "#3DDC97" if r["allowed"] else "#FF8A7A"
        bs = b.get(r["borough"]) or {}
        rec_b = (f'{r["borough"]} has had {bs["appeals"]:,} planning appeals decided in this period; {pc(bs.get("allowed"))} were allowed'
                 + (f', and {pc(bs.get("major_allowed"))} of those on schemes of 10+ homes.' if bs.get("major_housing") else ".")) if bs.get("appeals") else ""
        what = ("The inspector overturned the council’s refusal, so the scheme has permission." if r["allowed"]
                else "The inspector agreed with the council, so the refusal stands.")
        body = (f'<p>{what}</p>' + _xdl([("Decision", f'<em style="font-style:normal;color:{col}">{H.escape(r["decision"])}</em>, {r["date"]}'),
                                        ("Homes", f'{r["homes"]:,}'), ("Borough", _bl(r["borough"])),
                                        ("How it was heard", H.escape(r.get("procedure") or "")),
                                        ("Appellant", H.escape((r.get("appellant") or "").title())),
                                        ("Council ref", f'<span class="mono">{H.escape(r["ref"])}</span>' if r.get("ref") else ""),
                                        ("Inspectorate case", f'<span class="mono">{H.escape(str(r["case"]))}</span>' if r.get("case") else "")])
                + (f'<p class="xn">{H.escape(rec_b)}</p>' if rec_b else "")
                + f'<p><a href="{_gsearch("planning appeal " + str(r.get("case") or r.get("ref") or r["site"]))}" target="_blank" rel="noopener">Search for the appeal decision →</a></p>')
        return _xrow(H.escape(r["site"][:90]), f'{H.escape(r["borough"])} · {r["homes"]:,} homes · <em style="font-style:normal;color:{col}">{H.escape(r["decision"])}</em> · {r["date"]}', body)
    rec = "".join(_ap(r) for r in (a.get("recent_major") or [])[:10])
    return f'''<section class="ap-s" style="padding-top:0"><div class="wrap"><h2 style="margin:0">Planning appeals in London</h2>
<p class="pd-note">From the Planning Inspectorate’s casework database, {a.get("window", "last 3 years")}, updated weekly ({a.get("generated", "")}). When a council refuses, the developer can appeal. These figures show how often that works.</p>
<div class="lv-k" style="margin-top:12px"><div><b>{L.get("appeals", 0):,}</b><span>planning appeals decided in London</span></div><div><b>{pc(L.get("allowed"))}</b><span>allowed</span></div>
<div><b>{L.get("major_housing", 0)}</b><span>on schemes of 10+ homes</span></div><div><b>{pc(L.get("major_allowed"))}</b><span>of those allowed</span></div></div>
<div class="apc" style="margin-top:14px;overflow-x:auto"><table class="cal" style="width:100%"><tr><th>Borough</th><th>Appeals</th><th>Allowed</th><th>10+ homes</th><th>Allowed</th></tr>{rows}</table></div>
<div class="apc" style="margin-top:14px"><div class="eyebrow">Latest appeal decisions on schemes of 10+ homes · tap one for detail</div><div class="xl">{rec}</div></div>
</div></section>'''


def live_tool(pages_mod):
    page = pages_mod.page
    body = '''<section class="pd-h"><div class="wrap"><div class="crumb"><a href="/">Terrayne</a> › <a href="/products/live/">Odds</a> › This week</div>
<span class="st-chip st-beta">Beta · free while in beta</span> <span class="eyebrow" style="margin-left:10px">Terrayne Odds</span>
<h1>Approval odds for London’s biggest pending schemes.</h1>
<p class="ap-lead">A model of past London decisions on schemes of 10+ homes, retrained every week, scores every pending application. Below: how accurate it was on decisions it had never seen, then the odds.</p></div></section>
<section class="ap-s" style="padding-top:6px"><div class="wrap"><div class="lv-k">
<div><b id="k1">–</b><span>pending schemes of 10+ homes</span></div><div><b id="k2">–</b><span>homes waiting for a decision</span></div>
<div><b id="k3">–</b><span>past decisions the model learned from</span></div><div><b id="k4">–</b><span>how well it tells approvals from refusals (AUC: 0.5 = guessing, 1 = perfect)</span></div></div>
<div class="apc" style="margin-top:14px"><div class="eyebrow">Honest track record</div><p id="tst" style="color:#c9d3e3;line-height:1.6;margin:8px 0 0"></p><table class="cal" id="cal"></table><p id="fwd" class="pd-note" style="margin-top:12px"></p><div class="eyebrow" style="margin-top:16px">What it takes to leave beta</div><ul id="bar" style="list-style:none;padding:0;margin:8px 0 0;color:#c9d3e3;font-size:14px"></ul>
<p class="pd-note">The model can use the borough, size, height, application type, the site’s planning constraints and public transport access, and the borough’s recent record; each is kept only if it improves the test. It doesn’t yet know about objections, officer recommendations or design changes, so treat the odds as a starting point. Information, not advice.</p></div></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap"><h2 style="margin:0">Pending schemes</h2><p class="pd-note" id="lgen"></p>
<div class="lv-bar"><select id="lb" aria-label="Borough"></select><input id="lq" placeholder="Search site, reference or postcode" aria-label="Search"></div>
<div class="lv-list" id="ll"><p class="pd-note">Loading…</p></div></div></section>''' + appeals_section()
    return page("Terrayne Odds: approval odds for London planning applications | Terrayne",
                "Free beta: approval odds for London’s largest pending schemes, from a model of past London decisions with a published test record.",
                "/live/", CSS + LIVE_CSS + body + LIVE_JS)


SIG_JS = r"""<script>
(function(){var D=null,$=function(i){return document.getElementById(i)},E=function(t){return String(t==null?"":t).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})};
var NOMOVERS=1,C={approved:"#8fa3c4",started:"#F5B544",completed:"#3ddc97"};
function chart(sr){var qs=D.quarters,n=Math.min(24,qs.length),Q=qs.slice(-n),W=900,H=300,pl=54,pb=34,pt=14,pr=12,mx=1;
 ["approved","started","completed"].forEach(function(k){sr[k].slice(-n).forEach(function(v){mx=Math.max(mx,v)})});
 var x=function(i){return pl+i*(W-pl-pr)/(n-1)},y=function(v){return pt+(H-pt-pb)*(1-v/mx)};
 var g='';for(var t=0;t<=4;t++){var v=mx*t/4,yy=y(v);g+='<line x1="'+pl+'" x2="'+(W-pr)+'" y1="'+yy+'" y2="'+yy+'" stroke="#1e2c46"/><text x="'+(pl-8)+'" y="'+(yy+4)+'" text-anchor="end" fill="#9fb0c8" font-size="11" font-family="JetBrains Mono,monospace">'+Math.round(v).toLocaleString("en-GB")+'</text>'}
 Q.forEach(function(q,i){if(i%4===0)g+='<text x="'+x(i)+'" y="'+(H-10)+'" text-anchor="middle" fill="#9fb0c8" font-size="11" font-family="JetBrains Mono,monospace">'+q.slice(0,4)+'</text>'});
 var pv=Q.indexOf(D.provisional[0]);if(pv>=0)g+='<rect x="'+x(pv)+'" y="'+pt+'" width="'+(W-pr-x(pv))+'" height="'+(H-pt-pb)+'" fill="rgba(159,176,200,.06)"/><text x="'+(x(pv)+4)+'" y="'+(pt+12)+'" fill="#9fb0c8" font-size="10">provisional</text>';
 ["approved","started","completed"].forEach(function(k){var s=sr[k].slice(-n);g+='<polyline fill="none" stroke="'+C[k]+'" stroke-width="2.2" points="'+s.map(function(v,i){return x(i).toFixed(1)+","+y(v).toFixed(1)}).join(" ")+'"/>'});
 return '<svg viewBox="0 0 '+W+' '+H+'" style="width:100%;height:auto" role="img" aria-label="Homes approved, started and completed per quarter">'+g+'</svg>'}
var O=null;
function bars(labels,vals,col,lab,tick){var n=vals.length,W=900,H=220,pl=54,pb=30,pt=12,pr=8,mx=1;vals.forEach(function(v){mx=Math.max(mx,v||0)});
 var bw=(W-pl-pr)/n,g='';for(var t=0;t<=3;t++){var v=mx*t/3,yy=pt+(H-pt-pb)*(1-v/mx);g+='<line x1="'+pl+'" x2="'+(W-pr)+'" y1="'+yy+'" y2="'+yy+'" stroke="#1e2c46"/><text x="'+(pl-8)+'" y="'+(yy+4)+'" text-anchor="end" fill="#9fb0c8" font-size="11" font-family="JetBrains Mono,monospace">'+Math.round(v).toLocaleString("en-GB")+'</text>'}
 vals.forEach(function(v,i){var h=(H-pt-pb)*((v||0)/mx),xx=pl+i*bw+bw*.18;g+='<rect x="'+xx.toFixed(1)+'" y="'+(H-pb-h).toFixed(1)+'" width="'+(bw*.64).toFixed(1)+'" height="'+h.toFixed(1)+'" rx="2" fill="'+col+'"'+(i===n-1&&lab?' opacity=".6"':'')+'><title>'+E(labels[i])+': '+(v==null?"–":Math.round(v).toLocaleString("en-GB"))+'</title></rect>';
  if(tick(i))g+='<text x="'+(pl+i*bw+bw/2).toFixed(1)+'" y="'+(H-10)+'" text-anchor="middle" fill="#9fb0c8" font-size="11" font-family="JetBrains Mono,monospace">'+E(labels[i].slice(0,lab?7:4))+'</text>'});
 return '<svg viewBox="0 0 '+W+' '+H+'" style="width:100%;height:auto" role="img">'+g+'</svg>'}
function drawOff(){if(!O||!$("sgo"))return;var b=$("sgb").value,R=b?O.boroughs[b]:null,e=O.epc_new_homes,na=O.net_additions,h="";
 if(e){var s=R?(R.epc_new_homes||{}).series:e.london;if(s){var a4=s.slice(-4).reduce(function(x,y){return x+y},0),p4=s.slice(-8,-4).reduce(function(x,y){return x+y},0),ch=p4>=50?Math.round((a4/p4-1)*100):null;
  h+='<div class="apc"><h3 style="margin:0 0 4px;font-size:16px">New homes certified each quarter'+(b?' · '+E(b):' · London')+'</h3><p class="pd-note" style="margin:0 0 8px">Energy certificates lodged for new homes, to '+E(e.latest)+'. '+a4.toLocaleString("en-GB")+' in the last 4 quarters'+(ch!=null?' (<span style="color:'+(ch>=0?"#3ddc97":"#ff8a7a")+'">'+(ch>=0?"▲":"▼")+Math.abs(ch)+'%</span> on the 4 before)':'')+'.</p>'+bars(e.quarters,s,"#3ddc97",0,function(i){return e.quarters[i].slice(-2)==="Q1"})+'<p class="pd-note">'+E(e.note)+' Source: EPC register, MHCLG table NB1.</p></div>'}}
 if(na){var v=R?R.net_additions:na.london;if(v){h+='<div class="apc" style="margin-top:14px"><h3 style="margin:0 0 4px;font-size:16px">Net additional homes per year'+(b?' · '+E(b):' · London')+'</h3><p class="pd-note" style="margin:0 0 8px">Financial years '+E(na.years[0])+' to '+E(na.years[na.years.length-1])+' (latest provisional).</p>'+bars(na.years,v,"#8fa3c4",1,function(){return true})+'<p class="pd-note">'+E(na.note)+'</p></div>'}}
 $("sgo").innerHTML=h}
function sum4(xs){return xs.slice(-12,-8).reduce(function(a,b){return a+b},0)}
function draw(){var b=$("sgb").value,sr=b?(D.boroughs[b]||D.london):D.london;$("sgc").innerHTML=chart(sr);drawOff();
 $("sgk").innerHTML=["approved","started","completed"].map(function(k){var a=sum4(sr[k]),p=sr[k].slice(-16,-12).reduce(function(x,y){return x+y},0),ch=p?Math.round((a/p-1)*100):null;
  return '<div><b style="color:'+C[k]+'">'+a.toLocaleString("en-GB")+'</b><span>homes '+k+' in the latest settled year'+(ch!=null?' · <span style="color:'+(ch>=0?"#3ddc97":"#ff8a7a")+'">'+(ch>=0?"▲":"▼")+Math.abs(ch)+'%</span> on the year before':'')+'</span></div>'}).join("")}
fetch("/data/official.json",{cache:"no-cache"}).then(function(r){return r.ok?r.json():null}).then(function(d){O=d;if(D)drawOff()}).catch(function(){});
fetch("/data/pipeline.json",{cache:"no-cache"}).then(function(r){return r.ok?r.json():null}).then(function(d){if(!d||!d.london){$("sgc").innerHTML='<p class="pd-note">The pipeline data is being refreshed. Please check back shortly.</p>';return}D=d;
 $("sgb").innerHTML='<option value="">All London</option>'+Object.keys(d.boroughs).sort().map(function(b){return "<option>"+E(b)+"</option>"}).join("");$("sgb").onchange=draw;draw();
 var m=[],row=function(x){return '<tr><td>'+E(x.lpa)+'</td><td>'+x.started_12m.toLocaleString("en-GB")+'</td><td>'+x.started_prev_12m.toLocaleString("en-GB")+'</td><td style="color:'+(x.change>=0?"#3ddc97":"#ff8a7a")+'">'+(x.change>=0?"▲":"▼")+Math.abs(Math.round(x.change*100))+'%</td></tr>'};
 if($("sgm"))$("sgm").innerHTML='<tr><th>Borough</th><th>Homes started, latest settled year</th><th>Year before</th><th>Change</th></tr>'+m.slice(0,6).map(row).join("")+(m.length>6?'<tr><td colspan="4" style="color:#9fb0c8;font-family:var(--sans)">…</td></tr>'+m.slice(-6).map(row).join(""):'');
 $("sgg").textContent="Updated "+d.generated+". Settled figures run to "+d.quarters[d.quarters.length-9]+"; later quarters are provisional."}).catch(function(){});
})();</script>"""


def insolvency_section():
    """Property and construction company insolvency notices from The Gazette (data/insolvency.json, scripts/gazette.py)."""
    import json, pathlib, html as H
    p = pathlib.Path(__file__).resolve().parent.parent / "data" / "insolvency.json"
    if not p.exists():
        return ""
    d = json.loads(p.read_text())
    fl = d.get("developers_flagged") or []
    flag = ("<p class=\"pd-note\" style=\"color:#FF8A7A\">" + str(len(fl)) + " of the developers listed below appear in these notices: " +
            ", ".join(H.escape(f["company"].title()) for f in fl[:8]) + ".</p>") if fl else ""
    fln = {f["company"].upper() for f in fl}
    def _in(r):
        ns = r.get("notices") or []
        nl = "".join(f'<li>{H.escape(n["date"])} · {H.escape(n["type"])}'
                     + (f' · <a href="{H.escape(n["url"])}" target="_blank" rel="noopener">read the notice →</a>' if re.match(r"https?://", str(n.get("url") or ""), re.I) else "")
                     + "</li>" for n in ns)
        dev = r["name"].upper() in fln
        body = ((f'<p class="xn" style="color:#FF8A7A">This company also appears among the developers at appeal below.</p>' if dev else "")
                + f'<p>All notices in the last {d.get("days", 120)} days:</p><ul class="xul">{nl}</ul>'
                + f'<p><a href="https://find-and-update.company-information.service.gov.uk/search/companies?q={__import__("urllib.parse").parse.quote(r["name"])}" target="_blank" rel="noopener">Look it up on Companies House →</a></p>')
        n0 = ns[0] if ns else {"type": "", "date": ""}
        return _xrow(H.escape(r["name"].title()), f'{H.escape(n0["type"])} · {H.escape(n0["date"])}' + (f' · {len(ns)} notices' if len(ns) > 1 else "") + (' · <em style="font-style:normal;color:#FF8A7A">developer</em>' if dev else ""), body)
    li = "".join(_in(r) for r in (d.get("recent") or [])[:15])
    return f'''<section class="ap-s" style="padding-top:0"><div class="wrap"><h2 style="margin:0">Property and construction insolvencies</h2>
<p class="pd-note">{d.get("count", 0):,} property, construction and development companies in UK insolvency notices in the last {d.get("days", 120)} days (The Gazette, the official public record; updated weekly, {d.get("generated", "")}). Names are matched by keyword, so some may be unrelated businesses.</p>{flag}
<div class="xl" style="margin-top:12px">{li}</div></div></section>'''


def developers_section():
    """Static block from data/developers.json (scripts/companies.py): companies behind London planning appeals,
    with Companies House status and registered charges. Public records only."""
    import json, pathlib, html as H
    p = pathlib.Path(__file__).resolve().parent.parent / "data" / "developers.json"
    if not p.exists():
        return ""
    d = json.loads(p.read_text())
    cs = sorted(d.get("companies", []), key=lambda c: -c["homes"])[:40]
    def _dv(c):
        ch = f'{c["outstanding"]} outstanding of {c["charges"]}' if c["charges"] else "none registered"
        body = _xdl([("Companies House status", H.escape(c["status"]) + (f' (since {H.escape(c["since"])})' if c.get("since") else "")),
                     ("Boroughs appealed in", ", ".join(_bl(x) for x in c["boroughs"])),
                     ("Appeals", f'{c["appeals"]} decided, {c["allowed"]} allowed'), ("Homes appealed", f'{c["homes"]:,}'),
                     ("Last appeal", H.escape(c.get("last_appeal") or "")),
                     ("Registered charges", ch),
                     ("Latest charge holder", H.escape(c["lender"].title()) + (f' ({H.escape(c["latest_charge"])})' if c.get("latest_charge") else "") if c.get("lender") else "")]) \
            + '<p class="xn">An outstanding charge is usually a loan secured on land or on the company.</p>' \
            + f'<p><a href="https://find-and-update.company-information.service.gov.uk/company/{H.escape(c["number"])}" target="_blank" rel="noopener">Open on Companies House →</a></p>'
        sub = f'{c["homes"]:,} homes appealed · {c["appeals"]} appeal{"s" if c["appeals"] != 1 else ""}, {c["allowed"]} allowed · ' + (f'{c["outstanding"]} charges outstanding' if c["outstanding"] else "no outstanding charges")
        return _xrow(H.escape(c["name"].title()), sub, body)
    rows = "".join(_dv(c) for c in cs)
    return f'''<section class="ap-s" style="padding-top:0"><div class="wrap"><h2 style="margin:0">Developers at appeal, and who lends to them</h2>
<p class="pd-note">Companies that appealed against London planning decisions on schemes of 5+ homes (Planning Inspectorate casework), matched to Companies House, with their registered charges: outstanding charges are usually loans secured on land or the company. Public records, updated weekly ({d.get("generated", "")}). Data, not investment advice.</p>
<div class="apc xl" style="margin-top:12px">{rows}</div></div></section>'''


def affordable_section():
    """GLA affordable housing starts and completions by borough (data/affordable.json, scripts/affordable.py)."""
    import json, pathlib, html as H
    p = pathlib.Path(__file__).resolve().parent.parent / "data" / "affordable.json"
    if not p.exists():
        return ""
    d = json.loads(p.read_text())
    ys = sorted(d.get("boroughs", {}))
    if not ys:
        return ""
    last = ys[-1]
    b = d["boroughs"][last]
    rows = "".join(f'<tr><td>{_bl(k)}</td><td>{v["starts"]:,}</td><td>{v["social_starts"]:,}</td><td>{v["completions"]:,}</td></tr>'
                   for k, v in sorted(b.items(), key=lambda kv: -kv[1]["starts"]))
    trend = "".join(f'<div><b>{d["london"][y]["starts"]:,}</b><span>affordable starts {H.escape(y)}</span></div>' for y in ys[-4:])
    return f'''<section class="ap-s" style="padding-top:0"><div class="wrap"><h2 style="margin:0">Affordable homes started with GLA funding</h2>
<p class="pd-note">GLA housing programmes, homes started on site and completed by borough, financial year {H.escape(last)} (updated weekly from the London Datastore, {d.get("generated", "")}). Grant-funded affordable starts are an early sign of where housing associations and councils are building.</p>
<div class="lv-k" style="margin-top:12px">{trend}</div>
<div class="apc" style="overflow-x:auto;margin-top:12px"><table class="cal" style="width:100%"><tr><th>Borough</th><th>Affordable starts</th><th>of which social rent</th><th>Affordable completions</th></tr>{rows}</table></div></div></section>'''


def signals_tool(pages_mod):
    page = pages_mod.page
    body = '''<section class="pd-h"><div class="wrap"><div class="crumb"><a href="/">Terrayne</a> › <a href="/products/supply/">Supply Outlook</a> › London pipeline</div>
<span class="st-chip st-live">Live · free</span> <span class="eyebrow" style="margin-left:10px">Terrayne Supply Outlook</span>
<h1>London’s housing pipeline, quarter by quarter.</h1>
<p class="ap-lead">Homes approved, started and completed in schemes of 10+ homes, as recorded by London boroughs. When approvals keep coming but starts fall, schemes are stalling. Data, not investment advice.</p><p class="pd-note" id="sgg"></p></div></section>
<section class="ap-s" style="padding-top:6px"><div class="wrap"><div class="apc">
<div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:center"><div style="display:flex;gap:16px;flex-wrap:wrap;font-size:13px;color:#c9d3e3"><span><i style="display:inline-block;width:12px;height:3px;background:#8fa3c4;vertical-align:middle;margin-right:6px"></i>Approved</span><span><i style="display:inline-block;width:12px;height:3px;background:#F5B544;vertical-align:middle;margin-right:6px"></i>Started</span><span><i style="display:inline-block;width:12px;height:3px;background:#3ddc97;vertical-align:middle;margin-right:6px"></i>Completed</span></div>
<select id="sgb" aria-label="Borough" style="background:#0b1628;border:1px solid #2c3f66;border-radius:8px;color:#fff;padding:9px 12px;font:inherit"></select></div>
<div id="sgc" style="margin-top:12px"></div><div class="pd-k" id="sgk" style="margin-top:12px"></div></div>
<h2 style="margin:28px 0 6px;font-size:22px">Official counts, up to date</h2><p class="pd-note" style="margin:0 0 12px">Two government counts of finished homes. They cover all new homes, not only schemes of 10+, and arrive sooner than borough records.</p>
<div id="sgo"></div></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap"><p class="pd-note">The last eight quarters are provisional: boroughs often record starts and completions a year or more late, and big schemes start in a single quarter, so recent figures rise later and single quarters jump around. Comparisons use settled years only. Developers at appeal and their lenders are listed below.</p></div></section>'''
    return page("London housing pipeline: homes approved, started and completed | Terrayne",
                "Free: quarterly London pipeline of homes approved, started and completed, by borough, from borough records. Data, not advice.",
                "/signals/", CSS + LIVE_CSS + body + affordable_section() + developers_section() + insolvency_section() + SIG_JS)


def track_record(pages_mod, tline, live):
    """Public track record: how Terrayne's forecasts did on data they never saw. Built from timeline.json["backtest"]
    and live.json["test"]; weak results are shown as they are."""
    e, page = pages_mod.e, pages_mod.page
    bt = (tline or {}).get("backtest") or {}
    fw = (tline or {}).get("forward") or {}
    fwd = ((f"Forward record: since {e(fw.get('since', ''))} we have logged the expected and worst-case finish of {fw.get('logged', 0):,} approved London schemes "
            "that hadn’t yet completed, and we never overwrite a forecast: each revision is kept beside the original. ")
           + (f"{fw['completed']} have since completed; {round(fw['within_worst'] * 100)}% finished within our original worst case, with a typical error of {fw['median_abs_error_months']} months."
              if fw.get("completed") else "None has completed yet, so the first real results will appear here as boroughs record completions.")) if fw.get("logged") else ""
    lt = (live or {}).get("test") or {}
    pc = lambda v: f"{round(v * 100)}%" if v is not None else "–"
    body = '''<section class="pd-h"><div class="wrap"><div class="crumb"><a href="/">Terrayne</a> › Track record</div><div class="eyebrow">Track record</div>
<h1>How our forecasts did on data they never saw.</h1><p class="ap-lead">Every Terrayne forecast is tested the same way: built only from older records, then checked against what actually happened. We publish the results, good or bad, and update them automatically.</p></div></section>'''
    bef, aft = bt.get("before") or {}, bt.get("after") or {}
    body += f'''<section class="ap-s" style="padding-top:6px"><div class="wrap"><div class="apc"><div class="eyebrow">Timeline · how long schemes take</div>
<h2 style="margin:6px 0 10px">Predicting decision to completion</h2>
<p style="color:#c9d3e3;line-height:1.6">We predicted London schemes of 10+ homes decided in {e(bt.get("test_decided", "2018"))} that later recorded a completion, using only schemes decided before {e((bt.get("trained_before") or "2016")[:4])}. The raw estimates were too optimistic: London schemes now take longer than they used to. So we calibrated them on schemes decided in 2016–17, carrying the lengthening trend forward a year, and checked the calibrated estimates on the {e(bt.get("test_decided", "2018"))} schemes they had never seen. The calculator, reports and Monitor use the calibrated version.</p>
<p style="color:#c9d3e3;line-height:1.6">{fwd}</p>
<table class="cal" style="width:100%;border-collapse:collapse;font-size:14px;margin-top:12px"><tr><th></th><th>Before calibration</th><th>Calibrated (what we use)</th><th>Aim</th></tr>
<tr><td style="font-family:var(--sans)">Finished within our worst case</td><td>{pc(bef.get("within_worst"))}</td><td>{pc(aft.get("within_worst"))}</td><td>about 90%</td></tr>
<tr><td style="font-family:var(--sans)">Finished by our typical estimate</td><td>{pc(bef.get("within_p50"))}</td><td>{pc(aft.get("within_p50"))}</td><td>about 50%</td></tr>
<tr><td style="font-family:var(--sans)">Typical gap, estimate vs reality</td><td>{bef.get("median_abs_error_months", "–")} months</td><td>{aft.get("median_abs_error_months", "–")} months</td><td>as small as possible</td></tr>
<tr><td style="font-family:var(--sans)">Schemes tested</td><td colspan="3">{aft.get("tested", "–")}</td></tr></table>
<p class="pd-note">{e(bt.get("note") or "")} Calibration: typical times × {e(((tline or {}).get("calibration") or {}).get("p50_factor", "–"))}, spread × {e(((tline or {}).get("calibration") or {}).get("spread_factor", "–"))}. Source: GLA Planning London Datahub, updated {e((tline or {}).get("generated", ""))}.</p></div></div></section>'''
    cal = "".join(f'<tr><td>{e(c["band"])}</td><td>{c["n"]}</td><td>{round(c["predicted"]*100)}%</td><td>{round(c["actual"]*100)}%</td></tr>' for c in lt.get("calibration", []))
    body += f'''<section class="ap-s" style="padding-top:0"><div class="wrap"><div class="apc"><div class="eyebrow">Odds · approval odds (beta)</div>
<h2 style="margin:6px 0 10px">Predicting planning decisions</h2>
<p style="color:#c9d3e3;line-height:1.6">Trained on decisions up to {e((lt.get("test_period") or " to ").split(" to ")[0])}, tested on the {lt.get("tested_on", "–")} decisions since. An honest result: the odds are only slightly better than using London’s average approval rate, because the open data doesn’t yet include objections or officer recommendations. That’s why Odds stays in beta.</p>
<div class="pd-k"><div><b>{lt.get("tested_on", "–")}</b><span>decisions tested</span></div><div><b>{lt.get("auc", "–")}</b><span>how well it tells approvals from refusals (AUC: 0.5 = guessing, 1 = perfect)</span></div>
<div><b>{lt.get("brier", "–")}</b><span>error score (lower is better)</span></div><div><b>{lt.get("brier_baseline", "–")}</b><span>error score from guessing the average</span></div></div>
{('<table class="cal" style="width:100%;border-collapse:collapse;font-size:14px;margin-top:12px"><tr><th>Predicted odds</th><th>Schemes</th><th>Average predicted</th><th>Actually approved</th></tr>' + cal + '</table>') if cal else ''}
<p class="pd-note">Source: GLA Planning London Datahub, updated {e((live or {}).get("generated", ""))}.</p></div></div></section>'''
    body += '''<section class="ap-s" style="padding-top:0"><div class="wrap"><div class="apc"><div class="eyebrow">Momentum Index</div><p style="color:#c9d3e3;line-height:1.6;margin:8px 0 0">The Index measures how fast an area is changing, not where prices will go. Its back-test against later price growth is on the <a href="/london/">Index page</a>. In short: high momentum has not meant higher price growth, so we don’t sell it as a price forecast.</p></div></div></section>'''
    return page("Track record: how Terrayne’s forecasts performed | Terrayne",
                "How Terrayne’s Timeline and approval-odds forecasts performed on London planning data they never saw, published openly.",
                "/track-record/", CSS + LIVE_CSS + body)


def index_page(pages_mod, kind):
    """/delivery-index/ and /activity-index/: borough indexes from data/indexes.json (scripts/indexes.py)."""
    import json, pathlib, html as H
    page = pages_mod.page
    root = pathlib.Path(__file__).resolve().parent.parent
    p = root / "data" / "indexes.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text())
    ix, labels = d[kind], d["labels"]
    hist_p = root / "data" / "indexes-history.json"
    hist = json.loads(hist_p.read_text()) if hist_p.exists() else []
    import datetime as _dt
    _g = _dt.date.fromisoformat(d["generated"])
    prev = next((h[kind] for h in reversed(hist) if (_g - _dt.date.fromisoformat(h["date"])).days >= 6), {})
    if kind == "delivery":
        title, path, h1 = "London Delivery Index", "/delivery-index/", "Which London boroughs turn planning into finished homes."
        lead = ("One score per borough for how reliably planning becomes completed homes: decision speed, decisions on time, approval rates, "
                "how many approved schemes actually start, build speed, the government’s Housing Delivery Test and net new homes. "
                "Speeds compare schemes of the same size, so boroughs with many large towers aren’t penalised for building them.")
        use = "For lenders and developers: where schemes are likeliest to start and finish on time, and where to allow more time."
    else:
        title, path, h1 = "London Construction Activity Index", "/activity-index/", "Where London is building right now."
        lead = ("One score per borough for how much building is happening now: new homes given an energy certificate in the last year and the trend, "
                "and homes approved in the last year, all per 1,000 residents. Street licences for scaffolding, hoarding and cranes are shown for "
                "each borough too, but not scored, because only about half of London’s boroughs record them.")
        use = "For investors, contractors and suppliers: where activity is rising before it shows up in completions."
    fmt = {"planning_speed": lambda v: f"{v:.2f}× London", "build_speed": lambda v: f"{v:.2f}× London",
           "majors_on_time": lambda v: f"{round(v * 100)}%", "housing_approval": lambda v: f"{round(v * 100)}%",
           "start_rate": lambda v: f"{round(v * 100)}%", "hdt": lambda v: f"{round(v * 100)}%",
           "net_additions": lambda v: f"{v:.1f}", "new_homes": lambda v: f"{v:.1f}", "new_homes_trend": lambda v: f"{'+' if v > 0 else ''}{round(v * 100)}%",
           "approvals": lambda v: f"{v:.1f}", "street_licences": lambda v: f"{v:.2f}"}
    rows = ""
    for r in ix["boroughs"]:
        ch = prev.get(r["code"])
        mv = "" if ch is None else (f'<span style="color:#3DDC97">▲{r["score"] - ch}</span>' if r["score"] > ch else f'<span style="color:#FF8A7A">▼{ch - r["score"]}</span>' if r["score"] < ch else '<span style="color:#9fb0c8">=</span>')
        bars = "".join(f'<div class="ixc"><span>{H.escape(labels[k])}</span><i><b style="width:{c["pct"]}%"></b></i><em>{H.escape(fmt[k](c["value"]))}</em></div>'
                       for k, c in r["components"].items())
        if kind == "activity":
            st = r.get("street")
            bars += ('<div class="ixc"><span>Street licences for building work, last 3 months (not scored)</span><i></i><em>'
                     + (f'{st["total"]:,}' if st else "not recorded") + '</em></div>')
        cf = {"H": "High", "M": "Medium", "L": "Low"}[r["cf"]]
        rows += (f'<details class="ixr"><summary><span class="rk">{r["rank"]}</span><span class="nm">{H.escape(r["name"])}</span>'
                 f'<span class="bar"><b style="width:{r["score"]}%"></b></span><span class="sc">{r["score"]}</span><span class="mv">{mv}</span></summary>'
                 f'<div class="ixd">{bars}<p class="pd-note">Data confidence: {cf} ({r["used"]} of {r["of"]} measures available).'
                 + (f' <a href="{_bu}" style="color:var(--accent)">Full {H.escape(r["name"])} page →</a>' if (_bu := __import__("boroughs").url(r["name"])) else "") + '</p></div></details>')
    weights = "".join(f'<li><b>{round(w * 100)}%</b> {H.escape(labels[k])}</li>' for k, w in ix["weights"].items())
    sources = "; ".join(H.escape(s) for s in ix["sources"])
    other = ('<a href="/activity-index/">London Construction Activity Index →</a>' if kind == "delivery" else '<a href="/delivery-index/">London Delivery Index →</a>')
    cite = f"Terrayne {title}, {d['generated']}. https://terrayne.co{path}"
    body = f'''<section class="pd-h"><div class="wrap"><div class="crumb"><a href="/">Terrayne</a> › <a href="/london/">Index</a> › {title}</div>
<div class="eyebrow">{title} · updated weekly · {H.escape(d["generated"])}</div><h1>{h1}</h1><p class="ap-lead">{lead}</p><p class="pd-note">{use}</p></div></section>
<section class="ap-s" style="padding-top:6px"><div class="wrap"><div class="apc">
<div class="ixh"><span>#</span><span>Borough</span><span></span><span>Score</span><span>Week</span></div>{rows}
<p class="pd-note" style="margin-top:14px">Scores run from 0 to 100 and compare London boroughs with each other: 50 is the London middle, not a pass mark. Tap a borough to see each measure, its value and how it ranks. A measure with no data for a borough is left out and the others re-weighted. The City of London isn’t ranked: with about 9,000 residents, per-resident figures don’t compare.</p></div></div></section>
<section class="ap-s" style="padding-top:0"><div class="wrap"><div class="apc"><div class="eyebrow">Method</div>
<ul class="ixw">{weights}</ul>
<p style="color:#c9d3e3;line-height:1.6">Each measure is turned into a percentile rank across boroughs (higher is better for {"delivery" if kind == "delivery" else "activity"}), then combined with the weights above. Every Monday the scores are rebuilt from the latest official files and the previous week’s scores are kept, so changes can be tracked over time.</p>
<p class="pd-note">Sources: {sources} (<a href="/sources/">all data sources</a>). Contains public sector information licensed under the Open Government Licence v3.0. Information, not advice.</p>
<p class="pd-note">Cite as: <span translate="no">{H.escape(cite)}</span></p><p style="margin-top:10px">{other}</p></div></div></section>
<style>.ixh,.ixr summary{{display:grid;grid-template-columns:34px minmax(0,1.3fr) minmax(0,1.6fr) 44px 40px;gap:12px;align-items:center}}
.ixh{{color:#9fb0c8;font-size:12px;padding:0 0 8px;border-bottom:1px solid var(--line)}}
.ixr{{border-bottom:1px solid #1e2c46}}.ixr summary{{cursor:pointer;list-style:none;padding:11px 0}}.ixr summary::-webkit-details-marker{{display:none}}
.ixr .rk{{font-family:var(--mono,"JetBrains Mono",monospace);color:#9fb0c8}}.ixr .nm{{color:#fff;font-weight:600}}
.ixr .bar{{height:8px;background:#1e2c46;border-radius:6px;overflow:hidden}}.ixr .bar b{{display:block;height:100%;background:var(--accent)}}
.ixr .sc{{font:600 16px "JetBrains Mono",monospace;color:#fff;text-align:right}}.ixr .mv{{font:12px "JetBrains Mono",monospace;text-align:right}}
.ixd{{padding:4px 0 14px 46px;display:grid;gap:8px}}.ixc{{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr) 110px;gap:12px;align-items:center;font-size:13.5px}}
.ixc span{{color:#c9d3e3}}.ixc i{{height:6px;background:#1e2c46;border-radius:4px;overflow:hidden}}.ixc i b{{display:block;height:100%;background:#8FA3C4}}
.ixc em{{font-style:normal;font-family:"JetBrains Mono",monospace;color:#fff;text-align:right}}
.ixw{{list-style:none;padding:0;margin:10px 0 14px;display:grid;gap:6px;color:#c9d3e3}}.ixw b{{display:inline-block;width:48px;font-family:"JetBrains Mono",monospace;color:var(--accent)}}
@media(max-width:640px){{.ixh,.ixr summary{{grid-template-columns:26px minmax(0,1fr) 40px 34px}}.ixh span:nth-child(3),.ixr .bar{{display:none}}.ixd{{padding-left:0}}.ixc{{grid-template-columns:minmax(0,1fr) 90px}}.ixc i{{display:none}}}}</style>'''
    return page(f"{title}: London boroughs ranked | Terrayne", f"{title}: every London borough scored weekly from official data. {use}", path, CSS + LIVE_CSS + body)


# (source, what we take from it, where it's used [(label, url)], how often we refresh it, data file whose date we show or None)
SOURCES = [
    ("GLA Planning London Datahub", "Every planning application in London: filings, decisions, starts and completions",
     [("Momentum Index", "/london/"), ("Planning tracker", "/planning.html"), ("Class MA", "/class-ma/"), ("Timeline", "/timeline/"), ("Approval odds", "/live/"), ("Stalled Sites", "/stalled-sites/"), ("Readiness", "/readiness/"), ("Precedent", "/precedent/"), ("Supply Outlook", "/supply/"), ("Exit", "/exit/"), ("Early Warning", "/products/monitor/#early-warning"), ("London pipeline", "/signals/"), ("Delivery Index", "/delivery-index/"), ("Monday Brief", "/monday-brief/")],
     "Every morning (feed), every Monday (scores)", "feed.json"),
    ("MHCLG planning statistics (PS1, PS2, P152)", "Major decisions made on time, approval rates, decisions overturned at appeal",
     [("Timeline", "/timeline/"), ("Approval odds", "/live/"), ("Delivery Index", "/delivery-index/")], "Quarterly, checked every Monday", "official.json"),
    ("MHCLG Housing Delivery Test", "Homes delivered against need, by borough", [("Timeline", "/timeline/"), ("Delivery Index", "/delivery-index/")], "Yearly, checked every Monday", "official.json"),
    ("MHCLG Live Table 122", "Net additional homes per year", [("London pipeline", "/signals/"), ("Delivery Index", "/delivery-index/")], "Yearly, checked every Monday", "official.json"),
    ("Energy Performance Certificates (MHCLG)", "New homes certified each quarter; commercial energy ratings by postcode sector",
     [("London pipeline", "/signals/"), ("Construction Activity Index", "/activity-index/"), ("Postcode check", "/#check")], "Quarterly (new homes), weekly (commercial)", "epc.json"),
    ("Building Safety Regulator", "Gateway 2 approval times for tall buildings", [("Timeline", "/timeline/")], "Each BSR release", None),
    ("HM Land Registry", "Resale and new-build sale prices; UK House Price Index", [("Momentum Index", "/london/"), ("Postcode check", "/#check"), ("Exit", "/exit/")], "Monthly sales, checked weekly", "newbuild.json"),
    ("HM Land Registry: companies that own property", "Land in London owned by UK and overseas companies (title, tenure, owner, company number), matched to development sites by address", [("Stalled Sites", "/products/stalled-sites/"), ("Early Warning", "/products/monitor/#early-warning")], "Monthly, matched every Monday", "owners.json"),
    ("ONS construction output price indices", "How fast new-housing build costs are rising (12-month change)", [("Timeline calculator", "/timeline/")], "Quarterly, checked weekly", "markets.json"),
    ("ONS Price Index of Private Rents", "Average private rent by London borough, by bedrooms, and its change on a year earlier (official statistics in development)", [("Borough pages", "/borough/"), ("Supply Outlook", "/supply/")], "Monthly, checked weekly", "markets.json"),
    ("Environment Agency: Risk of Flooding from Surface Water", "Surface-water flood risk band at and around a site (high, medium, low), read from the EA's national map in about 24 m squares", [("Postcode check", "/#check"), ("Postcode Report", "/postcode-report/")], "Monthly", "swf/index.json"),
    ("DfE school capacity survey", "School places and pupils on roll for every state school, summed within 1 km of a site", [("Postcode check", "/#check"), ("Postcode Report", "/postcode-report/")], "Yearly, checked weekly", "site/index.json"),
    ("TfL and Office of Rail and Road", "Station entries and exits; public transport access (PTAL)", [("Momentum Index", "/london/"), ("Postcode check", "/#check")], "Yearly", None),
    ("Office for National Statistics and Nomis", "Small-area population, Census 2021 tenure", [("Momentum Index", "/london/"), ("Postcode check", "/#check")], "Yearly", None),
    ("GLA population projections", "Residents per borough, for per-person measures", [("Delivery Index", "/delivery-index/"), ("Construction Activity Index", "/activity-index/")], "Each GLA release", "borough.json"),
    ("planning.data.gov.uk (MHCLG)", "Conservation areas, Article 4, listed buildings, flood zones, green belt, tree preservation, nature sites, brownfield land",
     [("Postcode check", "/#check"), ("Postcode Report", "/postcode-report/")], "Every Sunday", None),
    ("Greater London Authority (London Datastore)", "Opportunity Areas, Housing Zones, CAZ, industrial land, 2026 housing land sites, protected views, air quality, affordable housing",
     [("Postcode check", "/#check"), ("London pipeline", "/signals/")], "Every Sunday", "affordable.json"),
    ("Planning Inspectorate", "Planning appeals and their outcomes", [("Approval odds", "/live/"), ("Postcode check", "/#check")], "Every Sunday", "appeals.json"),
    ("London councils’ committee papers", "Planning committee dates for pending schemes", [("Approval odds", "/live/")], "Tuesday, Thursday and Saturday", "committee.json"),
    ("Valuation Office Agency", "Offices, shops and industrial units, now and ten years ago", [("Postcode check", "/#check")], "Every Sunday", None),
    ("English Indices of Deprivation 2025", "Deprivation, crime and living environment by small area", [("Postcode check", "/#check")], "Fixed release", None),
    ("Department for Transport, Street Manager", "Street licences for scaffolding, hoarding, cranes and site compounds", [("Construction Activity Index", "/activity-index/"), ("Postcode check", "/#check")], "Every Sunday", "streetworks.json"),
    ("Companies House", "New businesses by postcode sector; developer company status and charges; borrower checks for Early Warning", [("London pipeline", "/signals/"), ("Postcode check", "/#check"), ("Early Warning", "/products/monitor/#early-warning")], "Every Sunday", "business.json"),
    ("The Gazette", "Insolvency notices for property and construction companies", [("London pipeline", "/signals/"), ("Early Warning", "/products/monitor/#early-warning")], "Every Sunday", "insolvency.json"),
    ("Find a Tender and Contracts Finder", "Council development and regeneration opportunities", [("For developers", "/developers/")], "Every Sunday", "tenders.json"),
    ("UK Power Networks", "Spare electricity network capacity near a site", [("Postcode check", "/#check")], "Every Sunday", "grid.json"),
    ("MHCLG, DESNZ and Bank of England", "Land values, empty homes, waiting lists, heat network zones, Bank Rate", [("Postcode check", "/#check")], "Every Sunday", "borough.json"),
    ("Department for Education", "Schools near a site", [("Postcode check", "/#check")], "Every Sunday", None),
]


def sources_page(pages_mod):
    """/sources/: one table of every data source, what we take from it, where it appears and how fresh it is."""
    import json, pathlib, html as H
    root = pathlib.Path(__file__).resolve().parent.parent
    def when(f):
        if not f:
            return ""
        try:
            d = json.loads((root / "data" / f).read_text())
            g = d.get("generated") if isinstance(d, dict) else None
            if not g:
                return ""
            import datetime as _d
            return "Last refreshed " + _d.date.fromisoformat(g[:10]).strftime("%-d %b %Y")
        except Exception:  # noqa: BLE001
            return ""
    rows = "".join(
        f'<tr><td><b>{H.escape(s)}</b></td><td>{H.escape(w)}</td><td>{" · ".join(f"<a href=\"{u}\">{H.escape(l)}</a>" for l, u in used)}</td>'
        f'<td>{H.escape(up)}<span class="src-d">{when(f)}</span></td></tr>' for s, w, used, up, f in SOURCES)
    body = f'''<section class="pd-h"><div class="wrap"><div class="crumb"><a href="/">Terrayne</a> › Data sources</div><div class="eyebrow">Data sources</div>
<h1>Where every number comes from.</h1><p class="ap-lead">Terrayne is built only from official and public data. This page lists every source, what we take from it, where it appears on the site, and how often we refresh it. How each score and index is calculated is on <a href="/methodology.html">the method page</a> and on each index’s own page.</p></div></section>
<section class="ap-s" style="padding-top:6px"><div class="wrap"><div class="apc" style="overflow-x:auto">
<table class="srct"><thead><tr><th>Source</th><th>What we use</th><th>Where it appears</th><th>How often</th></tr></thead><tbody>{rows}</tbody></table>
<p class="pd-note" style="margin-top:14px">Contains public sector information licensed under the Open Government Licence v3.0. Contains OS data © Crown copyright and database right; Royal Mail data © Royal Mail copyright and database right; National Statistics data © Crown copyright and database right; HM Land Registry data © Crown copyright and database right. Powered by TfL Open Data. Each source can be incomplete, delayed or later corrected; every page shows when its data was last updated. Information, not advice.</p>
<p style="margin-top:12px"><a href="/methodology.html">How the scores work →</a> &nbsp; <a href="/track-record/">How accurate the forecasts are →</a></p></div></div></section>
<style>.srct{{width:100%;border-collapse:collapse;font-size:14px;min-width:760px}}.srct th{{text-align:left;color:#9fb0c8;font-weight:500;font-size:12.5px;padding:8px 10px;border-bottom:1px solid var(--line)}}
.srct td{{padding:12px 10px;border-bottom:1px solid #1e2c46;vertical-align:top;color:#c9d3e3}}.srct td b{{color:#fff}}.srct a{{color:var(--accent)}}.src-d{{display:block;color:#9fb0c8;font-size:12.5px;margin-top:3px}}
@media(max-width:640px){{.srct{{min-width:0}}.srct thead{{display:none}}.srct tr{{display:grid;gap:4px;padding:12px 0;border-bottom:1px solid #1e2c46}}.srct td{{padding:0;border:0}}}}</style>'''
    return page_wrap(pages_mod, "Data sources: where every Terrayne number comes from | Terrayne",
                     "Every official and public data source behind Terrayne, what we take from it, where it appears and how often it is refreshed.", "/sources/", body)


def page_wrap(pages_mod, title, desc, path, body):
    return pages_mod.page(title, desc, path, CSS + body)
