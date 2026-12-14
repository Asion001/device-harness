#!/usr/bin/env python3
"""Project preview: one self-contained HTML page with the whole device, for CI and GitHub Pages.

    make export mech && make preview   ->  output/preview/index.html  (+ preview.png with --snapshot)

Tabs, each shown only when its inputs exist:
  Overview        key numbers (board size, layers, parts, cost) and KiCad renders  output/<project>-*.png
  3D              every GLB: output/<project>.glb (kicad-cli pcb export glb, scripts/export.sh) and
                  output/mech/**/*.glb (mechanical/enclosure.py export_gltf). Hide parts, explode, views.
  Layers          layer-by-layer board from output/layers/*.svg (scripts/export.sh), toggles and presets
  Schematic       output/images/<project>*.svg sheets
  Parts and cost  output/parts.md (CI) or docs/parts.md from scripts/check_parts.py, photos from docs/parts/

Everything is embedded (base64 or inline SVG), so the page opens from disk, from a CI artifact or
from GitHub Pages. three.js loads from the CDN pinned below.
"""
from __future__ import annotations

import argparse
import base64
import mimetypes
import html
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
THREE = "https://cdn.jsdelivr.net/npm/three@0.170.0"
TEMPLATE = Path(__file__).with_name("preview_template.html")


def nice(stem: str) -> str:
    return re.sub(r"[_-]+", " ", stem).strip().capitalize()


def find_models() -> list[dict]:
    mech = sorted((OUT / "mech").rglob("*.glb"))
    board = sorted(OUT.glob("*.glb"))
    models = [{"name": nice(p.stem) if len(mech) > 1 or p.stem != "assembly" else "Assembly", "path": p}
              for p in mech]
    models += [{"name": "Board" if len(board) == 1 else f"Board {p.stem}", "path": p} for p in board]
    # Variant folders (output/mech/<variant>/x.glb) get the folder in the name.
    for m in models:
        rel = m["path"].relative_to(OUT)
        if len(rel.parts) > 2:
            m["name"] = f'{m["name"]} ({rel.parts[1]})'
    return models


def title() -> str:
    readme = ROOT / "README.md"
    if readme.exists():
        for line in readme.read_text(encoding="utf-8").splitlines():
            if line.startswith("# "):
                return line[2:].strip()
    return nice(ROOT.name)


def git_rev() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


PROJECT = os.environ.get("PROJECT", "board")

# KiCad-like colours, drawn bottom to top. Opacity keeps lower layers visible through upper ones.
LAYER_STYLE = [  # (layer, colour, opacity, shown by default)
    ("B.Fab", "#5858ff", 0.8, False), ("B.Paste", "#00c2c2", 0.6, False), ("B.Silkscreen", "#e8b2a7", 0.9, False),
    ("B.Mask", "#02ffee", 0.35, False), ("B.Cu", "#4d7fc4", 0.85, True),
    ("In4.Cu", "#c2c2c2", 0.7, False), ("In3.Cu", "#00c2c2", 0.7, False),
    ("In2.Cu", "#c261c2", 0.7, False), ("In1.Cu", "#c2c200", 0.7, False),
    ("F.Cu", "#c83434", 0.85, True), ("F.Mask", "#d864ff", 0.35, False), ("F.Paste", "#b5b5b5", 0.6, False),
    ("F.Silkscreen", "#f2eda1", 0.95, True), ("F.Fab", "#afafaf", 0.8, False), ("Edge.Cuts", "#d0d2cd", 1.0, True),
]


def data_uri(path: Path) -> str:
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"


def clean_svg(text: str, colourise: bool) -> str:
    text = re.sub(r"<\?xml.*?\?>|<!DOCTYPE.*?>|<title>.*?</title>|<desc>.*?</desc>", "", text, flags=re.S)
    if colourise:
        text = re.sub(r"#000000", "currentColor", text)
        text = re.sub(r"#FFFFFF", "var(--hole)", text, flags=re.I)
    return text.strip()


def svg_size(text: str) -> tuple[float, float]:
    m = re.search(r'viewBox="[\d.\-]+ [\d.\-]+ ([\d.]+) ([\d.]+)"', text)
    return (float(m.group(1)), float(m.group(2))) if m else (0.0, 0.0)


def layers_html() -> tuple[str, dict]:
    d = OUT / "layers"
    found = {p.stem.split("-", 1)[-1].replace("_", "."): p for p in sorted(d.glob("*.svg"))} if d.is_dir() else {}
    if not found:
        return "", {}
    w = h = 0.0
    divs = []
    for name, colour, alpha, on in LAYER_STYLE:
        if name not in found:
            continue
        text = found[name].read_text(encoding="utf-8")
        w, h = svg_size(text) if not w else (w, h)
        divs.append(f'<div class="layer" data-name="{name}" style="color:{colour};opacity:{alpha}"'
                    f'{"" if on else " hidden"}>{clean_svg(text, True)}</div>')
    copper = sum(1 for n in found if n.endswith(".Cu"))
    style = f"aspect-ratio:{w:.3f}/{h:.3f};width:min(100%,calc(72vh*{w / h:.4f}))" if w and h else ""
    return f'<div class="stack" style="{style}">{"".join(divs)}</div>', {"copper": copper, "w": w, "h": h}


def schematic_html() -> str:
    sheets = [p for p in sorted((OUT / "images").glob("*.svg")) if "copper" not in p.stem] if (OUT / "images").is_dir() else []
    if not sheets:
        return ""
    parts = ['<div class="tools"><div><h2 id="zoom-label">Zoom</h2>'
             '<input id="sch-zoom" type="range" min="1" max="6" step="0.25" value="1" aria-labelledby="zoom-label" '
             'oninput="document.querySelectorAll(\'.zoomwrap svg\').forEach(s=>s.style.width=this.value*100+\'%\')"></div></div>']
    for p in sheets:
        name = p.stem.replace(f"{PROJECT}-", "").replace(PROJECT, "Root sheet") or "Root sheet"
        parts.append(f'<h2 class="sub">{html.escape(nice(name))}</h2><div class="zoomwrap">'
                     f'{clean_svg(p.read_text(encoding="utf-8"), False).replace("<svg", "<svg style=\"width:100%\"", 1)}</div>')
    return "".join(parts)


def md_inline(text: str, base: Path) -> str:
    """Just enough Markdown for check_parts.py reports: images, links, bold, code."""
    def img(m):
        src = m.group(2)
        cands = [base / src, ROOT / "docs" / "parts" / Path(src).name]
        hit = next((c for c in cands if c.is_file()), None)
        return f'<img alt="{html.escape(m.group(1))}" src="{data_uri(hit)}" loading="lazy">' if hit else ""
    out = html.escape(text, quote=False)
    out = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", img, out)
    out = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", lambda m: f'<a href="{html.escape(m.group(2))}">{m.group(1)}</a>', out)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", out)


def bom_html() -> tuple[str, str]:
    src = next((p for p in (OUT / "parts.md", ROOT / "docs" / "parts.md") if p.is_file()), None)
    if not src:
        return "", ""
    out, rows, total = ['<div class="md">'], [], ""
    for line in src.read_text(encoding="utf-8").splitlines():
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not all(set(c) <= set("-: ") for c in cells):
                rows.append(cells)
            continue
        if rows:
            out.append(table(rows, src.parent)); rows = []
        if line.startswith("# "):
            continue
        if line.strip():
            m = re.search(r"\*\*(Parts for .+?)\*\*", line)
            total = total or (m.group(1) if m else "")
            out.append(f"<p>{md_inline(line, src.parent)}</p>")
    if rows:
        out.append(table(rows, src.parent))
    out.append(f'<p class="sub">From <code>{src.relative_to(ROOT)}</code>.</p></div>')
    return "".join(out), total


def table(rows: list[list[str]], base: Path) -> str:
    head, *body = rows
    th = "".join(f"<th>{html.escape(c)}</th>" for c in head)
    tb = "".join("<tr>" + "".join(f"<td>{md_inline(c, base)}</td>" for c in r) + "</tr>" for r in body)
    return f'<div class="tablewrap"><table><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table></div>'


def footprint_notes() -> dict:
    """Reference -> "value, package" from the pick-and-place file, for hover names on the 3D board."""
    pos = OUT / "fab" / f"{PROJECT}-pos.csv"
    if not pos.is_file():
        return {}
    import csv
    with pos.open(newline="") as f:
        return {r["Ref"]: f'{r["Val"]}, {r["Package"]}' for r in csv.DictReader(f) if r.get("Ref")}


def overview_html(models: list, layer_info: dict, bom_total: str) -> str:
    facts = []
    if layer_info.get("w"):
        facts.append((f'{layer_info["w"]:.1f} × {layer_info["h"]:.1f} mm', "board plot area"))
        facts.append((str(layer_info["copper"]), "copper layers"))
    pos = OUT / "fab" / f"{PROJECT}-pos.csv"
    if pos.is_file():
        facts.append((str(max(0, len(pos.read_text().strip().splitlines()) - 1)), "placed parts"))
    m = re.match(r"Parts for (\d+) boards: (\$[\d.,]+)", bom_total)
    if m:
        facts.append((m.group(2), f"parts for {m.group(1)} boards (LCSC)"))
    if models:
        facts.append((str(len(models)), "3D models"))
    shots = [(OUT / f"{PROJECT}-{k}.png", c) for k, c in (("3d", "Board, 3D render"), ("top", "Board, top"),
                                                         ("bottom", "Board, bottom"))]
    shots += [(p, nice(p.stem)) for p in sorted((OUT / "mech").rglob("render_*.png"))] if (OUT / "mech").is_dir() else []
    figs = "".join(f'<figure><img alt="{html.escape(c)}" src="{data_uri(p)}"><figcaption>{html.escape(c)}</figcaption></figure>'
                   for p, c in shots if p.is_file())
    fact_html = "".join(f"<div><b>{html.escape(v)}</b><span>{html.escape(k)}</span></div>" for v, k in facts)
    if not facts and not figs:
        return ""
    return f'<div class="facts">{fact_html}</div><div class="shots">{figs}</div>'


def build(out_dir: Path, three: str) -> Path:
    models = find_models()
    data = {"models": [{"name": m["name"], "file": str(m["path"].relative_to(OUT)),
                        "glb": base64.b64encode(m["path"].read_bytes()).decode()} for m in models]}
    data["refs"] = footprint_notes()
    layers, layer_info = layers_html()
    bom, total = bom_html()
    rev = os.environ.get("GITHUB_SHA", "")[:7] or git_rev()
    sub = f"Generated by scripts/preview.py" + (f" at commit {rev}." if rev else ".")
    page = (TEMPLATE.read_text(encoding="utf-8")
            .replace("__TITLE__", html.escape(title()))
            .replace("__SUBTITLE__", html.escape(sub))
            .replace("__THREE__", three)
            .replace("__OVERVIEW__", overview_html(models, layer_info, total))
            .replace("__LAYERS__", layers)
            .replace("__SCHEMATIC__", schematic_html())
            .replace("__BOM__", bom)
            # "<" escaped so names can never close the <script> tag early
            .replace("__DATA__", json.dumps(data).replace("<", "\\u003c")))
    out_dir.mkdir(parents=True, exist_ok=True)
    index = out_dir / "index.html"
    index.write_text(page, encoding="utf-8")
    print(f"preview: {index} ({index.stat().st_size / 1e6:.1f} MB): {len(models)} 3D model(s), "
          f"{'layers, ' if layers else ''}{'schematic, ' if '__SCHEMATIC__' not in page and 'zoomwrap' in page else ''}"
          f"{'parts table' if bom else 'no parts table'}")
    for m in models:
        print(f"  3D: {m['name']} <- {m['path'].relative_to(ROOT)}")
    return index


SNAPSHOT_JS = r"""
const { chromium } = require("playwright");
const [index, png, threeUrl, threeDir] = process.argv.slice(1);
(async () => {
  const browser = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] });
  const page = await browser.newPage({ viewport: { width: 1400, height: 1100 }, deviceScaleFactor: 1 });
  page.on("pageerror", e => { console.error("page error:", e.message); process.exitCode = 1; });
  if (threeDir) await page.route(threeUrl + "/**", r =>
    r.fulfill({ path: threeDir + r.request().url().slice(threeUrl.length), contentType: "text/javascript" }));
  await page.goto("file://" + index);
  const ok = await page.evaluate(() => window.previewReady);
  await page.waitForTimeout(500);
  await page.screenshot({ path: png, fullPage: true });
  await browser.close();
  if (!ok) { console.error("no models in preview"); process.exitCode = 1; }
})();
"""


def snapshot(index: Path, three: str) -> None:
    """Screenshot the page in headless Chromium; also proves the page loads without JS errors."""
    png = index.with_name("preview.png")
    env = dict(os.environ)
    three_dir = env.get("THREE_DIR", "")   # serve three.js from a local npm install instead of the CDN
    r = subprocess.run(["node", "-e", SNAPSHOT_JS, str(index.resolve()), str(png), three, three_dir],
                       env=env, cwd=ROOT)
    if r.returncode:
        sys.exit("preview snapshot failed")
    print(f"snapshot: {png}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-o", "--out", type=Path, default=OUT / "preview")
    ap.add_argument("--three", default=THREE, help="three.js base URL (default: pinned jsDelivr)")
    ap.add_argument("--snapshot", action="store_true", help="also write preview.png (needs node + playwright)")
    ap.add_argument("--require", action="store_true", help="fail when no models are found")
    a = ap.parse_args()
    if a.require and not find_models():
        sys.exit("preview: no GLB models in output/ (run make export and make mech)")
    index = build(a.out, a.three)
    if a.snapshot:
        snapshot(index, a.three)


if __name__ == "__main__":
    main()
