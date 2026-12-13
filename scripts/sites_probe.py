"""Probe the GLA Planning London Datahub for the fields Stalled Sites / Early Warning / Exit need."""
import json, urllib.request, collections, re
API = "https://planningdata.london.gov.uk/api-guest/applications/_search"
HEAD = {"Content-Type": "application/json", "X-API-AllowRequest": "be2rmRnt&"}
def q(b):
    with urllib.request.urlopen(urllib.request.Request(API, json.dumps(b).encode(), HEAD), timeout=180) as r: return json.load(r)
P = "application_details.residential_details.total_no_proposed_residential_units"
r = q({"size": 300, "_source": ["status", "lapsed_date", "decision_date", "application_type_full", "decision_conditions", "postcode",
        "application_details.residential_details.residential_units", "application_details.commencement_notice_received",
        "application_details.phasing_details", "application_details.superseding_details", "reference_no_of_permission_being_relied_on"],
       "query": {"bool": {"filter": [{"range": {"decision_date": {"gte": "01/01/2021", "lte": "31/12/2023", "format": "dd/MM/yyyy"}}}, {"range": {P: {"gte": 50}}}]}}})
hits = [h["_source"] for h in r["hits"]["hits"]]
uk = collections.Counter(); ten = collections.Counter(); prov = collections.Counter()
for s in hits:
    for u in ((s.get("application_details") or {}).get("residential_details") or {}).get("residential_units") or []:
        for k, v in u.items():
            if v not in (None, "", [], {}): uk[k] += 1
        ten[u.get("tenure")] += 1; prov[u.get("provider")] += 1
print("UNIT KEYS", uk.most_common(40)); print("TENURE", ten.most_common(20)); print("PROVIDER", prov.most_common(12))
for s in hits[:2]:
    us = ((s.get("application_details") or {}).get("residential_details") or {}).get("residential_units") or []
    print("UNITS SAMPLE", json.dumps(us[:3])[:900])
    print("PHASING", json.dumps((s.get("application_details") or {}).get("phasing_details"))[:500])
# time-limit conditions
yrs = collections.Counter(); samp = []
for s in hits:
    c = s.get("decision_conditions") or ""
    c = c if isinstance(c, str) else json.dumps(c)
    m = re.search(r"(commence[^.]{0,160}?(?:within|before the expiration of|expiry of)[^.]{0,40}?(\w+)\s*\(?\d*\)?\s*years)", c, re.I)
    if m: yrs[m.group(2).lower()] += 1; samp.append(m.group(1)[:160])
    if s.get("lapsed_date") and s.get("decision_date"):
        pass
print("TIME LIMIT YEARS", yrs.most_common(10)); print("\n".join(samp[:6]))
gap = collections.Counter()
import datetime as dt
def d(x):
    try: return dt.datetime.strptime(x[:10], "%d/%m/%Y").date()
    except Exception: return None
for s in hits:
    a, b = d(s.get("decision_date") or ""), d(s.get("lapsed_date") or "")
    if a and b: gap[round((b - a).days / 365.25, 1)] += 1
print("LAPSED-DECISION YEARS", sorted(gap.items())[:40])
print("STATUS", collections.Counter(s.get("status") for s in hits).most_common())
print("COMMENCEMENT NOTICE", collections.Counter(str((s.get("application_details") or {}).get("commencement_notice_received")) for s in hits).most_common())
print("TYPES", collections.Counter(s.get("application_type_full") for s in hits).most_common(12))
