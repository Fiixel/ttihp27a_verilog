// SPDX-License-Identifier: Apache-2.0
`default_nettype none
module spi_bootloader (
    input wire clk, rst_n,
    output reg cs_n, sck,
    output wire mosi,
    output reg done
);
    // For a 1 MHz system clock, only change basys3_top.v and basys3.xdc.
    // With DIVIDER = 249, GPIO0 then toggles at 1 kHz (full cycles).
    // Reset already clears the four unused program slots.
    function [15:0] command;
        input [2:0] index;
        begin
            case (index)
                0: command = 16'h82f9; // DIVIDER = 249
                1: command = 16'h9010; // SET 0
                2: command = 16'h9121; // DIR 1
                3: command = 16'h9231; // TOGGLE 1
                4: command = 16'h9362; // JMP 2
                default: command = 16'h8101; // enable
            endcase
        end
    endfunction

    reg [2:0] index, timer;
    reg [5:0] phase;
    reg [15:0] shift;
    assign mosi = shift[15];

    always @(posedge clk) begin
        if (!rst_n) begin
            index <= 0;
            timer <= 0;
            phase <= 0;
            shift <= 0;
            cs_n <= 1;
            sck <= 0;
            done <= 0;
        end else if (!done) begin
            timer <= timer + 1'b1;
            if (timer == 7) begin // eight system clocks per half-cycle
                phase <= phase + 1'b1;
                case (phase)
                    0: begin
                        cs_n <= 0;
                        shift <= command(index);
                    end
                    // Phases 1..32 generate 16 mode-0 clock pulses.
                    33: cs_n <= 1;
                    34: begin
                        phase <= 0;
                        if (index == 5)
                            done <= 1;
                        else
                            index <= index + 1'b1;
                    end
                    default: begin
                        sck <= phase[0];
                        if (!phase[0])
                            shift <= shift << 1;
                    end
                endcase
            end
        end
    end
endmodule
`default_nettype wire
