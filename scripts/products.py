"""Product pages (/products/<slug>/) and the Solutions page (/solutions/), built by pages.py every Monday.

Seven products on one engine. Each page says honestly what is live today and what is still being built
(status chips: Live / Beta / In build), so nothing is sold before it exists. Figures come from the public
data files only (momentum.json top 10, classma.json, feed.json); no paid data appears here.
Edit PRODUCTS / STATUS here, never the generated HTML.
"""

HELLO = "hello@terrayne.co"

# slug, name, status ("live" | "beta" | "build"), one-line promise
PRODUCTS = [
    ("property", "Terrayne Property", "live", "Where London is changing, and what’s planned around any site."),
    ("live", "Terrayne Live", "beta", "Approval odds for London schemes, and the reasons they move."),
    ("timeline", "Terrayne Timeline", "build", "How long a London scheme will really take, and what delay will cost."),
    ("grades", "Terrayne Grades", "build", "An A to D timeline grade for any London development site."),
    ("monitor", "Terrayne Monitor", "beta", "Every site or loan you care about, watched every day."),
    ("signals", "Terrayne Signals", "build", "London pipeline data for investors in developers and housebuilders."),
    ("api", "Terrayne Index & API", "beta", "The Momentum Index and Terrayne data, in your own systems."),
]
STATUS = {"live": ("st-live", "Live"), "beta": ("st-beta", "Beta"), "build": ("st-build", "In build")}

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
    return f'<section class="ap-s"><div class="wrap"><h2>One engine, seven products</h2><p class="ap-sub">Every Terrayne product runs on the same official London data, read every week.</p>{catalogue(e, slug)}</div></section>'


def build(pages_mod, pub, cm, feed):
    """Return {path: html} for every product page and the Solutions page."""
    e, page = pages_mod.e, pages_mod.page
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
                       ["Manchester (beta) and more UK cities", "Score history going back further, for every square on the map"])
    body += more(e, "property")
    out["/products/property/"] = page("Terrayne Property: the Momentum Index, postcode checks and the Monday Brief | Terrayne",
                                      "Where London is changing and what’s planned around any site: the Momentum Index, free postcode checks, the Monday Brief and £12 Postcode Reports.",
                                      "/products/property/", CSS + body)

    # ---------------- Live ----------------
    brows = "".join(f'<div><b>{pct(b["approval_rate"])}</b><span>{e(b["borough"])} · {b["decided_24m"]} decided · median {b.get("median_days") or "–"} days</span></div>' for b in bs[:4])
    body = hero(e, "live", "Approval odds", "Will it get approved, and how fast?",
                "Live tracks how London boroughs decide, starting with office-to-home (Class MA) conversions, where approval rates differ hugely from borough to borough. Next: odds for every significant scheme, updated as decisions, objections and appeals come in, with the reasons each one moved.",
                '<a class="btn" href="/class-ma/">See the Class MA tracker</a>' + ask("Terrayne Live early access", "Get scheme odds first", True))
    body += f'''<section class="ap-s" style="padding-top:8px"><div class="wrap"><div class="eyebrow">London office-to-home (Class MA), last 12 months</div><div class="pd-k">
<div><b>{pct(lon.get("approval_rate"))}</b><span>approved across London (decided in 24 months)</span></div>
<div><b>{lon.get("filed_12m", "–")}</b><span>applications filed</span></div>
<div><b>{lon.get("homes_12m", "–"):,}</b><span>homes proposed</span></div>
<div><b>{lon.get("median_days", "–")}</b><span>median days to a decision</span></div></div>
<div class="eyebrow" style="margin-top:22px">Highest approval rates (15+ decisions)</div><div class="pd-k">{brows}</div></div></section>''' if lon else ""
    body += today_next(["<b>Class MA approval rate and decision time</b> for every London borough",
                        "<b>Every new Class MA filing</b>, with its council reference, in the tracker and the Monday Brief",
                        "<b>Decided this week</b>: approvals and refusals of significant schemes near your areas"],
                       ["<b>Odds for each significant scheme</b>, from thousands of past London decisions: borough, size, use, objections, officer recommendation and appeal history",
                        "<b>Why it moved</b>: a plain-English reason every time a scheme’s odds change",
                        "<b>A live ticker</b> of London’s biggest schemes and their odds",
                        "<b>A published track record</b>: every forecast logged and checked against the decision"])
    body += more(e, "live")
    out["/products/live/"] = page("Terrayne Live: approval odds for London planning applications | Terrayne",
                                  "How London boroughs decide: Class MA approval rates and decision times today, and odds for every significant scheme next.",
                                  "/products/live/", CSS + body)

    # ---------------- Timeline (flagship) ----------------
    body = hero(e, "timeline", "The flagship · for lenders and developers", "How long will this scheme really take, and what will delay cost?",
                "Timeline will be the independent benchmark for London development timelines. We are rebuilding how long thousands of past schemes actually took, from planning decision to finished homes, using public records: council decisions, then when the new homes first appear in the EPC register and on the council-tax list. For your site you’ll get a likely finish, a worst case and the cost of every month of slippage, on one A4 page that drops straight into a credit paper.",
                ask("Terrayne Timeline early access") + ask("Terrayne lender benchmark", "Join the free lender benchmark", True))
    body += '''<section class="ap-s" style="padding-top:8px"><div class="wrap pd-two">
<div class="apc"><div class="eyebrow">What a Timeline report will show</div><ul class="pd-list">
<li><b>Expected finish (P50)</b> and <b>worst case (P90)</b>, in months from today</li>
<li><b>Each stage</b>: planning decision, pre-start conditions, Building Safety Regulator Gateway 2 for tall buildings, construction, completion</li>
<li><b>Delay cost per month</b> in £, from your loan, rate and costs</li>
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
    body += today_next(["Planning decision times for every London borough, by scheme size and type (from the GLA Planning London Datahub)",
                        "Class MA decision times by borough, live on the Class MA tracker"],
                       ["Start-on-site and completion dates for past schemes, matched from the EPC register and council-tax lists",
                        "Gateway 2 and Gateway 3 waiting times for tall buildings",
                        "The Timeline report, delay-cost calculator and A4 PDF",
                        "Per-deal and annual pricing for lenders"], "Data already in hand", "Being built")
    body += more(e, "timeline")
    out["/products/timeline/"] = page("Terrayne Timeline: how long a London development will take, and delay cost | Terrayne",
                                      "The independent benchmark for London development timelines: likely finish, worst case and delay cost, from what thousands of past schemes actually took.",
                                      "/products/timeline/", CSS + body)

    # ---------------- Grades ----------------
    body = hero(e, "grades", "A to D", "One letter for a site’s timeline risk.",
                "Every Timeline report will carry a Terrayne Grade: A to D, for how likely a scheme is to finish on time, compared with similar London schemes. One shorthand a lender, developer and adviser can all use.",
                ask("Terrayne Grades early access"))
    body += '''<section class="ap-s" style="padding-top:8px"><div class="wrap"><div class="pd-scale">
<div><b>A</b><p>Comparable schemes usually finish close to plan. Few known causes of delay.</p></div>
<div><b>B</b><p>Some slippage is normal here. Risks are known and manageable.</p></div>
<div><b>C</b><p>Delays are common for schemes like this. Plan contingency into the loan.</p></div>
<div><b>D</b><p>Long, uncertain timelines are likely: tall-building gateways, refusals, appeals or stalled neighbours.</p></div></div>
<p class="pd-note">A Terrayne Grade describes a site’s timeline risk from public planning and building records. It isn’t a credit rating, says nothing about a borrower’s ability to repay, and isn’t financial advice. The method and its track record will be published in full.</p></div></section>'''
    body += today_next(["The building blocks: decision times by borough, size and type, and Class MA approval rates"],
                       ["Grades on every Timeline report and in Monitor", "Grade history for each site, so you can see when risk changes",
                        "Developers can buy a report on their own scheme to share with lenders"], "Data already in hand")
    body += more(e, "grades")
    out["/products/grades/"] = page("Terrayne Grades: an A to D timeline grade for London development sites | Terrayne",
                                    "One letter for a site’s timeline risk, compared with similar London schemes. Built from public planning and building records.",
                                    "/products/grades/", CSS + body)

    # ---------------- Monitor ----------------
    body = hero(e, "monitor", "Watch every site", "Every site or loan you care about, watched every day.",
                "Save the places that matter and Terrayne watches them: new filings, approvals and refusals nearby, in your Monday Brief and, on Team, the same afternoon. For lenders, Monitor will take a whole loan book and show every loan’s risk on one screen.",
                '<a class="btn" href="/account.html?signup" data-ev="signup">Start free</a><a class="btn ghost" href="/#pricing">See Team</a>')
    body += today_next(["<b>Saved places</b> with your own search radius, on Pro and Team",
                        "<b>Same-day alerts</b> (Team) for big filings, approvals and refusals near your saved places",
                        "<b>Monday Brief</b> for every watchlist area and saved place, with a PDF",
                        "<b>Shared team watchlists</b> for up to 5 people"],
                       ["<b>Loan-book upload</b>: a spreadsheet of sites, matched to their planning records",
                        "<b>One dashboard</b> for every loan: stage, Grade, expected finish and what changed",
                        "<b>Grade history</b> and alerts when a loan’s timeline risk moves",
                        "<b>Exports</b> for credit committees and monitoring reports"])
    body += more(e, "monitor")
    out["/products/monitor/"] = page("Terrayne Monitor: alerts for every London site or loan | Terrayne",
                                     "Saved places, same-day planning alerts and the Monday Brief today; a whole-loan-book dashboard for development lenders next.",
                                     "/products/monitor/", CSS + body)

    # ---------------- Signals ----------------
    body = hero(e, "signals", "For investors", "See a developer’s London pipeline move before the results do.",
                "Signals will turn planning data into a weekly view of the London pipeline behind listed housebuilders, developers and REITs: what they’ve filed, what’s been approved or refused, and how long it’s taking compared with the market. Data, not tips.",
                ask("Terrayne Signals early access"))
    body += today_next(["Every significant London filing and decision, weekly, with applicant and council reference",
                        "Homes, office-to-home and commercial floorspace for each scheme"],
                       ["Filings matched to listed companies and their subsidiaries (with Companies House)",
                        "Weekly pipeline measures for each company: filed, approved, refused, stalled, time to decision",
                        "A back-tested record before anything is sold",
                        "Delivery as a data feed and through the API"], "Data already in hand")
    body += '<section class="ap-s" style="padding-top:0"><div class="wrap"><p class="pd-note">Signals will provide data and analysis only. It won’t make recommendations to buy or sell any investment.</p></div></section>'
    body += more(e, "signals")
    out["/products/signals/"] = page("Terrayne Signals: London planning pipeline data for investors | Terrayne",
                                     "A weekly view of the London planning pipeline behind listed housebuilders and developers. Data, not tips.",
                                     "/products/signals/", CSS + body)

    # ---------------- Index & API ----------------
    ex = top[0] if top else {"n": "Ilford", "s": 81, "c12": -6}
    code = ('GET https://terrayne.co/data/momentum.json\n\n{\n  "generated": "' + e(pub.get("generated", "")) + '",\n  "areas": [\n    { "n": "' + e(ex["n"]) + '", "s": ' + str(ex["s"])
            + ', "c12": ' + str(ex.get("c12") or 0) + ', "cf": ["' + e((ex.get("cf") or ["H"])[0]) + '", []] },\n    …\n  ]\n}')
    body = hero(e, "api", "For data teams", "The Momentum Index, in your own systems.",
                "The public top 10 of the Momentum Index is free to use with a credit, as open JSON updated every Monday. Full data, every map square, the planning feed and, soon, Timeline and Grades are available under licence for banks, funds, insurers and platforms.",
                ask("Terrayne data licence", "Ask about a data licence") + '<a class="btn ghost" href="/london/">See the Index</a>')
    body += f'<section class="ap-s" style="padding-top:8px"><div class="wrap pd-two"><div class="apc"><div class="eyebrow">Free, with a credit</div><p style="color:#c9d3e3;line-height:1.6">The public top 10, updated every Monday by 7am UK time. Please credit “Terrayne Momentum Index” with a link to terrayne.co.</p><div class="pd-code">{code}</div></div>'
    body += '''<div class="apc"><div class="eyebrow">Under licence</div><ul class="pd-list"><li>All tracked neighbourhoods and every map square, with exact scores and history</li><li>The weekly planning feed, with “why it matters” notes</li><li>Class MA approval rates and decision times by borough</li><li>Timeline, Grades and Signals as they launch</li></ul><ul class="pd-list dim"><li>Being built: API keys, usage limits and a documented REST API</li></ul></div></div></section>'''
    body += more(e, "api")
    out["/products/api/"] = page("Terrayne Index & API: London Momentum Index data for your systems | Terrayne",
                                 "The public top 10 of the Momentum Index as free open JSON every Monday, and full Terrayne data under licence.",
                                 "/products/api/", CSS + body)

    # ---------------- Solutions ----------------
    def sol(id_, eyebrow, h, p, prods):
        links = "".join(f'<a href="/products/{s}/">{e(n.replace("Terrayne ", ""))}</a>' for s, n, *_ in PRODUCTS if s in prods)
        return f'<div class="sol" id="{id_}"><div><div class="eyebrow">{eyebrow}</div><h2>{h}</h2></div><div><p style="color:#c9d3e3;line-height:1.65;margin:8px 0 0">{p}</p><div class="chips">{links}</div></div></div>'
    body = '''<section class="pd-h"><div class="wrap"><div class="crumb"><a href="/">Terrayne</a> › Solutions</div><div class="eyebrow">Solutions</div>
<h1>One engine, built around your decision.</h1><p class="ap-lead">Every Terrayne product runs on the same official London data. Pick what you’re deciding.</p></div></section><section class="ap-s" style="padding-top:0"><div class="wrap">'''
    body += sol("lenders", "Development lenders", "Price and monitor timeline risk.",
                "How long will this scheme really take, and what will delay cost? Timeline and Grades are being built for credit papers, with a free benchmark of your book against the London market. Monitor already watches sites and alerts you the same day.", ["timeline", "grades", "monitor"])
    body += sol("developers", "Developers & planning consultants", "Find sites, judge the odds, plan the programme.",
                "See what’s planned around any site, how the borough decides office-to-home (Class MA) and larger schemes, and, soon, a timeline grade you can share with lenders. <a href=\"/developers/\" style=\"color:var(--accent)\">How developers use Terrayne →</a>", ["property", "live", "timeline", "grades"])
    body += sol("funds", "Funds & investors", "Read the London pipeline early.",
                "Momentum and price headroom show where London is changing. Signals will track the planning pipeline behind listed developers, and the full data is available under licence.", ["property", "signals", "api"])
    body += sol("agents", "Estate & letting agents", "Know your patch better than anyone.",
                "Back up valuations and listings with what’s planned within walking distance, and hear about new schemes in your Monday Brief before your clients do.", ["property", "monitor"])
    body += sol("retail", "Retail, leisure & services", "Open where customers are about to arrive.",
                "Count the homes and workspace planned within walking distance of any site, years before people move in, and watch your shortlist.", ["property", "monitor"])
    body += '</div></section>' + more(e, None)
    out["/solutions/"] = page("Solutions: Terrayne for lenders, developers, investors and agents | Terrayne",
                              "Terrayne for development lenders, developers and planning consultants, funds, agents and retailers: one engine on official London data.",
                              "/solutions/", CSS + body)
    return out
