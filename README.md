![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/test/badge.svg)

# Ring-oscillator random number generator

A true random number generator in a Tiny Tapeout micro tile (GF180MCU, shuttle TTGF26e). Three free-running
ring oscillators are sampled by the clock, one random bit per clock. The chip can also turn the last 8 bits into a
binomial, triangular or geometric random number, and output each ring's frequency divided by 32.

- [How it works and how to test](docs/info.md)
- [Measurements to make on the silicon](docs/measurements.md)
- [src/project.v](src/project.v): sampling, shaped outputs and frequency divider
- [src/ring_osc.v](src/ring_osc.v): the three rings

## Notes on the ring oscillators

- A ring oscillator is a loop of logic gates, so the cells are placed by hand (`gf180mcu_fd_sc_mcu7t5v0__nand2_1`
  and `__inv_1`) to stop synthesis removing the loop. Cells and nets named `notouch_` are left alone by the
  resizer (`RSZ_DONT_TOUCH_RX` in [src/config.json](src/config.json)).
- **RTL simulation**: the PDK's cell models have no delay, so a ring made of them never settles.
  [test/sim_cells.v](test/sim_cells.v) replaces them with models that have about 0.3 ns of delay, so the rings
  oscillate. The simulated rings are almost noise-free, so simulation checks the logic, not the randomness.
- **Gate-level simulation** uses the zero-delay PDK models, so it must keep the rings stopped (RUN = 0).
- Simulation tip: drive `rst_n` high, then low. A reset that starts low has no falling edge, so the frequency
  divider (which has an asynchronous reset) stays unknown (X).

## Resources

- [Tiny Tapeout](https://tinytapeout.com)
- [Micro tiles on GF180MCU](https://github.com/ttcodebot/ttgf-microtile)
- [Measured GF180 ring oscillators from an earlier shuttle](https://github.com/mattvenn/ttgf0p2-vgaringosc-measurements)
