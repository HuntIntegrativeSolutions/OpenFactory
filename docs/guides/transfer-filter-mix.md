# Transfer, strainer and mix

`scenes/transfer-filter-mix.yaml` is the scene of PLAN 5.9. A transfer pump fills an agitated mix
tank from a feed tank through a basket strainer. A dilution water line joins after the strainer
through a check valve. A relief valve returns the pump's flow to the feed tank whenever the mix
tank's inlet valve is shut, so the pump runs on through the batch. The PLC holds the mix tank
between 1.2 and 1.6 m with the inlet valve and runs the agitator while its impeller is covered.
It stops the pump when the strainer's drop is high.

The relief valve is a process element here: it opens at a set pressure, and that is all. It is
not a sizing tool and models no safety function. No program here, and none written against this
scene, stands in for the selection, sizing or certification of a real relief valve.

Training and demo use only. Not a safety-rated simulation, and the programs are not safety-rated
programs.

## The plant

| Component | Type | What it does |
|---|---|---|
| `TK_01` | tank | Feed tank: 1.6 m across, 2.5 m tall; starts at 2.0 m; a return nozzle at 2.3 m |
| `LT_01` | transmitter | Feed level, 0 to 2.5 m |
| `P_01` | pump | Transfer pump: 6 m³/h at 25 m (shutoff 33 m) |
| `J_01` | junction | The pump's discharge header |
| `PT_01` | transmitter | Discharge pressure, 0 to 4 bar |
| `PSV_01` | relief_valve | Bypass relief valve back to the feed tank: lifts at 2.8 bar across it, Kv 4 |
| `F_01` | filter | Basket strainer: 20 kPa clean at 6 m³/h; its dp switch at 60 kPa |
| `PDT_01` | transmitter | The strainer's drop, 0 to 1 bar |
| `SUP_01`, `XV_02` | supply, valve_onoff | Dilution water at 2.5 bar and 12 °C, and its on/off valve (Kv 2) |
| `CV_01` | check_valve | Dilution water check valve, Kv 4, cracks at 0.02 bar |
| `FT_01` | transmitter | Dilution water flow, -5 to 5 m³/h (negative: back into the water line) |
| `XV_01` | valve_onoff | Mix tank inlet valve, Kv 6, into a side nozzle at 1.85 m |
| `TK_02` | tank | Mix tank: 0.7 m across, 2.0 m tall; starts at 1.25 m |
| `LT_02` | transmitter | Mix tank level, 0 to 2 m, 1 s lag |
| `AG_01` | agitator | A six-blade turbine (Np 5), 0.25 m, 150 rev/min: 76 W while covered (above 0.5 m) |
| `HV_02`, `DR_01` | valve_control, drain | The product out: a hand valve (Kv 10, open) to an open drain |

## I/O

The same addresses in both lockfiles; under `int16_scaled` each analog point spans its range in 0
to 32767.

| Tag | Modbus | Meaning |
|---|---|---|
| `AG_01_RUN_DI` | DI:0 | Agitator running feedback |
| `F_01_PDSH_DI` | DI:1 | Strainer dp high switch (60 kPa) |
| `PSV_01_ZSO_DI` | DI:2 | Relief valve lifted |
| `P_01_RUN_DI` | DI:3 | Pump running feedback |
| `SIM_HEARTBEAT_DI` | DI:4 | Simulator heartbeat, 1 Hz |
| `AG_01_RUN_DO` | CO:0 | Agitator run command |
| `P_01_RUN_DO` | CO:1 | Pump run command |
| `XV_01_OPEN_DO` | CO:2 | Mix tank inlet valve open |
| `XV_02_OPEN_DO` | CO:3 | Dilution water valve open |
| `AG_01_JI_AI` | IR:0 | Agitator power, kW |
| `CV_01_FT_AI` | IR:2 | Dilution water flow, m³/h |
| `F_01_PDT_AI` | IR:4 | Strainer drop, bar |
| `J_01_PT_AI` | IR:6 | Pump discharge pressure, bar |
| `TK_01_LT_AI` | IR:8 | Feed tank level, m |
| `TK_02_LT_AI` | IR:10 | Mix tank level, m |

The register addresses are the `float32` lockfile's (two registers each); the `int16_scaled`
lockfile has one each, IR:0 to IR:5.

## Sequence

The stand-in PLC (`examples/pyplc/transfer-filter-mix.py`) and the OpenPLC program
(`examples/openplc/transfer-filter-mix.st`) do the same:

1. From 1 s, run the pump and open the dilution water valve.
2. **The level band:** open the inlet valve below 1.2 m, shut it above 1.6 m. While it is shut
   the pump runs on through the relief valve back to the feed tank, and the check valve keeps the
   pump's pressure out of the water line.
3. **The agitator:** on at 0.55 m, off below 0.5 m (its impeller is uncovered below 0.5 m and it
   would draw nothing).
4. **The strainer:** when its drop reaches 0.6 bar (or its dp switch trips), stop the pump and
   shut the valves until the program is restarted; the element needs changing.

## Run it

```bash
uv run openfactory run scenes/transfer-filter-mix.yaml --script examples/pyplc/transfer-filter-mix.py
uv run openfactory test scenes/transfer-filter-mix.yaml --script examples/pyplc/transfer-filter-mix.py
uv run openfactory test scenes/transfer-filter-mix.yaml --script examples/pyplc/transfer-filter-mix.py --duration 300
```

To watch it, open the viewer at
`http://127.0.0.1:8000/?trend=TK_02_LT_AI,J_01_PT_AI,CV_01_FT_AI`: the mix tank's level, the
discharge pressure, and the dilution water. The relief valve's cap turns yellow while it is
lifted, the strainer's band at its dp switch, and the check valve's cover yellow if it passes
backward.

With OpenPLC, follow [the quickstart](openplc-quickstart.md) for the container, then export
`scenes/transfer-filter-mix.yaml` with `--analog-encoding int16_scaled`, configure with
`examples/openplc/transfer-filter-mix.st`, and run with `--bind 0.0.0.0 --analog-encoding
int16_scaled` (the commands are in the [guides index](README.md)). Run under OpenPLC v3 (commit
`b5d4135`, the quickstart's pin, built natively and run directly with a hand-written Slave Device
config polling every 100 ms) on 2026-11-24, started 8 s after the simulator, the program passed
all three checks: at 60 s the mix tank held 1.269 to 1.328 m from 40 s; at 300 s 1.199 to
1.598 m. The run is in real time over Modbus, so the numbers move a little from run to run.

## Expected result

Under the stand-in script the mix tank starts at 1.25 m above the band's bottom, so the inlet
stays shut and the pump runs on through the relief valve: 2.24 m³/h back to the feed tank at
3.31 bar on the discharge. The check valve holds against 3.31 bar on its outlet, more than the
water's 2.5 bar, and the water line passes nothing. At 15 s the level reaches 1.2 m and the inlet
opens. The relief valve reseats, the pump delivers 7.04 m³/h through the strainer (27.5 kPa
across it), the discharge falls to 2.31 bar, and 1.19 m³/h of water joins after the strainer.
The level rises to 1.6 m at 155 s, the inlet shuts, and the relief valve lifts again. The
agitator runs throughout at 76 W.

| Check | 60 s | 300 s |
|---|---|---|
| `level_within TK_02: 1.15 to 1.7 m after 40 s` | 1.277 to 1.335 m | 1.204 to 1.597 m |
| `never_overflow TK_01, TK_02` | PASS | PASS |

A program that does nothing fails the level check at 60 s (1.075 to 1.133 m) and at 300 s (0.468
to 1.133 m): the mix tank drains through the hand valve and nothing fills it.

## Try this

- **A blinding strainer.** Inject `blinding` on the strainer with a fast rate
  (`--fault F_01=blinding:per_m3=20 --fault-at 60`). Its drop rises with every m³ through it,
  from 27.5 kPa to 58.7 kPa by 100 s, and the program stops the transfer at 0.6 bar. The mix tank
  then drains to 0.877 m by 300 s and the level check fails. Try a duty and a standby strainer, or
  an alarm on the rising drop well before the stop.
- **A passing check valve.** Inject `passing` on the check valve
  (`--fault CV_01=passing --fault-at 30`). Nothing shows while the inlet is open. Once it shuts
  (at 155 s) the pump's pressure pushes 0.64 m³/h of product back into the water line:
  `CV_01_FT_AI` reads -0.64. Alarm on a negative water flow, or shut the water valve with the
  inlet.
- **A weeping relief valve.** Inject `weeping` on the relief valve
  (`--fault PSV_01=weeping --fault-at 30`). With the inlet open it passes 0.12 m³/h back to the
  feed tank below its set, and `PSV_01_ZSO_DI` stays false: only the pump's flow, more than the
  strainer's, shows it.
- **An uncoupled agitator.** Inject `uncoupled` on the agitator: `AG_01_RUN_DI` stays true and
  `AG_01_JI_AI` falls to 0. Alarm on a running agitator that draws no power.
