# Grain dryer exhaust loop

This scene models no burner management and no combustion safety.

`scenes/bulk-dryer-moisture.yaml` is the scene of PLAN 5.8c: a rotary dryer drying wet grain with
hot air from a fan and a burner. A rotary airlock feeds wet grain (22 % moisture) from an intake
line into the dryer, and the dried grain leaves to a conveyor. A fan draws outside air through a
burner and across the dryer, and the moist air leaves by a stack. The PLC holds the dryer's
exhaust temperature at 70 °C with a PI loop on the burner's firing rate. At 120 s the feed steps
up by 43 %, the disturbance the loop must reject, and the grain still leaves at about 16 %.

The burner is a heat source for a temperature loop and nothing else
([ADR-0007](../adr/ADR-0007-air-and-heat.md), decision 9). It models no fuel, no flame, no
combustion, no flue gas, no ignition, no purge and no interlock. Its `flame` input is a training
signal, not a flame detector. Real burner management systems are designed to codes such as NFPA 85
and NFPA 86 by qualified people with listed equipment; nothing here stands in for any of that.
The programs here have no purge, no flame proving, no airflow trip and no lockout, and neither
should a program written against this scene be taken as one.

Training and demo use only. Not a safety-rated simulation, and the programs are not safety-rated
programs. The scene models no dust, no explosion and no structural load.

## The plant

| Component | Type | What it does |
|---|---|---|
| `LN_01` | bulk_supply | Wet grain from the field at 22 % moisture, 15 °C, never exhausted |
| `RV_01` | rotary_airlock | Feeds the dryer: 0.7 kg/s of dry grain at full speed (with its water), with a speed command |
| `DRY_01` | dryer | A rotary dryer: 6 m drum, 20 s from inlet to outlet, 1.0 kg/s; a 50 kJ/K zone losing 40 W/K; the grain dries toward 12 % at 0.06/s at an 80 °C zone |
| `DIS_01` | bulk_discharge | The dried grain conveyor, taking whatever arrives |
| `AI_01` | air_inlet | Outside air at 15 °C and 60 %RH |
| `FAN_01` | fan | 7,500 m³/h at 1,200 Pa (standard air) |
| `BRN_01` | burner | Up to 500 kW into the air, turndown to 10 %, no heat below 1.2 kg/s of air (full fire on that would raise it 414 K, under lint's 500 K) |
| `DU_02`, `AO_01` | duct, air_outlet | The exhaust duct and stack |
| `TT_01` | transmitter | The dryer's exhaust temperature (its zone's), 0 to 150 °C, 2 s lag |
| `TT_02` | transmitter | The air leaving the burner, 0 to 300 °C |
| `MT_01` | transmitter | The dried grain's moisture at the dryer's outlet, 0 to 40 % wet basis, 2 s lag |

The material is `grain`, 720 kg/m³, declared once in the scene's `materials:` with its moisture,
specific heat, equilibrium moisture and drying constant (illustrative values, not a variety's).

## I/O

The same addresses in both lockfiles; under `int16_scaled` each analog point spans its range in
0 to 32767.

| Tag | Modbus | Meaning |
|---|---|---|
| `BRN_01_FL_DI` | DI:0 | Burner flame: a training signal; the programs do not use it |
| `DRY_01_PLUG_DI` | DI:1 | Dryer plug switch at its product outlet |
| `DRY_01_RUN_DI` | DI:2 | Dryer running feedback |
| `DRY_01_ZSS_DI` | DI:3 | Dryer zero-speed switch |
| `FAN_01_FS_DI` | DI:4 | Fan airflow switch |
| `FAN_01_RUN_DI` | DI:5 | Fan running feedback |
| `RV_01_PLUG_DI` | DI:6 | Airlock plug switch |
| `RV_01_RUN_DI` | DI:7 | Airlock running feedback |
| `SIM_HEARTBEAT_DI` | DI:8 | Simulator heartbeat, 1 Hz |
| `BRN_01_RUN_DO` | CO:0 | Burner fire command |
| `DRY_01_RUN_DO` | CO:1 | Dryer run command |
| `FAN_01_RUN_DO` | CO:2 | Fan run command |
| `RV_01_RUN_DO` | CO:3 | Airlock run command |
| `MT_01_AI` | IR:0 | Dried grain moisture, % wet basis |
| `TT_01_AI` | IR:2 | Exhaust temperature, °C |
| `TT_02_AI` | IR:4 | Burner outlet air temperature, °C |
| `BRN_01_FR_AO` | HR:0 | Burner firing rate, % |
| `RV_01_SPD_AO` | HR:2 | Airlock speed, % |

The register addresses are the `float32` lockfile's (two registers each); the `int16_scaled`
lockfile has one each, IR:0 to IR:2 and HR:0 to HR:1.

## Sequence

The stand-in PLC (`examples/pyplc/bulk-dryer-moisture.py`) and the OpenPLC program
(`examples/openplc/bulk-dryer-moisture.st`, its PID block) do the same:

1. Start the fan and the dryer drum. Command the burner to fire 3 s after start (the fan first).
2. **PI on the exhaust temperature:** the firing rate is `KP·(e + Σe·dt / TR)` with `e` the
   exhaust temperature less 70 °C, `KP` −8 %/°C (negative: OpenPLC's PID block takes `PV − SP`)
   and `TR` 10 s, limited to 0 to 100 %; held in manual at 0 % until the fire command has been on
   for the burner's 2 s light-off.
3. **Feed:** the airlock starts at 70 % once the exhaust passes 60 °C (the dryer warmed), and runs
   at 100 % from 120 s: more wet grain, more water to drive off, the disturbance the loop rejects.

The burner gives no heat with less than its minimum air through it whatever the program asks,
so the program needs no airflow check of its own to keep the model sensible; it starts the fan,
then fires.

## Run it

```bash
uv run openfactory run scenes/bulk-dryer-moisture.yaml --script examples/pyplc/bulk-dryer-moisture.py
uv run openfactory test scenes/bulk-dryer-moisture.yaml --script examples/pyplc/bulk-dryer-moisture.py
uv run openfactory test scenes/bulk-dryer-moisture.yaml --script examples/pyplc/bulk-dryer-moisture.py --duration 300
```

To watch the loop, open the viewer at
`http://127.0.0.1:8000/?trend=TT_01_AI,BRN_01_FR_AO,MT_01_AI`: the exhaust temperature, what the
controller did, and the grain's moisture. The viewer shows this guide's first sentence in a banner
while the scene is open.

With OpenPLC, follow [the quickstart](openplc-quickstart.md) for the container, then export
`scenes/bulk-dryer-moisture.yaml` with `--analog-encoding int16_scaled`, configure with
`examples/openplc/bulk-dryer-moisture.st`, and run with `--bind 0.0.0.0 --analog-encoding
int16_scaled` (the commands are in the [guides index](README.md)). Run under OpenPLC v3 (commit
`b5d4135`, the quickstart's pin, built natively and run directly with a hand-written Slave Device
config polling every 100 ms) on 2026-11-23, started 8 s after the simulator, the program passed all
three checks: at 60 s the exhaust held 66.28 to 69.43 °C from 40 s and the grain 16.07 to 16.21 %;
at 300 s 66.27 to 70.00 °C and 15.90 to 16.21 %. The run is in real time over Modbus, so the
numbers move a little from run to run.

## Expected result

Under the stand-in script the dryer warms to 60 °C in 22.2 s, the feed starts, and the first
grain leaves at 42.3 s. The exhaust settles at 70.00 °C with the burner at 67 % (the air leaving
the burner at 136.7 °C, 164 kg/h of water driven off). At the feed step it dips to 69.06 °C and
settles with the burner at 82 % (167.0 °C, 234 kg/h), the grain still at 15.91 %.

| Check | 60 s | 300 s |
|---|---|---|
| `value_within TT_01: 66 to 74 °C after 40 s` | 67.01 to 69.60 °C | 67.01 to 70.00 °C |
| `moisture_within DIS_01: 13 to 19 % after 40 s` | 2 windows, 16.03 to 16.17 % | 26 windows, 15.90 to 16.17 % |
| `never_saturated` | PASS | PASS |

A program that does nothing fails both process checks at 60 s and at 300 s: the exhaust stays at
15.00 °C and no grain arrives. A tenth of the gain (`KP` −0.8) fails them too: the exhaust is
58.84 to 60.72 °C at 60 s, and the dryer warms so slowly that the feed has not started by 40 s.

## Try this

- **A wet feed.** Inject `wet_feed` on the dryer (`--fault DRY_01=wet_feed --fault-at 150`): the
  grain arrives with 1.5 times its water. The exhaust falls to 60.74 °C before the loop catches it,
  and the grain leaves at up to 20.61 %: both checks fail. A loop on exhaust temperature alone
  cannot hold the product's moisture when the feed's moisture changes; try trimming the setpoint
  from `MT_01_AI`, and mind its dead time (the dryer's 20 s and the meter's lag).
- **A flame out.** Inject `flame_out` on the burner (`--fault BRN_01=flame_out --fault-at 150`):
  `BRN_01_FL_DI` drops and the burner gives no heat. The exhaust falls to ambient and the grain
  leaves at its feed moisture, 22 %. Alarm on an exhaust far below its setpoint with the firing
  rate at full; a real plant's response to a lost flame belongs to its burner management system,
  which this scene does not model.
- **Detune the loop.** Halve `KP` or double `TR` and watch the feed step with the trend.
