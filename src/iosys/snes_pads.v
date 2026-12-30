// Two SNES pads (UzeTang Board). Same protocol and timing as SNESTang's controller_snes.v
// (nand2mario, GPL-3.0), but both pads share one scanner: the FPGA is nearly full.
//
// Every ~12 ms: a 12 us latch pulse, then 16 clock pulses of 6 us low / 6 us high. A pad
// shifts its next button out on each rising edge, and the line is sampled as the clock
// falls: B Y Select Start Up Down Left Right A X L R, then four bits that read released.
module snes_pads #(
    parameter FREQ = 54_000_000
) (
    input             clk,
    input       [1:0] data,             // {pad 2, pad 1}, low = pressed, pulled up
    output reg        strb = 1'b0,
    output reg        sclk = 1'b1,
    // active high {R, L, X, A, Right, Left, Down, Up, Start, Select, Y, B}
    // = Genesis {Z, X, Y, C, Right, Left, Down, Up, Start, Mode, A, B}
    output reg [11:0] btns1 = 12'd0,
    output reg [11:0] btns2 = 12'd0,
    output reg  [1:0] present = 2'b00,
    output reg        scan_done = 1'b0  // pulses after each scan
);

localparam STEP = FREQ / 1_000_000 * 6;     // 6 us

reg [$clog2(STEP)-1:0] div = 0;
reg [10:0] t = 11'd0;                   // 6 us steps, 2048 = 12.3 ms per scan
reg [1:0]  d_s1 = 2'b11, d_s2 = 2'b11;
reg [15:0] sr1 = 16'd0, sr2 = 16'd0;    // pressed = 1; bit 0 = B at the end

// All four trailing bits low is a line stuck low or a NES pad, not a SNES pad
wire ok1 = ~&sr1[15:12];
wire ok2 = ~&sr2[15:12];

always @(posedge clk) begin
    {d_s2, d_s1} <= {d_s1, data};
    scan_done <= 1'b0;
    div <= div + 1'd1;
    if (div == STEP - 1) begin
        div <= 0;
        t <= t + 11'd1;
        strb <= t == 11'd0 || t == 11'd1;
        if (t >= 11'd3 && t <= 11'd34) begin
            sclk <= ~t[0];              // falls entering odd steps, rises entering even ones
            if (t[0]) begin
                sr1 <= {~d_s2[0], sr1[15:1]};
                sr2 <= {~d_s2[1], sr2[15:1]};
            end
        end
        if (t == 11'd35) begin
            btns1 <= ok1 ? sr1[11:0] : 12'd0;
            btns2 <= ok2 ? sr2[11:0] : 12'd0;
            // An empty port only ever reads 1s. A pad reads 0 after its 16th bit; some
            // clones do not, so any button press also counts. Stays set once a pad is seen.
            if (ok1 && (~d_s2[0] || sr1[11:0] != 0)) present[0] <= 1'b1;
            if (ok2 && (~d_s2[1] || sr2[11:0] != 0)) present[1] <= 1'b1;
            scan_done <= 1'b1;
        end
    end
end

endmodule
