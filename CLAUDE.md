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
| `scripts/` | All checks and exports. CI calls these same scripts. |
| `output/` | Generated. Never commit. |

## Workflow for a new device
1. Fill `docs/requirements.md` with the user. Ask about anything that changes the design.
2. Pick parts; record each in `docs/decisions.md` with the reason. Prefer parts in stock at the chosen assembler (add `LCSC`/`MPN` fields to symbols).
3. Schematic: edit `hardware/board.kicad_sch`. Use net labels for every MCU pin and mirror them in `firmware/include/board.h` as `PIN_<NET>`.
4. Run `make erc` until clean.
5. Layout: board outline on `Edge.Cuts`, mounting holes as `MountingHole*` footprints. Then set `mechanical/params.py` to match.
6. Run `make drc` until clean, then `make export` to get Gerbers, BOM, CPL, STEP and renders.
7. Enclosure: adjust `params.py` (`COMPONENT_H`, `CUTOUTS` for connectors), run `make mech`. With `output/board.step` present it writes `output/mech/assembly.step` and fails on collisions.
8. Firmware: uncomment the target env in `platformio.ini` and add it to `default_envs`. Put logic in `lib/app` with tests in `test/`. Run `make fw-test fw`.
9. `make all` must pass before any PR. CI runs the same checks.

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

## Rules
- This repo is public. Before every commit run `python3 scripts/check_leaks.py` (and gitleaks if available). Never commit local paths, personal emails, credentials, or images with EXIF. Firmware secrets go in `firmware/include/secrets.h` (git-ignored), copied from `secrets.example.h`.
- Commit as the user's GitHub noreply address.
- Never commit `output/`, `.pio/`, KiCad backups or `*.kicad_prl`.
- Don't loosen `board.kicad_dru` rules or silence ERC/DRC violations to get green. Fix the design, or log why in `docs/decisions.md` and ask the user.
- Releases: tag `vX.Y` on main; CI attaches Gerbers, BOM, CPL, STEP, STL and firmware binaries.
