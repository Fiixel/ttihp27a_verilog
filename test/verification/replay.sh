#!/bin/bash
set -eu
cd "$(dirname "$0")/../.."
out=test/sim_build/coverage
inc=$(cat "$out/includes")
g++ -std=c++20 -pthread -DVM_COVERAGE=1 -I"$inc" -I"$inc/vltstd" -I"$out" \
    test/verification/replay.cpp "$out"/Vpio*.cpp \
    "$inc"/verilated{,_cov,_threads}.cpp -o "$out/replay"
cd "$out"
./replay
