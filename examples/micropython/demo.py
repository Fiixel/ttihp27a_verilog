# SPDX-License-Identifier: Apache-2.0
from tinypio import TinyPIO

pio = TinyPIO()
pio.load([0x10, 0x21, 0x31, 0x62], divider=249)
pio.step()  # SET 0
pio.step()  # DIR 1
print("GPIO (expected 0x10)", hex(pio.read("gpio")))
pio.run()
