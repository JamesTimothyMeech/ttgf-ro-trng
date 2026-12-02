/*
 * project.v - ring-oscillator true random number generator (Tiny Tapeout micro tile, GF180MCU)
 *
 * SPDX-FileCopyrightText: 2026 James T. Meech
 * SPDX-License-Identifier: Apache-2.0
 *
 * Entropy: three free-running rings (11, 13, 17 stages). Their phase jitter is sampled
 * by `clk` through a two-flop synchronizer. A slower `clk` lets more jitter build up
 * between samples, which gives more entropy per bit.
 *
 * ui_in[0]    RUN     1 = rings run. Also gated by rst_n, so reset stops and flushes them.
 * ui_in[2:1]  MODE    0 data, 1 status, 2 ring divider, 3 binomial sample
 * ui_in[4:3]  SRC     0 = XOR of all rings, 1 = ring A (11), 2 = ring B (13), 3 = ring C (17)
 * ui_in[5]    HOLD    1 = freeze the shift register and counters so they can be read
 * ui_in[6]    DEBIAS  1 = von Neumann debiased bits, 0 = raw bits
 * ui_in[7]    unused
 *
 * uo_out, MODE 0:   the last 8 bits of the stream (newest in bit 0)
 * uo_out, MODE 1:   {byte count[3:0], bit count[2:0], raw bit}
 * uo_out, MODE 2:   {2'b00, raw bit, ring/32, ring/16, ring/8, ring/4, ring/2}
 *                   of ring A (SRC 0 or 1), B (SRC 2) or C (SRC 3). Reset after changing SRC.
 * uo_out, MODE 3:   {4'b0000, number of 1s in the last 8 bits}: a Binomial(8, 1/2) sample,
 *                   0..8, mean 4, variance 2, a coarse approximation of a Gaussian.
 *                   Read one sample per 8 new bits (after a byte completes) so samples
 *                   do not overlap.
 *
 * Build with RO_FALLBACK_LFSR defined to replace the rings by an 8-bit LFSR (no
 * combinational loops) if the flow will not accept them; the divider then reads 0.
 */

`default_nettype none

module tt_um_jamestimothymeech_ro_trng (
    input  wire [7:0] ui_in,   // Dedicated inputs
    output wire [7:0] uo_out,  // Dedicated outputs
    input  wire       clk,     // clock
    input  wire       rst_n    // reset_n - low to reset
);

  wire       run = ui_in[0];
  wire [1:0] mode = ui_in[2:1];
  wire [1:0] src = ui_in[4:3];
  wire       hold = ui_in[5];
  wire       debias = ui_in[6];

  // ---------------------------------------------------------------- entropy source
  wire ring_en = run & rst_n;
  /* verilator lint_off UNOPTFLAT */
  wire ring_a, ring_b, ring_c;  // each is part of a deliberate combinational loop
  /* verilator lint_on UNOPTFLAT */

`ifndef RO_FALLBACK_LFSR
  ro_bank u_bank (
      .en    (ring_en),
      .ring_a(ring_a),
      .ring_b(ring_b),
      .ring_c(ring_c)
  );
`else
  // Pseudo-random stand-in, clocked by clk: NOT a true random source.
  reg [7:0] lfsr;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) lfsr <= 8'h01;
    else if (ring_en) lfsr <= {lfsr[6:0], lfsr[7] ^ lfsr[5] ^ lfsr[4] ^ lfsr[3]};
  assign ring_a = lfsr[0];
  assign ring_b = lfsr[3];
  assign ring_c = lfsr[6];
`endif

  reg entropy;
  always @(*)
    case (src)
      2'd0: entropy = ring_a ^ ring_b ^ ring_c;
      2'd1: entropy = ring_a;
      2'd2: entropy = ring_b;
      default: entropy = ring_c;
    endcase

  // Two-flop synchronizer: the first flop is allowed to go metastable.
  reg [1:0] sync;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) sync <= 2'b00;
    else sync <= {sync[0], entropy};
  wire raw = sync[1];

  // ---------------------------------------------------------------- bit stream
  // With DEBIAS, a von Neumann debiaser takes non-overlapping pairs of raw bits:
  // 01 -> 0, 10 -> 1, 00 and 11 are dropped. Otherwise every raw bit is used.
  reg vn_phase, vn_first;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      vn_phase <= 1'b0;
      vn_first <= 1'b0;
    end else begin
      vn_phase <= ~vn_phase;
      if (!vn_phase) vn_first <= raw;
    end

  wire bit_ready = debias ? (vn_phase && (vn_first != raw)) : 1'b1;
  wire bit_val = debias ? vn_first : raw;

  // ---------------------------------------------------------------- byte assembly
  // A byte is complete whenever bit count wraps to 0; byte count then increments.
  // HOLD freezes all three, so a host can read the shift register and the counters.
  reg [7:0] shreg;
  reg [2:0] bitcnt;
  reg [3:0] bytecnt;

  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      shreg   <= 8'h00;
      bitcnt  <= 3'd0;
      bytecnt <= 4'd0;
    end else if (bit_ready && !hold) begin
      shreg  <= {shreg[6:0], bit_val};
      bitcnt <= bitcnt + 3'd1;
      if (bitcnt == 3'd7) bytecnt <= bytecnt + 4'd1;
    end

  // ---------------------------------------------------------------- binomial sample
  // Population count of the shift register: the sum of 8 random bits is Binomial(8, 1/2),
  // the simplest non-uniform random variate there is (Irwin-Hall / central limit idea).
  wire [3:0] popcount = {3'b000, shreg[0]} + {3'b000, shreg[1]} + {3'b000, shreg[2]} +
                        {3'b000, shreg[3]} + {3'b000, shreg[4]} + {3'b000, shreg[5]} +
                        {3'b000, shreg[6]} + {3'b000, shreg[7]};

  // ---------------------------------------------------------------- ring divider
  // A ripple counter clocked by the ring itself: uo_out[4] = ring/32 is slow enough
  // (about 3-5 MHz) to measure with the RP2040 or a scope, to see the ring
  // frequency drift with supply voltage and temperature.
  wire [4:0] div;
`ifndef RO_FALLBACK_LFSR
  wire div_clk = (src == 2'd2) ? ring_b : (src == 2'd3) ? ring_c : ring_a;
  wire [5:0] div_clk_chain;
  assign div_clk_chain[0] = div_clk;

  genvar i;
  generate
    for (i = 0; i < 5; i = i + 1) begin : g_div
      // Each stage toggles on the falling edge of the previous stage's output (an up-count);
      // stage 0 toggles on the rising edge of the ring.
      ro_tff #(.NEG(i != 0)) u_tff (
          .clk  (div_clk_chain[i]),
          .rst_n(rst_n),
          .q    (div_clk_chain[i+1])
      );
    end
  endgenerate
  assign div = div_clk_chain[5:1];
`else
  assign div = 5'd0;
`endif

  // ---------------------------------------------------------------- outputs
  reg [7:0] out;
  always @(*)
    case (mode)
      2'd1: out = {bytecnt, bitcnt, raw};
      2'd2: out = {2'b00, raw, div};
      2'd3: out = {4'b0000, popcount};
      default: out = shreg;
    endcase
  assign uo_out = out;

  wire _unused = &{ui_in[7], 1'b0};

endmodule

// Toggle flip-flop with asynchronous reset, for the ripple divider.
module ro_tff #(
    parameter NEG = 0  // 1 = toggle on the falling clock edge
) (
    input  wire clk,
    input  wire rst_n,
    output reg  q
);
  wire c = NEG ? ~clk : clk;
  always @(posedge c or negedge rst_n)
    if (!rst_n) q <= 1'b0;
    else q <= ~q;
endmodule
