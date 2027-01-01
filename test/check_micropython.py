"""Exercise the actual driver against test/console.v with five clocks per pin update."""
from pathlib import Path
from types import SimpleNamespace
import subprocess
import sys
import tempfile
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "examples/micropython")]
from tinypio_sim import Console


def check(sim):
    board = SimpleNamespace(ui_in=SimpleNamespace(), uo_out=SimpleNamespace(),
                            uio_oe_pico=SimpleNamespace())

    def wait(us):
        sim.ui = board.ui_in.value
        sim.tick(us, reset=board.reset)
        board.uo_out.value = sim.uo

    board.reset_project = lambda state: setattr(board, "reset", state)
    with patch("time.sleep_us", wait, create=True):
        from tinypio import TinyPIO
        board.shuttle = Mock()
        board.clock_project_stop = Mock()
        board.clock_project_PWM = Mock()
        sdk = Mock()
        sdk.DemoBoard.get.return_value = board
        with patch.dict(sys.modules, {"ttboard.demoboard": sdk, "ttboard.mode": sdk}):
            pio = TinyPIO()
        assert pio.tt is board
        assert board.mode == sdk.RPMode.ASIC_RP_CONTROL
        board.shuttle.tt_um_fixel_tinypio.enable.assert_called_once_with()
        board.clock_project_stop.assert_called_once_with()
        board.clock_project_PWM.assert_called_once_with(1_000_000)
        assert board.uio_oe_pico.value == 0
        pio.load([0x11, 0x21, 0x51, 0x63], 249)
        assert pio.read(23) == 0
        pio.step()
        pio.step()
        assert pio.read("gpio") == 0x11
        pio.step()
        assert pio.read("inputs") & 1
        assert pio.read("status") == 0x83
        pio.run()
        pio.clear_irq()
        assert pio.read("status") == 0x23
        pio.halt()
        assert pio.read("status") == 3
        pio.load([0x60])
        assert pio.read("gpio") == pio.read(19) == 0


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / "sim"
        subprocess.run(["iverilog", "-g2012", "-Isrc", "-s", "console",
                        "-o", binary, "test/console.v", *ROOT.glob("src/*.v")],
                       cwd=ROOT, check=True)
        with subprocess.Popen(["vvp", binary], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, text=True) as process:
            check(Console(process))
