"""Probe the GLA Planning London Datahub for Odds features: how often each candidate field is filled for approved,
refused and pending applications of 10+ homes. A field filled far more often for one outcome would leak the answer.
Run by .github/workflows/live.yml with mode=probe. Prints only; writes nothing."""
import json, urllib.request, collections, datetime as dt
API = "https://planningdata.london.gov.uk/api-guest/applications/_search"
HEAD = {"Content-Type": "application/json", "X-API-AllowRequest": "be2rmRnt&"}
P = "application_details.residential_details.total_no_proposed_residential_units"
def q(b):
    with urllib.request.urlopen(urllib.request.Request(API, json.dumps(b).encode(), HEAD), timeout=180) as r: return json.load(r)
def get(s, path):
    cur = s
    for k in path.split("."):
        if isinstance(cur, list): cur = cur[0] if cur else None
        cur = cur.get(k) if isinstance(cur, dict) else None
    return cur
def num(v):
    try: return float(v)
    except (TypeError, ValueError): return 0.0
C = {
 "affordable %>0": lambda s: num(get(s, "application_details.residential_details.affordable_percentage")) > 0,
 "density>0": lambda s: num(get(s, "application_details.residential_details.dwelling_density")) > 0,
 "site area>0": lambda s: num(get(s, "application_details.site_area")) > 0,
 "storeys>0": lambda s: num(get(s, "application_details.building_details.no_storeys")) > 0,
 "ownership": lambda s: bool(get(s, "application_details.ownership_status")),
 "occupation": lambda s: bool(get(s, "application_details.occupation_status")),
 "cost band": lambda s: bool(get(s, "application_details.projected_cost_of_works")),
 "garden lost": lambda s: str(get(s, "application_details.garden_land_lost")) == "True",
 "green belt loss>0": lambda s: num(get(s, "application_details.open_and_protected_space_details.open_space_green_belt_area_loss")) > 0,
 "existing homes>0": lambda s: num(get(s, "application_details.residential_details.total_no_existing_residential_units")) > 0,
 "supersedes": lambda s: bool(get(s, "application_details.superseding_details.lpa_app_no")),
 "development_type": lambda s: bool(s.get("development_type")),
 "decision_process": lambda s: bool(s.get("decision_process")),
 "uprn": lambda s: bool(s.get("uprn")),
 "nonresi gained>0": lambda s: num(get(s, "application_details.non_residential_details.total_gia_gained")) > 0,
 "updated_by portal": lambda s: "Portal" in str(s.get("last_updated_by")),
}
def fetch(extra):
    return [h["_source"] for h in q({"size": 1500, "query": {"bool": {"filter": [{"range": {P: {"gte": 10}}}] + extra}}})["hits"]["hits"]]
since = {"range": {"decision_date": {"gte": "01/01/2022", "format": "dd/MM/yyyy"}}}
groups = {"approved": fetch([since, {"terms": {"decision.raw": ["Approved"]}}]),
          "refused": fetch([since, {"terms": {"decision.raw": ["Refused"]}}]),
          "pending": [s for s in fetch([{"range": {"valid_date": {"gte": (dt.date.today() - dt.timedelta(days=900)).strftime("%d/%m/%Y"), "format": "dd/MM/yyyy"}}}]) if not s.get("decision_date")]}
print("sizes", {k: len(v) for k, v in groups.items()})
for name, f in C.items():
    print(f"{name:20s}", "  ".join(f"{g}:{sum(1 for s in v if f(s))/max(1,len(v)):5.0%}" for g, v in groups.items()))
vals = collections.defaultdict(collections.Counter)
for g, v in groups.items():
    for s in v:
        vals[("dp", g)][s.get("decision_process") or "-"] += 1
        vals[("own", g)][str(get(s, "application_details.ownership_status") or "-")] += 1
for k, c in vals.items(): print(k, c.most_common(5))
