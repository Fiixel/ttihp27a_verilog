// Each assertion checks one arbitrary transition. No assumed reset, inputs,
// legal opcodes or initial state. Only the first sample lacks a predecessor.
wire f_commit = spi_sync[0] && !last_cs_n && bit_count == 16;
wire f_ctrl = f_commit && command == 8'h81;
wire f_clear = !rst_n || (f_ctrl && payload[1]);
wire f_tick = enabled && (run ? !phase : step && !last_step);
wire f_issue = f_tick && !remaining;
wire f_pin = (sync2 >> arg[1:0]) & 1;
wire f_block = opcode == 4 && f_pin != arg[2];
wire [3:0] f_mask = 4'b0001 << arg[1:0];
wire f_branch = opcode == 6 || (opcode == 7 && arg[3] == sync2[0])
                || (opcode == 11 && x != 1);
wire f_valid_addr = (addr >= 16 && addr <= 23) ||
    (command[7] ? (addr == 1 || addr == 2 || addr == 9 || addr == 10) : addr <= 10);
wire f_rx = !cs_n && sck && !last_sck && bit_count <= 16;
wire f_tx = !cs_n && !sck && last_sck;

always @(posedge clk) begin
    assert (uio_out[7:4] == 0 && uio_oe[7:4] == 0 && !_unused);
    assert ({uio_out[3:0], uio_oe[3:0]} == {pins, directions});
    assert (uo_out == {irq, pc, captured[3:1], (!cs_n && reply[7])});
    assert (sync2 == ($past(rst_n) ? $past(sync1) : 0));
    assert (sync1 == ($past(rst_n) ? $past(uio_in[3:0]) : 0));
    assert (spi_sync == ($past(rst_n) ? $past(spi_meta) : 1));
    assert (spi_meta == ($past(rst_n) ? $past(ui_in[4:0]) : 1));
    assert ({last_step,last_cs_n,last_sck} ==
            ($past(rst_n) ? $past({step,cs_n,sck}) : 3'b010));

    if ($past(f_clear)) begin
        assert ({pc,remaining,pins,directions,captured,irq,isr,osr,x,phase} == 0);
    end else begin
        assert (pc == (!$past(f_issue) || $past(f_block) ? $past(pc) :
                $past(f_branch) ? $past(arg[2:0]) : $past(pc) + 3'd1));
        assert (remaining == (!$past(f_tick) ? $past(remaining) :
                $past(remaining) != 0 ? $past(remaining) - 4'd1 :
                $past(opcode) == 0 ? $past(arg) : 4'd0));
        assert (directions == ($past(f_issue && opcode == 2) ? $past(arg) : $past(directions)));
        assert (captured == ($past(f_issue && opcode == 5) ? $past(sync2 & arg) : $past(captured)));
        assert (irq == ($past(f_issue && (opcode == 5 || opcode == 12)) ||
                ($past(irq) && !$past(f_ctrl && payload[2]))));
        if ($past(f_issue && opcode == 1))
            assert (pins == $past(arg));
        else if ($past(f_issue && opcode == 3))
            assert ((pins ^ $past(pins)) == $past(arg));
        else if ($past(f_issue && opcode == 9))
            assert (pins == $past((pins & ~f_mask) | (osr[7] ? f_mask : 4'd0)));
        else assert (pins == $past(pins));

        assert (isr == ($past(f_issue && opcode == 8) ? $past({isr[6:0],f_pin}) : $past(isr)));
        assert (osr == ($past(f_commit && command == 8'h89) ? $past(payload) :
                $past(f_issue && opcode == 9) ? $past({osr[6:0],1'b0}) : $past(osr)));
        assert (x == ($past(f_commit && command == 8'h8a) ? $past(payload) :
                $past(f_issue && opcode == 10) ? $past({4'd0,arg}) :
                $past(f_issue && opcode == 11) ? $past(x) - 8'd1 : $past(x)));
        assert (phase == ($past(!enabled || !run || (f_commit && command == 8'h82)) ?
                8'd0 : $past(phase) == 0 ? $past(divider) : $past(phase) - 8'd1));
    end

    if (!$past(rst_n)) begin
        assert ({enabled,spi_error,divider,command,payload,reply,bit_count} == 0);
    end else begin
        assert (enabled == ($past(f_ctrl) ? $past(payload[0]) : $past(enabled)));
        assert (divider == ($past(f_commit && command == 8'h82) ? $past(payload) : $past(divider)));
        assert (spi_error == ($past(cs_n && !last_cs_n && (bit_count != 16 || !f_valid_addr)) ||
                ($past(spi_error) && !$past(f_ctrl && payload[3]))));
        assert (bit_count == ($past(cs_n) ? 5'd0 : $past(bit_count) + $past(f_rx)));
        assert (command == ($past(f_rx && bit_count == 7) ? $past({payload[6:0],mosi}) : $past(command)));
        assert (payload == ($past(f_rx) ? $past({payload[6:0],mosi}) : $past(payload)));
        assert (reply == ($past(cs_n) ? 8'd0 :
                !$past(f_tx) ? $past(reply) :
                $past(bit_count == 8 && !command[7]) ? $past(read_data) :
                $past({reply[6:0],1'b0})));
    end
end

genvar slot;
generate for (slot = 0; slot < 8; slot = slot + 1) begin: f_memory
    always @(posedge clk)
        assert (code_words[slot] == (!$past(rst_n) ? 8'd0 :
            $past(f_commit && command == 8'h90 + slot) ? $past(payload) : $past(code_words[slot])));
end endgenerate

// Register decoder, including unsupported addresses and status priority.
always @(posedge clk) begin
    assert (instruction == code_words[pc]);
    case (addr)
        0: assert (read_data == 4);
        1: assert (read_data == {7'd0,enabled});
        2: assert (read_data == divider);
        3: assert (read_data == {irq,spi_error,enabled && run,
             remaining != 0,(!remaining && f_block),pc});
        4: assert (read_data == {directions,pins});
        5: assert (read_data == {sync2,captured});
        6: assert (read_data == {4'd0,remaining});
        7: assert (read_data == instruction);
        8: assert (read_data == isr);
        9: assert (read_data == osr);
       10: assert (read_data == x);
       default: if (addr >= 16 && addr <= 23)
                    assert (read_data == code_words[addr[2:0]]);
                else assert (read_data == 0);
    endcase
end
