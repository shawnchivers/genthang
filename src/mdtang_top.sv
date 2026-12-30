// Gen Thang (Mega Drive / Genesis) on the Tang Nano 20K (GW2AR-18C) - board top level.
//
// ROMs are picked from the TF card with the on-screen menu (iosys + PicoRV32
// firmware at SPI flash 0x500000). Video and audio over HDMI (720p). Controllers by
// build variant (GT_PAD, see build.tcl): two Genesis pads on DB9, 12 direct buttons
// with the Nano speaker (handheld), or the UzeTang Board (two SNES pads, full-size SD
// socket, RCA audio, USER button = reset). Mode+Start or Start+A+B+C = menu.
// Game and menu logic live in md20k_core; this file holds clocks, pads and HDMI.
`include "pad_config.vh"

module mdtang_top (
    input        sys_clk,           // 27MHz crystal
`ifdef GT_EXT_MCLK
    input        mclk_in,           // 53.766MHz from the MS5351 CLK0 (set via the BL616: pll_clk O0=53766K -s)
`endif

    // SPI flash (menu firmware at 0x500000)
    output       flash_spi_cs_n,
    output       flash_spi_clk,
    output       flash_spi_mosi,
    input        flash_spi_miso,
    output       flash_spi_wp_n,
    output       flash_spi_hold_n,

    // on-board TF card slot
    output       sd_clk,
    output       sd_cmd,
    input        sd_dat0,
    output       sd_dat1,
    output       sd_dat2,
    output       sd_dat3,

    // firmware debug console (on-board USB serial)
    input        UART_RXD,
    output       UART_TXD,

`ifdef GT_PAD_DB9
    // Genesis pads on DB9: {pin 9, pin 6, pins 4, 3, 2, 1}, pin 7 = TH
    input  [5:0] db9_d,
    output       db9_th,
    input  [5:0] db9b_d,
    output       db9b_th,
`elsif GT_PAD_RAW
    // btn_n[0..11] buttons to GND: B, A, Mode, Start, Up, Down, Left, Right, C, Y, X, Z
    input [11:0] btn_n,
`elsif GT_PAD_UZETANG
    // SNES pads
    output       joy1_strb,
    output       joy1_clk,
    input        joy1_data,
    output       joy2_strb,
    output       joy2_clk,
    input        joy2_data,
    input        btn_user,          // USER button, high when pressed: restarts to the menu
    // full-size SD socket, same SPI signals as the on-board slot
    output       bsd_clk,
    output       bsd_cmd,
    input        bsd_dat0,
    output       bsd_dat3,
`endif

    // line-out (3.5 mm jack, or the UzeTang Board's RCA jacks): 1-bit audio, RC-filtered
    // off board (see README)
    output       audio_jack_l,
    output       audio_jack_r,
`ifdef GT_PAD_RAW
    // on-board MAX98357A speaker amplifier, muted while headphones are plugged in
    output       i2s_bclk,
    output       i2s_lrck,
    output       i2s_din,
    output       spk_en,
    input        hp_det,            // jack switch: high = headphones in (internal pull-up)
`endif

    // embedded SDRAM (fixed connections, not in the .cst)
    output       O_sdram_clk,
    output       O_sdram_cke,
    output       O_sdram_cs_n,
    output       O_sdram_cas_n,
    output       O_sdram_ras_n,
    output       O_sdram_wen_n,
    inout [31:0] IO_sdram_dq,
    output [10:0] O_sdram_addr,
    output [3:0] O_sdram_dqm,
    output [1:0] O_sdram_ba,

    output [1:0] led,               // active low: [0] game running, [1] loading ROM

    output       tmds_clk_n,
    output       tmds_clk_p,
    output [2:0] tmds_d_n,
    output [2:0] tmds_d_p
);

`ifdef GT_EXT_MCLK
// 53.766MHz: the 896,040-MCLK NTSC frame runs at 60.004Hz, just above the 60.00Hz HDMI
// frame, so the frame lock only pauses ~1 us per frame (and the sound chips are ~2
// cents sharp instead of ~10). Small margin for the MS5351's own crystal tolerance.
localparam FREQ = 53_766_000;
`else
localparam FREQ = 54_000_000;
`endif

// Clocks -------------------------------------------------------------------------------
wire clk_sys, clk_z80, hclk, hclk5, pll_sys_lock, pll_hdmi_lock;

`ifdef GT_EXT_MCLK
gowin_pll_sys #(.EXT_MCLK(1)) pll_sys (
    .clkin(mclk_in),
`else
gowin_pll_sys pll_sys (
    .clkin(sys_clk),
`endif .clkout(clk_sys), .clkoutp(O_sdram_clk), .clkoutd(clk_z80), .lock(pll_sys_lock)
);

gowin_pll_hdmi pll_hdmi (
   .clkin(sys_clk), .clkout(hclk5), .lock(pll_hdmi_lock));

CLKDIV #(.DIV_MODE(5)) hdmi_div5 (
    .CLKOUT(hclk), .HCLKIN(hclk5), .RESETN(pll_hdmi_lock), .CALIB(1'b0)
);

// Core ----------------------------------------------------------------------------------
wire [3:0]  sdram_cmd;
wire [31:0] sdram_dq_out;
wire        sdram_dq_oe;
wire [3:0]  red, green, blue;
wire        hsync, hblank, vblank, ce_pix, pause_core, md_on, loading, overlay;
wire [7:0]  overlay_x, overlay_y;
wire [14:0] overlay_color;
wire [9:0]  video_opt;
wire [1:0]  resolution;
wire        transp, interlace;
wire [2:0]  depth;
wire [15:0] audio_left, audio_right;
wire [11:0] pad1, pad2;             // {R, L, X, A, Right, Left, Down, Up, Start, Select, Y, B}
wire [1:0]  pad_six, pad_present;

assign {O_sdram_cs_n, O_sdram_ras_n, O_sdram_cas_n, O_sdram_wen_n} = sdram_cmd;
assign O_sdram_cke = 1'b1;
assign IO_sdram_dq = sdram_dq_oe ? sdram_dq_out : 32'bz;
assign flash_spi_wp_n = 1'b1;
assign flash_spi_hold_n = 1'b1;

`ifdef GT_PAD_DB9
genesis_pad #(.FREQ(FREQ)) db9 (.clk(clk_sys), .d(db9_d), .th(db9_th), .btns(pad1), .six(pad_six[0]), .present(pad_present[0]));
genesis_pad #(.FREQ(FREQ)) db9b (.clk(clk_sys), .d(db9b_d), .th(db9b_th), .btns(pad2), .six(pad_six[1]), .present(pad_present[1]));
`elsif GT_PAD_RAW
reg [11:0] btn_s1, btn_s2;
always @(posedge clk_sys) {btn_s2, btn_s1} <= {btn_s1, ~btn_n};
assign pad1 = btn_s2;
assign pad2 = 12'd0;
assign pad_six = 2'b11;
assign pad_present = 2'b11;
`elsif GT_PAD_UZETANG
wire joy_strb, joy_sclk, joy_scan;
snes_pads #(.FREQ(FREQ)) snes (
    .clk(clk_sys), .data({joy2_data, joy1_data}), .strb(joy_strb), .sclk(joy_sclk),
    .btns1(pad1), .btns2(pad2), .present(pad_present), .scan_done(joy_scan)
);
assign {joy2_strb, joy1_strb} = {2{joy_strb}};
assign {joy2_clk, joy1_clk} = {2{joy_sclk}};
assign pad_six = 2'b11;             // a SNES pad has all the 6-button pad's buttons

// USER button: sampled once per pad scan (~12 ms), so contact bounce and noise are ignored
reg [1:0] user_s = 2'b00;
always @(posedge clk_sys) if (joy_scan) user_s <= {user_s[0], btn_user};
wire user_reset = &user_s;
`endif

// SD card ---------------------------------------------------------------------------------
// Both of the UzeTang Board's slots get the same SPI signals. An empty slot reads high
// (pull-ups), so the AND of the two DAT0 lines is the slot that holds a card. The menu CPU
// ties the card select low; a reset raises it, which ends a transfer the reset cut short.
wire sd_miso, sd_cs_n;
`ifdef GT_PAD_UZETANG
wire core_reset = user_reset;
assign bsd_clk  = sd_clk;
assign bsd_cmd  = sd_cmd;
assign bsd_dat3 = sd_dat3;
assign sd_miso  = sd_dat0 & bsd_dat0;
assign sd_dat3  = sd_cs_n | user_reset;
`else
wire core_reset = 1'b0;
assign sd_miso  = sd_dat0;
assign sd_dat3  = sd_cs_n;
`endif

md20k_core #(.FREQ(FREQ),
`ifdef PICTURE_OPTS
    .PICTURE_OPTS(1),
`endif
`ifdef GT_ANAGLYPH
    .ANAGLYPH(1),
`endif
`ifdef GT_3BTN
    .THREE_BUTTON(1),
`endif
`ifdef GT_PAD_RAW
    .P2_SIX_BUTTON(0)
`else
`ifdef GT_PAD_UZETANG
    .SNES_PADS(1),
`endif
    .AUTO_PAD_TYPE(1),
    .P2_SIX_BUTTON(1)
`endif
) core (
    .clk_sys(clk_sys), .clk_z80(clk_z80), .hclk(hclk), .reset_req(core_reset),
    .flash_cs_n(flash_spi_cs_n), .flash_sck(flash_spi_clk),
    .flash_mosi(flash_spi_mosi), .flash_miso(flash_spi_miso),
    .sd_clk(sd_clk), .sd_cmd(sd_cmd), .sd_dat0(sd_miso), .sd_dat1(sd_dat1), .sd_dat2(sd_dat2),
    .sd_dat3(sd_cs_n), .uart_rx(UART_RXD), .uart_tx(UART_TXD),
    .pad(pad1), .pad2(pad2), .pad_six(pad_six), .pad_present(pad_present),
    .sdram_cmd(sdram_cmd), .sdram_a(O_sdram_addr), .sdram_ba(O_sdram_ba), .sdram_dqm(O_sdram_dqm),
    .sdram_dq_out(sdram_dq_out), .sdram_dq_oe(sdram_dq_oe), .sdram_dq_in(IO_sdram_dq),
    .pause_core(pause_core),
    .red(red), .green(green), .blue(blue), .hsync(hsync), .hblank(hblank), .vblank(vblank),
    .ce_pix(ce_pix), .resolution(resolution), .transp(transp), .depth(depth), .interlace(interlace), .audio_left(audio_left), .audio_right(audio_right),
    .overlay(overlay), .overlay_x(overlay_x), .overlay_y(overlay_y), .overlay_color(overlay_color),
    .video_opt(video_opt),
    .md_on(md_on), .loading(loading), .dbg_m68k_a()
);

assign led = ~{loading, md_on};

`ifdef GT_PAD_RAW
// The detect pin sits on the jack's ring switch contact, so with no plug it sees the
// right line-out. While no headphones are in, both line-outs carry a 27 MHz 50% square
// (the DAC's own silence pattern, removed by the RC filter), which leaves a clean DC
// level to read and keeps the coupling capacitors charged, so plugging in does not pop.
wire jack_l, jack_r, i2s_frame;
reg [1:0] hp_s = 2'b00;
reg [8:0] hp_cnt = 9'd0;
reg hp = 1'b0, idle = 1'b0;
always @(posedge clk_sys) begin
    idle <= ~idle;
    hp_s <= {hp_s[0], hp_det};
    if (hp_s[1] == hp) hp_cnt <= 9'd0;
    else if (i2s_frame) begin       // ~11 ms of a steady new level
        hp_cnt <= hp_cnt + 9'd1;
        if (&hp_cnt) hp <= hp_s[1];
    end
end
assign audio_jack_l = hp ? jack_l : idle;
assign audio_jack_r = hp ? jack_r : idle;
assign spk_en = ~hp;

i2s_tx speaker (
    .clk(clk_sys), .left(audio_left), .right(audio_right),
    .bclk(i2s_bclk), .lrck(i2s_lrck), .din(i2s_din), .frame(i2s_frame)
);
`else
wire jack_l, jack_r;
assign audio_jack_l = jack_l;
assign audio_jack_r = jack_r;
`endif

audio_dac jack (
    .clk(clk_sys), .left(audio_left), .right(audio_right),
    .out_l(jack_l), .out_r(jack_r)
);

// HDMI ----------------------------------------------------------------------------------
// there are 15 dummy pixels after VBLANK before the first HBLANK
reg ce_pix_r, hblank_r, hsync_seen;
reg [8:0] x;
reg [7:0] y;
always @(posedge clk_sys) begin
    ce_pix_r <= ce_pix;
    hblank_r <= hblank;
    if (vblank) begin
        y <= 0;
        hsync_seen <= 0;
    end
    if (hsync)
        hsync_seen <= 1;
    if (hsync_seen) begin
        if (ce_pix & ~ce_pix_r & ~hblank & ~vblank)
            x <= x + 1'd1;
        if (hblank) begin
            x <= 0;
            if (!hblank_r)
                y <= y + 1'd1;
        end
    end
end

// 720p reads a 224-line frame ~11% slower than the core writes it, so the core runs
// up to ~22 lines ahead by the bottom of the frame (3 screen lines per Genesis line after a
// 24-line bar for 224-line pictures; ~13 for 240 lines): the ring needs 32 lines.
framebuffer #(.WIDTH(320), .HEIGHT(240), .COLOR_BITS(4), .BUFFER_LINES(32)
`ifdef GT_NO_ADAPTIVE
    , .ADAPTIVE_BLEND(0)
`endif
`ifdef PICTURE_OPTS
    , .PICTURE_OPTS(1)
`endif
`ifdef GT_ANAGLYPH
    , .ANAGLYPH(1)
`endif
) fb (
    .clk(clk_sys), .resetn(md_on), .clk_pixel(hclk), .clk_5x_pixel(hclk5),
`ifdef GT_ANAGLYPH
    .ce_pix(ce_pix), .de(~hblank & ~vblank & hsync_seen),     // the 3D window also needs pixels after the line
`else
    .ce_pix(ce_pix & hsync_seen), .de(1'b0),
`endif
    .r(red), .g(green), .b(blue), .transp(transp), .depth(depth), .interlace(interlace), .x(x), .y(y),
    .width(resolution[0] ? 11'd320 : 11'd256), .height(resolution[1] ? 10'd240 : 10'd224),
    .audio_left(audio_left), .audio_right(audio_right),
    .overlay(overlay), .overlay_x(overlay_x), .overlay_y(overlay_y), .overlay_color(overlay_color),
    .video_opt(video_opt),
    .pause_core(pause_core),
    .tmds_clk_n(tmds_clk_n), .tmds_clk_p(tmds_clk_p), .tmds_d_n(tmds_d_n), .tmds_d_p(tmds_d_p)
);

endmodule
