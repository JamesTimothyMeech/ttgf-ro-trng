# SP 800-90B entropy assessment: FPGA dry run

NIST SP 800-90B non-IID track (`ea_non_iid`, commit 87c104d), run on raw bits from the
ring-oscillator TRNG on the TT FPGA Development Kit (iCE40UP5K, bitstream `ro_trng`),
captured 2026-12-13.

**This is a dry run of the pipeline, not an assessment of the chip.** On the FPGA each
ring cell is an iCE40 LUT, and the rings run at 29.3 / 23.2 / 18.4 MHz (A / B / C), so
their jitter and coupling say little about the GF180 rings. Run the same scripts on the
chip at bring-up.

- Each capture: 1,000,000 consecutive bits, MODE 0, sampled at a steady project clock made
  by a PIO (133 MHz / whole-number divider: 4.156 MHz, 1.039 MHz, 100.2 kHz, 10.0 kHz,
  1.0 kHz). The PIO divider is a whole number for every capture: `ro_capture.py` writes
  the divider register itself and checks it.
- Samples are 1-bit symbols. `H_original` is the min-entropy per raw bit: the minimum of
  the ten estimators (the limiting one in bold).
- The restart tests and the IID track were not run.

## Control: a reference measurement

The same tool on 1,000,000 bits from the operating system's generator (`os.urandom`,
`control/urandom.raw`) gives **H_original = 0.837**, not 1.0. `H_original` is a
conservative lower bound on min-entropy, not a test of fit, and for this source the
Compression estimator gives the lowest value:

| Estimator | os.urandom |
|---|---|
| Most Common Value | 0.995 |
| Collision | 0.926 |
| Markov | 0.999 |
| Compression | 0.837 |
| T-Tuple | 0.936 |
| LRS | 0.983 |
| Multi Most Common in Window (MultiMCW) | 0.998 |
| Lag | 0.997 |
| Multi Markov Model with Counting (MultiMMC) | 0.996 |
| LZ78Y | 0.997 |

This is one measurement, used here only as a scale: it shows how far below 1.0 the tool
puts a good generator at this sample size. A capture with a similar `H_original` gets a
similar conservative estimate, but that does not make it equivalent to ideal bits: the
individual estimators, and the dependence behind them, can still differ.

## FPGA results

| Source | Clock | H_original (bits/bit) | MCV | Coll | Markov | Compr | t-Tuple | LRS | MCW | Lag | MMC | LZ78Y |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A ^ B ^ C | 4MHz | 0.246 | 0.971 | 0.311 | 0.523 | 0.323 | 0.333 | 0.343 | 0.895 | 0.528 | **0.246** | 0.528 |
| A ^ B ^ C | 1MHz | 0.319 | 0.969 | 1.000 | 0.917 | 0.500 | **0.319** | 0.462 | 0.978 | 0.348 | 0.323 | 0.937 |
| A ^ B ^ C | 100kHz | 0.439 | 0.970 | 1.000 | 0.699 | **0.439** | 0.582 | 0.855 | 0.982 | 0.791 | 0.693 | 0.694 |
| A ^ B ^ C | 10kHz | 0.818 | 0.969 | 0.881 | 0.969 | **0.818** | 0.922 | 0.995 | 0.981 | 0.994 | 0.969 | 0.969 |
| A ^ B ^ C | 1kHz | 0.828 | 0.969 | 0.886 | 0.970 | **0.828** | 0.912 | 0.912 | 0.983 | 0.996 | 0.970 | 0.970 |
| ring A | 4MHz | 0.049 | 0.961 | **0.049** | 0.099 | 0.079 | 0.116 | 0.127 | 0.963 | 0.093 | 0.085 | 0.093 |
| ring A | 1MHz | 0.119 | 0.970 | 0.143 | 0.428 | 0.145 | 0.153 | 0.219 | 0.976 | 0.188 | **0.119** | 0.431 |
| ring A | 100kHz | 0.204 | 0.968 | 0.638 | 0.890 | **0.204** | 0.333 | 0.538 | 0.847 | 0.506 | 0.330 | 0.877 |
| ring A | 10kHz | 0.790 | 0.969 | 0.837 | 0.967 | **0.790** | 0.860 | 0.994 | 0.981 | 0.992 | 0.956 | 0.969 |
| ring A | 1kHz | 0.828 | 0.970 | 0.895 | 0.971 | **0.828** | 0.936 | 0.896 | 0.983 | 0.996 | 0.971 | 0.970 |
| ring B | 4MHz | 0.048 | 0.859 | 1.000 | 0.236 | 0.127 | 0.089 | 0.098 | 0.860 | 0.088 | **0.048** | 0.235 |
| ring B | 1MHz | 0.136 | 0.859 | 1.000 | 0.704 | 0.140 | 0.171 | 0.197 | 0.860 | 0.227 | **0.136** | 0.706 |
| ring B | 100kHz | 0.165 | 0.859 | 1.000 | 0.365 | **0.165** | 0.240 | 0.425 | 0.860 | 0.280 | 0.280 | 0.276 |
| ring B | 10kHz | 0.587 | 0.857 | 0.709 | 0.831 | **0.587** | 0.696 | 0.954 | 0.743 | 0.766 | 0.743 | 0.743 |
| ring C | 4MHz | 0.053 | 0.949 | 1.000 | 0.290 | 0.147 | 0.077 | 0.096 | 0.950 | 0.074 | **0.053** | 0.283 |
| ring C | 1MHz | 0.126 | 0.952 | 1.000 | 0.515 | **0.126** | 0.166 | 0.194 | 0.955 | 0.157 | 0.131 | 0.510 |
| ring C | 100kHz | 0.099 | 0.948 | **0.099** | 0.192 | 0.116 | 0.101 | 0.201 | 0.163 | 0.143 | 0.142 | 0.143 |
| ring C | 10kHz | 0.465 | 0.948 | 0.579 | 0.848 | **0.465** | 0.606 | 0.854 | 0.847 | 0.680 | 0.595 | 0.680 |

The 1 kHz captures were redone. The first ones used a PIO divider of 8312.5, which stretches
every other PIO cycle by one system clock, so their sample spacing was not steady. They
scored 0.808 (A ^ B ^ C) and 0.834 (ring A), close to the redone 0.828 and 0.828, so the
fractional divider made little difference here.

## Reading it

- **Entropy rises as sampling slows.** A ^ B ^ C goes 0.246 (4 MHz), 0.319 (1 MHz),
  0.439 (100 kHz), 0.818 (10 kHz) and 0.828 (1 kHz), close to the os.urandom reference (0.837).
  Ring A alone goes from 0.049 (4 MHz) to 0.790 (10 kHz) and 0.828 (1 kHz).
- **At fast rates the bits are balanced but predictable.** MCV is about 0.95 to 0.97
  (ring B about 0.86, from its p(1) = 0.45), but the prediction, tuple and compression
  estimators find long runs that follow from the bits before them. That fits a ring's phase
  advancing by a nearly fixed step per sample and beating against the steady,
  crystal-derived sampling clock, with too little jitter building up between fast samples
  to hide it: at 1 MHz ring A runs only about 29 periods per sample.
- **Slower sampling reduces the structure but does not remove it.** Between 100 kHz and
  10 kHz most prediction, tuple and compression estimates rise sharply, but some stay well
  below MCV at 10 kHz: ring C's MultiMMC is 0.595 (MCV 0.948), ring B's prediction
  estimates are about 0.74 (MCV 0.857), and even ring A's Collision estimate is 0.837
  (MCV 0.969).
- **XOR helps at fast rates** (0.25 to 0.44 against 0.05 to 0.20 for single rings), less
  than three independent rings would give. Shared supply and coupling on the FPGA probably
  make them partly dependent. Ring C dips at 100 kHz (0.099), then recovers at 10 kHz.
- **Ring B is biased and also dependent.** Its p(1) = 0.45 caps MCV at 0.857, but its
  overall 10 kHz estimate (0.587) is set by the Compression estimator, with prediction
  estimates about 0.74, so it has dependence beyond the bias.
- **A conditioner is still needed for full-entropy output.** The design has none on chip,
  and every capture scores well under 1 bit per bit. How much to compress depends on the
  source: A ^ B ^ C at 10 kHz (0.818) gets about 1.6 bits of estimated entropy from 2 raw
  bits, but single rings at 10 kHz need more (ring C, at 0.465, needs at least 3 raw bits
  per output bit to reach 1.4 bits). Size it from the lowest `H_original` of the source and
  rate actually used, with the margin SP 800-90B asks for on top.

## Reproduce

```sh
mpremote cp test/board/ro_capture.py :      # once; then mpremote reset
python3 test/entropy/capture.py --src 0 --clk-hz 1e6 results/entropy/xor_1MHz.raw
sh test/entropy/assess.sh results/entropy/*.raw         # Docker; writes <name>.txt
python3 test/entropy/summarize.py results/entropy/*.txt
python3 -c "import os; open('results/entropy/control/urandom.raw','wb').write(os.urandom(125000))"
sh test/entropy/assess.sh results/entropy/control/urandom.raw
```

`--src` 0 = A ^ B ^ C, 1/2/3 = ring A/B/C. On the chip, add `--project
tt_um_jamestimothymeech_ro_trng`. The `.raw` files are the captured bits, packed 8 per
byte with the oldest bit first. A 1 kHz capture takes about 17 minutes.
