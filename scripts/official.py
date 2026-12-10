"""Official planning statistics for every London planning authority -> data/official.json (public, all aggregates).

Sources (MHCLG / GOV.UK, Open Government Licence), found fresh each run from their GOV.UK pages:
  PS2 open data  - decisions, granted, refused and decision-time bands for MAJOR DWELLINGS and all majors, by quarter
  PS1 open data  - applications received, decided and on hand (backlog), by quarter
  Table P152     - quality of major decisions: share overturned at appeal (24 months)
  Housing Delivery Test (latest measurement) - homes delivered vs required, and the policy consequence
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
}
# Latest Building Safety Regulator figures for NEW higher-risk buildings (gateway 2). Update from each BSR release.
GATEWAY2 = {"median_weeks": 22, "decisions": 50, "approval_rate": 0.92, "as_of": "2026-08-31",
            "worst_weeks": 51.5, "worst_note": "the BSR's reported median in July 2025, before its backlog cleared",
            "source": "https://www.gov.uk/government/publications/building-safety-regulator-building-control-approval-application-data-june-to-august-2026"}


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
    n = str(n).strip()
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
        mj = {"dec": col("Total decisions", "major total (all)"), "gr": col("Total granted", "major total (all)"), "rf": col("Total refused", "major total (all)")}
        sub = df[df["Quarter"].isin(qs)]
        for lpa, g in sub.groupby("LPANM"):
            s = lambda c: sum(v for v in (num(x) for x in g[c]) if v is not None) if c else 0
            d = {k: s(c) for k, c in md.items()}
            m = {k: s(c) for k, c in mj.items()}
            bands = [d["b8"], d["b13"], d["b16"], d["b26"], d["b52"], d["b99"]]
            timed = sum(bands)
            rec = B.setdefault(name(lpa), {})
            rec["major_dwellings_2y"] = {"decided": int(d["dec"]), "granted": int(d["gr"]), "refused": int(d["rf"]),
                                         "approval": round(d["gr"] / d["dec"], 3) if d["dec"] >= 5 else None,
                                         "time_bands_weeks": {"<8": int(d["b8"]), "8-13": int(d["b13"]), "13-16": int(d["b16"]), "16-26": int(d["b26"]), "26-52": int(d["b52"]), ">52": int(d["b99"])},
                                         "over_26_weeks": round((d["b52"] + d["b99"]) / timed, 3) if timed >= 5 else None,
                                         "over_52_weeks": round(d["b99"] / timed, 3) if timed >= 5 else None}
            rec["all_majors_2y"] = {"decided": int(m["dec"]), "granted": int(m["gr"]), "refused": int(m["rf"]),
                                    "approval": round(m["gr"] / m["dec"], 3) if m["dec"] >= 5 else None}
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
            rec = B.setdefault(name(lpa), {})
            rec["applications_1y"] = {"received": int(sum(num(x) or 0 for x in g4["Applications received"])),
                                      "decided": int(sum(num(x) or 0 for x in g4["Applications decided"])),
                                      "on_hand_latest": int(num(gl["Applications at end of the quarter"].iloc[0]) or 0) if len(gl) else None,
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
                B.setdefault(name(r[0]), {})["appeals_overturned_2y"] = {"pct": round(vals[-1], 1), "note": "share of major decisions overturned at appeal, with penalty for missing data (MHCLG Table P152)"}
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
            B.setdefault(name(r[1]), {})["hdt"] = {"year": y, "required": round(num(r[5]) or 0), "delivered": round(num(r[9]) or 0),
                                                   "measurement": round(meas, 2) if meas is not None else None,
                                                   "consequence": (str(r[11]).strip() if str(r[11]) != "nan" else "None")}
    except Exception as e:  # noqa: BLE001
        out["errors"].append(f"HDT: {type(e).__name__}: {e}")
    # London totals
    tot = lambda k, f: sum((v.get(k) or {}).get(f) or 0 for v in B.values())
    dec, gr = tot("major_dwellings_2y", "decided"), tot("major_dwellings_2y", "granted")
    bands = {b: sum(((v.get("major_dwellings_2y") or {}).get("time_bands_weeks") or {}).get(b, 0) for v in B.values()) for b in ["<8", "8-13", "13-16", "16-26", "26-52", ">52"]}
    tb = sum(bands.values())
    out["london"] = {"major_dwellings_2y": {"decided": dec, "granted": gr, "approval": round(gr / dec, 3) if dec else None, "time_bands_weeks": bands,
                                            "over_26_weeks": round((bands["26-52"] + bands[">52"]) / tb, 3) if tb else None,
                                            "over_52_weeks": round(bands[">52"] / tb, 3) if tb else None},
                     "hdt_presumption": sorted(k for k, v in B.items() if (v.get("hdt") or {}).get("consequence", "").lower().startswith("presumption"))}
    (ROOT / "data" / "official.json").write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False))
    print(json.dumps({"boroughs": len(B), "london": out["london"], "errors": out["errors"], "sample": B.get("Croydon")}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
