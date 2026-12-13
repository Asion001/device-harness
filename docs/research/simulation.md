# Research: simulating circuits and firmware before building

Question: what can be checked in simulation before ordering a board, with which tools, and what
still has to be tested on the bench? Researched 2026-12-13.

**Short answer.** Simulate the parts of the design that are plain physics or plain code: passive
networks around ICs, input/output transients, thermal and energy budgets, and firmware logic
against fake chips. Do not expect to simulate the ICs themselves: most power and USB PD chips on
LCSC (Injoinic, Hynetek, Southchip, WCH, ...) ship no SPICE model, and even TI often gives only a
spreadsheet for its chargers. Their behaviour is tested on the bench, behind the safety gates.

## 1. What is worth simulating, and how

| What | Tool | Catches | Automated in CI |
|---|---|---|---|
| Resistor networks that set IC behaviour (feedback, VSET/ILIM, NTC/TS dividers, LED, ADC dividers) | ngspice DC sweep, or a Python formula with tolerance corners | wrong thresholds, a 1 % resistor that moves a trip point out of spec | yes, `make sim` |
| Hot-plug and unplug transients on connector rails (cable L, MLCC, TVS, damping) | ngspice transient | input peaks above an IC's absolute maximum | yes |
| Load steps and power-up order with behavioural sources for regulators | ngspice transient with ideal sources and switches | rail droop, reset glitches, back-powering | yes |
| Filters, op-amp stages, comparators with real vendor models | ngspice or LTspice with the vendor `.lib` | gain, bandwidth, stability | yes, when the model runs in ngspice |
| Switching converters with a vendor model | the vendor's tool (PSpice for TI, LTspice for ADI, WEBENCH) | loop stability, inductor ripple | no, GUI only; save plots in `docs/` |
| Thermal steady state and soak (cell, SSD, regulator) | lumped thermal RC network (SPICE or Python) | parts above their limit at full power | yes |
| Energy and runtime | Python model from datasheet efficiencies | capacity, runtime, charge time | yes, as a firmware or script test |
| Firmware logic: state machines, limits, protocol parsing | host unit tests (`pio test -e native`) with fake chip register maps | wrong decisions on fault inputs | yes, already in the template |
| Firmware on the real CPU with peripherals | an MCU emulator (Renode, QEMU, Wokwi) where the MCU is supported | start-up, interrupts, timing | depends on MCU |

## 2. SPICE tools

| Tool | Licence, platforms | Good for | Notes |
|---|---|---|---|
| **ngspice** | open source, Linux/macOS/Windows; `apt install ngspice` | everything here; batch mode for CI | Built into KiCad's schematic editor. Reads most PSpice/LTspice models. |
| **KiCad simulator** (eeschema) | built into KiCad 9 (ngspice inside) | interactive plots from the real schematic | `kicad-cli sch export netlist --format spice` exports a netlist (formats: kicadsexpr, kicadxml, cadstar, orcadpcb2, spice, spicemodel, pads, allegro). kicad-cli has no simulate command, so run ngspice on the export. Symbols need `Sim.*` fields for this. |
| **Qucs-S** | open source GUI | quick what-if circuits | front-end for ngspice and Xyce |
| **Xyce** (Sandia) | open source | very large or parallel runs | not needed at this size |
| **LTspice** (ADI) | free, Windows/macOS | ADI/Linear switchers with fast models | no Linux CLI; Wine works but is not CI-friendly |
| **QSPICE** (Qorvo) | free, Windows | mixed-signal with C++ blocks | Windows only |
| **PSpice for TI**, **TINA-TI** | free, Windows | TI parts that have a model | the only way to run encrypted TI models |
| **spicelib**, **PySpice/InSpice** (Python) | open source | driving ngspice/LTspice from scripts, sweeps, Monte Carlo | an option if `.control` blocks get too long |

Vendor models: check the IC's product page ("Design tools and simulation"). TI, ADI, onsemi,
Diodes, Nexperia and Vishay publish many; passives makers (Murata SimSurfing, TDK, Würth REDEXPERT)
publish capacitor and inductor models with DC-bias and ESR, which matter for transients.
Most LCSC-only parts publish none. When there is no model, model the **external behaviour from the
datasheet**: an ideal source with the datasheet's output impedance, a switch for an enable pin, a
comparator for a threshold, and say so in the testbench comment.

## 3. How the template runs simulations: `make sim`

- Testbenches are ngspice netlists in `sim/` (any `*.cir`, subfolders allowed). Each one runs its
  analyses in a `.control` block and prints results with `meas`.
- Limits are comment lines, so the file stays a plain netlist:
  `*@assert vpeak_5v < 22`, `*@assert t_hot between 40 50`, `*@report vpeak_20v`.
- `scripts/sim.py` runs each file with `ngspice -b`, checks every assertion, writes
  `output/sim/<name>.log` and `output/sim/summary.md`, and fails when a value is missing or out of
  limits. CI runs it in the `Simulation` job. `make all` runs it too.
- Every limit must come from a datasheet: put the page or table in the comment next to the assertion.
- Hand-written netlists, not the schematic export, are the default. They model the 3 to 10 parts
  that matter for one question, run in milliseconds, and do not need `Sim.*` fields on every symbol.
  Keep part values in sync with the schematic by hand, and name the reference designators in the
  comment (`R12 = RT1`). Once a design settles, a test can also export the schematic with kicad-cli
  and simulate a sub-sheet, if its symbols have models.
- The example `sim/example_usbc_hotplug.cir` shows why this is worth it: a 1 m cable (assumed
  1 uH, 0.1 ohm) into a 10 uF MLCC peaks at about 7.9 V on a compliant 5 V attach, but about 32 V
  when a 20 V bench supply is plugged in live, above the 22 V rating of many charger ICs. A 47 uF
  capacitor with 0.5 ohm in series brings it to about 22 V; only a TVS really clamps it.

## 4. Firmware without hardware

1. **Host unit tests (main tool).** Logic lives in `firmware/lib/app` and has no hardware calls.
   Write a small fake for each I2C chip: a register array plus the behaviour the datasheet
   describes (fault bits, ADC values, what a write changes). Tests then play scenarios: NTC hot,
   charger unplugged mid-charge, PD contract drops to 5 V, I2C NAK, watchdog expiry. This covers most
   of the safety logic and runs in CI in seconds.
2. **Emulators, if the MCU has one.** Wokwi supports AVR, ESP32 (Xtensa and RISC-V), STM32C031,
   STM32L031, STM32F103 and RP2040/RP2350, and has a CI runner (check its current licence terms). Renode (open source) covers many STM32, nRF and RISC-V boards, but its docs list no RV32E
   core and no WCH platform, so CH32V003 would need a custom platform. Wokwi lists no WCH chips.
   For a cheap WCH part, an emulator costs more than it gives; host tests are enough.
3. **Hardware in the loop, later.** A dev board plus a USB-I2C adapter emulating the chips is
   possible but only worth it once real boards exist.

## 5. What cannot be simulated (bench only)

- IC internals without a model: PD state machines, charger control loops, boost converters,
  protection timing of most LCSC power chips.
- USB PD negotiation with real chargers, phones and docks. Test with a PD analyser between the
  devices (ChargerLAB POWER-Z KM003C, FNIRSI FNB58, or Google's open-source Twinkie USB-PD sniffer
  with its sigrok decoder).
- Layout effects: switching-node ringing, ground bounce, EMI, high-speed signal integrity, real
  copper temperatures. KiCad has no SI/PI/thermal solver; openEMS and Elmer FEM exist but are a big
  effort for small boards. Follow the datasheet's layout guide and measure.
- Batteries: cell ageing, swelling, protection board behaviour. Bench only, with the safety rules.

## 6. Recommended workflow

1. While picking parts, check each IC's page for a SPICE model and note "model: yes/no, where" in
   `docs/decisions.md`.
2. For every resistor network that sets a threshold, write a testbench with nominal and tolerance
   corners, with the datasheet limit as `*@assert`.
3. For every connector rail, write a hot-plug testbench and compare the peak with the absolute
   maximum of the first IC on it.
4. For fault and safety behaviour, write firmware host tests with fake chips before the first board.
5. Everything left goes into the bring-up plan as bench tests, cheapest load first.

Sources: [KiCad 9 CLI reference](https://docs.kicad.org/9.0/en/cli/cli.html),
[kicad-cli netlist formats (source)](https://docs.kicad.org/doxygen/command__sch__export__netlist_8cpp_source.html),
[TI SLUAAL8 input spike and ringing suppression](https://ti.com/lit/pdf/sluaal8),
[PSpice for TI](https://ti.com/tool/pspice-for-ti),
[Wokwi supported hardware](https://docs.wokwi.com/getting-started/supported-hardware),
[Renode RISC-V CPU configuration](https://renode.readthedocs.io/en/latest/basic/configuring-a-risc-v-cpu.html),
[Twinkie USB-PD sniffer](https://www.chromium.org/chromium-os/developer-library/guides/hardware-schematics/twinkie),
[spicelib on PyPI](https://pypi.org/project/spicelib/).
