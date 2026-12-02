/*
 * ring_osc.v - gated ring oscillators built from hand-placed GF180MCU standard cells
 *
 * SPDX-FileCopyrightText: 2026 James T. Meech
 * SPDX-License-Identifier: Apache-2.0
 *
 * Each ring is one NAND2 (the enable gate) followed by an even number of inverters,
 * so an odd number of inverting stages in total. While `en` is low the NAND output
 * is forced high, the ring stops and every node settles to a known value: this also
 * flushes out any harmonic (multi-edge) mode, so pulse `en` low after power-up.
 *
 * The cells are instantiated directly (not inferred) so that Yosys cannot collapse
 * the loop. Their instance names contain "notouch_", which config.json passes to
 * RSZ_DONT_TOUCH_RX so the resizer does not buffer or resize them either; the ring
 * nets are named notouch_node for the same reason.
 *
 * Define RO_FALLBACK_LFSR to build without any combinational loop (see project.v).
 */

`default_nettype none

`ifndef LINT_OFF_PINMISSING_POWER_PINS
`ifdef USE_POWER_PINS
`define LINT_OFF_PINMISSING_POWER_PINS /* verilator lint_off PINMISSING */
`define LINT_ON_PINMISSING_POWER_PINS /* verilator lint_on PINMISSING */
`else
`define LINT_OFF_PINMISSING_POWER_PINS /* */
`define LINT_ON_PINMISSING_POWER_PINS /* */
`endif
`endif

module ro_ring #(
    parameter STAGES = 11  // total inverting stages, must be odd and >= 3
) (
    input  wire en,
    output wire y
);

  localparam NINV = STAGES - 1;  // even

  // The net names contain "notouch_" too, so the resizer does not buffer the ring nets.
  /* verilator lint_off UNOPTFLAT */
  wire [NINV:0] notouch_node;  // [0] = NAND output, [NINV] = feedback to the NAND
  /* verilator lint_on UNOPTFLAT */
  wire notouch_tap;

  `LINT_OFF_PINMISSING_POWER_PINS
  (* keep *)
  gf180mcu_fd_sc_mcu7t5v0__nand2_1 gate_notouch_ (
      .A1(en),
      .A2(notouch_node[NINV]),
      .ZN(notouch_node[0])
  );

  genvar i;
  generate
    for (i = 0; i < NINV; i = i + 1) begin : g_inv
      (* keep *)
      gf180mcu_fd_sc_mcu7t5v0__inv_1 inv_notouch_ (
          .I (notouch_node[i]),
          .ZN(notouch_node[i+1])
      );
    end
  endgenerate

  // Output buffer: the sampling logic loads this inverter, not the ring itself, so every
  // ring stage sees the same load. (It inverts the ring output, which does not matter here.)
  (* keep *)
  gf180mcu_fd_sc_mcu7t5v0__inv_1 tap_notouch_ (
      .I (notouch_node[0]),
      .ZN(notouch_tap)
  );
  `LINT_ON_PINMISSING_POWER_PINS

  assign y = notouch_tap;

endmodule

// Three rings of coprime length, so they do not lock to each other.
// Expected (GF180 inv_1, about 0.3 ns per stage, from silicon data of ttgf0p2):
// 11 stages ~150 MHz, 13 stages ~125 MHz, 17 stages ~95 MHz.
module ro_bank (
    input  wire en,
    output wire ring_a,
    output wire ring_b,
    output wire ring_c
);

  ro_ring #(.STAGES(11)) u_ring_a (.en(en), .y(ring_a));
  ro_ring #(.STAGES(13)) u_ring_b (.en(en), .y(ring_b));
  ro_ring #(.STAGES(17)) u_ring_c (.en(en), .y(ring_c));

endmodule
