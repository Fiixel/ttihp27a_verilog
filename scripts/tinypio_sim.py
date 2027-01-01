#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Interactive TinyPIO RTL simulator."""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGS = "version control divider status gpio inputs timing current isr osr x".split()
PINS = "cs_n sck mosi run step".split()
CLOCK_NS = 20  # test/console.v toggles clk every 10 ns
COMMANDS = {
    "read ADDR": """Read a register or program slot over SPI. DATA is the returned byte.
Use a register name or a numeric address (program slots 0x10..0x17).
  read version    # expect DATA 0x04
  read 0x10       # instruction at PC 0""",
    "write ADDR BYTE": """Write a byte (0..255) to a register or program slot over SPI.
Writable registers: control, divider, osr, x. Program slots: 0x10..0x17.
  write 0x10 0x21  # program DIR 1 at PC 0
  write control 1  # enable execution
  write control 5  # clear IRQ and keep execution enabled""",
    "spi COMMAND BYTE": """Send two raw SPI bytes, MSB first. Start with cs_n=1 and sck=0.
Set command bit 7 for writes. DATA is the second received byte.
Each spi, read or write advances 136 clocks, even while RUN is high.
  spi 0x00 0x00   # read VERSION
  spi 0x81 0x01   # write CONTROL""",
    "set PIN 0|1": """Change one input without advancing the clock. Other pins keep their levels.
  run           1 runs the enabled program, 0 allows single steps
  step          rising edge requests one execution tick with RUN low
  gpio0..gpio3  external levels, effective when the chip releases the pin
  cs_n          SPI chip select (0 selects the chip)
  sck, mosi     SPI clock and controller data
Inputs are synchronized. Advance time with tick, trace or wave.
  set gpio2 1   # drive GPIO2 high externally
  set run 1     # request continuous execution
  wave 32       # observe the next 32 clocks""",
    "gpio MASK": """Set all four external GPIO levels at once without advancing time.
Use 0..15. GPIO0 is the rightmost bit. Chip outputs override external levels.
  gpio 0b0101   # GPIO2 and GPIO0 high
  gpio 0        # all external levels low""",
    "tick [N]": """Advance system clocks and show the final state. Default is 1 clock.
  tick 4        # allow time for input synchronization""",
    "trace [N]": """Advance system clocks and print the state after each one. Default is 1.
  trace 8       # follow the PC and outputs for eight clocks""",
    "wave [N]": """Plot GPIO drivers and IRQ over the next 1..100000 clocks (default 32).
Each column is 20 ns. Z means released. The plot shows up to 64 clocks.
Timing uses the whole capture. Include at least two rising edges.
  wave 64       # inspect period, frequency and duty cycle""",
    "step [N]": """Pulse STEP N times (default 1). Start with RUN and STEP low.
Enable execution first. Each pulse takes 12 clocks and bypasses the divider.
WAIT and DELAY can consume execution ticks without advancing the PC.
  write control 1
  step 2""",
    "show": """Print the current state without advancing time.
GPIO shows pin levels, OE the driver enables, OUT the output latches
and EXT the external inputs. Bit 0 is on the right.""",
    "reset": """Reset the chip, clear program memory and restore input defaults.
The clock counter restarts and shows 6 after the reset sequence.""",
    "help [COMMAND]": """List commands or show syntax and examples for one command.
  help set
  help wave""",
    "quit": "End this simulation session. You can also use exit.",
}
TOPICS = {syntax.split()[0]: f"{syntax}\n{details}"
          for syntax, details in COMMANDS.items()}
TOPICS["exit"] = TOPICS["quit"]
HELP = "\n".join(f"{syntax:<19} {details.splitlines()[0]}"
                 for syntax, details in COMMANDS.items())
HELP += "\nRegisters: " + " ".join(REGS)
HELP += "\nUse decimal, 0x hex or 0b binary. Type help set for an example."


def number(value, limit=255):
    n = int(value, 0)
    if not 0 <= n <= limit:
        raise ValueError(f"expected 0..{limit}")
    return n


def waveform(samples):
    shapes = {"0": " ─", "1": "─ ", "Z": " Z", "01": "┌┘", "10": "┐└"}
    columns = [shapes.get(samples[i-1:i+1], shapes[level])
               for i, level in enumerate(samples)]
    return ["".join(row) for row in zip(*columns)]


def timing(samples):
    rises = [i for i in range(1, len(samples)) if samples[i-1:i+1] == "01"]
    periods = []
    for start, end in zip(rises, rises[1:]):
        cycle = samples[start:end]
        if "Z" not in cycle:
            periods.append((len(cycle), cycle.count("1")))
    if not periods:
        return "no complete rising-edge period"
    if len(set(periods)) > 1:
        lengths = [p for p, _ in periods]
        return (f"variable waveform: T={min(lengths)}..{max(lengths)} clocks, "
                f"{len(periods)} periods")
    ticks, high = periods[0]
    ns = ticks * CLOCK_NS
    return (f"T={ticks} clocks ({ns} ns)  f={1000/ns:.6g} MHz  "
            f"duty={100*high/ticks:.2f}%  high={high*CLOCK_NS} ns  "
            f"low={(ticks-high)*CLOCK_NS} ns  periods={len(periods)}")


class Console:
    def __init__(self, process):
        self.process = process
        self.reset()

    def reset(self):
        self.ui, self.external, self.time = 1, 0, 0
        self.tick(2, reset=True)
        self.tick(4)

    def tick(self, cycles, reset=False):
        print(int(not reset), self.ui, self.external, cycles,
              file=self.process.stdin, flush=True)
        response = self.process.stdout.readline()
        if not response:
            raise RuntimeError("vvp stopped unexpectedly")
        self.uo, self.out, self.oe, self.pads = (
            int(field, 16) for field in response.split())
        self.time += cycles

    def show(self):
        print(f"clk={self.time} ui={self.ui:05b} uo=0x{self.uo:02X} "
              f"IRQ={self.uo >> 7} PC={self.uo >> 4 & 7} "
              f"SAMPLE[3:1]={self.uo >> 1 & 7:03b} MISO={self.uo & 1} "
              f"GPIO={self.pads:04b} OE={self.oe:04b} OUT={self.out:04b} "
              f"EXT={self.external:04b}")

    def wave(self, count):
        if not count:
            raise ValueError("wave requires at least one clock")
        start = self.time + 1
        states = []
        for _ in range(count):
            self.tick(1)
            states.append((self.out, self.oe, self.uo >> 7))
        width = min(count, 64)
        print(f"clk {start}..{self.time} | first {width} clocks | "
              f"1 column = {CLOCK_NS} ns | Z = released")
        print("       " + "".join(str(i // 10) if i % 10 == 0 else " "
                                 for i in range(width)))
        print("       " + "".join(str(i % 10) for i in range(width)))
        for bit in range(5):
            name = f"GPIO{bit}" if bit < 4 else "IRQ"
            mask = 1 << bit
            samples = "".join(
                str(irq) if bit == 4 else
                "Z" if not oe & mask else "1" if out & mask else "0"
                for out, oe, irq in states)
            top, bottom = waveform(samples[:width])
            print(f"{name:<7}{top}\n       {bottom}")
            if "0" in samples and "1" in samples:
                print("       " + timing(samples))

    def spi(self, command, data):
        if self.ui & 3 != 1:
            raise ValueError("SPI requires cs_n=1 and sck=0")
        base = self.ui & ~7
        word = command << 8 | data
        rx = 0
        for bit in reversed(range(16)):
            self.ui = base | ((word >> bit & 1) << 2)
            self.tick(4)
            rx = rx << 1 | (self.uo & 1)
            self.ui |= 2
            self.tick(4)
        self.ui = base
        self.tick(4)
        self.ui |= 1
        self.tick(4)
        print(f"TX 0x{word:04X}  RX 0x{rx:04X}  DATA 0x{rx & 255:02X}")

    def execute(self, cmd, *args):
        if cmd == "help":
            if len(args) > 1:
                raise ValueError("usage: help [COMMAND]")
            if args and args[0] not in TOPICS:
                raise ValueError(f"unknown command '{args[0]}', type help to list commands")
            print(TOPICS[args[0]] if args else HELP)
            return
        if cmd == "reset" and not args:
            self.reset()
        elif cmd == "set" and len(args) == 2:
            pin, value = args
            level = number(value, 1)
            if pin in PINS:
                bit = PINS.index(pin)
                self.ui = (self.ui & ~(1 << bit)) | level << bit
            elif pin in ("gpio0", "gpio1", "gpio2", "gpio3"):
                bit = int(pin[-1])
                self.external = (self.external & ~(1 << bit)) | level << bit
            else:
                raise ValueError("unknown pin")
            self.tick(0)
        elif cmd == "gpio" and len(args) == 1:
            self.external = number(args[0], 15)
            self.tick(0)
        elif cmd == "wave" and len(args) <= 1:
            self.wave(number(args[0], 100000) if args else 32)
        elif cmd in ("tick", "trace", "step") and len(args) <= 1:
            count = number(args[0], 10000000) if args else 1
            if cmd == "tick":
                self.tick(count)
            elif cmd == "trace":
                for _ in range(count):
                    self.tick(1)
                    self.show()
                return
            else:
                if self.ui & 24:
                    raise ValueError("set run and step low first")
                for _ in range(count):
                    self.tick(4)
                    self.ui |= 16
                    self.tick(4)
                    self.ui &= ~16
                    self.tick(4)
        elif cmd == "spi" and len(args) == 2:
            self.spi(number(args[0]), number(args[1]))
        elif (cmd == "read" and len(args) == 1) or (cmd == "write" and len(args) == 2):
            addr = REGS.index(args[0]) if args[0] in REGS else number(args[0], 127)
            if cmd == "read":
                self.spi(addr, 0)
            else:
                self.spi(addr | 128, number(args[1]))
        elif cmd != "show" or args:
            raise ValueError("invalid command or arguments, type help")
        self.show()


def main():
    interactive = sys.stdin.isatty()
    if interactive:
        try:
            import readline  # Enables history and editing for input().
        except ImportError:
            pass
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / "sim"
        subprocess.run(["iverilog", "-g2012", "-Isrc", "-s", "console",
                        "-o", binary, "test/console.v", "src/project.v",
                        "src/tinypio_core.v", "src/tinypio_regs.v",
                        "src/tinypio_spi.v"], cwd=ROOT, check=True)
        with subprocess.Popen(["vvp", binary], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, text=True) as process:
            sim = Console(process)
            if interactive:
                print(HELP)
                sim.show()
            while True:
                try:
                    line = input("tinypio> " if interactive else "")
                except EOFError:
                    break
                words = line.partition("#")[0].lower().split()
                if words in (["quit"], ["exit"]):
                    break
                if words:
                    try:
                        sim.execute(*words)
                    except ValueError as error:
                        print(f"Error: {error}", file=sys.stderr)
                        if not interactive:
                            return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
