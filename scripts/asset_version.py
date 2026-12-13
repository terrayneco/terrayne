"""Stamp shared assets with a content version (?v=<hash>) in every page, so browsers fetch a changed file straight away
instead of using a cached copy. Run after changing any of ASSETS:  python3 scripts/asset_version.py
(pages.py copies methodology.html's head, so re-run pages.py afterwards, or run this after it)."""
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ["assets/theme.css", "assets/theme.js", "assets/score.js", "assets/monitor.js", "assets/apikeys.js", "assets/i18n.js", "assets/motion.js", "assets/track.js", "assets/brief.js", "assets/mapzoom.js"]


def main():
    vers = {a: hashlib.sha1((ROOT / a).read_bytes()).hexdigest()[:8] for a in ASSETS if (ROOT / a).exists()}
    changed = 0
    for p in ROOT.rglob("*.html"):
        if ".cache" in p.parts or "vendor" in p.parts:
            continue
        s = p.read_text()
        new = s
        for a, v in vers.items():
            name = re.escape(a.split("/", 1)[1])
            new = re.sub(r'((?:/|\./)?assets/' + name + r')(\?v=[0-9a-f]+)?"', rf'\1?v={v}"', new)
        if new != s:
            p.write_text(new)
            changed += 1
    print(f"versions {vers}; {changed} pages updated")


if __name__ == "__main__":
    main()
