#!/usr/bin/env bash
# Manufacturing outputs: schematic PDF, BOM, Gerbers, drill, pick-and-place, 3D STEP.
source "$(dirname "$0")/common.sh"
FAB="$OUT/fab"; rm -rf "$FAB"; mkdir -p "$FAB/gerbers"

kicad_cli sch export pdf -o "$OUT/$PROJECT-schematic.pdf" "$SCH"
kicad_cli sch export bom \
  --fields 'Reference,Value,Footprint,${QUANTITY},MPN,LCSC,${DNP}' \
  --labels 'Designator,Value,Footprint,Qty,MPN,LCSC,DNP' \
  --group-by 'Value,Footprint,MPN' --ref-range-delimiter '' \
  -o "$FAB/$PROJECT-bom.csv" "$SCH"

kicad_cli pcb export gerbers --board-plot-params -o "$FAB/gerbers/" "$PCB"
kicad_cli pcb export drill --format excellon --excellon-separate-th --generate-map --map-format pdf -o "$FAB/gerbers/" "$PCB"
kicad_cli pcb export pos --format csv --units mm --side both --exclude-dnp -o "$FAB/$PROJECT-pos.csv" "$PCB"

# JLCPCB assembly files: BOM (Comment, Designator, Footprint, LCSC Part #) and CPL.
kicad_cli sch export bom \
  --fields 'Value,Reference,Footprint,LCSC,MPN' \
  --labels 'Comment,Designator,Footprint,LCSC Part #,MPN' \
  --group-by 'LCSC,Value,Footprint' --ref-range-delimiter '' --exclude-dnp \
  -o "$FAB/$PROJECT-jlc-bom.csv" "$SCH"
python3 "$ROOT/scripts/jlc_bom.py" "$FAB/$PROJECT-jlc-bom.csv"
python3 "$ROOT/scripts/jlc_cpl.py" "$FAB/$PROJECT-pos.csv" "$FAB/$PROJECT-jlc-cpl.csv" "$FAB/$PROJECT-jlc-bom.csv"
# Library 3D models: the KiCad image has none, so fetch just the ones this board uses (cached).
MODELS3D="$(python3 "$ROOT/scripts/fetch_3dmodels.py" "$PCB" || true)"
M3D=(); [ -n "$MODELS3D" ] && M3D=(-D "KICAD9_3DMODEL_DIR=$MODELS3D")
kicad_cli pcb export step "${M3D[@]}" --subst-models --force -o "$OUT/$PROJECT.step" "$PCB" || echo "STEP export skipped (no outline or models yet)"
# Coloured GLB of the populated board for the web 3D preview (scripts/preview.py). Copper is left
# out on purpose: tracks, pads and zones make it 10-30x bigger; the preview's Layers view shows copper.
kicad_cli pcb export glb "${M3D[@]}" --subst-models --force --include-silkscreen --include-soldermask \
  -o "$OUT/$PROJECT.glb" "$PCB" || echo "GLB export skipped"
# Quick-look images (CI uploads them with the rest of output/)
mkdir -p "$OUT/images"
kicad_cli sch export svg -o "$OUT/images/" "$SCH" || true
kicad_cli pcb render "${M3D[@]}" --side top --quality basic -w 1600 -h 1200 -o "$OUT/$PROJECT-top.png" "$PCB" || true
kicad_cli pcb render "${M3D[@]}" --side bottom --quality basic -w 1600 -h 1200 -o "$OUT/$PROJECT-bottom.png" "$PCB" || true
kicad_cli pcb render "${M3D[@]}" --side top --quality basic --rotate '-45,0,30' --zoom 0.9 -w 1600 -h 1200 -o "$OUT/$PROJECT-3d.png" "$PCB" || true
for side in F B; do
  kicad_cli pcb export svg --mode-single --fit-page-to-board --exclude-drawing-sheet \
    --layers "$side.Cu,$side.Silkscreen,$side.Fab,Edge.Cuts" -o "$OUT/images/$PROJECT-$side-copper.svg" "$PCB" || true
done

# Layer-by-layer SVGs (black on transparent, all the same page = board area) for the preview's layer view
rm -rf "$OUT/layers"; mkdir -p "$OUT/layers"
COPPER="$(grep -oE '\([0-9]+ "[^"]+\.Cu" (signal|power|mixed|jumper)' "$PCB" | cut -d'"' -f2 | paste -sd, -)"
LAYERS="${COPPER:-F.Cu,B.Cu},F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,F.Paste,B.Paste,F.Fab,B.Fab,Edge.Cuts"
kicad_cli pcb export svg --mode-multi --black-and-white --page-size-mode 2 --exclude-drawing-sheet \
  --layers "$LAYERS" -o "$OUT/layers/" "$PCB" || true

(cd "$FAB/gerbers" && zip -qr "../$PROJECT-gerbers.zip" .)
echo "Outputs in $OUT"
