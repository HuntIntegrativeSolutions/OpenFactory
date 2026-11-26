# Authoring a plant from its drawings

This page is for an assistant (or a person) turning a plant's drawings into an OpenFactory
scene: P&IDs, a layout sheet and an I/O list in, a scene a person has checked out (PLAN 5.13).
It covers the steps in the order you work: what to ask first, reading each kind of sheet into a
**takeoff**, checking it, and making the scene from it.

OpenFactory is a training and demo tool. **It is not a safety-rated simulation**, and a scene
made from drawings is a picture of the plant for training, demos and testing PLC programs. It is
never a safety model of the plant, and nothing in it replaces the plant's own engineering.

The takeoff is the reviewed middle step. Reading a drawing is error-prone, so you never type a
scene from the drawings. You write a table, a person checks it against the drawings row by row,
and the tool makes the scene from the table. The file's full reference is
[the takeoff page](takeoff.md); this page has what you need to write one.

## 1. Before you start: ask the person

Ask these before reading anything, and write the answers down:

1. **Which sheets, at which revision.** The P&IDs, the layout (general arrangement) sheet, and
   the I/O list, each with its sheet id and revision letter as printed in its title block.
2. **Where the work lives.** A customer's drawings, and every takeoff, scene and review made
   from them, stay in the customer's private project folder. **Never copy them into the
   OpenFactory repository**, and never put a customer name, tag list or drawing content in an
   issue, a commit or a public page (section 8).
3. **The layout sheet's datum.** Where its datum point (the point its dimensions are measured
   from) should sit in the scene, in metres. With no answer, use `[0, 0, 0]` and say so.
4. **What is off the drawings.** Where lines come from and go to past the sheet edge (a header,
   another area, a consumer), and their pressures if known.
5. **Equipment with no type yet.** OpenFactory has a fixed set of types (section 3). Agree that
   anything else becomes a stand-in (`type: unknown`) that carries its I/O, for now.
6. **For a demo or a test: the sequence of operations.** The takeoff holds equipment, lines and
   I/O, not behaviour; a scene's checks are written later from the sequence. With no answer,
   treat it as a demo (section 7). A loop in the sequence is graded where it is measured: a
   `value_within` on its transmitter, with the band the sequence allows and an `after_s` past
   the time it takes to settle (ask for both; the scaffold's report lists the transmitters).

When there is no one to ask, take the default each question gives and write the question down
anyway. A `drawings` entry has no questions of its own: a question about a sheet (its
revision, the datum) goes on the first row you read from that sheet, and a question about the
whole job (the work folder, the sequence) on the first equipment row.

## 2. Practise on the sample

`docs/samples/wash-skid/` is a plant of our own invention, drawn for practice and for the tests
(CC-BY-4.0): a P&ID, a layout and an I/O list, and the takeoff read from them. Read the sheets
yourself, write your own takeoff, then compare it with the shipped one.

![P-001, the sample P&ID](samples/wash-skid/P-001.png)

![L-001, the sample layout sheet](samples/wash-skid/L-001.png)

The I/O list is `samples/wash-skid/IO-001.csv`.

## 3. The takeoff file

A takeoff is one YAML file, `<plant>.takeoff.yaml`, kept beside the drawings. It has six keys,
in this order: `takeoff`, `plant`, `drawings`, `equipment`, `connections`, `io`. A seventh,
`checked`, is written by the tool when a person checks the file; never write it yourself.

This example is an invented rinse station (not the sample):

```yaml
takeoff: "0.1"
plant: {name: rinse-station, description: Rinse tank with a feed valve and a return pump.}
drawings:
  - {id: P-310, kind: pid, title: Rinse Station P&ID, rev: C}
  - {id: L-310, kind: layout, title: Rinse Station Layout, rev: B,
     frame: {units: mm, datum: [0, 0, 0], rotation_deg: 0}}
  - {id: IO-310, kind: io_list, title: Rinse Station I/O List, rev: B}
equipment:
  - {row: EQ-1, tag: SUP-310, type: supply, description: Rinse Water Supply,
     params: {pressure_bar: 3.0}, ref: [{sheet: P-310, grid: A2}], confidence: assumed,
     questions: ["Supply pressure not shown; 3 bar assumed."]}
  - {row: EQ-2, tag: XV-310, type: valve_onoff, description: Rinse Tank Feed Valve,
     ref: [{sheet: P-310, grid: B2}, {sheet: L-310, grid: A1}],
     layout: {sheet: L-310, x: 900, y: 2500, elevation: 2100}, confidence: read, questions: []}
  - {row: EQ-3, tag: RT-310, type: tank, description: Rinse Tank,
     params: {diameter: 0.9, height: 1.4, hi_level: 1.2},
     ref: [{sheet: P-310, grid: C2}, {sheet: L-310, grid: B1}],
     layout: {sheet: L-310, x: 2000, y: 2500, elevation: 400}, confidence: read, questions: []}
  - {row: EQ-4, tag: TT-310, type: transmitter, description: Rinse Tank Temperature Transmitter,
     params: {measures: RT-310.temperature, range: [0, 100]},
     ref: [{sheet: P-310, grid: C3}], confidence: read, questions: []}
  - {row: EQ-5, tag: MX-310, type: unknown, description: Rinse Tank Mixer,
     params: {length: 0.4, width: 0.4, height: 0.5}, ref: [{sheet: P-310, grid: C1}],
     confidence: read, questions: ["No mixer type; a stand-in until there is one."]}
  - {row: EQ-6, tag: CV-320, type: belt_conveyor, description: Rinse Exit Belt Conveyor,
     params: {length: 2.5, width: 0.4, speed_mps: 0.3}, ref: [{sheet: L-310, grid: B3}],
     layout: {sheet: L-310, x: 1500, y: 800, elevation: 0}, confidence: read, questions: []}
  - {row: EQ-7, tag: PE-320, type: photo_eye, description: Rinse Exit Belt End Photo Eye,
     params: {beam_length: 0.5}, ref: [{sheet: L-310, grid: C3}],
     mount: {conveyor: CV-320, sheet: L-310, along: 2200, rail: right}, confidence: read,
     questions: []}
connections:
  - {row: CN-1, from: SUP-310, to: XV-310, line: 20-RW-311, ref: [{sheet: P-310, grid: A2}],
     confidence: read, questions: []}
  - {row: CN-2, from: XV-310, to: RT-310.top, line: 20-RW-312, ref: [{sheet: P-310, grid: B2}],
     confidence: read, questions: []}
io:
  - {row: IO-1, equipment: XV-310, port: open, signal: DO, plc_tag: XV310_Open,
     ref: [{sheet: IO-310, row: 1}], confidence: read, questions: []}
  - {row: IO-2, equipment: RT-310, port: hi_sw, signal: DI, plc_tag: LSH310,
     ref: [{sheet: IO-310, row: 2}], confidence: read, questions: []}
  - {row: IO-3, equipment: TT-310, port: pv, signal: AI, plc_tag: TT310_PV,
     range: [0, 100], units: degC, ref: [{sheet: IO-310, row: 3}], confidence: read,
     questions: []}
  - {row: IO-4, equipment: MX-310, port: run, signal: DO, plc_tag: MX310.Run,
     ref: [{sheet: IO-310, row: 4}], confidence: read, questions: []}
```

Each key, in full:

- **`plant`**: `name` (lower case, hyphens), `description` (one sentence), optional `author`.
- **`drawings`**: one entry per sheet: `id` as printed, `kind` (`pid`, `layout` or `io_list`),
  `title`, `rev`. A layout sheet also carries a `frame` (section 5). A list with no title
  block (a bare CSV) takes its file name without the extension as `id`, a title in words, and
  `rev: "-"`, with a question on its first row asking for its revision.
- **`equipment`**: one row per piece of equipment or instrument that the scene shows:
  - `row`: `EQ-1`, `EQ-2` and so on, in the order you read them, never reused;
  - `tag`: as printed (`RT-310`); the scene id is the tag with `-` as `_` (`RT_310`). Every
    other row names the item by this tag (a connection's ends, an `io` row's `equipment`),
    never by an I/O list's own component column;
  - `type`: one of the types below, or `unknown`;
  - `description`: what it is, in words, the equipment first (`Rinse Tank Temperature
    Transmitter`, not `TT 310`); one line;
  - `params`: the type's values as the drawing gives them (only names the type has);
  - `ref`: every place the row appears: `{sheet, grid}` for a drawing (the grid zone, column
    letter then row number, as `C2`), `{sheet, row}` for a list;
  - its position, at most one of `layout`, `mount`, `at` (section 5), or none;
  - `confidence` and `questions` (section 7).
- **`connections`**: one row per line between two pieces of equipment: `row` (`CN-1`, ...),
  `from` the upstream end and `to` the downstream end, each an equipment tag, optionally with
  the port the line meets (`RT-310.top`, `P-101.suction`); `line` the line number as printed;
  `ref`, `confidence`, `questions`.
- **`io`**: one row per point of the I/O list: `row` (`IO-1`, ...), `equipment` (the tag),
  `port` (the type's port, from the table), `signal` (`DI`, `DO`, `AI` or `AO`, the port's
  kind), `plc_tag` (the plant's own PLC name as printed), `range` and `units` for an analog,
  `ref` (`{sheet: <list id>, row: <n>}`, the list's row number counting data rows from 1),
  `confidence`, `questions`.

Every text is one line: no line breaks, no tabs. Use flow style (`{...}`, `[...]`) as above,
and put in double quotes any text that holds a `,`, `:`, `#`, `{`, `}`, `[` or `]` (in flow
style a comma ends the value).
No anchors, aliases or `<<` merge keys, and no key twice in one mapping; `check` refuses them.

### Types

Use these names in `type`. **Needs** are the parameters with no default: give them, or the
row cannot be placed (the scaffold reports it). Other parameters have defaults and may be left
out. **I/O ports** are what an `io` row's `port` and `signal` may be. **Line ends** are the ports
a connection may name on it.

The bulk-solids types (the last eight rows) have no line ends: each link names what it takes
from and drops into in its own `params`, `from` and `to`, by tag. See "Bulk items" below.

| Type | Use it for | Needs | I/O ports | Line ends |
|---|---|---|---|---|
| `belt_conveyor` | a belt conveyor | `length`, `width`, `speed_mps` | `run` DO, `speed` AO, `running` DI, `reverse` DO | |
| `roller_conveyor` | a roller conveyor | `length`, `width`, `speed_mps` | `run` DO, `speed` AO, `running` DI, `reverse` DO | |
| `turntable` | a turntable or turning transfer | `length`, `width`, `speed_mps` | `run` DO, `turn` DO, `running` DI, `at_0` DI, `at_90` DI | |
| `lift` | a lift or elevator section | `length`, `width`, `speed_mps`, `lift_height` | `run` DO, `raise` DO, `running` DI, `at_top` DI, `at_bottom` DI | |
| `photo_eye` | a photo eye across a belt | `beam_length` | `detect` DI | |
| `pusher` | a pusher or reject cylinder | `stroke`, `extend_time_s` | `extend` DO, `extended` DI, `retracted` DI | |
| `stopper` | a stop blade | | `raise` DO, `raised` DI, `lowered` DI | |
| `diverter_arm` | a swinging diverter arm | `length` | `extend` DO, `extended` DI, `retracted` DI | |
| `distance_sensor` | an analog distance or height sensor | | `distance` AI, `switching` AI | |
| `color_sensor` | a colour or mark sensor | `teach` | `match` DI, `detect` DI | |
| `code_reader` | a barcode or 2D code reader | | `read` DI, `code` AI, `no_read` DI | |
| `scale` | a weigh platform or load cells under a belt (a checkweigher's) | | `weight` AI | |
| `pick_and_place` | a pick-and-place unit | `travel`, `stroke` | `traverse` DO, `lower` DO, `grip` DO, `at_pick` DI, `at_place` DI, `lowered` DI, `holding` DI, `contact` DI | |
| `box_emitter` | a parts source for a demo | `interval_s`, `parts` | `enable` DO | |
| `part_remover` | a parts sink past a belt's end | `size` | | |
| `tank` | a tank or vessel | | `level` AI, `hi_sw` DI, `lo_sw` DI, `temp` AI | `bottom`, `top` and its named nozzles |
| `supply` | a line from off the drawing, at a pressure | | | `outlet` |
| `drain` | a line to off the drawing, or an open outlet | | | `inlet` |
| `junction` | a tee where lines meet | | | `node` |
| `valve_onoff` | an on/off valve | | `open` DO, `opened` DI, `closed` DI | `inlet`, `outlet` |
| `valve_control` | a control valve | | `position` AO, `position_fb` AI | `inlet`, `outlet` |
| `pump` | a pump | | `run` DO, `speed` AO, `running` DI, `flow` AI | `suction`, `discharge` |
| `heater` | a heater in a tank | `tank` | `on` DO, `power` AO, `temp` AI | |
| `agitator` | an agitator (mixer) in a tank | `tank` | `run` DO, `running` DI, `power` AI | |
| `check_valve` | a check (non-return) valve | | | `inlet`, `outlet` |
| `relief_valve` | a relief valve, as a process element (not a sizing tool) | `set_bar` | `lifted` DI | `inlet`, `outlet` |
| `filter` | a strainer or filter in a line | | `dp_hi` DI | `inlet`, `outlet` |
| `heat_exchanger` | a plate or shell-and-tube heat exchanger between two liquid streams, or a coil in a duct (one side air) | `hot`, `cold` (each side's ends come from its connection rows) | | `hot`, `cold`, one line into each and one out |
| `air_inlet` | an outside-air intake, a louvre open to the atmosphere | | | `outlet` |
| `air_outlet` | an exhaust, a stack, a supply grille into a room | | | `inlet` |
| `air_junction` | a plenum or a tee where ducts meet | | | `node` |
| `fan` | a fan or blower | | `run` DO, `speed` AO, `running` DI, `flow_sw` DI | `inlet`, `outlet` |
| `damper` | a control or shut-off damper | | `position` AO, `position_fb` AI, `opened` DI, `closed` DI | `inlet`, `outlet` |
| `burner` | a heat source in an air stream (a duct burner, an air heater), for a temperature loop only | | `run` DO, `firing_rate` AO, `flame` DI | `inlet`, `outlet` |
| `transmitter` | a transmitter: level, flow, pressure, temperature | `measures`, `range` | `pv` AI | |
| `vfd_motor` | a variable-speed drive on a pump or belt | `drives` | `run` DO, `speed` AO, `reset` DO, `running` DI, `speed_fb` AI, `fault` DI | |
| `pushbutton` | a push button | | `pressed` DI | |
| `pilot_light` | a pilot light | | `on` DO | |
| `selector_switch` | a selector switch | | `pos_a` DI, `pos_b` DI | |
| `counter_display` | a numeric display | | `value` AO | |
| `scenery` | a body with no I/O (a panel, an enclosure); structure round the plant goes in `surroundings:` (section 5) | | | |
| `bin` | a silo, hopper or weigh hopper holding one bulk material | | `level` AI, `weight` AI, `hi_sw` DI, `lo_sw` DI | its own from, to |
| `bulk_supply` | bulk material arriving from off the drawing (a truck, a line) | | `enable` DO | its own from, to |
| `bulk_discharge` | bulk material leaving the drawing (a mixer, a mill, a bagger) | | | its own from, to |
| `rotary_airlock` | a rotary valve or airlock feeder under a bin | | `run` DO, `speed` AO, `running` DI, `plugged` DI | its own from, to |
| `slide_gate` | a slide or knife gate under a bin or supply | | `open` DO, `opened` DI, `closed` DI, `plugged` DI | its own from, to |
| `screw_conveyor` | a screw conveyor or screw feeder | | `run` DO, `speed` AO, `running` DI, `motion` DI, `plugged` DI | its own from, to |
| `bucket_elevator` | a bucket elevator | | `run` DO, `running` DI, `motion` DI, `plugged` DI | its own from, to |
| `bulk_belt` | a belt conveyor carrying bulk, with its belt scale | | `run` DO, `speed` AO, `running` DI, `motion` DI, `rate` AI | its own from, to |
| `dryer` | a continuous dryer (a rotary drum, a belt dryer): product through it, hot air across it | `air_from`, `air_to` (its air side's ends come from its connection rows) | `run` DO, `speed` AO, `running` DI, `motion` DI, `plugged` DI, `temp` AI, `moisture` AI | its own from, to for the product; `air`, one line into it and one out |
| `unknown` | anything else: a stand-in carrying its I/O | | any names you choose | |

**A needed parameter the drawings do not print.** Never make one up silently and never scale
it off a sheet marked "not to scale". Either leave it out and ask (the scaffold then reports
the row *unplaced* until someone gives it; `takeoff check` does not report a missing parameter),
or, only when the person asks for a scene to look at now, give a typical value with the row marked
`assumed` and a question naming the value. The same holds for any parameter with a default:
leave it out unless the drawing gives it. With no one to ask, leave it out and ask.

**Which type**, from the tag's letters (ISA-5.1) and the I/O: a valve with an analog command
and a positioner (`LV`, `FV`, `PV`, `TV`, a diaphragm actuator) is a `valve_control`; one
opened and closed by a discrete output (`XV`, a solenoid) is a `valve_onoff`; `P` a `pump`;
`TK` or `T` a `tank`; `LT`, `FT`, `PT`, `TT` a `transmitter`; `CV` a conveyor (belt unless the
drawing says rollers); `PE` a `photo_eye`; a cylinder (`CYL`) that pushes off a belt a `pusher`;
a motor (`M`) on a tank top an agitator, `unknown`; `HX` or `E` (a plate or shell-and-tube
exchanger) a `heat_exchanger`.

Parameters that name another row use its tag: a transmitter's `measures` is
`<TAG>.level`, `<TAG>.temperature`, `<TAG>.flow` (on a pump or valve: the flow through it) or
`<TAG>.pressure` (on a junction), or on a heat exchanger a side's outlet,
`<TAG>.hot.temperature` or `<TAG>.cold.flow`; a heater's `tank` and a drive's `drives` are the tag. The
units of the common parameters: lengths in metres, `speed_mps` in m/s, `stroke` in metres,
`extend_time_s` in seconds, `pressure_bar` in bar, `design_flow_m3h` in m³/h, `design_head_m`
in metres, a valve's `kv` in m³/h at 1 bar; a tank's `diameter`, `height`, `initial_level`,
`hi_level` and `lo_level` in metres. Write a value the drawing gives in other units in these.

### Heat exchangers

A heat exchanger has two sides, `hot` and `cold`, each a line through it that never meets the
other. Name a side in a connection row as a line end: `{from: TV-1, to: HX-1.hot}` brings the
hot water in, `{from: HX-1.hot, to: TK-1.top}` takes it out. Each side needs exactly one line
in and one line out; `check` says which is missing or doubled. The scaffold joins each side to
what its rows name directly (a side is itself a resistance, so no pipe is made for it).

Read its numbers off the exchanger's data sheet, which gives each side's flow, inlet and outlet
temperatures and pressure drop at the design duty:

- `hot: {design_flow_m3h: ..., design_drop_kpa: ...}` and the same for `cold`, in the row's
  `params`: each side's design flow, m³/h, and its pressure drop at that flow, kPa (a sheet in
  bar: × 100; in psi: × 6.895). The hot side is the one the sheet's duty leaves.
- `ua_w_per_k`, the overall conductance. Sheets rarely print it. Work it out from the design
  duty and the log mean temperature difference: `UA = Q / LMTD`, Q in W (a duty in kW × 1000),
  `LMTD = (ΔT1 − ΔT2) / ln(ΔT1 / ΔT2)`, with ΔT1 = hot in − cold out and ΔT2 = hot out − cold in
  for `counterflow`. Example: 35 kW, hot 75 to 45 °C, cold 15 to 40 °C: ΔT1 = 35, ΔT2 = 30,
  LMTD = 32.4 K, UA = 35,000 / 32.4 = 1,080 W/K. If the sheet gives U and an area, UA = U × A.
- `arrangement`: `counterflow` (the usual plate exchanger, the streams entering at opposite
  ends) or `parallel` (both entering at the same end). A sheet that says neither is
  counterflow; mark the row `assumed` and ask.

A sheet's numbers carry a fouling margin: the model passes heat at the UA given, clean. Note
any fouling factor the sheet prints in the row's `questions`.

### Air items

The air network (PLAN 5.8b) is drawn on a mechanical flow diagram or an air handler's schedule:
an intake (`air_inlet`), dampers, coils, fans, a plenum (`air_junction`) and the grilles or
stacks it ends at (`air_outlet`). Each duct run between two of them is a connection row, as a
pipe is; the scaffold makes it a `duct` sized from its line number, in millimetres: `500x400-SA-1`
a 0.5 m by 0.4 m rectangle (width first), `315-SA-3` a round duct 0.315 m across, and with no
line number the duct's default. A connection into a damper, a fan or a coil's side joins it
directly, with no duct, as one into a valve does. An air item never joins a liquid one: they meet
only through a heat exchanger, and `check` reports a connection that tries.

- A **coil** is a `heat_exchanger` with one side in each network: name its sides in connection
  rows as for a plate exchanger (`{from: D-1.outlet, to: HC-1.cold}`). Its air side takes
  `design_drop_pa` (Pa) where a liquid side takes `design_drop_kpa`, and its `design_flow_m3h` is
  at standard air (1.2 kg/m³): a schedule in l/s × 3.6, in cfm × 1.699. Its UA comes from its
  duty and LMTD as for any exchanger.
- A **fan**'s `design_flow_m3h` and `design_pressure_pa` are its duty point from the schedule, at
  standard air; a schedule in inches of water gauge × 249. Give `shutoff_pressure_pa` only when
  its curve shows it.
- A **damper**'s face is its `width` and `height` (or `diameter`), in metres; its leakage and
  characteristic are on its data sheet, else leave the defaults and ask.
- An **intake**'s `temperature_c` and `humidity_pct` are the design outside air, which the
  drawings rarely print: ask, or leave them to the scene's ambient and 50 %RH.

Layout puts the air items on their own line, 2.5 m beside the process line and at duct height,
a coil standing in its duct there.

### Bulk items

A bulk plant is a chain: a source (a `bulk_supply`, or a `bin` with something in it), links
that each take from one item and drop into the next, and an end (a `bin`, or a
`bulk_discharge`). Each link (`rotary_airlock`, `slide_gate`, `screw_conveyor`,
`bucket_elevator`, `bulk_belt`) names both in its `params`: `from:` the item above it and `to:`
the item it drops into, by tag (`{from: SI-1, to: SC-1}`). Never write a connection row for a
bulk item; `check` refuses one. A link may drop into a carrier (an airlock into a screw), and a
carrier's `from` may then be that feeder. A `dryer` is a bulk link for its product too, and an
air link for its air: see "Burners and dryers" below.

**Material.** List each material once, at the top level, in `materials:`, with its bulk density
in kg/m³ and where you read it (`- {name: flour, bulk_density: 600, ref: [{sheet: DS-1}]}`). The
name is lower case. Every `bin` and `bulk_supply` names one in `params.material`. The P&ID often
prints the material on the line or the vessel ("FLOUR"); the density is on a material data
sheet or the silo's data sheet, not usually on the P&ID. Not given: ask, or mark the row
`assumed` with a question. A bin holds one material, so `check` fails a chain that carries one
material into a bin of another.

**Capacity.** Every link has `capacity_kg_s`, its rated flow at full speed. Drawings and data
sheets give it in t/h: divide by 3.6 (25 t/h is 6.94 kg/s). A link's rating should not be above
the carrier it drops into, or it backs up and its plug switch reads true in normal running
(`check` warns). Read each from:

- `bin`: no capacity parameter; what it holds follows from its shape and the material's
  density. Read `diameter` (or `length` and `width` for a square bin), `height` (the straight
  wall) and `cone_height` from the general arrangement's elevation, and `outlet_diameter` from
  the outlet flange. A rated capacity on the data sheet is a check on those, not a parameter.
  The starting contents (`initial_mass_kg`) are on no drawing: assume and ask.
- `bulk_supply`: `capacity_kg_s` is the unloading or transfer rate (a truck's tipping rate, the
  pneumatic line's rated t/h); unset, it gives whatever is taken.
- `rotary_airlock`: `capacity_kg_s` from its data sheet (t/h, or litres per turn times turns per
  minute times the density); `size` is the rotor's diameter.
- `slide_gate`: `capacity_kg_s` is the flow through the open gate (its data sheet); `travel_s`
  is the actuator's stroke time; `size` is the opening.
- `screw_conveyor`: `capacity_kg_s` from its data sheet; `length`, `diameter` and `incline_deg`
  from the general arrangement.
- `bucket_elevator`: `capacity_kg_s` from its data sheet; `height` is head shaft to boot shaft
  on the elevation; `width` is the casing.
- `bulk_belt`: `capacity_kg_s` from its data sheet; `length` is pulley centres, `speed_mps` the
  belt speed; `scale_at` is where the belt scale (`WT`, `WIT` on the P&ID) is, metres from the
  tail.
- `bulk_discharge`: `demand_kg_s` only when what receives it limits the flow; unset, it takes
  everything that arrives.

**Travel time.** `travel_s` is how long material takes to cross a carrier: a screw's length over
its axial speed (pitch times revolutions per second), an elevator's height over its bucket
speed. A data sheet seldom prints it; work it out from what it does print and say how in the
row's question, or leave it to its default and ask. A `bulk_belt` has no `travel_s`: its travel
is `length` over `speed_mps`.

**Which type**, from the drawing: a vessel with a cone or pyramid bottom holding a solid (`SI`,
`BIN`, `HOP`, `WH` for a weigh hopper on load cells) is a `bin`; `RV` or a rotary valve
symbol a `rotary_airlock`; `SG`, `KG` or a slide-gate symbol a `slide_gate`; `SC` or a screw a
`screw_conveyor`; `BE` a `bucket_elevator`; a belt carrying the solid, often with a belt scale,
a `bulk_belt` (a `belt_conveyor` carries parts). A truck bay or a line arriving from another
drawing is a `bulk_supply`; the inlet of a mixer, mill or bagger off the drawing a
`bulk_discharge`.

### Burners and dryers

This scene models no burner management and no combustion safety. That sentence goes into every
scene made from a takeoff with a burner: a `burner` is a heat source for a temperature loop and
nothing else (PLAN 5.8c, ADR-0007 decision 9). Read only its heat and its air off the drawings; leave the
fuel train, the burner management system, its flame scanner, purge and interlocks out of the
takeoff altogether, and tell the person so. Scaffold writes the sentence into the scene.

- A **burner** is an air link, joined by connection rows (`{from: SF-1.outlet, to: BU-1.inlet}`).
  `max_kw` is its net heat to the air at full fire (a data sheet's firing rate in kW, or in
  BTU/h × 0.000293; take the net heat, less the stack loss, when the sheet gives both);
  `min_fire_pct` its turndown (a 10:1 burner is 10 %); `min_air_kg_s` the least air it needs, in
  kg/s of dry air (m³/h of standard air × 1.2 / 3600). `check` and lint warn when full fire on
  that air would raise it more than 500 K: read the numbers again.
- A **dryer** is a bulk link for its product (`params: {from: RV-1, to: GO-1}`) and an air link
  for its air: its air side is a line end of its own, `DR-1.air`, with one connection row into it
  and one out (`{from: BU-1.outlet, to: DR-1.air}`, `{from: DR-1.air, to: ST-1}`), joined
  directly as an exchanger's side is. From its data sheet: `capacity_kg_s` (its dry-product rating;
  t/h ÷ 3.6), `travel_s` (its residence time), `design_air_m3h` and `design_drop_pa` (its air at
  standard air and the drop across it), `design_air_c` (the exhaust or zone temperature its
  rating is at). `zone_heat_capacity_kj_per_k` and `ua_w_per_k` are seldom printed: leave the
  defaults and ask.
- **Moisture.** A material that carries water gives it in `materials:`: `moisture` (% wet basis,
  as the product arrives), `specific_heat` (kJ/(kg·K) of the dry solid), `equilibrium_moisture`
  and `drying_constant_per_s` (from a drying curve: the constant `k` of `X − X_e` falling as
  `exp(−k·t)` at the dryer's design temperature). A grain's moisture is on its intake data or the
  dryer's rating ("in 22 %, out 15 %"); the drying constant is on no drawing: ask, or work it out
  from the rating's in and out moisture and the residence time and say how.

## 4. Reading a P&ID

Work across the sheet zone by zone, and write a row for each thing as you meet it.

- **Equipment.** Every tank, pump, valve, conveyor and motor-driven item is an equipment row:
  its tag as printed, its type from the table, its grid zone in `ref`. The data printed beside
  it or in its data block are its `params`: a tank's size as `diameter` and `height`; a pump's
  duty, a flow at a head, as `design_flow_m3h` and `design_head_m`; a valve's `kv`; a belt's
  speed as `speed_mps`.
- **Instruments.** An instrument bubble that transmits (`LT`, `FT`, `PT`, `TT`) is a
  `transmitter` row whose `measures` names what it reads; its `range` and units come from the
  I/O list. A flow element drawn with its transmitter (`FE` and `FT` on one line) is the one
  transmitter row. **A level switch on a tank** (`LSH`, `LSL`) is not a row of its own: it is
  the tank's `hi_sw` or `lo_sw` port, used by an `io` row, and its set point, if printed, is
  the tank's `hi_level` or `lo_level`, measured up from the tank's bottom.
- **Lines.** Every line between two pieces of equipment is a connection row, from upstream to
  downstream (follow the flow arrows), with its line number. Name the port where it matters:
  a tank's `top` or `bottom` (or a nozzle the drawing names); a pump's `suction` and
  `discharge`. A line that passes through an instrument (a flow element) runs between the two
  pieces of equipment on either side of it; the instrument is not a line end.
- **Lines off the drawing.** A line that arrives from past the sheet edge starts at a `supply`
  row; one that leaves ends at a `drain` row. What lies past the edge (a header, the next
  machine) is not on the drawing, so the row is `confidence: assumed` even when the sheet draws
  and tags the line's end (then give its grid and its position as for any item), with a
  question: the supply's pressure, what the drain stands for. Connections into and out of a
  valve need no port names; a pump's are `suction` and `discharge`.
- **Something with no type** (an agitator, a mixer, a fan with no type here) is
  `type: unknown`, with `length`, `width` and `height` in metres if the layout gives them, and
  a question. It becomes a stand-in that carries its I/O rows.
- **Grid zones.** `ref` lists every zone the item is drawn in on each sheet (an element in one
  zone and its bubble in the next: both). For an item across a zone boundary, use the zone that
  holds its reference point (section 5: a belt's infeed end, a tank's centre). A connection's
  `ref` is the zone its line number is printed in; a label printed across a zone boundary
  takes the zone its first character is in.

## 5. Reading the layout sheet

A layout sheet gives positions. Copy them as printed; the tool converts them to the scene.

- **The frame**, on the sheet's `drawings` entry: `units` the dimensions are printed in (`mm`,
  `m`, `in`, `ft`); `datum`, where the sheet's datum sits in the scene, in metres (the
  person's answer to question 3, else `[0, 0, 0]`); `rotation_deg`, 0 when the sheet's x runs
  along the scene's x (the usual case: x to the right, north up).
- **A position as printed**, `layout: {sheet, x, y, elevation}`: the item's ordinates from the
  datum, `x` along the sheet to the right, `y` up the sheet, `elevation` its height above the
  datum (an `EL` figure), all in the sheet's units. Use the point the sheet dimensions for each
  type: a tank's centre (its elevation the bottom of the tank); a pump, valve, supply or drain
  at its line (its elevation the line's); a transmitter where it is drawn; a conveyor the
  centre of its **infeed end** (the end parts arrive at: its `x` the infeed, its `y` the belt's
  centreline, its elevation the belt top). A
  conveyor drawn running other than to the right adds `heading_deg`: its direction on the
  sheet, counter-clockwise from the sheet's x, in degrees.
- **A device on a belt**, `mount: {conveyor, sheet, along, rail}`: a photo eye, pusher,
  stopper, diverter or sensor dimensioned along a belt. `along` is its distance from the belt's
  infeed end, in the sheet's units; `rail` is `left` or `right` **looking along the flow**
  from the infeed (a belt flowing to the right on a north-up sheet has its north rail on the
  left). Do not give it a `layout` as well.
- **Grid zones.** Add the layout sheet's zone to the row's `ref` beside the P&ID's.
- **Not on any sheet**: give no position at all. `openfactory layout` places it, and marks it
  laid out (section 6). Use `at: [x, y, z]` in scene metres only when the person gives you a
  position in the scene that no sheet shows.

- **An item mounted on another** (an agitator on a tank's top) with no ordinates of its own
  takes its host's `x` and `y` and its own printed `elevation`; when the sheet says so ("ON
  TK-101 TOP"), that is `read`.

Never invent a dimension. A position read off a sheet is `read`; one worked out from other
dimensions (say, a device at the middle of a belt marked only "centred") is `inferred`, with a
question.

### Surroundings from the layout sheet (PLAN 5.11)

A layout sheet also shows what stands round the plant: building columns on a grid, platforms,
walls, cabinets, pipe racks, motors. Take them off as **`surroundings:`** rows, after `io:`.
They become `scenery` with a `shape` (the [component reference](components.md), `scenery`): no
I/O, no physics, drawn by the viewer as instances. Leave them out when the person wants only the
process; put them in for a demo that should look like the plant.

```yaml
surroundings:
  - {row: SU-1, tag: COL-A, shape: column, description: Mezzanine Column,
     layout: {sheet: L-1, x: 0, y: 6000, elevation: 0}, grid: {x: [0, 3000, 6000], y: [0, 3000]},
     params: {size: [0.25, 4.0, 0.25]}, ref: [{sheet: L-1, grid: B2}], confidence: read, questions: []}
  - {row: SU-2, tag: PLT-1, shape: platform, description: Access Platform,
     layout: {sheet: L-1, x: 9500, y: 7500, elevation: 0}, params: {size: [3.0, 2.0, 2.0], stair: "-z"},
     ref: [{sheet: L-1, grid: C2}], confidence: read, questions: []}
  - {row: SU-3, tag: WL-1, shape: wall, description: Partition Wall,
     layout: {sheet: L-1, x: -2000, y: -4000, elevation: 0}, to: {sheet: L-1, x: 10000, y: -4000, elevation: 0},
     params: {size: [6.0, 3.0, 0.15]}, ref: [{sheet: L-1, grid: A1}], confidence: read, questions: []}
  - {row: SU-4, tag: BLDG-1, shape: building, description: Process Hall Frame, around: plant,
     params: {size: [1.0, 6.0, 1.0], bay_m: 6.0}, ref: [{sheet: L-1}], confidence: assumed, questions: []}
```

- **`shape`**: `column`, `beam`, `platform`, `wall`, `pipe_rack`, `cabinet`, `motor` or
  `building`. **`params`**: the scenery's own, `size` (metres, whatever the sheet's units) and
  the shape's few parameters (`stair`; `tiers`, `pipes`; `bay_m`, `wall_m`); check refuses one
  the shape does not take. **`tag`**: the scene id stem (`COL-A` becomes `COL_A`).
- **Position**: `layout:` as printed, at the centre of the piece's base, its `elevation` the
  floor's (`at:` in scene metres only when no sheet shows it). A building's position is not
  needed: **`around: plant`** lays it out round the plant, its columns 3 m clear of every
  equipment row's body, standing on the plant's floor; give its eave height in `size`.
- **A column grid**: one row with **`grid: {x: [...], y: [...]}`**, offsets along and up the
  sheet from the row's position, in the sheet's units: one column at every pair, ids
  `COL_A_01` ... (up the sheet, then to the right).
- **A wall line**: a `wall` row with **`to:`**, its far end as printed: panels of at most 6 m
  along the line from `layout:` to `to:`, turned along it.

Scaffold writes each piece after the equipment and counts the rows in its report (placed, or
laid out for a building round the plant). Lint warns when a surrounding stands in a component
(W217) or in a part's path above a belt (W225). Sample:
`tests/takeoffs/hall-surroundings.takeoff.yaml`.

## 6. Reading the I/O list

Every point of the list is an `io` row, in the list's order.

- **Which item.** The tag in the list (or its component column) names the equipment row.
- **Which port.** Match what the point does to the type's ports in the table: a run command is
  `run` DO and its feedback `running` DI; a valve's open command `open` DO; a control valve's
  position command `position` AO and its feedback `position_fb` AI; a transmitter's value `pv`
  AI; a cylinder's extend command `extend` DO and its limit switches `extended` and
  `retracted` DI; a photo eye `detect` DI; a tank's level switch `hi_sw` or `lo_sw` DI. A
  stand-in (`unknown`) takes the names you give; use the plain ones (`run`, `running`).
- **`signal`** is the port's kind; it must match what the list says. A mismatch is a question.
- **`plc_tag`** as printed. It must be a valid PLC name: letters, digits and `_`, members after
  `.` (`CV320.Run`), a bit as `.N` (`Line2_DI_Word.4`), a program tag as
  `Program:<name>.<tag>` (quote it in YAML). A name printed in a form that is not valid (a
  space, an abbreviation) is your best reading, `confidence: inferred`, with a question that
  quotes what the list prints. Read it the way the list names its neighbours: when the same
  item's other points are `CYL9.Ext_Cmd` and `CYL9.Ext_LS`, `CYL9 RET` reads `CYL9.Ret_LS`.
- **`range` and `units`** for an AI or AO, from the list. When the list leaves them blank, give
  none and ask (for a control valve's position, ask whether it is 0 to 100 %).

## 7. For a demo: what the drawings do not show

With no one to ask, treat the job as a demo (section 1, question 6). A conveyor line in a demo
needs parts to carry. Add a `box_emitter` at the infeed of each line's
first belt (`params: {interval_s: 4.0, parts: [{name: carton, size: [0.3, 0.3, 0.3], weight:
1.0}]}`, sized from what the line carries if anyone knows) and a `part_remover` past its last
belt's discharge (`params: {size: [0.3, 1.0, 1.0]}`). Neither is on the drawings: `confidence:
assumed`, `ref: []`, no position (layout puts them at the belt's ends), and a question saying
so. Their tags are yours: `EMT-` and `REM-` with the loop number of the belt they serve. Do not
add anything else the drawings do not show without asking.

### Confidence and questions

Every row says how sure you are:

- `read`: printed on the drawing, and you copied it.
- `inferred`: deduced from what is printed (an abbreviated tag completed, a port chosen from a
  description); always with a question.
- `assumed`: not on the drawings at all (a supply's pressure, a parts source for a demo); always
  with a question.

A row's confidence is about the row itself: that the item exists, its type and its position.
A parameter left out with a question does not lower it; a parameter you worked out does (the
row is `inferred`), and one you assumed makes it `assumed`. **Any row may carry questions**, a
`read` row too.

`questions` is a list of one-line questions for the person, quoting what the drawing prints
where it helps. An empty list when there are none. Ask rather than guess: every question is
shown to the person, in `check`'s report and as a `# QUESTION` comment in the scene.

## 8. The commands, in order

```bash
openfactory takeoff check plant.takeoff.yaml            # 1. until it reports 0 errors
openfactory takeoff scaffold plant.takeoff.yaml -o plant.yaml   # 2. the scene, laid out
openfactory review plant.takeoff.yaml plant.yaml --drawing L-310.png \
    --datum-px 120,930 --px-per-unit 0.14 --png              # 3. the person checks it
openfactory layout plant.yaml --in-place                # later: place the laid-out items again
```

1. **`takeoff check`** validates the file and lists every error and warning with its row and
   sheet, then the open questions. Fix every error and run it again. It writes nothing.
   `--strict` also fails on any open question and on a missing or stale check mark: it is the
   gate before a scene is shown to anyone. **`--mark INITIALS` is the person's**: it records
   that they checked the takeoff against the drawings at those revisions. An assistant never
   marks for them.
2. **`takeoff scaffold -o SCENE`** writes the scene skeleton and a report: every row's outcome
   (placed, assumed, laid out, stand-in, unplaced, not connected), where each position came
   from, the pipes it made from the lines, and the open questions. Exit 0 is clean, 3 means the
   scene was written with rows to resolve, 1 means nothing was written or what layout placed
   overlaps something (it lists each). Write the scene in the private project folder. A row
   reported unplaced is missing a parameter with no default: give it and scaffold again.
3. **`review TAKEOFF SCENE --drawing SHEET`** draws the scene's top view over the layout sheet
   (a PNG or an SVG with its own size) and writes a table of every takeoff row against the
   scene: present, missing, different type, on another port, or in the scene with no row; and
   for a drawn item, how far and how much turned it is from the takeoff. Give the datum's pixel
   in the picture and the pixels per sheet unit. The person reads it; see
   [the review overlay](review.md).
4. **`layout SCENE -o OUT` or `--in-place`** places again what is marked laid out, after the
   scene has changed; it writes only when told where.

## 9. What laid out means

A row with no position on any sheet is placed by `openfactory layout`: process equipment on one
line in flow order (a second branch off a junction on a line of its own in front of it; a pipe
into a tank's top routed over the tank and dropped onto it), instruments beside what they measure, conveyors end to end, devices on a
belt's rail, the rest in a row behind. Every position it gives is **marked laid out** (a
`laid_out: true` key and a `LAID OUT` comment in the scene, `laid out` in scaffold's report, a
dashed grey outline in the review).

**A laid-out position is never a dimension off a sheet.** Do not quote it as one, do not copy it
back into the takeoff as a `layout`, and do not let a reader take it for the plant's
arrangement. Its pipe lengths and heights are layout's, so its flows are not the plant's either.
When the drawing gives the position, write it in the takeoff and scaffold again; the item stops
being laid out. A person who moves a laid-out item in the editor has placed it, and the mark is
cleared. See [layout](layout.md).

## 10. Where private drawings and their scenes live

- A customer's drawings, takeoffs, scenes, reviews and screenshots live **outside this
  repository**, in the customer's private project folder.
- `review` refuses to write inside any OpenFactory checkout unless told (`--in-repo`), and
  `scaffold` refuses the repository's `scenes/` folder unless told (`--in-scenes`). Do not tell
  them to for a customer's plant.
- Nothing from a customer's drawings goes into an issue, a pull request, a commit message or a
  public page. Report a problem with the tool using the sample, or an invented plant.

## 11. What the tool does not do

- **It does not read drawings.** You read them; the tool checks what you wrote and builds from
  it. Every row is only as good as its reading, which is why a person checks the takeoff.
- **It is not safety-rated**, and models no safety function: no interlock, burner management,
  emergency stop or relief is a safety model here.
- **It does not take sequences from drawings.** Checks and stand-in programs come from the
  plant's sequence of operations, written by a person.
- **It has a fixed set of types.** Anything else is a stand-in carrying its I/O until a type
  exists.
- **It does not lay out a plant the way the site is built.** Layout places what has no drawn
  position so the scene loads and can be looked at; only the layout sheet gives the site's
  arrangement.
- **It fetches nothing.** Drawings are files you name; a URL is refused.
