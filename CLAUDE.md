# Device harness: working rules for Claude

This repo designs a complete device as code: PCB (KiCad 9), enclosure (build123d → STL/STEP),
and MCU firmware (PlatformIO). It is a template: one repo per device.

## Layout
| Path | What |
|---|---|
| `docs/requirements.md` | The spec. Read it first; fill it in before designing anything. |
| `docs/decisions.md` | Log every non-obvious choice (part, MCU, rule, dimension). |
| `docs/datasheets/` | PDFs or links for every IC used. |
| `hardware/` | KiCad project `board.*`, design rules in `board.kicad_dru`. |
| `lib/` | Project symbols, footprints, 3D models. Referenced via `${KIPRJMOD}/../lib`. |
| `mechanical/params.py` | All mechanical dimensions. Board size and holes must match the PCB. |
| `mechanical/enclosure.py` | Parametric base + lid. Edit to add features. |
| `firmware/` | PlatformIO. Logic in `lib/app` (host-testable), HAL glue in `src/`, pins in `include/board.h`. |
| `sim/` | ngspice testbenches with datasheet limits (`*@assert`), run by `make sim`. |
| `scripts/` | All checks and exports. CI calls these same scripts. |
| `output/` | Generated. Never commit. |

## Workflow for a new device
1. Fill `docs/requirements.md` with the user. Ask about anything that changes the design.
2. Pick parts from the JLCPCB/LCSC catalogue (see "Parts" below), fetch and read their datasheets, and record each choice in `docs/decisions.md`.
3. Schematic: fill `LCSC`, `MPN`, `Datasheet` on every symbol. edit `hardware/board.kicad_sch`. Use net labels for every MCU pin and mirror them in `firmware/include/board.h` as `PIN_<NET>`.
4. Run `make erc` until clean. Write `sim/` testbenches for threshold networks and connector hot-plug, with limits from datasheets, and run `make sim` (see `docs/research/simulation.md`).
5. Layout: board outline on `Edge.Cuts`, mounting holes as `MountingHole*` footprints. Then set `mechanical/params.py` to match.
6. Run `make drc` until clean, then `make export` to get Gerbers, BOM, CPL, STEP and renders.
7. Enclosure: adjust `params.py` (`COMPONENT_H`, `CUTOUTS` for connectors), run `make mech`. With `output/board.step` present it writes `output/mech/assembly.step` and fails on collisions.
8. Firmware: uncomment the target env in `platformio.ini` and add it to `default_envs`. Put logic in `lib/app` with tests in `test/`. Run `make fw-test fw`.
9. `make preview` builds `output/preview/index.html` (3D, layers, schematic, parts and cost). Screenshot it for the user after design changes; CI attaches it to every run.
10. `make all` must pass before any PR. CI runs the same checks.

## Parts: real datasheets, buyable parts only
Every board is meant to be ordered from JLCPCB with assembly (PCBA), parts from LCSC.
- Only use parts that exist and are in stock at JLCPCB/LCSC. Find them on https://jlcpcb.com/parts
  (or the mirror https://jlcsearch.tscircuit.com). Prefer **basic** parts, then **preferred**; extended
  parts cost a setup fee per part type, so justify each one in `docs/decisions.md`.
- Every BOM symbol needs fields: `LCSC` (e.g. `C25804`), `MPN`, `Datasheet` (manufacturer PDF URL),
  and a footprint that matches the exact package in the datasheet. `make parts` enforces this and
  checks stock online; CI fails otherwise.
- Read the actual datasheet before using a part: run `make datasheets` and open the PDF in
  `docs/datasheets/`. Take pinouts, absolute max ratings, recommended layout, decoupling and
  reference circuits from it. Never from memory. Cite the page/section in `docs/decisions.md`
  for anything non-obvious (pin strapping, power sequencing, layout constraints).
- Parts JLCPCB can't place (big connectors, modules you hand-solder) set `LCSC` = `none` and still
  need `MPN` + `Datasheet`.
- Fab outputs for JLCPCB are in `output/fab/`: `*-gerbers.zip`, `*-jlc-bom.csv`, `*-jlc-cpl.csv`.
  `scripts/check_rotations.py` (CI, after the export) compares the CPL with JLCPCB's own footprints. For a new part run it
  with `--fetch`, and fix what it reports in `hardware/jlc_rotations.csv`.
- Default design rules in `board.kicad_dru` fit JLCPCB's standard 2-layer process.

## Editing KiCad files as text
- `.kicad_sch` / `.kicad_pcb` are S-expressions. Every symbol, footprint and wire needs a fresh unique `uuid`.
- After editing, always run ERC/DRC: the CLI parse is the real syntax check. If kicad-cli refuses to load a file, the edit is wrong.
- Footprint positions and Edge.Cuts are in mm, Y grows downward.
- Prefer KiCad's built-in libraries (`Device:R`, `Resistor_SMD:R_0603_1608Metric`, ...). Put anything custom in `lib/`, never in a global library.
- For large layout work (routing), suggest the user routes in the KiCad GUI or use an autorouter (Freerouting via DSN export); don't hand-write hundreds of track segments.

## Tools
- KiCad 9 `kicad-cli` (scripts fall back to the `kicad/kicad:9.0` Docker image).
- Python 3.12 with `pip install -r mechanical/requirements.txt`.
- `pip install platformio`.
- ngspice (`apt install ngspice`) for `make sim`.

## Rules
- This repo is public. Before every commit run `python3 scripts/check_leaks.py` (and gitleaks if available). Never commit local paths, personal emails, credentials, or images with EXIF. Firmware secrets go in `firmware/include/secrets.h` (git-ignored), copied from `secrets.example.h`.
- Commit as the user's GitHub noreply address.
- Never commit `output/`, `.pio/`, KiCad backups or `*.kicad_prl`.
- Don't loosen `board.kicad_dru` rules or silence ERC/DRC violations to get green. Fix the design, or log why in `docs/decisions.md` and ask the user.
- Releases: tag `vX.Y` on main; CI attaches Gerbers, BOM, CPL, STEP, STL and firmware binaries.
