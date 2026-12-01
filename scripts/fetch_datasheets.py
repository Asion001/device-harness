#!/usr/bin/env python3
"""Download every datasheet linked from the schematic into docs/datasheets/.

The PDFs are git-ignored (they're the manufacturers' copyright); the links in
the schematic are the record. Run this before designing around a part so the
real datasheet can be read, not recalled.
"""
import re, sys, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from check_parts import parts  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "docs" / "datasheets"
OUT.mkdir(parents=True, exist_ok=True)
seen = {}
for p in parts():
    url = p["datasheet"]
    if not url.startswith("http") or url in seen:
        continue
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", (p["mpn"] or p["lcsc"] or p["value"])) + ".pdf"
    dest = OUT / name
    seen[url] = dest
    if dest.exists():
        continue
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (device-harness)"})
        with urllib.request.urlopen(req, timeout=30) as r:
            dest.write_bytes(r.read())
        print(f"ok    {dest.name}  <- {url}")
    except Exception as e:
        print(f"FAIL  {p['ref']}: {url} ({e})")
print(f"{len(seen)} datasheets in {OUT}")
