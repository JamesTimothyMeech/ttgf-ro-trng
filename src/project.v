/*
 * project.v - ring-oscillator true random number generator (Tiny Tapeout micro tile, GF180MCU)
 *
 * SPDX-FileCopyrightText: 2026 James T. Meech
 * SPDX-License-Identifier: Apache-2.0
 *
 * Three ring oscillators run freely. Every rising edge of clk samples one random bit from
 * them and shifts it into an 8-bit register.
 *
 *   ui_in[0]    RUN   1 = rings run (they also stop while rst_n is low)
 *   ui_in[2:1]  MODE  what uo_out shows:
 *                       0 = the last 8 random bits (newest in uo_out[0])
 *                       1 = a random number with the shape chosen by SHAPE
 *                       2 = the selected ring's frequency divided by 2, 4, 8, 16, 32 on
 *                           uo_out[0..4], and the newest random bit on uo_out[5]
 *                       3 = same as 0
 *   ui_in[4:3]  SRC   where the random bit comes from:
 *                       0 = all three rings XORed together
 *                       1 = ring A only, 2 = ring B only, 3 = ring C only
 *                     In MODE 2, SRC 0 and 1 both select ring A.
 *   ui_in[6:5]  SHAPE the distribution shown in MODE 1, all made from the last 8 bits:
 *                       0 = binomial:   how many of the 8 bits are 1 (0 to 8)
 *                       1 = triangular: low 4 bits + high 4 bits (0 to 30)
 *                       2 = geometric:  how many 0s come before the first 1, counting
 *                                       from the newest bit (0 to 7; 8 if all are 0)
 *                       3 = same as 0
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
  wire [1:0] shape = ui_in[6:5];

  // ---------------------------------------------------------------- the rings
  /* verilator lint_off UNOPTFLAT */
  wire ring_a, ring_b, ring_c;  // each comes from a deliberate combinational loop
  /* verilator lint_on UNOPTFLAT */

  ro_bank rings (
      .en    (run & rst_n),
      .ring_a(ring_a),
      .ring_b(ring_b),
      .ring_c(ring_c)
  );

  // ---------------------------------------------------------------- sampling
  reg entropy;
  always @(*)
    case (src)
      2'd0: entropy = ring_a ^ ring_b ^ ring_c;
      2'd1: entropy = ring_a;
      2'd2: entropy = ring_b;
      default: entropy = ring_c;
    endcase

  // The rings are not synchronised to clk, so the first flop can go metastable;
  // the second gives it a whole clock period to settle.
  reg [1:0] sync;
  reg [7:0] bits;  // the last 8 random bits, newest in bits[0]

  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      sync <= 2'b00;
      bits <= 8'h00;
    end else begin
      sync <= {sync[0], entropy};
      bits <= {bits[6:0], sync[1]};
    end

  // ---------------------------------------------------------------- shaped random numbers
  // All three are built from the same 8 random bits, so read one value every 8 clocks.

  // Binomial(8, 1/2): the sum of 8 fair bits. Mean 4, a coarse bell curve.
  wire [3:0] binomial = {3'b000, bits[0]} + {3'b000, bits[1]} + {3'b000, bits[2]} + {3'b000, bits[3]} +
                        {3'b000, bits[4]} + {3'b000, bits[5]} + {3'b000, bits[6]} + {3'b000, bits[7]};

  // Triangular: the sum of two uniform numbers from 0 to 15. Most likely 15, falling off
  // linearly to 0 and 30.
  wire [4:0] triangular = {1'b0, bits[3:0]} + {1'b0, bits[7:4]};

  // Geometric(1/2): the number of 0s before the first 1. Each value is half as likely as
  // the one before (1/2, 1/4, 1/8, ...): a discrete exponential distribution.
  reg [3:0] geometric;
  always @(*)
    casez (bits)
      8'b???????1: geometric = 4'd0;
      8'b??????10: geometric = 4'd1;
      8'b?????100: geometric = 4'd2;
      8'b????1000: geometric = 4'd3;
      8'b???10000: geometric = 4'd4;
      8'b??100000: geometric = 4'd5;
      8'b?1000000: geometric = 4'd6;
      8'b10000000: geometric = 4'd7;
      default:     geometric = 4'd8;
    endcase

  wire [7:0] shaped = (shape == 2'd1) ? {3'b000, triangular} :
                      (shape == 2'd2) ? {4'b0000, geometric} :
                                        {4'b0000, binomial};

  // ---------------------------------------------------------------- frequency divider
  // A 5-bit ripple counter clocked by the ring itself, so the ring frequency (~100-150 MHz)
  // can be measured on a pin: div[4] is the ring frequency / 32.
  wire       div_clk = (src == 2'd2) ? ring_b : (src == 2'd3) ? ring_c : ring_a;
  wire [4:0] div;

  toggle_ff div0 (.clk(div_clk), .rst_n(rst_n), .q(div[0]));
  toggle_ff div1 (.clk(~div[0]), .rst_n(rst_n), .q(div[1]));
  toggle_ff div2 (.clk(~div[1]), .rst_n(rst_n), .q(div[2]));
  toggle_ff div3 (.clk(~div[2]), .rst_n(rst_n), .q(div[3]));
  toggle_ff div4 (.clk(~div[3]), .rst_n(rst_n), .q(div[4]));

  // ---------------------------------------------------------------- outputs
  assign uo_out = (mode == 2'd1) ? shaped :
                  (mode == 2'd2) ? {2'b00, sync[1], div} :
                                   bits;

  wire _unused = &{ui_in[7], 1'b0};

endmodule

// Flip-flop that toggles on every rising clock edge.
module toggle_ff (
    input  wire clk,
    input  wire rst_n,
    output reg  q
);
  always @(posedge clk or negedge rst_n)
    if (!rst_n) q <= 1'b0;
    else q <= ~q;
endmodule
