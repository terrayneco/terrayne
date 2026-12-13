"""Probe the GLA Planning London Datahub for the fields Stalled Sites / Early Warning need: permission dates, lapse,
commencement, conditions, owners, affordable housing, unit tenure. Prints field names, fill counts and short examples."""
import json, urllib.request, collections
API = "https://planningdata.london.gov.uk/api-guest/applications/_search"
HEAD = {"Content-Type": "application/json", "X-API-AllowRequest": "be2rmRnt&"}
def q(b):
    with urllib.request.urlopen(urllib.request.Request(API, json.dumps(b).encode(), HEAD), timeout=180) as r: return json.load(r)
def flat(d, p=""):
    o = {}
    for k, v in (d or {}).items():
        if isinstance(v, dict): o.update(flat(v, p + k + "."))
        elif isinstance(v, list) and v and isinstance(v[0], dict): o.update(flat(v[0], p + k + "[0]."))
        else: o[p + k] = v
    return o
P = "application_details.residential_details.total_no_proposed_residential_units"
for label, body in [("approved 2022-23, 10+ homes", {"size": 400, "query": {"bool": {"filter": [
        {"range": {"decision_date": {"gte": "01/01/2022", "lte": "31/12/2023", "format": "dd/MM/yyyy"}}}, {"range": {P: {"gte": 10}}}]}}}),
    ("status lapsed", {"size": 200, "query": {"bool": {"filter": [{"match": {"status": "lapsed"}}, {"range": {P: {"gte": 10}}}]}}})]:
    r = q(body); hits = r["hits"]["hits"]
    print("=====", label, len(hits), "total", r["hits"].get("total"))
    keys = collections.Counter(); ex = {}
    for h in hits:
        for k, v in flat(h["_source"]).items():
            if v not in (None, "", [], {}):
                keys[k] += 1; ex.setdefault(k, set()).add(str(v)[:50])
    for k, n in sorted(keys.items()):
        print(n, k, list(ex[k])[:4])
    st = collections.Counter(h["_source"].get("status") for h in hits); print("STATUS", st.most_common(20))
