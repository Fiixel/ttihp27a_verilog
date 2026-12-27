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

  localparam [3:0] DELAY = 0, SET = 1, DIR = 2, TOGGLE = 3,
                   WAIT_PIN = 4, SAMPLE = 5, JMP = 6, JMP_PIN = 7,
                   SHIFT_IN = 8, SHIFT_OUT = 9, SET_X = 10, DECJNZ = 11,
                   SIGNAL_IRQ = 12;

  reg [7:0] isr, osr, x;
  reg [7:0] code_words [0:7];
  reg [2:0] pc;
  reg [3:0] pins, directions, captured, remaining;
  (* async_reg = "true" *) reg [3:0] sync1, sync2;

  // SPI mode 0, sampled in the system clock domain.
  (* async_reg = "true" *) reg [4:0] spi_meta, spi_sync;
  wire cs_n = spi_sync[0];
  wire sck = spi_sync[1];
  wire mosi = spi_sync[2];
  wire run = spi_sync[3];
  wire step = spi_sync[4];
  reg last_sck, last_cs_n, last_step;
  reg [4:0] bit_count;
  reg [7:0] command, payload, reply;
  reg enabled, irq, spi_error;
  reg [7:0] divider, phase;

  localparam [6:0] VERSION = 0, CONTROL = 1, DIVIDER = 2, STATUS = 3,
                   GPIO = 4, INPUTS = 5, TIMING = 6, CURRENT = 7,
                   ISR = 8, OSR = 9, SCRATCH = 10;

  wire [7:0] instruction = code_words[pc];
  wire [3:0] opcode = instruction[7:4];
  wire [3:0] arg = instruction[3:0];
  wire waiting = opcode == WAIT_PIN && sync2[arg[1:0]] != arg[2];
  wire running = enabled && run;
  wire execute = enabled && (run ? phase == 0 : step && !last_step);
  wire miso = !cs_n && reply[7];

  wire [6:0] addr = command[6:0];
  wire program_addr = addr[6:3] == 4'h2;
  wire finish = cs_n && !last_cs_n;
  wire write = finish && bit_count == 16 && command[7];
  wire control_write = write && addr == CONTROL;
  wire restart = control_write && payload[1];
  wire bad_address = !program_addr && (command[7] ?
                     (addr != CONTROL && addr != DIVIDER &&
                      addr != OSR && addr != SCRATCH) : addr > SCRATCH);

  reg [7:0] read_data;
  always @* begin
    case (addr)
      VERSION: read_data = 8'h04;
      CONTROL: read_data = {7'b0, enabled};
      DIVIDER: read_data = divider;
      STATUS:  read_data = {irq, spi_error, running, remaining != 0,
                            waiting && remaining == 0, pc};
      GPIO:    read_data = {directions, pins};
      INPUTS:  read_data = {sync2, captured};
      TIMING:  read_data = {4'b0, remaining};
      CURRENT: read_data = instruction;
      ISR:     read_data = isr;
      OSR:     read_data = osr;
      SCRATCH: read_data = x;
      default: read_data = program_addr ? code_words[addr[2:0]] : 0;
    endcase
  end

  always @(posedge clk) begin
    if (!rst_n) begin
      spi_meta <= 5'b00001;
      spi_sync <= 5'b00001;
      last_step <= 0;
      last_sck <= 0;
      last_cs_n <= 1;
      bit_count <= 0;
      command <= 0;
      payload <= 0;
      reply <= 0;
    end else begin
      spi_meta <= ui_in[4:0];
      spi_sync <= spi_meta;
      last_step <= step;
      last_sck <= sck;
      last_cs_n <= cs_n;
      if (cs_n) begin
        bit_count <= 0;
        reply <= 0;
      end else if (sck && !last_sck && bit_count < 17) begin
        bit_count <= bit_count + 1'b1;
        payload <= {payload[6:0], mosi};
        if (bit_count == 7)
          command <= {payload[6:0], mosi};
      end else if (!sck && last_sck) begin
        // Snapshot once so the response cannot tear while the PIO runs.
        if (bit_count == 8 && !command[7])
          reply <= read_data;
        else
          reply <= {reply[6:0], 1'b0};
      end
    end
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
      if (write && addr == DIVIDER)
        divider <= payload;
      if (control_write)
        enabled <= payload[0];
      if (finish && (bit_count != 16 || bad_address))
        spi_error <= 1;
      else if (control_write && payload[3])
        spi_error <= 0;
    end

    // Clock enable only. STEP bypasses the divider while halted.
    if (!rst_n || !running || restart || (write && addr == DIVIDER))
      phase <= 0;
    else if (phase == 0)
      phase <= divider;
    else
      phase <= phase - 1'b1;
  end

  assign uio_out = {4'b0, pins};
  assign uio_oe = {4'b0, directions};
  assign uo_out = {irq, pc, captured[3:1], miso};

  always @(posedge clk) begin
    if (!rst_n) begin
      sync1 <= 0;
      sync2 <= 0;
    end else begin
      sync1 <= uio_in[3:0];
      sync2 <= sync1;
    end

    if (!rst_n || restart)
      irq <= 0;
    else if (execute && remaining == 0 && (opcode == SAMPLE || opcode == SIGNAL_IRQ))
      irq <= 1;
    else if (control_write && payload[2])
      irq <= 0;

    // SPI writes win for the destination register. Execution uses old data.
    if (!rst_n || restart) begin
      isr <= 0;
      osr <= 0;
      x <= 0;
    end else begin
      if (execute && remaining == 0) begin
        case (opcode)
          SHIFT_IN:  isr <= {isr[6:0], sync2[arg[1:0]]};
          SHIFT_OUT: osr <= {osr[6:0], 1'b0};
          SET_X:     x <= {4'b0, arg};
          DECJNZ:    x <= x - 1'b1;
          default: ;
        endcase
      end
      if (write && addr == OSR)
        osr <= payload;
      if (write && addr == SCRATCH)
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
        DELAY:    remaining <= arg;
        SET:      pins <= arg;
        DIR:      directions <= arg;
        TOGGLE:   pins <= pins ^ arg;
        SAMPLE:   captured <= sync2 & arg;
        JMP:      pc <= arg[2:0];
        JMP_PIN:  if (sync2[0] == arg[3]) pc <= arg[2:0];
        SHIFT_OUT: pins[arg[1:0]] <= osr[7];
        DECJNZ:   if (x != 1) pc <= arg[2:0];
        default:  ; // Other instructions advance normally.
      endcase
    end
  end

  wire _unused = &{ena, ui_in[7:5], uio_in[7:4], 1'b0};
endmodule
