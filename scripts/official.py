"""Official planning statistics for every London planning authority -> data/official.json (public, all aggregates).

Sources (MHCLG / GOV.UK, Open Government Licence), found fresh each run from their GOV.UK pages:
  PS2 open data  - decisions, granted, refused and share decided in time, for major dwellings and all majors, by quarter
  PS1 open data  - applications received, decided and on hand (backlog), by quarter
  Table P152     - quality of major decisions: share overturned at appeal (24 months)
  Housing Delivery Test (latest measurement) - homes delivered vs required, and the policy consequence
  EPC register, table NB1 - new homes certified (energy certificates lodged for new dwellings), by borough and quarter
  Live Table 122 - net additional dwellings by borough and financial year (the official housing supply count)
  Building Safety Regulator gateway 2 data (latest published figures, entered from the BSR's own release; see GATEWAY2)
Run in GitHub Actions (gov.uk is not reachable from every network). Needs pandas + odfpy.
"""
import io, json, re, sys, datetime as dt, pathlib, urllib.request
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
UA = {"User-Agent": "Mozilla/5.0 (Terrayne data; hello@terrayne.co)"}
PAGES = {
    "ps": "https://www.gov.uk/government/statistical-data-sets/live-tables-on-planning-application-statistics",
    "hdt": "https://www.gov.uk/government/collections/housing-delivery-test",
    "epc": "https://www.gov.uk/government/statistical-data-sets/live-tables-on-energy-performance-of-buildings-certificates",
    "supply": "https://www.gov.uk/government/statistical-data-sets/live-tables-on-net-supply-of-housing",
}
# Latest Building Safety Regulator figures for NEW higher-risk buildings (gateway 2). Update from each BSR release.
GATEWAY2 = {"median_weeks": 20, "london_median_weeks": 20, "decisions": 42, "approval_rate": 0.95, "london_approval_rate": 0.97, "as_of": "2026-11-01",
            "worst_weeks": 35, "worst_note": "the Regulator's median for complex new-build cases",
            "source": "https://www.gov.uk/government/publications/building-safety-regulator-building-control-approval-application-data-august-to-october-2026"}


def get(u, binary=True):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=180) as r:
        b = r.read()
    return b if binary else b.decode("utf-8", "replace")


def find(page, pattern):
    html = get(page, False)
    m = re.findall(r'https://assets\.publishing\.service\.gov\.uk/[^"\s<>]+', html)
    hits = [u for u in m if re.search(pattern, u, re.I)]
    return hits[0] if hits else None


def latest_hdt():
    html = get(PAGES["hdt"], False)
    years = sorted({int(y) for y in re.findall(r"housing-delivery-test-(\d{4})-measurement", html)})
    for y in reversed(years):
        u = find(f"https://www.gov.uk/government/publications/housing-delivery-test-{y}-measurement", r"\.(ods|xlsx)$")
        if u:
            return y, u
    return None, None


def name(n):
    n = re.sub(r"\d+$", "", str(n).strip()).strip()
    n = re.sub(r"\s+and\s+", " & ", n)
    n = re.sub(r" upon Thames$", "", n)
    n = {"City of Westminster": "Westminster", "Kingston-upon-Thames": "Kingston", "Richmond-upon-Thames": "Richmond",
         "London Legacy Development Corporation": "LLDC", "Old Oak and Park Royal Development Corporation": "OPDC",
         "Old Oak & Park Royal Development Corporation": "OPDC"}.get(n, n)
    return n


def num(x):
    try:
        v = float(str(x).replace(",", ""))
        return v
    except ValueError:
        return None


def read_open_csv(u):
    raw = pd.read_csv(io.BytesIO(get(u)), encoding="latin-1", low_memory=False, header=None)
    hdr = next(i for i in range(10) if str(raw.iat[i, 0]).strip() == "Region")
    df = raw.iloc[hdr + 1:].copy()
    df.columns = [str(c).strip() for c in raw.iloc[hdr]]
    return df


def ps2_quarterly():
    """{borough: {"YYYY Qn": (major dwelling decisions, granted)}} for London, every quarter published (used by live.py)."""
    df = read_open_csv(find(PAGES["ps"], r"PS2_data.*\.csv$"))
    df = df[df["Region"].astype(str).str.strip() == "London"]
    dc = next(c for c in df.columns if c.startswith("Total decisions") and "major dwellings (all)" in c)
    gc = next(c for c in df.columns if c.startswith("Total granted") and "major dwellings (all)" in c)
    out = {}
    for _, r in df.iterrows():
        n = name(r["LPANM"])
        if "excluding the Development Corporation" in n:
            continue
        out.setdefault(n, {})[str(r["Quarter"]).strip()] = (num(r[dc]) or 0, num(r[gc]) or 0)
    return out


CODES = {}


def main():
    out = {"generated": dt.date.today().isoformat(), "sources": {}, "boroughs": {}, "gateway2": GATEWAY2, "errors": []}
    B = out["boroughs"]
    # ---- PS2: decisions, approvals and decision times ----
    try:
        u = find(PAGES["ps"], r"PS2_data.*\.csv$")
        out["sources"]["ps2"] = u
        df = read_open_csv(u)
        df = df[df["Region"].astype(str).str.strip() == "London"]
        qs = sorted(df["Quarter"].dropna().unique())[-8:]   # last 8 quarters (2 years)
        out["ps2_period"] = f"{qs[0]} to {qs[-1]}"
        cols = {c: c for c in df.columns}
        def col(prefix, kind):
            return next((c for c in df.columns if c.startswith(prefix) and kind in c), None)
        md = {"dec": col("Total decisions", "major dwellings (all)"), "gr": col("Total granted", "major dwellings (all)"), "rf": col("Total refused", "major dwellings (all)"),
              "b8": col("Total decided within 8 weeks", "major dwellings"), "b13": col("Total decided within 8 to 13 weeks", "major dwellings"),
              "b16": col("Total decided within 13 to 16 weeks", "major dwellings"), "b26": col("Total decided within 16 to 26 weeks", "major dwellings"),
              "b52": col("Total decided within 26 to 52 weeks", "major dwellings"), "b99": col("Total decided beyond 52 weeks", "major dwellings")}
        mj = {"dec": col("Total decisions", "major total (all)"), "gr": col("Total granted", "major total (all)"), "rf": col("Total refused", "major total (all)"),
              "td": col("Total decisions", "major total (excluding PAs)"), "ti": col("Total decisions in time", "major total (excluding PAs)"),
              "pd": col("Total decisions", "major total (PAs only)"), "pi": col("Total decisions in time", "major total (PAs only)")}
        for _, r in df.drop_duplicates("LPANM").iterrows():
            if str(r["LPACD"]).startswith("E09"):
                CODES[str(r["LPACD"]).strip()] = name(r["LPANM"])
        sub = df[df["Quarter"].isin(qs)]
        for lpa, g in sub.groupby("LPANM"):
            s = lambda c: sum(v for v in (num(x) for x in g[c]) if v is not None) if c else 0
            d = {k: s(c) for k, c in md.items()}
            m = {k: s(c) for k, c in mj.items()}
            rec = B.setdefault(name(lpa), {})
            if not (d["dec"] or m["dec"]):
                continue
            rec["major_dwellings_2y"] = {"decided": int(d["dec"]), "granted": int(d["gr"]), "refused": int(d["rf"]),
                                         "approval": round(d["gr"] / d["dec"], 3) if d["dec"] >= 5 else None}
            alld, alli = m["td"] + m["pd"], m["ti"] + m["pi"]
            rec["all_majors_2y"] = {"decided": int(m["dec"]), "granted": int(m["gr"]), "refused": int(m["rf"]),
                                    "approval": round(m["gr"] / m["dec"], 3) if m["dec"] >= 5 else None,
                                    "in_time": round(alli / alld, 3) if alld >= 5 else None}
    except Exception as e:  # noqa: BLE001
        out["errors"].append(f"PS2: {type(e).__name__}: {e}")
    # ---- PS1: backlog and volumes ----
    try:
        u = find(PAGES["ps"], r"PS1_data.*\.csv$")
        out["sources"]["ps1"] = u
        df = read_open_csv(u)
        df = df[df["Region"].astype(str).str.strip() == "London"]
        q = sorted(df["Quarter"].dropna().unique())
        last4 = q[-4:]
        for lpa, g in df.groupby("LPANM"):
            g4 = g[g["Quarter"].isin(last4)]
            gl = g[g["Quarter"] == q[-1]]
            if name(lpa) not in B:
                continue
            rec = B[name(lpa)]
            rec["applications_1y"] = {"received": int(sum(num(x) or 0 for x in g4["Applications received"])),
                                      "decided": int(sum(num(x) or 0 for x in g4["Applications decided"])),
                                      "on_hand_latest": (int(num(gl["Applications at end of the quarter"].iloc[0])) if len(gl) and num(gl["Applications at end of the quarter"].iloc[0]) else None),
                                      "quarter": str(q[-1])}
    except Exception as e:  # noqa: BLE001
        out["errors"].append(f"PS1: {type(e).__name__}: {e}")
    # ---- P152: major decisions overturned at appeal ----
    try:
        u = find(PAGES["ps"], r"Table_P152.*\.(ods|xlsx)$")
        out["sources"]["p152"] = u
        x = pd.read_excel(io.BytesIO(get(u)), engine="odf" if u.endswith(".ods") else None, sheet_name=None, header=None)
        sh = next(v for k, v in x.items() if k.lower().startswith("p152a"))
        for _, r in sh.iterrows():
            code = str(r[1])
            if not code.startswith(("E09", "E60", "E51")):
                continue
            vals = [num(v) for v in r.tolist()[2:]]
            vals = [v for v in vals if v is not None]
            if len(vals) >= 3:
                if name(r[0]) in B: B[name(r[0])]["appeals_overturned_2y"] = {"pct": round(vals[-1], 1), "note": "share of major decisions overturned at appeal, with penalty for missing data (MHCLG Table P152)"}
    except Exception as e:  # noqa: BLE001
        out["errors"].append(f"P152: {type(e).__name__}: {e}")
    # ---- Housing Delivery Test ----
    try:
        y, u = latest_hdt()
        out["sources"]["hdt"] = u
        x = pd.read_excel(io.BytesIO(get(u)), engine="odf" if u.endswith(".ods") else None, sheet_name=0, header=None)
        for _, r in x.iterrows():
            code = str(r[0])
            if not code.startswith(("E09", "E60", "E51")):
                continue
            meas = num(r[10])
            if name(r[1]) not in B:
                continue
            B[name(r[1])]["hdt"] = {"year": y, "required": round(num(r[5]) or 0), "delivered": round(num(r[9]) or 0),
                                                   "measurement": round(meas, 2) if meas is not None else None,
                                                   "consequence": (str(r[11]).strip() if str(r[11]) != "nan" else "None")}
    except Exception as e:  # noqa: BLE001
        out["errors"].append(f"HDT: {type(e).__name__}: {e}")
    # ---- EPC: new homes certified, by quarter (freshest official count of finished new homes) ----
    try:
        u = find(PAGES["epc"], r"NB1.*New_Domestic.*\.ods$")
        out["sources"]["epc_nb1"] = u
        x = pd.read_excel(io.BytesIO(get(u)), engine="odf", sheet_name="NB1_by_LA", header=None)
        series = {}
        for _, r in x.iloc[4:].iterrows():
            code = str(r[0]).strip()
            if code not in CODES:
                continue
            qtr, n = str(r[2]).strip(), num(r[3])
            if not re.match(r"^\d{4}/[1-4]$", qtr) or n is None:
                continue
            series.setdefault(CODES[code], {})[qtr.replace("/", " Q")] = int(n)
        qs = sorted({q for v in series.values() for q in v})
        last = qs[-20:]
        lon = [sum(v.get(q, 0) for v in series.values()) for q in last]
        out["epc_new_homes"] = {"quarters": last, "london": lon, "latest": qs[-1],
                                "note": "Energy certificates lodged for new dwellings (new builds, conversions and changes of use). A certificate is needed before a new home is occupied, so this is the most up-to-date official count of homes being finished."}
        hq = [q for q in qs if q >= "2012 Q1"]  # full history, used to test Supply Outlook's borough figures
        out["epc_history"] = {"quarters": hq, "boroughs": {b: [v.get(q, 0) for q in hq] for b, v in series.items()}}
        for b, v in series.items():
            if b not in B:
                continue
            a4, p4 = sum(v.get(q, 0) for q in qs[-4:]), sum(v.get(q, 0) for q in qs[-8:-4])
            B[b]["epc_new_homes"] = {"series": [v.get(q, 0) for q in last], "last_4q": a4, "prev_4q": p4,
                                     "change": round(a4 / p4 - 1, 3) if p4 >= 50 else None}
    except Exception as e:  # noqa: BLE001
        out["errors"].append(f"EPC NB1: {type(e).__name__}: {e}")
    # ---- Live Table 122: net additional dwellings by financial year ----
    try:
        u = find(PAGES["supply"], r"Live_Table_122\.ods$")
        out["sources"]["lt122"] = u
        x = pd.read_excel(io.BytesIO(get(u)), engine="odf", sheet_name="LT_122", header=None)
        hdr = next(i for i in range(10) if "Authority data" in [str(v).strip() for v in x.iloc[i].tolist()])
        years = [re.sub(r"\s*\[.*", "", str(v)).strip() for v in x.iloc[hdr].tolist()[5:]]
        keep = years[-10:]
        tot = [0.0] * len(keep)
        for _, r in x.iloc[hdr + 1:].iterrows():
            code = str(r[3]).strip()
            if code not in CODES or CODES[code] not in B:
                continue
            vals = [num(v) for v in r.tolist()[5:]][-10:]
            B[CODES[code]]["net_additions"] = [None if v is None else round(v) for v in vals]
            tot = [t + (v or 0) for t, v in zip(tot, vals)]
        out["net_additions"] = {"years": keep, "london": [round(t) for t in tot],
                                "note": "Net additional dwellings (MHCLG Live Table 122): new builds plus conversions and changes of use, minus demolitions. The latest year is provisional."}
    except Exception as e:  # noqa: BLE001
        out["errors"].append(f"LT122: {type(e).__name__}: {e}")
    # London totals
    tot = lambda k, f: sum((v.get(k) or {}).get(f) or 0 for v in B.values())
    for k in [k for k in B if "excluding the Development Corporation" in k]:
        B.pop(k)
    dec, gr = tot("major_dwellings_2y", "decided"), tot("major_dwellings_2y", "granted")
    ad, ag = tot("all_majors_2y", "decided"), tot("all_majors_2y", "granted")
    ovs = sorted(v["appeals_overturned_2y"]["pct"] for v in B.values() if v.get("appeals_overturned_2y"))
    out["london"] = {"major_dwellings_2y": {"decided": dec, "granted": gr, "approval": round(gr / dec, 3) if dec else None},
                     "all_majors_2y": {"decided": ad, "granted": ag, "approval": round(ag / ad, 3) if ad else None},
                     "appeals_overturned_median": ovs[len(ovs) // 2] if ovs else None,
                     "hdt_presumption": sorted(k for k, v in B.items() if (v.get("hdt") or {}).get("consequence", "").lower().startswith("presumption"))}
    (ROOT / "data" / "official.json").write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False))
    print(json.dumps({"boroughs": len(B), "london": out["london"], "errors": out["errors"], "sample": B.get("Croydon")}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
