#!/usr/bin/env python3
"""Daily refresh of the fast-moving public data, between the Monday rebuilds.

Momentum scores, the Monday Brief and the Index stay weekly (they are built and emailed on Mondays). Every other day this
re-reads the GLA Planning London Datahub and refreshes only what changes day to day:

  data/pts/*.json      significant applications around every postcode (postcode check, reports)
  data/classma.json    the office-to-home (Class MA) tracker
  data/feed.json       the planning feed on planning.html and the sample brief

then rebuilds the generated pages from them (pages.py). The "why it matters" lines use the local Momentum score, so the
full private tile scores are fetched first; if that isn't possible the run stops and changes nothing.

    python3 scripts/daily.py     # .github/workflows/daily.yml, Tuesday to Sunday, with SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY
"""
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import explore  # noqa: E402
import private_data  # noqa: E402


def main():
    today = dt.date.today()
    if not private_data.download("london"):
        sys.exit("No private scores available; daily refresh skipped (Monday's data stays up).")
    data = ROOT / "data"
    old_feed = json.loads((data / "feed.json").read_text()).get("rows", []) if (data / "feed.json").exists() else []
    old_n = sum(len(json.loads(f.read_text())) for f in (data / "pts").glob("*.json"))
    n, files = explore.build_points(today, data / "pts")
    if n < max(500, old_n * 0.6):  # the Datahub sometimes answers with partial results; never replace good data with a thin set
        sys.exit(f"Datahub returned only {n} significant applications (was {old_n}); not publishing.")
    cm = explore.build_classma(today)
    (data / "classma.json").write_text(json.dumps(cm, ensure_ascii=False, indent=1))
    fd = explore.build_feed(today, data)
    if fd < max(5, len(old_feed) // 3):
        sys.exit(f"Feed came back with {fd} rows (was {len(old_feed)}); stopping before pages are rebuilt.")
    import pages
    print({"applications": n, "files": files, "classma_boroughs": len(cm["boroughs"]), "feed": fd, **pages.write_all()})


if __name__ == "__main__":
    main()
