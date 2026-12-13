# Simulation testbenches

ngspice netlists, run by `make sim` (`scripts/sim.py`) locally and in CI.
How and why: [docs/research/simulation.md](../docs/research/simulation.md).

- One question per file: a threshold network, a hot-plug transient, a load step.
- Run analyses in a `.control` block and print results with `meas`.
- Limits as comment lines, each with its datasheet source:
  `*@assert name < 22`, `*@assert name between 40 50`, `*@report name` (info only).
- Name the schematic references that each element stands for (`R12 = RT1`) and keep values in sync.
- Install: `apt install ngspice` or `brew install ngspice`.

`example_usbc_hotplug.cir` is a template example; replace it with the device's own testbenches.
