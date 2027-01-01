// SPDX-License-Identifier: Apache-2.0
`default_nettype none
module basys3_top (
    input wire clk, btnC, btnR,
    input wire [0:0] sw,
    output wire [8:0] led,
    inout wire [3:0] JB
);
    // 100 MHz -> 1 kHz (1 Hz on GPIO0 with the demo program).
    // For 1 MHz, change count == 49999 to count == 49, update the
    // debounce counter below and set -divide_by 100 in basys3.xdc.
    reg [15:0] count = 0;
    reg divided = 0;
    always @(posedge clk) begin
        if (count == 49999) begin
            count <= 0;
            divided <= ~divided;
        end else
            count <= count + 1'b1;
    end
    wire sys_clk;
    BUFG clock_buffer (.I(divided), .O(sys_clk));

    // Start in reset and synchronize both buttons.
    (* ASYNC_REG = "TRUE" *) reg [2:0] reset_pipe = 3'b111;
    (* ASYNC_REG = "TRUE" *) reg [1:0] step_pipe = 0;
    always @(posedge sys_clk) begin
        reset_pipe <= {reset_pipe[1:0], btnC};
        step_pipe <= {step_pipe[0], btnR};
    end
    wire rst_n = !reset_pipe[2];
    wire cs_n, sck, mosi, ready;
    spi_bootloader loader (
        .clk(sys_clk), .rst_n(rst_n), .cs_n(cs_n),
        .sck(sck), .mosi(mosi), .done(ready)
    );

    // Accept a change after 10 ms. TinyPIO detects the rising edge.
    // For 1 MHz, use reg [13:0] stable and compare stable == 9999.
    reg [3:0] stable;
    reg step;
    always @(posedge sys_clk) begin
        if (!rst_n || !ready) begin
            stable <= 0;
            step <= 0;
        end else if (step_pipe[1] == step)
            stable <= 0;
        else if (stable == 9) begin
            step <= step_pipe[1];
            stable <= 0;
        end else
            stable <= stable + 1'b1;
    end

    wire [7:0] status, data, oe;
    tt_um_fixel_tinypio pio (
        .clk(sys_clk), .rst_n(rst_n), .ena(1'b1),
        .ui_in({3'b000, step, ready & sw[0], mosi, sck, cs_n}),
        .uo_out(status), .uio_in({4'b0000, JB}),
        .uio_out(data), .uio_oe(oe)
    );
    genvar i;
    generate
        for (i = 0; i < 4; i = i + 1) begin : gpio
            assign JB[i] = oe[i] ? data[i] : 1'bz;
        end
    endgenerate
    // LD8 ready, LD7 IRQ, LD6:4 PC, LD3:0 driven output levels.
    assign led = {ready, status[7:4], data[3:0] & oe[3:0]};
endmodule
`default_nettype wire
