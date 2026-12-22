#!/usr/bin/env python3
"""Every part on the board must be real and buyable.

For each schematic symbol that goes into the BOM (skips power symbols, `#` refs,
`in_bom no`, and DNP parts) this requires:
  - an `LCSC` field with a part number like C25804 (orderable from LCSC, assembled by JLCPCB)
  - a `Datasheet` field with an http(s) link to the manufacturer datasheet
  - an `MPN` field (manufacturer part number)

Parts JLCPCB can't place (hand-soldered, bought elsewhere) set LCSC to `none`
and must then have both MPN and Datasheet; they are listed as warnings.

--online   look up every LCSC number: fail if unknown or if JLCPCB's assembly
           warehouse has none, report basic / preferred / extended (extended parts
           cost a feeder fee per part type). Stock comes from the public part page
           jlcpcb.com/partdetail/C...; LCSC's shop has its own separate stock, which
           can be 0 while JLCPCB has millions. LCSC gives prices and photos.
--report F write a Markdown parts table to F (e.g. docs/parts.md) with LCSC prices
           for --boards N boards and the JLCPCB extended-part fees.
--images D also download a small product photo per part into D (EXIF stripped)
           and show it in the table.
"""
import argparse, json, os, re, sys, time, urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from kicad_sexp import parse, find, child  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LCSC_RX = re.compile(r"^C\d{3,}$")


def props(sym):
    return {c[1]: c[2] for c in sym[1:] if isinstance(c, list) and c and c[0] == "property" and len(c) > 2}


def flag(sym, name):
    c = child(sym, name)
    return c[1] if c else None


def parts():
    out = []
    for sch in sorted((ROOT / "hardware").rglob("*.kicad_sch")):
        tree = parse(sch.read_text())
        for s in tree[1:]:
            if not (isinstance(s, list) and s and s[0] == "symbol" and child(s, "lib_id")):
                continue
            lib_id = child(s, "lib_id")[1]
            p = props(s)
            ref = p.get("Reference", "?")
            if lib_id.startswith("power:") or ref.startswith("#") or flag(s, "in_bom") == "no" or flag(s, "dnp") == "yes":
                continue
            out.append(dict(ref=ref, value=p.get("Value", ""), footprint=p.get("Footprint", ""),
                            lcsc=p.get("LCSC", "").strip(), mpn=p.get("MPN", "").strip(),
                            datasheet=p.get("Datasheet", "").strip(), sheet=sch.name))
    return out


UA = {"User-Agent": "device-harness"}
EXT_FEE = 3.0  # USD per extended part type per JLCPCB assembly order


def lcsc(code):
    """LCSC product detail: stock, price ladder, photo, basic/extended label."""
    url = f"https://wmsc.lcsc.com/ftps/wm/product/detail?productCode={code}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
        d = json.load(r).get("result") or {}
    if d.get("productCode") != code:
        return None
    label = d.get("smtLabel") or ""
    return {"lcsc": code[1:], "stock": d.get("stockNumber", 0), "is_basic": label == "BASE",
            "is_preferred": label == "PREFERRED", "kind": {"BASE": "basic", "EXPAND": "extended"}.get(label, label.lower()),
            "ladder": [(int(x["ladder"]), float(x["usdPrice"])) for x in d.get("productPriceList") or []],
            "image": (d.get("productImages") or [""])[0], "brand": d.get("brandNameEn", ""),
            "package": d.get("encapStandard", ""), "description": d.get("productIntroEn", "")}


def parse_jlc_page(html, code):
    """Assembly stock from a JLCPCB part page: a dict, None if JLCPCB doesn't list the part.

    The page data is JSON text split over several script chunks, so join them first.
    Raises ValueError when the page has no such data (layout changed, blocked).
    """
    text = "".join(json.loads(s) for s in re.findall(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)', html))
    for m in re.finditer(r'\{"componentCode":(?:null|"C\d+"),[^{}]*"overseasStockCount":[^{}]*\}', text):
        d = json.loads(m.group(0))
        if d["componentCode"] is None:
            return None
        if d["componentCode"] == code:
            # "In Stock" and "Available Order Qty" on the page: both must be above 0 to order
            return {"stock": min(int(d["overseasStockCount"] or 0), int(d.get("canPresaleNumber") or 0))}
    raise ValueError("no stock data on the JLCPCB part page")


def jlc_stock(code, tries=3):
    url = f"https://jlcpcb.com/partdetail/{code}"
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
                return parse_jlc_page(r.read().decode("utf-8", "replace"), code)
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))


def catalogue(code):
    """(part info or None, errors, warnings) for one LCSC number."""
    c, errs = None, []
    for fn in (lcsc, lookup_jlc):
        try:
            c = fn(code)
            break
        except Exception as e:  # network trouble shouldn't hide design errors
            errs.append(f"{fn.__name__}: {e}")
    try:
        j = jlc_stock(code)
    except Exception as e:
        # Can't ask JLCPCB: LCSC stock is good enough to pass, but its 0 proves nothing.
        why = f"JLCPCB stock lookup failed ({e})"
        if c and int(c.get("stock") or 0) > 0:
            return c, [], [f"{why}, using LCSC stock"]
        if c or len(errs) < 2:
            return c, [f"{why} and LCSC shows no stock: check https://jlcpcb.com/partdetail/{code}"], []
        return None, [], [f"online lookup failed ({'; '.join(errs)}; {why})"]
    if j is None:
        return c, ["not found in the JLCPCB catalogue"], []
    if j["stock"] <= 0:
        return {**(c or {}), **j}, ["out of stock at JLCPCB"], []
    return {**(c or {}), **j}, [], [] if c else ["no LCSC price data"]


def unit_price(ladder, n):
    """Price per piece when buying n, and the quantity actually bought (ladder minimum)."""
    if not ladder:
        return None, n
    buy = max(n, ladder[0][0])
    price = ladder[0][1]
    for q, pr in ladder:
        if buy >= q:
            price = pr
    return price, buy


def fetch_image(url, dest):
    """Download a product photo, shrink it and re-save without metadata."""
    import io
    from PIL import Image
    url = url.replace("/900x900/", "/224x224/")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
        im = Image.open(io.BytesIO(r.read())).convert("RGB")
    im.thumbnail((96, 96))
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest, "JPEG", quality=85)  # PIL writes no EXIF unless given one


def lookup_jlc(code):
    url = f"https://jlcsearch.tscircuit.com/components/list.json?search={code}&full=true"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "device-harness"}), timeout=20) as r:
        data = json.load(r)
    for c in data.get("components", []):
        if f"C{c.get('lcsc')}" == code:
            return c
    return None


def report(a, ps, info):
    out = Path(a.report)
    img_dir = Path(a.images) if a.images else None
    groups = defaultdict(list)
    for p in ps:
        groups[(p["lcsc"], p["value"], p["footprint"], p["mpn"], p["datasheet"])].append(p["ref"])
    rows, total, ext = [], 0.0, set()
    for (code, val, fp, mpn, ds), refs in sorted(groups.items(), key=lambda kv: kv[1][0]):
        c = info.get(code, {})
        kind = c.get("kind") or ("basic" if c.get("is_basic") else "preferred" if c.get("is_preferred") else "extended" if c else "")
        if kind == "extended":
            ext.add(code)
        price, buy = unit_price(c.get("ladder", []), len(refs) * a.boards)
        cost = price * buy if price is not None else None
        total += cost or 0
        pic = ""
        if img_dir and c.get("image"):
            dest = img_dir / f"{code}.jpg"
            try:
                if not dest.exists():
                    fetch_image(c["image"], dest)
                pic = f"![{code}]({os.path.relpath(dest, out.parent)})"
            except Exception as e:
                print(f"warning: {code}: image download failed ({e})")
        lc = f"[{code}](https://jlcpcb.com/partdetail/{code})" if LCSC_RX.match(code) else code
        rows.append(f"| {pic} | {', '.join(sorted(refs, key=natkey))} | {len(refs)} | {val} | {mpn} | {c.get('brand', '')} | "
                    f"{c.get('package') or fp.split(':')[-1]} | {lc} | {kind} | {c.get('stock', '')} | "
                    f"{'' if price is None else f'${price:.4f}'} | {'' if cost is None else f'${cost:.2f}'} | [pdf]({ds}) |")
    fee = EXT_FEE * len(ext)
    lines = ["# Parts list", "",
             f"Generated by `scripts/check_parts.py --online --report {a.report}`. Do not edit by hand.", "",
             f"Prices are LCSC USD unit prices for a build of **{a.boards} boards** (the ladder minimum is bought when it is larger). "
             "Stock is JLCPCB's assembly stock; its price can differ slightly from LCSC's. "
             f"Extended parts add about ${EXT_FEE:.0f} each per assembly order.", "",
             f"**Parts for {a.boards} boards: ${total:.2f}** (≈ ${total / a.boards:.2f} per board) "
             f"+ {len(ext)} extended part types × ${EXT_FEE:.0f} = ${fee:.2f}. "
             "PCB fabrication, assembly labour and parts JLCPCB does not stock (LCSC = none) are not included.", "",
             "| Photo | Refs | Qty | Value | MPN | Brand | Package | LCSC | Type | Stock | Unit | Line | Datasheet |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"] + rows
    out.write_text("\n".join(lines) + "\n")


def natkey(ref):
    m = re.match(r"([A-Za-z#]+)(\d*)", ref)
    return (m.group(1), int(m.group(2) or 0)) if m else (ref, 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--online", action="store_true")
    ap.add_argument("--report")
    ap.add_argument("--boards", type=int, default=10)
    ap.add_argument("--images")
    a = ap.parse_args()

    ps = parts()
    errors, warnings = [], []
    for p in ps:
        where = f"{p['ref']} ({p['value']}, {p['sheet']})"
        ds_ok = p["datasheet"].startswith(("http://", "https://"))
        if p["lcsc"].lower() == "none":
            if not (p["mpn"] and ds_ok):
                errors.append(f"{where}: LCSC=none requires MPN and a datasheet URL")
            else:
                warnings.append(f"{where}: not assembled by JLCPCB (LCSC=none), source {p['mpn']} separately")
            continue
        if not LCSC_RX.match(p["lcsc"]):
            errors.append(f"{where}: missing or invalid LCSC part number (got '{p['lcsc']}')")
        if not ds_ok:
            errors.append(f"{where}: Datasheet must be an http(s) link to the real datasheet (got '{p['datasheet'] or '~'}')")
        if not p["footprint"]:
            errors.append(f"{where}: no footprint")
        if not p["mpn"]:
            errors.append(f"{where}: missing MPN (manufacturer part number)")

    info = {}
    if a.online:
        codes = sorted({p["lcsc"] for p in ps if LCSC_RX.match(p["lcsc"])})
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(catalogue, codes))
        for code, (c, errs, warns) in zip(codes, results):
            refs = ",".join(p["ref"] for p in ps if p["lcsc"] == code)
            errors += [f"{code} ({refs}): {e}" for e in errs]
            warnings += [f"{code} ({refs}): {w}" for w in warns]
            if not c:
                continue
            info[code] = c
            if "is_basic" in c and not (c["is_basic"] or c.get("is_preferred")):
                warnings.append(f"{code} ({refs}): extended part (extra JLCPCB setup fee); prefer a basic part if one fits")

    if a.report:
        report(a, ps, info)

    for w in warnings:
        print("warning:", w)
    for e in errors:
        print("error:", e)
    print(f"check_parts: {len(ps)} parts, {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
