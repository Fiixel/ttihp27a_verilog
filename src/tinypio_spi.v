/*
 * Copyright (c) 2026 Felix Bretfeld
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

module tinypio_spi (
    input wire clk, rst_n, cs_n, sck, mosi,
    input wire [7:0] read_data,
    output wire miso, finish, frame_valid,
    output reg [7:0] command, payload
);
  reg last_sck, last_cs_n;
  reg [4:0] bit_count;
  reg [7:0] reply;

  assign miso = !cs_n && reply[7];
  assign finish = cs_n && !last_cs_n;
  assign frame_valid = bit_count == 16;

  // Mode 0. Saturating at 17 rejects overlong transfers.
  always @(posedge clk) begin
    if (!rst_n) begin
      last_sck <= 0;
      last_cs_n <= 1;
      bit_count <= 0;
      command <= 0;
      payload <= 0;
      reply <= 0;
    end else begin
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
endmodule
