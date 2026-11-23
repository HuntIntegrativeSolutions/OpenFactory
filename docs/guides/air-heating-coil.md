# Supply air heating coil

`scenes/air-heating-coil.yaml` closes a supply-air temperature loop through a hot-water heating
coil (PLAN 5.8b, [ADR-0007](../adr/ADR-0007-air-and-heat.md)). A fan draws outside air at 5 °C
through an outside-air damper and the coil's air side, and pushes it down a supply duct to a
plenum that splits it between two rooms. A pump circulates hot water from a heated tank through
the coil's hot side and back, throttled by a control valve. The PLC holds the supply air at 30 °C
with a PI loop on the valve, and keeps the hot-water tank between 72 and 76 °C with its heater. At
120 s the program opens the damper from 25 % to 100 %, as an occupied period begins: the air flow
steps up by about a quarter, and the loop must reject it. The OpenPLC program uses OpenPLC's own
PID function block.

Training and demo use only. Not a safety-rated simulation, and the program is not a safety-rated
program.

## The plant

| Component | Type | What it does |
|---|---|---|
| `TK_01` | tank | Hot-water tank, 1.0 m across, 1.6 m tall; starts at 1.2 m and 75 °C; LSL at 0.16 m |
| `EH_01` | heater | 45 kW immersion heater in `TK_01`; its `temp` port is the tank's temperature (TT) |
| `P_01` | pump | Hot-water circulation pump, 3 m³/h at 12 m, from the tank's bottom |
| `TV_01` | valve_control | Coil hot-water control valve: Kv 4, equal percentage, 10 s stroke, fails closed |
| `AI_01` | air_inlet | Outside air at 5 °C and 80 %RH |
| `DMP_01` | damper | Outside-air damper, 0.4 m by 0.3 m, linear, 15 s stroke |
| `HC_01` | heat_exchanger | Heating coil, UA 1,500 W/K, counterflow; hot side 25 kPa at 3 m³/h, air side 120 Pa at 3,000 m³/h |
| `FAN_01` | fan | Supply fan, 3,000 m³/h at 450 Pa (standard air); airflow switch at 150 Pa |
| `DU_01` | duct | Supply main, 0.5 m by 0.4 m, to the plenum |
| `AJ_01` | air_junction | Supply plenum |
| `DU_02`, `DU_03` | duct | Branches, 0.4 m by 0.3 m, to the two rooms |
| `AO_01`, `AO_02` | air_outlet | Supply air into rooms 1 and 2 |
| `TT_01` | transmitter | Supply air temperature (`DU_01.temperature`), 0 to 60 °C, 3 s lag |
| `FT_01` | transmitter | Supply air flow (`FAN_01.flow`), 0 to 5,000 m³/h, 1 s lag |

The coil is a `heat_exchanger` with one side in each network: its hot side's ends are the valve
and the tank, its cold side's the damper and the fan, so the cold side is an air side and drops
`design_drop_pa`. The fan's curve is stated at standard air (1.2 kg/m³), and it moves a volume:
hotter air downstream of the coil weighs less, and the solver carries that from tick to tick. The
temperature is shown as values and labels in the viewer, not as a colour
([the component reference](../components.md)).

## I/O

Under `int16_scaled` the analogs read 0 to 32767 over the ranges below. Input registers differ
between the encodings (a float32 takes two registers); the table gives the int16 addresses.

| Tag | Modbus (int16) | OpenPLC | Meaning |
|---|---|---|---|
| `DMP_01_ZSC_DI` | DI:0 | `%IX100.0` | Damper closed limit switch |
| `FAN_01_FSL_DI` | DI:1 | `%IX100.1` | Fan airflow switch |
| `FAN_01_RUN_DI` | DI:2 | `%IX100.2` | Fan running feedback |
| `P_01_RUN_DI` | DI:3 | `%IX100.3` | Pump running feedback |
| `TK_01_LSL_DI` | DI:4 | `%IX100.4` | Hot-water tank low level switch (LSL) |
| `SIM_HEARTBEAT_DI` | DI:5 | `%IX100.5` | Simulator heartbeat, 1 Hz |
| `EH_01_ON_DO` | CO:0 | `%QX100.0` | Heater on |
| `FAN_01_RUN_DO` | CO:1 | `%QX100.1` | Fan run |
| `P_01_RUN_DO` | CO:2 | `%QX100.2` | Pump run |
| `DMP_01_ZT_AI` | IR:0 | `%IW100` | Damper position feedback (ZT), 0 to 100 % |
| `DU_01_TT_AI` | IR:1 | `%IW101` | Supply air temperature (TT), 0 to 60 °C |
| `FAN_01_FT_AI` | IR:2 | `%IW102` | Supply air flow (FT), 0 to 5,000 m³/h |
| `TK_01_TT_AI` | IR:3 | `%IW103` | Hot-water tank temperature (TT), 0 to 100 °C |
| `TV_01_ZT_AI` | IR:4 | `%IW104` | Valve position feedback (ZT), 0 to 100 % |
| `DMP_01_POS_AO` | HR:0 | `%QW100` | Damper position command, 0 to 100 %; starts at 0 % |
| `TV_01_POS_AO` | HR:1 | `%QW101` | Valve position command, 0 to 100 %; starts at 0 % |

## Sequence

1. Start the supply fan and the circulation pump; stop the pump on the hot-water tank's LSL (it
   would run dry).
2. The outside-air damper opens to 25 % (unoccupied), and to 100 % from 120 s (occupied).
3. Read the supply air temperature.
4. PI control: the valve position is KP·(e + Σe·dt / TR), e = temperature − 30 °C, KP −4 %/°C,
   TR 8 s. OpenPLC's PID computes its error as PV − SP, so a heating loop that opens the valve on
   a low temperature needs a negative gain. The output is limited to 0 to 100 %.
5. While the fan or the pump is not proven running, hold the PID in manual at 0 %.
6. Hot-water tank: the heater is on below 72 °C and off above 76 °C.

## Run it

```bash
uv run openfactory run scenes/air-heating-coil.yaml --script examples/pyplc/air-heating-coil.py
uv run openfactory test scenes/air-heating-coil.yaml --script examples/pyplc/air-heating-coil.py
uv run openfactory test scenes/air-heating-coil.yaml --script examples/pyplc/air-heating-coil.py --duration 300
```

To watch the loop and its disturbance, open the viewer at
`http://127.0.0.1:8000/?trend=DU_01_TT_AI,FAN_01_FT_AI`: the supply air temperature and the air
flow the PLC reads. `TV_01_ZT_AI` shows what the controller did.

With OpenPLC, follow [the quickstart](openplc-quickstart.md) for the container, then export
`scenes/air-heating-coil.yaml` with `--analog-encoding int16_scaled`, configure with
`examples/openplc/air-heating-coil.st`, and run with `--bind 0.0.0.0 --analog-encoding
int16_scaled` (the commands are in the [guides index](README.md)). Run under OpenPLC v3 (commit
`b5d4135`, the quickstart's pin, built natively and run directly with a hand-written Slave
Device config polling every 100 ms) on 2026-11-22, the program passed all six checks at 60 s and
at 300 s: the supply air held 29.63 to 29.93 °C from 45 s over 60 s, and 29.07 to 30.05 °C over
300 s, through the air-flow step; the hot-water tank 75.00 to 76.00 °C. The run is in real time
over Modbus, so the numbers move a few hundredths from run to run (an earlier pair gave 29.86 to
29.99 °C and 29.05 to 30.04 °C).

## Expected result

Under the stand-in script the fan and pump start at once and the valve opens from 0 %. With the
damper at 25 % the fan moves 3,381 m³/h against 396 Pa, and the loop settles within 0.5 °C of
30 °C at 42.3 s with the valve at 33.3 %: 0.36 m³/h of hot water returning at 10.0 °C passes
27.5 kW to the air. At 120 s the damper opens over 11 s; the flow rises to 4,268 m³/h at 287 Pa,
the supply air dips to 29.06 °C at 125.1 s, and the loop brings it back within 0.05 °C of 30 °C
at 157.7 s
with the valve at 41.1 % (0.49 m³/h returning at 14.6 °C, 34.7 kW). The heater stays on: 45 kW
against that load lifts the tank from 75.0 to 76.0 °C in 300 s. The scene's checks:

| Check | 60 s | 300 s |
|---|---|---|
| `value_within TT_01: 28 to 32 °C after 45 s` | 29.63 to 29.92 °C | 29.06 to 30.02 °C |
| `temperature_within TK_01: 65 to 80 °C` | 75.00 to 75.33 °C | 75.00 to 76.00 °C |
| `never_overflow TK_01` | PASS | PASS |
| `never_dry P_01` | PASS | PASS |
| `max_starts P_01: 2` | 1 start | 1 start |
| `never_saturated` | no stream above 100 %RH | no stream above 100 %RH |

The band holds through the air-flow step, so the 300 s run grades the loop's disturbance
rejection as well as its start. A program that does nothing fails at 60 s: with the fan stopped
the supply duct stays at the scene's ambient, 20 °C (`value_within`), and the pump never starts
(`max_starts`). A loop with a tenth of the gain (KP −0.4) fails `value_within` at 60 s (21.68 to
24.63 °C) and at 300 s (21.68 to 29.87 °C) while passing every other check.

Over 300 s the air network takes in and lets out 377.079 kg of moist air, equal to 3e-12 kg, and
1.618 kg of water, equal to 5e-15 kg. The air takes 9.22 MJ from the hot-water loop, and the
tank's enthalpy changes by what the heater gave less what the air took, to 5e-13 of it.

## Try this

- Slip the fan's belt (`--fault FAN_01=slipping:factor=0.5 --fault-at 150`): it turns at half
  speed while `running` stays true, the flow halves to 2,134 m³/h and the pressure it develops
  falls to a quarter, 72 Pa, below its 150 Pa airflow switch, so `FAN_01_FSL_DI` drops. The
  supply air overshoots to 35.6 °C as the air flow falls and the valve was set for more; the loop
  brings it back with the valve near 20 %. Alarm on running with no airflow.
- Foul the coil (`--fault HC_01=fouled:factor=0.5 --fault-at 60`): with half its UA the loop
  still holds 30 °C, with the valve at 65.8 % instead of 41.1 %. A valve creeping open at the
  same load is the sign the coil needs cleaning.
- Jam the damper at 25 % (`--fault DMP_01=jammed --fault-at 30`): the step never comes, the
  flow stays at 3,381 m³/h, and the program cannot tell unless it compares `DMP_01_ZT_AI` with
  its command.
- Change the reset time. At TR 2 s the dip after the step is shallower, 29.32 °C, and the supply
  air is back within 0.1 °C of 30 °C at 131 s instead of 158 s. At TR 60 s the loop has not
  reached 30 °C by the step (29.01 °C at 120 s) and falls to 22.40 °C after it, failing
  `value_within`: too little integral action for this disturbance.
- Cool the coil instead. In a copy of the scene, set `TK_01`'s `initial_temperature_c` to 5 (a
  chilled-water tank) and the intake to 30 °C at 90 %RH, and run it with the outputs forced
  rather than the heating program, which would keep the valve shut at a 30 °C supply:
  `uv run openfactory run copy.yaml --force FAN_01_RUN_DO=true --force P_01_RUN_DO=true
  --force TV_01_POS_AO=100 --force DMP_01_POS_AO=100`. The air leaves the coil at 15.2 °C and
  221 %RH, since OpenFactory keeps its water (it models no condensation), and the checks panel
  shows `never_saturated` failed from 0.22 s, naming the coil's air side `HC_01.cold`.
