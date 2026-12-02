![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/test/badge.svg)

# Ring-oscillator TRNG (Tiny Tapeout micro tile, GF180MCU)

A true random number generator for a Tiny Tapeout micro tile on the TTGF26e shuttle (GF180MCU). Three
gated ring oscillators of coprime length (11, 13 and 17 stages) are sampled by the project clock. The
design adds a von Neumann debiaser, a shift register with bit and byte counters, a Binomial(8, 1/2) output (the
number of 1s in the last 8 bits, a coarse Gaussian), and a ripple divider that brings the ring frequency
out to a pin so its drift with voltage and temperature can be measured.

- [Datasheet: how it works and how to test](docs/info.md)
- Top module: `tt_um_jamestimothymeech_ro_trng` in [src/project.v](src/project.v); the rings are in
  [src/ring_osc.v](src/ring_osc.v).

## Ring oscillators and the flow

The rings are combinational loops, so:

- **The cells are instantiated by hand** (`gf180mcu_fd_sc_mcu7t5v0__nand2_1` and `__inv_1`), so that
  Yosys cannot collapse the loop. Their instance names contain `notouch_`, and `src/config.json` sets
  `RSZ_DONT_TOUCH_RX` so that the resizer leaves them alone. The ring nets are named `notouch_node`
  for the same reason, and each ring drives the logic through one extra `tap_notouch_` inverter so
  the ring stages are evenly loaded.
- **Fallback.** If the micro tile flow will not accept the loops, define `RO_FALLBACK_LFSR` (for
  example with `` `define RO_FALLBACK_LFSR `` at the top of `src/project.v`). This replaces the rings
  with an 8-bit LFSR clocked by `clk`: no loops, the same pins, but pseudo-random only, and the divider
  reads 0.

## Simulation

- **RTL**: the PDK's functional cell models have no delay, so a ring built from them never settles.
  `test/sim_cells.v` holds behavioural models of the two cells with about 0.3 ns delay and a little
  random jitter, and `test/Makefile` adds them to the RTL simulation. The rings then oscillate at
  about 151, 128 and 98 MHz. This checks the logic only: it says nothing about the entropy of the
  real silicon.
- **Gate level**: the GL test uses the netlist with the PDK models, so the rings must stay stopped
  (keep `ui_in[0]` = 0, or `rst_n` = 0). Starting them there makes the simulator loop forever.
- Drive `rst_n` high first and then low: the ring divider has an asynchronous reset, and a reset
  that starts at 0 gives no falling edge, so in simulation the divider stays X.
- `make FALLBACK=yes` in `test/` simulates the LFSR build.

## Resources

- [Tiny Tapeout](https://tinytapeout.com)
- [Micro tiles on GF180MCU](https://github.com/ttcodebot/ttgf-microtile)
- [Silicon measurements of GF180 ring oscillators on ttgf0p2](https://github.com/mattvenn/ttgf0p2-vgaringosc-measurements)
