"""Probe: how decision conditions and condition-discharge applications are recorded (for Readiness)."""
import json, urllib.request, re, collections
API = "https://planningdata.london.gov.uk/api-guest/applications/_search"
HEAD = {"Content-Type": "application/json", "X-API-AllowRequest": "be2rmRnt&"}
def q(b):
    with urllib.request.urlopen(urllib.request.Request(API, json.dumps(b).encode(), HEAD), timeout=180) as r: return json.load(r)
P = "application_details.residential_details.total_no_proposed_residential_units"
r = q({"size": 60, "_source": ["lpa_app_no", "lpa_name", "decision_conditions", "status"], "query": {"bool": {"filter": [
    {"range": {"decision_date": {"gte": "01/01/2023", "lte": "31/12/2024", "format": "dd/MM/yyyy"}}}, {"range": {P: {"gte": 30}}}, {"exists": {"field": "decision_conditions"}}]}}})
hits = [h["_source"] for h in r["hits"]["hits"]]
print("WITH CONDITIONS", len(hits), r["hits"]["total"])
for s in hits[:3]:
    c = s.get("decision_conditions"); print("=== ", s["lpa_name"], s["lpa_app_no"], type(c).__name__, len(str(c))); print(str(c)[:2500])
lens = collections.Counter(); pre = collections.Counter()
for s in hits:
    c = s.get("decision_conditions"); t = c if isinstance(c, str) else json.dumps(c)
    n = len(re.findall(r"condition\s*:?\s*\d+", t, re.I)); lens[min(n, 60) // 5 * 5] += 1
    pre[bool(re.search(r"prior to (the )?commencement|before (any )?(development|works) (commence|begin)|no development shall (take place|commence)", t, re.I))] += 1
print("COND COUNT BUCKETS", sorted(lens.items())); print("HAS PRE-COMMENCEMENT", pre)
r = q({"size": 30, "_source": ["lpa_app_no", "lpa_name", "description", "application_type_full", "status", "valid_date"], "query": {"bool": {"filter": [
    {"term": {"application_type_full.raw": "Approval of details reserved by a condition (discharge)"}}, {"range": {"valid_date": {"gte": "01/06/2026", "format": "dd/MM/yyyy"}}}]}}})
print("DISCHARGE TOTAL", r["hits"]["total"])
for h in r["hits"]["hits"][:20]:
    s = h["_source"]; print("D:", s["lpa_name"], "|", (s.get("description") or "")[:220].replace("\n", " "))
