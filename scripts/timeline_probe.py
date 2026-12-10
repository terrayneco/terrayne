"""Probe the GLA Planning London Datahub: which fields name the applicant / developer (for Signals)."""
import json, urllib.request, collections
API = "https://planningdata.london.gov.uk/api-guest/applications/_search"
HEAD = {"Content-Type": "application/json", "X-API-AllowRequest": "be2rmRnt&"}
def q(b):
    with urllib.request.urlopen(urllib.request.Request(API, json.dumps(b).encode(), HEAD), timeout=120) as r: return json.load(r)
def flat(d, p=""):
    o = {}
    for k, v in (d or {}).items():
        if isinstance(v, dict): o.update(flat(v, p + k + "."))
        elif isinstance(v, list) and v and isinstance(v[0], dict): o.update(flat(v[0], p + k + "[0]."))
        else: o[p + k] = v
    return o
r = q({"size": 200, "query": {"range": {"application_details.residential_details.total_no_proposed_residential_units": {"gte": 50}}}})
keys = collections.Counter(); ex = {}
for h in r["hits"]["hits"]:
    for k, v in flat(h["_source"]).items():
        if v not in (None, "", [], {}) and any(w in k.lower() for w in ("applicant", "agent", "developer", "company", "owner", "organisation", "name")):
            keys[k] += 1; ex.setdefault(k, []).append(str(v)[:60])
for k, n in keys.most_common(40): print(n, k, ex[k][:5])
