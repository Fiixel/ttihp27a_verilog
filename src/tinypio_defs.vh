/*
 * Copyright (c) 2026 Felix Bretfeld
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

`ifndef TINYPIO_DEFS_VH
`define TINYPIO_DEFS_VH

// Instruction opcodes
`define TINYPIO_DELAY        4'd0
`define TINYPIO_SET          4'd1
`define TINYPIO_DIR          4'd2
`define TINYPIO_TOGGLE       4'd3
`define TINYPIO_WAIT_PIN     4'd4
`define TINYPIO_SAMPLE       4'd5
`define TINYPIO_JMP          4'd6
`define TINYPIO_JMP_PIN      4'd7
`define TINYPIO_SHIFT_IN     4'd8
`define TINYPIO_SHIFT_OUT    4'd9
`define TINYPIO_SET_X        4'd10
`define TINYPIO_DECJNZ       4'd11
`define TINYPIO_SIGNAL_IRQ   4'd12

// SPI register addresses
`define TINYPIO_VERSION      7'd0
`define TINYPIO_CONTROL      7'd1
`define TINYPIO_DIVIDER      7'd2
`define TINYPIO_STATUS       7'd3
`define TINYPIO_GPIO         7'd4
`define TINYPIO_INPUTS       7'd5
`define TINYPIO_TIMING       7'd6
`define TINYPIO_CURRENT      7'd7
`define TINYPIO_ISR          7'd8
`define TINYPIO_OSR          7'd9
`define TINYPIO_SCRATCH      7'd10

`endif
