// Unit test for snes_pads.v: SNES pads, a clone that does not end its data with 0s, a NES
// pad, a line stuck low and an empty port, with the protocol's timing checked on the way.
#include "Vsnes_pads.h"
#include <cstdio>
#include <cstdlib>

static const int CLK_PER_US = 54, SCAN = 2048 * 6 * CLK_PER_US;
enum Kind { NONE, SNES, CLONE, NES, STUCK };

struct Pad {                        // a 4021 shift register, active low
    Kind kind;
    int held = 0, pos = 0, clk_r = 1;
    int out(int strb, int clk) {
        if (strb) pos = 0;          // latched: first bit on the line
        else if (clk && !clk_r) pos++;
        clk_r = clk;
        if (kind == NONE) return 1;
        if (kind == STUCK) return 0;
        if (kind == NES) return pos < 8 ? !(held >> pos & 1) : 0;
        if (pos < 12) return !(held >> pos & 1);
        return pos < 16 || kind == CLONE;
    }
};

static int fails = 0;
static void check(bool ok, const char *what, int a = 0, int b = 0) {
    if (!ok) { printf("FAIL %s (%x, %x)\n", what, a, b); fails++; }
}

struct Bench {
    Vsnes_pads top;
    Pad p1, p2;
    int strb_w = 0, clk_w = 0, clk_r = 1, clks = 0, scans = 0;
    Bench(Kind a, Kind b) : p1{a}, p2{b} { top.clk = 0; top.eval(); }
    void run(int cycles) {
        while (cycles--) {
            top.data = p1.out(top.strb, top.sclk) | p2.out(top.strb, top.sclk) << 1;
            top.clk = 1; top.eval(); top.clk = 0; top.eval();
            if (top.strb) { strb_w++; clks = 0; check(top.sclk, "clock must be high during latch"); }
            else if (strb_w) { check(strb_w == 12 * CLK_PER_US, "latch width", strb_w); strb_w = 0; clk_w = 0; }
            clk_w++;
            if (top.sclk != clk_r) {
                check(clk_w >= 6 * CLK_PER_US, "clock phase too short", clk_w);
                clk_w = 0; clk_r = top.sclk; clks += !clk_r;
            }
            if (top.scan_done) { check(clks == 16, "16 clocks per scan", clks); scans++; }
        }
    }
};

int main() {
    srand(1);
    for (Kind k : {SNES, CLONE}) {
        Bench b(k, k);
        for (int i = 0; i < 40; i++) {              // each button alone, then random pairs of pads
            int a = i < 12 ? 1 << i : rand() & 0xFFF, c = i < 12 ? 1 << (11 - i) : rand() & 0xFFF;
            b.p1.held = a; b.p2.held = c;
            b.run(2 * SCAN);
            check(b.top.btns1 == a, "pad 1 buttons", b.top.btns1, a);
            check(b.top.btns2 == c, "pad 2 buttons", b.top.btns2, c);
        }
        check(b.top.present == 3, "both pads present", b.top.present);
        check(b.scans >= 79, "scans", b.scans);
    }
    { Bench b(SNES, NONE); b.run(3 * SCAN);         // seen without a button press
      check(b.top.present == 1, "idle pad present, empty port not", b.top.present);
      check(!b.top.btns1 && !b.top.btns2, "nothing pressed"); }
    { Bench b(NES, STUCK); b.p1.held = 1; b.run(3 * SCAN);
      check(!b.top.btns1 && !b.top.btns2 && !b.top.present, "NES pad and stuck line ignored", b.top.btns1, b.top.btns2); }
    printf("SNES pads: %s\n", fails ? "FAILED" : "all passed");
    return fails != 0;
}
