# Carton check line

`scenes/carton-check-line.yaml` is the scene of PLAN 5.10. Cartons ride round a 90-degree curve
and up an incline, pass under a code reader and cross a checkweigher. A pusher knocks the light
ones and the unread ones off the outfeed into a reject bin, and a stack light shows the line's
state. The emergency-stop station stops the line.

The emergency-stop station is a plain input, not safety-rated. It models no safety relay, no
safety-rated input, no dual channel, no monitoring and no reset. The programs read it as any
other input, and stopping the belts on it is ordinary program logic, not a safety function.

Training and demo use only. Not a safety-rated simulation, and the programs are not safety-rated
programs.

## The plant

| Component | Type | What it does |
|---|---|---|
| `EMT_01` | box_emitter | A carton every 4 s: `carton` (2.0 kg, code 101, half of them), `light` (1.3 kg, code 101), `unlabelled` (2.0 kg, no code) |
| `CONV_01` | belt_conveyor | Infeed belt, 2 m at 0.5 m/s |
| `CRV_01` | curve (library composite) | A 90-degree curve of 1 m radius: four belt segments, 30 degrees apart |
| `CONV_02` | belt_conveyor | 1.5 m after the curve |
| `INC_01` | belt_conveyor | The incline: 2 m at 12 degrees, its discharge 0.416 m up |
| `CONV_03`, `BCR_01` | belt_conveyor, code_reader | The top belt and the code reader looking down on it |
| `CW_01` | checkweigher (library composite) | A 0.6 m belt over a scale, settling in 0.1 s |
| `PE_01` | photo_eye | At the checkweigher's discharge: the program weighs on its rising edge |
| `CONV_04`, `CYL_01` | belt_conveyor, pusher | The outfeed and the reject pusher 1 m along it |
| `REM_REJ`, `REM_GOOD` | part_remover | The reject bin and the good carton discharge |
| `SL_01` | stack_light (library composite) | Red over amber over green on a 2 m pole |
| `ES_01`, `OP_PED` | estop_station (library composite), scenery | The station on an operator pedestal: `pressed` and `healthy` (normally closed) |

A carton travels about 12 m from the emitter to the good discharge: 23 s at 0.5 m/s.

## I/O

The same addresses in both lockfiles; under `int16_scaled` the code spans 0 to 32767 (the code
itself) and the weight 0 to 10 kg.

| Tag | Modbus | Meaning |
|---|---|---|
| `BCR_01_NR_DI` | DI:0 | Code reader no-read |
| `BCR_01_RD_DI` | DI:1 | Code reader good read |
| `CONV_01_RUN_DI` | DI:2 | Infeed belt running |
| `CYL_01_EXT_DI` | DI:3 | Reject pusher extended |
| `ES_01_OK_DI` | DI:4 | E-stop station healthy (normally closed), a plain input |
| `ES_01_PB_DI` | DI:5 | E-stop station pressed |
| `PE_01_DI` | DI:6 | Checkweigher discharge eye |
| `SIM_HEARTBEAT_DI` | DI:7 | Simulator heartbeat, 1 Hz |
| `CONV_01_RUN_DO` to `INC_01_RUN_DO` | CO:0 to CO:8 | Run each belt, the curve and the checkweigher; enable the emitter; extend the pusher |
| `SL_01_AMB_DO`, `SL_01_GRN_DO`, `SL_01_RED_DO` | CO:9 to CO:11 | The stack light's lamps |
| `BCR_01_CODE_AI` | IR:0 | Last code read |
| `CW_01_WT_AI` | IR:2 | Checkweigher weight, kg |

The register addresses are the `float32` lockfile's (two registers each); the `int16_scaled`
lockfile has one each, IR:0 and IR:1. The coils in full are in the lockfiles.

## Sequence

The stand-in PLC (`examples/pyplc/carton-check-line.py`) and the OpenPLC program
(`examples/openplc/carton-check-line.st`) do the same:

1. While the station reads healthy, run every belt; pressed, stop them all and stop the infeed.
2. Feed cartons once the infeed belt has run for 1 s.
3. **The reader:** a good read of code 101 marks the carton on its way to the checkweigher as
   read; a no-read, or another code, marks it unread. The reader is closer to the checkweigher
   (1.5 m) than the cartons are to each other (2 m), so one mark is enough.
4. **The weigh:** on the discharge eye's rising edge the carton is on the platform. Reject it if
   it weighs under 1.8 kg or was not read.
5. **The reject:** each reject takes the next of four slots and its own 2.3 s timer from the eye
   to the pusher plate, then the pusher extends and retracts on its limit.
6. **The stack light:** red while the station is pressed, amber for 2 s after each reject, green
   while the line runs.

## Run it

```bash
uv run openfactory run scenes/carton-check-line.yaml --script examples/pyplc/carton-check-line.py
uv run openfactory test scenes/carton-check-line.yaml --script examples/pyplc/carton-check-line.py
uv run openfactory test scenes/carton-check-line.yaml --script examples/pyplc/carton-check-line.py --duration 300
```

Open the viewer at `http://127.0.0.1:8000/` and click the station's button to press it: the belts
stop and the stack light turns red. Click again to release it. The code reader's beam is green
on a read and yellow on a no-read.

With OpenPLC, follow [the quickstart](openplc-quickstart.md) for the container, then export
`scenes/carton-check-line.yaml` with `--analog-encoding int16_scaled`, configure with
`examples/openplc/carton-check-line.st`, and run with `--bind 0.0.0.0 --analog-encoding
int16_scaled` (the commands are in the [guides index](README.md)). Run under OpenPLC v3 (commit
`b5d4135`, the quickstart's pin, built natively and run directly with a hand-written Slave Device
config polling every 100 ms) on 2026-11-24, started 8 s after the simulator, the program passed
all four checks: at 60 s 5 cartons to the good discharge, 2 light and 1 unlabelled to the reject
bin; at 300 s 40, 12 and 16. The run is in real time over Modbus, so the counts move a little
from run to run.

## Expected result

| Check | 60 s | 300 s |
|---|---|---|
| `parts_reached REM_GOOD: carton` | 6, none anywhere else | 41, none anywhere else |
| `parts_reached REM_REJ: light, unlabelled` | 3 light, 1 unlabelled | 12 light, 16 unlabelled |
| `none_lost` | PASS | PASS |

Each part takes 22.9 s on average from the emitter to its remover. A program that does nothing
fails the three `parts_reached` checks at 60 s and at 300 s: no belt runs and no carton is made.

## Try this

- **A reader that reads nothing.** Inject `no_read` on the reader
  (`--fault BCR_01=no_read --fault-at 30`): every carton after it is a no-read, so the good ones
  go to the reject bin too (11 of 14 good cartons in 120 s). Count the no-reads in a row and stop
  the line when the reader is down, rather than reject good product.
- **A drifting scale.** Inject `drift` on the checkweigher's load cell
  (`--fault CW_01_CELL=drift:rate=0.05 --fault-at 30`): its reading climbs 0.05 kg a second, and
  light cartons begin to pass as good. Check the empty reading against the tare between cartons.
- **The station.** Press it with cartons on the incline: they stop where they are, held on the
  slope (the model has no slide-back), and run on when it is released.
