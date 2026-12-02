# Measurements to make on the silicon

Chips for TTGF26e are expected around 2027-05-12, with shipping estimated for 2027-06-09.

1. **Ring frequency against voltage and temperature (MODE 2).** Measure `uo[4]` (ring / 32) while
   sweeping the core supply and the temperature (freezer, heat gun or thermal chamber). Gives each ring's
   sensitivity in %/V and ppm/°C, the drift a physical noise source suffers. Compare with the
   [ttgf0p2 ring oscillator measurements](https://github.com/mattvenn/ttgf0p2-vgaringosc-measurements)
   (about 120 ps per `inv_2` stage). Once calibrated, a ring is also an on-chip temperature sensor.
2. **Ring jitter (MODE 2).** Capture many periods of `uo[4]` on a scope: the spread over 1, 10, 100, 1000
   cycles, or the Allan deviation of the frequency. These are different measures with different noise
   models. For the time error accumulated over N periods, white frequency noise (mostly thermal) gives a
   standard deviation that grows as √N, and flicker frequency noise grows faster, roughly as N. For the
   Allan deviation of the frequency, white noise falls as τ^-1/2 and flicker noise is flat. Flicker noise
   is random too, but it is correlated over time, so entropy models usually credit only the white
   (thermal) part. Remove slow deterministic drift (temperature, supply) before fitting.
3. **Entropy against clock rate (MODE 0).** Capture megabits at clocks from about 100 kHz to 50 MHz for
   each SRC. Run NIST SP 800-90B `ea_non_iid`, `ent` and `dieharder`. Expect a knee where the bits become
   independent; fitting it with a jitter-accumulation model gives the thermal jitter per stage in ps, to
   compare with measurement 2. Compare the XOR of three rings with a single ring.
4. **Accuracy of the shaped distributions (MODE 1).** Histogram binomial, triangular and geometric output
   and compare with the exact counts (KS, Wasserstein, χ²) against clock rate, temperature and voltage.
5. **Ring coupling and attacks.** Check whether the three rings' frequency ratios stay fixed (weak
   locking). Inject a small sine on the supply near a ring frequency and look for bias: the
   frequency-injection attack of Markettos and Moore (2009).
6. **Energy per random bit.** Supply current with the rings on and off, then energy per bit and per shaped
   sample, compared with software on a microcontroller.
7. **Start-up.** Toggle RUN many times and record the first bits after each start: are they predictable,
   and how often does a ring start in a harmonic mode?

**Before the chip arrives:** MicroPython on the demo board is too slow for megabit captures. Write a PIO
program that streams `uo_out` to the host over USB.
