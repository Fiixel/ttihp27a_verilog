# TinyPIO layout maps

Open [the viewer](../docs/tinypio-viewer.html) locally in a browser. The file embeds both layouts. The original comes from `runs/wokwi`. The debug build uses LibreLane with `SYNTH_HIERARCHY_MODE=keep`. Compare functions across the two layouts. Instance numbers and placement can change.

From the repository root, after a normal Tiny Tapeout build has generated `src/config_merged.json` and `runs/wokwi/final/def`, run

```sh
python3 scripts/tinypio_map.py
bash scripts/debug_layout.sh
```

The first command updates the original SVG. The second uses the local setup in `var.sh`, the virtual environment under `~/ttsetup/venv` and Docker. It creates a new run directory and regenerates the HTML. To reuse a completed debug run, pass its directory to `python3 scripts/tinypio_viewer.py`.

The parser targets filled SG13 TinyPIO layouts. It infers widths from adjacent cell origins and checks that every cell type has a consistent width. Original register groups follow RTL writers, including aliases on shared nets. The debug map uses module instance prefixes and treats top-level registers as synchronizers. The program group identifies the storage bits. Read and write logic may belong to the register bank.

Inferred groups follow downstream connections to the first directly classified cells. A gate can serve several groups. The directions filter instead traverses upstream from each output-enable register to the preceding register boundary. It includes shared control logic and stops at primary inputs. It does not show metal routing.
