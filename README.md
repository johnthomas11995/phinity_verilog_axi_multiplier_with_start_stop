# AXI Stream Multiplier with Start/Stop

8-bit AXI Stream multiplier with **start** and **stop** flow control.

## Interface

- **clk**, **rst_n**: Clock and active-low reset.
- **start_i**: When high, module accepts inputs and produces outputs. When low, module must not accept new inputs (`s_axis_tready` = 0).
- **stop_i**: When high, module must not accept new inputs; any in-flight multiplication completes and the result is presented. After draining, module remains idle until **stop_i** is low again (and **start_i** is high for normal operation).
- **S_AXIS**: `s_axis_tvalid`, `s_axis_tready`, `s_axis_tdata[15:0]` — operand a in [7:0], operand b in [15:8].
- **M_AXIS**: `m_axis_tvalid`, `m_axis_tready`, `m_axis_tdata[15:0]` — 16-bit unsigned product.

## Behavior

- 2-cycle latency: accept (a,b) on S_AXIS handshake, product appears on M_AXIS two cycles later when handshake occurs.
- When **start_i** = 0: do not accept new inputs; `s_axis_tready` must be 0.
- When **stop_i** = 1: do not accept new inputs; complete in-flight work and drain results; then idle until **stop_i** = 0.
- Transfer occurs when both `tvalid` and `tready` are high on the same cycle.

## Branches (for HUD evaluation)

- **axi_stream_multiplier_with_start_stop_baseline**: Baseline RTL (start/stop ports present but ignored).
- **axi_stream_multiplier_with_start_stop_test**: Baseline + hidden tests (tests fail on baseline).
- **axi_stream_multiplier_with_start_stop_golden**: Correct implementation (see `sources/axi_stream_multiplier_with_start_stop_golden.sv` for reference).

## Run tests

```bash
uv sync
uv run pytest tests/test_axi_stream_multiplier_with_start_stop_hidden.py -v
```
