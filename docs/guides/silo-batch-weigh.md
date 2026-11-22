# Silo batch weighing

`scenes/silo-batch-weigh.yaml` is the bulk-solids scene (PLAN 5.7a and 5.7b): a rotary airlock
under a flour silo feeds a screw conveyor that fills a weigh hopper on load cells to a batch
weight, and a slide gate under the hopper drops each batch into a mixer. The silo is refilled
from a delivery line: a slide gate drops flour onto an intake belt with a belt scale, and a bucket
elevator lifts it to the silo's roof. The material is a mass, never parts: the solids network
moves kilograms a tick, and each carrier holds what it takes for its travel time
([ADR-0006](../adr/ADR-0006-bulk-solids-mass-flow.md)), so the PLC meets the problems a real one
does: what is already on the screw when the feeder stops still arrives, a line of conveyors is
started from the end that delivers and stopped from the end that feeds, and what is on the belt
and the elevator when the intake stops still reaches the silo.

Training and demo use only. Not a safety-rated simulation, and the program is not a safety-rated
program. The scene models no dust, no explosion, no structural load and no safety function.

## The plant

| Component | Type | What it does |
|---|---|---|
| `LN_01` | bulk_supply | The flour delivery line, never exhausted |
| `SG_01` | slide_gate | The intake belt's feed gate: 25 kg/s open, 1 s to open or close |
| `BB_01` | bulk_belt | The intake belt: 8 m at 1 m/s (8 s tail to head), 30 kg/s; a belt scale 4 m from the tail |
| `BE_01` | bucket_elevator | Lifts 8 m from the belt to the silo's roof in 4 s; 35 kg/s |
| `SILO_01` | bin | The silo: 2.0 m across, 3.0 m of wall over a 1.5 m cone, about 6,200 kg of flour full; 1,200 kg at start, on load cells with 1,800 kg of tare |
| `RV_01` | rotary_airlock | Under the silo: 10 kg/s at full speed, with a speed command |
| `SC_01` | screw_conveyor | 3.0 m long, rising 10°: 12 kg/s, 5 s from inlet to outlet; it holds at most 60 kg |
| `WH_01` | bin | The weigh hopper: 1.0 m across, 0.8 m of wall over a 0.6 m cone, about 450 kg full, 180 kg of tare, load cells read to 750 kg |
| `SG_02` | slide_gate | Under the hopper: 25 kg/s open, 0.8 s to open or close |
| `MX_01` | bulk_discharge | The mixer's flour inlet, taking whatever arrives |

The material is `flour`, 550 kg/m³, declared once in the scene's `materials:`.

## I/O

The same addresses in both lockfiles. Under `int16_scaled` the silo's weight reads 0 to 32767
for 0 to 10,000 kg (0.31 kg a count), the hopper's for 0 to 750 kg (0.023 kg a count), the silo
level for 0 to 4.5 m, the belt scale for 0 to 30 kg/s and the airlock speed for 0 to 100 %. The
intake line's tags (PLAN 5.7b) were appended to both lockfiles; no earlier address moved.

| Tag | Modbus | Meaning |
|---|---|---|
| `RV_01_PLUG_DI` | DI:0 | Airlock plug switch: its outlet cannot take what it brings |
| `RV_01_RUN_DI` | DI:1 | Airlock running feedback |
| `SC_01_PLUG_DI` | DI:2 | Screw plug switch: blocked at its outlet |
| `SC_01_RUN_DI` | DI:3 | Screw running feedback |
| `SC_01_ZSS_DI` | DI:4 | Screw zero-speed switch: on while it turns |
| `SG_01_ZSC_DI` | DI:5 | Intake feed gate closed |
| `SG_01_ZSO_DI` | DI:6 | Intake feed gate open |
| `SG_02_ZSC_DI` | DI:7 | Hopper discharge gate closed |
| `SG_02_ZSO_DI` | DI:8 | Hopper discharge gate open |
| `SILO_01_LSH_DI` | DI:9 | Silo high level switch (LSH) |
| `SILO_01_LSL_DI` | DI:10 | Silo low level switch (LSL) |
| `WH_01_LSH_DI` | DI:11 | Hopper high level switch (LSH) |
| `SIM_HEARTBEAT_DI` | DI:12 | Simulator heartbeat, 1 Hz |
| `BB_01_RUN_DI` | DI:13 | Intake belt running feedback |
| `BB_01_ZSS_DI` | DI:14 | Intake belt underspeed switch: on at 80 % of its speed or more |
| `BE_01_PLUG_DI` | DI:15 | Elevator plug (choke) switch at its head |
| `BE_01_RUN_DI` | DI:16 | Elevator running feedback |
| `BE_01_ZSS_DI` | DI:17 | Elevator underspeed switch: on at 80 % of its speed or more |
| `RV_01_RUN_DO` | CO:0 | Airlock run command |
| `SC_01_RUN_DO` | CO:1 | Screw run command |
| `SG_01_OPEN_DO` | CO:2 | Intake feed gate open command (held) |
| `SG_02_OPEN_DO` | CO:3 | Hopper discharge gate open command (held) |
| `BB_01_RUN_DO` | CO:4 | Intake belt run command |
| `BE_01_RUN_DO` | CO:5 | Elevator run command |
| `SILO_01_LT_AI` | IR:0 | Silo level from its outlet, m |
| `SILO_01_WT_AI` | IR:2 | Silo weight, kg (contents and tare) |
| `WH_01_WT_AI` | IR:4 | Hopper weight, kg (contents and tare) |
| `BB_01_FT_AI` | IR:6 | Belt scale: the rate the intake belt carries, kg/s |
| `RV_01_SPD_AO` | HR:0 | Airlock speed command, % |

The analog addresses are the `float32` lockfile's (two registers each); the `int16_scaled`
lockfile has one register each, IR:0 to IR:3. Every port is in kg, kg/s, m or %: a plant's t/h
is a scaling in the PLC.

## Sequence

The stand-in PLC (`examples/pyplc/silo-batch-weigh.py`), and the OpenPLC program
`examples/openplc/silo-batch-weigh.st`, a port of it with the same tags (scaling the raw counts
of the `int16_scaled` lockfile).

1. **Silo intake**, on its own (PLAN 5.7b). When the silo's net weight falls below 1,500 kg the
   line starts **downstream first**: the elevator, and when its underspeed switch is made the
   belt, and when the belt's is made the feed gate opens. It stops **upstream first**: at 5,670 kg
   (6,000 kg less 330 kg: what is on the 8 s belt and the 4 s elevator at 25 kg/s, and the gate's
   closing) the gate closes, the belt runs out for 9 s and stops, and the elevator runs out for
   5 s and stops. If the elevator's speed switch drops or its head plugs, the gate closes and the
   belt stops at once: nothing is fed onto a lift that cannot take it. The program totals the
   belt scale's rate (`INTAKE_KG`), the flour received this delivery.
2. **Fast fill:** the screw runs and the airlock turns at full speed until the hopper's net
   weight reaches 185 kg (the batch, 250 kg, less 65 kg). The screw carries more than the
   airlock feeds (12 kg/s against 10 kg/s), so it never backs up and its plug switch stays off;
   what is on it, 10 kg/s for its 5 s of travel, 50 kg, is still to come.
3. **Slow fill:** the airlock turns at 20 % (2 kg/s) until the net weight reaches 240 kg: what
   the screw carries at that rate in its 5 s (10 kg) is still to come.
4. **Emptying:** the airlock stops; the screw runs on for 6 s, so what was on it arrives, then
   stops.
5. **Discharge:** the hopper's gate opens until the hopper is empty, then closes; when its closed
   limit switch is made, the next batch starts. The airlock runs only while the screw runs and is
   not plugged.

## Run it

```bash
uv run openfactory run scenes/silo-batch-weigh.yaml --script examples/pyplc/silo-batch-weigh.py
uv run openfactory test scenes/silo-batch-weigh.yaml --script examples/pyplc/silo-batch-weigh.py
```

With OpenPLC, follow [the quickstart](openplc-quickstart.md) for the container, then export
with `--analog-encoding int16_scaled`, configure with `examples/openplc/silo-batch-weigh.st`,
and run with `--bind 0.0.0.0 --analog-encoding int16_scaled` (the commands are in the
[guides index](README.md)). Run under OpenPLC v3 (commit `b5d4135`, the
quickstart's pin, built natively and run directly with a hand-written Slave Device config
polling every 100 ms) on 2026-11-22, the program passed all three checks: at 60 s one batch of
250.40 kg; at 300 s six batches of 250.24 to 250.40 kg, the silo between 1,075.9 and
5,857.1 kg. Batches come out a little heavier than under the stand-in script, which acts on
every tick: the PLC sees the weight up to 100 ms late, in steps of 0.023 kg.

## Expected result

Under the stand-in script each batch weighs 250.08 kg, the first discharged at 36.9 s and then
one every 48.1 s. The intake starts at once (the silo holds 1,200 kg) and its gate is open from
0.06 s to 241.9 s; the silo rises to 5,854.9 kg, under its 6,195 kg, and the belt scale's total,
6,047.0 kg, is what the line delivered. No plug switch reads true in normal running: a carrier
that carries less than the link above it brings would be blocked whenever that link ran at full
speed, and lint warns of that (W218). The scene's checks:

| Check | 60 s | 300 s |
|---|---|---|
| `batch_within WH_01: 250 ± 5 kg` | 1 batch, 250.08 kg | 6 batches, 250.08 kg each |
| `never_empty SILO_01` | PASS (least 1,077.9 kg) | PASS (least 1,077.9 kg) |
| `never_full SILO_01` | PASS (most 2,017.6 kg) | PASS (most 5,854.9 kg) |

A batch is the hopper's mass when a link starts taking from it, so a program that opens the
discharge gate early, or one that stops the airlock at 250 kg and forgets the 50 kg on the
screw, fails `batch_within`. A program that never opens the intake's gate empties the silo
(`never_empty` fails at 212.4 s), and one that stops the intake at 6,000 kg with no allowance for
what is on the belt and the elevator overfills it (`never_full` fails at 272.4 s); both pass the
60 s run, so grade an intake program at 300 s.

## Try this

- Stop the airlock at the target with no preact (set both preacts to 0): every batch comes out
  300.44 kg, the screw's 50 kg heavy, and `batch_within` fails.
- Inject `bridge` on the silo (`--fault SILO_01=bridge --fault-at 20`): the airlock turns but
  nothing comes out; the hopper's weight stops rising. Alarm when the airlock has run for 10 s
  with no gain in weight.
- Inject `plugged` on the screw (`--fault SC_01=plugged --fault-at 20`): it stops conveying and
  `SC_01_PLUG_DI` comes on; the program stops the airlock, so the screw is never overfilled.
- Inject `trip` on the airlock (`--fault RV_01=trip --fault-at 20`): `RV_01_RUN_DI` drops while
  `RV_01_RUN_DO` is on. Alarm on a run command with no running feedback.
- Inject `slipping` on the elevator (`--fault BE_01=slipping --fault-at 20`): `BE_01_RUN_DI`
  stays on but `BE_01_ZSS_DI` drops; the program closes the gate and stops the belt, but it
  waits for the speed switch for ever and the silo empties at 264.7 s. Alarm when a run command
  has no speed switch after a few seconds, and stop the elevator.
- Inject `slipping` on the belt (`--fault BB_01=slipping --fault-at 20`): the belt keeps running
  but its speed switch is off, so the gate stays shut and nothing is received; the silo falls to
  83.5 kg by 300 s. Compare `INTAKE_KG` with the silo's gain to see a delivery go missing.
