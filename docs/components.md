# OpenFactory component reference

Every component type a scene can use, with its parameters, its I/O ports, and how it behaves. The
authoritative definitions are the scene schema (`src/openfactory/core/schema.py`, exported to
`web/public/scene.schema.json`) and each type's module docstring in `src/openfactory/components/`;
`tests/unit/test_component_reference.py` checks that every registered type has a section here
naming all of its parameters and ports.

OpenFactory is a training and demo tool. It is not a safety-rated simulation.

## Conventions

- **Common fields.** Every component has `id` (all caps, for example `CONV_01`), `type`,
  `description` (ISA-5.1 style), `position` `[x, y, z]` in meters, and `rotation_deg` (about +y,
  default 0). The frame is right-handed with y up and x along the main flow; seen from above,
  positive `rotation_deg` turns local +x toward world -z. Each section says where the origin is.
- **Ports.** A port is bound to a tag in `io:`. Commands from the PLC are `DO`/`AO`, feedback to
  the PLC is `DI`/`AI`, and the tag's suffix must match. A binding is a tag name or a mapping
  (`{tag, address, initial}`, plus the 2.17 transforms `invert`, `on_delay_s`, `off_delay_s`,
  `combine`/`from`, and `window` on an AI port). Required ports must be bound; optional ones may be
  left out, and an unbound command reads as its default.
- **Analog ranges (PLAN 3.7).** Each analog port has a range in its units, and the tag bound to it
  is scaled against that range under `int16_scaled` (raw 0 to 32767). An AI or AO binding may give
  the tag its own: `{tag: TK_01_LT_AI, range: [0, 2.0]}`, in the port's units. The component still
  works in the port's physical units, so `speed: {tag: CONV_01_SPD_AO, range: [0, 50]}` makes a
  PLC's full scale 50 % speed. `units` is a label for the I/O list CSV and CONTEXT.md only
  (ruled 2026-11-08; `docs/scene-format.md`): it converts nothing. The lockfile records the range each tag is scaled against, so a
  changed range fails the lockfile check until its line is deleted.
- **Limit switches.** Actuators report their ends the same way: a limit DI is true only at its
  end of travel, and false while moving. Commands are held, not pulsed: while the command is true
  the actuator drives to its far end, and when it is released it drives back, reversing at once on
  a change mid-travel. Limits are written from the first tick.
- **Sized defaults.** Some heights default to sizes taken from the scene at load time (the tallest
  part any `box_emitter` can spawn, or the belt a component stands on). `openfactory lint` warns
  (W206) when a plate, blade, or arm top set by hand is below an emitted part's centre of mass.
- **Status colors (PLAN 4.14).** A surface that shows a status (a running or stopped belt, a lit
  lamp, a pressed button, a sensor's beam, an alarm) is drawn in its ISA-101 color
  (`web/src/isa101.ts`) at that color's exact hex, at every viewer quality level: it is unlit,
  not tone mapped, and no shadow falls on it. Equipment that shows a status only while active (a
  pressed pushbutton's cap, a lift's posts while moving, a pusher's plate while extending, a raised
  stopper's blade, an overflowing tank's liquid) is shaded like other equipment the rest of the
  time. A machine's status surface (a pump's volute, a fan's housing, a motor, a feeder's drive)
  is running green only while it runs and stopped grey otherwise; a `supply` or `drain` end is
  green while liquid passes it and stopped grey otherwise (PLAN 4.15c). An emitter, a remover, a
  frame or a plate that is not a status never wears a status colour. An unlit
  `pilot_light` lens follows one rule for every lamp color: each channel is a fifth of the lit
  color in linear light, unlit = sRGB(0.2 x linear(lit)), using the sRGB transfer function
  (`dimmed` in `web/src/components/devices.ts`). It is dark glass of the lamp's color and never
  a status color itself:

  | Lamp `color` | Lit | Unlit |
  |---|---|---|
  | `green` | `#22C55E` | `#0B5E29` |
  | `red` | `#EF4444` | `#731C1C` |
  | `amber` | `#FACC15` | `#796105` |
  | `white` | `#E5E7EB` | `#6E6F71` |
  | `blue` | `#60A5FA` | `#2A4E79` |
  | `black` | `#111827` | `#04060D` |
- **Faults (PLAN 2.6).** Every component has `fault_inject(kind, **params)` and `clear_fault()`;
  each section lists the kinds its type supports. One fault per component at a time: injecting
  replaces the current one. Inject from the viewer (right-click a component, or long-press it on a
  touch screen) or over HTTP (`POST /api/fault` with `{"id", "kind", "params"}`, `GET /api/fault`
  for the active ones and what each component supports, `DELETE /api/fault/{id}`). A fault acts
  from the next tick; the component's label shows it in ISA-101 alarm yellow. On loopback the
  fault API is open; with the viewer bound beyond loopback it needs the token set with
  `--fault-token` or `[server] fault_token` (in `openfactory.local.toml`), sent in the
  `X-OpenFactory-Fault-Token` header (the menu asks for it once), and with no token it is off
  (PLAN §6.4). Headless, `openfactory run` and `openfactory test` take
  `--fault ID=KIND[:key=value,...]` and `--fault-at T` (PLAN 2.11), for example
  `--fault CYL_01=slow:factor=0.25 --fault-at 10`.
- **Comms faults (PLAN 2.13, 2.13b)** belong to the protocol servers, not a component, and
  leave the simulation running. One fault covers every server in the run, Modbus TCP and OPC UA
  alike. `POST /api/fault` with `{"comms": {"drop": true}}` makes the servers ignore every request
  (no reply: the PLC's or the OPC UA client's requests time out, and a write in a dropped request
  is not applied, as on a pulled cable; OPC UA subscriptions get no notifications either);
  `{"comms": {"latency_ms": 300}}` answers every request 300 ms late (and sends each OPC UA
  notification 300 ms late). `DELETE /api/fault/comms` clears it and `GET /api/fault` shows it
  under `comms`, with the servers it covers under `protocols`. In the viewer, right-click (or
  long-press) empty space for the comms menu: drop, a 250 or 1000 ms delay, or clear. Headless:
  `--fault comms=drop` or `--fault comms=latency:ms=300`, with `--fault-at T`. Use it to test a
  program's comms watchdog, how it treats stale inputs, or Ignition's Bad quality. Latency
  assumes the client waits for each reply before its next request, as PLC Modbus masters
  (OpenPLC included) do. On OPC UA, where a client keeps several requests in flight (publish
  requests, a watchdog read), each request is handled the latency after it arrived, as a slow
  network delivers it, so two requests sent together are both answered one latency later, in
  order. A connection's requests are always answered in the order sent: lowering or clearing
  the latency while requests wait lets new ones through only behind them. A client whose own watchdog or request timeout is shorter than the latency sees a dead
  server: asyncua's client probes every `watchdog_intervall` (default 1 s) and disconnects when
  a probe times out. An asyncua client whose requests timed out closes its connection and must
  reconnect once the fault clears; Ignition reconnects by itself.
  - `stuck_on` / `stuck_off` (`port`: one DI port, default all): the device's DI output reads
    true / false. It is the device's output, before any binding transform, so an NC eye stuck on
    reads false at the PLC. That is where a real fault lives: the sensor's output is what sticks,
    and NC wiring (`invert: true` on the binding) still inverts it on the way to the PLC. Not for
    analog outputs.
  - `jammed`: the belt or actuator stops where it is; feedback stays honest.
  - `slow` (`factor`, default 0.5): it moves at that fraction of its speed.
  - `misaligned` (`offset_m`, default 0.05): the sensor sees that far late (or early, negative).
  - `noisy` (`rate` per second, default 0.5; `duration_s`, default 0.2): random dropouts, long
    enough for 100 ms PLC polling to see; a DI drops to false, an AI reads the top of its range.
    Seeded per component, so a run replays and other random draws are not shifted.
  - `drift` (`rate` units per second, default 0.01): an analog reading grows with simulated time.
  - `signal_fail` (`high`, default 0): a transmitter's 4-20 mA loop fails and it reads the NAMUR
    NE 43 failure level: 3.6 mA, below its range, or with `high=1` 21 mA, above it (PLAN 3.2).
- **Custom mesh (PLAN 2.15).** Any component may add `mesh: {file, scale, offset, rotation_deg}`
  to draw its own `.glb` model in place of its fixed housing; `docs/scene-format.md` has the
  fields. The mesh is visual only. What it replaces, per type: the cylinder body (`pusher`), the
  actuator housing under the belt (`stopper`), the pivot (`diverter_arm`), the gantry beam,
  portal frames, and legs (`pick_and_place`), the sensor housing (`distance_sensor`,
  `color_sensor`; the taught-color swatch stays), side rails, legs, and end drums
  (`belt_conveyor`), side rails and legs (`roller_conveyor`), the pedestal (`turntable`), and the
  panel plate (`pushbutton`, `pilot_light`; `selector_switch` also its bezel). Moving and
  status-colored parts (plate, rod, blade, arm, carriage, pad, deck, belt, rollers, beams, lamps)
  stay primitives. `photo_eye` (its heads move with a `misaligned` fault), `box_emitter`, and
  `part_remover` (outlines of a zone, not equipment) have no housing: their mesh is drawn beside
  the primitive.
- **Default models (PLAN 4.2).** Without a scene `mesh`, a type that has one draws its housing
  from OpenFactory's own model (`web/public/housings/<model>.glb`, built by
  `tools/make_models.py`, our own CC-BY-4.0 work, credited in `ATTRIBUTION.md`), fitted to the
  component's declared dimensions: rails stretched to its length, legs to its height above the
  floor. A model is not one fixed shape per type: it is a kit of named parts that the type's
  builder places and stretches from the scene, so one file fits every size, and types may share
  a file (`belt_conveyor` and `roller_conveyor` both use `conveyor_frame.glb`). A component's
  copies are merged into one mesh per material, so a model costs a few draw calls. It
  replaces the same parts a scene mesh would and is visual only; a scene `mesh` still wins.
  If a model fails to load, the primitive stays. The ten types with a default model:
  `belt_conveyor` (channel rails, legs on feet, braces, end drums and bearing blocks);
  `roller_conveyor` (the same frame, no drums); `photo_eye` (emitter and receiver heads with a
  face plate, lens and cable gland, on angle brackets; they hang with the beam, so a
  `misaligned` fault moves them, although a scene mesh on a photo eye is still drawn beside);
  `pusher` (a round aluminium barrel and four tie rods stretched to the stroke, square end caps
  with the rod gland and air ports, and a mounting foot under each cap);
  `stopper` (the actuator under the belt: a flange plate, a square cylinder body with a round
  barrel end, and two air ports);
  `turntable` (the pedestal: a slewing bearing under the platform, a round column stretched to
  the floor, and a base plate with a collar; none when the turntable stands under 0.1 m from
  the floor);
  `diverter_arm` (the drive on the pivot: a hub, a right-angle gearbox, and the motor behind
  the pivot, away from the arm at rest);
  `pushbutton` (the enclosure, a legend plate, and an aluminium guard collar around the cap);
  `pilot_light` (the enclosure, a legend plate, and a faceted aluminium bezel ring around the
  lens);
  `selector_switch` (the enclosure, a legend plate, a dark bezel, and index marks at the a,
  center and b positions).
- **Viewer authority (PLAN §3.3).** Parts on conveyors, pushed by a plate, or held by a stopper
  are simulated by the viewer's Rapier physics. Parts held by a gripper, touching a diverter arm,
  or on a turning turntable deck follow the core's position. Sensors are read by the core only.

## Conveyors

Conveyors carry parts. They can be joined with `connections:` (`{from: A, to: B}`), which hand a
part from A's discharge end to B's infeed across any gap or height step.

### `belt_conveyor`

A powered belt. Origin: centre of the infeed end at belt-top height; flow is local +x.

| Parameter | Default | Meaning |
|---|---|---|
| `length` | required | Belt length along local x, meters |
| `width` | required | Belt width, meters |
| `speed_mps` | required | Surface speed at 100 % speed command |
| `bidirectional` | false | Runs both ways; needs `reverse` bound (PLAN 2.5b) |
| `incline_deg` | 0 | Slope along the flow, degrees, -30 to 30: positive rises toward the discharge end (PLAN 5.10) |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `run` | DO | yes, unless a `vfd_motor` drives it | Run command |
| `speed` | AO, 0 to 100 % | no | Speed command; unbound means 100 % |
| `running` | DI | no | Running feedback; follows `run` in the same tick |
| `reverse` | DO | with `bidirectional` | Reverse command: with `run`, flow toward the infeed end |

The surface speed follows the target (`speed_mps` × speed % while `run`, else 0) with a linear ramp
of 0.3 s for a full-scale change. Parts accelerate at the scene friction μ × 9.81 m/s².

**Reversing (PLAN 2.5b).** With `bidirectional: true` and `reverse` on, `run` drives the belt toward
the infeed end at the same speed; `reverse` alone does nothing, and a change of direction ramps
through zero (0.6 s for a full reversal). Parts queue nose to tail in reverse as forward, a raised
stopper blade stops a part coming from its far side, and a part passing the infeed end hands back
to the conveyor feeding this one through an active connection (at a merge, the feeder whose
discharge end is nearest), else it falls off the end; fed only by an out-of-line or out-of-level
deck, it waits at the infeed end. The viewer draws an arrow on the near rail, pointing the way the
belt runs. Example: `tests/scenes/demo-reversing.yaml`.

Faults: `stuck_on`, `stuck_off`, `jammed`, `slow` (jammed stops the belt at once and `running` still
follows `run`; stuck faults act on `running`).

**Inclines (PLAN 5.10).** With `incline_deg` set the belt slopes along its flow: `length` is
measured along the belt, so its discharge end stands `length·sin θ` above its infeed. A part on
it moves along the slope at the belt's speed and rises with it, held upright, its centre half its
height above the belt there; it lands on the slope where it falls onto it and hands off at either
end as on a level belt, so a level belt whose infeed is at the incline's discharge takes it on.
The slope does not reduce the friction and a part never slides back: `openfactory lint` warns
(W224) when `tan θ` is above the scene's friction, where a real part would. The viewer draws the
belt and its rails on the slope with plumb legs, and places parts on it at the core's position.
An incline is a belt with a slope, not a type of its own.

**How it is drawn (PLAN 4.15b, [the look](look.md)).** The viewer has two belt views, chosen in
the viewer (`?belts=` or its `belts` control), never in the scene. In the **status** view, the
default, the belt's whole surface is status green while `run` is on and status grey otherwise,
exact and unlit, and short charcoal marks along its two edges move with the core's belt travel
(`travel_m`, speed × time), so a running belt visibly runs while the middle of the belt stays its
exact status colour. In the **realistic** view the belt is dark matt rubber with marks across it
that move the same way, and its status is on a lamp on the drive's terminal box and on a bar at the
left of its label, in the same exact colours. Either way the marks stand still when the belt does.
A motor and gearbox hang on the frame at the discharge end, on the side with less beside it (a
curve has one, on its last segment).

**Snap ports** (PLAN 4.1d, `load`): `infeed` at the origin and `discharge` `length` along
local +x, both at belt-top height; the editor snaps a conveyor's end to another's, and the lint
checks them (W212, W213). On a `bidirectional` belt both ends both send and receive.

**Mount ports** (PLAN 4.1g1, `mount`): `rail_left` and `rail_right`, its side rails seen looking
along the flow (local z = -`width`/2 and +`width`/2), at belt-top height from the infeed end for
`length`, each facing in across the belt. A sensor, pusher, stopper or diverter dropped on one in
the editor is placed by its type's rule ([the editor guide](editor.md), "Dropping a device on a
rail"); the lint checks that an eye, stopper or diverter reaches across (W214).

### `roller_conveyor`

Driven rollers. Same origin, ports, and speed behavior as `belt_conveyor`. Drawn (PLAN 4.15b): the
rollers turn with the belt travel; in the status view they show status as a belt does, in the
realistic view they are lit metal and the status is on the drive's lamp and the label.

| Parameter | Default | Meaning |
|---|---|---|
| `length` | required | Conveyor length, meters |
| `width` | required | Roller width, meters |
| `speed_mps` | required | Roller surface speed at 100 % speed command |
| `roller_pitch` | 0.1 | Roller spacing, meters (viewer only) |
| `friction` | scene friction | Roller-to-part μ; lower values make parts take longer to reach speed |
| `bidirectional` | false | Runs both ways, as `belt_conveyor`; needs `reverse` bound |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `run` | DO | yes, unless a `vfd_motor` drives it | Run command |
| `speed` | AO, 0 to 100 % | no | Speed command |
| `running` | DI | no | Running feedback |
| `reverse` | DO | with `bidirectional` | Reverse command, as `belt_conveyor` |

Parts on it accelerate at its own `friction` × 9.81 m/s² (9 ticks to 0.5 m/s at μ 0.3, against 4
at μ 0.8), in the headless model and in the viewer alike.

Faults: `stuck_on`, `stuck_off`, `jammed`, `slow` (as `belt_conveyor`).

**Snap ports** (PLAN 4.1d, `load`): `infeed` and `discharge`, as `belt_conveyor`.

**Mount ports** (PLAN 4.1g1, `mount`): `rail_left` and `rail_right`, as `belt_conveyor`.

### `turntable`

A short belt (the deck) on a platform that turns 90 degrees. Origin: the deck centre (the pivot)
at deck-belt top height; at 0 degrees the deck flows along local +x. Unlike `belt_conveyor`, the
origin is not the infeed end.

| Parameter | Default | Meaning |
|---|---|---|
| `length` | required | Deck length, meters |
| `width` | required | Deck width, meters |
| `speed_mps` | required | Deck belt speed while running |
| `turn_deg` | 90 | 90 (counter-clockwise from above) or -90 |
| `turn_time_s` | 1.0 | Time for the full turn, seconds |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `run` | DO | yes | Deck belt run command |
| `turn` | DO | yes | Turn command |
| `running` | DI | no | Deck belt running feedback |
| `at_0` | DI | no | At 0 degrees |
| `at_90` | DI | no | At `turn_deg` |

- `turn` held true drives the deck to `turn_deg`; `turn` released returns it to 0. This is the
  same convention as the pusher's `extend`. `at_0` and `at_90` are both false while moving.
- Parts on the deck turn with it about the centre, in orientation as well as position (PLAN
  2.5b): a long box leaves a turned deck turned. Collision and sensing use its box rounded to the
  nearest 90 degrees, exact once the deck stops. The deck belt carries parts along its current
  heading.
- A turntable may appear in several `connections`, feeding (or fed by) different conveyors. A
  connection to or from the deck hands parts across only while the two conveyors' headings agree
  within 1 degree. A part reaching the end of a conveyor whose connections are all out of line
  waits there, as a box held against a turned deck's side would. The viewer's physics has no wall
  at that end, so a scene stops parts before it (a stopper ahead of the deck, or a stopped
  belt), as `scenes/two-lane-merge.yaml` does.
- In the viewer, parts on a turning deck follow the core's position.

Faults: `stuck_on`, `stuck_off`, `jammed`, `slow` (jammed stops the deck belt and the turn; stuck
faults act on `running`, `at_0`, `at_90`).

**Snap ports** (PLAN 4.1d, `load`): `infeed` and `discharge` at -`length`/2 and +`length`/2
from the deck centre at rest, and `infeed_turned` and `discharge_turned` with the deck at
`turn_deg`.

### `lift`

A short belt (the deck) that rises and falls between two heights (PLAN 2.5b). Origin: the centre
of the deck's infeed end at deck-belt top height with the deck at the bottom, as `belt_conveyor`;
flow is local +x and the deck rises straight up.

| Parameter | Default | Meaning |
|---|---|---|
| `length` | required | Deck length, meters |
| `width` | required | Deck width, meters |
| `speed_mps` | required | Deck belt speed while running |
| `lift_height` | required | Rise from the bottom to the top, meters |
| `lift_time_s` | 2.0 | Time for the full rise, seconds |
| `start` | `bottom` | Where the deck starts: `bottom` or `top` |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `run` | DO | yes | Deck belt run command |
| `raise` | DO | yes | Raise command |
| `running` | DI | no | Deck belt running feedback |
| `at_top` | DI | no | At the top |
| `at_bottom` | DI | no | At the bottom |

- `raise` held true drives the deck to the top; released, it returns to the bottom (the stopper's
  `raise` and the turntable's `turn` work the same way). `at_top` and `at_bottom` are both false
  while moving.
- Parts on the deck move up and down with it; the deck belt carries them along local +x.
- A lift may appear in several `connections`, feeding (or fed by) conveyors at different heights.
  A connection to or from the deck hands parts across only while the two belt tops are level
  within 1 mm, so a lift fed at the bottom hands parts on at the top. A part reaching the end of a
  conveyor whose connections are all out of level waits there. A part sticking out over the
  deck's end when it starts to move goes with the deck: wait for `at_top` or `at_bottom` before
  running the deck belt.
- In the viewer, parts on a moving deck follow the core's position. Example:
  `tests/scenes/demo-lift.yaml` with its stand-in script.

Faults: `stuck_on`, `stuck_off`, `jammed`, `slow` (jammed stops the deck belt and the lift; slow
runs both at half speed; stuck faults act on `running`, `at_top`, `at_bottom`).

## Actuators

**Snap ports** (PLAN 4.1d, `load`): `infeed` and `discharge` with the deck at the bottom, as
`belt_conveyor`, and `infeed_top` and `discharge_top` `lift_height` above.

### `pusher`

A single-solenoid, spring-return linear actuator. Origin: centre of the retracted push-plate face;
the plate extends along local +z. Drawn (PLAN 4.15c): a mid-grey cylinder with its rod, bolted to a
mounting rail on two posts down to the floor; the plate is painted steel, status green only while
extending.

| Parameter | Default | Meaning |
|---|---|---|
| `stroke` | required | Plate travel, meters |
| `extend_time_s` | required | Time for the full stroke, seconds |
| `plate_width` | 0.3 | Plate width along local x, meters |
| `plate_height` | sized | Plate height, centred on the origin; unset: the plate top reaches 3/4 of the tallest emitted part above the belt it sweeps (0.15 m without one) |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `extend` | DO | yes | Extend command |
| `extended` | DI | no | Extended limit switch |
| `retracted` | DI | no | Retracted limit switch |

An advancing plate pushes every part it overlaps along local +z; a retracting plate does not pull.
`openfactory lint` warns when the plate top is below an emitted part's centre of mass (W206) or the
stroke stops short of the far edge of the belt the plate sweeps (W207), which leaves a part
straddling the seam. When a gap separates that belt from the belt beyond, W207 asks for the
stroke that puts the whole part on the belt beyond: its near edge plus half the deepest emitted
part's depth along the stroke ("stroke 0.6 m leaves the part straddling the seam; 0.9 m puts it
fully on CONV_02").

Faults: `stuck_on`, `stuck_off`, `jammed`, `slow` (jammed freezes the plate where it is, with honest
limits; stuck faults act on the limit switches).

Dropped on a rail in the editor (PLAN 4.1g1), its retracted face goes 0.05 m outside the rail,
extending across the belt, with the plate's bottom 0.05 m above the belt; W207, not W214, checks
its stroke.

### `stopper`

A blade that rises out of the belt to hold parts. Origin: centre of the blade's upstream face at
belt-top height; the blade spans local z and stops flow along local +x. Drawn (PLAN 4.15c): the
actuator under the belt bolted to a cross plate between the conveyor's rails; the blade painted
steel, status green while raised or rising.

| Parameter | Default | Meaning |
|---|---|---|
| `width` | belt width | Blade width across the flow; unset: the width of the belt under it |
| `height` | sized | Raised blade top above the belt; unset: the tallest emitted part's centre of mass, at least 0.05 m |
| `raise_time_s` | 0.2 | Time to raise or lower, seconds |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `raise` | DO | yes | Raise command |
| `raised` | DI | no | Raised limit switch |
| `lowered` | DI | no | Lowered limit switch |

- While the blade is anywhere above fully lowered, a part whose front face reaches the blade stops
  there and the parts behind it queue nose to tail. Lowering releases them once the blade is fully
  down, first in, first out.
- A part already over the blade line when the blade rises passes over it; the next one stops.
- A spring-raised stopper (up when de-energized) is `raise: {tag: X_DO, invert: true}`.
- In the viewer the blade's collider is switched off once it is fully lowered, so a part sliding
  over a blade lying flush with the belt cannot catch on its edge.
- Queue formation against a raised stopper is a parity trace (`parity-stopper`): Rapier and the
  headless model agree within 2 ticks.

Faults: `stuck_on`, `stuck_off`, `jammed`, `slow` (jammed freezes the blade, so a blade jammed
partly up still holds parts).

Lint: (W214, PLAN 4.1g1) warns when it stands on a belt or roller conveyor and its blade (`width`, or the belt's) stops more than 1 mm short of either rail.
Dropped on a rail in the editor, it goes on the centre line at belt-top height.

### `diverter_arm`

A paddle on a pivot at the edge of a belt. Origin: the pivot at belt-top height; at rest the arm
lies along local +x.

| Parameter | Default | Meaning |
|---|---|---|
| `length` | required | Arm length from the pivot, meters |
| `height` | sized | Arm top above the belt; unset: 3/4 of the tallest emitted part (0.15 m without one) |
| `swing_deg` | 45 | Extended angle, -90 to 90 and not 0; positive swings toward local +z |
| `extend_time_s` | 0.5 | Time to swing out or back, seconds |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `extend` | DO | yes | Extend command |
| `extended` | DI | no | Extended limit switch |
| `retracted` | DI | no | Retracted limit switch |

The arm is a frictionless fence for parts on its belt and on belts level with it, such as the side
belt under its tip, so a part already partly across the seam is still guided. A part carried
into an extended arm slides along it at the belt speed × cos(`swing_deg`) and falls onto the side
belt once its centre is past the belt edge; a swinging arm sweeps the parts it reaches. While a
part touches the arm, the viewer places it at the core's position instead of simulating it, so it
stays square to the world axes as in the headless model; the `parity-diverter` trace agrees within
1 tick.

Faults: `stuck_on`, `stuck_off`, `jammed`, `slow` (jammed freezes the arm at its current angle).

Lint: (W214, PLAN 4.1g1) warns when it stands on a belt or roller conveyor and its tip at `swing_deg` stops more than 1 mm short of the rail across from its
pivot (it swings off the belt, or not far enough). Dropped on a rail in the editor, its pivot
goes on the rail, at rest along the flow, and `swing_deg` is signed to swing over the belt.

### `pick_and_place`

A two-axis pneumatic gantry with a gripper pad. Origin: bottom centre of the pad, raised, over the
pick point; the traverse runs along local +x and the pad drops along -y.

| Parameter | Default | Meaning |
|---|---|---|
| `travel` | required | Pick to place distance along local +x, meters |
| `stroke` | required | Vertical lowering distance, meters |
| `travel_time_s` | 1.0 | Time for the full traverse, seconds |
| `lower_time_s` | 0.3 | Time to lower or raise, seconds |
| `grip_size` | [0.25, 0.05, 0.25] | Pad size x, y, z, meters |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `traverse` | DO | yes | Held: travel to the place side; released: back to pick |
| `lower` | DO | yes | Held: lower the pad; released: raise it |
| `grip` | DO | yes | Grip command |
| `at_pick` | DI | no | At the pick side |
| `at_place` | DI | no | At the place side |
| `lowered` | DI | no | Pad fully lowered |
| `holding` | DI | no | Holding a part |
| `contact` | DI | no | Pad touching a part: resting on one, or holding one (PLAN 2.5b) |

- `grip` on while the pad is fully lowered or in contact picks the highest part whose top is within 2 cm of the
  pad and whose footprint overlaps it. The part moves with the pad, keeping its offset. `grip` off
  drops it where it is, and it falls onto whatever is below.
- A lowering pad stops on the top of the highest part under it (PLAN 2.5b): over a part taller than
  the stroke allows, the pad rests on it with `lowered` false (`lowered` is the full-stroke limit,
  the pad's true position) and `contact` true, and `grip` picks it there. Only the pad collides; a
  held part does not stop on what is below it. Size `stroke` so the lowered pad meets the part's
  top for a full-stroke pick.
- In the viewer, held parts follow the core's position.

Faults: `stuck_on`, `stuck_off`, `jammed`, `slow` (jammed freezes both axes; a held part stays
held).

## Sensors

### `photo_eye`

A through-beam photo eye. Origin: the beam midpoint; the beam spans local z. Drawn (PLAN 4.15c):
each head on a post with a tab to the side rail of the belt its beam crosses, or on a post to the
floor when the beam crosses no belt.

| Parameter | Default | Meaning |
|---|---|---|
| `beam_length` | required | Beam length, meters |
| `debounce_ms` | 20 | On/off debounce of `detect`, milliseconds, 0 to 1000 (PLAN 2.5b); 20 is one tick at 50 Hz |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `detect` | DI | yes | True while a part blocks the beam (`debounce_ms` debounce on both edges) |

Faults: `stuck_on`, `stuck_off`, `misaligned`, `noisy` (misaligned moves the beam `offset_m` along
the flow; positive sees late).

Lint: (W214, PLAN 4.1g1) warns when it stands on a belt or roller conveyor and its beam, across the belt, stops more than 1 mm short of either rail. Dropped on a
rail in the editor, its beam midpoint goes over the centre line, across the belt.

### `distance_sensor`

A laser or ultrasonic range sensor. Origin: the sensor face. Drawn (PLAN 4.15c): a body with a
lens; looking down (`axis: -y`), it hangs from an arm on a post standing on the side rail of the
belt below; looking across, it stands on a post to the rail or the floor. The `color_sensor` and
`code_reader` are drawn the same way.

| Parameter | Default | Meaning |
|---|---|---|
| `axis` | `+z` | Beam direction: `+z` across the flow (turned with the sensor) or `-y` straight down |
| `beam_length` | 1.0 | Measuring range, meters |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `distance` | AI, 0 to `beam_length` m | yes | Distance to the nearest part or belt along the beam; `beam_length` when clear |
| `switching` | AI, 0 to `beam_length` m | no | The same distance, for a windowed DI binding |

- The ports' range is set per sensor, 0 to `beam_length`, so `int16_scaled` maps 0 m to raw 0
  and `beam_length` to raw 32767. The int16_scaled lockfile records that range; changing
  `beam_length` fails the lockfile check (and `openfactory lint`, E101) until the PLC's scaling is
  updated and the tag's `ranges:` line is deleted.
- Bind `switching` with a window to get a switching output, true while the distance is inside it:
  `switching: {tag: DS_01_TALL_DI, window: [0.1, 0.3]}`. The I/O list CSV shows the window on
  that row (`window 0.1 to 0.3 m`).
- The beam stops at belts as well as parts (a belt is a thin slab under its top surface), so
  looking down at a belt it reads the belt's distance when no part is under it.

Faults: `misaligned`, `noisy`, `drift` (misaligned adds `offset_m` to the reading; a dropout reads
`beam_length`).

### `color_sensor`

A diffuse color sensor taught one color (added for `scenes/sorting-by-color.yaml`, PLAN 2.7).
Origin: the sensor face.

| Parameter | Default | Meaning |
|---|---|---|
| `teach` | required | The taught color: `red`, `green`, `blue`, `yellow`, `white`, or `black` |
| `axis` | `-y` | Beam direction: `-y` straight down, or `+z` across the flow (turned with the sensor) |
| `beam_length` | 0.5 | Sensing range, meters |
| `debounce_ms` | 0 | On/off debounce of `match` and `detect`, each on its own, milliseconds, 0 to 1000 (PLAN 2.5b); 0 follows the part at the step boundary |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `match` | DI | yes | The nearest part in range has the taught color |
| `detect` | DI | no | A part is in range, any color |

- The beam stops at the nearest part or belt, as a distance sensor's does, so a sensor looking down
  at a belt sees only the part on it. A plain part (no `color`) never matches.
- No debounce: both outputs change at the step boundary. Place it over a belt where a part is
  seen for at least 200 ms if a PLC polls it every 100 ms.

Faults: `stuck_on`, `stuck_off`, `noisy` (stuck faults act on both outputs unless `port` names
one).

### `code_reader`

A fixed code reader looking at the parts going by, as a barcode or 2D code reader on a line
(PLAN 5.10). Origin: the reader's window. It looks along its beam for the nearest part or belt,
as a `color_sensor` does. With a part there whose spec gives a `code`, `read` is true and `code`
reads that code; `code` holds the last code read until the next, so a PLC can take it after the
part has gone. With a part there that carries no code, `read` is false and `no_read` is true: a
no-read, as for a damaged or missing label. With no part, both are false. It reads a code whole
the tick the part enters: no reading time, no partial reads, no read rate.

| Parameter | Default | Meaning |
|---|---|---|
| `axis` | `-y` | Beam direction: `-y` straight down, or `+z` across the flow (turned with the reader) |
| `beam_length` | 0.5 | Reading range, meters |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `read` | DI | yes | Good read: a coded part in the field, its code read |
| `code` | AI | no | The last code read, 0 to 32767 |
| `no_read` | DI | no | No read: a part in the field whose code was not read |

Faults: `no_read`, `stuck_on`, `stuck_off`.
Under `no_read` it reads nothing: every part in its field is a no-read and `code` keeps its value.
Stuck faults act on `read` and `no_read`.

### `scale`

A load-cell platform under a conveyor section (PLAN 5.10): the body of a checkweigher (the
library composite `checkweigher` puts one under a short belt). Origin: the centre of the
platform's top, at the belt top it weighs. Each step it weighs the parts whose centre lies over
its platform (`length` along local x by `width` along local z, about its origin) and whose
bottom rests on its top, within 0.01 m: their `mass_kg` from the emitter's part spec. `weight`
reads `tare_kg` plus that mass through a first-order filter of `lag_s`, and starts at the tare.
A part straddling the platform's edge counts while its centre is over it.

| Parameter | Default | Meaning |
|---|---|---|
| `length` | 0.6 | Platform length along local x, m |
| `width` | 0.5 | Platform width along local z, m |
| `capacity_kg` | 10 | Full scale, kg: the range of `weight` |
| `tare_kg` | 0 | Empty weight on the load cells, kg |
| `lag_s` | 0 | First-order settling time constant, s |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `weight` | AI | yes | Weight on the platform (WT), kg, 0 to `capacity_kg` |

Faults: `drift`, `noisy`.
They act on `weight`.

## Parts

### `box_emitter`

Spawns boxes. Origin: the spawn point, the centre of each new part.

| Parameter | Default | Meaning |
|---|---|---|
| `interval_s` | required | Time between spawns, seconds |
| `jitter_s` | 0.0 | Uniform ± jitter on each interval |
| `parts` | required | Part types: `{name, size, weight, color, mass_kg, code}`; `weight` is the relative chance; `color` (optional) is `red`, `green`, `blue`, `yellow`, `white`, or `black`, for a `color_sensor` to see; `mass_kg` (default 1) is what a `scale` weighs; `code` (optional, 0 to 32767) is what a `code_reader` reads (PLAN 5.10) |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `enable` | DO | no | Emitter enable; unbound means always enabled |

Drawn (PLAN 4.15c): a sheet-steel hopper with a flared mouth just above the tallest part, on legs
standing outside the belt's rails; no status colour. A due part waits until its spawn volume is
clear, and the next interval starts from that spawn. The scene holds at most 200 parts; a spawn
over the cap is skipped and counted. A part without a `color` is plain cardboard; the viewer draws
a colored part in its color. Every part is drawn as a carton (PLAN 4.15b): a tape strip along its top and down both ends, and a paper label on one side
that shows the part's `code` in seven-segment figures when it has one; all in the part's one
mesh, so the tape and label cost no draw call.

Faults: `jammed`, `slow` (jammed: nothing is spawned; slow stretches each interval by 1 / `factor`).

### `part_remover`

Deletes parts that enter its volume and counts them by part name. Origin: the volume's centre.
Drawn (PLAN 4.15c): a discharge chute sloping down away from the belt that feeds it, on legs; no
status colour.

| Parameter | Default | Meaning |
|---|---|---|
| `size` | required | Volume size x, y, z, meters |

It has no ports.

Faults: none.

## Operator devices

Two library composites (PLAN 5.10, `scenes/_library/`, see [the scene format](scene-format.md),
composites) are built from these: `stack_light`, three `pilot_light`s on a pole, and
`estop_station`, a red maintained `pushbutton` on an enclosure with `pressed` and `healthy`
(normally closed) inputs. **The e-stop station is a plain input, not safety-rated:** it models no
safety relay, no safety-rated input, no dual channel, no monitoring and no reset, and nothing
about it is a safety function.

### `pushbutton`

Origin: the button face. A viewer click presses it. Pressed, the cap shows its color exactly
as a status and moves in 7.5 mm; released, it is shaded like the panel (Conventions, "Status
colors").

| Parameter | Default | Meaning |
|---|---|---|
| `mode` | `momentary` | `momentary` (a 300 ms pulse) or `maintained` (toggles) |
| `color` | `green` | Button color |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `pressed` | DI | yes | Pushbutton pressed |

Faults: `stuck_on`, `stuck_off`.

### `pilot_light`

Origin: the lens centre. Lit while `on` is true; viewer only. Lit, the lens is its color's exact
hex; unlit, it is the dark tint in Conventions, "Status colors".

| Parameter | Default | Meaning |
|---|---|---|
| `color` | `green` | Lens color |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `on` | DO | yes | Light on command |

Faults: `stuck_off` (a burned-out bulb: the light stays dark whatever `on` says).

### `counter_display`

Origin: the centre of the display face, which looks along local +z. Shows the `value` AO on
seven-segment digits, rounded to `decimals` places and right aligned; a minus sign takes a digit.
A value too large for the digits (or not a number) shows a dash in every digit. Viewer only.

| Parameter | Default | Meaning |
|---|---|---|
| `digits` | 4 | Digits shown, 1 to 6 |
| `decimals` | 0 | Digits after the decimal point, fewer than `digits` |
| `range` | 0 to the largest number shown | `[lo, hi]`: scales `value` in the int16_scaled encoding (raw 0 and 32767); the display does not clamp to it |
| `color` | `red` | Segment color: `red`, `green` or `amber` |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `value` | AO | yes | Value to display (units `count`, range from `range`) |

Faults: `stuck_off` (a dead display: blank whatever the value).

### `selector_switch`

Origin: the switch face. A viewer click turns it to the next position.

| Parameter | Default | Meaning |
|---|---|---|
| `positions` | 2 | 2 or 3 positions (3 adds `center`) |
| `initial` | `a` | Starting position: `a`, `center`, or `b` |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `pos_a` | DI | yes | In position A |
| `pos_b` | DI | no | In position B |

Faults: `stuck_on`, `stuck_off`.

## Process

Process components (PLAN 3.2) live in the flow network, not on the conveyors: an incompressible
liquid network solved once per tick (`core/flownet.py`, ADR-0005, with the design and sources in
[the flow network design](research/flownet-design.md)). **Nodes** are tanks, supplies and open
drains, whose head is known while the network is solved, and junctions, whose head is solved.
**Links** (pipes, valves, pumps) join two nodes, named by `from` and `to`: a node's id, a tank's
nozzle (`TK_01.bottom`), or another link's id, which joins the two links through a junction at
the second one's position (both must name each other). The solve runs right after the conveyors
move, with the valve openings and pump speeds of the end of the last tick, so the PLC sees the
process one tick behind its commands, as it sees a pusher. The liquid is water at 20 °C with
constant properties; each tank is well mixed (one temperature, one set of ingredient fractions).
Levels are in m, flows in m³/h, pressures in bar (gauge), temperatures in °C.

### `tank`

Origin: the centre of the tank bottom, which stands at the origin's height. An open tank of
constant cross-section. Links connect to its nozzles: `bottom` (height 0), `top` (the tank's
height), and any named in `nozzles`. A nozzle at or above the surface passes no outflow, and
liquid entering through it falls freely (its head is the nozzle's, whatever the level). At its
height the tank overflows: the level holds and the excess is counted. It starts full of water to
`initial_level`. Level switches turn on at
their level and off 0.02 m back, so a level hovering at a switch point does not chatter. Tag the
switches and the level by ISA-5.1 function, as the shipped scenes do: `TK_02_LSH_DI`,
`TK_02_LSL_DI`, `TK_01_LT_AI`.

| Parameter | Default | Meaning |
|---|---|---|
| `shape` | `vertical_cylinder` | `vertical_cylinder` (with `diameter`) or `box` (with `length` and `width`) |
| `diameter` | 1.0 | Cylinder diameter, m |
| `length` | none | Box length along local x, m (box only) |
| `width` | none | Box width along local z, m (box only) |
| `height` | 2.0 | Height, m; the tank overflows at this level |
| `initial_level` | 0.5 | Level at start, m |
| `initial_temperature_c` | 20 | Liquid temperature at start, °C |
| `nozzles` | none | More nozzles, `name: height above the bottom` (m), or `name: {height, bearing_deg}` to fix one on the wall (PLAN 4.1g2); `bottom` and `top` always exist, and `bottom` may be listed to fix its bearing |
| `hi_level` | 90 % of `height` | Level where `hi_sw` turns on, m |
| `lo_level` | 10 % of `height` | Level where `lo_sw` turns on, m |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `level` | AI | no | Level, m, 0 to `height` |
| `hi_sw` | DI | no | High level switch (LSH): on at `hi_level` |
| `lo_sw` | DI | no | Low level switch (LSL): on at `lo_level` |
| `temp` | AI | no | Liquid temperature, °C, 0 to 100 |

Faults: `stuck_on`, `stuck_off`, `drift`, `noisy`, `misaligned`. Stuck faults hold the
switches; `drift` and `noisy` act on the analog inputs; `misaligned` makes the level read
`offset_m` high, switches included.

A nozzle with a bearing: `bottom: {height: 0, bearing_deg: 90}` puts the bottom nozzle on the wall
at 90 degrees about +y in the tank's frame from local +x, the same sense as `rotation_deg` (here
local -z); a cylinder's at its radius, a box's where that bearing's ray meets the wall. `top`
takes no bearing (load error), and a listed `bottom` must stay at height 0. A nozzle without a
bearing is drawn facing the link that joins it, as before, so a pipe's default length, which is
its drawn length, changes only when a bearing is given.

**Pipe ports** (PLAN 4.1g2, `pipe`): one per nozzle, named as the nozzle (role both): `top` at
the centre of the top; a nozzle with a bearing on the wall, facing out; any other a ring round
the axis at its height (`heading_deg` null, `radius` the wall's), since it faces its link.

### `supply`

Origin: the connection point. A source of liquid at a fixed gauge pressure, never exhausted: a
node of known head (its height plus `pressure_bar` of head, 10.2 m of water per bar). It delivers
whatever the network draws, at `temperature_c`, as `ingredient` for mixing. It has no ports; a
valve between it and the plant is the control element. Its state reports the flow it delivers.

| Parameter | Default | Meaning |
|---|---|---|
| `pressure_bar` | 2.0 | Gauge pressure at the origin, bar |
| `temperature_c` | 15 | Temperature of what it delivers, °C |
| `ingredient` | `water` | What it delivers (lowercase name), for mixing |

No ports.

Faults: none.

**Pipe ports** (PLAN 4.1g2, `pipe`): `outlet` at the origin (role out). Published in `/api/scene` for a later editor
(PLAN 4.1g3, parked) and for layout from drawings; a link's `from` and `to` join them.

### `drain`

Origin: the connection point. Where liquid leaves the plant. With no `demand_m3h` and no
`schedule` it is an **open drain**: a node at atmospheric head at its height that takes whatever
arrives. With a demand it is a **consumer** that draws its demand pressure-dependently: all of it
while its pressure head is at or above `required_head_m`, none at or below `minimum_head_m`, and
the square root of the fraction between (EPANET's Wagner model). A consumer fed from a tank that
runs dry slows to nothing. `schedule` steps the demand, the load change a level loop exercise
needs; the demand set in a tick is drawn from the next. Its state reports the flow it takes and a
consumer's current demand.

| Parameter | Default | Meaning |
|---|---|---|
| `demand_m3h` | none | A consumer's demand, m³/h; unset with no schedule: an open drain |
| `schedule` | none | Demand steps `[[time s, m³/h], ...]`, times rising; each applies from its time, and before the first, `demand_m3h` (or 0) |
| `repeat` | false | Start the schedule over at its last step's time (give that step the first step's value) |
| `required_head_m` | 2.0 | Pressure head at which the full demand flows, m |
| `minimum_head_m` | 0 | Pressure head at or below which none flows, m |

No ports.

Faults: none.

**Pipe ports** (PLAN 4.1g2, `pipe`): `inlet` at the origin (role in). Published in `/api/scene` for a later editor
(PLAN 4.1g3, parked) and for layout from drawings; a link's `from` and `to` join them.

### `junction`

Origin: the junction point. Where links meet, a tee or a header: a node whose head is solved each
tick from flow continuity. It holds no liquid, and at least one link must connect to it (the
scene fails to load otherwise). Its gauge pressure in bar is its head above its height; read it
with a `transmitter` (`measures: J_01.pressure`); above an open drain it still connects to, it
sits at the drain's head and reads below zero. Cut off from every node of known head (every valve
to it shut), it carries no flow and reports no pressure. Two links in line need no junction:
`to: FV_01` on the first and `from: P_01` on the second join them through an implicit one.

No parameters beyond the common fields.

No ports.

Faults: none.

**Pipe ports** (PLAN 4.1g2, `pipe`): `node` at the origin (role both). Published in `/api/scene` for a later editor
(PLAN 4.1g3, parked) and for layout from drawings; a link's `from` and `to` join them.

### `pipe`

Origin: anywhere along it; an implicit junction made with another link downstream of it sits
there. A run of pipe from `from` to `to`: its head loss is `r·q·|q|`, with `r` from Darcy-Weisbach
at a fixed friction factor plus minor losses, `(f·L/D + ΣK) / (2·g·A²)`. Without a `length` it is
as long as it is drawn: from its `from` end through each `path` point to its `to` end, where a
tank nozzle's end is on the tank wall facing the pipe, or at the nozzle's `bearing_deg` when it
has one (a `top` nozzle: the top's centre), and any other end is that component's origin. A `transmitter` reads its flow (`measures: PIPE_01.flow`).

Link ends are checked when the scene loads: each names a component of the flow network (a tank's
nozzle as `TK_01.bottom`, a supply, a drain, a junction, or another link that names this one
back). An open drain never gives liquid back: a link that would draw from it closes. `openfactory
lint` adds three flow network checks: E102, a tank nozzle declared in `nozzles` that no link
uses; E103, a part of the network with no tank, supply or open drain; W211, a tank whose level
time constant through its direct connections is under 10 ticks.

| Parameter | Default | Meaning |
|---|---|---|
| `from` | required | Upstream end: `TANK.nozzle`, a supply, drain, junction, or another link |
| `to` | required | Downstream end, as `from` |
| `diameter` | 0.05 | Inside diameter, m |
| `length` | the drawn length | Length, m |
| `path` | none | Points it runs through, `[[x, y, z], ...]`, scene coordinates |
| `friction` | 0.02 | Darcy friction factor |
| `minor_loss` | 1.5 | Sum of minor-loss coefficients K (entry, bends, exit) |
| `check_valve` | false | Passes flow only from `from` to `to` |

No ports.

Faults: none.

**Pipe ports** (PLAN 4.1g2, `pipe`): `inlet` (role in) and `outlet` (role out), both at the origin, where an implicit junction with it sits; `width` is its `diameter`. Published in `/api/scene` for a later editor
(PLAN 4.1g3, parked) and for layout from drawings; a link's `from` and `to` join them.

### `valve_onoff`

Origin: the valve body; it is drawn joined to its ends. An on/off valve between `from` and `to`:
held `open` opens it fully, released it closes fully, taking `travel_s` for a full stroke and
reversing at once on a change mid-travel, like the pusher. Its flow follows its flow coefficient
and opening, `Q[m³/h] = Kv·x·√(Δp[bar])` at opening `x` (linear while it travels; nothing shut).
Give `cv` (US gpm at a 1 psi drop, North American datasheets) or `kv` (m³/h at 1 bar); Kv =
0.865 Cv. It starts closed. `opened` and `closed` are limit switches (ZSO, ZSC), both false
mid-travel.

| Parameter | Default | Meaning |
|---|---|---|
| `from` | required | Upstream end, as on `pipe` |
| `to` | required | Downstream end, as on `pipe` |
| `cv` | 10 (with no `kv`) | Flow coefficient, US gpm at a 1 psi drop |
| `kv` | none | Flow coefficient, m³/h at a 1 bar drop, instead of `cv` |
| `travel_s` | 2.0 | Full open or close time, s |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `open` | DO | yes | Open command (held) |
| `opened` | DI | no | Open limit switch |
| `closed` | DI | no | Closed limit switch |

Faults: `jammed`, `slow`, `stuck_on`, `stuck_off`. A jammed valve stops where it is with its
limits honest; `slow` travels at `factor` of its speed; stuck faults hold a limit switch.

**Pipe ports** (PLAN 4.1g2, `pipe`): `inlet` and `outlet` at the origin, as `pipe`. Published in `/api/scene` for a later editor
(PLAN 4.1g3, parked) and for layout from drawings; a link's `from` and `to` join them.

### `valve_control`

Origin: the valve body; it is drawn joined to its ends. A throttling valve between `from` and
`to`, positioned by the PLC through `position` (AO, 0 to 100 %). The stem follows with a
first-order lag (`lag_s`) and at most 100 % per `stroke_s`, the actuator's rate limit, and
`position_fb` (AI) reports where it is, so a program can alarm on deviation. Its flow is
`Q[m³/h] = Kv·f(x)·√(Δp[bar])` at stem position `x`, with the inherent `characteristic`: `linear`
(`f = x`) or `equal_percentage` (`f = R^(x−1)`, R the `rangeability`, and 0 shut: it closes
tight). `cv` or `kv` as on `valve_onoff`. The stem starts at its command. With `position` unbound
it is a **hand valve** held at `opening`.

**`fail` acts only under `float32`.** `fail` is where the stem goes while the command reads below
0 %: `closed`, `open`, or `last` (it holds where it is). Only a `float32` AO can carry a value
below 0 %. Under `int16_scaled` the raw count clamps at 0 (ADR-0003), so the command never reads
below 0 % and `fail` never acts: a PLC on `int16_scaled` cannot command the fail position, and an
exercise that needs it must use `float32`.

| Parameter | Default | Meaning |
|---|---|---|
| `from` | required | Upstream end, as on `pipe` |
| `to` | required | Downstream end, as on `pipe` |
| `cv` | 10 (with no `kv`) | Flow coefficient, US gpm at a 1 psi drop |
| `kv` | none | Flow coefficient, m³/h at a 1 bar drop, instead of `cv` |
| `characteristic` | `equal_percentage` | `equal_percentage` or `linear` |
| `rangeability` | 50 | Equal percentage: full capacity over the capacity just open |
| `stroke_s` | 10 | Full stroke at the rate limit, s |
| `lag_s` | 0.5 | First-order lag of the actuator, s (0: rate limit only) |
| `fail` | `closed` | Where it goes while the command reads below 0 % (`float32` only): `closed`, `open`, `last` |
| `opening` | 100 | Opening held while `position` is unbound (a hand valve), % |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `position` | AO | no | Position command, 0 to 100 % |
| `position_fb` | AI | no | Stem position feedback (ZT), 0 to 100 % |

Faults: `jammed`, `slow`, `drift`, `noisy`.
A jammed stem sticks; `slow` scales the rate limit; `drift` and `noisy` act on the feedback.

**Pipe ports** (PLAN 4.1g2, `pipe`): `inlet` and `outlet` at the origin, as `pipe`. Published in `/api/scene` for a later editor
(PLAN 4.1g3, parked) and for layout from drawings; a link's `from` and `to` join them.

### `pump`

Origin: the pump centre; it is drawn joined to its ends. A centrifugal pump from its suction
(`from`) to its discharge (`to`). Its head at flow `q` and relative speed `ω` is
`ω²·h0 − c·ω^(2−n)·qⁿ` (EPANET 2.2's pump curve), fitted to `curve`'s three points or, from the
design point alone, EPANET's single-point curve: shutoff head 133 % of `design_head_m`, zero head
at twice `design_flow_m3h`. It delivers where its curve meets the system: the static lift plus
the losses of the pipes and valves in line. It never runs backwards, and a pump that cannot lift
against its discharge delivers nothing. While `run` is on its speed ramps to `speed` (unbound:
100 %) over `ramp_s` from stopped to full, and back down when it is off. `running` follows `run`
in the same tick (the contactor's auxiliary contact). A pump drawing from a tank that runs dry
delivers nothing until it refills (`dry` in its state). `openfactory lint` warns (W210) when the
design head is below the static lift between the tanks or supplies its ends reach.

| Parameter | Default | Meaning |
|---|---|---|
| `from` | required | Suction end, as on `pipe` |
| `to` | required | Discharge end, as on `pipe` |
| `design_flow_m3h` | 6 | Design point flow, m³/h |
| `design_head_m` | 8 | Design point head, m |
| `curve` | none | Three points `[[m³/h, m], ...]`, the first at zero flow, instead of the single-point curve |
| `ramp_s` | 1.0 | Time from stopped to full speed, s |
| `efficiency` | 0.6 | Pump efficiency, for shaft power (a `vfd_motor`'s overload) |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `run` | DO | yes, unless a `vfd_motor` drives it | Run command |
| `speed` | AO | no | Speed command, 0 to 100 % |
| `running` | DI | no | Running feedback (auxiliary contact) |
| `flow` | AI | no | Flow delivered, m³/h, 0 to the curve's zero-head flow |

Faults: `jammed`, `slow`, `stuck_on`, `stuck_off`, `drift`, `noisy`.
A jammed pump is seized (no flow, `running` honest); `slow` is a worn impeller (head times
`factor`); stuck faults hold `running`; `drift` and `noisy` act on `flow`.

**Pipe ports** (PLAN 4.1g2, `pipe`): `suction` (role in) and `discharge` (role out), both at the origin. Published in `/api/scene` for a later editor
(PLAN 4.1g3, parked) and for layout from drawings; a link's `from` and `to` join them.

### `check_valve`

Origin: the valve body; it is drawn joined to its ends, an arrow on top the way it passes. A
swing or lift check valve between `from` and `to` (PLAN 5.9): it passes flow only from `from` to
`to`. It stays shut until the drop across it passes `cracking_bar`; above that
`Q[m³/h] = Kv·√(Δp[bar] − cracking)`. A drop the other way holds it shut. It opens and shuts
inside the network's solve, as a pump stops passing flow when its heads would drive it backward,
so it does not chatter from tick to tick and a tenth of the tick gives the same flow. `cv` or
`kv` as on `valve_onoff`. A `transmitter` reads its `flow` and the stream's `temperature`.

| Parameter | Default | Meaning |
|---|---|---|
| `from` | required | Upstream end, as on `pipe` |
| `to` | required | Downstream end, as on `pipe` |
| `cv` | 10 (with no `kv`) | Flow coefficient, US gpm at a 1 psi drop |
| `kv` | none | Flow coefficient, m³/h at a 1 bar drop, instead of `cv` |
| `cracking_bar` | 0.02 | Drop across it at which it starts to open, bar |

No ports.

Faults: `passing`.
A passing check valve has its disc held off the seat: it passes backward through `factor` of its
Kv (default 0.2) and no longer cracks forward. A program finds it by a flow it should not see, or
a tank that drains back.

**Pipe ports** (PLAN 5.9, `pipe`): `inlet` and `outlet` at the origin, as `pipe`. A link's `from`
and `to` join them.

### `relief_valve`

Origin: the valve body; it is drawn joined to its ends, its spring bonnet standing on it. A
spring-loaded relief valve as a process element (PLAN 5.9): it opens at a set pressure. It stays
shut while the drop across it, from `from` to `to`, is below `set_bar`; above that
`Q[m³/h] = Kv·√(Δp[bar] − set)`, with `cv` or `kv` its coefficient at full lift; it passes nothing
backward. It lifts and reseats inside the network's solve, not from the last tick's pressure, so
it does not chatter from tick to tick. `lifted` reads true while it passes flow above its set.
A `transmitter` reads its `flow`. `openfactory lint` warns (W223) when its set is at or above
the most its part of the network could put across it.

**It is not a sizing tool and models no safety function.** It is a process element with one
simple characteristic: no blowdown, no simmer, no back pressure, no relieving capacity rated to
any code. A program taught on it learns how a process behaves when such a valve passes; nothing
here stands in for a real one's selection, sizing or certification.

| Parameter | Default | Meaning |
|---|---|---|
| `from` | required | Upstream end, as on `pipe` |
| `to` | required | Downstream end, as on `pipe` |
| `set_bar` | required | Drop across it at which it lifts, bar |
| `cv` | 10 (with no `kv`) | Flow coefficient at full lift, US gpm at a 1 psi drop |
| `kv` | none | Flow coefficient at full lift, m³/h at a 1 bar drop, instead of `cv` |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `lifted` | DI | no | Lifted switch (ZSO): true while it passes flow above its set |

Faults: `weeping`, `stuck_on`, `stuck_off`.
A weeping relief valve's seat leaks: below its set it passes forward through `factor` of its Kv
(default 0.02) and `lifted` stays false; above its set it passes that leak's flow at the set plus
its lift. A program finds it by a flow or a level that moves while the valve should be shut.
Stuck faults hold `lifted`.

**Pipe ports** (PLAN 5.9, `pipe`): `inlet` and `outlet` at the origin, as `pipe`. A link's `from`
and `to` join them.

### `filter`

Origin: the filter body; it is drawn joined to its ends. A strainer or cartridge filter in a line
(PLAN 5.9): a resistance `r·q·|q|` with `r` from `clean_drop_kpa` at `design_flow_m3h` (a clean
element drops that at that flow, and the square of the flow's ratio at any other). It passes flow
either way. `dp_hi` is a differential pressure switch (PDSH), true while the size of the drop
across it is at or above `dp_switch_kpa`: `dp_hi` reads the size of the drop, whichever way the
flow goes; `dp_kpa` and the transmitter's `differential_pressure` are signed, positive from `from`
to `to`. A `transmitter` reads the drop as `F_01.differential_pressure` (bar),
and its `flow` and `temperature`. `openfactory lint` warns (W222) when the switch is at or below
the clean drop at design flow.

| Parameter | Default | Meaning |
|---|---|---|
| `from` | required | Upstream end, as on `pipe` |
| `to` | required | Downstream end, as on `pipe` |
| `design_flow_m3h` | 6 | Design flow, m³/h |
| `clean_drop_kpa` | 20 | Drop across the clean element at the design flow, kPa |
| `dp_switch_kpa` | 100 | Differential pressure at which `dp_hi` reads true, kPa |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `dp_hi` | DI | no | Differential pressure high switch (PDSH) |

Faults: `blinding`, `stuck_on`, `stuck_off`.
A blinding element's resistance grows by `per_m3` (default 0.5) of its clean resistance for every
m³ through it since the fault, so the drop rises with throughput, not with time, and a tenth of
the tick blinds it the same. Clearing the fault fits a clean element. Stuck faults hold `dp_hi`.

**Pipe ports** (PLAN 5.9, `pipe`): `inlet` and `outlet` at the origin, as `pipe`. A link's `from`
and `to` join them.

### `heater`

Origin: the element's centre, inside its tank. An immersion heater in one `tank`. While `on` it
delivers `power` (unbound: 100 %) of `rated_kw` into the liquid, if the level covers the element
(`min_level`); uncovered, it adds no heat. The tank loses `ua_w_per_k` × (its temperature −
the scene's `ambient_c`) to ambient on the same heater's account. The tank is well mixed, so its temperature
rises at `(P − UA·(T − Ta)) / (ρ·cp·V)`, and inflows mix in at their own temperatures. `temp`
reads the tank's temperature. The power set in a tick heats from the next, like any actuator.

| Parameter | Default | Meaning |
|---|---|---|
| `tank` | required | The tank it heats |
| `rated_kw` | 6.0 | Power at 100 %, kW |
| `min_level` | 0.3 | Level below which the element is uncovered and adds no heat, m |
| `ua_w_per_k` | 15 | The tank's heat loss to ambient, W/K |
| `ambient_c` | unset | Deprecated (ADR-0007 decision 18): the scene's `ambient_c` is the one ambient. Set, it must equal the scene's |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `on` | DO | yes | Heater on command |
| `power` | AO | no | Power command, 0 to 100 % |
| `temp` | AI | no | Tank temperature (TT), °C, 0 to 100 |

Faults: `stuck_off`, `drift`, `noisy`.
An open element (`stuck_off`) adds no heat whatever the command; `drift` and `noisy` act on
`temp`.

### `agitator`

Origin: the impeller's centre, inside its tank; the viewer draws its shaft up to the tank's top
and the motor standing there. A top-entry agitator in one `tank` (PLAN 5.9), a fitting like a
heater. While `run` is on it turns at `speed_rpm` and `running` follows. With the level at or
above `min_level` its impeller is covered and draws the turbulent-flow power `P = Np·ρ·N³·D⁵`
(`power_number` Np, `N` in rev/s, `impeller_diameter` D, the liquid's density ρ; Rushton, Costich
and Everett, "Power characteristics of mixing impellers", *Chemical Engineering Progress* 46,
1950), which `power` reads as the motor's. Uncovered it draws nothing. The work goes into the
liquid as heat, the tank's energy account. The tanks are well mixed already: the agitator does not
change how a tank mixes, and models no blend time, vortex or viscosity.

| Parameter | Default | Meaning |
|---|---|---|
| `tank` | required | The tank it stirs |
| `impeller_diameter` | 0.3 | Impeller diameter, m |
| `speed_rpm` | 120 | Shaft speed, rev/min |
| `power_number` | 5.0 | Impeller power number Np (about 5 for a six-blade disc turbine in a baffled tank, 0.35 for a marine propeller) |
| `min_level` | 0.4 | Level below which the impeller is uncovered and draws nothing, m |
| `rated_kw` | 0.75 | Motor rating, kW: the range of `power` |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `run` | DO | yes | Run command |
| `running` | DI | no | Running feedback |
| `power` | AI | no | Motor power (JI), kW, 0 to `rated_kw` |

Faults: `trip`, `uncoupled`, `stuck_on`, `stuck_off`, `drift`, `noisy`.
A tripped motor stops and `running` goes false while `run` is on; an uncoupled one (its coupling
failed) runs with `running` true and draws nothing. Stuck faults hold `running`; `drift` and
`noisy` act on `power`.

### `heat_exchanger`

Origin: the centre of the frame's foot. A heat exchanger between two streams (PLAN 5.8a,
ADR-0007 decision 8): liquid to liquid (a plate exchanger), or, with a side in the
air network (PLAN 5.8b), liquid to air (a coil in a duct) or air to air (a recuperator).
A side is in the air network when an end names an air item; its `C` is `ṁ·(cp_a + w·cp_v)` and
it drops `design_drop_pa` (default 150) at `design_flow_m3h` of standard air. It has two sides, `hot` and `cold`, each a link of the flow network
with its own `from` and `to`: a tank's nozzle, a supply, drain or junction, or another link that
names the side back (a pipe whose `to` is `HX_01.hot`, with `hot: {from: PIPE_01, ...}`). No
liquid passes between the sides. Heat passes by the effectiveness-NTU method with a fixed overall
conductance: `Q = ε·C_min·(T_hot,in − T_cold,in)`, `C = ρ·cp·q` of each side, `ε` from
`NTU = UA / C_min`, the capacity ratio and the `arrangement` (Shah and Sekulić, *Fundamentals of
Heat Exchanger Design*, Wiley, 2003). Heat goes from whichever side is hotter; a side flowing
backwards meets the other the other way round, so `counterflow` then acts as `parallel`. Each
outlet temperature is solved with every other temperature of the network each tick
(ADR-0007 decision 1), so a recirculating loop through it with no tank in it is exact. A side
with no flow passes no heat and keeps the temperature it last had. Each side drops its
`design_drop_kpa` at its `design_flow_m3h`, quadratic in flow. It holds no liquid and no heat.

No ports: a `transmitter` reads a side's outlet temperature or flow
(`measures: HX_01.cold.temperature`, `HX_01.hot.flow`). Its state gives each side's flow and
outlet temperature and the heat it passes, kW.

| Parameter | Default | Meaning |
|---|---|---|
| `ua_w_per_k` | 5000 | Overall conductance UA when clean, W/K |
| `arrangement` | `counterflow` | `counterflow` or `parallel`, each stream from its `from` |
| `hot` | required | The hot side: `from`, `to`, `design_flow_m3h` (3), `design_drop_kpa` (30, a liquid side) or `design_drop_pa` (150, an air side) |
| `cold` | required | The cold side, as `hot` |
| `width` | 0.4 | Frame width across the plates (local x), m |
| `height` | 1.0 | Frame height, m |
| `depth` | 0.6 | Plate pack and frame length (local z), m |

The four connections are on the fixed cover (local −z): hot in high and hot out low on the left,
cold in low and cold out high on the right, so the streams pass in counterflow as drawn.

Faults: `fouled`.
`fouled` (`factor`, default 0.5) passes heat at that fraction of the clean UA.

### `transmitter`

Origin: where it is drawn. A generic 4-20 mA-style transmitter of one process value: `measures`
names a tank's `level` (m), `temperature` (°C) or `fraction.<ingredient>` (%), a link's `flow`
(m³/h, positive from its `from` to its `to`: a pipe, valve or pump), a junction's or consumer
drain's `pressure` (bar, gauge; an open drain is always at 0), or a heat exchanger side's outlet
`temperature` or `flow` (`HX_01.cold.temperature`). PLAN 5.9: a liquid link's `temperature`
(the stream's: its inlet's the way it flows, with no flow its `from` end's), a tank's `pressure`
(gauge at its bottom, bar, from its level) and a filter's `differential_pressure` (the drop across
it, bar). On the air network (PLAN 5.8b): a duct's,
damper's, fan's or air junction's `temperature`, `pressure` (Pa, gauge; a link's at its `to`
end), `flow` (m³/h at actual conditions) or `humidity` (%RH), and an air side's temperature, flow
or humidity. `pv` reads it over `range` in
`units` (default by quantity), so under `int16_scaled` raw 0 to 32767 spans the range as 4 to
20 mA does. `lag_s` filters it; `noise` adds Gaussian noise of that fraction of the span, drawn
from the transmitter's own seeded generator, so a run replays. Tag it by ISA-5.1 function, as the
shipped scenes do: `TK_01_LT_AI` (level), `TK_01_TT_AI`, `PIPE_01_FT_AI`, `J_01_PT_AI`.

| Parameter | Default | Meaning |
|---|---|---|
| `measures` | required | `TANK.level`, `TANK.temperature`, `TANK.fraction.<ingredient>`, `LINK.flow`, `JUNCTION.pressure`, `HX.side.temperature`, an air point's `temperature`, `pressure`, `flow` or `humidity` (a burner's and a dryer's too; a dryer's temperature is its zone's), or the `moisture` of a bin, a carrier or a dryer's product (PLAN 5.8c); a liquid link's `temperature`, a tank's `pressure` and a filter's `differential_pressure` (PLAN 5.9) |
| `range` | required | `[lo, hi]`: the span of `pv` (4 to 20 mA) |
| `units` | m, °C, %, m³/h, bar (Pa on air), %RH | Engineering units of `pv` |
| `lag_s` | 0 | First-order filter time constant, s |
| `noise` | 0 | Standard deviation of noise, fraction of the span |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `pv` | AI | yes | Process value over `range`, in `units` |

Faults: `drift`, `noisy`, `stuck_on`, `stuck_off`, `signal_fail`.
`stuck_on` and `stuck_off` hold `pv` at the top or bottom of its range. `signal_fail` is a failed
loop: `pv` reads the NAMUR NE 43 failure level, 3.6 mA (a 40th of the span below the range) or,
with `high=1`, 21 mA (1/16 above it). Under `float32` the PLC sees those values; under
`int16_scaled` the raw count clamps at 0 or 32767, so it sees the bottom or the top of the range.

### `vfd_motor`

Origin: the drive cabinet. A variable-frequency drive and its motor turning one pump or one belt
or roller conveyor (`drives`) in place of that component's `run` and `speed` ports, which must be
left unbound: the PLC commands the drive. While `run` is on and the drive is healthy, its output
ramps to `speed` at 100 % per `accel_s` (and back to 0 when off); `speed_fb` reports the output,
`running` that the drive runs. The driven component runs while the drive does, at the drive's
output as its speed command, from its next step.

Overload: the motor's load (a pump's shaft power, `ρ·g·q·H / efficiency`; a conveyor's is not
modelled) above `rated_kw` for `trip_s` trips the drive: `fault` latches, the output drops to 0
at once (the motor coasts) and `running` goes false. A rising edge on `reset` clears the fault;
with `reset` unbound, turning `run` off clears it. The drive runs again on the next `run`.

| Parameter | Default | Meaning |
|---|---|---|
| `drives` | required | The pump, `belt_conveyor` or `roller_conveyor` it drives (one drive each) |
| `rated_kw` | 2.2 | Motor rating, kW |
| `trip_s` | 5.0 | Time above rated power before it trips, s |
| `accel_s` | 3.0 | Ramp from 0 to 100 % speed, s |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `run` | DO | yes | Run command |
| `speed` | AO | yes | Speed command, 0 to 100 % |
| `reset` | DO | no | Fault reset (rising edge) |
| `running` | DI | no | Drive running |
| `speed_fb` | AI | no | Output speed, 0 to 100 % |
| `fault` | DI | no | Drive fault (overload trip), latched |

Faults: `jammed`, `drift`.
A jammed motor stalls and draws twice its rating, so the drive trips after `trip_s`; `drift`
acts on `speed_fb`.

## Air

The air network (PLAN 5.8b, ADR-0007 decisions 2 to 7) is a second instance of the flow
network's solver, beside the liquid one: heads are pressures, Pa gauge, and flows are kilograms
of dry air per second. Air is an ideal gas at the standard atmosphere, its density taken from
each link's upstream temperature and humidity at the start of the tick (air at 200 °C is about
0.6 times as dense as at 20 °C). Nothing holds air from one tick to the next: dry air and its
water balance at every junction every tick. Moisture is a humidity ratio (kg water per kg dry
air), mixed by dry-air mass and never condensed: a stream cooled below its dew point keeps its
water and fails the `never_saturated` check. Temperatures are solved with the liquid network's
in one energy solve, coupled through any heat exchanger with a side in each (a coil in a duct).
**Nodes** are `air_inlet` and `air_outlet`, open to the atmosphere at 0 Pa, and `air_junction`,
whose pressure is solved. **Links** are `duct`, `fan`, `damper` and an exchanger's air side,
named by `from` and `to` as liquid links are; an air link joins only air items (anything else
does not load). Ports carry flow in m³/h at actual conditions, pressure in Pa, temperature in °C
and humidity in %RH. A fan's and an air side's design point is at standard air, 1.2 kg/m³.

### `air_inlet`

Origin: the opening. Outside air into the air network at 0 Pa gauge, at `temperature_c` and
`humidity_pct`. It only gives air: a link that would push air into it is held shut. It counts the
dry air, moist air, water and enthalpy it gives. A humidity the air cannot hold at the standard
atmosphere (50 %RH at 200 °C) does not load.

| Parameter | Default | Meaning |
|---|---|---|
| `temperature_c` | the scene's `ambient_c` | Temperature of the air it gives, °C |
| `humidity_pct` | 50 | Relative humidity of the air it gives, %RH |

No ports.

Faults: none.

**Pipe ports** (PLAN 5.8b, `pipe`, the air network's): `outlet` at the origin (role out). A link's `from` and `to`
join them.

### `air_outlet`

Origin: the opening. Air leaving to the atmosphere at 0 Pa gauge: a stack, an exhaust, a supply
into a room. It only takes air. It counts the dry air, moist air, water and enthalpy it takes;
its state gives the flow and temperature arriving.

No parameters beyond the common fields.

No ports.

Faults: none.

**Pipe ports** (PLAN 5.8b, `pipe`, the air network's): `inlet` at the origin (role in). A link's `from` and `to`
join them.

### `air_junction`

Origin: the tee or plenum. Where ducts meet; its pressure is solved. What leaves it is the mix
of what enters: humidity by dry-air mass, temperature by heat capacity. With no flow it keeps
what it last had, and it starts at the scene's ambient. A `transmitter` reads its `pressure`,
`temperature` or `humidity`.

No parameters beyond the common fields.

No ports.

Faults: none.

**Pipe ports** (PLAN 5.8b, `pipe`, the air network's): `node` at the origin (role both). A link's `from` and `to`
join them.

### `duct`

Origin: anywhere along it (an implicit junction made with it downstream sits here). A duct run,
`Δp = (f·L/D + Σk)·ρv²/2`, with `D` the hydraulic diameter (`2·w·h/(w + h)` for a rectangle) and
`v` the velocity on its flow area. With `ua_w_per_k` it loses heat to the scene's ambient: its
outlet is `T_amb + (T_in − T_amb)·exp(−UA/C)` and the heat lost is counted. No ports: a
`transmitter` reads its `temperature`, `flow`, `pressure` (at its `to` end) or `humidity`.

| Parameter | Default | Meaning |
|---|---|---|
| `from`, `to` | required | Its ends: an air inlet, outlet, junction, air link, or an air side |
| `diameter` | 0.3 | Round: inside diameter, m (give this, or `width` and `height`) |
| `width`, `height` | — | Rectangular: inside width and height, m |
| `length` | the drawn length | Length, m |
| `path` | [] | Points it runs through, scene coordinates |
| `friction_factor` | 0.02 | Darcy friction factor, constant |
| `fittings_k` | 0 | Summed loss coefficients of its bends and fittings |
| `ua_w_per_k` | 0 | Heat loss to ambient, W/K |

Faults: none.

**Pipe ports** (PLAN 5.8b, `pipe`, the air network's): `inlet` (role in) and `outlet` (role out), both at the origin, as `pipe`. A link's `from` and `to`
join them.

### `fan`

Origin: the fan's centre. A fan or blower from its inlet (`from`) to its outlet (`to`): the pump's
curve in pressure, `Δp = ω²·a − b·ω^(2−n)·Qⁿ`, from its design point by the pump's single-point
rule (shutoff at 133 % of `design_pressure_pa`, or `shutoff_pressure_pa`; none at twice
`design_flow_m3h`), so flow follows speed, pressure its square and power its cube. The curve is
at standard air and the pressure it develops scales with its inlet air's density (the fan law),
so it moves the same volume of hot air as of cold, and less mass. It never runs backwards and
reaches its speed in the tick it is commanded. Its state gives the flow, the pressure it develops
and its shaft power (`Q·Δp` over `efficiency`).

| Parameter | Default | Meaning |
|---|---|---|
| `from`, `to` | required | Inlet and outlet ends, as a duct's |
| `design_flow_m3h` | 2000 | Design flow, m³/h, at standard air |
| `design_pressure_pa` | 500 | Pressure developed at the design flow, Pa |
| `shutoff_pressure_pa` | 133 % of design | Pressure at no flow, Pa |
| `flow_sw_pa` | 50 | The airflow switch is on above this developed pressure, Pa |
| `efficiency` | 0.65 | Air power over shaft power |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `run` | DO | yes | Run command |
| `speed` | AO | no | Speed, 0 to 100 % (unbound: 100 %) |
| `running` | DI | no | Running feedback (follows `run`) |
| `flow_sw` | DI | no | Airflow switch: the fan develops more than `flow_sw_pa` |

Faults: `trip`, `slipping`.
`trip` stops it, `running` false while `run` is on. `slipping` (`factor`, default 0.5) turns it
at that fraction of its speed while `running` stays true; `flow_sw` may drop.

**Pipe ports** (PLAN 5.8b, `pipe`, the air network's): `inlet` (role in) and `outlet` (role out), both at the origin. A link's `from` and `to`
join them.

### `damper`

Origin: the damper's frame. A control or shut-off damper: a loss of `open_k` on its face fully
open, rising as it closes. At blade position `x` it passes a relative capacity
`f = leakage + (1 − leakage)·g(x)` of its open flow at the same drop, `g` its `characteristic`:
`linear` (`g = x`) or `equal_percentage` (`g = R^(x−1)`, 0 shut), so shut it passes `leakage`.
The blades travel at 100 % per `travel_s`; `opened` is on at 99.5 % or more and `closed` at 0.5 %
or less. While the command reads below 0 % (a `float32` AO) it goes to its `fail` position. With
`position` unbound it is a hand damper at `opening`.

| Parameter | Default | Meaning |
|---|---|---|
| `from`, `to` | required | Its ends, as a duct's |
| `diameter` | 0.3 | Round face, m (or `width` and `height`) |
| `width`, `height` | — | Rectangular face, m |
| `open_k` | 0.5 | Loss coefficient fully open, on its face |
| `leakage` | 0.02 | Shut, the fraction of its open flow it passes at the same drop |
| `characteristic` | `linear` | `linear` or `equal_percentage` |
| `rangeability` | 50 | Equal percentage: full capacity over the capacity just open |
| `travel_s` | 15 | Full stroke, s |
| `opening` | 100 | Opening held while `position` is unbound, % |
| `fail` | `closed` | `closed`, `open` or `last`, while the command reads below 0 % |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `position` | AO | no | Position command, 0 to 100 % |
| `position_fb` | AI | no | Blade position, 0 to 100 % |
| `opened` | DI | no | Open limit switch |
| `closed` | DI | no | Closed limit switch |

Faults: `jammed`, `slow`, `drift`, `noisy`.
`jammed` holds the blades where they are (the feedback stays honest); `slow` strokes at `factor`
of its rate; `drift` and `noisy` act on `position_fb`.

**Pipe ports** (PLAN 5.8b, `pipe`, the air network's): `inlet` (role in) and `outlet` (role out), both at the origin. A link's `from` and `to`
join them.

### `burner`

This scene models no burner management and no combustion safety. Neither does this type, and no
scene with it does (ADR-0007 decision 9): a burner is a heat source for a temperature loop and
nothing else. It models no fuel, no flame, no combustion, no flue gas, no ignition, no purge, no
interlock and no safety function of any kind. A scene with a burner carries that sentence in its
`description` (lint E111), and the viewer shows it in a banner while the scene is open.

Origin: the burner's centre, in its duct (PLAN 5.8c). A link of the air network between `from`
and `to` that adds heat to the air through it: firing at `f` (0 to 1) it adds `f × max_kw`, so
its air leaves at `T_in + Q / (ṁ·(cp_a + w·cp_v))`. `run` is the fire command and `firing_rate`
the rate (unbound: 100 %), held at `min_fire_pct` or above while it fires. `flame` is a training
signal for the program's logic, not a model of a flame detector: it goes true `light_off_s` after
`run` while at least `min_air_kg_s` of air flows through it, and false at once when `run` drops,
the air falls below that, or the `flame_out` fault is set. With `flame` false it adds no heat, and
in a tick with less than `min_air_kg_s` of air through it, none (the no-flow rule). Its heat is
not clamped: lint warns **W221** when its full fire on its minimum air would raise that air more
than 500 K, and **W220** when no fan can move air through it. Its pressure drop is a resistance
from its design point.

| Parameter | Default | Meaning |
|---|---|---|
| `from`, `to` | required | Its ends, as a duct's |
| `max_kw` | 100 | Net heat to the air at full fire, kW |
| `min_fire_pct` | 10 | Turndown: the least firing rate while it fires, % |
| `light_off_s` | 2 | From the fire command (with air) to `flame` and heat, s |
| `min_air_kg_s` | 0.1 | Below this air flow (dry air) it gives no heat and no flame, kg/s |
| `design_air_m3h` | 3600 | Air flow its pressure drop is stated at, m³/h, standard air |
| `design_drop_pa` | 100 | Its pressure drop at `design_air_m3h`, Pa |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `run` | DO | yes | Fire command |
| `firing_rate` | AO | no | Firing rate, 0 to 100 %, held at `min_fire_pct` or above while firing |
| `flame` | DI | no | Flame: a training signal, not a flame detector |

Faults: `flame_out`, `drift`.
The first takes the flame and the heat away until it is cleared; the second walks the firing
rate away from the command by its rate, % a second. No fault makes it fire uncommanded or with
no air. A
transmitter reads its outlet air (`measures: BRN_01.temperature`, `.flow`, `.pressure`,
`.humidity`).

**Pipe ports** (PLAN 5.8c, `pipe`, the air network's): `inlet` (role in) and `outlet` (role out),
both at the origin. A link's `from` and `to` join them.

## Bulk solids

Bulk components (PLAN 5.7a) live in the solids network, not on the conveyors and not in the
liquid flow network: bulk material (grain, powder, pellets) as a **mass**, never as parts
(`core/solidsnet.py`, [ADR-0006](adr/ADR-0006-bulk-solids-mass-flow.md)). **Nodes** hold or
exchange it: a `bin` holds a mass of one material, a `bulk_supply` gives it and a
`bulk_discharge` takes it. **Links** move it from `from` to `to`: a `rotary_airlock` or a
`slide_gate` under a bin's or a supply's outlet, within the tick, and a carrier, a
`screw_conveyor`, `bucket_elevator` or `bulk_belt` (PLAN 5.7b), which carries it for its travel
time. A link's `from` is a bin or a bulk supply, or, for a carrier only, the link that drops into
its inlet; its `to` is a bin, a bulk discharge or a carrier.
No bulk link joins a liquid component, and no liquid link joins a bulk one. Each tick the links
move material downstream first, each up to its rated flow at its speed, what is upstream and the
room downstream; a link into a full bin, or a screw whose outlet has no room, is **blocked** and
holds what it has (ADR-0006 decision 3). A link's `plugged` switch means its outlet cannot take
what it brings, so size a screw to carry at least what drops into it: lint warns **W218** of an
airlock, gate or screw rated above the screw it feeds, whose plug switch would read true
whenever it ran at full speed. The network steps right after the liquid network, with
the feeders' commands of the end of the last tick. Each scene names its materials once, in
`materials:` (a `name` and a `bulk_density`, kg/m³, see [the scene format](scene-format.md)).
Masses are in kg, flows in kg/s, levels in m. A simulated silo or hopper is a picture for
training; it models no dust, no explosion, no structural load and no safety function, and it is
not a safety-rated simulation.

### `bin`

Origin: the centre of the outlet, at the outlet's height. A silo or hopper holding a mass of one
`material`, a cylinder of `diameter` (or a box of `length` × `width`) with `height` of straight
wall over a cone (or a pyramid) of `cone_height` down to an outlet `outlet_diameter` across; a
flat bottom when `cone_height` is 0. Its capacity is its volume × its material's bulk density; a
link into it when full is blocked. The level is the height, from the outlet, of the volume (mass
/ bulk density) through its shape, the surface drawn flat. The weight is the contents plus
`tare_kg`, as its load cells read it. Level switches turn on at their level and off 0.02 m back.

| Parameter | Default | Meaning |
|---|---|---|
| `shape` | `cylinder` | `cylinder` (with `diameter`) or `box` (with `length` and `width`) |
| `diameter` | 2.0 | Cylinder diameter, m |
| `length` | none | Box length along local x, m (box only) |
| `width` | none | Box width along local z, m (box only) |
| `height` | 3.0 | Height of the straight wall, m |
| `cone_height` | 0 | Height of the cone or pyramid under the wall, m (0: flat bottom) |
| `outlet_diameter` | 0.3 | The outlet across (a cone's round, a pyramid's square), m |
| `material` | none | What it holds: a name in `materials:` (lint E106 when unset, E107 when undeclared) |
| `initial_mass_kg` | 0 | Mass at start, kg; at most its capacity |
| `tare_kg` | 0 | Empty weight on the load cells, kg |
| `load_cell_kg` | full plus tare | The `weight` port's range, kg |
| `hi_level` | 90 % of `cone_height + height` | Level where `hi_sw` turns on, m |
| `lo_level` | 10 % of `cone_height + height` | Level where `lo_sw` turns on, m |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `level` | AI | no | Level from the outlet, m, 0 to `cone_height + height` |
| `weight` | AI | no | Weight from the load cells (contents and tare), kg, 0 to `load_cell_kg` |
| `hi_sw` | DI | no | High level switch (LSH): on at `hi_level` |
| `lo_sw` | DI | no | Low level switch (LSL): on at `lo_level` |

Faults: `bridge`, `stuck_on`, `stuck_off`, `drift`. A bridge over the outlet gives nothing while
the bin holds mass, until the fault is cleared; stuck faults hold the switches; `drift` acts on
the analog inputs.

### `bulk_supply`

Origin: where it gives. Material arriving from off the drawing (a delivery line, a truck): while
`enable` is on (unbound: always) it gives up to `capacity_kg_s` a second (unset: as much as the
links under it take), of its `material`, and it is never exhausted. A link under it (a slide
gate, an airlock, a screw) takes what it gives. Its state reports what it gave.

| Parameter | Default | Meaning |
|---|---|---|
| `material` | none | What it gives: a name in `materials:` (lint E106 when unset, E107 when undeclared) |
| `capacity_kg_s` | none | Most it gives a second, kg/s; unset, unlimited |
| `temperature_c` | scene's `ambient_c` | Temperature of what it gives, °C (PLAN 5.8c; it matters only when its material carries moisture or the scene has a dryer) |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `enable` | DO | no | Enable (unbound: always enabled) |

Faults: none.

### `bulk_discharge`

Origin: where it takes. Material leaving the drawing (a mixer, a mill): it takes up to
`demand_kg_s` a second (unset: everything that arrives); a link that brings more is blocked. Its
state reports what it took.

| Parameter | Default | Meaning |
|---|---|---|
| `demand_kg_s` | none | Most it takes a second, kg/s; unset, everything |

No ports.

Faults: none.

### `rotary_airlock`

Origin: the valve's centre, under its bin's outlet; it is drawn with chutes to its two ends. A
rotary valve between `from` (a bin or a bulk supply) and `to` (a bin, a bulk discharge or a
screw): while `run` is on it turns at `speed` (unbound: 100 %) and moves up to `capacity_kg_s` ×
speed a second, arriving in the same tick. `running` follows `run`; `plugged` reads true while
its outlet cannot take what it brings (the bin below full, the screw below blocked or full at
its inlet, or the plugged-chute fault).

| Parameter | Default | Meaning |
|---|---|---|
| `from` | required | Upstream end: a bin or a bulk supply |
| `to` | required | Downstream end: a bin, a bulk discharge or a screw conveyor |
| `capacity_kg_s` | 2.0 | Rated flow at full speed, kg/s |
| `size` | 0.35 | Its body across, m (drawing only) |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `run` | DO | yes | Run command |
| `speed` | AO | no | Speed command, 0 to 100 % |
| `running` | DI | no | Running feedback |
| `plugged` | DI | no | Plug switch at its outlet |

Faults: `trip`, `plugged`, `stuck_on`, `stuck_off`.
A trip stops its motor and drops `running` while `run` is on, until cleared; `plugged` blocks
its outlet; stuck faults hold the DIs.

### `screw_conveyor`

Origin: the centre of the inlet end; it runs `length` along local +x, rising `incline_deg`. A
screw feeder or conveyor between `from` (a bin or a bulk supply it draws from, or the airlock or
gate that drops into its inlet) and `to`. While `run` is on it turns at `speed` (unbound: 100 %).
What enters its inlet reaches its outlet `travel_s` later at full speed (`travel_s` / speed at
part speed): plug flow, so a PLC sees the dead time a real screw has. It holds at most
`capacity_kg_s` × `travel_s`. Drawing from a bin it takes up to `capacity_kg_s` × speed a second;
under a feeder its inlet takes one tick's worth at full speed, so a faster feeder above it runs
it full. **Blocked** (its outlet has no room for what arrives there), it keeps what is on it,
stops conveying and, in that tick, takes nothing in, from the feeder above or from its own
`from`, until there is room. **Stopped** and not blocked, it holds its load, draws nothing from
a bin or supply of its own, and lets a feeder above fill its inlet to one tick's worth at full
speed (then that feeder is blocked) (ADR-0006 decision 3). `running`
follows `run`; `motion` (a zero-speed switch) is on while it turns; `plugged` is on while it is
blocked.

| Parameter | Default | Meaning |
|---|---|---|
| `from` | required | Upstream end: a bin, a bulk supply, or the feeder above its inlet |
| `to` | required | Downstream end: a bin, a bulk discharge or a carrier (a screw, an elevator, a bulk belt) |
| `capacity_kg_s` | 2.0 | Rated flow at full speed and full fill, kg/s |
| `length` | 3.0 | Inlet to outlet, m |
| `diameter` | 0.25 | Trough diameter, m (drawing only) |
| `incline_deg` | 0 | Rise along its length, degrees (-45 to 60) |
| `travel_s` | 4.0 | Inlet to outlet at full speed, s |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `run` | DO | yes | Run command |
| `speed` | AO | no | Speed command, 0 to 100 % |
| `running` | DI | no | Running feedback |
| `motion` | DI | no | Zero-speed switch: on while the screw turns |
| `plugged` | DI | no | Plug switch at its outlet |

Faults: `trip`, `jammed`, `plugged`, `stuck_on`, `stuck_off`. A trip stops its motor and drops
`running` and `motion` while `run` is on; a jammed screw stops turning with `running` honest and
`motion` off; `plugged` blocks its outlet; stuck faults hold the DIs.

### `slide_gate`

Origin: the gate's centre, under its bin's or supply's outlet; it is drawn with chutes to its two
ends. A gate between `from` (a bin or a bulk supply) and `to`: held `open` opens it, released it
closes, taking `travel_s` for a full stroke and reversing at once mid-travel, as `valve_onoff`
does. At opening `x` it passes up to `capacity_kg_s` × `x` a second, arriving in the same tick;
shut, nothing. It starts closed. `opened` and `closed` are limit switches (ZSO, ZSC), both false
mid-travel; `plugged` reads true while its outlet cannot take what it brings.

| Parameter | Default | Meaning |
|---|---|---|
| `from` | required | Upstream end: a bin or a bulk supply |
| `to` | required | Downstream end: a bin, a bulk discharge or a screw conveyor |
| `capacity_kg_s` | 10.0 | Rated flow fully open, kg/s |
| `travel_s` | 1.0 | Full open or close time, s |
| `size` | 0.35 | Its body across, m (drawing only) |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `open` | DO | yes | Open command (held; released, it closes) |
| `opened` | DI | no | Open limit switch |
| `closed` | DI | no | Closed limit switch |
| `plugged` | DI | no | Plug switch at its outlet |

Faults: `jammed`, `plugged`, `stuck_on`, `stuck_off`. A jammed gate stops where it is with its
limits honest; `plugged` blocks its outlet; stuck faults hold the DIs.

### `bucket_elevator`

Origin: the centre of the boot, its inlet; the casing rises `height`, and the head's spout is
`width` along local +x at the top (PLAN 5.7b). A bucket elevator lifting material from `from` (a
bin or a bulk supply it draws from, or a feeder or another carrier that drops into its boot) to
`to` (a bin, a bulk discharge or another carrier). While `run` is on it runs at its rated speed;
it has no speed command. What enters its boot reaches its head `travel_s` later: plug flow, as a
screw. It holds at most `capacity_kg_s` × `travel_s`, and is blocked and stopped as a screw is
(ADR-0006 decision 3). `running` follows `run`; `motion` is an underspeed switch on the boot
pulley, on while the belt runs at 80 % of its rated speed or more; `plugged` (a choke switch at
the head) is on while it is blocked.

| Parameter | Default | Meaning |
|---|---|---|
| `from` | required | Upstream end: a bin, a bulk supply, or the feeder or carrier dropping into its boot |
| `to` | required | Downstream end: a bin, a bulk discharge or another carrier |
| `capacity_kg_s` | 2.0 | Rated flow at full speed and full fill, kg/s |
| `height` | 10.0 | Boot to head, m |
| `travel_s` | 5.0 | Boot to head at rated speed, s |
| `width` | 0.5 | Casing width, m (drawing only) |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `run` | DO | yes | Run command |
| `running` | DI | no | Running feedback |
| `motion` | DI | no | Underspeed switch: on at 80 % of rated speed or more |
| `plugged` | DI | no | Plug (choke) switch at its head |

Faults: `trip`, `plugged`, `slipping`, `stuck_on`, `stuck_off`. A trip stops it and drops
`running` and `motion` while `run` is on; `plugged` blocks its head; **`slipping`** (its belt
slips on the head pulley) makes it carry at `factor` of its speed (default 0.5: half the rate,
twice the travel time) while `running` stays true and the underspeed switch drops, which is how a
PLC tells a slipping elevator from a running one; stuck faults hold the DIs.

### `bulk_belt`

Origin: the centre of the tail at the belt's top surface; the belt runs `length` along local +x,
`width` across (PLAN 5.7b, ADR-0006 decision 13). A belt conveyor carrying bulk from `from` (a bin
or a bulk supply, or a feeder or another carrier dropping onto its tail) to `to` (a bin, a bulk
discharge or another carrier) at its head. It is its own type, not a `belt_conveyor`: no parts
ride it. While `run` is on the belt moves at `speed_mps` × `speed` (unbound: 100 %); material
reaches the head `length / speed_mps` later at full speed, plug flow as a screw, and it is
blocked and stopped as a screw is. At part speed it carries at most `capacity_kg_s` × speed: a
belt slowed to half takes half its rated flow, and a feeder above it faster than that is
blocked. Its belt scale, `rate`, reads the load per metre over a 1 m weigh span at `scale_at`
times the belt's speed, in kg/s (a plant's t/h is a scaling in the PLC; ADR-0006 decision 18).
It has no totaliser: the PLC integrates the rate. `running` follows `run`; `motion`, an
underspeed switch on the tail pulley (added beyond the ADR's row so a slipping belt can be told
from a running one), is on at 80 % of rated speed or more.

| Parameter | Default | Meaning |
|---|---|---|
| `from` | required | Upstream end: a bin, a bulk supply, or the feeder or carrier dropping onto its tail |
| `to` | required | Downstream end: a bin, a bulk discharge or another carrier |
| `capacity_kg_s` | 2.0 | Rated flow at full speed and full fill, kg/s; the belt scale's range |
| `length` | 10.0 | Tail to head, m |
| `width` | 0.65 | Belt width, m (drawing only) |
| `speed_mps` | 1.0 | Belt speed at 100 %, m/s; the travel time is `length / speed_mps` |
| `scale_at` | mid-belt | The belt scale's distance from the tail, m (at most `length`) |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `run` | DO | yes | Run command |
| `speed` | AO | no | Speed command, 0 to 100 % |
| `running` | DI | no | Running feedback |
| `motion` | DI | no | Underspeed switch: on at 80 % of rated speed or more |
| `rate` | AI | no | Belt scale, kg/s, 0 to `capacity_kg_s` |

Faults: `trip`, `slipping`, `stuck_on`, `stuck_off`, `drift`. A trip stops the belt and drops
`running` and `motion`; **`slipping`** makes the belt move at `factor` of its speed (default
0.5) while `running` stays true and the underspeed switch drops; the scale reads what the belt
truly carries; `drift` walks the scale's reading.

### `dryer`

Origin: the centre of its product inlet end; the drum runs `length` along local +x (PLAN 5.8c,
ADR-0007 decision 10). A continuous dryer in two networks at once: its **product side** is a
carrier of the solids network from `from` to `to` (a ring of slots, `capacity_kg_s` and
`travel_s`, run, blocked and stopped as a screw is), and its **air side** a link of the air network
from `air_from` to `air_to` (a resistance from `design_air_m3h` and `design_drop_pa`; a link joins
it by naming it, `to: DRY_01`, and it names the link back in `air_from`). Between them is **one
well-mixed zone**, of heat capacity `zone_heat_capacity_kj_per_k` with a loss `ua_w_per_k` to the
scene's ambient. Each tick the zone and the product on the ring come to one temperature by a
backward Euler step with the air in, the loss and the water driven off, so the zone never
overshoots at any air flow or tick. Each slot loses water toward its material's
`equilibrium_moisture` at a first-order rate (Lewis 1921), `k = drying_constant_per_s × (T −
T_amb) / (design_air_c − T_amb)`: none at or below ambient, never below the equilibrium. The water
enters the air, which leaves at the zone's temperature; product leaves at it too. `temp` is the
zone's temperature (the exhaust a program controls on); `moisture` the product's at its outlet, %
wet basis, holding its last reading while none is there. A dryer's air side is lint **E112** when
`air_from` or `air_to` names nothing or something outside the air network.

| Parameter | Default | Meaning |
|---|---|---|
| `from` | required | Product in: a feeder, a carrier, a bin or a bulk supply |
| `to` | required | Product out: a bin, a bulk discharge or a carrier |
| `air_from` | required | Air in: an air link or node that names it back |
| `air_to` | required | Air out: an air link or node that names it back |
| `capacity_kg_s` | 1.0 | Rated product flow, kg/s of dry solid |
| `travel_s` | 60 | Product inlet to outlet at full speed, s |
| `design_air_c` | 120 | Zone temperature at which the material dries at its constant, °C |
| `design_air_m3h` | 3000 | Air flow its air side's drop is stated at, m³/h, standard air |
| `design_drop_pa` | 300 | Air side drop at `design_air_m3h`, Pa |
| `zone_heat_capacity_kj_per_k` | 50 | Heat capacity of the zone (its air and steel), kJ/K |
| `ua_w_per_k` | 0 | Zone heat loss to ambient, W/K |
| `length` | 6.0 | Drum length, m (drawing only) |
| `diameter` | 1.5 | Drum diameter, m (drawing only) |

| Port | Kind | Required | Meaning |
|---|---|---|---|
| `run` | DO | yes | Run command |
| `speed` | AO | no | Speed command, 0 to 100 % |
| `running` | DI | no | Running feedback |
| `motion` | DI | no | Zero-speed switch: on while the drum turns |
| `plugged` | DI | no | Plug switch at its product outlet |
| `temp` | AI | no | Zone (exhaust) temperature, 0 to 200 °C |
| `moisture` | AI | no | Product moisture at its outlet, 0 to 50 % wet basis |

Faults: `trip`, `plugged`, `slipping`, `stuck_on`, `stuck_off`, `drift`, `wet_feed` (the product
entering carries `factor` × its water, default 1.5; the extra water is counted so the balances
close). A transmitter reads its zone (`measures: DRY_01.temperature`), its air (`.flow`,
`.pressure`, `.humidity`, what it gives the air) and its product (`DRY_01.moisture`).

**Moisture and heat in the solids network** (PLAN 5.8c, ADR-0007 decision 11). A material may
carry `moisture` (% wet basis), `specific_heat`, `equilibrium_moisture` and
`drying_constant_per_s` ([the scene format](scene-format.md)). When one does, or the scene has a
dryer, every bin and carrier slot holds its dry mass, its water and its enthalpy: links move dry
mass by the rules above and the water and heat in proportion; capacities and rates are in dry
mass; a bin's `initial_mass_kg`, its capacity, `weight` and `level` are on the total (dry and
water). Only a dryer changes them. A transmitter reads a bin's or a carrier's moisture
(`measures: BIN_01.moisture`, `SC_01.moisture`), and `moisture_within` grades it. A scene with
neither runs exactly as before.

## Scenery

### `scenery`

Origin: the centre of the box (of its base, for a surrounding). A body and nothing else (PLAN
5.2c, the type of 5.11 brought forward): a box of `size` in `color`, or a `mesh` (PLAN 2.15) drawn in its place. It has **no
I/O** (no ports, no tags), **no physics** and no behaviour, and it cannot be faulted. **Parts
pass through it**: the core carries parts only on conveyors, decks and grippers and never tests
them against scenery, and the viewer's physics makes no collider for it. It is the body of a
drawing item that no component covers: the `driven_item` and `variable_item` library composites
(`scenes/_library/`) give it a start command, a running feedback, a hand-off-auto selector and,
for `variable_item`, a speed command and feedback, all from the composite (see
[the scene format](scene-format.md), composites). An instance of either takes `mesh:`, given to
its scenery body at expansion.

| Parameter | Default | Meaning |
|---|---|---|
| `shape` | `box` | What it is: `box`, or a surrounding (below): `column`, `beam`, `platform`, `wall`, `pipe_rack`, `cabinet`, `motor`, `building` |
| `size` | `[1.0, 1.0, 1.0]` | [x, y, z] in metres: length, height, width (a surrounding's own default below) |
| `color` | `#8b939c` | Its colour, `#rrggbb` (a box's neutral grey; a surrounding's own below); never a status colour (lint W226) |
| `stair` | `+x` | `platform` only: the side its stair goes down, `+x`, `-x`, `+z`, `-z`, or `none` |
| `tiers` | 2 | `pipe_rack` only: levels of beams, 1 to 6 |
| `pipes` | 3 | `pipe_rack` only: pipes laid along each level, 0 to 12 |
| `bay_m` | 6 | `building` only: most its columns stand apart along a side, m |
| `wall_m` | 0 | `building` only: height of a clad wall between its columns, m (0: none) |

It has no ports.

Faults: none.

**Surroundings** (PLAN 5.11). With a `shape` other than `box`, scenery is part of the plant's
surroundings, drawn by our own code from a few plain proportions (no model file, no `mesh`):
its origin is then the centre of its base, standing on the floor (the floor is 0.75 m below
the lowest belt top, or under the lowest process body). Each shape is a set of parts, unit
boxes and cylinders, that the core makes (`src/openfactory/core/surroundings.py`) and the
viewer draws as instances: every part of every surrounding in the scene goes into one
instanced mesh per kind of part (box, cylinder) and finish (painted steel, galvanised metal,
cladding, concrete, dark parts), so 500 pieces of scenery are 7 draw calls. A piece is still
one component: it is picked, selected, outlined, moved by the editor and described by
`openfactory look` on its own, and its label shows only while it is selected. Surroundings
never move, so their shadows are drawn into the sun's shadow map once (at load, after an edit,
a change of quality level or a refit of the sun) and kept; each frame draws only what can move.
Parts pass through surroundings as through any scenery.

| Shape | `size` (default) | What it is |
|---|---|---|
| `column` | flange, height, depth (0.3, 6, 0.3) | An H-section steel column on a base plate |
| `beam` | length, depth, flange (6, 0.4, 0.2) | An I-section steel beam along x, its origin under its middle |
| `platform` | length, deck height, width (3, 2, 2) | A grated deck on legs at most 4 m apart, a handrail 1.1 m high with a mid rail on every edge, and a stair to the floor on the `stair` side (treads at most 0.2 m apart, 0.25 m deep, 0.8 m wide) |
| `wall` | length, height, thickness (6, 4, 0.15) | A clad wall panel on a concrete kerb, ribbed every metre (colour `#b0a58f`) |
| `pipe_rack` | length, height, width (6, 4, 1.5) | One bay: a portal frame at each end, `tiers` levels of beams, `pipes` pipes on each |
| `cabinet` | width, height, depth (0.8, 2, 0.5) | A floor-standing cabinet on a plinth, its doors and handles on the +z face |
| `motor` | length, height, width (0.5, 0.35, 0.3) | A foot-mounted motor along x: body, fan cowl, shaft at +x, terminal box |
| `building` | length, eave height, width (24, 6, 12) | A building's frame on its outline: columns at most `bay_m` apart, a beam along each side's top, roof beams across, and with `wall_m` a clad wall between the columns; open above, so the plant shows |

Every default colour is a neutral (`#5f6b78` steel, `#7a8794` a cabinet, `#4f5d6b` a motor),
never a status colour. Lint: W217 when a surrounding's parts overlap a component's body (a
building's footprint is its columns and walls, not the floor inside it; surroundings may meet
each other), W225 when one stands in a part's path (within the tallest part plus 0.1 m above a
conveyor, turntable or lift), W226 for scenery in a status colour. A takeoff places
surroundings from a layout drawing, a column grid and a wall line included, and lays a building
out round the plant ([authoring from drawings](authoring-from-drawings.md)). Example:
`scenes/sorting-hall.yaml`, the sorting-by-height line in a hall.

`openfactory look` describes a box as "a 1.00 x 0.80 x 0.60 m body, no I/O" and a surrounding as
"a platform 3.00 x 2.00 x 2.00 m, no I/O". Example:
`scenes/examples/variable-item-demo.yaml`, two `variable_item` instances, one drawn as its box
and one with a mesh of our own (`scenes/examples/models/mixer-drive.glb`, made by
`tools/make_item_mesh.py`).
