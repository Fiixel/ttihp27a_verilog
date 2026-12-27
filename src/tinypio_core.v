/*
 * Copyright (c) 2026 Felix Bretfeld
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

`include "tinypio_defs.vh"

module tinypio_core (
    input wire clk, rst_n, run, step, enabled, restart, clear_irq,
    input wire divider_write, osr_write, x_write,
    input wire [3:0] sync2,
    input wire [7:0] divider, payload, instruction,
    output reg [2:0] pc,
    output reg [3:0] remaining, directions, pins, captured,
    output reg [7:0] isr, osr, x,
    output reg irq,
    output wire waiting, running
);
  reg [7:0] phase;
  reg last_step;
  wire [3:0] opcode = instruction[7:4];
  wire [3:0] arg = instruction[3:0];
  assign waiting = opcode == `TINYPIO_WAIT_PIN && sync2[arg[1:0]] != arg[2];
  assign running = enabled && run;
  wire execute = enabled && (run ? phase == 0 : step && !last_step);

  always @(posedge clk) begin
    if (!rst_n)
      last_step <= 0;
    else
      last_step <= step;

    // Clock enable only. STEP bypasses the divider while halted.
    if (!rst_n || !running || restart || divider_write)
      phase <= 0;
    else if (phase == 0)
      phase <= divider;
    else
      phase <= phase - 1'b1;
  end

  always @(posedge clk) begin
    if (!rst_n || restart)
      irq <= 0;
    else if (execute && remaining == 0 && (opcode == `TINYPIO_SAMPLE || opcode == `TINYPIO_SIGNAL_IRQ))
      irq <= 1;
    else if (clear_irq)
      irq <= 0;

    // SPI writes win for the destination register. Execution uses old data.
    if (!rst_n || restart) begin
      isr <= 0;
      osr <= 0;
      x <= 0;
    end else begin
      if (execute && remaining == 0) begin
        case (opcode)
          `TINYPIO_SHIFT_IN:  isr <= {isr[6:0], sync2[arg[1:0]]};
          `TINYPIO_SHIFT_OUT: osr <= {osr[6:0], 1'b0};
          `TINYPIO_SET_X:     x <= {4'b0, arg};
          `TINYPIO_DECJNZ:    x <= x - 1'b1;
          default: ;
        endcase
      end
      if (osr_write)
        osr <= payload;
      if (x_write)
        x <= payload;
    end

    if (!rst_n || restart) begin
      pc <= 0;
      pins <= 0;
      directions <= 0;
      captured <= 0;
      remaining <= 0;
    end else if (execute && remaining != 0) begin
      remaining <= remaining - 1'b1;
    end else if (execute && !waiting) begin
      pc <= pc + 1'b1;
      case (opcode)
        `TINYPIO_DELAY:    remaining <= arg;
        `TINYPIO_SET:      pins <= arg;
        `TINYPIO_DIR:      directions <= arg;
        `TINYPIO_TOGGLE:   pins <= pins ^ arg;
        `TINYPIO_SAMPLE:   captured <= sync2 & arg;
        `TINYPIO_JMP:      pc <= arg[2:0];
        `TINYPIO_JMP_PIN:  if (sync2[0] == arg[3]) pc <= arg[2:0];
        `TINYPIO_SHIFT_OUT: pins[arg[1:0]] <= osr[7];
        `TINYPIO_DECJNZ:   if (x != 1) pc <= arg[2:0];
        default:  ; // Other instructions advance normally.
      endcase
    end
  end
endmodule
