// Whole-board test of the UzeTang build: boot, load a ROM with the SNES pad, check the
// button mapping, then reset with the USER button in a game, during a ROM load and during
// the firmware copy, and load again each time (full-size slot only). usage: tb_uzetang sd.img board|micro
#include "Vtb_uzetang.h"
#include "verilated.h"
#include "svdpi.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <vector>

static std::vector<uint8_t> img;
extern "C" int sd_img_read(int a) { return (size_t)(unsigned)a < img.size() ? img[a] : 0; }
extern "C" void sd_img_write(int a, int d) { if ((size_t)(unsigned)a < img.size()) img[a] = d; }

enum { B = 1, Y = 2, SELECT = 4, START = 8, UP = 16, DOWN = 32, LEFT = 64, RIGHT = 128, A = 256, X = 512, L = 1024, R = 2048 };

struct SnesPad {
    int held = 0, pos = 0, clk_r = 1;
    int out(int strb, int clk) {
        if (strb) pos = 0; else if (clk && !clk_r) pos++;
        clk_r = clk;
        return pos < 12 ? !(held >> pos & 1) : pos < 16;
    }
};

static Vtb_uzetang top;
static SnesPad p1, p2;
static uint64_t cycles;
static uint8_t osd[256][256][3];
static double ms() { return cycles / 54e3; }

static void fail(const char *what) {
    printf("[%8.1f ms] FAIL: %s (blocks %u, joy1 %03x joy2 %03x, sdram %u flash %u sd %u)\n", ms(), what,
           top.sd_blocks_read, top.joy1, top.joy2, top.sdram_errors, top.flash_errors, top.sd_errors);
    FILE *f = fopen("fail.ppm", "wb"); fprintf(f, "P6\n256 224\n255\n"); fwrite(osd, 1, 224 * 256 * 3, f); fclose(f);
    exit(1);
}
static void tick() {
    static int xh[8], yh[8];
    top.joy1_data = p1.out(top.joy1_strb, top.joy1_clk);
    top.joy2_data = p2.out(top.joy2_strb, top.joy2_clk);
    top.clk = 1; top.eval(); top.clk = 0; top.eval();
    cycles++;
    for (int i = 7; i; i--) { xh[i] = xh[i - 1]; yh[i] = yh[i - 1]; }
    xh[0] = top.overlay_x; yh[0] = top.overlay_y;
    uint8_t *p = osd[yh[3]][xh[3]];
    for (int c = 0; c < 3; c++) p[c] = (top.overlay_color >> (5 * c) & 31) << 3;
}
static void run(double t) { for (uint64_t n = t * 54e3; n; n--) tick(); }
static void until(const char *what, double limit, std::function<bool()> f) {
    double t = ms();
    while (!f()) { if (ms() - t > limit) fail(what); tick(); }
    printf("[%8.1f ms] %s (after %.1f ms)\n", ms(), what, ms() - t);
    fflush(stdout);
}
static void shot(const char *name) {
    FILE *f = fopen(name, "wb");
    fprintf(f, "P6\n256 224\n255\n");
    fwrite(osd, 1, 224 * 256 * 3, f);
    fclose(f);
}
static void user_button() {
    top.btn_user = 1; run(3); top.btn_user = 0; run(2);     // contact bounce
    top.btn_user = 1; run(60);
    if (top.md_on || top.loading || !top.overlay) fail("USER button did not reset the board");
    if (!top.sd_cs_n) fail("card not deselected during reset");
    top.btn_user = 0; run(40);
    if (top.sd_cs_n) fail("card select did not come back");
    printf("[%8.1f ms] USER button released\n", ms());
}
// wait for the file list, then open the first entry with the SNES A button
static void menu_ready() {
    uint32_t n = top.sd_blocks_read;
    until("menu is reading the card", 1500, [&] { return top.sd_blocks_read != n; });
    double quiet = ms(); uint32_t last = top.sd_blocks_read;
    while (ms() - quiet < 60) { tick(); if (top.sd_blocks_read != last) { last = top.sd_blocks_read; quiet = ms(); } }
    printf("[%8.1f ms] menu ready, %u blocks read\n", ms(), last - n);
}
static void start_load() {
    p1.held = A;
    until("ROM loading", 500, [&] { return top.loading; });
    p1.held = 0;
}

int main(int argc, char **argv) {
    Verilated::commandArgs(argc, argv);
    FILE *f = argc > 2 ? fopen(argv[1], "rb") : nullptr;
    if (!f) return printf("usage: tb_uzetang sd.img board|micro\n"), 1;
    int c;
    while ((c = fgetc(f)) != EOF) img.push_back(c);
    fclose(f);
    top.card_in_board_slot = !strcmp(argv[2], "board");
    printf("card in the %s slot\n", top.card_in_board_slot ? "full-size" : "micro SD");

    menu_ready(); shot("menu.ppm");
    start_load();
    until("game running", 20000, [&] { return top.md_on && !top.overlay; });
    uint32_t words = top.rom_words;
    run(40);

    // SNES -> Genesis {Z Y X Mode Start C B A Up Down Left Right}
    const struct { int snes, md; const char *name; } map[] = {
        {Y, 0x010, "Y=A"}, {B, 0x020, "B=B"}, {A, 0x040, "A=C"}, {START, 0x080, "START=Start"},
        {L, 0x200, "L=X"}, {X, 0x400, "X=Y"}, {R, 0x800, "R=Z"}, {SELECT, 0x100, "SELECT=Mode"},
        {UP, 8, "Up"}, {DOWN, 4, "Down"}, {LEFT, 2, "Left"}, {RIGHT, 1, "Right"}};
    for (auto &m : map) {
        p1.held = m.snes; p2.held = 0; run(26);
        if (top.joy1 != m.md || top.joy2) fail(m.name);
        p1.held = 0; p2.held = m.snes; run(26);
        if (top.joy2 != m.md || top.joy1) fail(m.name);
        if (top.overlay) fail("a single button opened the menu");
    }
    p2.held = 0;
    printf("[%8.1f ms] button mapping correct on both pads\n", ms());

    if (!top.card_in_board_slot) {      // the rest does not depend on the slot
        if (top.sdram_errors || top.flash_errors || top.sd_errors) fail("memory model errors");
        puts("UzeTang board test (micro SD slot): all passed");
        return 0;
    }
    p1.held = SELECT | START;
    until("SELECT+START opened the menu", 200, [&] { return top.overlay; });
    p1.held = 0; run(120); shot("options.ppm");

    puts("-- reset while a game is running");
    p1.held = SELECT | START; run(40); p1.held = 0;
    until("game resumed", 300, [&] { return !top.overlay; });
    user_button(); menu_ready(); start_load();
    puts("-- reset during a ROM load");
    until("load in progress", 3000, [&] { return top.rom_words > 3000; });
    run(0.137);
    user_button(); run(100);
    puts("-- reset while the firmware is being copied from flash");
    user_button(); menu_ready(); start_load();
    until("game running", 20000, [&] { return top.md_on && !top.overlay; });
    if (top.rom_words != words) fail("ROM size differs after the resets");
    run(40);
    printf("errors: sdram %u flash %u sd %u; ROM words checked %u\n", top.sdram_errors, top.flash_errors,
           top.sd_errors, top.rom_writes_checked);
    // one "refresh gap" per reset is expected: the SDRAM is not refreshed while the button is
    // held, and everything in it is loaded again afterwards
    if (top.sdram_errors != 3 || top.flash_errors || top.sd_errors) fail("memory model errors");
    puts("UzeTang board test: all passed");
    return 0;
}
