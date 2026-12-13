#!/usr/bin/env python3
"""capture.py -- capture raw random bits from the ring-oscillator TRNG over USB.

    python3 test/entropy/capture.py --src 0 --clk-hz 1000000 results/entropy/xor_1MHz.raw

Starts test/board/ro_capture.py on the TT demoboard (copy it there first), which clocks the
design at a steady rate from a PIO and buffers the bits in RAM. The output file holds the
bits packed 8 per byte, oldest bit first (MSB first), in the order they were sampled. The
first 32 bits after reset are dropped: they include the reset value of the synchroniser.
"""
import argparse
import sys
import time

import serial

ap = argparse.ArgumentParser()
ap.add_argument('out', help='output file (packed bits, MSB first)')
ap.add_argument('--src', type=int, default=0, choices=range(4), help='0 = rings XORed, 1/2/3 = ring A/B/C')
ap.add_argument('--clk-hz', type=float, default=1e6, help='project clock (sample rate)')
ap.add_argument('--bits', type=int, default=1_000_000, help='bits to keep (800-90B needs 1M)')
ap.add_argument('--port', default='/dev/ttyACM0')
ap.add_argument('--project', default='ro_trng', help='bitstream name (FPGA) or chip project')
args = ap.parse_args()
if args.bits <= 0 or args.bits % 8:
    ap.error('--bits must be a positive multiple of 8 (bits are stored 8 per byte)')

nbytes = args.bits // 8 + 4          # + the dropped first word
port = serial.Serial(args.port, timeout=10 + 2 * args.bits / args.clk_hz)  # the capture runs first
port.write(b'\x03\x03')                    # stop whatever is running in the REPL
time.sleep(0.5)
port.reset_input_buffer()
pio_hz = int(16 * args.clk_hz)             # 16 PIO cycles per project clock
port.write(f"import ro_capture; ro_capture.run({nbytes}, {args.src}, {pio_hz}, "
           f"'{args.project}')\r".encode())

seen = b''
while not seen.endswith(b'ROSTART '):      # skip the REPL echo and SDK log lines
    c = port.read(1)
    if not c:
        sys.exit('timeout waiting for ROSTART: is ro_capture.py on the board?')
    seen = (seen + c)[-4096:]
n, sys_hz, div = map(int, port.readline().split())
data = port.read(n)
if len(data) != n or port.read(6) != b'ROEND\n':
    sys.exit(f'short capture: {len(data)} of {n} bytes')

# The board packs 8 bits per byte with the oldest in bit 7, so the bytes are already in
# MSB-first order. Drop the first 32-bit word.
data = data[4:4 + args.bits // 8]
with open(args.out, 'wb') as f:
    f.write(data)
ones = sum(bin(b).count('1') for b in data)
print(f'{args.out}: {len(data) * 8} bits, src {args.src}, clk {sys_hz / div / 16 / 1e6:.6f} MHz (PIO divider {div}.0), '
      f'p(1) = {ones / (len(data) * 8):.4f}', file=sys.stderr)
