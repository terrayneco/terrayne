"""Planning committee agendas and officer recommendations from London councils' public meeting papers.

Most London councils publish meeting papers through ModernGov, which has a public read-only web service
(mgWebService.asmx). For each council in HOSTS this script:
1. finds its planning committees (GetCommittees),
2. lists their meetings from three years ago to three months ahead (GetMeetings),
3. reads each agenda (GetMeeting) and keeps items that name a planning application reference,
4. links the item's officer report. Reports are not downloaded: council document servers refuse automated downloads,
so the officer recommendation is not read (MAX_PDFS = 0). Public data only (meeting papers councils publish).

Output: data/committee.json  {"generated", "councils": {name: host}, "items": {"<council>|<REF>": {...}}}
Used by live.py (officer recommendation and committee date, both known before the decision) and the /live/ page.
Run weekly by .github/workflows/committee.yml. Needs pypdf.
"""
import io, json, re, sys, time, datetime as dt, urllib.request, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "committee.json"
UA = {"User-Agent": "terrayne.co planning data bot (hello@terrayne.co)"}
MAX_PDFS = 0   # councils' document servers refuse automated downloads (403), so reports are linked, not read
PAUSE = 0.6
HOSTS = {
    "Hackney": "hackney.moderngov.co.uk", "Southwark": "moderngov.southwark.gov.uk", "Tower Hamlets": "democracy.towerhamlets.gov.uk",
    "Barnet": "barnet.moderngov.co.uk", "Brent": "democracy.brent.gov.uk", "Croydon": "democracy.croydon.gov.uk",
    "Ealing": "ealing.moderngov.co.uk", "Enfield": "governance.enfield.gov.uk", "Greenwich": "committees.royalgreenwich.gov.uk",
    "Harrow": "moderngov.harrow.gov.uk", "Hounslow": "democraticservices.hounslow.gov.uk", "Islington": "democracy.islington.gov.uk",
    "Kingston upon Thames": "moderngov.kingston.gov.uk", "Lewisham": "councilmeetings.lewisham.gov.uk", "Merton": "democracy.merton.gov.uk",
    "Redbridge": "moderngov.redbridge.gov.uk", "Sutton": "moderngov.sutton.gov.uk", "Waltham Forest": "democracy.walthamforest.gov.uk",
    "Wandsworth": "democracy.wandsworth.gov.uk", "Westminster": "committees.westminster.gov.uk", "Bexley": "democracy.bexley.gov.uk",
    "Hammersmith and Fulham": "democracy.lbhf.gov.uk", "City of London": "democracy.cityoflondon.gov.uk",
}
GOOD = re.compile(r"planning|development (control|management|committee)|applications", re.I)
BAD = re.compile(r"scrutiny|policy|forward|member|local plan|agenda planning|learning|advisory|briefing|pre[- ]?app|hedge|licens|forum|"
                 r"borough plan|economic|cabinet|transport|christmas|business planning|merantun|joint|health|children|school|"
                 r"education|regeneration board|archived|decommission|panel", re.I)
REF = re.compile(r"\b(\d{2,4}/\d{2,6}/[A-Z]{1,6}\d?|\d{4}/\d{3,6}/?[A-Z]{0,5}|[A-Z]{1,4}/\d{2,4}/\d{3,6}(?:/[A-Z]{1,5})?|"
                 r"\d{2}/[A-Z]{2}/\d{3,5}|P\d{4}\.\d{2,4}|\d{2}/\d{4,5}/[A-Z]{2,4}|\d{2}[A-Z]?/\d{4,5})\b")


def get(url, n=None, timeout=90):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read(n) if n else r.read()
        except Exception as e:  # noqa: BLE001
            if i == 2:
                raise
            time.sleep(2 * (i + 1))


def tag(t, name):
    return [re.sub(r"\s+", " ", x).strip() for x in re.findall(rf"<{name}>(.*?)</{name}>", t, re.S | re.I)]


def recommendation(pdf_bytes):
    from pypdf import PdfReader
    try:
        rd = PdfReader(io.BytesIO(pdf_bytes))
        text = " ".join((rd.pages[i].extract_text() or "") for i in range(min(5, len(rd.pages))))
    except Exception:  # noqa: BLE001
        return None, ""
    t = re.sub(r"\s+", " ", text)
    m = re.search(r"recommendation[s]?\s*[:\-–]?(.{0,420})", t, re.I)
    seg = (m.group(1) if m else t[:1500]).lower()
    refuse = re.search(r"\brefus(e|al)\b", seg)
    grant = re.search(r"\b(grant|approv|permi(t|ssion) (be )?granted|resolve to grant|subject to (a )?(s106|section 106|legal agreement|conditions))", seg)
    if grant and (not refuse or grant.start() < refuse.start()):
        return "grant", seg[:200]
    if refuse:
        return "refuse", seg[:200]
    return None, seg[:200]


def main():
    old = json.loads(OUT.read_text()) if OUT.exists() else {"items": {}}
    items = old.get("items", {})
    today = dt.date.today()
    found, todo = {}, []
    for council, host in HOSTS.items():
        try:
            t = get(f"https://{host}/mgWebService.asmx/GetCommittees?lCommitteeType=0").decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            print(f"{council}: committees failed {e}", file=sys.stderr)
            continue
        cs = [(i, n) for i, n in re.findall(r"<committeeid>(\d+)</committeeid>\s*<committeetitle>([^<]*)</committeetitle>", t, re.I)
              if GOOD.search(n) and not BAD.search(n)]
        print(f"{council}: {[n for _, n in cs]}", file=sys.stderr)
        for cid, cname in cs:
            for y0 in range(today.year - 3, today.year + 1):
                a, b = dt.date(y0, 1, 1), min(dt.date(y0, 12, 31), today + dt.timedelta(days=95))
                if a > b:
                    continue
                try:
                    mt = get(f"https://{host}/mgWebService.asmx/GetMeetings?lCommitteeId={cid}&sFromDate={a:%d/%m/%Y}&sToDate={b:%d/%m/%Y}").decode("utf-8", "replace")
                except Exception:  # noqa: BLE001
                    continue
                for mid, mdate in re.findall(r"<meetingid>(\d+)</meetingid>\s*<meetingdate>([^<]+)</meetingdate>", mt, re.I):
                    try:
                        md = dt.datetime.strptime(mdate.strip(), "%d/%m/%Y").date()
                    except ValueError:
                        continue
                    try:
                        m = get(f"https://{host}/mgWebService.asmx/GetMeeting?lMeetingId={mid}").decode("utf-8", "replace")
                    except Exception:  # noqa: BLE001
                        continue
                    time.sleep(PAUSE / 2)
                    for block in re.findall(r"<agendaitem>(.*?)</agendaitem>", m, re.S | re.I):
                        title = (tag(block, "agendaitemtitle") or [""])[0]
                        text = " ".join(tag(block, "agendatext"))
                        refs = {r.upper().strip(".") for r in REF.findall(title + " " + text[:600] + " " + " ".join(tag(block, "title"))[:600])}
                        if not refs:
                            continue
                        docs = [(d, u) for d, u in zip(tag(block, "title"), tag(block, "url")) if u.startswith("http")]
                        rep = next((u for d, u in docs if not re.search(r"minute|addend|update|supplement|late|plan|drawing|map|appendix", d, re.I)),
                                   docs[0][1] if docs else "")
                        for ref in refs:
                            k = f"{council}|{ref}"
                            e = items.get(k) or {}
                            e.update({"council": council, "ref": ref, "date": md.isoformat(), "committee": cname,
                                      "title": re.sub(r"<[^>]+>", "", title)[:160], "url": rep,
                                      "page": f"https://{host}/ieListDocuments.aspx?MId={mid}"})
                            found[k] = e
                            if rep and "rec" not in e:
                                todo.append((md, k, rep))
        print(f"{council}: {sum(1 for k in found if k.startswith(council + '|'))} application items", file=sys.stderr)
    items.update(found)
    todo.sort(key=lambda x: x[0], reverse=True)
    done, seen = 0, {}
    for md, k, url in todo:
        if done >= MAX_PDFS:
            break
        if url in seen:
            items[k]["rec"], items[k]["rec_text"] = seen[url]
            continue
        try:
            b = get(url, timeout=120)
        except Exception as e:  # noqa: BLE001
            print(f"pdf failed {url}: {e}", file=sys.stderr)
            continue
        done += 1
        rec, txt = recommendation(b) if b[:4] == b"%PDF" else (None, "")
        items[k]["rec"], items[k]["rec_text"] = rec, txt
        seen[url] = (rec, txt)
        time.sleep(PAUSE)
    recs = [v.get("rec") for v in items.values() if "rec" in v]
    out = {"generated": today.isoformat(), "source": "Council meeting papers (ModernGov public web service)",
           "councils": HOSTS, "items": items}
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    print(json.dumps({"items": len(items), "new_items": len(found), "pdfs_read": done, "left_to_read": max(0, len(todo) - done),
                      "grant": recs.count("grant"), "refuse": recs.count("refuse"), "unclear": recs.count(None)}, indent=1))


if __name__ == "__main__":
    main()
