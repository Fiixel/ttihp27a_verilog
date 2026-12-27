// External SPI master and scoreboard. The design is used unchanged.
// At cycle zero only the master is initialized, and the DUT samples reset.
module spi_formal(input clk, input [3:0] gpio, output passed);
    reg [9:0] cycle = 0;
    always @(posedge clk) cycle <= cycle + 1'b1;
    wire [7:0] outputs, pins, oe;
    wire miso = outputs[0];
    reg [15:0] received = 0;

    // Mode 0. CS leads the first rising edge by four clocks. Each complete
    // transaction takes 128 clocks plus four clocks each for CS hold and idle.
`ifdef LENGTH
    // Include 16 as a positive control among short and overlong frames.
    (* anyconst *) reg [4:0] length;
    localparam SECOND = 261, FINISH = 532;
`else
    localparam SECOND = 141, FINISH = 276;
`endif
    wire second = cycle >= SECOND;
    wire third = cycle >= SECOND + 136;
    wire [9:0] offset = cycle - (third ? SECOND+136 : second ? SECOND : 5);
`ifdef LENGTH
    wire [8:0] duration = second ? 9'd128 : {1'b0,length,3'b000};
`else
    wire [8:0] duration = 128;
`endif
    wire selected = offset < duration + 4;
    wire sck = offset < duration && offset[2];
    wire sample = sck && offset[2:0] == 4;

`ifdef LIVE
    // Enable the reset program (eight DELAY 0 instructions), then read
    // either STATUS or INPUTS while RUN is high. Vary RUN phase over all PCs.
    (* anyconst *) reg [2:0] phase_offset;
    (* anyconst *) reg read_inputs;
    wire run = cycle >= SECOND + phase_offset;
    wire [15:0] frame = !second ? 16'h8101 : read_inputs ? 16'h0500 : 16'h0300;
    // The first execution occurs two clocks after RUN is sampled.
    wire [9:0] ticks = cycle > SECOND+phase_offset+2 ?
                       cycle - SECOND-phase_offset-2 : 0;
    wire [2:0] expected_pc = ticks[2:0];
    wire trace_ok = outputs[7:1] == {1'b0,expected_pc,3'b000};

    // The falling edge after command bit 8 reaches the decoder two clocks
    // later. The GPIO synchronizer has the same latency as the SPI inputs.
    reg [3:0] input_snapshot;
    always @(posedge clk)
        if (cycle == SECOND + 64) input_snapshot <= gpio;
    wire [2:0] snapshot_pc = 3'd0 - phase_offset;
    wire [7:0] expected = read_inputs ? {input_snapshot,4'd0} :
                                        {5'b00100,snapshot_pc};
`else
    (* anyconst *) reg [7:0] data;
    (* anyconst *) reg [2:0] slot;
    wire [6:0] address = {4'h2,slot};
    wire run = 0;
    wire [15:0] store = {1'b1,address,data};
    wire [15:0] fetch = {1'b0,address,8'h00};
`ifdef LENGTH
    // Read ERROR first, then read the addressed slot to detect partial writes.
    wire [15:0] frame = !second ? store : third ? fetch : 16'h0300;
    // A halted PC at slot zero can still report an unsatisfied WAIT.
    reg wait_snapshot;
    always @(posedge clk)
        if (cycle == SECOND + 64)
            wait_snapshot <= slot == 0 && data[7:4] == 4 &&
                             gpio[data[1:0]] != data[2];
    wire [15:0] status = length == 16 ? {12'd0,wait_snapshot,3'd0} : 16'h0040;
    wire trace_ok = outputs[7:1] == 0 &&
                    (cycle != SECOND + 135 || received == status);
    wire [7:0] expected = length == 16 ? data : 8'd0;
`else
    wire [15:0] frame = second ? fetch : store;
    wire trace_ok = outputs[7:1] == 0;
    wire [7:0] expected = data;
`endif
`endif

    // Extra bits in an overlong transaction are unconstrained.
    wire mosi = offset >= 128 ? gpio[0] : frame[15-offset[6:3]];
    tt_um_fixel_tinypio dut (
        .clk(clk), .rst_n(cycle != 0), .ena(1'b1),
        .ui_in({3'b000,1'b0,run,mosi,sck,!selected}),
        .uio_in({4'b0,gpio}), .uo_out(outputs), .uio_out(pins), .uio_oe(oe)
    );

    reg failed = 0;
    wire ok = trace_ok && oe == 0 && pins == 0;
    always @(posedge clk) begin
        if (sample) received <= {received[14:0],miso};
        if (cycle != 0 && !ok) failed <= 1;
    end
    // Require completion explicitly. A short proof depth must fail.
    assign passed = cycle == FINISH && !failed && ok && !miso &&
                    received == {8'b0,expected};
endmodule
