/*
 * sim_cells.v - behavioural stand-ins for the GF180MCU cells used by ring_osc.v, RTL simulation only.
 *
 * The PDK's functional models have zero delay, so a ring built from them never settles and
 * the simulator hangs. These models add a propagation delay with a little random jitter, so the
 * rings oscillate at roughly their expected frequency in RTL simulation. They say nothing about
 * the entropy of the real silicon. The gate-level test uses the PDK models instead (see README).
 */
`timescale 1ns / 1ps
`default_nettype none

module gf180mcu_fd_sc_mcu7t5v0__inv_1 (
    input  wire I,
    output reg  ZN
);
  // 0.30 ns +/- 15 ps
  always @(I) ZN <= #(0.285 + ($urandom % 31) * 0.001) ~I;
endmodule

module gf180mcu_fd_sc_mcu7t5v0__nand2_1 (
    input  wire A1,
    input  wire A2,
    output reg  ZN
);
  always @(A1 or A2) ZN <= #(0.285 + ($urandom % 31) * 0.001) ~(A1 & A2);
  // Evaluate once at start-up: with en = 0 this seeds every ring node with a known value.
  initial #0.001 ZN <= ~(A1 & A2);
endmodule
