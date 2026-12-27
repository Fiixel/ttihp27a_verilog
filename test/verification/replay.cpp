#include "Vpio.h"
#include "verilated_cov.h"
#include <fstream>
#include <iostream>

int main() {
    Vpio dut;
    std::ifstream trace("cycles.txt");
    unsigned in, expected, cycle = 0;
    while (trace >> std::hex >> in >> expected) {
        ++cycle;
        dut.rst_n = in >> 17;
        dut.ena = (in >> 16) & 1;
        dut.ui_in = in >> 8;
        dut.uio_in = in;
        dut.clk = 0;
        dut.eval();
        dut.clk = 1;
        dut.eval();
        unsigned actual = (dut.uo_out << 16) | (dut.uio_out << 8) | dut.uio_oe;
        if (actual != expected) {
            std::cerr << "Mismatch at cycle " << cycle << ": " << std::hex
                      << actual << " vs " << expected << "\n";
            return 1;
        }
    }
    if (!trace.eof() || !cycle) return 2;
    dut.final();
    Verilated::threadContextp()->coveragep()->write("coverage.dat");
    std::cout << cycle << " matching cycles\n";
}
