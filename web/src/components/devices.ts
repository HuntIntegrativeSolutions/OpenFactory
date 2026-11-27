// Mesh builders for photo_eye, pusher, box_emitter, part_remover, and the operator devices
// (pushbutton, pilot_light, selector_switch). Origins follow PLAN §5 "behavior as built".
// Status colors are ISA-101: green while active (beam blocked, plate extending, emitter on),
// grey otherwise.
import * as THREE from "three";
import type { ComponentGeometry } from "../api";
import { ISA101 } from "../isa101";
import { PART_COLORS } from "../parts";
import { SEGMENTS } from "../segments";
import { bar, boxPiece, merged, post, type Piece } from "./detail";
import { beltNear, toLocal, toWorld } from "./neighbours";
import { overheadStand, panelPedestal, supportUnder } from "./supports";
import { NEUTRAL, asStatus, box, noShadow, num, placed, setColor, showStatus, zCylinder, type BuildContext, type Builder, type DefaultHousing, type HousingPart } from "./types";

/** Photo eye: origin at the beam midpoint; the beam spans local z. */
export const photoEye: Builder = (g, ctx) => {
  const beamLength = num(g, "beam_length", 0.5);
  const group = placed(g);
  const eye = new THREE.Group(); // heads and beam; moved along x by a misaligned fault (PLAN 2.6)
  group.add(eye);
  const heads: THREE.Object3D[] = [];
  const parts: HousingPart[] = [];
  for (const side of [-1, 1]) {
    const at: [number, number, number] = [0, 0, side * (beamLength / 2 + 0.02)];
    heads.push(box([0.05, 0.09, 0.04], NEUTRAL.frame, at));
    // each model head faces +z: the far one turns to face the beam too (PLAN 4.2)
    for (const part of ["head", "bracket"]) parts.push({ part, at, turnDeg: side < 0 ? 0 : 180 });
  }
  eye.add(...heads);
  // PLAN 4.15c: each head on a post, to the side rail of the belt it watches (the one its beam
  // crosses) or to the floor; an eye whose beam crosses no belt never reaches over to a rail
  const watches = beltNear(ctx, toWorld(g, [0, 0, 0]), 0, 0.05, g.id) !== null;
  const stands: Piece[] = [];
  for (const side of [-1, 1]) stands.push(...supportUnder(g, ctx, [0, -0.045, side * (beamLength / 2 + 0.02)], 0.025, watches));
  eye.add(...merged(stands, "brackets"));
  const beam = noShadow(asStatus(zCylinder(0.006, beamLength, ISA101.stopped)));
  beam.name = "beam";
  eye.add(beam);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, 0.1, -beamLength / 2),
    pickable: [],
    // the heads move with a misaligned fault, so a scene mesh is drawn beside them (2.15), but
    // the default model hangs in the moving group and replaces them
    defaultHousing: { model: "photo_eye", parts, parent: eye, replaces: heads },
    update(state) {
      eye.position.x = typeof state.beam_offset_m === "number" ? state.beam_offset_m : 0;
      setColor(beam, state.detect ? ISA101.running : ISA101.stopped);
      beam.scale.set(state.detect ? 2 : 1, 1, state.detect ? 2 : 1);
    },
  };
};

/**
 * Pusher: origin at the center of the retracted plate face; the plate extends along local +z. The
 * plate is painted steel at rest and status green while extending (PLAN 4.15c: never status grey,
 * which would say "stopped" on a part that is not a status); the cylinder stands on two posts to
 * the floor under its feet.
 */
export const pusher: Builder = (g, ctx) => {
  const stroke = num(g, "stroke", 0.5);
  const plateW = num(g, "plate_width", 0.3);
  const plateH = num(g, "plate_height", 0.15);
  const group = placed(g);
  const bodyLength = stroke + 0.1;
  const body = zCylinder(0.045, bodyLength, NEUTRAL.structure, [0, 0, -0.06 - bodyLength / 2]);
  group.add(body);
  const rod = zCylinder(0.012, 1, NEUTRAL.structure);
  group.add(rod);
  const plate = box([plateW, plateH, 0.02], NEUTRAL.frame, [0, 0, -0.01]);
  plate.name = "plate";
  group.add(plate);
  // the stand: a post under each foot, from the feet's underside (0.085 m below the axis) to the
  // floor, and the mounting rail the feet bolt to
  const feet = -0.085;
  const floor = ctx.floorY - g.position[1];
  const stand: Piece[] = [boxPiece([0.16, 0.012, bodyLength + 0.02], [0, feet - 0.006, -0.06 - bodyLength / 2], NEUTRAL.frame)];
  for (const z of [-0.06 - 0.05, -0.06 - bodyLength + 0.05]) stand.push(...post(0, z, feet - 0.012, floor, NEUTRAL.frame, NEUTRAL.frame, true, 0.05));
  // framing (a look, the fit) takes the cylinder and its plate, not the posts down to the floor
  group.add(...unframed(merged(stand, "stand")));
  const setStroke = (z: number) => {
    plate.position.z = z - 0.01;
    rod.scale.y = z + 0.06; // cylinder height runs along local y before the x rotation
    rod.position.z = (z - 0.06) / 2;
  };
  setStroke(0);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, plateH / 2 + 0.08, -0.1),
    pickable: [],
    housing: [body],
    defaultHousing: pusherModel(bodyLength),
    update(state) {
      setStroke(typeof state.position_m === "number" ? state.position_m : 0);
      showStatus(plate, state.extending ? ISA101.running : null);
    },
  };
};

/**
 * The pneumatic cylinder model (PLAN 4.2, `pusher` in tools/make_models.py) over the primitive
 * body's span, z -0.06 to -0.06 - bodyLength: the front cap (with the rod gland) behind the
 * retracted plate, the rear cap at the far end, the barrel between them, the tie rods from cap
 * to cap, and a mounting foot under each cap.
 */
function pusherModel(bodyLength: number): DefaultHousing {
  const front = -0.06;
  const rear = front - bodyLength + 0.04; // where the 0.04 m deep rear cap starts
  return {
    model: "pusher",
    parts: [
      { part: "front_cap", at: [0, 0, front] },
      { part: "rear_cap", at: [0, 0, rear] },
      { part: "barrel", at: [0, 0, front - 0.04], scale: [1, 1, bodyLength - 0.08] },
      { part: "tie_rods", at: [0, 0, front], scale: [1, 1, bodyLength] },
      { part: "foot", at: [0, 0, front] },
      { part: "foot", at: [0, 0, front - bodyLength], scale: [1, 1, -1] }, // toward the front
    ],
  };
}

/**
 * Box emitter (PLAN 4.15c): origin at the spawn point. An infeed hopper over it, where parts come
 * from: a square chute just above the tallest part with a flared mouth, in sheet steel, on four
 * legs to the floor that stand outside the belt's rails (or at the hopper's corners with no belt
 * under it). No status colour: what an emitter does is seen in the parts it makes.
 */
export const boxEmitter: Builder = (g, ctx) => {
  const parts = (g.parts as { size: number[] }[] | undefined) ?? [];
  const max = [0, 1, 2].map((i) => Math.max(0.2, ...parts.map((p) => p.size[i] ?? 0)));
  const group = placed(g);
  const hx = (max[0] * 1.2) / 2;
  const hz = (max[2] * 1.2) / 2;
  const bottom = max[1] / 2 + 0.03; // just over the tallest part's top
  const wall = 0.14;
  const flare = 0.1;
  const t = 0.008;
  const sheet = NEUTRAL.structure;
  const pieces: Piece[] = [];
  const top = bottom + wall;
  for (const s of [-1, 1]) {
    pieces.push(boxPiece([t, wall, 2 * hz], [s * hx, bottom + wall / 2, 0], sheet)); // the chute's sides
    pieces.push(boxPiece([2 * hx, wall, t], [0, bottom + wall / 2, s * hz], sheet));
    // the mouth: each side leans out 35 degrees
    const lean = THREE.MathUtils.degToRad(35);
    const run = flare * Math.sin(lean);
    pieces.push({ shape: "box", size: [t, flare, 2 * (hz + run)], at: [s * (hx + run / 2), top + (flare * Math.cos(lean)) / 2, 0], color: sheet, tilt: s * -lean });
    pieces.push({ shape: "box", size: [t, flare, 2 * (hx + run)], at: [0, top + (flare * Math.cos(lean)) / 2, s * (hz + run / 2)], color: sheet, tilt: s * lean, yaw: Math.PI / 2 });
  }
  // the legs: outside the rails of the belt under it, braced to the chute; else at its corners
  const floor = ctx.floorY - g.position[1];
  const near = beltNear(ctx, toWorld(g, [0, 0, 0]), 0, 0.3, g.id);
  for (const s of [-1, 1]) {
    for (const x of [-hx, hx]) {
      let leg: [number, number, number] = [x, 0, s * hz];
      if (near) {
        const w = toWorld(g, [x, 0, 0]);
        const b = toLocal(near.belt, w);
        const out = toWorld(near.belt, [b[0], 0, s * (near.width / 2 + 0.07)]);
        leg = toLocal(g, [out[0], 0, out[2]]);
        pieces.push(bar([leg[0], bottom + 0.02, leg[2]], [x, bottom + 0.02, s * hz], 0.03, 0.03, NEUTRAL.frame));
      }
      pieces.push(...post(leg[0], leg[2], bottom + 0.035, floor, NEUTRAL.frame, NEUTRAL.frame, true, 0.035));
    }
  }
  const hopper = merged(pieces, "hopper");
  group.add(...hopper);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, top + flare + 0.05, 0),
    pickable: [],
    update() {},
  };
};

/**
 * Part remover (PLAN 4.15c): origin at the centre of its volume. A discharge chute through it: a
 * trough sloping down 30 degrees away from the belt that feeds it (from the belt's end or side),
 * starting just under the belt's top, on legs to the floor. No status colour.
 */
export const partRemover: Builder = (g, ctx) => {
  const size = (g.size as number[] | undefined) ?? [0.3, 0.3, 0.3];
  const group = placed(g);
  const centre = toWorld(g, [0, 0, 0]);
  // which way the chute falls (local x, z): away from the belt near it
  let dir: [number, number] = [1, 0];
  let topY = size[1] / 2 - 0.05;
  let width = Math.min(size[2], 0.7);
  const near = beltNear(ctx, centre, 0.6, 0.6, g.id);
  if (near) {
    const length = typeof near.belt.length === "number" ? near.belt.length : 1;
    const beyond = near.local[0] > length - 0.05 ? 1 : near.local[0] < 0.05 ? -1 : 0;
    // off the end: along the belt's flow; beside it: out across it
    const along: [number, number, number] = beyond !== 0 ? [beyond, 0, 0] : [0, 0, near.side];
    const a = toWorld(near.belt, [0, 0, 0]);
    const b = toWorld(near.belt, along);
    const local = toLocal(g, [centre[0] + (b[0] - a[0]), 0, centre[2] + (b[2] - a[2])]);
    dir = [local[0], local[2]];
    topY = near.top - 0.06 - g.position[1];
    width = Math.min(beyond !== 0 ? near.width + 0.1 : Math.max(size[0], size[2]), 0.8);
  }
  const yaw = Math.atan2(-dir[1], dir[0]);
  const run = Math.max(0.25, Math.abs(dir[0]) > 0.5 ? size[0] : size[2]);
  const slope = THREE.MathUtils.degToRad(30);
  const drop = run * Math.tan(slope);
  const t = 0.008;
  // in the chute's frame: x along its fall, z across; turned by `yaw` into the remover's
  const turn = (x: number, y: number, z: number): [number, number, number] => [x * Math.cos(yaw) + z * Math.sin(yaw), y, -x * Math.sin(yaw) + z * Math.cos(yaw)];
  const mid = topY - drop / 2;
  const pieces: Piece[] = [
    { shape: "box", size: [run / Math.cos(slope), t, width], at: turn(0, mid, 0), color: NEUTRAL.structure, tilt: -slope, yaw },
  ];
  for (const s of [-1, 1]) {
    pieces.push({ shape: "box", size: [run / Math.cos(slope), 0.1, t], at: turn(0, mid + 0.05, s * width / 2), color: NEUTRAL.structure, tilt: -slope, yaw });
  }
  const floor = ctx.floorY - g.position[1];
  for (const s of [-1, 1]) {
    for (const along of [-run / 2 + 0.03, run / 2 - 0.03]) {
      const p = turn(along, 0, s * (width / 2 - 0.02));
      const under = topY - (along + run / 2) * Math.tan(slope) - 0.01;
      pieces.push(...post(p[0], p[2], under, floor, NEUTRAL.frame, NEUTRAL.frame, true, 0.03));
    }
  }
  group.add(...merged(pieces, "chute"));
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, Math.max(size[1] / 2, topY) + 0.05, 0),
    pickable: [],
    update() {},
  };
};

const LAMP: Record<string, number> = {
  green: ISA101.running,
  red: ISA101.alarmHigh,
  amber: ISA101.alarmMedium,
  white: ISA101.normalText,
  blue: ISA101.highlight,
  black: 0x111827,
};

/** A lamp lens: a status mesh (PLAN 4.14), drawn at its color's exact hex. */
function lens(color: number): THREE.Mesh<THREE.CylinderGeometry, THREE.MeshBasicMaterial> {
  return asStatus(zCylinder(0.03, 0.025, color));
}

/**
 * An unlit lamp's lens (PLAN 4.14): a fifth of its lit color in linear light, so it reads as dark
 * glass of that color and never as a status color itself. One rule for every lamp color:
 * unlit = sRGB(0.2 x linear(lit)) per channel (three converts the sRGB hex to linear and back);
 * docs/components.md, "Status colors", lists the result for each color.
 */
export function dimmed(color: number): number {
  return new THREE.Color(color).multiplyScalar(0.2).getHex();
}

/** Marks a panel device's pedestal as not framed by the camera (framing.ts). */
function unframed(meshes: THREE.Mesh[]): THREE.Mesh[] {
  for (const m of meshes) m.userData.unframed = true;
  return meshes;
}

/** Pushbutton: origin at the button face center, facing local +z. Click to press. */
export const pushbutton: Builder = (g, ctx) => {
  const group = placed(g);
  const plate = box([0.08, 0.08, 0.02], NEUTRAL.frame, [0, 0, -0.03]);
  group.add(plate, ...unframed(merged(panelPedestal(g, ctx, -0.04, -0.04), "pedestal"))); // PLAN 4.15c
  const color = LAMP[String(g.color ?? "green")] ?? ISA101.running;
  // a lit (shaded) cap at rest; pressed, it shows its color exactly as a status (PLAN 4.14)
  const cap = zCylinder(0.03, 0.025, color);
  cap.position.z = -0.0125;
  group.add(cap);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, 0.07, 0),
    pickable: [cap],
    housing: [plate],
    // the enclosure and guard collar (PLAN 4.2); the cap, which shows the color and moves, stays
    defaultHousing: { model: "pushbutton", parts: [{ part: "panel", at: [0, 0, 0] }] },
    update(state) {
      // a pressed button is a status indication: lit at its exact color, unlit and not tone
      // mapped, at every quality level (PLAN 4.14, ruled 2026-11-12); 7.5 mm of travel as well
      showStatus(cap, state.pressed ? color : null);
      cap.position.z = state.pressed ? -0.02 : -0.0125;
    },
  };
};

/** Pilot light: origin at the lens center; lit while `on`. */
export const pilotLight: Builder = (g, ctx) => {
  const group = placed(g);
  const plate = box([0.08, 0.08, 0.02], NEUTRAL.frame, [0, 0, -0.03]);
  group.add(plate, ...unframed(merged(panelPedestal(g, ctx, -0.04, -0.04), "pedestal"))); // PLAN 4.15c
  const lit = LAMP[String(g.color ?? "green")] ?? ISA101.running;
  const lamp = lens(lit);
  setColor(lamp, dimmed(lit));
  lamp.position.z = -0.0125;
  group.add(lamp);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, 0.07, 0),
    pickable: [],
    housing: [plate],
    // the enclosure and bezel ring (PLAN 4.2); the lens, which lights, stays a primitive
    defaultHousing: { model: "pilot_light", parts: [{ part: "panel", at: [0, 0, 0] }] },
    update(state) {
      setColor(lamp, state.lit ? lit : dimmed(lit));
    },
  };
};

const DIGIT_W = 0.024;
const DIGIT_H = 0.04;
const SEG_T = 0.004;
const SEGMENT_OFF = 0x2b2f36;

/** Split a display text such as " 4.2" into one cell per digit: its character and its point. */
export function displayCells(text: string, digits: number): { ch: string; dot: boolean }[] {
  const cells: { ch: string; dot: boolean }[] = [];
  for (const ch of text) {
    if (ch === "." && cells.length) cells[cells.length - 1].dot = true;
    else cells.push({ ch, dot: false });
  }
  while (cells.length < digits) cells.unshift({ ch: " ", dot: false });
  return cells.slice(-digits);
}

/** Counter display: origin at the display face centre, facing local +z; seven-segment digits. */
export const counterDisplay: Builder = (g, ctx) => {
  const digits = Math.max(1, Math.round(num(g, "digits", 4)));
  const on = LAMP[String(g.color ?? "red")] ?? ISA101.alarmHigh;
  const group = placed(g);
  const pitch = DIGIT_W + 0.012;
  const width = digits * pitch + 0.02;
  const plate = box([width, DIGIT_H + 0.03, 0.02], NEUTRAL.frame, [0, 0, -0.011]);
  group.add(plate, ...unframed(merged(panelPedestal(g, ctx, -(DIGIT_H + 0.03) / 2, -0.021), "pedestal"))); // PLAN 4.15c
  const at: Record<string, [number, number, number]> = {
    a: [0, DIGIT_H / 2, 0], b: [DIGIT_W / 2, DIGIT_H / 4, 0], c: [DIGIT_W / 2, -DIGIT_H / 4, 0],
    d: [0, -DIGIT_H / 2, 0], e: [-DIGIT_W / 2, -DIGIT_H / 4, 0], f: [-DIGIT_W / 2, DIGIT_H / 4, 0],
    g: [0, 0, 0],
  };
  const cells: { segments: Record<string, THREE.Mesh>; dot: THREE.Mesh }[] = [];
  for (let i = 0; i < digits; i++) {
    const cx = (i - (digits - 1) / 2) * pitch;
    const segments: Record<string, THREE.Mesh> = {};
    for (const [name, [x, y]] of Object.entries(at)) {
      const across = name === "a" || name === "d" || name === "g";
      const size: [number, number, number] = across
        ? [DIGIT_W, SEG_T, 0.002]
        : [SEG_T, DIGIT_H / 2, 0.002];
      const seg = asStatus(box(size, SEGMENT_OFF, [cx + x, y, 0]));
      seg.name = `digit${i}.${name}`;
      segments[name] = seg;
      group.add(seg);
    }
    const dot = asStatus(box([SEG_T, SEG_T, 0.002], SEGMENT_OFF, [cx + DIGIT_W / 2 + 0.005, -DIGIT_H / 2, 0]));
    dot.name = `digit${i}.dp`;
    group.add(dot);
    cells.push({ segments, dot });
  }
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, DIGIT_H / 2 + 0.05, 0),
    pickable: [],
    housing: [plate],
    update(state) {
      const shown = displayCells(String(state.text ?? ""), digits);
      shown.forEach((cell, i) => {
        const lit = SEGMENTS[cell.ch] ?? "";
        for (const [name, seg] of Object.entries(cells[i].segments)) {
          setColor(seg, lit.includes(name) ? on : SEGMENT_OFF);
        }
        setColor(cells[i].dot, cell.dot ? on : SEGMENT_OFF);
      });
    },
  };
};

const SELECTOR_ANGLE: Record<string, number> = { a: Math.PI / 4, center: 0, b: -Math.PI / 4 };

/** Selector switch: origin at the switch face center; the handle turns a / center / b. */
export const selectorSwitch: Builder = (g, ctx) => {
  const group = placed(g);
  const plate = box([0.08, 0.08, 0.02], NEUTRAL.frame, [0, 0, -0.03]);
  const bezel = zCylinder(0.03, 0.02, NEUTRAL.structure, [0, 0, -0.01]);
  group.add(plate, bezel, ...unframed(merged(panelPedestal(g, ctx, -0.04, -0.04), "pedestal"))); // PLAN 4.15c
  const handle = box([0.012, 0.05, 0.02], ISA101.normalText, [0, 0, 0.005]);
  group.add(handle);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, 0.07, 0),
    pickable: [handle],
    housing: [plate, bezel],
    // the enclosure, bezel and index marks (PLAN 4.2); the handle, which turns, stays a primitive
    defaultHousing: { model: "selector_switch", parts: [{ part: "panel", at: [0, 0, 0] }] },
    update(state) {
      handle.rotation.z = SELECTOR_ANGLE[String(state.position ?? "a")] ?? 0;
    },
  };
};

/** Any type without a builder still renders, as a grey box at its origin (PLAN G4). */
export const fallback: Builder = (g: ComponentGeometry) => {
  const group = placed(g);
  const marker = asStatus(box([0.15, 0.15, 0.15], ISA101.stopped));
  group.add(marker);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, 0.12, 0),
    pickable: [],
    housing: [marker],
    update() {},
  };
};

/**
 * Stopper: origin at the center of the blade's upstream face at belt-top height; the blade spans
 * local z and rises to `height` above the belt with the core's raised fraction. ISA-101: green
 * while raised or rising, grey when lowered.
 */
export const stopper: Builder = (g, ctx) => {
  const width = num(g, "width", 0.5);
  const height = num(g, "height", 0.05);
  const thickness = num(g, "thickness", 0.02);
  const group = placed(g);
  // PLAN 4.15c: painted steel when lowered, status green while raised or rising (never status grey)
  const blade = box([thickness, height, width], NEUTRAL.frame, [thickness / 2, -height / 2, 0]);
  blade.name = "blade";
  group.add(blade);
  // actuator housing under the belt, so a lowered stopper is still visible
  const actuator = box([0.08, 0.06, 0.12], NEUTRAL.structure, [thickness / 2, -0.11, 0]);
  group.add(actuator);
  // its mounting: a cross plate under the belt from rail to rail, the actuator's flange bolted to
  // it (the flange's top at 0.08 m below the belt, the rails' underside at 0.07 m)
  const near = beltNear(ctx, toWorld(g, [0, 0, 0]), 0, 0.05, g.id);
  const span = (near ? near.width : width) + 0.06;
  group.add(...merged([boxPiece([0.1, 0.01, span], [thickness / 2, -0.075, 0], NEUTRAL.frame)], "mount"));
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, height + 0.08, -width / 2),
    pickable: [],
    housing: [actuator],
    // the actuator model (PLAN 4.2) where the primitive box hangs; the blade stays a primitive
    defaultHousing: { model: "stopper", parts: [{ part: "actuator", at: [thickness / 2, -0.11, 0] }] },
    update(state) {
      const raised = typeof state.position === "number" ? state.position : 0;
      blade.position.y = height * raised - height / 2;
      showStatus(blade, state.raising || raised > 0 ? ISA101.running : null);
    },
  };
};

/**
 * Diverter arm: origin at the pivot at belt-top height. At rest the arm lies along local +x and it
 * swings toward local +z by the core's angle_deg (positive swing_deg). ISA-101: green while
 * extending or out, grey retracted.
 */
export const diverterArm: Builder = (g) => {
  const length = num(g, "length", 0.8);
  const height = num(g, "height", 0.15);
  const clearance = num(g, "clearance", 0.005);
  const thickness = num(g, "thickness", 0.02);
  const group = placed(g);
  const pivot = zCylinder(0.03, 0.06, NEUTRAL.structure, [0, height + 0.03, 0]).rotateX(Math.PI / 2);
  group.add(pivot);
  const swing = new THREE.Group();
  swing.name = "arm";
  group.add(swing);
  const paddle = asStatus(box([length, height - clearance, thickness], ISA101.stopped, [length / 2, clearance + (height - clearance) / 2, 0]));
  paddle.name = "paddle";
  swing.add(paddle);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, height + 0.12, 0),
    pickable: [],
    housing: [pivot],
    // the drive model (PLAN 4.2) on the pivot axis, from the paddle's top up; the arm swings
    defaultHousing: { model: "diverter_arm", parts: [{ part: "drive", at: [0, height, 0] }] },
    update(state) {
      const angle = typeof state.angle_deg === "number" ? state.angle_deg : 0;
      swing.rotation.y = -THREE.MathUtils.degToRad(angle); // local +x turned toward +z
      setColor(paddle, state.extending || angle !== 0 ? ISA101.running : ISA101.stopped);
    },
  };
};

/**
 * Pick and place: origin at the bottom centre of the raised gripper pad over the pick point. A
 * gantry beam spans the traverse along local +x on two portal frames; the carriage moves with the
 * core's x_m and the pad drops by y_m. ISA-101: the pad is green while gripping, grey otherwise.
 */
export const pickAndPlace: Builder = (g, ctx) => {
  const travel = num(g, "travel", 1);
  const grip = (g.grip_size as number[] | undefined) ?? [0.25, 0.05, 0.25];
  const beamY = 0.35;
  const group = placed(g);
  const frame = [box([travel + 0.6, 0.06, 0.08], NEUTRAL.frame, [travel / 2, beamY, 0])];
  const legH = g.position[1] + beamY - ctx.floorY;
  for (const x of [-0.3, travel + 0.3]) {
    frame.push(box([0.06, 0.06, 0.9], NEUTRAL.frame, [x, beamY, 0]));
    for (const z of [-0.42, 0.42]) frame.push(box([0.06, legH, 0.06], NEUTRAL.frame, [x, beamY - legH / 2, z]));
  }
  group.add(...frame);
  const carriage = new THREE.Group();
  carriage.name = "carriage";
  group.add(carriage);
  carriage.add(box([0.14, 0.1, 0.14], NEUTRAL.structure, [0, beamY - 0.06, 0]));
  const rod = box([0.03, 1, 0.03], NEUTRAL.structure);
  carriage.add(rod);
  const pad = asStatus(box([grip[0], grip[1], grip[2]], ISA101.stopped));
  pad.name = "pad";
  carriage.add(pad);
  const setPose = (x: number, y: number) => {
    carriage.position.x = x;
    pad.position.y = -y + grip[1] / 2;
    const top = beamY - 0.11;
    const bottom = -y + grip[1];
    rod.scale.y = Math.max(0.01, top - bottom);
    rod.position.y = (top + bottom) / 2;
  };
  setPose(0, 0);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(travel / 2, beamY + 0.1, 0),
    pickable: [],
    housing: frame,
    update(state) {
      setPose(typeof state.x_m === "number" ? state.x_m : 0, typeof state.y_m === "number" ? state.y_m : 0);
      setColor(pad, state.gripping ? ISA101.running : ISA101.stopped);
    },
  };
};

/**
 * Distance sensor: origin at the sensor face. The beam runs along local +z (axis "+z") or straight
 * down (axis "-y") and is drawn to the core's measured distance_m. ISA-101: green while a part is
 * in range, grey when the beam is clear. The reading is core-only (no physics body, PLAN §3.3).
 */
export const distanceSensor: Builder = (g, ctx) => sensorBody(g, ctx, 0.06);

/**
 * The sensor body and beam a distance sensor, a colour sensor and a code reader share, and its
 * stand (PLAN 4.15c): looking down (axis -y), a post on the side rail of the belt below and an arm
 * over to the body, whose top is `top` (local y); looking across (+z), a post under the body to the
 * belt's rail or the floor. A lens on the face the beam leaves.
 */
function sensorBody(g: ComponentGeometry, ctx: BuildContext, top: number): ReturnType<Builder> {
  const reach = num(g, "beam_length", 1);
  const down = g.axis === "-y";
  const group = placed(g);
  const housing = box([0.06, 0.06, 0.06], NEUTRAL.frame, down ? [0, 0.03, 0] : [0, 0, -0.03]);
  group.add(housing);
  const lensAt: [number, number, number] = down ? [0, -0.002, 0] : [0, 0, 0.002];
  const lensPiece: Piece = { shape: down ? "ycyl" : "zcyl", size: [0.016, 0.004, 0.016], at: lensAt, color: NEUTRAL.slat };
  const stand = down ? overheadStand(g, ctx, top) : supportUnder(g, ctx, [0, -0.03, -0.03]);
  group.add(...merged([lensPiece, ...stand], "stand"));
  const beam = noShadow(asStatus(zCylinder(0.005, 1, ISA101.stopped)));
  beam.name = "beam";
  const aim = new THREE.Group(); // beam along local +z, or turned to point down
  if (down) aim.rotation.x = Math.PI / 2;
  aim.add(beam);
  group.add(aim);
  const setLength = (d: number) => {
    const length = Math.max(0.001, d);
    beam.scale.y = length; // cylinder height runs along local y before its x rotation
    beam.position.z = length / 2;
  };
  setLength(reach);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, 0.1, 0),
    pickable: [],
    housing: [housing],
    update(state) {
      setLength(typeof state.distance_m === "number" ? state.distance_m : reach);
      setColor(beam, state.target ? ISA101.running : ISA101.stopped);
    },
  };
};

/**
 * Color sensor (PLAN 2.7): the distance sensor's housing and beam, drawn to where the beam stops,
 * with a swatch of the taught color on top. ISA-101: the beam is green while the taught color is
 * seen (match), grey otherwise.
 */
export const colorSensor: Builder = (g, ctx) => {
  const view = sensorBody(g, ctx, g.axis === "-y" ? 0.072 : 0.06);
  const down = g.axis === "-y";
  const tone = PART_COLORS[String(g.teach)] ?? NEUTRAL.frame;
  const swatch = box([0.04, 0.012, 0.04], tone, down ? [0, 0.066, 0] : [0, 0.036, -0.03]);
  swatch.name = "teach";
  view.object.add(swatch);
  return {
    ...view,
    update(state) {
      view.update({ ...state, target: Boolean(state.match) });
    },
  };
};

/**
 * Code reader (PLAN 5.10): the distance sensor's beam from a reader head with a dark window. ISA-101:
 * the beam is green while it reads a code, alarm yellow on a no-read, grey with nothing in its field.
 */
export const codeReader: Builder = (g, ctx) => {
  const view = sensorBody(g, ctx, g.axis === "-y" ? 0.11 : 0.06);
  const down = g.axis === "-y";
  const head = box([0.12, 0.05, 0.08], NEUTRAL.structure, down ? [0, 0.085, 0] : [0, 0, -0.085]);
  head.name = "head";
  const window = box([0.06, 0.004, 0.04], NEUTRAL.slat, down ? [0, 0.059, 0] : [0, 0, -0.058]);
  if (!down) window.rotation.x = Math.PI / 2;
  view.object.add(head, window);
  const beam = view.object.getObjectByName("beam") as THREE.Mesh;
  return {
    ...view,
    housing: [...(view.housing ?? []), head],
    update(state) {
      view.update(state);
      setColor(beam, state.reading ? ISA101.running : state.no_read ? ISA101.alarmMedium : ISA101.stopped);
    },
  };
};

/**
 * Scale (PLAN 5.10): origin at the centre of the platform's top. The platform under the belt it
 * weighs (a plate `length` by `width`, just below the belt's underside) on four load cells. No
 * status colour: what it weighs is its reading.
 */
export const scale: Builder = (g) => {
  const group = placed(g);
  const length = num(g, "length", 0.6);
  const width = num(g, "width", 0.5);
  const plate = box([length, 0.02, width + 0.06], NEUTRAL.frame, [0, -0.13, 0]);
  plate.name = "platform";
  group.add(plate);
  for (const x of [-1, 1]) {
    for (const z of [-1, 1]) {
      group.add(box([0.06, 0.05, 0.06], NEUTRAL.structure, [x * (length / 2 - 0.05), -0.165, z * (width / 2 - 0.02)]));
    }
  }
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, -0.2, width / 2 + 0.1),
    pickable: [],
    housing: [plate],
    update() {},
  };
};

/** The `#rrggbb` colour of a scenery body as a number; the neutral grey for anything else. */
export function sceneryColor(value: unknown): number {
  return typeof value === "string" && /^#[0-9a-fA-F]{6}$/.test(value) ? parseInt(value.slice(1), 16) : 0x8b939c;
}

/**
 * Scenery (PLAN 5.2c): a box of `size` [x, y, z] in `color`, origin at its centre; no I/O, no
 * physics (physics.ts makes no collider for it, so parts pass through). A `mesh` replaces the
 * box, its housing, as for any component (PLAN 2.15).
 */
export const scenery: Builder = (g) => {
  const group = placed(g);
  const s = Array.isArray(g.size) && g.size.length === 3 ? (g.size as number[]) : [1, 1, 1];
  const body = box([s[0], s[1], s[2]], sceneryColor(g.color));
  group.add(body);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, s[1] / 2 + 0.1, 0),
    pickable: [],
    housing: [body],
    update() {},
  };
};
