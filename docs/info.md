## How it works

Three ring oscillators (rings A, B and C, with 11, 13 and 17 stages) run freely at roughly 150, 125
and 95 MHz. Thermal noise makes the timing of their edges jitter. On every rising edge of `clk` the
chip samples the rings and shifts one random bit into an 8-bit register.

`uo_out` shows one of three things, chosen by MODE:

- **Random bits**: the last 8 bits, newest in `uo[0]`.
- **Count of ones**: how many of those 8 bits are 1 (0 to 8). For fair, independent bits this is a
  Binomial(8, 1/2) random number: mean 4, a rough bell curve.
- **Ring frequency**: the selected ring's frequency divided by 2, 4, 8, 16 and 32, to measure how the
  rings change with supply voltage and temperature.

### Inputs

| Pin       | Name | Function                                                              |
| --------- | ---- | --------------------------------------------------------------------- |
| `ui[0]`   | RUN  | 1 = rings run                                                         |
| `ui[2:1]` | MODE | 0 = random bits, 1 = count of ones, 2 = ring frequency, 3 = same as 0 |
| `ui[4:3]` | SRC  | 0 = all three rings XORed, 1 = ring A, 2 = ring B, 3 = ring C         |

### Outputs

| MODE | `uo[7:0]`                                                   |
| ---- | ----------------------------------------------------------- |
| 0, 3 | the last 8 random bits, newest in `uo[0]`                   |
| 1    | `{0000, count of ones}`                                     |
| 2    | `{0, 0, newest bit, ring/32, ring/16, ring/8, ring/4, ring/2}` |

In MODE 2, SRC 0 and 1 both show ring A. The newest bit in MODE 2 is one clock ahead of MODE 0: it is the
bit that moves into `uo[0]` on the next clock. A stopped ring outputs 0.

## How to test

1. Set the clock to 10 MHz or slower. Set `ui_in = 0b0000_0001` (RUN, random bits, all rings), then
   reset. The rings stop during reset, which also stops them starting in a harmonic mode.
2. **Random bits**: clock 8 times, read `uo_out`, repeat. Collect a few megabits and test them with
   `ent`, `dieharder` or NIST SP 800-22. Try each SRC, and slower clocks (more jitter builds up between
   samples, so the bits should get better). Remove bias in software if needed, for example with a
   von Neumann debiaser (keep the first bit of each `01` or `10` pair, drop `00` and `11`).
3. **Count of ones**: set MODE 1 and read `uo[3:0]` once every 8 clocks. A histogram of a few thousand
   readings should be close to 1 : 8 : 28 : 56 : 70 : 56 : 28 : 8 : 1. Bias moves it off-centre;
   correlation between bits makes it too narrow or too wide.
4. **Ring frequency**: set MODE 2 and SRC 1, 2 or 3, reset, then measure `uo[4]` (about 3 to 5 MHz)
   with an oscilloscope or the RP2040 and multiply by 32.

## External hardware

None. An oscilloscope helps for step 4.
