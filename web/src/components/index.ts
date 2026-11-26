// Mesh builder registry: scene `type` -> builder (PLAN §5). Unknown types get a grey fallback box,
// so any valid scene renders with no scene-specific code (PLAN G4).
import { isSurrounding, surrounding } from "../surroundings";
import { BELT_TYPES, type ComponentGeometry } from "../api";
import { beltConveyor, lift, rollerConveyor, turntable } from "./conveyor";
import {
  boxEmitter,
  distanceSensor,
  colorSensor,
  codeReader,
  counterDisplay,
  diverterArm,
  fallback,
  partRemover,
  photoEye,
  pickAndPlace,
  pilotLight,
  pushbutton,
  pusher,
  scale,
  scenery,
  selectorSwitch,
  stopper,
} from "./devices";
import { airInlet, airJunction, airOutlet, burner, damper, duct, fan } from "./air";
import { bin, bucketElevator, bulkBelt, bulkDischarge, bulkSupply, dryer, rotaryAirlock, screwConveyor, slideGate } from "./bulk";
import { agitator, checkValve, drain, filter, heatExchanger, heater, junction, pipe, pump, reliefValve, supply, tank, transmitter, valveControl, valveOnoff, vfdMotor } from "./process";
import type { BuildContext, Builder, ComponentView } from "./types";

export const BUILDERS: Record<string, Builder> = {
  belt_conveyor: beltConveyor,
  roller_conveyor: rollerConveyor,
  photo_eye: photoEye,
  pusher,
  box_emitter: boxEmitter,
  part_remover: partRemover,
  pushbutton,
  pilot_light: pilotLight,
  selector_switch: selectorSwitch,
  stopper,
  turntable,
  lift,
  diverter_arm: diverterArm,
  pick_and_place: pickAndPlace,
  distance_sensor: distanceSensor,
  color_sensor: colorSensor,
  code_reader: codeReader,
  scale,
  counter_display: counterDisplay,
  tank,
  supply,
  drain,
  junction,
  pipe,
  valve_onoff: valveOnoff,
  valve_control: valveControl,
  pump,
  heater,
  check_valve: checkValve,
  relief_valve: reliefValve,
  filter,
  agitator,
  heat_exchanger: heatExchanger,
  air_inlet: airInlet,
  air_outlet: airOutlet,
  air_junction: airJunction,
  duct,
  fan,
  burner,
  damper,
  transmitter,
  vfd_motor: vfdMotor,
  bin,
  bulk_supply: bulkSupply,
  bulk_discharge: bulkDischarge,
  rotary_airlock: rotaryAirlock,
  screw_conveyor: screwConveyor,
  slide_gate: slideGate,
  bucket_elevator: bucketElevator,
  bulk_belt: bulkBelt,
  dryer,
  scenery,
};

export function buildComponent(g: ComponentGeometry, ctx: BuildContext): ComponentView {
  if (isSurrounding(g)) return surrounding(g, ctx); // PLAN 5.11: drawn as instances
  return (BUILDERS[g.type] ?? fallback)(g, ctx);
}

/**
 * How far below its origin each process type is drawn (PLAN 3.2): supply and drain stubs hang
 * 0.3 m below their connection point, a pump's base 0.17 m below its centre; the rest stand on
 * their origin (a tank's bottom, a drive cabinet's base).
 */
const PROCESS_DEPTH: Record<string, number> = {
  tank: 0, supply: 0.3, drain: 0.3, junction: 0, pump: 0.17, valve_onoff: 0, valve_control: 0,
  heater: 0, transmitter: 0, vfd_motor: 0, heat_exchanger: 0,
  // PLAN 5.9: valves and the filter about their bodies, an agitator in its tank
  check_valve: 0, relief_valve: 0, filter: 0.2, agitator: 0,
  // the air network (PLAN 5.8b): hoods, plenums, fans and dampers are drawn about their centres
  air_inlet: 0.25, air_outlet: 0.25, air_junction: 0.2, fan: 0.35, damper: 0, duct: 0, burner: 0.3,
  // bulk solids (PLAN 5.7a): a bin stands on its outlet, a discharge's stub hangs 0.4 m
  bin: 0, bulk_supply: 0, bulk_discharge: 0.4, rotary_airlock: 0, screw_conveyor: 0, slide_gate: 0,
  bucket_elevator: 0.3, bulk_belt: 0.1, dryer: 0.75,
};

/**
 * Floor height for a scene: 0.75 m below its lowest conveyor top (or component origin), or under
 * the lowest process component if that is lower: tanks stand on the floor and a raised one on
 * legs, and nothing of a process plant is drawn below it (PLAN 3.2).
 */
export function floorFor(components: ComponentGeometry[]): number {
  // surroundings (PLAN 5.11) stand on the floor the plant sets; they never move it
  const plant = components.filter((c) => !isSurrounding(c));
  if (!plant.length && components.length) return Math.min(...components.map((c) => c.position[1]));
  components = plant;
  const tops = components.filter((c) => BELT_TYPES.has(c.type) || c.type === "turntable" || c.type === "lift").map((c) => c.position[1]);
  const process = components.filter((c) => c.type in PROCESS_DEPTH).map((c) => c.position[1] - PROCESS_DEPTH[c.type]);
  if (process.length && !tops.length) return Math.min(...process);
  const ys = tops.length ? tops : components.map((c) => c.position[1]);
  const floor = Math.min(0, ...ys) - 0.75;
  return process.length ? Math.min(floor, ...process) : floor;
}

export type { BuildContext, ComponentView } from "./types";
