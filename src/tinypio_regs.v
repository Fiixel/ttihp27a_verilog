/*
 * Copyright (c) 2026 Felix Bretfeld
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

`include "tinypio_defs.vh"

module tinypio_regs (
    input wire clk, rst_n, finish, frame_valid,
    input wire [7:0] command, payload,
    input wire [2:0] pc,
    input wire irq, running, waiting,
    input wire [3:0] remaining, directions, pins, sync2, captured,
    input wire [7:0] isr, osr, x,
    output reg [7:0] read_data, divider,
    output reg enabled,
    output wire [7:0] instruction,
    output wire restart, clear_irq, divider_write, osr_write, x_write
);
  reg [7:0] code_words [0:7];
  reg spi_error;
  assign instruction = code_words[pc];

  wire [6:0] addr = command[6:0];
  wire program_addr = addr[6:3] == 4'h2;
  wire write = finish && frame_valid && command[7];
  wire control_write = write && addr == `TINYPIO_CONTROL;
  assign restart = control_write && payload[1];
  assign clear_irq = control_write && payload[2];
  assign divider_write = write && addr == `TINYPIO_DIVIDER;
  assign osr_write = write && addr == `TINYPIO_OSR;
  assign x_write = write && addr == `TINYPIO_SCRATCH;
  wire bad_address = !program_addr && (command[7] ?
                     (addr != `TINYPIO_CONTROL && addr != `TINYPIO_DIVIDER &&
                      addr != `TINYPIO_OSR && addr != `TINYPIO_SCRATCH) : addr > `TINYPIO_SCRATCH);

  always @* begin
    case (addr)
      `TINYPIO_VERSION: read_data = 8'h04;
      `TINYPIO_CONTROL: read_data = {7'b0, enabled};
      `TINYPIO_DIVIDER: read_data = divider;
      `TINYPIO_STATUS:  read_data = {irq, spi_error, running, remaining != 0,
                            waiting && remaining == 0, pc};
      `TINYPIO_GPIO:    read_data = {directions, pins};
      `TINYPIO_INPUTS:  read_data = {sync2, captured};
      `TINYPIO_TIMING:  read_data = {4'b0, remaining};
      `TINYPIO_CURRENT: read_data = instruction;
      `TINYPIO_ISR:     read_data = isr;
      `TINYPIO_OSR:     read_data = osr;
      `TINYPIO_SCRATCH: read_data = x;
      default: read_data = program_addr ? code_words[addr[2:0]] : 0;
    endcase
  end

  integer i;
  always @(posedge clk) begin
    if (!rst_n) begin
      for (i = 0; i < 8; i = i + 1)
        code_words[i] <= 0;
      enabled <= 0;
      spi_error <= 0;
      divider <= 0;
    end else begin
      if (write && program_addr)
        code_words[addr[2:0]] <= payload;
      if (divider_write)
        divider <= payload;
      if (control_write)
        enabled <= payload[0];
      if (finish && (!frame_valid || bad_address))
        spi_error <= 1;
      else if (control_write && payload[3])
        spi_error <= 0;
    end
  end
endmodule
