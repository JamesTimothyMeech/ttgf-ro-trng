## How it works

Three free-running ring oscillators, of 11, 13 and 17 inverting stages, are built from hand-placed
GF180MCU cells (one `nand2_1` enable gate and an even number of `inv_1` per ring). Their lengths are
coprime so the rings do not lock to each other. Thermal noise jitters each ring's phase. The project
clock samples the selected ring (or the XOR of all three) through a two-flop synchronizer, so every
clock gives one raw bit. A slower clock lets more jitter build up between samples, which gives more
entropy per bit.

The rings run only while `RUN` is high and `rst_n` is high. Otherwise the enable gate stops them and
every node settles to a known value. Pulse `rst_n` (or `RUN`) low after power-up and after changing
`SRC`: long rings can start in a harmonic mode with several edges travelling at once.

A von Neumann debiaser can remove bias: it takes non-overlapping pairs of raw bits, outputs 0 for
`01` and 1 for `10`, and drops `00` and `11`. On average it keeps at most a quarter of the raw bits.

A 6-bit ripple counter, clocked by a ring itself, divides the ring frequency down to a few MHz so it
can be measured. Expect roughly 150, 125 and 95 MHz for rings A, B and C at 3.3 V and room
temperature, and expect them to drift with supply voltage and temperature.

### Inputs

| Pin        | Name    | Function                                                                      |
| ---------- | ------- | ----------------------------------------------------------------------------- |
| `ui[0]`    | RUN     | 1 = rings run                                                                 |
| `ui[2:1]`  | MODE    | 0 raw bits, 1 bytes, 2 ring divider, 3 status                                 |
| `ui[4:3]`  | SRC     | 0 = XOR of all rings, 1 = ring A (11), 2 = ring B (13), 3 = ring C (17)       |
| `ui[5]`    | HOLD    | 1 = freeze the byte register, so it can be read without it changing           |
| `ui[6]`    | RAWBYTE | in MODE 1: 1 = pack raw bits into bytes, 0 = pack von Neumann debiased bits   |

### Outputs

| MODE | `uo[7:0]`                                                                     |
| ---- | ----------------------------------------------------------------------------- |
| 0    | the last 8 raw bits, newest in `uo[0]`; one new bit per clock                 |
| 1    | the last complete byte                                                        |
| 2    | `{0, raw bit, ring/64, ring/32, ring/16, ring/8, ring/4, ring/2}`             |
| 3    | `{byte count[3:0], bit count[2:0], raw bit}`                                  |

In MODE 2 the divider counts ring A for `SRC` 0 and 1, ring B for 2 and ring C for 3. The bit and byte
counters always run, so in MODE 3 a host can poll the byte count and read a new byte in MODE 1 when it
changes. The bit and byte counters count every raw bit, except in MODE 1 with RAWBYTE = 0, where they
count debiased bits.

## How to test

1. Set the project clock to 10 MHz or lower. Hold `rst_n` low, set `ui_in = 0b0000_0001` (RUN = 1,
   MODE 0, SRC = XOR of all rings), then release `rst_n`.
2. **Raw bits**: in MODE 0, clock 8 times and read `uo_out`, or read `uo[0]` every clock. Collect a
   few megabits and run them through NIST SP 800-22, `ent` or `dieharder`. Repeat for each `SRC` to
   compare the rings on their own with their XOR.
3. **Bytes**: set MODE 1 (`ui_in = 0b0000_0011` for debiased bytes, `0b0100_0011` for raw bytes).
   Switch to MODE 3, wait until the byte count `uo[7:4]` changes, set HOLD, switch to MODE 1 and read
   the byte, then clear HOLD.
4. **Ring frequency**: set MODE 2 and measure `uo[5]` (ring/64, about 1.5 to 2.5 MHz) with the
   RP2040's frequency counter or an oscilloscope. Multiply by 64. Reset after changing `SRC`. Sweep the
   core supply voltage and temperature to see how the ring, and so the random source, drifts.
5. Try lower clock rates: more jitter builds up between samples, so the raw bits should pass more
   tests.

## External hardware

None. An oscilloscope or the demo board's RP2040 frequency counter is useful for MODE 2.
