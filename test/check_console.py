"""Run with python3 test/check_console.py."""
from pathlib import Path
import subprocess
import sys
import unittest


class ConsoleTest(unittest.TestCase):
    def test_help(self):
        result = subprocess.run(
            [sys.executable, "scripts/tinypio_sim.py"],
            cwd=Path(__file__).resolve().parents[1], text=True,
            capture_output=True, check=True, timeout=15,
            input="show\nhelp\nhelp set\nhelp wave\nshow\n")
        self.assertIn("set gpio2 1", result.stdout)
        self.assertIn("wave 64", result.stdout)
        lines = result.stdout.splitlines()
        self.assertEqual(lines[0], lines[-1])

    def test_wave(self):
        result = subprocess.run(
            [sys.executable, "scripts/tinypio_sim.py"],
            cwd=Path(__file__).resolve().parents[1], text=True,
            capture_output=True, check=True, timeout=15, input="""
                write 0x10 0x21
                write 0x11 0x31
                write 0x12 0x61
                write control 1
                set run 1
                wave 32
            """)
        self.assertIn("┌─┐", result.stdout)
        self.assertIn("T=4 clocks (80 ns)  f=12.5 MHz  duty=50.00%", result.stdout)
        self.assertIn("high=40 ns  low=40 ns  periods=7", result.stdout)

    def test_spi_and_pins(self):
        result = subprocess.run(
            [sys.executable, "scripts/tinypio_sim.py"],
            cwd=Path(__file__).resolve().parents[1], text=True,
            capture_output=True, check=True, timeout=15, input="""
                spi 0 0
                write 0x10 0x11
                write 0x11 0x21
                write 0x12 0x5f
                write control 1
                set gpio2 1
                step 3
                read inputs
                set run 1
                trace 6
                reset
            """)
        lines = result.stdout.splitlines()
        self.assertIn("DATA 0x04", lines[0])
        self.assertIn("IRQ=1 PC=3", lines[11])
        self.assertIn("GPIO=0101 OE=0001", lines[11])
        self.assertIn("DATA 0x55", lines[12])
        self.assertIn("PC=7", lines[-2])
        self.assertIn("GPIO=0000 OE=0000", lines[-1])


if __name__ == "__main__":
    unittest.main()
