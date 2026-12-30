// The UzeTang Board build of mdtang_top with SDRAM, SPI flash and SD card models. The C++
// driver (tb_uzetang.cpp) plays the SNES pads and the USER button. The PLL stubs run HDMI
// from clk_sys, which is enough to scan out the menu.
module tb_uzetang (
    input         clk,              // 54 MHz
    input         joy1_data, joy2_data, btn_user, card_in_board_slot,
    output        joy1_strb, joy1_clk, joy2_strb, joy2_clk,
    output        audio_l, audio_r, sd_cs_n,
    output        md_on, loading, overlay,
    output  [7:0] overlay_x, overlay_y,
    output [14:0] overlay_color,
    output [11:0] joy1, joy2,       // as the Genesis sees them: Z Y X Mode Start C B A Up Down Left Right
    output [20:0] rom_words,
    output [31:0] sdram_errors, flash_errors, sd_errors, sd_blocks_read, rom_writes_checked
);

wire        flash_cs_n, flash_sck, flash_mosi, flash_miso, sd_clk, sd_cmd, bsd_clk, bsd_cmd, bsd_cs_n;
wire        sd_miso, O_clk, O_cke;
wire [3:0]  cmd, dqm;
wire [10:0] sa;
wire [1:0]  ba;
wire [31:0] dq, dq_in;
wire        slot_clk = card_in_board_slot ? bsd_clk : sd_clk;
wire        slot_cmd = card_in_board_slot ? bsd_cmd : sd_cmd;

mdtang_top dut (
    .sys_clk(clk),
    .flash_spi_cs_n(flash_cs_n), .flash_spi_clk(flash_sck), .flash_spi_mosi(flash_mosi),
    .flash_spi_miso(flash_miso), .flash_spi_wp_n(), .flash_spi_hold_n(),
    .sd_clk(sd_clk), .sd_cmd(sd_cmd), .sd_dat0(card_in_board_slot | sd_miso), .sd_dat1(), .sd_dat2(), .sd_dat3(sd_cs_n),
    .bsd_clk(bsd_clk), .bsd_cmd(bsd_cmd), .bsd_dat0(~card_in_board_slot | sd_miso), .bsd_dat3(bsd_cs_n),
    .UART_RXD(1'b1), .UART_TXD(),
    .joy1_strb(joy1_strb), .joy1_clk(joy1_clk), .joy1_data(joy1_data),
    .joy2_strb(joy2_strb), .joy2_clk(joy2_clk), .joy2_data(joy2_data), .btn_user(btn_user),
    .audio_jack_l(audio_l), .audio_jack_r(audio_r),
    .O_sdram_clk(O_clk), .O_sdram_cke(O_cke), .O_sdram_cs_n(cmd[3]), .O_sdram_ras_n(cmd[2]),
    .O_sdram_cas_n(cmd[1]), .O_sdram_wen_n(cmd[0]), .IO_sdram_dq(dq), .O_sdram_addr(sa),
    .O_sdram_dqm(dqm), .O_sdram_ba(ba),
    .led(), .tmds_clk_n(), .tmds_clk_p(), .tmds_d_n(), .tmds_d_p()
);
assign dq = dut.sdram_dq_oe ? 32'bz : dq_in;

assign md_on = dut.md_on;
assign loading = dut.loading;
assign overlay = dut.overlay;
assign overlay_x = dut.overlay_x;
assign overlay_y = dut.overlay_y;
assign overlay_color = dut.overlay_color;
assign joy1 = dut.core.joy1;
assign joy2 = dut.core.joy2;
assign rom_words = dut.core.ld_cnt;

sdram_model #(.PRELOAD(0), .ROM_BYTES(4194304)) chip (
    .clk(clk), .cmd(cmd), .a(sa), .ba(ba), .dqm(dqm), .dq_out(dut.sdram_dq_out), .dq_oe(dut.sdram_dq_oe),
    .dq_in(dq_in), .errors(sdram_errors), .rom_writes_checked(rom_writes_checked), .refreshes(),
    .max_refresh_gap_cycles()
);
spiflash_model #(.HEX("fw8.hex"), .SIZE(262144)) flash (
    .clk(clk), .cs_n(flash_cs_n), .sck(flash_sck), .mosi(flash_mosi), .miso(flash_miso), .errors(flash_errors)
);
sd_card_model sd (
    .clk(clk), .sck(slot_clk), .mosi(slot_cmd), .miso(sd_miso), .errors(sd_errors), .blocks_read(sd_blocks_read)
);
endmodule

module rPLL #(parameter FCLKIN = "27", parameter DYN_IDIV_SEL = "false", parameter IDIV_SEL = 0,
    parameter DYN_FBDIV_SEL = "false", parameter FBDIV_SEL = 0, parameter DYN_ODIV_SEL = "false",
    parameter ODIV_SEL = 8, parameter PSDA_SEL = "0000", parameter DYN_DA_EN = "false",
    parameter DUTYDA_SEL = "1000", parameter CLKOUT_FT_DIR = 1'b1, parameter CLKOUTP_FT_DIR = 1'b1,
    parameter CLKOUT_DLY_STEP = 0, parameter CLKOUTP_DLY_STEP = 0, parameter CLKFB_SEL = "internal",
    parameter CLKOUT_BYPASS = "false", parameter CLKOUTP_BYPASS = "false", parameter CLKOUTD_BYPASS = "false",
    parameter DYN_SDIV_SEL = 2, parameter CLKOUTD_SRC = "CLKOUT", parameter CLKOUTD3_SRC = "CLKOUT",
    parameter DEVICE = "GW2AR-18C")
(
    output CLKOUT, output LOCK, output CLKOUTP, output reg CLKOUTD, output CLKOUTD3,
    input RESET, input RESET_P, input CLKIN, input CLKFB,
    input [5:0] FBDSEL, input [5:0] IDSEL, input [5:0] ODSEL,
    input [3:0] PSDA, input [3:0] DUTYDA, input [3:0] FDLY
);
assign CLKOUT = CLKIN;
assign CLKOUTP = CLKIN;
assign CLKOUTD3 = CLKIN;
assign LOCK = 1'b1;
always @(negedge CLKIN) CLKOUTD <= ~CLKOUTD;
endmodule

module CLKDIV #(parameter DIV_MODE = 2, parameter GSREN = "false")
    (output CLKOUT, input HCLKIN, input RESETN, input CALIB);
assign CLKOUT = HCLKIN;
endmodule

module ELVDS_OBUF (input I, output O, output OB);
assign O = I;
assign OB = ~I;
endmodule

module OSER10 #(parameter GSREN = "false", parameter LSREN = "true")
    (output Q, input D0, D1, D2, D3, D4, D5, D6, D7, D8, D9, input PCLK, input FCLK, input RESET);
assign Q = D0;
endmodule
