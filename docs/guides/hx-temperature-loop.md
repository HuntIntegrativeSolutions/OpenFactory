# Heat exchanger temperature loop

`scenes/hx-temperature-loop.yaml` closes a temperature loop through a plate heat exchanger (PLAN
5.8a, [ADR-0007](../adr/ADR-0007-air-and-heat.md)). A pump circulates hot water from a heated tank
through the exchanger's hot side and back to the tank. Mains water at 15 °C passes once through its
cold side into a buffer tank that drains to the process. The PLC holds the process water leaving
the exchanger at 40 °C with a PI loop that throttles the hot water through a control valve, and
keeps the hot-water tank between 72 and 76 °C with its heater. The OpenPLC program uses OpenPLC's
own PID function block.

Training and demo use only. Not a safety-rated simulation, and the program is not a safety-rated
program.

## The plant

| Component | Type | What it does |
|---|---|---|
| `TK_01` | tank | Hot-water tank, 1.0 m across, 1.6 m tall; starts at 1.2 m and 75 °C; LSL at 0.16 m |
| `EH_01` | heater | 45 kW immersion heater in `TK_01`; its `temp` port is the tank's temperature (TT) |
| `P_01` | pump | Hot-water circulation pump, 3 m³/h at 12 m, from the tank's bottom |
| `TV_01` | valve_control | Hot-water temperature control valve: Kv 4, equal percentage, 10 s stroke, fails closed |
| `HX_01` | heat_exchanger | Plate exchanger, UA 1,500 W/K, counterflow; hot side 30 kPa at 3 m³/h, cold side 20 kPa at 1.2 m³/h |
| `SUP_01` | supply | Mains water at 2 bar and 15 °C |
| `HV_01` | valve_control | Process-water hand valve, Kv 0.95, open (no command: it holds its opening) |
| `TK_02` | tank | Process-water buffer tank, 0.8 m across, 1.5 m tall; starts at 0.5 m and 40 °C |
| `PIPE_01` | pipe | 20 mm, from the buffer tank to the process |
| `DR_01` | drain | The process, open to atmosphere |
| `TT_01` | transmitter | Process water leaving the exchanger (`HX_01.cold.temperature`), 0 to 100 °C, 2 s lag |
| `FT_01` | transmitter | Process-water flow (`HX_01.cold.flow`), 0 to 3 m³/h, 1 s lag |

The exchanger's sides are links of the flow network with their own ends: the valve's `to` is
`HX_01.hot` and the hot side's `from` is `TV_01`, so the two are joined right at the exchanger.
Heat passes by the effectiveness-NTU method; each outlet temperature is solved with every other
temperature in the network each tick ([the component reference](../components.md)). The
temperature is shown as values and labels in the viewer, not as a colour.

## I/O

Under `int16_scaled` the analogs read 0 to 32767 over the ranges below. Input registers differ
between the encodings (a float32 takes two registers); the table gives the int16 addresses.

| Tag | Modbus (int16) | OpenPLC | Meaning |
|---|---|---|---|
| `P_01_RUN_DI` | DI:0 | `%IX100.0` | Pump running feedback |
| `TK_01_LSL_DI` | DI:1 | `%IX100.1` | Hot-water tank low level switch (LSL) |
| `SIM_HEARTBEAT_DI` | DI:2 | `%IX100.2` | Simulator heartbeat, 1 Hz |
| `EH_01_ON_DO` | CO:0 | `%QX100.0` | Heater on |
| `P_01_RUN_DO` | CO:1 | `%QX100.1` | Pump run |
| `HX_01_FT_AI` | IR:0 | `%IW100` | Process-water flow (FT), 0 to 3 m³/h |
| `HX_01_TT_AI` | IR:1 | `%IW101` | Process water leaving the exchanger (TT), 0 to 100 °C |
| `TK_01_TT_AI` | IR:2 | `%IW102` | Hot-water tank temperature (TT), 0 to 100 °C |
| `TK_02_LT_AI` | IR:3 | `%IW103` | Buffer tank level (LT), 0 to 1.5 m |
| `TK_02_TT_AI` | IR:4 | `%IW104` | Buffer tank temperature (TT), 0 to 100 °C |
| `TV_01_ZT_AI` | IR:5 | `%IW105` | Valve position feedback (ZT), 0 to 100 % |
| `TV_01_POS_AO` | HR:0 | `%QW100` | Valve position command, 0 to 100 %; starts at 0 % |

## Sequence

1. Start the circulation pump and keep it running while the hot-water tank's LSL is off; on low
   level, stop it (it would run dry) and close the valve.
2. Read the process water's temperature leaving the exchanger.
3. PI control: the valve position is KP·(e + Σe·dt / TR), e = temperature − 40 °C, KP −2.5 %/°C,
   TR 6 s. OpenPLC's PID computes its error as PV − SP, so a heating loop that opens the valve on
   a low temperature needs a negative gain. The output is limited to 0 to 100 %.
4. While the pump is not proven running, hold the PID in manual at 0 %: with no hot water to
   give, it would only wind up.
5. Hot-water tank: the heater is on below 72 °C and off above 76 °C.

## Run it

```bash
uv run openfactory run scenes/hx-temperature-loop.yaml --script examples/pyplc/hx-temperature-loop.py
uv run openfactory test scenes/hx-temperature-loop.yaml --script examples/pyplc/hx-temperature-loop.py
```

To watch the loop, open the viewer at `http://127.0.0.1:8000/?trend=HX_01_TT_AI`: the trend panel
draws the outlet temperature the PLC reads. `TV_01_ZT_AI` shows what the controller did.

With OpenPLC, follow [the quickstart](openplc-quickstart.md) for the container, then export
`scenes/hx-temperature-loop.yaml` with `--analog-encoding int16_scaled`, configure with
`examples/openplc/hx-temperature-loop.st`, and run with `--bind 0.0.0.0 --analog-encoding
int16_scaled` (the commands are in the [guides index](README.md)). Run under OpenPLC v3 (commit
`b5d4135`, the quickstart's pin, built natively and run directly with a hand-written Slave
Device config polling every 100 ms) on 2026-11-22, the program passed all six checks at 60 s and
at 300 s: the buffer tank held 39.60 to 40.00 °C over 60 s and 39.71 to 40.00 °C over 300 s; at
59 s the outlet read 40.03 °C with the valve at 49.8 %. Run again the same way with the
`value_within` check (2026-11-22, fourth set), it passed all seven: the outlet held 39.60 to
39.92 °C from 45 s over 60 s, and 39.58 to 40.04 °C over 300 s, 0.58 °C inside the band at its
nearest.

## Expected result

Under the stand-in script the pump starts at once and the valve opens from 0 %. The outlet comes
within 0.5 °C of 40 °C at 40.5 s and holds it with the valve at about 49.5 %, passing 0.68 m³/h of
hot water that returns at 30 °C: the exchanger passes 35.9 kW to 1.24 m³/h of process water. The
heater stays on: 45 kW against a 35.9 kW load lifts the hot-water tank from 75.0 to 75.75 °C in
300 s, so it does not reach 76 °C and switch off within the run. The scene's checks:

| Check | 60 s | 300 s |
|---|---|---|
| `value_within TT_01: 39 to 41 °C after 45 s` | 39.60 to 39.92 °C | 39.60 to 40.02 °C |
| `temperature_within TK_02: 37 to 43 °C` | 39.60 to 40.00 °C | 39.60 to 40.00 °C |
| `temperature_within TK_01: 65 to 80 °C` | 75.00 to 75.24 °C | 75.00 to 75.75 °C |
| `never_overflow TK_01`, `TK_02` | PASS | PASS |
| `never_dry P_01` | PASS | PASS |
| `max_starts P_01: 2` | 1 start | 1 start |

The loop is graded where it is measured: `value_within` holds the exchanger's outlet, as `TT_01`
measures it (after its 2 s lag, before its noise), within 1 °C of 40 °C from 45 s, when the
stand-in has settled to 39.60 °C. The buffer tank's check stays as the process's own view.

A program that does nothing fails at 60 s: the outlet stays at the mains' 15 °C
(`value_within`), and the pump never starts (`max_starts` needs one start). At 300 s the buffer
tank, filled with 15 °C water, has also fallen to 31.48 °C. A loop with a tenth of the gain
(KP −0.25) fails `value_within` at 60 s (27.62 to 30.68 °C) and at 300 s (27.62 to 39.79 °C)
and passes every other check: the buffer tank's mass hides a loop that is too slow.

## Try this

- Foul the exchanger (`--fault HX_01=fouled:factor=0.5 --fault-at 100`): with half its UA the
  loop opens the valve all the way, 3.31 m³/h of hot water returning at 67.2 °C, and still only
  reaches 38.3 °C. At `factor=0.2` the outlet falls to 26.1 °C. Alarm when the valve has been
  fully open for some time while the temperature is still low: the exchanger needs cleaning, not
  more tuning.
- Set TR to 1 s and watch the outlet swing; set it to 60 s and it takes minutes to settle.
- Switch the exchanger to `arrangement: parallel` in the scene: at the same UA it passes less
  heat, and the valve settles further open for the same 40 °C.
- Inject `signal_fail` on `TT_01` (`--fault TT_01=signal_fail --fault-at 60`): the temperature
  input reads below its range and the loop opens the valve wide. Detect an input outside its
  range and hold the valve.
