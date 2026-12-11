"""Probe the GLA Planning London Datahub for fields that could help the Odds model (fill rate + examples).
Run by .github/workflows/live.yml with mode=probe. Prints only; writes nothing."""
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
r = q({"size": 500, "query": {"bool": {"filter": [{"range": {"application_details.residential_details.total_no_proposed_residential_units": {"gte": 10}}},
      {"range": {"decision_date": {"gte": "01/01/2023", "format": "dd/MM/yyyy"}}}]}}})
hits = r["hits"]["hits"]; n = len(hits)
keys = collections.Counter(); ex = collections.defaultdict(collections.Counter)
for h in hits:
    for k, v in flat(h["_source"]).items():
        if v not in (None, "", [], {}):
            keys[k] += 1; ex[k][str(v)[:50]] += 1
print("records", n)
for k, c in sorted(keys.items(), key=lambda t: -t[1]):
    print(f"{c/n:5.0%} {k} :: {[e for e, _ in ex[k].most_common(4)]}")
