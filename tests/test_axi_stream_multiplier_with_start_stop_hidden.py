import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer


async def _do_one_multiply(dut, a: int, b: int) -> int:
    """Drive one multiply (a, b) via AXI Stream and return product from M_AXIS."""
    dut.s_axis_tvalid.value = 1
    dut.s_axis_tdata.value = (b << 8) | a
    dut.m_axis_tready.value = 1

    await RisingEdge(dut.clk)
    while not (dut.s_axis_tvalid.value and dut.s_axis_tready.value):
        await RisingEdge(dut.clk)

    dut.s_axis_tvalid.value = 0

    await RisingEdge(dut.clk)
    while not (dut.m_axis_tvalid.value and dut.m_axis_tready.value):
        await RisingEdge(dut.clk)

    await Timer(1, "ns")
    return dut.m_axis_tdata.value.integer


def _reset(dut):
    dut.rst_n.value = 0
    dut.start_i.value = 1
    dut.stop_i.value = 0
    dut.s_axis_tvalid.value = 0
    dut.s_axis_tdata.value = 0
    dut.m_axis_tready.value = 1


async def _collect_m_axis(dut, count: int):
    """Collect `count` products: sample 1 ns after rising edge when valid+ready."""
    products = []
    last_data = None
    while len(products) < count:
        while True:
            await RisingEdge(dut.clk)
            await Timer(1, "ns")
            if dut.m_axis_tvalid.value and dut.m_axis_tready.value:
                break
        data = dut.m_axis_tdata.value.integer
        if last_data is None or data != last_data:
            products.append(data)
            last_data = data
    return products


@cocotb.test()
async def test_multiplier_basic(dut):
    """Basic multiply with start=1, stop=0."""
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    _reset(dut)
    await RisingEdge(dut.clk)
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)
    dut.start_i.value = 1
    dut.stop_i.value = 0
    product = await _do_one_multiply(dut, 5, 3)
    assert product == 15, f"Expected 5*3=15, got {product}"


@cocotb.test()
async def test_start_low_no_accept(dut):
    """When start_i=0, DUT must not accept (s_axis_tready=0); no product."""
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    _reset(dut)
    await RisingEdge(dut.clk)
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)
    dut.start_i.value = 0
    dut.stop_i.value = 0
    dut.s_axis_tvalid.value = 1
    dut.s_axis_tdata.value = (5 << 8) | 3
    dut.m_axis_tready.value = 1
    for _ in range(20):
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        assert dut.s_axis_tready.value == 0, "When start_i=0, s_axis_tready must be 0"
    dut.s_axis_tvalid.value = 0
    dut.start_i.value = 1
    for _ in range(10):
        await RisingEdge(dut.clk)
    assert dut.m_axis_tvalid.value == 0, "No product when start was low"


@cocotb.test()
async def test_stop_drains_then_idle(dut):
    """After stop_i=1, in-flight result drains; no new accepts until stop_i=0."""
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    _reset(dut)
    await RisingEdge(dut.clk)
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)
    dut.start_i.value = 1
    dut.stop_i.value = 0
    product = await _do_one_multiply(dut, 4, 5)
    assert product == 20, f"Expected 4*5=20, got {product}"
    dut.stop_i.value = 1
    await RisingEdge(dut.clk)
    await Timer(1, "ns")
    assert dut.s_axis_tready.value == 0, "When stop_i=1, s_axis_tready must be 0"
    dut.s_axis_tvalid.value = 1
    dut.s_axis_tdata.value = (1 << 8) | 1
    for _ in range(15):
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        if dut.s_axis_tready.value:
            break
    assert not dut.s_axis_tready.value, "Must not accept while stop_i=1"
    dut.s_axis_tvalid.value = 0
    dut.stop_i.value = 0
    await RisingEdge(dut.clk)
    product2 = await _do_one_multiply(dut, 2, 3)
    assert product2 == 6, f"After stop released expected 2*3=6, got {product2}"


@cocotb.test()
async def test_back_to_back_with_start_stop(dut):
    """Back-to-back multiplies with start/stop high (normal operation)."""
    clock = Clock(dut.clk, 10, unit="ns")
    cocotb.start_soon(clock.start())
    _reset(dut)
    await RisingEdge(dut.clk)
    dut.rst_n.value = 1
    await RisingEdge(dut.clk)
    dut.start_i.value = 1
    dut.stop_i.value = 0
    pairs = [(2, 3), (7, 11), (10, 10), (1, 255), (12, 13)]
    expected = [a * b for a, b in pairs]
    dut.m_axis_tready.value = 1
    collector = cocotb.start_soon(_collect_m_axis(dut, len(pairs)))
    for a, b in pairs:
        dut.s_axis_tvalid.value = 1
        dut.s_axis_tdata.value = (b << 8) | a
        await RisingEdge(dut.clk)
        while not dut.s_axis_tready.value:
            await RisingEdge(dut.clk)
        await RisingEdge(dut.clk)
    dut.s_axis_tvalid.value = 0
    products = await collector
    for i, (exp, got) in enumerate(zip(expected, products)):
        assert got == exp, f"Back-to-back[{i}] expected {exp}, got {got}"


def _build_kwargs():
    import os
    extra = {}
    if os.environ.get("DEBUG_FSM"):
        extra["build_args"] = ["-DDEBUG_FSM"]
    if os.environ.get("COCOTB_SIM"):
        extra["build_args"] = extra.get("build_args", []) + ["-DCOCOTB_SIM"]
    return {"always": True, **extra}


def test_axi_stream_multiplier_with_start_stop_hidden_runner():
    import os
    from pathlib import Path
    from cocotb_tools.runner import get_runner

    sim = os.getenv("SIM", "icarus")
    proj_path = Path(__file__).resolve().parent.parent
    sources = [proj_path / "sources/axi_stream_multiplier_with_start_stop.sv"]

    runner = get_runner(sim)
    runner.build(
        sources=sources,
        hdl_toplevel="axi_stream_multiplier_with_start_stop",
        **_build_kwargs(),
    )
    runner.test(
        hdl_toplevel="axi_stream_multiplier_with_start_stop",
        test_module="tests.test_axi_stream_multiplier_with_start_stop_hidden",
    )
