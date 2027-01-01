# SPDX-License-Identifier: Apache-2.0
"""TinyPIO v0.4.x for the Tiny Tapeout MicroPython SDK."""
from time import sleep_us

REGS = "version control divider status gpio inputs timing current isr osr x".split()


def reset(tt):
    """Reset the selected TinyPIO with the project clock running."""
    tt.uio_oe_pico.value = 0
    tt.reset_project(True)
    tt.ui_in.value = 1  # CS high, SCK, MOSI, RUN and STEP low
    sleep_us(5)
    tt.reset_project(False)
    sleep_us(5)


def select():
    """Select TinyPIO on the demo board and return the initialized board."""
    from ttboard.demoboard import DemoBoard
    from ttboard.mode import RPMode

    tt = DemoBoard.get()
    tt.mode = RPMode.ASIC_RP_CONTROL
    tt.uio_oe_pico.value = 0
    tt.shuttle.tt_um_fixel_tinypio.enable()
    tt.clock_project_stop()
    tt.clock_project_PWM(1_000_000)  # synchronous reset and SPI require clk
    reset(tt)
    return tt


def _address(reg):
    if isinstance(reg, str):
        return REGS.index(reg.lower())
    if isinstance(reg, int) and (0 <= reg < len(REGS) or 16 <= reg <= 23):
        return reg
    raise ValueError("invalid register")


def _byte(value):
    if not isinstance(value, int) or not 0 <= value <= 255:
        raise ValueError("expected byte")
    return value


class TinyPIO:
    def __init__(self, tt=None):
        """Select automatically or reset an already selected, clocked board."""
        if tt is None:
            tt = select()
        else:
            reset(tt)
        self.tt = tt
        self._run = 0
        if self.read("version") != 4:
            raise OSError("TinyPIO VERSION != 0x04, check project, clock and DIP switches")

    def _drive(self, pins):
        self.tt.ui_in.value = self._run | pins
        sleep_us(5)  # >= four clocks at 1 MHz or faster

    def _spi(self, command, data):
        word = (command << 8) | data
        result = 0
        try:
            for bit in range(15, -1, -1):
                mosi = ((word >> bit) & 1) << 2
                self._drive(mosi)
                self._drive(mosi | 2)
                if bit < 8 and command < 128:
                    result = (result << 1) | (int(self.tt.uo_out.value) & 1)
            self._drive(mosi)
        finally:
            self._drive(1)
        return result

    def read(self, reg):
        return self._spi(_address(reg), 0)

    def write(self, reg, value):
        addr = _address(reg)
        if addr < 16 and addr not in (1, 2, 9, 10):
            raise ValueError("read-only register")
        self._spi(0x80 | addr, _byte(value))

    def halt(self):
        self._run = 0
        self._drive(1)

    def run(self):
        self.write("control", 1)
        self._run = 8
        self._drive(1)

    def step(self):
        """Halt, enable and advance one tick, including WAIT or delay ticks."""
        self.halt()
        self.write("control", 1)
        self._drive(17)
        self._drive(1)

    def clear_irq(self):
        self.write("control", (self.read("control") & 1) | 4)

    def load(self, program, divider=0):
        """Restart, upload and verify. Leave enabled with RUN low."""
        words = [_byte(word) for word in program]
        if not 1 <= len(words) <= 8:
            raise ValueError("expected 1..8 instructions")
        _byte(divider)
        words += [0] * (8 - len(words))
        self.halt()
        self.write("control", 0x0a)  # disable, restart, clear ERROR
        self.write("divider", divider)
        for i, word in enumerate(words):
            self.write(16 + i, word)
            if self.read(16 + i) != word:
                raise OSError("program readback failed at slot %d" % i)
        if self.read("divider") != divider or self.read("status") & 0x40:
            raise OSError("TinyPIO configuration failed")
        self.write("control", 1)
