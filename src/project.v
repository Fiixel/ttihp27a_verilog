/*
 * Copyright (c) 2026 Felix Bretfeld
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

module tt_um_fixel_tinypio (
    input  wire [7:0] ui_in,    // Dedicated inputs
    output wire [7:0] uo_out,   // Dedicated outputs
    input  wire [7:0] uio_in,   // IOs: Input path
    output wire [7:0] uio_out,  // IOs: Output path
    output wire [7:0] uio_oe,   // IOs: Enable path (active high: 0=input, 1=output)
    input  wire       ena,      // always 1 when the design is powered, so you can ignore it
    input  wire       clk,      // clock
    input  wire       rst_n     // reset_n - low to reset
);

  // All external inputs used by the sequencer cross into clk here.
  (* async_reg = "true" *) reg [3:0] sync1, sync2;
  (* async_reg = "true" *) reg [4:0] spi_meta, spi_sync;
  always @(posedge clk) begin
    if (!rst_n) begin
      sync1 <= 0;
      sync2 <= 0;
      spi_meta <= 5'b00001;
      spi_sync <= 5'b00001;
    end else begin
      sync1 <= uio_in[3:0];
      sync2 <= sync1;
      spi_meta <= ui_in[4:0];
      spi_sync <= spi_meta;
    end
  end

  wire cs_n = spi_sync[0];
  wire sck = spi_sync[1];
  wire mosi = spi_sync[2];
  wire run = spi_sync[3];
  wire step = spi_sync[4];
  wire miso, finish, frame_valid;
  wire [7:0] command, payload, read_data;
  wire enabled, restart, clear_irq, divider_write, osr_write, x_write;
  wire [7:0] divider, instruction, isr, osr, x;
  wire [2:0] pc;
  wire [3:0] directions, pins, captured, remaining;
  wire irq, waiting, running;

  tinypio_spi spi (
      .clk(clk), .rst_n(rst_n), .cs_n(cs_n), .sck(sck), .mosi(mosi),
      .miso(miso), .read_data(read_data), .command(command), .payload(payload),
      .finish(finish), .frame_valid(frame_valid)
  );

  tinypio_regs regs (
      .clk(clk), .rst_n(rst_n), .finish(finish), .frame_valid(frame_valid),
      .command(command), .payload(payload), .read_data(read_data),
      .enabled(enabled), .restart(restart), .clear_irq(clear_irq),
      .divider(divider), .divider_write(divider_write),
      .osr_write(osr_write), .x_write(x_write), .instruction(instruction),
      .pc(pc), .irq(irq), .running(running), .waiting(waiting),
      .remaining(remaining), .directions(directions), .pins(pins),
      .sync2(sync2), .captured(captured), .isr(isr), .osr(osr), .x(x)
  );

  tinypio_core core (
      .clk(clk), .rst_n(rst_n), .run(run), .step(step), .sync2(sync2),
      .enabled(enabled), .restart(restart), .clear_irq(clear_irq),
      .divider(divider), .divider_write(divider_write), .payload(payload),
      .osr_write(osr_write), .x_write(x_write), .instruction(instruction),
      .pc(pc), .irq(irq), .running(running), .waiting(waiting),
      .remaining(remaining), .directions(directions), .pins(pins),
      .captured(captured), .isr(isr), .osr(osr), .x(x)
  );

  assign uio_out = {4'b0, pins};
  assign uio_oe = {4'b0, directions};
  assign uo_out = {irq, pc, captured[3:1], miso};

  wire _unused = &{ena, ui_in[7:5], uio_in[7:4], 1'b0};
endmodule
