![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/test/badge.svg) ![](../../workflows/fpga/badge.svg)

# TinyPIO v0.4.1 for Tiny Tapeout

Read and write registers and eight program slots using [SPI mode 0](docs/info.md#spi-programming). See the [Arduino example](examples/TinyPIO/TinyPIO.ino) for a square wave on GPIO0.

Version 0.4.1 preserves the V0.4 pins, instruction set and SPI interface.
The VERSION register still reads 0x04.

## MicroPython on the Tiny Tapeout demo board

Use the [Tiny Tapeout MicroPython firmware](https://tinytapeout.com/guides/get-started-demoboard/)
with a shuttle index containing `tt_um_fixel_tinypio`. Turn off the input
DIP switches and disconnect external drivers from UI and UIO0.
Copy [tinypio.py](examples/micropython/tinypio.py) and
[demo.py](examples/micropython/demo.py) to the board's filesystem root.
At the REPL run `exec(open("demo.py").read())`.

The demo resets TinyPIO, starts with GPIO0 low and prints a GPIO register
value of `0x10`. Expect a 1 kHz square wave on UIO0 with a 1 MHz project
clock, 250 clocks per tick and four ticks per period. Try these commands
in the same REPL session.

```python
pio.halt()                   # retains output levels and directions
pio.step()                   # one tick, independent of divider
print(pio.read("status") & 7)  # PC
pio.write("divider", 124)
pio.run()                    # 2 kHz
pio.halt()
pio.write("control", 2)      # disable and release GPIOs
```

`TinyPIO()` calls `select()` to configure the board, start a 1 MHz clock
and reset the chip. Access the board via `pio.tt`. For manual setup,
`select()` returns the initialized DemoBoard. Passing an existing board
to `TinyPIO(tt)` resets it again and needs a running project clock of at least 1 MHz. It takes
over all UI pins for software SPI and execution control, releases the
board's UIO drivers and resets program memory. `pio.load(words, divider=0)`
accepts 1–8 encoded bytes, pads unused slots with DELAY 0, verifies the
upload and leaves RUN low. Use [register names](docs/info.md#register-map)
or numeric addresses, including 0x10–0x17 for program slots.
Use `pio.clear_irq()` to acknowledge IRQ while preserving enable.
Run `python3 test/check_micropython.py` on a host with Icarus Verilog
to test the driver against the RTL.

## Interactive RTL simulator

Run `python3 scripts/tinypio_sim.py` with Python 3 and Icarus Verilog
(`iverilog` and `vvp`) on PATH. The console starts after reset.
Use ↑ and ↓ to browse and edit commands from the current session.
Type `help` for an overview or `help set`, `help wave` or `help write` for command details and examples.
Try these commands interactively or pipe a text file into the same command.

```text
read version       # DATA 0x04
write 0x10 0x11    # SET 1
write 0x11 0x21    # DIR 1
write 0x12 0x5f    # SAMPLE all four pins
write control 1
set gpio2 1
step 3
read inputs        # DATA 0x55
set run 1
trace 8
quit
```

Time pauses at the prompt. `set` and `gpio` change inputs immediately.
Use `tick N` to advance system clocks or `trace N` to see each cycle.
Each SPI transfer advances 136 clocks, including while RUN is high.
`spi 0x00 0x00` sends two raw bytes. `help` lists commands and register names.

Bit 0 is on the right. GPIO shows the pin levels. Where OE is set,
the chip drives OUT and reads it back. Other pins use EXT (default zero).
The simulator does not model electrical contention. Run
`python3 test/check_console.py` to check the example.

### Display a square wave

```text
reset
write 0x10 0x21  # DIR 1
write 0x11 0x31  # TOGGLE 1
write 0x12 0x61  # JMP 1
write control 1
set run 1
wave 32
```

`wave N` advances the simulation by N clocks (default 32, maximum 100000).
The diagram shows the first 64 clocks at most, one column per 20 ns at
50 MHz. Z marks a released GPIO driver. Measurements use the whole capture
and count complete periods between rising edges while the output is driven.
This example produces 12.5 MHz on GPIO0 with an 80 ns period and 50% duty
cycle. Increase N if the capture contains fewer than two rising edges.

## Final layout and placement

TinyPIO v0.4.1 fits in one 1×1 Tiny Tapeout tile on IHP SG13CMOS5L.
After routing, 1,674 standard cells occupy 91.96% of the core area.
This figure excludes the 641 filler cells that occupy the remaining gaps.

[**Open the interactive 3D GDS viewer**][viewer]

[![KLayout rendering of the final TinyPIO v0.4.1 layout showing standard-cell rows and metal routing](docs/tinypio-layout.png)][viewer]

[viewer]: https://fiixel.github.io/ttihp27a_verilog/

| Placement metric | Final result |
| --- | ---: |
| Tile dimensions | 202.08 × 154.98 µm |
| Core dimensions | 196.32 × 147.42 µm |
| Core area | 28,941.5 µm² |
| Standard-cell area | 26,613.6 µm² |
| Placement rows | 39 |
| Flip-flops | 182 |
| Total instances including fillers | 2,315 |

## RTL organization

| File | Responsibility |
| --- | --- |
| [project.v](src/project.v) | Tiny Tapeout ports, input synchronizers and module connections |
| [tinypio_spi.v](src/tinypio_spi.v) | Mode 0 shift registers, frame length and MISO timing |
| [tinypio_regs.v](src/tinypio_regs.v) | Address decoding, program memory, control and status |
| [tinypio_core.v](src/tinypio_core.v) | Execution, clock divider, GPIO, IRQ and data registers |
| [tinypio_defs.vh](src/tinypio_defs.vh) | Shared opcode and register constants |

All modules use the system clock. SPI provides a one-cycle finish signal
on synchronized CS deassertion. The register block checks the frame length
and decodes writes on that edge. The core sees the old instruction and
operands during a simultaneous write, as in V0.4.

## What is Tiny Tapeout?

Tiny Tapeout is an educational project that aims to make it easier and cheaper than ever to get your digital and analog designs manufactured on a real chip.

To learn more and get started, visit https://tinytapeout.com.

## Local development

Run these Bash commands from the **repository root**. They follow the
[Tiny Tapeout local hardening guide](https://tinytapeout.com/guides/local-hardening/)
for **IHP SG13CMOS5L**. If the tools are installed, skip to
[Activate the environment](#activate-the-environment).

### One-time setup

Hardening requires Python 3.11 or newer and a running Docker engine.
The RTL tests use GNU Make and Icarus Verilog. Formal checks require
Yosys, and coverage also needs a C++20 compiler and Verilator or the
LibreLane Docker image. See [test prerequisites](test/README.md).

The [ttihp27a action](https://github.com/TinyTapeout/tt-gds-action/blob/ttihp27a/action.yml)
currently defaults to LibreLane **3.1.0**. The guide's IHP example and this
repository's [var.sh](var.sh) use **3.1.0.dev8**, the version used for the
layout shown above. The setup below follows the shuttle action. To reproduce
the published local build, see the version notes below.

```bash
git clone https://github.com/TinyTapeout/tt-support-tools tt
mkdir -p ~/ttsetup
python3 -m venv ~/ttsetup/venv
source ~/ttsetup/venv/bin/activate
python -m pip install -r tt/requirements.txt
source ./var.sh
export LIBRELANE_TAG=3.1.0
python -m pip install "librelane==$LIBRELANE_TAG"
python -m pip install -r test/requirements.txt
```

LibreLane selects the PDK revision during hardening. For a different shuttle,
check the action referenced by [gds.yaml](.github/workflows/gds.yaml)
before choosing the LibreLane version. To reproduce the V0.4.1 local run
in a fresh environment, check out the following revision immediately after
cloning the tools and omit the `export LIBRELANE_TAG=3.1.0` override above.

```bash
git -C tt checkout 18d837117bb87eb958fb0bd8702b498aed1652f7
```

### Activate the environment

Run this in each new terminal. The last export keeps the coverage image
tag aligned with the LibreLane version installed in the active environment.

```bash
source ~/ttsetup/venv/bin/activate
source ./var.sh
export LIBRELANE_TAG="$(python -c 'from importlib.metadata import version; print(version("librelane"))')"
./tt/tt_tool.py --pdk "$PDK" --print-top-module
```

### Test the RTL and measure coverage

The targets below are specific to TinyPIO. For the standard RTL test,
`make -C test -B` is equivalent to running `make -B` inside `test/`.

For the full pre-layout verification suite, run the following command.
It includes the V0.4 equivalence check, single-cycle assertions, multi-cycle
SPI proofs, cocotb RTL tests and Verilator coverage.

```bash
make -C test coverage
```

For faster iteration, run individual checks as needed.

```bash
make -C test -B                                      # All RTL tests
make -C test -B COCOTB_TEST_FILTER=test_loopback    # One RTL test
make -C test equivalence                            # Compare with V0.4
make -C test formal-spi                             # Multi-cycle SPI proofs
make -C test formal                                 # All formal checks
gtkwave test/tb.fst test/tb.gtkw                    # Inspect the latest simulation
```

See [verification details](test/README.md) for proof scope, prerequisites
and coverage reports. Run simulations sequentially because they share
`test/results.xml` and `test/tb.fst`.

### Harden the design

**Hardening replaces `runs/wokwi/`.** This sequence preserves an existing
run under a timestamped name before starting synthesis, placement and routing.
Regenerate the configuration after changing the tile size or RTL source list.
The block below does this on every run.

```bash
(
  set -e
  ./tt/tt_tool.py --pdk "$PDK" --create-user-config
  if [ -d runs/wokwi ]; then
    mv -T runs/wokwi "runs/wokwi-$(date +%Y%m%d-%H%M%S)"
  fi
  ./tt/tt_tool.py --pdk "$PDK" --harden
  ./tt/tt_tool.py --pdk "$PDK" --print-warnings
)
```

### Test the final gate-level netlist

Use the IHP unpowered netlist (`nl`). Refresh it after each successful run. The Makefile
selects the appropriate cell model for Icarus 12 or Tiny Tapeout Icarus 13.

```bash
(
  set -e
  TOP_MODULE=$(./tt/tt_tool.py --pdk "$PDK" --print-top-module)
  cp "runs/wokwi/final/nl/$TOP_MODULE.nl.v" test/gate_level_netlist.v
  make -C test -B GATES=yes
  python -m cocotb_tools.check_results test/results.xml
)
```

If the cell models cannot be found, list the installed PDKs and enable
the revision recorded by the hardening run. The TinyPIO Makefile also
finds a single matching Ciel installation automatically.

```bash
ciel ls
PDK_VERSION=$(python -c 'import json; print(json.load(open("runs/wokwi/pdk.json"))["PDK_VERSION"])')
ciel enable --pdk-family ihp-sg13 "$PDK_VERSION"
```

### Inspect area, timing and layout

`--print-stats` reports global placement utilization. Use the final metrics
below to compare against the [layout table](#final-layout-and-placement).

```bash
./tt/tt_tool.py --pdk "$PDK" --print-stats
python - <<'PY'
import json
from pathlib import Path

m = json.loads(Path("runs/wokwi/final/metrics.json").read_text())
print(f"Final utilization: {m['design__instance__utilization']:.2%}")
print(f"Standard-cell area: {m['design__instance__area__stdcell']:,.1f} µm²")
print(f"Setup slack: {m['timing__setup__ws']:.3f} ns")
print(f"Hold slack: {m['timing__hold__ws']:.3f} ns")
PY
```

On a desktop with GUI support, open the hardened layout in either tool.

```bash
./tt/tt_tool.py --pdk "$PDK" --open-in-klayout
./tt/tt_tool.py --pdk "$PDK" --open-in-openroad
```

### Generate documentation and release files

The datasheet uses [docs/info.md](docs/info.md) and [info.yaml](info.yaml).
The layout renders and submission package require a completed hardening run.
For PDF export, put Pandoc and Typst on your PATH (tested with Pandoc
3.7.0.2 and Typst 0.14.2). For PNG export on Ubuntu or Debian, install
the tools recommended by Tiny Tapeout once.

```bash
sudo apt install librsvg2-bin pngquant
```

```bash
./tt/tt_tool.py --pdk "$PDK" --check-docs
./tt/tt_tool.py --pdk "$PDK" --create-pdf    # datasheet.pdf
./tt/tt_tool.py --pdk "$PDK" --create-svg    # gds_render.svg
./tt/tt_tool.py --pdk "$PDK" --create-png    # gds_render.png
```

To refresh the image embedded in this README and rebuild the local submission
package, run the following commands. The last command replaces
`tt_submission/` and does not upload the design.

```bash
TOP_MODULE=$(./tt/tt_tool.py --pdk "$PDK" --print-top-module)
cp "runs/wokwi/final/render/$TOP_MODULE.png" docs/tinypio-layout.png
./tt/tt_tool.py --pdk "$PDK" --create-tt-submission
```

## Enable GitHub actions to build the results page

- [Enabling GitHub Pages](https://tinytapeout.com/faq/#my-github-action-is-failing-on-the-pages-part)

## Resources

- [FAQ](https://tinytapeout.com/faq/)
- [Digital design lessons](https://tinytapeout.com/digital_design/)
- [Learn how semiconductors work](https://tinytapeout.com/siliwiz/)
- [Join the community](https://tinytapeout.com/discord)
- [Build your design locally](https://www.tinytapeout.com/guides/local-hardening/)

## What next?

- [Submit your design to the next shuttle](https://app.tinytapeout.com/).
- Edit [this README](README.md) and explain your design, how it works, and how to test it.
- Share your project on your social network of choice:
  - LinkedIn [#tinytapeout](https://www.linkedin.com/search/results/content/?keywords=%23tinytapeout) [@TinyTapeout](https://www.linkedin.com/company/100708654/)
  - Mastodon [#tinytapeout](https://chaos.social/tags/tinytapeout) [@matthewvenn](https://chaos.social/@matthewvenn)
  - X (formerly Twitter) [#tinytapeout](https://twitter.com/hashtag/tinytapeout) [@tinytapeout](https://twitter.com/tinytapeout)
  - Bluesky [@tinytapeout.com](https://bsky.app/profile/tinytapeout.com)
