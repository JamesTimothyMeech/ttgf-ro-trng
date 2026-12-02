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
The resulting bit stream (raw or debiased) shifts into an 8-bit register, and a bit counter and a
byte counter count it.

A 5-bit ripple counter, clocked by a ring itself, divides the ring frequency down to a few MHz so it
can be measured. Expect roughly 150, 125 and 95 MHz for rings A, B and C at 3.3 V and room
temperature, and expect them to drift with supply voltage and temperature.

MODE 3 outputs the number of 1s among the last 8 bits of the stream. If the bits are independent and
unbiased, that count is a Binomial(8, 1/2) random variate: 0 to 8, mean 4, variance 2, a coarse
bell curve. It is the simplest physical non-uniform random variate generator. Any correlation or bias
in the source shows up as a histogram narrower, wider or off-centre compared with Binomial(8, 1/2).

### Inputs

| Pin        | Name    | Function                                                                      |
| ---------- | ------- | ----------------------------------------------------------------------------- |
| `ui[0]`    | RUN     | 1 = rings run                                                                 |
| `ui[2:1]`  | MODE    | 0 data, 1 status, 2 ring divider, 3 binomial sample                           |
| `ui[4:3]`  | SRC     | 0 = XOR of all rings, 1 = ring A (11), 2 = ring B (13), 3 = ring C (17)       |
| `ui[5]`    | HOLD    | 1 = freeze the shift register and both counters, so they can be read          |
| `ui[6]`    | DEBIAS  | 1 = von Neumann debiased bits, 0 = raw bits                                   |

### Outputs

| MODE  | `uo[7:0]`                                                              |
| ----- | ---------------------------------------------------------------------- |
| 0     | the last 8 bits of the stream, newest in `uo[0]`                        |
| 1     | `{byte count[3:0], bit count[2:0], raw bit}`                            |
| 2     | `{0, 0, raw bit, ring/32, ring/16, ring/8, ring/4, ring/2}`             |
| 3     | `{0, 0, 0, 0, number of 1s in the last 8 bits}` (0 to 8)                |

A byte is complete when the bit count wraps to 0; the byte count then increments. In MODE 2 the
divider counts ring A for `SRC` 0 and 1, ring B for 2 and ring C for 3.

## How to test

1. Set the project clock to 10 MHz or lower. Hold `rst_n` low, set `ui_in = 0b0000_0001` (RUN = 1,
   MODE 0, SRC = XOR of all rings, raw bits), then release `rst_n`.
2. **Raw bits**: in MODE 0 one new bit arrives every clock: read `uo[0]` every clock, or clock 8
   times and read `uo_out`. Collect a few megabits and run them through NIST SP 800-22, `ent` or
   `dieharder`. Repeat for each `SRC` to compare the rings on their own with their XOR.
3. **Debiased bytes**: set DEBIAS (`ui_in = 0b0100_0001`). Poll MODE 1 until the byte count
   `uo[7:4]` changes, set HOLD, check that the bit count `uo[3:1]` is 0 (if not, clear HOLD and poll
   again), switch to MODE 0 and read the byte, then clear HOLD.
4. **Ring frequency**: set MODE 2 and measure `uo[4]` (ring/32, about 3 to 5 MHz) with the RP2040's
   frequency counter or an oscilloscope. Multiply by 32. Reset after changing `SRC`. Sweep the core
   supply voltage and temperature to see how the ring, and so the random source, drifts.
5. **Binomial samples**: set MODE 3 and read one sample from `uo[3:0]` per complete byte (poll the
   byte count in MODE 1, with HOLD, as in step 3), so samples do not share bits. Histogram a few
   thousand samples and compare with Binomial(8, 1/2): counts proportional to 1, 8, 28, 56, 70, 56,
   28, 8, 1. Compare raw against debiased bits, and the rings on their own against their XOR.
6. Try lower clock rates: more jitter builds up between samples, so the raw bits should pass more
   tests.

## External hardware

None. An oscilloscope or the demo board's RP2040 frequency counter is useful for MODE 2.
