// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module console;
  reg clk = 0;
  reg rst_n;
  reg [7:0] ui, external_in;
  wire [7:0] uo, data_out, oe;
  wire [7:0] pads = (data_out & oe) | (external_in & ~oe);

  tt_um_fixel_tinypio dut (
    .clk(clk), .rst_n(rst_n), .ena(1'b1),
    .ui_in(ui), .uo_out(uo), .uio_in(pads),
    .uio_out(data_out), .uio_oe(oe)
  );

  integer cycles;
  reg [511:0] line;
  initial begin
    while ($fgets(line, 32'h80000000)) begin
      if ($sscanf(line, "%d %d %d %d", rst_n, ui, external_in, cycles) != 4)
        $fatal(1, "Invalid console request");
      repeat (cycles) begin
        #10 clk = 1;
        #10 clk = 0;
      end
      #0;
      $display("%h %h %h %h", uo, data_out, oe, pads);
      $fflush();
    end
    $finish;
  end
endmodule
