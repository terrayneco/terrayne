"""Probe the GLA Planning London Datahub for the fields Timeline needs (start / completion dates).
Prints field names containing 'date', status counts, and a few sample records. Read-only, no secrets."""
import json, urllib.request, collections
API = "https://planningdata.london.gov.uk/api-guest/applications/_search"
HEAD = {"Content-Type": "application/json", "X-API-AllowRequest": "be2rmRnt&"}
def q(body):
    req = urllib.request.Request(API, data=json.dumps(body).encode(), headers=HEAD)
    with urllib.request.urlopen(req, timeout=120) as r: return json.load(r)
def flat(d, p=""):
    out = {}
    for k, v in (d or {}).items():
        kk = p + k
        if isinstance(v, dict): out.update(flat(v, kk + "."))
        elif isinstance(v, list) and v and isinstance(v[0], dict): out.update(flat(v[0], kk + "[0].") )
        else: out[kk] = v
    return out
st = q({"size": 0, "aggs": {"s": {"terms": {"field": "status.raw", "size": 60}}}})
print("STATUS (status.raw):", json.dumps(st.get("aggregations"), indent=0)[:3000])
if not st.get("aggregations"):
    st = q({"size": 0, "aggs": {"s": {"terms": {"field": "status", "size": 60}}}}); print("STATUS:", json.dumps(st.get("aggregations"))[:3000])
for status in ["Completed", "Started", "Commenced", "Approved"]:
    r = q({"size": 40, "query": {"bool": {"filter": [{"match": {"status": status}}, {"range": {"valid_date": {"gte": "01/01/2016", "format": "dd/MM/yyyy"}}}]}}})
    hits = r.get("hits", {}).get("hits", [])
    print(f"\n=== {status}: total {r.get('hits',{}).get('total')} sample {len(hits)}")
    keys = collections.Counter()
    for h in hits:
        for k, v in flat(h["_source"]).items():
            if v not in (None, "", [], {}): keys[k] += 1
    print("FIELDS (non-empty count of 40):", sorted(keys.items()))
    for h in hits[:2]:
        f = flat(h["_source"]); print("SAMPLE:", {k: v for k, v in f.items() if ("date" in k.lower() or k in ("status", "lpa_name", "lpa_app_no", "development_type", "application_type_full"))})
