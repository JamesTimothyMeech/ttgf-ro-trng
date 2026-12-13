# ro_capture.py -- runs ON the TT demoboard (RP2350, SDK ttdbv3): captures raw random bits
# from the ring-oscillator TRNG for an entropy assessment (NIST SP 800-90B).
#
# A PIO state machine makes the project clock, with a steady period, and reads uo_out
# after every 8th rising edge. In MODE 0 uo_out holds the last 8 random bits, so each read
# is 8 new consecutive bits (oldest in bit 7). DMA moves the words to RAM, so the clock
# never stalls, then the buffer is sent over USB. Started by test/entropy/capture.py:
#
#   mpremote cp test/board/ro_capture.py :
#   python3 test/entropy/capture.py ...
import sys, rp2, array, machine
from machine import Pin
from ttboard.mode import RPMode
from ttboard.demoboard import DemoBoard

PROJECT_CLK = 16   # RP2350 GPIO wired to the project clock
UO_OUT0 = 33       # uo_out[0..7] are GPIO 33..40
DREQ_PIO1_RX0 = 12 # PIO1 state machine 0 (StateMachine 4) RX FIFO
PIO1_BASE = 0x50300000
SM0_CLKDIV = 0x0c8      # PIO1 SM0: integer divider in bits 31:16, fraction in 15:8


# Every half clock period is 8 PIO cycles, so the project clock is pio_hz / 16. uo_out is
# read 8 cycles after the 8th rising edge, which gives it time to reach the RP2350 pins.
# Four reads fill one 32-bit word, first read in the low byte.
@rp2.asm_pio(sideset_init=rp2.PIO.OUT_LOW,
             in_shiftdir=rp2.PIO.SHIFT_RIGHT, autopush=True, push_thresh=32)
def clock8_and_read():
    set(x, 6)           .side(1) [7]   # rising edge 1
    label('pulse')
    nop()               .side(0) [7]
    jmp(x_dec, 'pulse') .side(1) [7]   # rising edges 2..8
    in_(pins, 8)        .side(0) [7]   # read uo_out


def ui(run=0, mode=0, src=0, shape=0):
    return run | (mode << 1) | (src << 3) | (shape << 5)


def run(nbytes, src=0, pio_hz=16_000_000, project='ro_trng'):
    if src not in (0, 1, 2, 3):        # SRC is 2 bits; more would spill into SHAPE
        raise ValueError('src must be 0 to 3')
    t = DemoBoard.get()
    getattr(t.shuttle, project).enable()   # loads /bitstreams/<project>.bin on FPGA boards
    t.mode = RPMode.ASIC_RP_CONTROL        # set the ui_in DIP switches OFF
    t.clock_project_stop()                 # the PIO drives the clock from here

    # Reset with the rings stopped, then MODE 0 (raw bits) from the chosen source.
    t.ui_in.value = ui(run=0, src=src)
    t.reset_project(True)
    for _ in range(3):
        t.clock_project_once()
    t.reset_project(False)
    t.ui_in.value = ui(run=1, mode=0, src=src)

    # Use a whole-number clock divider: a fractional one stretches some PIO cycles by a
    # system-clock cycle in a fixed pattern, so the sample spacing would not be steady.
    # StateMachine(freq=...) can still pick a fraction, so the divider register is written
    # directly below and checked.
    sys_hz = machine.freq()
    div = min(65535, max(1, round(sys_hz / pio_hz)))

    nwords = (nbytes + 3) // 4
    buf = array.array('I', bytes(4 * nwords))

    pio = rp2.PIO(1)                       # PIO0 loads bitstreams; uo_out needs base 16
    if 'GPIO16' not in str(pio.gpio_base()):
        pio.gpio_base(Pin(16))
    sm = dma = None
    # Always stop the clock, free PIO1 and the DMA channel, and stop the rings, even if the
    # capture is interrupted (Ctrl-C from the host) or fails, so the next run starts clean.
    try:
        sm = rp2.StateMachine(4, clock8_and_read, freq=sys_hz // div,
                              sideset_base=Pin(PROJECT_CLK), in_base=Pin(UO_OUT0))
        machine.mem32[PIO1_BASE + SM0_CLKDIV] = div << 16      # fraction 0
        if machine.mem32[PIO1_BASE + SM0_CLKDIV] != div << 16:
            raise RuntimeError('PIO clock divider is not %d.0' % div)
        dma = rp2.DMA()
        dma.config(read=sm, write=buf, count=nwords, trigger=True,
                   ctrl=dma.pack_ctrl(size=2, inc_read=False, treq_sel=DREQ_PIO1_RX0))
        sm.active(1)
        while dma.active():
            pass
    finally:
        if sm is not None:
            sm.active(0)
        if dma is not None:
            dma.close()
        try:
            pio.remove_program(clock8_and_read)
        except Exception:
            pass                           # not loaded
        t.ui_in.value = ui(run=0)

    out = sys.stdout.buffer
    out.write(b'ROSTART %d %d %d\n' % (nwords * 4, sys_hz, div))  # bytes; PIO Hz = sys/div
    out.write(buf)
    out.write(b'ROEND\n')
