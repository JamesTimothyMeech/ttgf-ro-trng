# Sample testbench for a Tiny Tapeout project

This is a sample testbench for a Tiny Tapeout project. It uses [cocotb](https://docs.cocotb.org/en/stable/) to drive the DUT and check the outputs.
See below to get started or for more information, check the [website](https://tinytapeout.com/hdl/testing/).

## Notes for this project

- `test/sim_cells.v` gives the two ring cells a delay of about 0.3 ns, so the rings oscillate in RTL
  simulation. The PDK's own cell models have no delay, so in gate-level simulation the tests keep the
  rings stopped (RUN = 0) and skip everything that needs them.
- The testbench drives `rst_n` high and then low, so the asynchronous reset sees a falling edge.
- `make` cannot handle a path that contains spaces. Run it from a path without spaces (for example a
  symbolic link in `/tmp`).

## How to run

To run the RTL simulation:

```sh
make -B
```

To run gatelevel simulation, first harden your project and copy `../runs/wokwi/results/final/verilog/gl/{your_module_name}.v` to `gate_level_netlist.v`.

Then run:

```sh
make -B GATES=yes
```

If you wish to save the waveform in VCD format instead of FST format, edit tb.v to use `$dumpfile("tb.vcd");` and then run:

```sh
make -B FST=
```

This will generate `tb.vcd` instead of `tb.fst`.

## How to view the waveform file

Using GTKWave

```sh
gtkwave tb.fst tb.gtkw
```

Using Surfer

```sh
surfer tb.fst
```
