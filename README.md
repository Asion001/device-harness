# Device harness

Template for designing a whole device as code, end to end, with Claude:

- **Hardware**: KiCad 9 project with scripted ERC, DRC and fabrication exports (Gerbers, drill, BOM, pick-and-place, STEP, renders)
- **Mechanical**: parametric enclosure in [build123d](https://github.com/gumyr/build123d), exported to STL and STEP, fit-checked against the PCB's 3D model
- **Firmware**: PlatformIO, any MCU (ESP32, RP2040, STM32, AVR, ...), with host-side unit tests
- **Real parts**: every part needs an LCSC number and a datasheet link, stock is checked online, and JLCPCB-ready BOM and CPL files are exported for assembly
- **Simulation**: ngspice testbenches with datasheet limits as assertions (`make sim`), for hot-plug transients, threshold networks and other checks before ordering a board
- **Cross-checks**: firmware pin names vs schematic nets, enclosure dimensions vs PCB outline and holes
- **Leak checks**: gitleaks over full history, plus a scan for local paths, personal emails, CAD/image metadata and hard-coded firmware credentials, in CI and as pre-commit hooks
- **CI**: all of the above on every push; tagged releases get every manufacturing file attached

Start a new device with **Use this template** on GitHub, then fill in `docs/requirements.md`.
See [CLAUDE.md](CLAUDE.md) for the full workflow.

## Quick start

```sh
pip install -r mechanical/requirements.txt platformio pre-commit
# plus ngspice: apt install ngspice / brew install ngspice
pre-commit install   # leak checks + cross-checks on every commit
make all      # ERC, DRC, exports, enclosure, firmware tests and build
```

| Command | Does |
|---|---|
| `make erc` / `make drc` | Schematic / layout checks |
| `make parts` | Check every part is real and in stock at JLCPCB (its assembly stock, not the LCSC shop), write `docs/parts.md` with prices and photos |
| `make datasheets` | Download all linked datasheets to `docs/datasheets/` |
| `make export` | Fab files into `output/fab/`, including JLCPCB BOM and CPL |
| `make sim` | Run ngspice testbenches in `sim/` and check their limits |
| `make mech` | Enclosure STL/STEP into `output/mech/` |
| `make preview` | One-page project preview in `output/preview/index.html`: interactive 3D (board with parts, enclosure, explode), layer-by-layer board, schematic, parts and cost. Run after `make export mech` |
| `make fw-test` / `make fw` | Firmware unit tests on host / build for targets |

## Preview in CI

Every CI run builds the preview page and attaches it, unzipped, as `<repo>-preview.html`: the link in the run's summary opens it directly.
On a public repo, pushes to `main` also publish it to GitHub Pages; turn that on once in Settings > Pages > Source: **GitHub Actions**.
A Pages site is public even for a private repo, so private repos skip it unless you set the repository variable `PREVIEW_PAGES=true`.

KiCad's CI image has no 3D part library, so `scripts/export.sh` downloads just the STEP models the board uses
(`scripts/fetch_3dmodels.py`, cached in `.cache/`). Footprints whose model is missing from KiCad's library show without a body.

## License

The template itself is [MIT](LICENSE). Devices you build from it can use any license you like; for open hardware, consider [CERN-OHL-S/W/P](https://ohwr.org/cern_ohl_s_v2.txt) for the board and enclosure files.
