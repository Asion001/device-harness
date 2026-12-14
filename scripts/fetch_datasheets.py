#!/usr/bin/env python3
"""Download every datasheet linked from the schematic into docs/datasheets/.

The PDFs are git-ignored (they're the manufacturers' copyright); the links in
the schematic are the record. Run this before designing around a part so the
real datasheet can be read, not recalled.

Only real PDFs are saved: a link that returns a web page (LCSC's
www.lcsc.com/datasheet/lcsc_datasheet_C123.pdf is an HTML viewer, many
manufacturer sites need a browser) is reported as FAIL, never written as .pdf.
When the part has an LCSC number, the PDF that LCSC itself serves for it is
tried next, so most parts still download where the manufacturer site is blocked.
"""
import re, sys, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from check_parts import parts, UA  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "docs" / "datasheets"


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def lcsc_pdf_url(code):
    """The datasheet PDF that LCSC serves for a part number (C25804), or None."""
    import json
    try:
        d = json.loads(get(f"https://wmsc.lcsc.com/ftps/wm/product/detail?productCode={code}")).get("result") or {}
    except Exception:
        return None
    return d.get("pdfUrl") if d.get("productCode") == code else None


def fetch(urls):
    """First URL that returns a PDF: (bytes, url), else (None, list of reasons)."""
    why = []
    for url in urls:
        if not url:
            continue
        try:
            data = get(url)
        except Exception as e:
            why.append(f"{url} ({e})")
            continue
        if data[:5] == b"%PDF-":
            return data, url
        why.append(f"{url} (not a PDF: {data[:40]!r}...)")
    return None, why


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    seen, failed = {}, 0
    for p in parts():
        url = p["datasheet"]
        if not url.startswith("http") or (url, p["lcsc"]) in seen:
            continue
        name = re.sub(r"[^A-Za-z0-9._-]+", "_", (p["mpn"] or p["lcsc"] or p["value"])) + ".pdf"
        dest = OUT / name
        seen[(url, p["lcsc"])] = dest
        if dest.exists() and dest.read_bytes()[:5] == b"%PDF-":
            continue
        code = p["lcsc"] if re.match(r"^C\d{3,}$", p["lcsc"]) else None
        data, src = fetch([url] + ([lcsc_pdf_url(code)] if code else []))
        if data:
            dest.write_bytes(data)
            print(f"ok    {dest.name}  <- {src}")
        else:
            failed += 1
            dest.unlink(missing_ok=True)  # never leave an HTML page behind as .pdf
            print(f"FAIL  {p['ref']}: " + "; ".join(src))
    print(f"{len(seen) - failed} of {len(seen)} datasheets in {OUT}")


if __name__ == "__main__":
    main()
