#!/usr/bin/env python3
"""Clean the JLCPCB BOM in place: a part with LCSC `none` whose MPN names a JLCPCB catalogue number
("... JLCPCB C<number>, consigned") gets that number, so JLCPCB can match it once it is pre-ordered or
consigned. Other `none` parts are fitted by hand and leave the BOM.

  jlc_bom.py <jlc-bom.csv with an extra MPN column>
"""
import csv
import re
import sys

rows = list(csv.DictReader(open(sys.argv[1])))
out = csv.writer(open(sys.argv[1], "w", newline=""))
out.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
for r in rows:
    code = r["LCSC Part #"]
    if code.lower() == "none":
        m = re.search(r"JLCPCB (C\d+)", r["MPN"])
        if not m:
            print(f"hand-fitted, not in the JLC BOM: {r['Designator']} {r['MPN']}")
            continue
        code = m[1]
    out.writerow([r["Comment"], r["Designator"], r["Footprint"], code])
