# TinyPIO testbench

Install Icarus Verilog and the Python dependencies in requirements.txt. Run these commands from the test directory.

To run the RTL simulation:

```sh
make -B
```

## Gate-level simulation

After hardening, activate the same virtual environment and export PDK and
PDK_ROOT as for the hardening run. From the test directory run

```sh
TOP_MODULE=$(cd .. && ./tt/tt_tool.py --pdk "$PDK" --print-top-module)
cp "../runs/wokwi/final/nl/$TOP_MODULE.nl.v" gate_level_netlist.v
make -B GATES=yes
```

The Makefile first looks for `$PDK_ROOT/$PDK/libs.ref`, then for a single
matching release under `$PDK_ROOT/ciel/ihp-sg13/versions/`. If several
releases match, pass `PDK_ROOT=/path/to/versions/<release-id>` to make,
choosing the release used for hardening.

For ihp-sg13cmos5l the Makefile selects the cell model by Icarus version.
Check the first line of the build log to see the selected mode.

| Simulator | IHP_ZERO_DELAY | Cell model |
| --- | --- | --- |
| Icarus 12 | yes | Local copy with delayed inputs connected directly to the corresponding pins |
| Tiny Tapeout Icarus 13 (GitHub gl_test) | no | Original PDK model |

The Tiny Tapeout build of Icarus 13 already handles delayed inputs. Applying
the Icarus 12 workaround there can produce port coercion warnings and unknown
outputs at reset. Other versions default to the original model. Override
with `IHP_ZERO_DELAY=yes` or `IHP_ZERO_DELAY=no` when testing a different
build. Each version and mode has a separate build directory under
`sim_build/gl/`. The installed PDK is unchanged. Use post-route static timing
analysis for timing verification.

If you wish to save the waveform in VCD format instead of FST format, edit tb.v to use `$dumpfile("tb.vcd");` and then run:

```sh
make -B FST=
```

This will generate `tb.vcd` instead of `tb.fst`.

## How to view the waveform file

Using GTKWave

```sh
gtkwave tb.fst tb.gtkw
```

Using Surfer

```sh
surfer tb.fst
```

## Verification scope

Run RTL and gate simulations sequentially because they share results.xml and
tb.fst. The tests use only top-level signals and SPI reads. The same checks
apply to both builds.

| Test group | Checks |
| --- | --- |
| Instruction space | All 256 instruction bytes, both polarities of conditional branches, blocked and released WAIT, delay duration, counter branch outcomes and reserved opcodes |
| Random programs | 32 programs with seed 0x71004, 256 execution-window clocks each, two synchronizer clocks, cycle comparisons on all three output buses, then SPI registers 03 through 0A |
| SAMPLE | Every mask paired with every four-bit input value |
| SPI | All 256 command bytes, truncated and oversized frames, error clearing, readback at several SCK periods including the specified minimum |
| Control | All divider settings, RUN, STEP, restart, reset during partial writes with delay or WAIT active |
| Concurrency | Live SPI while GPIO toggles, same-edge writes to OSR, X and program memory, IRQ acknowledgement coincident with IRQ assertion |
| Serial | Full-duplex transfer, loopback and counter wraparound |

The instruction oracle in pio_model.py advances once per execution tick.
The cocotb driver handles clock division and synchronization separately.
For a focused run, use e.g. `make -B COCOTB_TEST_FILTER=test_random_programs`.
The enumerated inputs do not cover every combination of internal state and
timing. Digital simulation cannot validate metastability or board-level timing.

## Formal and code coverage

Activate the test environment and run these targets from test/. The formal
target requires Yosys (tested with 0.71). Coverage also uses Icarus, cocotb,
g++ with C++20 and Verilator 5.054. When Verilator is absent, the generator
uses Docker with the local LibreLane image specified by LIBRELANE_TAG
(default 3.1.0.dev8). The container runs offline and only generates C++
and runtime headers. Compilation and execution take place on the host.

```sh
make equivalence
make formal
make coverage
```

The coverage target includes the formal target. It runs the RTL tests,
records each rising edge, replays the inputs on the instrumented Verilator
model and checks all output buses after every edge. It fails on mismatches
or missed points other than the constants below. Run the gate tests separately.

### Formal scope

Run `make equivalence` to compare the four RTL modules with the frozen
V0.4 source in verification/v04_reference.v. The reference is outside src/
and is only used for this proof. Yosys checks equality after one synchronous
reset edge from arbitrary initial states. It then checks the flattened
design using equiv_simple and temporal induction. The proof fails if any
comparison point remains unproven. See sim_build/formal/equivalence.log.
Both `make formal` and `make coverage` include this comparison.

The single-transition check adds verification/properties.vh to a generated
flattened copy of the four modules. It restores the local names of internal
signals referenced by the assertions. Yosys lowers the clocked checks and moves the assertion
checks before their sampling registers. SAT checks the second time point
against the first, which supplies the previous state for $past. The starting
state and binary inputs are unconstrained. Each property therefore covers
an arbitrary single transition, including transitions from unreachable states.

Checks include the instruction effects, reset and restart, clock enable,
synchronizer stages, SPI frame handling, memory isolation, register reads,
write priorities, IRQ, and the constant outputs. This does not establish
eventual progress, analog timing or correctness of every multi-cycle protocol.
See sim_build/formal/proof.log. A failed proof can generate failure.vcd.

### Multi-cycle SPI proofs

Run `make formal-spi` to check only the pin-level SPI transactions. Both
`make formal` and `make coverage` include them. Allow about 5 GiB of free
memory for the largest SAT instance. Each scenario starts with a synchronous
reset, four idle clocks and mode 0 transfers with four clocks per SCK half
period. The external master in verification/spi_formal.v checks the output
pins without looking inside the DUT. GPIO input levels may change every clock.

| Proof | Samples including reset | Property |
| --- | ---: | --- |
| ROUNDTRIP | 277 | Write any byte to any of eight slots and read it back in the next frame with minimum CS spacing. |
| LIVE | 277 | Enable the reset program, vary RUN onset over eight phases, then read STATUS or INPUTS. Check PC every clock and the complete MISO snapshot even when inputs change during the reply. |
| LENGTH | 533 | Send 0 through 31 SCK pulses for a program write. Read STATUS and the addressed slot in two subsequent frames. Exactly 16 pulses must store the byte. All other lengths must set ERROR and leave that slot at its reset value. |

The final SAT target requires the last cycle, correct readback and no earlier
monitor failure. The harness has no input assumptions. These are bounded
proofs for the listed schedules. Other clock ratios, arbitrary inter-frame
pauses, reset during a transfer and arbitrary running programs are outside
these three proofs. See sim_build/formal/{ROUNDTRIP,LIVE,LENGTH}.log.
On failure Yosys writes the corresponding VCD counterexample.

### Verilator results for V0.4.1

The denominator counts instrumented points across the four RTL files. Each point is identified by file and source location.
A hit means at least one observation. See sim_build/coverage/report.txt for
per-point counts and coverage.dat for the raw Verilator output.

| Metric | Raw | Excluding proven constants |
| --- | --- | --- |
| Line | 44/44 | 44/44 |
| Branch | 40/40 | 40/40 |
| Expression | 106/107 | 106/106 |
| Toggle | 956/972 | 956/956 |

The eight bits uio_out[7:4] and uio_oe[7:4] are tied low, so neither
transition is possible. The reduction AND driving _unused includes a literal
zero and can never be true. The formal checks assert these constants.
No other points are excluded. This measures RTL code coverage, not path
coverage or exhaustive combinations of program, input and state.
