# SPDX-License-Identifier: Apache-2.0
"""Instruction-level oracle. One tick consumes one synchronized GPIO value."""
from dataclasses import dataclass


@dataclass
class PIO:
    program: list[int]
    pc: int = 0
    pins: int = 0
    oe: int = 0
    sample: int = 0
    irq: bool = False
    delay: int = 0
    isr: int = 0
    osr: int = 0
    x: int = 0

    def blocked(self, gpio):
        op, a = divmod(self.program[self.pc], 16)
        return op == 4 and ((gpio >> (a % 4)) & 1) != ((a >> 2) & 1)

    def tick(self, gpio):
        if self.delay:
            self.delay -= 1
            return
        if self.blocked(gpio):
            return
        op, a = divmod(self.program[self.pc], 16)
        self.pc = (self.pc + 1) % 8
        mask = 1 << (a % 4)
        if op == 0:
            self.delay = a
        elif op == 1:
            self.pins = a
        elif op == 2:
            self.oe = a
        elif op == 3:
            self.pins ^= a
        elif op == 5:
            self.sample = gpio & a
            self.irq = True
        elif op == 6 or (op == 7 and gpio % 2 == a // 8):
            self.pc = a % 8
        elif op == 8:
            self.isr = (2 * self.isr + bool(gpio & mask)) % 256
        elif op == 9:
            self.pins = (self.pins & ~mask) | (mask if self.osr >= 128 else 0)
            self.osr = (2 * self.osr) % 256
        elif op == 10:
            self.x = a
        elif op == 11:
            self.x = (self.x - 1) % 256
            if self.x:
                self.pc = a % 8
        elif op == 12:
            self.irq = True

    def outputs(self):
        return (128 * self.irq + 16 * self.pc + (self.sample & 14), self.pins, self.oe)

    def halted_registers(self, gpio):
        stall = 16 if self.delay else 8 * self.blocked(gpio)
        return {
            3: 128 * self.irq + stall + self.pc,
            4: 16 * self.oe + self.pins,
            5: 16 * gpio + self.sample,
            6: self.delay,
            7: self.program[self.pc],
            8: self.isr,
            9: self.osr,
            10: self.x,
        }
