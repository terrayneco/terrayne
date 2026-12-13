"""Probe: how refusal reasons are recorded for refused schemes (for Planning Precedent)."""
import json, urllib.request, re, collections
API = "https://planningdata.london.gov.uk/api-guest/applications/_search"
HEAD = {"Content-Type": "application/json", "X-API-AllowRequest": "be2rmRnt&"}
def q(b):
    with urllib.request.urlopen(urllib.request.Request(API, json.dumps(b).encode(), HEAD), timeout=180) as r: return json.load(r)
P = "application_details.residential_details.total_no_proposed_residential_units"
for lab, flt in [("REFUSED", {"match": {"status": "refused"}}), ("DECISION REFUSED", {"match_phrase": {"decision": "refused"}})]:
    try:
        r = q({"size": 200, "_source": ["lpa_app_no", "lpa_name", "status", "decision", "decision_conditions", "decision_date"], "query": {"bool": {"filter": [
            {"range": {"decision_date": {"gte": "01/01/2021", "format": "dd/MM/yyyy"}}}, {"range": {P: {"gte": 10}}}, flt]}}})
    except Exception as e:
        print(lab, "ERR", e); continue
    hits = [h["_source"] for h in r["hits"]["hits"]]
    print("=====", lab, r["hits"]["total"], "with text:", sum(1 for s in hits if s.get("decision_conditions")))
    print("STATUS", collections.Counter(s.get("status") for s in hits).most_common(8), "DECISION", collections.Counter(s.get("decision") for s in hits).most_common(8))
    for s in [x for x in hits if x.get("decision_conditions")][:4]:
        print("--", s["lpa_name"], s["lpa_app_no"], str(s.get("decision_conditions"))[:1500].replace("\n", " "))
r = q({"size": 0, "query": {"bool": {"filter": [{"range": {"decision_date": {"gte": "01/01/2021", "format": "dd/MM/yyyy"}}}, {"range": {P: {"gte": 10}}}]}},
       "aggs": {"d": {"terms": {"field": "decision.raw", "size": 20}}, "s": {"terms": {"field": "status.raw", "size": 20}}}})
print("AGGS", json.dumps(r.get("aggregations"))[:1500])
