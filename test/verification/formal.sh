#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
out=test/sim_build/formal
mkdir -p "$out"
# Flatten the actual sources, then restore the local names used by the
# transition assertions. Keep the memory intact for indexed properties.
yosys -ql "$out/flatten.log" -p "
    read_verilog -Isrc src/*.v
    hierarchy -top tt_um_fixel_tinypio
    proc
    flatten
    opt_clean
    write_verilog -noattr $out/flat.v
"
sed -E '
s/\\core\.(opcode|arg|phase|last_step) /\1 /g
s/\\regs\.(code_words|spi_error|addr) /\1 /g
s/\\spi\.(last_sck|last_cs_n|bit_count|reply) /\1 /g
/^endmodule/r test/verification/properties.vh
/^endmodule/d' "$out/flat.v" > "$out/design.v"
echo endmodule >> "$out/design.v"
yosys -ql "$out/proof.log" -p "
    read_verilog -formal -sv $out/design.v
    prep -top tt_um_fixel_tinypio
    memory_map
    async2sync
    chformal -lower
    chformal -early
    opt_clean
    select -assert-any t:\$assert
    sat -seq 2 -prove-skip 1 -prove-asserts -verify -dump_vcd $out/failure.vcd
"
grep -c "Import proof for assert" "$out/proof.log" | xargs printf "%s assertion checks\n"
grep 'SAT proof finished' "$out/proof.log"
