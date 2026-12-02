# SPDX-FileCopyrightText: 2026 James T. Meech
# SPDX-License-Identifier: Apache-2.0
#
# cocotb tests for tt_um_jamestimothymeech_ro_trng.
#
# RTL (`make`): test/sim_cells.v gives the ring cells a ~0.3 ns delay, so the rings really
# oscillate (about 150, 128 and 98 MHz). The simulated rings have almost no jitter, so the
# sampled bits are strongly correlated here: these tests check behaviour and liveness only,
# never randomness quality.
#
# Gate level (`make GATES=yes`): the PDK cell models have zero delay, so a running ring would
# hang the simulator. With GATES=yes only the tests that keep RUN = 0 are run; the others are
# skipped. All checks use the top-level ports only, so they also work on the netlist.

import os

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, Edge, FallingEdge, First, Timer
from cocotb.utils import get_sim_time

GL = os.environ.get("GATES") == "yes"

CLK_NS = 100  # 10 MHz sample clock

RUN = 1 << 0
MODE_BITS, MODE_SHIFT = 2, 1
SRC_SHIFT = 3


def ui(run=0, mode=0, src=0):
    return (RUN if run else 0) | (mode << MODE_SHIFT) | (src << SRC_SHIFT)


def uo(dut):
    return int(dut.uo_out.value)


async def start(dut, run=0, mode=0, src=0):
    """Start the clock and apply a reset with a real falling edge on rst_n."""
    cocotb.start_soon(Clock(dut.clk, CLK_NS, unit="ns").start())
    dut.ui_in.value = ui(run=0, mode=mode, src=src)
    dut.rst_n.value = 1
    await Timer(10, unit="ns")  # rings stopped and settled before reset
    dut.rst_n.value = 0  # falling edge: the asynchronous reset fires
    await ClockCycles(dut.clk, 3)
    dut.rst_n.value = 1
    await FallingEdge(dut.clk)
    dut.ui_in.value = ui(run=run, mode=mode, src=src)
    await Timer(1, unit="ns")


async def set_ui(dut, **kw):
    """Change ui_in (combinational only: call between clock edges) and let it settle."""
    dut.ui_in.value = ui(**kw)
    await Timer(1, unit="ns")


async def count_div32_edges(dut, window_ns):
    """Count rising edges of uo_out[4] (ring / 32 in MODE 2) during window_ns."""
    t_end = get_sim_time("ps") + window_ns * 1000
    rises = 0
    prev = (uo(dut) >> 4) & 1
    while True:
        timeout = t_end - get_sim_time("ps")
        if timeout <= 0:
            break
        # Watch the whole bus; stop at the end of the window even if nothing changes.
        edge = Edge(dut.uo_out)
        res = await First(edge, Timer(timeout, unit="ps"))
        if res is not edge:
            break
        cur = (uo(dut) >> 4) & 1
        if cur and not prev:
            rises += 1
        prev = cur
    return rises


# ------------------------------------------------------------------ tests for RTL and GL


@cocotb.test()
async def test_reset(dut):
    """Reset clears every output, in every MODE, with the rings stopped."""
    await start(dut, run=0)
    for mode in range(4):
        for src in range(4):
            await set_ui(dut, run=0, mode=mode, src=src)
            assert uo(dut) == 0, f"MODE {mode} SRC {src}: uo_out = {uo(dut):#04x} after reset"

    # Hold reset low while clocking: still 0.
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 4)
    await FallingEdge(dut.clk)
    for mode in range(4):
        await set_ui(dut, run=0, mode=mode)
        assert uo(dut) == 0, f"MODE {mode}: uo_out = {uo(dut):#04x} while in reset"
    dut.rst_n.value = 1


@cocotb.test()
async def test_stopped_outputs_zero(dut):
    """With RUN = 0 each stopped ring outputs 0, so after reset and some clocks every MODE shows 0."""
    await start(dut, run=0)
    for src in range(4):
        await set_ui(dut, run=0, mode=0, src=src)
        await ClockCycles(dut.clk, 10)
        await FallingEdge(dut.clk)
        for mode in range(4):
            await set_ui(dut, run=0, mode=mode, src=src)
            assert uo(dut) == 0, f"SRC {src} MODE {mode}: uo_out = {uo(dut):#04x} with RUN = 0"


# ------------------------------------------------------------------ RTL only (rings running)


@cocotb.test(skip=GL)
async def test_mode0_shift(dut):
    """MODE 0: every clock the 8 bits shift up by one and a new bit enters uo_out[0]."""
    await start(dut, run=1, mode=0, src=0)
    await FallingEdge(dut.clk)
    prev = uo(dut)
    for i in range(64):
        await FallingEdge(dut.clk)
        cur = uo(dut)
        assert (cur >> 1) == (prev & 0x7F), f"cycle {i}: {prev:08b} -> {cur:08b} is not a shift"
        prev = cur


@cocotb.test(skip=GL)
async def test_mode1_popcount_and_mode3(dut):
    """MODE 1 is the popcount of the MODE 0 value; MODE 3 equals MODE 0 (no clock edge between)."""
    await start(dut, run=1, mode=0, src=0)
    seen = set()
    for i in range(40):
        await FallingEdge(dut.clk)
        await set_ui(dut, run=1, mode=0, src=0)
        m0 = uo(dut)
        await set_ui(dut, run=1, mode=1, src=0)
        m1 = uo(dut)
        await set_ui(dut, run=1, mode=3, src=0)
        m3 = uo(dut)
        assert m1 == bin(m0).count("1"), f"cycle {i}: MODE 1 = {m1}, popcount({m0:08b}) = {bin(m0).count('1')}"
        assert m3 == m0, f"cycle {i}: MODE 3 = {m3:08b}, MODE 0 = {m0:08b}"
        seen.add(m1)
    assert len(seen) > 1, f"popcount never changed: {seen}"


@cocotb.test(skip=GL)
async def test_mode2_newest_bit(dut):
    """MODE 2: uo[7:6] = 0 and uo[5] is the bit that enters uo_out[0] (MODE 0) at the next clock edge."""
    await start(dut, run=1, mode=2, src=0)
    await FallingEdge(dut.clk)
    pending = None
    for i in range(40):
        await set_ui(dut, run=1, mode=0, src=0)
        m0 = uo(dut)
        if pending is not None:
            assert (m0 & 1) == pending, f"cycle {i}: MODE 0 bit 0 = {m0 & 1}, MODE 2 bit 5 before = {pending}"
        await set_ui(dut, run=1, mode=2, src=0)
        m2 = uo(dut)
        assert (m2 >> 6) == 0, f"cycle {i}: MODE 2 uo[7:6] = {m2 >> 6:02b}"
        pending = (m2 >> 5) & 1
        await FallingEdge(dut.clk)


@cocotb.test(skip=GL)
async def test_ring_frequencies(dut):
    """MODE 2: measure each ring on uo_out[4] (ring / 32); plausible and all three different."""
    await start(dut, run=0, mode=2, src=1)
    window_ns = 10000
    freqs = {}
    for src, name in ((1, "A"), (2, "B"), (3, "C")):
        await set_ui(dut, run=1, mode=2, src=src)
        await Timer(200, unit="ns")  # let the divider pick up the newly selected ring
        rises = await count_div32_edges(dut, window_ns)
        mhz = rises * 32 / window_ns * 1000
        freqs[name] = mhz
        dut._log.info(f"ring {name}: {rises} rising edges of ring/32 in {window_ns} ns -> ~{mhz:.0f} MHz")
        assert 50 <= mhz <= 300, f"ring {name} at ~{mhz:.0f} MHz is implausible"
    # SRC 0 in MODE 2 is ring A as well.
    await set_ui(dut, run=1, mode=2, src=0)
    await Timer(200, unit="ns")
    rises = await count_div32_edges(dut, window_ns)
    mhz0 = rises * 32 / window_ns * 1000
    assert abs(mhz0 - freqs["A"]) <= 0.1 * freqs["A"], f"SRC 0 gives ~{mhz0:.0f} MHz, ring A ~{freqs['A']:.0f} MHz"
    # Rings of 11, 13, 17 stages: A > B > C, each at least 10 % apart.
    assert freqs["A"] > 1.1 * freqs["B"] and freqs["B"] > 1.1 * freqs["C"], f"rings not distinct: {freqs}"


@cocotb.test(skip=GL)
async def test_run0_stops_rings(dut):
    """RUN = 0 stops the rings: the divider freezes and the sampled bits become constant."""
    await start(dut, run=1, mode=2, src=1)
    await Timer(500, unit="ns")
    assert await count_div32_edges(dut, 500) > 0, "ring A divider not toggling with RUN = 1"
    for src in range(4):
        await set_ui(dut, run=0, mode=2, src=src)
        await Timer(50, unit="ns")  # ring and divider settle
        before = uo(dut) & 0x1F
        edges = await count_div32_edges(dut, 1000)
        after = uo(dut) & 0x1F
        assert edges == 0 and before == after, f"SRC {src}: divider moved with RUN = 0 ({before:05b} -> {after:05b})"
    # A stopped ring outputs 0, so after a few clocks only zeros have been sampled.
    await ClockCycles(dut.clk, 12)
    await FallingEdge(dut.clk)
    for mode in (0, 1, 3):
        await set_ui(dut, run=0, mode=mode, src=0)
        assert uo(dut) == 0, f"MODE {mode}: uo_out = {uo(dut):#04x}, expected 0 with RUN = 0"
    # Running again restarts the rings.
    await set_ui(dut, run=1, mode=2, src=1)
    await Timer(200, unit="ns")
    assert await count_div32_edges(dut, 500) > 0, "ring A did not restart"


@cocotb.test(skip=GL)
async def test_each_src_live(dut):
    """Each SRC yields both 0s and 1s (liveness only, not a randomness test)."""
    await start(dut, run=1, mode=0, src=0)
    nbits = 256
    for src in range(4):
        await set_ui(dut, run=1, mode=0, src=src)
        await ClockCycles(dut.clk, 3)  # flush the synchroniser
        await FallingEdge(dut.clk)
        ones = 0
        for _ in range(nbits // 8):
            await ClockCycles(dut.clk, 8)
            await FallingEdge(dut.clk)
            ones += bin(uo(dut)).count("1")
        dut._log.info(f"SRC {src}: {ones} ones in {nbits} bits")
        assert 0 < ones < nbits, f"SRC {src}: {ones} ones in {nbits} bits, stuck"
