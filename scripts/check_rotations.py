#!/usr/bin/env python3
"""Check the JLCPCB placement file (CPL) against the footprints JLCPCB places from.

JLCPCB puts the EasyEDA footprint of each LCSC number at the CPL's centre and rotation. This does the
same with every part that can be fitted the wrong way round, and compares its numbered pads with the
pads on the board: the CPL rotation must be the best of the four, and the pad centres must agree.

  check_rotations.py [--fab output/fab]   check (offline, CI runs it after export.sh)
  check_rotations.py --fetch              first get missing footprints from EasyEDA

hardware/jlc_footprints.json holds pad numbers and centres in mm (x right, y down) from the
JLCEDA/EasyEDA Official Library (https://lceda.cn/, https://easyeda.com). EasyEDA blocks fast
clients, so --fetch is slow on purpose and stops when it is refused: run it again later.
Diodes and LEDs (1 = cathode, 2 = anode) and polarized capacitors (1 = plus) are stored with KiCad's
numbers, taken from the pin names of the EasyEDA symbol, because EasyEDA often numbers them the other way.
"""
import argparse, csv, html, json, math, re, sys, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from kicad_sexp import parse, child  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "hardware" / "jlc_footprints.json"
# Parts that fit either way round: resistors, inductors, fuses, round standoffs, and capacitors in KiCad's
# non-polarized C_ footprints. Any other capacitor (CP_ or a custom footprint) is checked.
SYMMETRIC = re.compile(r"^((R|L|F|H)\d+ .*|C\d+ ([^:]*:)?C_.*)$")
MAX_OFFSET = 0.15   # mm between the centres of the pad groups
MAX_PAD = 0.45      # mm for a single pad after that (JLCPCB's pads are often longer)


def fetch(code):
    url = f"https://easyeda.com/api/products/{code}/components?version=6.5.42"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "device-harness"}), timeout=20) as r:
        d = json.load(r)["result"]
    fp, mm = d["packageDetail"]["dataStr"], 0.254   # EasyEDA unit: 10 mil
    ox, oy = float(fp["head"]["x"]), float(fp["head"]["y"])
    names = {}
    for s in d["dataStr"]["shape"]:
        if s.startswith("P~"):
            part = s.split("^^")
            names[part[4].split("~")[4]] = part[3].split("~")[4]
    polar = next((p for p in ({"K": "1", "A": "2"}, {"+": "1", "-": "2"}) if set(names.values()) == set(p)), None)
    renumber = {n: polar[v] for n, v in names.items()} if polar else {}
    pads = []
    for s in fp["shape"]:
        f = s.split("~")
        if f[0] == "PAD":
            n = html.unescape(f[8]).rstrip("`'")   # 1` is the second pad of a switch's terminal 1
            pads.append([renumber.get(n, n), round((float(f[2]) - ox) * mm, 3), round((float(f[3]) - oy) * mm, 3)])
    return {"package": d["packageDetail"]["title"], "pads": pads}


def turn(x, y, deg):
    """Rotate counter-clockwise as seen on the board, with y down."""
    a = math.radians(deg)
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def single(pads):
    """Pads whose number is used once: {number: (x, y)}. Leaves out shields and thermal vias."""
    out = {}
    for n, x, y in pads:
        out.setdefault(n, []).append((x, y))
    return {n: p[0] for n, p in out.items() if n and len(p) == 1}


def board_pads():
    pcb = parse((ROOT / "hardware" / "board.kicad_pcb").read_text())
    out = {}
    for fp in pcb[1:]:
        if not (isinstance(fp, list) and fp and fp[0] == "footprint"):
            continue
        ref = next(p[2] for p in fp if isinstance(p, list) and p[0] == "property" and p[1] == "Reference")
        at = [float(v) for v in child(fp, "at")[1:]] + [0]
        pads = []
        for p in fp:
            if isinstance(p, list) and p and p[0] == "pad":
                x, y = turn(*(float(v) for v in child(p, "at")[1:3]), at[2])
                pads.append((p[1], at[0] + x, at[1] + y))
        out[ref] = single(pads)
    return out


def compare(board, jlc, x, y, rot):
    """Put the JLCPCB pads at x, y, rot. Returns the mean error (dx, dy) and the largest pad error
    after taking that mean out, over each board pad and the nearest JLCPCB pad of the same number."""
    placed = {}
    for n, px, py in jlc:
        px, py = turn(px, py, rot)
        placed.setdefault(n, []).append((x + px, y + py))
    err = []
    for n, (bx, by) in board.items():
        if n in placed:
            err.append(min(((px - bx, py - by) for px, py in placed[n]), key=lambda e: math.hypot(*e)))
    if len(err) < 2:
        return None
    mx, my = (sum(e[i] for e in err) / len(err) for i in (0, 1))
    return mx, my, max(math.hypot(ex - mx, ey - my) for ex, ey in err)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fab", type=Path, default=ROOT / "output" / "fab")
    ap.add_argument("--fetch", action="store_true")
    args = ap.parse_args()
    bom, footprint = {}, {}
    with (args.fab / "board-jlc-bom.csv").open() as f:
        for r in csv.DictReader(f):
            bom.update(dict.fromkeys(r["Designator"].split(","), r["LCSC Part #"]))
            footprint.update(dict.fromkeys(r["Designator"].split(","), r["Footprint"]))
    with (args.fab / "board-jlc-cpl.csv").open() as f:
        cpl = {r["Designator"]: r for r in csv.DictReader(f)}
    data = json.loads(DATA.read_text()) if DATA.exists() else {}
    refs = [r for r in bom if not SYMMETRIC.match(f"{r} {footprint[r]}")]
    if args.fetch:
        for code in sorted({bom[r] for r in refs} - set(data)):
            data[code] = fetch(code)
            DATA.write_text("{\n" + ",\n".join(f'"{c}": {json.dumps(data[c])}' for c in sorted(data)) + "\n}\n")
            print(f"fetched {code} {data[code]['package']}")
            time.sleep(5)
    errors = [f"{r}: in the CPL but not in the BOM" for r in cpl if r not in bom]
    errors += [f"{r}: in the BOM but not in the CPL" for r in bom if r not in cpl]
    board, checked = board_pads(), 0
    for ref in refs:
        if ref not in cpl:
            continue
        code, row = bom[ref], cpl[ref]
        if code not in data:
            errors.append(f"{ref} {code}: no JLCPCB footprint on file, run scripts/check_rotations.py --fetch")
            continue
        if row["Layer"] != "Top":
            errors.append(f"{ref}: bottom side parts are not supported by this check yet")
            continue
        x, y, rot = float(row["Mid X"][:-2]), -float(row["Mid Y"][:-2]), float(row["Rotation"])
        fits = {t: compare(board[ref], data[code]["pads"], x, y, rot + t) for t in (0, 90, 180, 270)}
        if fits[0] is None:
            errors.append(f"{ref} {code}: no pad numbers in common with {data[code]['package']}")
            continue
        checked += 1
        best = min(fits, key=lambda t: fits[t][2])
        dx, dy, worst = fits[0]
        if best:
            errors.append(f"{ref} {code}: rotated wrong, add {best} degrees")
        elif math.hypot(dx, dy) > MAX_OFFSET:
            errors.append(f"{ref} {code}: centre is {math.hypot(dx, dy):.2f} mm off")
        elif worst > MAX_PAD:
            errors.append(f"{ref} {code}: a pad is {worst:.2f} mm off, other footprint?")
    for e in errors:
        print("ERROR", e)
    print(f"Placement: {checked} parts compared with JLCPCB's footprints, {len(errors)} errors")
    sys.exit(bool(errors))


if __name__ == "__main__":
    main()
