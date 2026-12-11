"""Probe ModernGov meeting and agenda XML for planning committees. Prints only."""
import re, urllib.request
UA = {"User-Agent": "terrayne.co data bot (hello@terrayne.co)"}
def get(u, n=400000):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
            return r.read(n).decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return f"ERR {e}"
for host, cid in [("hackney.moderngov.co.uk", 622), ("democracy.croydon.gov.uk", 136), ("committees.westminster.gov.uk", None)]:
    if cid is None:
        t = get(f"https://{host}/mgWebService.asmx/GetCommittees?lCommitteeType=0")
        ids = re.findall(r"<committeeid>(\d+)</committeeid>\s*<committeetitle>([^<]*)</committeetitle>", t, re.I)
        print(host, [x for x in ids if re.search("plan", x[1], re.I)])
        cid = next((i for i, n in ids if re.search(r"planning applications|planning \(major", n, re.I)), ids[0][0])
    t = get(f"https://{host}/mgWebService.asmx/GetMeetings?lCommitteeId={cid}&sFromDate=01/09/2026&sToDate=31/12/2026")
    print("\n####", host, cid, "GetMeetings\n", t[:1500])
    mids = re.findall(r"<meetingid>(\d+)</meetingid>", t, re.I)
    if mids:
        m = get(f"https://{host}/mgWebService.asmx/GetMeeting?lMeetingId={mids[0]}")
        print("\n#### GetMeeting", mids[0], "\n", m[:4000])
