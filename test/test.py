# SPDX-License-Identifier: Apache-2.0
import random

from pio_model import PIO
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, RisingEdge, Timer

CS_N, SCK, MOSI, RUN, STEP = 1, 2, 4, 8, 16


async def cycles(dut, count=1):
    await ClockCycles(dut.clk, count, RisingEdge)
    await FallingEdge(dut.clk)


def check(dut, status=0, pins=0, oe=0):
    assert dut.uo_out.value == status
    assert dut.uio_out.value == pins
    assert dut.uio_oe.value == oe


async def setup(dut):
    dut.ena.value = 1
    dut.ui_in.value = CS_N
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    cocotb.start_soon(Clock(dut.clk, 20, unit="ns").start(start_high=False))
    await cycles(dut, 4)
    check(dut)
    dut.rst_n.value = 1
    await cycles(dut, 4)


async def spi(dut, command, value=0, run=False, bits=16, half_ns=83, step_at_commit=False):
    control = RUN if run else 0
    dut.ui_in.value = control
    await Timer(half_ns, unit="ns")
    reply = 0
    frame = (command << 8) | value
    for i in range(bits):
        data = control | (MOSI if frame & (0x8000 >> i) else 0)
        dut.ui_in.value = data
        await Timer(half_ns, unit="ns")
        reply = (reply << 1) | (int(dut.uo_out.value) & 1)
        dut.ui_in.value = data | SCK
        await Timer(half_ns, unit="ns")
    dut.ui_in.value = control
    await Timer(half_ns, unit="ns")
    dut.ui_in.value = CS_N | control | (STEP if step_at_commit else 0)
    await cycles(dut, 5)
    return reply


async def upload(dut, program, run=True):
    await spi(dut, 0x81, 2)
    for i, word in enumerate(program):
        await spi(dut, 0x90 + i, word)
    await spi(dut, 0x81, 1)
    if run:
        dut.ui_in.value = CS_N | RUN
        await cycles(dut, 2)


@cocotb.test()
async def test_tinypio(dut):
    await setup(dut)
    await upload(dut, [0x12, 0x22, 0x02, 0x32, 0x44, 0x55, 0x79, 0x60])
    await cycles(dut)
    check(dut, 0x10, 2)
    for status in [0x20, 0x30, 0x30, 0x30]:
        await cycles(dut)
        check(dut, status, 2, 2)
    await cycles(dut)
    check(dut, 0x40, 0, 2)
    dut.uio_in.value = 13
    for status in [0x40, 0x40, 0x50, 0xE4, 0x94]:
        await cycles(dut)
        check(dut, status, 0, 2)
    dut.uio_in.value = 0
    await upload(dut, [0x79, 0x60] + [0] * 6)
    await cycles(dut)
    check(dut, 0x10)
    await cycles(dut)
    check(dut)
    await upload(dut, [0] * 8)
    for i in range(1, 9):
        await cycles(dut)
        check(dut, (i % 8) << 4)


async def single_step(dut):
    dut.ui_in.value = CS_N | STEP
    await cycles(dut, 8)
    dut.ui_in.value = CS_N
    await cycles(dut, 4)


@cocotb.test()
async def test_debug(dut):
    await setup(dut)
    dut.uio_in.value = 11
    await upload(dut, [0x14, 0x24, 0x5F, 0x02, 0x34, 0x60, 0, 0], run=False)
    await cycles(dut, 10)
    check(dut)
    await single_step(dut)
    check(dut, 0x10, 4)
    await single_step(dut)
    check(dut, 0x20, 4, 4)
    await single_step(dut)
    check(dut, 0xBA, 4, 4)
    assert await spi(dut, 3) == 0x83
    assert await spi(dut, 5) == 0xBB
    assert await spi(dut, 4) == 0x44
    assert await spi(dut, 7) == 2
    await spi(dut, 0x81, 5)
    check(dut, 0x3A, 4, 4)
    for expected in [2, 1, 0]:
        await single_step(dut)
        assert await spi(dut, 6) == expected
        assert await spi(dut, 3) == (0x14 if expected else 4)
        check(dut, 0x4A, 4, 4)
    dut.ui_in.value = CS_N | RUN
    await cycles(dut, 3)
    check(dut, 0x5A, 0, 4)
    dut.ui_in.value = CS_N
    await cycles(dut, 12)
    check(dut, 0x1A, 4, 4)


@cocotb.test()
async def test_registers(dut):
    await setup(dut)
    assert await spi(dut, 0) == 4
    for i in reversed(range(8)):
        await spi(dut, 0x90 + i, 0x80 + 13 * i)
    for i in range(8):
        assert await spi(dut, 0x10 + i) == 0x80 + 13 * i
    for command, bits in [(0x90, 15), (0x90, 17), (0x90, 34), (0x83, 16), (11, 16)]:
        await spi(dut, command, 0xFF, bits=bits)
        assert await spi(dut, 3) == 0x40
        assert await spi(dut, 0x10) == 0x80
        await spi(dut, 0x81, 8)
        assert await spi(dut, 3) == 0
    dut.rst_n.value = 0
    await cycles(dut, 4)
    check(dut)
    dut.rst_n.value = 1
    assert await spi(dut, 0x17) == 0


@cocotb.test()
async def test_live_spi(dut):
    await setup(dut)
    await spi(dut, 0x82, 3)
    await upload(dut, [0x21, 0x31, 0x61], run=False)

    async def monitor():
        for tick in range(1100):
            await cycles(dut)
            assert dut.uio_oe.value == 1
            assert dut.uio_out.value == ((tick + 4) // 8) % 2, tick

    dut.ui_in.value = CS_N | RUN
    await cycles(dut, 2)
    task = cocotb.start_soon(monitor())
    assert await spi(dut, 2, run=True) == 3
    assert await spi(dut, 3, run=True) in (0x21, 0x22)
    await spi(dut, 0x97, 0x57, run=True)
    assert await spi(dut, 0x17, run=True) == 0x57
    assert await spi(dut, 0x11, run=True) == 0x31
    await task
    await spi(dut, 0x81, 0, run=True)
    frozen = int(dut.uo_out.value)
    await cycles(dut, 20)
    assert dut.uo_out.value == frozen
    await spi(dut, 0x81, 2, run=True)
    check(dut)


@cocotb.test()
async def test_max_divider(dut):
    await setup(dut)
    await spi(dut, 0x82, 255)
    await upload(dut, [0x11, 0x12, 0x13])
    await cycles(dut)
    check(dut, 0x10, 1)
    await cycles(dut, 255)
    check(dut, 0x10, 1)
    await cycles(dut)
    check(dut, 0x20, 2)
    await single_step(dut)
    check(dut, 0x30, 3)


@cocotb.test()
async def test_serial_exchange(dut):
    await setup(dut)
    # DIR, OUT, clock high, IN, clock low, DECJNZ, IRQ, park
    await upload(dut, [0x23, 0x90, 0x32, 0x82, 0x32, 0xB1, 0xC0, 0x67], False)
    await spi(dut, 0x89, 0x96)
    await spi(dut, 0x8A, 8)
    assert await spi(dut, 9) == 0x96
    assert await spi(dut, 10) == 8
    dut.ui_in.value = CS_N | RUN
    await cycles(dut, 3)
    check(dut, 0x10, 0, 3)
    for i in reversed(range(8)):
        bit = (0x96 >> i) & 1
        dut.uio_in.value = ((0xD3 >> i) & 1) << 2
        for pc, clock in [(2, 0), (3, 2), (4, 2), (5, 0), (1 if i else 6, 0)]:
            await cycles(dut)
            check(dut, pc << 4, bit | clock, 3)
    await cycles(dut)
    check(dut, 0xF0, 0, 3)
    assert await spi(dut, 8, run=True) == 0xD3
    assert await spi(dut, 9, run=True) == 0
    assert await spi(dut, 10, run=True) == 0
    await spi(dut, 0x81, 5, run=True)
    check(dut, 0x70, 0, 3)
    await spi(dut, 0x81, 2)
    assert await spi(dut, 8) == 0


@cocotb.test()
async def test_counter(dut):
    await setup(dut)
    await upload(dut, [0xAF, 0xB1, 0xB2, 0x63], False)
    await single_step(dut)
    assert await spi(dut, 10) == 15
    await single_step(dut)
    assert await spi(dut, 10) == 14
    await spi(dut, 0x8A, 1)
    await single_step(dut)
    check(dut, 0x20)
    await single_step(dut)
    check(dut, 0x20)
    assert await spi(dut, 10) == 255
    await spi(dut, 0x89, 0xFF)
    await spi(dut, 0x81, 2)
    for reg in (9, 10):
        assert await spi(dut, reg) == 0


@cocotb.test()
async def test_loopback(dut):
    await setup(dut)
    await upload(dut, [0x23, 0x90, 0x32, 0x82, 0x32, 0xB1, 0xC0, 0x67], False)
    await spi(dut, 0x82, 7)
    await spi(dut, 0x89, 0x96)
    await spi(dut, 0x8A, 8)
    dut.ui_in.value = CS_N | RUN
    for _ in range(350):
        await cycles(dut)
        dut.uio_in.value = (int(dut.uio_out.value) & 1) << 2
    check(dut, 0xF0, 0, 3)
    assert await spi(dut, 8, run=True) == 0x96


async def compare_registers(dut, model, gpio, registers=range(3, 11)):
    expected = model.halted_registers(gpio)
    for address in registers:
        actual = await spi(dut, address)
        assert actual == expected[address], (address, actual, expected, model)


@cocotb.test()
async def test_instruction_space(dut):
    """Actually execute every byte, including aliases and reserved encodings."""
    await setup(dut)
    for word in range(256):
        op = word >> 4
        await spi(dut, 0x90, word)
        for gpio in ([0, 15] if op in (4, 7, 8, 9, 11) else [15]):
            dut.uio_in.value = gpio
            await spi(dut, 0x81, 3)
            model = PIO([word] + [0] * 7)
            if op == 9:
                model.osr = 0xB5 if gpio else 0x35
                await spi(dut, 0x89, model.osr)
            if op == 11:
                model.x = 1 if gpio else 2
                await spi(dut, 0x8A, model.x)
            await single_step(dut)
            model.tick(gpio)
            dut._log.debug("word=%02x gpio=%x expected=%s", word, gpio, model)
            check(dut, *model.outputs())
            relevant = {0: 6, 4: 3, 5: 5, 8: 8, 9: 9, 10: 10, 11: 10}
            if op in relevant:
                await compare_registers(dut, model, gpio, [relevant[op]])
            if op == 0:
                for _ in range(model.delay + 1):
                    await single_step(dut)
                    model.tick(gpio)
                    check(dut, *model.outputs())
            if op == 4 and model.pc == 0:
                dut.uio_in.value = gpio ^ (1 << (word & 3))
                await single_step(dut)
                check(dut, 0x10)


@cocotb.test()
async def test_random_programs(dut):
    """Compare every visible cycle, then read the halted internal state via SPI."""
    await setup(dut)
    rng = random.Random(0x71004)
    for trial in range(32):
        program = [rng.randrange(208) for _ in range(8)]
        divider = rng.choice([0, 0, 1, 2, 5, 15])
        model = PIO(program, osr=rng.randrange(256), x=rng.randrange(256))
        dut.uio_in.value = 0
        await upload(dut, program, False)
        await spi(dut, 0x82, divider)
        await spi(dut, 0x89, model.osr)
        await spi(dut, 0x8A, model.x)
        inputs = [rng.randrange(16) for _ in range(258)]
        for cycle, gpio in enumerate(inputs):
            dut.ui_in.value = CS_N | (RUN if cycle < 256 else 0)
            dut.uio_in.value = gpio
            await cycles(dut)
            if cycle >= 2 and (cycle - 2) % (divider + 1) == 0:
                model.tick(inputs[cycle - 2])
            actual = tuple(int(s.value) for s in (dut.uo_out, dut.uio_out, dut.uio_oe))
            assert actual == model.outputs(), (trial, cycle, divider, actual, model)
        await compare_registers(dut, model, inputs[-1])


@cocotb.test()
async def test_spi_address_space(dut):
    await setup(dut)
    slots = set(range(0x10, 0x18))
    readable = set(range(11)) | slots
    writable = {1, 2, 9, 10} | slots
    for cmd in range(256):
        address = cmd & 127
        legal = address in (writable if cmd & 128 else readable)
        # Keep CONTROL disabled and all data zero for the address sweep.
        result = await spi(dut, cmd, half_ns=80)
        assert result == (4 if cmd == 0 else 0), cmd
        assert await spi(dut, 3) == (0 if legal else 64), cmd
        if not legal:
            await spi(dut, 0x81, 8)
    for length in [*range(16), 17, 18, 31, 32, 48, 65]:
        await spi(dut, 0x90, 0xFF, bits=length)
        assert await spi(dut, 0x10) == 0, length
        assert await spi(dut, 3) == 64, length
        await spi(dut, 0x81, 8)
    # Vary SCK phase and speed, including the minimum half period.
    for half_ns in (80, 81, 89, 97, 200, 501):
        for value in (0xFF, 0x80, 0x01, 0xAA, 0x55, 0):
            await spi(dut, 0x97, value, half_ns=half_ns)
            assert await spi(dut, 0x17, half_ns=half_ns) == value
            check(dut)


@cocotb.test()
async def test_simultaneous_writes(dut):
    """STEP and CS rising together align execution with the write commit."""
    await setup(dut)
    await upload(dut, [0x93, 0xB4, 0, 0, 0xC0, 0x11, 0xAF, 0x67], False)
    await spi(dut, 0x89, 0x80)
    await spi(dut, 0x8A, 2)
    await spi(dut, 0x89, 0x56, step_at_commit=True)
    check(dut, 0x10, 8)
    assert await spi(dut, 9) == 0x56
    await spi(dut, 0x8A, 1, step_at_commit=True)
    check(dut, 0x40, 8)
    assert await spi(dut, 10) == 1
    await spi(dut, 0x81, 5, step_at_commit=True)
    check(dut, 0xD0, 8)
    await spi(dut, 0x95, 0x1F, step_at_commit=True)
    check(dut, 0xE0, 1)
    assert await spi(dut, 0x15) == 0x1F
    await spi(dut, 0x8A, 0xAB, step_at_commit=True)
    assert await spi(dut, 10) == 0xAB
    await spi(dut, 0x81, 3, step_at_commit=True)
    check(dut)
    assert await spi(dut, 0x15) == 0x1F


@cocotb.test()
async def test_reset_interrupts(dut):
    await setup(dut)
    for instruction in (0x0F, 0x44):
        await upload(dut, [0x2F, 0x1F, 0xC0, instruction], False)
        await spi(dut, 0x82, 0xFF)
        for _ in range(4):
            await single_step(dut)
        check(dut, 0xC0 if instruction == 15 else 0xB0, 15, 15)
        assert await spi(dut, 3) == (0x94 if instruction == 15 else 0x8B)
        # Reset during a partial write, with CS released on the reset edge.
        for bit in '100010011111':
            data = MOSI if bit == '1' else 0
            dut.ui_in.value = data
            await cycles(dut, 4)
            dut.ui_in.value = data | SCK
            await cycles(dut, 4)
        dut.ui_in.value = CS_N
        dut.rst_n.value = 0
        await cycles(dut)
        check(dut)
        dut.rst_n.value = 1
        await cycles(dut, 4)
        for addr in [*range(1, 11), *range(16, 24)]:
            assert await spi(dut, addr) == 0, addr


@cocotb.test()
async def test_all_dividers(dut):
    await setup(dut)
    await upload(dut, [0x11, 0x12, 0x13], False)
    for divider in range(256):
        await spi(dut, 0x81, 3)
        await spi(dut, 0x82, divider)
        assert await spi(dut, 2) == divider
        dut.ui_in.value = CS_N | RUN
        await cycles(dut, 3)
        check(dut, 0x10, 1)
        if divider:
            await cycles(dut, divider)
            check(dut, 0x10, 1)
        await cycles(dut)
        check(dut, 0x20, 2)
        dut.ui_in.value = CS_N
        await cycles(dut, 4)


@cocotb.test()
async def test_sample_matrix(dut):
    await setup(dut)
    await upload(dut, [0x50, 0x60], False)
    for mask in range(16):
        await spi(dut, 0x90, 0x50 | mask)
        for gpio in range(16):
            dut.uio_in.value = gpio
            await single_step(dut)
            assert await spi(dut, 5) == (gpio << 4) | (gpio & mask)
            check(dut, 0x90 | (gpio & mask & 14))
            await single_step(dut)


@cocotb.test()
async def test_unused_inputs(dut):
    """Exercise spare pins and check that they leave a halted core unchanged."""
    await setup(dut)
    await upload(dut, [0x1A, 0x25], False)
    await single_step(dut)
    await single_step(dut)
    for value in (255, 0, 0x55, 0xAA, 0):
        dut.ui_in.value = CS_N | (value & 0xE0)
        dut.uio_in.value = value & 0xF0
        await cycles(dut, 5)
        check(dut, 0x20, 10, 5)
    dut.rst_n.value = 0
    dut.ena.value = 0
    await cycles(dut, 4)
    check(dut)
    dut.ena.value = 1
    await cycles(dut, 4)
    check(dut)


@cocotb.test()
async def test_halted_wait_status(dut):
    """STATUS reports the WAIT condition even before enabling execution."""
    await setup(dut)
    await spi(dut, 0x90, 0x41)  # WAIT for GPIO1 low at PC zero.
    for gpio, expected in [(2, 8), (0, 0), (2, 8)]:
        dut.uio_in.value = gpio
        assert await spi(dut, 3) == expected
        check(dut)
