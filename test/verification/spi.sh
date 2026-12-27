#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
out=test/sim_build/formal
mkdir -p "$out"
prove() {
    local case_name=$1 depth=$2
    yosys -ql "$out/$case_name.log" -p "
        read_verilog -formal -sv -D$case_name -Isrc src/*.v test/verification/spi_formal.v
        prep -top spi_formal -flatten
        memory_map
        opt_clean
        sat -seq $depth -prove-skip $((depth-1)) -prove passed 1 -verify -show-public -dump_vcd $out/$case_name.vcd
    "
    echo "$case_name ($depth clocks)"
    grep 'SAT proof finished' "$out/$case_name.log"
}
prove ROUNDTRIP 277
prove LIVE 277
prove LENGTH 533
