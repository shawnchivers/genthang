`timescale 1ns/1ps
// 720p output: raster, AVI, DVI, and whole-number scaling checked on the actual pixels the
// HDMI encoder sends (video_data while the TMDS channels are in video mode), for TV and LCD,
// 320/256-wide games, 224/240 lines, the menu and scanlines.
module display_modes_tb;
    reg clk = 0;
    always #5 clk = ~clk;
    reg [9:0] options = 0;
    reg [10:0] source_width = 320;
    reg [9:0] source_height = 224;
    reg overlay = 0;
    wire ecc_done, tmds_done;
    packet_ecc_check ecc_check(.clk(clk), .done(ecc_done));
    tmds_encoding_check tmds_check(.clk(clk), .done(tmds_done));
    framebuffer #(.ADAPTIVE_BLEND(0)) dut (
        .clk(clk), .resetn(1'b1), .clk_pixel(clk), .clk_5x_pixel(clk),
        .ce_pix(1'b0), .r(4'd0), .g(4'd0), .b(4'd0), .transp(1'b0), .depth(3'd0), .de(1'b0),
        .interlace(1'b0), .x(9'd0), .y(8'd0), .width(source_width), .height(source_height),
        .overlay(overlay), .overlay_color(15'h7fff), .video_opt(options),
        .audio_left(16'd0), .audio_right(16'd0),
        .pause_core(), .overlay_x(), .overlay_y(),
        .tmds_clk_n(), .tmds_clk_p(), .tmds_d_n(), .tmds_d_p()
    );

    function automatic [7:0] dac(input integer i);
        static int lv[16] = '{0, 27, 49, 71, 87, 103, 119, 130, 146, 157, 174, 190, 206, 228, 255, 255};
        return 8'(lv[i]);
    endfunction
    // Line-buffer pattern: every Genesis pixel of each ring slot has its own colour, with
    // channel values 1-13 so the DAC keeps them distinct.
    function automatic [11:0] code(input integer x, slot);
        return {4'(x % 13 + 1), 4'((x / 13) % 13 + 1), 4'(slot % 13 + 1)};
    endfunction
    function automatic [23:0] shown(input [11:0] c, input bit dim);
        reg [23:0] v;
        v = {dac(c[11:8]), dac(c[7:4]), dac(c[3:0])};
        return dim ? {1'b0, v[23:17], 1'b0, v[15:9], 1'b0, v[7:1]} : v;
    endfunction
    initial
        for (int slot = 0; slot < 32; slot++)
            for (int x = 0; x < 320; x++)
                dut.mem[slot * 320 + x] = code(x, slot);

    // Display settings (LCD, DVI) may only change at a frame start.
    bit old_lcd = 0, old_dvi = 0;
    always @(negedge clk) begin
        if ((dut.lcd != old_lcd || dut.dvi != old_dvi) && (dut.cx != 1 || dut.cy != 0))
            $fatal(1, "Display setting changed outside a frame boundary");
        old_lcd = dut.lcd;
        old_dvi = dut.dvi;
        if (dut.hdmi_first_line && !(dut.cy == 749 && dut.cx >= 1561 || dut.cy == 0 && dut.cx == 0))
            $fatal(1, "Core release outside the end of the frame (%0d,%0d)", dut.cx, dut.cy);
    end

    task automatic boundary;
        do @(negedge clk); while (dut.cx != 0 || dut.cy != 0);
    endtask

    // One frame. hx = screen pixels per Genesis pixel, left = first lit column, top = first
    // picture line. Every on-screen pixel is checked against its exact Genesis source.
    task automatic check_frame(input int hx, left, top, src_w, src_h, input bit scan, input string what);
        int pixels = 0, active_pixels = 0, hsync_pixels = 0, sum, col = -1, row = -1;
        int w = hx * src_w, v = 3 * src_h, lit = 0;
        bit prev_video = 0;
        do begin
            if (dut.hdmi.frame_width != 1650 || dut.hdmi.frame_height != 750 ||
                dut.hdmi.screen_width != 1280 || dut.hdmi.screen_height != 720)
                $fatal(1, "Wrong raster dimensions");
            if (dut.hdmi.hsync) hsync_pixels++;
            if (dut.cx < 1280 && dut.cy < 720) active_pixels++;
            if (dut.hdmi.mode == 1) begin               // a screen pixel goes out now
                if (!prev_video) begin              // each screen row starts here
                    col = 0;
                    row++;
                end else
                    col++;
                begin
                    int k = col - left, r = row - top;
                    bit in_pic = k >= 0 && k < w && r >= 0 && r < v;
                    reg [23:0] want;
                    if (!in_pic)
                        want = 0;
                    else if (overlay)
                        want = 24'hffffff;                  // the menu colour; never dimmed
                    else
                        want = shown(code(k / hx, (r / 3) % 32), scan && r % 3 == 2);
                    if (dut.hdmi.video_data !== want)
                        $fatal(1, "%s: screen (%0d,%0d) is %h, expected %h", what, col, row, dut.hdmi.video_data, want);
                    if (in_pic) lit++;
                end
            end
            if (dut.cx == 100 && dut.cy == 100 && !dut.dvi) begin
                if (dut.hdmi.true_hdmi_output.packet_picker.auxiliary_video_information_info_frame.packet_bytes[4] != 4)
                    $fatal(1, "Wrong HDMI AVI video identification code");
                // RGB, full range (Q=10), IT content (ITC=1) of type Game (CN=11): CTA-861 PB1/PB3/PB5
                if (dut.hdmi.true_hdmi_output.packet_picker.auxiliary_video_information_info_frame.packet_bytes[1][6:5] != 2'b00 ||
                    dut.hdmi.true_hdmi_output.packet_picker.auxiliary_video_information_info_frame.packet_bytes[3][7] != 1'b1 ||
                    dut.hdmi.true_hdmi_output.packet_picker.auxiliary_video_information_info_frame.packet_bytes[3][3:2] != 2'b10 ||
                    dut.hdmi.true_hdmi_output.packet_picker.auxiliary_video_information_info_frame.packet_bytes[5][5:4] != 2'b11)
                    $fatal(1, "AVI must say RGB, full range, IT content, Game");
                sum = 8'h82 + 2 + 13;
                for (int b = 0; b < 14; b++)
                    sum += int'(dut.hdmi.true_hdmi_output.packet_picker.auxiliary_video_information_info_frame.packet_bytes[b]);
                if ((sum & 255) != 0) $fatal(1, "Invalid AVI checksum");
            end
            if (dut.dvi && dut.hdmi.mode > 1) $fatal(1, "DVI emitted a data island or guard band");
            prev_video = dut.hdmi.mode == 1;
            pixels++;
            @(negedge clk);
        end while (dut.cx != 0 || dut.cy != 0);
        if (pixels != 1650 * 750 || active_pixels != 1280 * 720)
            $fatal(1, "Wrong frame duration or active pixel count");
        if (hsync_pixels != 750 * 40)
            $fatal(1, "Wrong H-sync pulse width");
        if (lit != w * v)
            $fatal(1, "%s: %0d picture pixels, expected %0d", what, lit, w * v);
        $display("  %s: %0dx%0d picture at (%0d,%0d), every pixel exact", what, w, v, left, top);
    endtask

    // Settings take effect at the next frame; run one frame to settle, then check one.
    task automatic frame(input [9:0] opt, input bit ov, input int sw, sh, hx, left, top, input string what);
        options = opt;
        overlay = ov;
        source_width = 11'(sw);
        source_height = 10'(sh);
        boundary();
        boundary();
        check_frame(hx, left, top, ov ? 256 : sw, ov ? 224 : sh, opt[1:0] != 0, what);
    endtask

    initial begin
        boundary();
        //            options ov  width height  hx left top
        frame(10'h000, 0, 320, 224, 3, 160, 24, "TV, 320x224");
        frame(10'h000, 0, 256, 224, 4, 128, 24, "TV, 256x224");
        frame(10'h000, 0, 320, 240, 3, 160,  0, "TV, 320x240");
        frame(10'h000, 0, 256, 240, 4, 128,  0, "TV, 256x240");
        frame(10'h002, 0, 320, 224, 3, 160, 24, "TV, 320x224, 50% scanlines");
        frame(10'h000, 1, 320, 224, 4, 128, 24, "TV, menu");
        frame(10'h020, 0, 320, 224, 4,   0, 24, "LCD, 320x224");
        frame(10'h020, 0, 256, 224, 5,   0, 24, "LCD, 256x224");
        frame(10'h020, 0, 320, 240, 4,   0,  0, "LCD, 320x240");
        frame(10'h022, 0, 256, 240, 5,   0,  0, "LCD, 256x240, 50% scanlines");
        frame(10'h020, 1, 320, 224, 5,   0, 24, "LCD, menu");
        frame(10'h010, 0, 320, 224, 3, 160, 24, "TV, DVI");
        frame(10'h0C0, 0, 320, 224, 3, 160, 24, "TV, unused bits 6-7 set");
        $display("Display modes: 720p raster, whole-number scaling (TV/LCD, H40/H32, 224/240, menu, scanlines), AVI and DVI passed");
        if (!ecc_done) $fatal(1, "Packet ECC check did not finish");
        if (!tmds_done) $fatal(1, "TMDS encoding check did not finish");
        $finish;
    end
    initial begin
        #800000000;
        $fatal(1, "Display test timed out");
    end
endmodule

module tmds_encoding_check(input clk, output reg done = 0);
    reg [7:0] pixel = 0;
    reg [2:0] mode = 0;
    wire [9:0] encoded;
    reg [8:0] q;
    reg [9:0] expected;
    int balance, ones, delta, input_ones;
    bit xnor_mode;
    tmds_channel dut(.clk_pixel(clk), .video_data(pixel), .data_island_data(4'd0),
                     .control_data(2'd0), .mode(mode), .tmds(encoded));
    initial begin
        @(negedge clk);
        for (int start = 0; start < 256; start++) begin
            mode = 0;
            balance = 0;
            @(negedge clk);
            mode = 1;
            for (int step = 0; step < 256; step++) begin
                pixel = 8'(start + step * 17);
                input_ones = 0;
                for (int b = 0; b < 8; b++) input_ones += int'(pixel[b]);
                xnor_mode = input_ones > 4 || (input_ones == 4 && !pixel[0]);
                q[0] = pixel[0];
                for (int b = 1; b < 8; b++) q[b] = q[b-1] ^ pixel[b] ^ xnor_mode;
                q[8] = !xnor_mode;
                ones = 0;
                for (int b = 0; b < 8; b++) ones += int'(q[b]);
                if (balance == 0 || ones == 4) begin
                    expected = {~q[8], q[8], q[8] ? q[7:0] : ~q[7:0]};
                    delta = (2 * ones - 8) * (q[8] ? 1 : -1);
                end else if ((balance > 0 && ones > 4) || (balance < 0 && ones < 4)) begin
                    expected = {1'b1, q[8], ~q[7:0]};
                    delta = 8 - 2 * ones + (q[8] ? 2 : 0);
                end else begin
                    expected = {1'b0, q[8], q[7:0]};
                    delta = 2 * ones - 8 - (q[8] ? 0 : 2);
                end
                @(posedge clk);
                #1;
                if (encoded !== expected) $fatal(1, "TMDS encoding differs from reference");
                balance += delta;
                @(negedge clk);
            end
        end
        done = 1;
        $display("TMDS encoding: 65,536 pixels match the running-disparity reference");
    end
endmodule

module packet_ecc_check(input clk, output reg done = 0);
    reg reset = 1, enable = 0;
    reg [23:0] header;
    reg [55:0] sub [3:0];
    wire [8:0] data_bits;
    wire [4:0] counter;
    reg [7:0] parity [4:0];
    reg [63:0] body;
    reg [31:0] head;
    reg [8:0] expected;
    int unsigned seed = 32'h93715ab1;
    packet_assembler dut(.clk_pixel(clk), .reset(reset), .data_island_period(enable),
                         .header(header), .sub(sub), .packet_data(data_bits), .counter(counter));
    function automatic [7:0] step_ecc(input [7:0] p, input bit b);
        return (p >> 1) ^ ((p[0] ^ b) ? 8'h83 : 8'h00);
    endfunction
    initial begin
        repeat (2) @(negedge clk);
        reset = 0;
        for (int packet = 0; packet < 128; packet++) begin
            enable = 0;
            seed = seed * 1664525 + 1013904223;
            header = seed[23:0];
            for (int s = 0; s < 4; s++) begin
                sub[s][31:0] = seed;
                seed = seed * 1664525 + 1013904223;
                sub[s][55:32] = seed[23:0];
            end
            for (int s = 0; s < 5; s++) parity[s] = 0;
            @(negedge clk);
            enable = 1;
            for (int pixel = 0; pixel < 32; pixel++) begin
                // Allow combinational packet selection to settle before comparing.
                #1;
                if (counter != pixel) $fatal(1, "Packet counter mismatch");
                head = {parity[4], header};
                expected[0] = head[pixel];
                for (int s = 0; s < 4; s++) begin
                    body = {parity[s], sub[s]};
                    expected[s+1] = body[2*pixel];
                    expected[s+5] = body[2*pixel+1];
                    if (pixel < 28)
                        parity[s] = step_ecc(step_ecc(parity[s], sub[s][2*pixel]), sub[s][2*pixel+1]);
                end
                if (pixel < 24) parity[4] = step_ecc(parity[4], header[pixel]);
                if (data_bits !== expected)
                    $fatal(1, "Packet %0d pixel %0d: payload/ECC %h expected %h (header %h, sub0 %h)",
                           packet, pixel, data_bits, expected, header, sub[0]);
                @(negedge clk);
            end
        end
        enable = 0;
        done = 1;
        $display("Packet mux sharing: 128 payloads and BCH parity match the independent reference");
    end
endmodule

module ELVDS_OBUF(input I, output O, OB);
    assign O = I;
    assign OB = ~I;
endmodule
