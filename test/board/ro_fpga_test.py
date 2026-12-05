# ro_fpga_test.py -- runs ON the TT demoboard (RP2350, SDK ttdbv3): checks the ring-oscillator
# TRNG on the FPGA bitstream (or the chip). The RP2350 gives single project clocks
# (clock_project_once) and reads uo_out between edges; a PIO state machine counts edges of
# uo[4] (ring / 32) in MODE 2. It mirrors test/test.py's checks, plus bit statistics.
#
#   mpremote cp ../../fpga/build/ro_trng.bin :/bitstreams/ro_trng.bin   # FPGA board only
#   mpremote cp ro_fpga_test.py :
#   mpremote reset
# then in the board's REPL (after a reset, so that main.py has run):
#   import ro_fpga_test; ro_fpga_test.run('ro_trng')                          # FPGA
#   import ro_fpga_test; ro_fpga_test.run('tt_um_jamestimothymeech_ro_trng')  # chip
# About 2 minutes. Each check prints PASS or FAIL as it goes, then "RESULT n/12".
import time, rp2
from machine import Pin
from ttboard.demoboard import DemoBoard
from ttboard.mode import RPMode

UO4 = 33 + 4                      # uo_out[4] is GPIO 37
results = []


def ui(run=0, mode=0, src=0, shape=0):
    return run | (mode << 1) | (src << 3) | (shape << 5)


def shaped(bits, shape):
    if shape == 1:
        return (bits & 0xF) + (bits >> 4)
    if shape == 2:
        if not bits:
            return 8
        n = 0
        while not (bits >> n) & 1:
            n += 1
        return n
    return bin(bits).count('1')


def lag1_corr(n, ones, first, last, s11):
    """Pearson correlation of each bit with the next, from streamed counts: n bits, `ones`
    of them 1, the first and last bit, and s11 = number of neighbouring (1, 1) pairs.
    0 for independent bits whatever their bias; None if a sequence is constant."""
    m = n - 1                              # pairs (b[i], b[i+1])
    px = (ones - last) / m                 # mean of b[0 .. n-2]
    py = (ones - first) / m                # mean of b[1 .. n-1]
    var = px * (1 - px) * py * (1 - py)
    return None if var == 0 else (s11 / m - px * py) / var ** 0.5


def check(name, ok, detail=''):
    results.append((name, ok))
    print(('PASS ' if ok else 'FAIL ') + name + ('  ' + detail if detail else ''))


class Board:
    def __init__(self, project):
        t = DemoBoard.get()
        getattr(t.shuttle, project).enable()
        t.mode = RPMode.ASIC_RP_CONTROL
        t.clock_project_stop()
        self.t = t

    def set(self, **kw):
        self.t.ui_in.value = ui(**kw)

    def uo(self):
        return int(self.t.uo_out.value)

    def clock(self, n=1):
        for _ in range(n):
            self.t.clock_project_once()

    def reset(self, **kw):
        self.set(run=0, mode=kw.get('mode', 0), src=kw.get('src', 0))
        time.sleep_us(50)                  # rings stopped and settled
        self.t.reset_project(True)         # rst_n low: the asynchronous reset fires
        self.clock(3)
        self.t.reset_project(False)
        self.set(**kw)


# PIO edge counter: x starts at 0xFFFFFFFF and drops by one per rising edge on the pin.
@rp2.asm_pio()
def count_edges():
    mov(x, invert(null))
    label('loop')
    wait(1, pin, 0)
    wait(0, pin, 0)
    jmp(x_dec, 'loop')


def count_uo4(gate_ms):
    pio = rp2.PIO(1)
    if 'GPIO16' not in str(pio.gpio_base()):
        pio.gpio_base(Pin(16))
    sm = rp2.StateMachine(4, count_edges, in_base=Pin(UO4))   # system clock (150 MHz)
    sm.active(1)
    time.sleep_ms(gate_ms)
    sm.active(0)
    sm.exec('mov(isr, x)')
    sm.exec('push()')
    n = (0xFFFFFFFF - sm.get()) & 0xFFFFFFFF
    pio.remove_program(count_edges)
    return n


def run(project='ro_trng'):
    del results[:]
    b = Board(project)

    print('== behaviour checks')
    # 1. Reset clears every output (rings stopped).
    b.reset(run=0)
    bad = [(m, s, b.uo()) for m in range(4) for s in range(4)
           if (b.set(run=0, mode=m, src=s) or b.uo()) != 0]
    check('reset: every MODE/SRC reads 0', not bad, str(bad[:3]))

    # 2. Stopped rings sample 0: all modes 0, except geometric of all-zero bits = 8.
    b.reset(run=0)
    b.clock(10)
    bad = []
    for m in range(4):
        for sh in range(4):
            b.set(run=0, mode=m, shape=sh)
            want = shaped(0, sh) if m == 1 else 0
            if b.uo() != want:
                bad.append((m, sh, b.uo()))
    check('RUN=0: outputs 0 (geometric 8)', not bad, str(bad[:3]))

    # 3. MODE 0 shifts one new bit in per clock.
    b.reset(run=1, mode=0)
    b.clock(2)
    prev, bad = b.uo(), 0
    for _ in range(200):
        b.clock()
        cur = b.uo()
        bad += (cur >> 1) != (prev & 0x7F)
        prev = cur
    check('MODE 0: shifts 1 bit per clock', bad == 0, f'{bad} bad of 200')

    # 4. MODE 1 shapes match the model of the MODE 0 bits; MODE 3 == MODE 0.
    bad, seen = 0, [set() for _ in range(4)]
    for _ in range(200):
        b.clock()
        b.set(run=1, mode=0)
        m0 = b.uo()
        for sh in range(4):
            b.set(run=1, mode=1, shape=sh)
            v = b.uo()
            seen[sh].add(v)
            bad += v != shaped(m0, sh)
        b.set(run=1, mode=3, shape=3)
        bad += b.uo() != m0
    check('MODE 1 shapes = model, MODE 3 = MODE 0', bad == 0 and all(len(s) > 1 for s in seen),
          f'{bad} mismatches; distinct values {[len(s) for s in seen]}')

    # 5. MODE 2: uo[7:6] = 0 and uo[5] is the bit that enters uo[0] at the next clock.
    b.reset(run=1, mode=2)
    b.clock(2)
    bad = 0
    for _ in range(200):
        b.set(run=1, mode=2)
        m2 = b.uo()
        b.clock()
        b.set(run=1, mode=0)
        bad += (m2 >> 6) != 0 or ((m2 >> 5) & 1) != (b.uo() & 1)
    check('MODE 2: newest bit and uo[7:6] = 0', bad == 0, f'{bad} bad of 200')

    print('== ring frequencies (PIO counts uo[4] = ring/32 for 200 ms)')
    # 6. Ring frequencies from uo[4] = ring / 32 (MODE 2).
    freqs = {}
    for src, name in ((1, 'A'), (2, 'B'), (3, 'C'), (0, 'A via SRC 0')):
        b.reset(run=1, mode=2, src=src)
        n = count_uo4(200)
        freqs[name] = n * 32 / 0.2 / 1e6
    print('ring MHz:', {k: round(v, 1) for k, v in freqs.items()})
    a, bb, c = freqs['A'], freqs['B'], freqs['C']
    check('rings run, A > B > C (11/13/17 stages)', c > 0 and a > bb > c,
          f'A {a:.1f}, B {bb:.1f}, C {c:.1f} MHz; ratios A/B {a / max(bb, 1e-9):.2f} (13/11 = 1.18), B/C {bb / max(c, 1e-9):.2f} (17/13 = 1.31)')
    check('SRC 0 in MODE 2 is ring A', abs(freqs['A via SRC 0'] - a) < 0.05 * a)
    b.set(run=0, mode=2, src=1)
    time.sleep_ms(5)
    check('RUN=0 stops the rings', count_uo4(100) == 0)

    print('== random bits, slow single clocks')
    # 7. Bits sampled with slow single clocks: each SRC live; bias and serial correlation.
    for src in range(4):
        b.reset(run=1, mode=0, src=src)
        b.clock(3)
        print(f'  sampling SRC {src} ...')
        n = ones = s11 = 0
        first = last = None
        for _ in range(2000):              # 16,000 bits, one 8-bit reading per 8 clocks
            b.clock(8)
            v = b.uo()
            for i in range(7, -1, -1):     # oldest bit first
                bit = (v >> i) & 1
                ones += bit
                if last is None:
                    first = bit
                else:
                    s11 += bit & last
                last = bit
                n += 1
        corr = lag1_corr(n, ones, first, last, s11)
        name = 'XOR of A,B,C' if src == 0 else 'ring ' + 'ABC'[src - 1]
        corr_txt = 'n/a (constant)' if corr is None else f'{corr:+.4f}'
        check(f'SRC {src} ({name}) live', 0 < ones < n,
              f'p(1) = {ones / n:.4f}, lag-1 corr = {corr_txt} over {n} bits (2/sqrt(n) = {2 / n ** 0.5:.4f})')

    print('== shaped histograms (MODE 1, SRC 0)')
    # 8. Shaped histograms (MODE 1, read once per 8 clocks), SRC 0.
    expect = {0: [1, 8, 28, 56, 70, 56, 28, 8, 1], 2: [128, 64, 32, 16, 8, 4, 2, 1, 1]}
    for sh, name in ((0, 'binomial'), (2, 'geometric')):
        b.reset(run=1, mode=1, src=0, shape=sh)
        b.clock(10)
        hist = [0] * 9
        N = 2560
        for _ in range(N):
            b.clock(8)
            hist[b.uo()] += 1
        chi2 = sum((h - e * N / 256) ** 2 / (e * N / 256) for h, e in zip(hist, expect[sh]))
        print(f'{name}: counts {hist}, expected {[e * N // 256 for e in expect[sh]]}, chi2 = {chi2:.1f} (8 dof; 5% limit 15.5)')

    npass = sum(ok for _, ok in results)
    print(f'RESULT {npass}/{len(results)} checks passed')
