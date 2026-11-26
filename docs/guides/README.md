# Scene guides

One guide per shipped scene in `scenes/` (PLAN 2.7). Each scene comes with both Modbus address
lockfiles (`float32` and `int16_scaled`, ADR-0004), an OpenPLC program in `examples/openplc/`, and
a stand-in Python PLC in `examples/pyplc/` that runs the same sequence with no PLC installed
(PLAN 2.10). Start with the OpenPLC quickstart: it sets up the container once, and every other
guide refers back to it.

OpenFactory is a training and demo tool. It is not a safety-rated simulation, and none of these
programs is a safety-rated program.

| Scene | Guide | What it shows | Components |
|---|---|---|---|
| `sorting-by-height` | [OpenPLC quickstart](openplc-quickstart.md) | A photo eye above short boxes picks out tall ones; a timed pusher diverts them | belt conveyor, photo eye, pusher, emitter, removers |
| `sorting-by-color` | [Sorting by color](sorting-by-color.md) | A color sensor taught red and a diverter arm that slides red boxes onto a side lane, counting boxes in and out of the arm's section | belt conveyors, color sensor, diverter arm, photo eye |
| `conveyor-start-stop` | [Conveyor start/stop](conveyor-start-stop.md) | Hello world: a seal-in start/stop circuit with an NC stop button and a running light | belt conveyor, selector switch, pushbutton, pilot light |
| `buffer-and-release` | [Buffer and release](buffer-and-release.md) | Boxes queue against a stopper and leave in counted batches of three; a faster outfeed opens the gaps the count eye needs | belt conveyors, stopper, photo eyes |
| `two-lane-merge` | [Two-lane merge](two-lane-merge.md) | Two lanes merged through a turntable that turns to take side-lane boxes, alternating lanes; spring-raised stoppers | belt conveyors, turntable, stoppers, photo eyes |
| `palletizer-lite` | [Palletizer lite](palletizer-lite.md) | A gantry forms single layers of four on a layer-forming belt; a nine-step pick sequence and a placement count | belt conveyors, pick and place, stoppers, photo eyes |
| `tank-level-onoff` | [Tank level, on/off](tank-level-onoff.md) | A pump started at a low level switch and stopped at a high one keeps a head tank filled; water circulates through a hand valve | tanks, pump, pipes, hand valve |
| `tank-level-pid` | [Tank level, PID](tank-level-pid.md) | A PI loop through OpenPLC's PID block holds a tank's level through a control valve across a load step | supply, control valve, tank, level transmitter, consumer |
| `two-tank-cascade` | [Two tanks in series, cascade](two-tank-cascade.md) | Cascade level control: an outer PI on the lower tank sets an inner PI on the upper tank, across a load step | supply, control valve, two tanks, gravity line, transmitters, consumer |
| `batch-mix-heat` | [Batch mix and heat](batch-mix-heat.md) | A batch sequence: water and a warm syrup filled to a level each, heated to 50 °C and held, graded on the recipe and the temperature | two supplies, on/off valves, tank, level and temperature transmitters, heater, pilot light |
| `plantpax-tank-level` | [PlantPAx tank level](plantpax-tank-level.md) | The PlantPAx demo plant: `tank-level-pid`'s loop plus a transfer pump started as the load step, controlled by OpenPLC or by `P_AIn`, `P_PIDE`, `P_ValveC` and `P_Motor` ([the L5X](../plantpax.md)) | supply, control valve, tank, level transmitter, consumer, transfer pump |
| `inline-reject` | [Inline reject](inline-reject.md) | Built only in the scene editor: two belts snapped end to end, a photo eye above good boxes, and a pusher that knocks oversize ones off the side into a reject bin | belt conveyors, photo eye, pusher, emitter, removers |
| `silo-batch-weigh` | [Silo batch weighing](silo-batch-weigh.md) | Bulk solids (PLAN 5.7a): an airlock and a screw fill a weigh hopper to a 250 kg batch with a fast and a slow feed and an in-flight allowance, then a gate empties it; the silo refills itself | silo and weigh hopper (bins), rotary airlock, screw conveyor, slide gates, bulk supply and discharge |
| `hx-temperature-loop` | [Heat exchanger temperature loop](hx-temperature-loop.md) | Temperature through the flow network (PLAN 5.8a): a PI loop through OpenPLC's PID block holds process water at 40 °C leaving a plate heat exchanger by throttling its hot water; a heater keeps the hot-water tank hot | hot-water tank, heater, pump, control valve, plate heat exchanger, mains supply, hand valve, buffer tank, temperature and flow transmitters |
| `air-heating-coil` | [Supply air heating coil](air-heating-coil.md) | The air network (PLAN 5.8b): a fan draws outside air through a damper and a hot-water coil; a PI loop through OpenPLC's PID block holds the supply air at 30 °C by throttling the coil's hot water while the damper steps the air flow up | outside air intake, damper, heating coil, fan, ducts, plenum, room outlets, hot-water tank, heater, pump, control valve, temperature and flow transmitters |
| `bulk-dryer-moisture` | [Grain dryer exhaust loop](bulk-dryer-moisture.md) | A burner and a dryer (PLAN 5.8c): a PI loop through OpenPLC's PID block holds a grain dryer's exhaust at 70 °C on a burner's firing rate while the wet feed steps up; the grain leaves at about 16 % moisture. This scene models no burner management and no combustion safety. | wet grain intake, rotary airlock, rotary dryer, dried grain discharge, air intake, fan, burner, exhaust duct and stack, temperature and moisture transmitters |
| `transfer-filter-mix` | [Transfer, strainer and mix](transfer-filter-mix.md) | A pump fills an agitated mix tank through a strainer; dilution water behind a check valve; a relief valve returns the pump's flow while the inlet is shut; the program stops on a blinded strainer | tanks, pump, relief valve, strainer, check valve, on/off valves, agitator, transmitters, hand valve |
| `sorting-hall` | [Sorting hall](sorting-hall.md) | The sorting-by-height line, its program unchanged, in a hall of surroundings drawn from parametric shapes: a building frame, a platform with handrail and stair, cabinets, pipe racks, motors and a partition wall | belt conveyors, photo eye, pusher, emitter, removers; scenery: building, platform, cabinets, pipe racks, motors, walls |
| `carton-check-line` | [Carton check line](carton-check-line.md) | Cartons round a curve and up an incline, read and weighed; light and unread ones pushed off; a stack light, and an e-stop station read as a plain input (not safety-rated) | belt conveyors, curve, incline, code reader, checkweigher, photo eye, pusher, removers, stack light, e-stop station |

Every scene runs the same three ways:

```bash
# stand-in PLC, no PLC needed (add --as-fast-as-possible --duration 60 for a headless check)
uv run openfactory run scenes/<scene>.yaml --script examples/pyplc/<scene>.py

# OpenPLC: export the I/O list, configure OpenPLC (quickstart, step 6b), then run
uv run openfactory export scenes/<scene>.yaml --analog-encoding int16_scaled -o <scene>-int16.csv
uv run python tools/openplc_configure.py --program examples/openplc/<scene>.st \
    --csv <scene>-int16.csv --device-ip <WSL host IP>
uv run openfactory run scenes/<scene>.yaml --bind 0.0.0.0 --analog-encoding int16_scaled

# any other Modbus TCP PLC: the I/O list CSV has every address (float32 or int16_scaled)
uv run openfactory export scenes/<scene>.yaml -o <scene>.csv
```

Each scene also declares `checks:` (PLAN 2.11). In the conveyor scenes, every part reaches its
remover, none is lost, and none takes longer than the scene's `max_cycle_s` from spawn to
remover. In the process scenes (PLAN 3.3) a tank's level stays in its band once the loop has
settled, no tank overflows, no pump runs dry, a pump does not short-cycle, a control valve does
not hunt, and a batch holds its recipe and temperature. `openfactory test`
grades a program against them and exits 1 on a failure:

```bash
uv run openfactory test scenes/<scene>.yaml --script examples/pyplc/<scene>.py   # 60 s, fast
uv run openfactory test scenes/<scene>.yaml --plc --bind 0.0.0.0 --analog-encoding int16_scaled
```

With `--plc` the run takes 60 s of real time while your PLC (OpenPLC, as configured above)
controls the plant. What each check means, and why a stopped or jammed line fails, is in
[the scene format reference](../scene-format.md).

`tests/integration/test_shipped_scenes.py` runs every scene for 60 s under its stand-in script and
checks the remover counts each guide states.

## Send a scene as one file

A scene with meshes, lockfiles and a script is several files; a bundle is one (PLAN 2.18):

```bash
uv run openfactory bundle scenes/<scene>.yaml           # writes <scene>.ofz here
uv run openfactory validate <scene>.ofz
uv run openfactory test <scene>.ofz --bundled-script    # grade it with the script it carries
uv run openfactory run <scene>.ofz                      # a PLC drives it; the script stays off
```

The bundled script is Python: `--bundled-script` runs it, so give that flag only to a bundle you
trust. `bundle --no-script` leaves the script out. Details: `docs/scene-format.md`, "Bundles".

## A classroom on one simulator

Any number of browsers can open the same run (PLAN 4.3): bind the viewer beyond loopback
(`--bind 0.0.0.0`, and a fault token for the instructor, PLAN §6.4) and each trainee opens
`http://<host>:8000/`. Each browser has its own camera; the plant, its faults and the exam
switches are the simulator's, so all of them see the same ones, and every HUD shows how many
viewers are connected. One frame is serialized per 20 Hz broadcast whatever the number of
viewers; ten viewers on one machine left the simulation's 50 Hz untouched in the tests.

## Trend an analog input

In a scene with AI tags the viewer shows a **Trend** button at the bottom right (PLAN 3.6): it
draws one AI tag's last ten minutes, sampled at 2 Hz of simulated time, from
`GET /api/history?tag=TAG`. `?trend=TAG` in the address opens it on that tag, for example
`http://127.0.0.1:8000/?trend=TK_01_LT_AI` on `tank-level-pid`. The y axis fits the samples (the
tag's range is in the caption), so a 2 cm dip reads on a 2 m transmitter. A replay has no
history.

## Every tag change

A live run keeps every tag change of its last 600 s of simulated time, up to 20,000 changes
(PLAN 5.14a). `GET /api/iolog` lists them in order, each with its tick, its simulated time, the
tag, the new value and who wrote it (`simulation` for a DI or AI, `plc` for a DO or AO).
`?since_tick=N` gives only the changes after tick N, and `?tags=A,B` only those tags, for
example `http://127.0.0.1:8000/api/iolog?since_tick=300&tags=PE_01_DI,CYL_01_EXT_DO` on
`sorting-by-height`. `complete` is false when the cap has already dropped a change you asked
for. A replay serves the same endpoint from the recording, up to the moment it is showing.

## Viewer setting

The `setting` control at the bottom of the viewer chooses what the plant stands in (PLAN
4.15a): **light**, the default, a pale warm-grey concrete floor with pale-yellow lane markings
round the plant under a pale sky-grey that darkens a little toward the horizon, the floor
fading into it with no far edge; or **dark**, the dark blue-grey view the viewer had before.
`?setting=light` or `dark` in the address sets it for that page only; a choice made with the
control is remembered by the browser. It is never in the scene file. Status colours are the same
in both, and the readout's last line names the view (`view: light, status`).
`tools/screenshot.py`, `tools/look_shots.py` and `tools/flight.py` take `--setting`.

## Belt view

The `belts` control beside it chooses how belts are drawn (PLAN 4.15b): **status**, the default,
a running belt's surface in status green and a stopped one in status grey, with marks along its
edges that move at the belt's speed; or **realistic**, dark rubber with marks across it, each belt's
status on a lamp at its drive and on a bar at the left of its label. Every other status colour is
the same in both. `?belts=status` or `realistic` sets it for one page; a choice made with the
control is remembered by the browser, never in the scene file. The tools take `--belts`.

## Viewer quality

The control at the bottom left of the viewer sets how the plant is lit (PLAN 4.14). There are
three levels:

- **low:** the original flat lighting, the lightest on a slow machine.
- **standard:** filmic tone mapping and a studio environment, so painted steel and parts have
  form.
- **high:** standard plus soft shadows that ground the plant on the floor.

`?quality=low`, `standard` or `high` in the address sets the level for that page only. A level
chosen with the control is remembered by the browser. Status colors are the same at every level:
running green, stopped grey and alarm colors are drawn at their exact ISA-101 values, and no
shadow falls on them ([component reference](../components.md#conventions), "Status colors").

With no level in the address and none chosen, a person's browser starts at standard and an
automated browser at low. "Automated" means exactly one thing: `navigator.webdriver` is `true`,
the flag the WebDriver standard has a browser set while automation controls it (verified under
Playwright's Chromium only). Headless mode, the user agent and the screen size are not looked
at. `tools/screenshot.py` always puts `?quality=` in the address (default low), so the address
decides there; the Playwright tests and tools that open the viewer without it (the instructor,
multi-viewer, editor, exam, reconnect, trend, comms-menu and replay tests, and
`tools/tick_drift.py`) start at low through this check. The control's tooltip
says the same; the check is `isAutomatedBrowser` in `web/src/quality.ts`.

## Record a run, replay it anywhere

`--record` on `run` or `test` writes the whole run, scene included, to one file; anyone can replay
it in the viewer with no scene file and no PLC (PLAN 2.12). Attach it to a bug report, or use it for
a screenshot that comes out the same every time:

```bash
uv run openfactory test scenes/<scene>.yaml --plc --record run.ofrec   # or run ... --record
uv run openfactory replay run.ofrec                 # open http://127.0.0.1:8000/ (REPLAY on the HUD)
uv run openfactory replay run.ofrec --speed 4 --loop
uv run openfactory replay run.ofrec --io            # every I/O change with its time and tick
uv run openfactory replay run.ofrec --paused        # start paused: play, seek and step in the viewer
uv run openfactory strip run.ofrec --at 8.6         # six stills around 8.6 s and what changed
uv run openfactory explain run.ofrec                # why each failed check failed, part by part
```

In the viewer, the replay bar plays and pauses (Space), drags to any moment, and steps one
recorded frame back or forward (the arrow keys). `openfactory strip` and `openfactory explain`
are described in [Looking at the plant](../looking-at-the-plant.md#the-film-strip).

A recording holds simulated time only and nothing about your machine (no paths, host names or
tokens), so two recordings of the same scripted run are identical byte for byte. A 60 s sorter
run is about 40 KB. Recordings are not committed to the repository (CLAUDE.md, 1 MB rule),
except the one in each demo kit (`kits/`, PLAN 2.14).

## Studio 5000 tags and Ignition

Every scene exports controller tag stubs for Studio 5000 and Ignition 8.3 tags, and `run --opcua`
serves the I/O table over OPC UA for an Ignition HMI (PLAN 2.3, 2.4; details in
[docs/ignition.md](../ignition.md)). Both files are for training and demos and need PE review
before any client use.

```bash
uv run openfactory export scenes/<scene>.yaml --format l5x -o <scene>-tags.L5X
uv run openfactory export scenes/<scene>.yaml --format ignition -o <scene>-tags.json
uv run openfactory run scenes/<scene>.yaml --opcua      # opc.tcp://127.0.0.1:4840/openfactory/
```
