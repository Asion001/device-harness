# Device harness

Template for designing a whole device as code, end to end, with Claude:

- **Hardware**: KiCad 9 project with scripted ERC, DRC and fabrication exports (Gerbers, drill, BOM, pick-and-place, STEP, renders)
- **Mechanical**: parametric enclosure in [build123d](https://github.com/gumyr/build123d), exported to STL and STEP, fit-checked against the PCB's 3D model
- **Firmware**: PlatformIO, any MCU (ESP32, RP2040, STM32, AVR, ...), with host-side unit tests
- **Cross-checks**: firmware pin names vs schematic nets, enclosure dimensions vs PCB outline and holes
- **CI**: all of the above on every push; tagged releases get every manufacturing file attached

Start a new device with **Use this template** on GitHub, then fill in `docs/requirements.md`.
See [CLAUDE.md](CLAUDE.md) for the full workflow.

## Quick start

```sh
pip install -r mechanical/requirements.txt platformio
make all      # ERC, DRC, exports, enclosure, firmware tests and build
```

| Command | Does |
|---|---|
| `make erc` / `make drc` | Schematic / layout checks |
| `make export` | Fab files into `output/fab/` |
| `make mech` | Enclosure STL/STEP into `output/mech/` |
| `make fw-test` / `make fw` | Firmware unit tests on host / build for targets |
