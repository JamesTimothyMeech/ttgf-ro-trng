# SP 800-90B entropy assessment: FPGA dry run

NIST SP 800-90B non-IID track (`ea_non_iid`, commit 87c104d), run on raw bits from the
ring-oscillator TRNG on the TT FPGA Development Kit (iCE40UP5K, bitstream `ro_trng`),
captured 2026-12-13.

**This is a dry run of the pipeline, not an assessment of the chip.** On the FPGA each
ring cell is an iCE40 LUT, and the rings run at 29.3 / 23.2 / 18.4 MHz (A / B / C), so
their jitter and coupling say little about the GF180 rings. Run the same scripts on the
chip at bring-up.

- Each capture: 1,000,000 consecutive bits, MODE 0, sampled at a steady project clock made
  by a PIO (133 MHz / whole-number divider: 4.156 MHz, 1.039 MHz, 100.2 kHz).
- Samples are 1-bit symbols. `H_original` is the min-entropy per raw bit: the minimum of
  the ten estimators (the limiting one in bold).
- The restart tests and the IID track were not run.

| Source | Clock | H_original (bits/bit) | MCV | Coll | Markov | Compr | t-Tuple | LRS | MCW | Lag | MMC | LZ78Y |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A ^ B ^ C | 4MHz | 0.246 | 0.971 | 0.311 | 0.523 | 0.323 | 0.333 | 0.343 | 0.895 | 0.528 | **0.246** | 0.528 |
| A ^ B ^ C | 1MHz | 0.319 | 0.969 | 1.000 | 0.917 | 0.500 | **0.319** | 0.462 | 0.978 | 0.348 | 0.323 | 0.937 |
| A ^ B ^ C | 100kHz | 0.439 | 0.970 | 1.000 | 0.699 | **0.439** | 0.582 | 0.855 | 0.982 | 0.791 | 0.693 | 0.694 |
| ring A | 4MHz | 0.049 | 0.961 | **0.049** | 0.099 | 0.079 | 0.116 | 0.127 | 0.963 | 0.093 | 0.085 | 0.093 |
| ring A | 1MHz | 0.119 | 0.970 | 0.143 | 0.428 | 0.145 | 0.153 | 0.219 | 0.976 | 0.188 | **0.119** | 0.431 |
| ring A | 100kHz | 0.204 | 0.968 | 0.638 | 0.890 | **0.204** | 0.333 | 0.538 | 0.847 | 0.506 | 0.330 | 0.877 |
| ring B | 4MHz | 0.048 | 0.859 | 1.000 | 0.236 | 0.127 | 0.089 | 0.098 | 0.860 | 0.088 | **0.048** | 0.235 |
| ring B | 1MHz | 0.136 | 0.859 | 1.000 | 0.704 | 0.140 | 0.171 | 0.197 | 0.860 | 0.227 | **0.136** | 0.706 |
| ring B | 100kHz | 0.165 | 0.859 | 1.000 | 0.365 | **0.165** | 0.240 | 0.425 | 0.860 | 0.280 | 0.280 | 0.276 |
| ring C | 4MHz | 0.053 | 0.949 | 1.000 | 0.290 | 0.147 | 0.077 | 0.096 | 0.950 | 0.074 | **0.053** | 0.283 |
| ring C | 1MHz | 0.126 | 0.952 | 1.000 | 0.515 | **0.126** | 0.166 | 0.194 | 0.955 | 0.157 | 0.131 | 0.510 |
| ring C | 100kHz | 0.099 | 0.948 | **0.099** | 0.192 | 0.116 | 0.101 | 0.201 | 0.163 | 0.143 | 0.142 | 0.143 |

## Reading it

- Every single ring is well below 0.25 bits of min-entropy per bit, so raw ring bits are not
  usable on their own. The bits look balanced (MCV around 0.95, ring B about 0.86, matching
  its p(1) = 0.45), but they are very predictable from the bits just before them. The
  prediction estimators (MultiMMC, Lag) and the compression and tuple estimators catch
  this. It is what you expect when a ring beats against the sampling clock.
- XORing the three rings helps a lot: 0.25 to 0.44 bits per bit.
- Sampling more slowly helps, because more jitter builds up between samples. The XOR source
  goes from 0.246 at 4 MHz to 0.439 at 100 kHz. Ring C at 100 kHz is the exception: it has
  long predictable stretches, which the MultiMCW estimator sees.
- On these numbers, output needing full entropy would need a conditioner, compressing at
  least 1 / 0.439, about 2.3 raw bits per output bit, and in practice 4 or more. The design
  has no conditioner on chip, so that would be done off chip.

## Reproduce

```sh
mpremote cp test/board/ro_capture.py :      # once; then mpremote reset
python3 test/entropy/capture.py --src 0 --clk-hz 1e6 results/entropy/xor_1MHz.raw
sh test/entropy/assess.sh results/entropy/*.raw         # Docker; writes <name>.txt
python3 test/entropy/summarize.py results/entropy/*.txt
```

`--src` 0 = A ^ B ^ C, 1/2/3 = ring A/B/C. On the chip, add `--project
tt_um_jamestimothymeech_ro_trng`. The `.raw` files are the captured bits, packed 8 per
byte with the oldest bit first.
