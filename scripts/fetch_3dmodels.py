#!/usr/bin/env python3
"""Download only the KiCad library 3D models (STEP) that the board uses.

The kicad/kicad:9.0 image and most CI runners ship without the 3D library (several GB), so the
STEP/GLB exports and renders would show a bare board. This fetches each `${KICAD9_3DMODEL_DIR}/...`
model referenced in the .kicad_pcb into a cache folder (default .cache/kicad-3dmodels, git-ignored)
and prints the folder, for `kicad-cli -D KICAD9_3DMODEL_DIR=<folder>`.

    python3 scripts/fetch_3dmodels.py hardware/board.kicad_pcb

Sources, in order: KiCad's GitLab (master), then the GitHub mirror. A model that can't be
fetched is reported and skipped; the export still runs, without that part.
"""
from __future__ import annotations

import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache" / "kicad-3dmodels"
VAR = re.compile(r'\(model\s+"\$\{KICAD\d*_3DMODEL_DIR\}/([^"]+)"')
SOURCES = [
    "https://gitlab.com/kicad/libraries/kicad-packages3D/-/raw/master/{}",
    "https://raw.githubusercontent.com/KiCad/kicad-packages3D/master/{}",
]


def get(url: str) -> bytes | None:
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "device-harness"}),
                                        timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 3:   # GitLab throttles anonymous raw downloads
                time.sleep(10 * 2 ** attempt)
                continue
            return None
        except OSError:
            time.sleep(2)
    return None


def main() -> None:
    pcb = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "hardware" / "board.kicad_pcb"
    wanted = sorted({re.sub(r"\.wrl$", ".step", m) for m in VAR.findall(pcb.read_text(encoding="utf-8"))})
    missing = []
    for rel in wanted:
        dest = CACHE / rel
        if dest.is_file() and dest.stat().st_size:
            continue
        data = next((d for d in (get(s.format(urllib.parse.quote(rel))) for s in SOURCES)
                     if d and d.lstrip().startswith(b"ISO-10303")), None)
        if data is None:
            missing.append(rel)
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    for rel in missing:
        print(f"warning: 3D model not found online: {rel}", file=sys.stderr)
    print(f"3D models: {len(wanted) - len(missing)}/{len(wanted)} in {CACHE}", file=sys.stderr)
    print(CACHE)


if __name__ == "__main__":
    main()
