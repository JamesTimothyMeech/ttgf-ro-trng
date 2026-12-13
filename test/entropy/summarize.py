#!/usr/bin/env python3
"""summarize.py -- table of SP 800-90B estimates from assess.sh reports.
    python3 test/entropy/summarize.py results/entropy/*.txt > results/entropy/summary.md
"""
import re
import sys

COLS = [('Most Common Value', 'MCV'), ('Collision', 'Coll'), ('Markov', 'Markov'),
        ('Compression', 'Compr'), ('T-Tuple', 't-Tuple'), ('LRS', 'LRS'),
        ('MultiMCW', 'MCW'), ('Lag Prediction', 'Lag'), ('MultiMMC', 'MMC'), ('LZ78Y', 'LZ78Y')]
SRC = {'xor': 'A ^ B ^ C', 'a': 'ring A', 'b': 'ring B', 'c': 'ring C'}
RATE = {'4MHz': 0, '1MHz': 1, '100kHz': 2, '10kHz': 3, '1kHz': 4}

rows = []
for path in sys.argv[1:]:
    name = path.rsplit('/', 1)[-1][:-4]
    src, rate = name.split('_')
    text = open(path).read()
    est = {}
    for line in text.splitlines():
        m = re.match(r'\s+(.*?) (?:Test )?Estimate = (-?[0-9.]+) / 1 bit', line)
        if m:
            for key, short in COLS:
                if m.group(1).startswith(key) or key in m.group(1):
                    est.setdefault(short, float(m.group(2)) + 0.0)   # + 0.0 turns -0.0 into 0.0
    h = float(re.search(r'^H_original: (-?[0-9.]+)', text, re.M).group(1)) + 0.0
    rows.append((list(SRC).index(src), RATE[rate], SRC[src], rate, h, est))

rows.sort()
print('| Source | Clock | H_original (bits/bit) | ' + ' | '.join(s for _, s in COLS) + ' |')
print('|---|---|---|' + '---|' * len(COLS))
for _, _, src, rate, h, est in rows:
    lim = min(est, key=est.get)
    cells = [(f'**{est[s]:.3f}**' if s == lim else f'{est[s]:.3f}') if s in est else '-'
             for _, s in COLS]
    print(f'| {src} | {rate} | {h:.3f} | ' + ' | '.join(cells) + ' |')
