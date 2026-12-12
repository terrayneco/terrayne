"""Keep the full map scores (paid data) out of the public website.

The weekly build writes each city's full tile scores to .cache/private/<city>-tiles.json (git-ignored) and a public
data/[<city>/]tiles.json that holds only each square's band (0 Quiet, 1 Steady, 2 Changing, 3 Changing fast), which is all
the homepage and Index maps show. The `score` Edge Function serves exact scores from the private copy, uploaded to the
private Supabase Storage bucket `private-data` (supabase/2026-12-scores.sql), to paid users, paid reports, the sample
report and the free postcode checks, which it counts on the server.

    python3 scripts/private_data.py upload     # in the weekly workflow, with SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY

If the upload can't be done in the workflow (secrets missing, bucket not created yet), it puts the full files back as the
public ones (RESTORE_ON_FAIL=1), so the website keeps working exactly as before rather than breaking. Standard library only.
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRIVATE = ROOT / ".cache" / "private"
BUCKET = "private-data"


def band(s):
    s = s or 0
    return 3 if s >= 80 else 2 if s >= 65 else 1 if s >= 50 else 0


def public_path(city):
    return ROOT / "data" / ("tiles.json" if city == "london" else f"{city}/tiles.json")


def write_tiles(city, ts):
    """ts: the full tiles document. Writes the private full copy and the public band-only copy."""
    PRIVATE.mkdir(parents=True, exist_ok=True)
    (PRIVATE / f"{city}-tiles.json").write_text(json.dumps(ts, ensure_ascii=False, separators=(",", ":")))
    pub = dict(ts)
    pub["tiles"] = {k: {"b": band(v.get("s"))} for k, v in (ts.get("tiles") or {}).items()}
    pub["banded"] = True
    path = public_path(city)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(pub, ensure_ascii=False, separators=(",", ":")))


def load_full(city="london"):
    """Full tiles for scripts: the private copy from this run, else the public file (full before this change)."""
    for p in (PRIVATE / f"{city}-tiles.json", public_path(city)):
        try:
            return json.loads(p.read_text())
        except (OSError, ValueError):
            continue
    return {}


def restore_public():
    if not os.environ.get("RESTORE_ON_FAIL"):  # set by the weekly workflow; a hand run keeps the band-only public files
        print("  public files stay band-only; exact scores keep the last uploaded copy.")
        return
    for f in PRIVATE.glob("*-tiles.json"):
        city = f.name[: -len("-tiles.json")]
        public_path(city).write_text(f.read_text())
        print(f"  restored full public {public_path(city).relative_to(ROOT)} (upload not possible)")


def upload():
    sb, key = os.environ.get("SUPABASE_URL", "").rstrip("/"), os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    files = sorted(PRIVATE.glob("*-tiles.json"))
    if not files:
        print("No private tile files from this run; nothing to upload.")
        return
    if not sb or not key:
        print("SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY not set.")
        restore_public()
        return
    try:
        for f in files:
            req = urllib.request.Request(f"{sb}/storage/v1/object/{BUCKET}/tiles/{f.name}", data=f.read_bytes(), method="POST",
                                         headers={"Authorization": f"Bearer {key}", "apikey": key, "x-upsert": "true",
                                                  "Content-Type": "application/json", "Cache-Control": "max-age=300"})
            with urllib.request.urlopen(req, timeout=60) as r:
                r.read()
            print(f"  uploaded {f.name} ({f.stat().st_size // 1024} KB) to private storage")
    except Exception as e:  # noqa: BLE001
        print(f"Private upload failed ({type(e).__name__}: {e}). Run supabase/2026-12-scores.sql?")
        restore_public()


def upload_file(path, name, folder="timeline"):
    """Upload one private file (e.g. the Timeline scheme list) to the private bucket. Never publishes on failure."""
    sb, key = os.environ.get("SUPABASE_URL", "").rstrip("/"), os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not sb or not key:
        print("SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY not set; private file kept local only.")
        return False
    req = urllib.request.Request(f"{sb}/storage/v1/object/{BUCKET}/{folder}/{name}", data=Path(path).read_bytes(), method="POST",
                                 headers={"Authorization": f"Bearer {key}", "apikey": key, "x-upsert": "true",
                                          "Content-Type": "application/json", "Cache-Control": "max-age=300"})
    with urllib.request.urlopen(req, timeout=120) as r:
        r.read()
    print(f"  uploaded {name} to private storage")
    return True


def download_file(name, folder="timeline"):
    """Fetch one private file (e.g. the Timeline forecast log) from the private bucket. Returns bytes, or None if absent/failed."""
    sb, key = os.environ.get("SUPABASE_URL", "").rstrip("/"), os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not sb or not key:
        return None
    try:
        req = urllib.request.Request(f"{sb}/storage/v1/object/{BUCKET}/{folder}/{name}", headers={"Authorization": f"Bearer {key}", "apikey": key})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()
    except Exception as e:  # noqa: BLE001
        print(f"Private download of {name} failed ({type(e).__name__}: {e}).")
        return None


def download(city="london"):
    """Fetch the full tile scores from the private bucket into .cache/private (for the daily feed refresh). True if done."""
    sb, key = os.environ.get("SUPABASE_URL", "").rstrip("/"), os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not sb or not key:
        print("SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY not set; can't fetch the private scores.")
        return False
    try:
        req = urllib.request.Request(f"{sb}/storage/v1/object/{BUCKET}/tiles/{city}-tiles.json",
                                     headers={"Authorization": f"Bearer {key}", "apikey": key})
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
        json.loads(body)
        PRIVATE.mkdir(parents=True, exist_ok=True)
        (PRIVATE / f"{city}-tiles.json").write_bytes(body)
        print(f"  fetched private {city}-tiles.json ({len(body) // 1024} KB)")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"Private download failed ({type(e).__name__}: {e}).")
        return False


if __name__ == "__main__":
    if sys.argv[1:] == ["upload"]:
        upload()
    else:
        print(__doc__)
