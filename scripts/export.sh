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
  --fields 'Value,Reference,Footprint,LCSC' \
  --labels 'Comment,Designator,Footprint,LCSC Part #' \
  --group-by 'LCSC,Value,Footprint' --ref-range-delimiter '' --exclude-dnp \
  -o "$FAB/$PROJECT-jlc-bom.csv" "$SCH"
python3 "$ROOT/scripts/jlc_cpl.py" "$FAB/$PROJECT-pos.csv" "$FAB/$PROJECT-jlc-cpl.csv"
kicad_cli pcb export step --subst-models --force -o "$OUT/$PROJECT.step" "$PCB" || echo "STEP export skipped (no outline or models yet)"
kicad_cli pcb render --side top --quality basic -w 1600 -h 1200 -o "$OUT/$PROJECT-top.png" "$PCB" || true
kicad_cli pcb render --side bottom --quality basic -w 1600 -h 1200 -o "$OUT/$PROJECT-bottom.png" "$PCB" || true

(cd "$FAB/gerbers" && zip -qr "../$PROJECT-gerbers.zip" .)
echo "Outputs in $OUT"
