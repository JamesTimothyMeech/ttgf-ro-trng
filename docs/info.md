## How it works

Three ring oscillators (rings A, B and C, with 11, 13 and 17 stages) run freely at roughly 150, 125
and 95 MHz. Thermal noise makes the timing of their edges jitter. On every rising edge of `clk` the
chip samples the rings and shifts one random bit into an 8-bit register.

`uo_out` shows one of three things, chosen by MODE:

- **Random bits**: the last 8 bits, newest in `uo[0]`.
- **Shaped random numbers**: the 8 bits turned into a random number with one of three shapes (see
  below).
- **Ring frequency**: the selected ring's frequency divided by 2, 4, 8, 16 and 32, to measure how the
  rings change with supply voltage and temperature.

### Shapes

All three are made from the same 8 random bits. For fair, independent bits:

| SHAPE | Name       | Value                                         | Range  | Shape                                      |
| ----- | ---------- | --------------------------------------------- | ------ | ------------------------------------------ |
| 0     | binomial   | how many of the 8 bits are 1                  | 0 to 8 | bell curve, most likely 4                  |
| 1     | triangular | low 4 bits + high 4 bits                      | 0 to 30 | triangle, most likely 15                  |
| 2     | geometric  | how many 0s before the first 1 (from `uo[0]`) | 0 to 8 | 0 half the time, 1 a quarter, 2 an eighth, ... (8 if all are 0) |

SHAPE 3 is the same as 0. Straight after reset all 8 bits are 0, so the geometric shape reads 8. The geometric shape is the discrete version of the exponential distribution,
and triangles are the building block of piecewise-linear random number generators.

### Inputs

| Pin       | Name | Function                                                              |
| --------- | ---- | --------------------------------------------------------------------- |
| `ui[0]`   | RUN  | 1 = rings run                                                         |
| `ui[2:1]` | MODE | 0 = random bits, 1 = shaped number, 2 = ring frequency, 3 = same as 0 |
| `ui[4:3]` | SRC  | 0 = all three rings XORed, 1 = ring A, 2 = ring B, 3 = ring C         |
| `ui[6:5]` | SHAPE | in MODE 1: 0 = binomial, 1 = triangular, 2 = geometric, 3 = same as 0 |

### Outputs

| MODE | `uo[7:0]`                                                   |
| ---- | ----------------------------------------------------------- |
| 0, 3 | the last 8 random bits, newest in `uo[0]`                   |
| 1    | the shaped number (0 to 30), zero-extended                  |
| 2    | `{0, 0, newest bit, ring/32, ring/16, ring/8, ring/4, ring/2}` |

In MODE 2, SRC 0 and 1 both show ring A. The newest bit in MODE 2 is one clock ahead of MODE 0: it is the
bit that moves into `uo[0]` on the next clock. A stopped ring outputs 0.

## How to test

1. Set `ui_in = 0b0000_0001` (RUN, random bits, all rings), then reset. The rings stop during reset,
   which also stops them starting in a harmonic mode.
2. **Read on a stable clock.** `uo_out` changes just after each rising clock edge, so a reading taken
   at an arbitrary moment can catch it mid-change. Drive the clock from the host (or pause it), and
   read `uo_out` between edges, at least about 100 ns after the last rising edge. A slow clock (10 MHz
   or less) is also better for randomness.
3. **Discard the first 2 bits.** The sampler is two flip-flops deep, so after reset, after turning RUN
   on, or after changing SRC, clock twice before you start collecting. Otherwise the first 8-bit reading
   (and the first shaped number) includes 2 bits that are forced to 0 or come from the old setting.
4. **Random bits**: clock 8 times, read `uo_out`, repeat. Collect a few megabits and test them with
   `ent`, `dieharder` or NIST SP 800-22. Try each SRC, and slower clocks (more jitter builds up between
   samples, so the bits should get better).

   To remove bias in software you can use a von Neumann debiaser: split the bits into non-overlapping
   pairs, output the first bit of each `01` or `10` pair, drop `00` and `11`. Its output is unbiased
   only if the raw bits are independent and share the same bias; it does not fix correlation between
   bits, and it does not add entropy, so measure the raw bits' entropy first (NIST SP 800-90B).
5. **Shaped numbers**: set MODE 1 and a SHAPE, and read `uo_out` once every 8 clocks so readings do
   not share bits. Histogram a few thousand readings and compare with the expected counts per 256:
   binomial 1, 8, 28, 56, 70, 56, 28, 8, 1; triangular 1, 2, ..., 16, ..., 2, 1; geometric 128, 64,
   32, 16, 8, 4, 2, 1, 1. Bias or correlation between bits shows up as a mismatch.
6. **Ring frequency**: set MODE 2 and SRC 1, 2 or 3, reset, then measure `uo[4]` (about 3 to 5 MHz)
   with an oscilloscope or the RP2040 and multiply by 32.

## External hardware

None. An oscilloscope helps for step 6.
