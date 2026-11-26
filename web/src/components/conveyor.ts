// belt_conveyor and roller_conveyor meshes (PLAN §5). Origin: center of the infeed end at belt-top height; flow is
// local +x. Two belt views (PLAN 4.15b, docs/look.md): in the status view the belt surface shows
// status, running green, stopped grey (ISA-101, exact and unlit), and short marks along its two
// edges move with the core's travel_m, so a running belt visibly runs and the middle of the belt
// stays its exact status colour; in the realistic view the belt is dark lit rubber with marks
// across it, and its status shows on a lamp at the drive. A motor and gearbox at the discharge end
// and guard rails along the sides (PLAN 4.15c) are merged detail (detail.ts).
// The mesh is always drawn at the scene position ("home"); viewer physics (PLAN 1.12) moves its
// own kinematic body, never this mesh.
import * as THREE from "three";
import type { ComponentGeometry } from "../api";
import type { BeltView } from "../beltview";
import { ISA101 } from "../isa101";
import { boxPiece, merged, type Piece } from "./detail";
import { driveSide, hasDrive, sideStretches } from "./neighbours";
import { NEUTRAL, asStatus, box, noShadow, num, placed, setColor, showStatus, zCylinder, type BuildContext, type Builder, type DefaultHousing, type HousingPart } from "./types";

const BELT_T = 0.02;
const RAIL_H = 0.08;
const SLAT_PITCH = 0.25;

/** A belt's rubber in the realistic view: dark grey-black, matt (docs/look.md). */
const RUBBER = 0x25282c;
/** Marks across the rubber in the realistic view (belt joints), lighter than the rubber. */
const RUBBER_MARK = 0x4b5563;
/** The status view's edge marks: this deep (across the belt) and this far in from each edge. */
const EDGE_MARK_W = 0.03;
const EDGE_MARK_IN = 0.006;

/**
 * A belt's surface (PLAN 4.15b): the belt, its two sets of marks (one per view, one instanced mesh
 * each, so one draw call whichever is shown), placed from `x0` along local +x, and how to show a
 * view and a state.
 */
function beltSurface(length: number, width: number, x0: number) {
  const belt = box([length, BELT_T, width], RUBBER, [x0 + length / 2, -BELT_T / 2, 0]);
  belt.material.roughness = 0.9;
  belt.material.metalness = 0;
  belt.name = "belt";
  const count = Math.max(1, Math.floor(length / SLAT_PITCH));
  const edge = new THREE.InstancedMesh(
    new THREE.BoxGeometry(0.015, 0.003, EDGE_MARK_W),
    new THREE.MeshStandardMaterial({ color: NEUTRAL.slat, roughness: 0.7, metalness: 0.1 }),
    count * 2,
  );
  edge.name = "edge marks";
  const rubber = new THREE.InstancedMesh(
    new THREE.BoxGeometry(0.012, 0.002, width * 0.96),
    new THREE.MeshStandardMaterial({ color: RUBBER_MARK, roughness: 0.9, metalness: 0 }),
    count,
  );
  rubber.name = "rubber marks";
  const at = new THREE.Matrix4();
  const edgeZ = width / 2 - EDGE_MARK_IN - EDGE_MARK_W / 2;
  /** Put the marks `travel` m along: the core's travel_m, folded into one pitch. */
  const place = (travel: number) => {
    const phase = ((travel % SLAT_PITCH) + SLAT_PITCH) % SLAT_PITCH;
    for (let i = 0; i < count; i++) {
      const x = x0 + ((i * SLAT_PITCH + phase) % (count * SLAT_PITCH));
      edge.setMatrixAt(2 * i, at.makeTranslation(x, 0.0015, edgeZ));
      edge.setMatrixAt(2 * i + 1, at.makeTranslation(x, 0.0015, -edgeZ));
      rubber.setMatrixAt(i, at.makeTranslation(x, 0.001, 0));
    }
    edge.instanceMatrix.needsUpdate = true;
    rubber.instanceMatrix.needsUpdate = true;
    edge.computeBoundingSphere(); // three culls an instanced mesh by the instances' bounds
    rubber.computeBoundingSphere();
  };
  place(0);
  /** Show a view and a state: the status view's belt in its status colour, else lit rubber. */
  const show = (view: BeltView, running: boolean) => {
    const status = view === "status";
    showStatus(belt, status ? (running ? ISA101.running : ISA101.stopped) : null);
    belt.userData.status = status; // lighting.ts: a status surface takes no shadow, rubber does
    belt.receiveShadow = !status;
    edge.visible = status;
    rubber.visible = !status;
  };
  return { belt, marks: [edge, rubber] as THREE.InstancedMesh[], place, show };
}

/**
 * The status lamp at a belt's drive (PLAN 4.15b): shown in the realistic view only, where it
 * carries the belt's status (exact and unlit); the status view shows it on the belt itself.
 */
function driveLamp(at: [number, number, number]): THREE.Mesh<THREE.CylinderGeometry, THREE.MeshBasicMaterial> {
  const lamp = asStatus(new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.014, 16), new THREE.MeshStandardMaterial({ color: ISA101.stopped })));
  lamp.name = "drive lamp";
  lamp.position.set(...at);
  return lamp;
}

/**
 * A conveyor's drive (PLAN 4.15c): a gearbox bolted to the frame's outer face at the discharge
 * drum, a motor along the frame behind it with its fan cowl and terminal box, all in the frame's
 * neutrals. Returns the pieces and where the status lamp sits (on the terminal box).
 */
function drivePieces(length: number, width: number, side: number): { pieces: Piece[]; lamp: [number, number, number] } {
  const face = width / 2 + 0.03; // the side rail's outer face
  const gz = side * (face + 0.05);
  const y = -0.045; // the drum's axis
  const pieces: Piece[] = [
    boxPiece([0.13, 0.14, 0.1], [length, y, gz], NEUTRAL.frame), // gearbox
    { shape: "zcyl", size: [0.02, 0.012, 0.02], at: [length, y, side * (face + 0.106)], color: NEUTRAL.slat }, // output cap
    { shape: "xcyl", size: [0.055, 0.2, 0.055], at: [length - 0.165, y, gz], color: NEUTRAL.structure }, // motor
    { shape: "xcyl", size: [0.05, 0.05, 0.05], at: [length - 0.29, y, gz], color: NEUTRAL.slat }, // fan cowl
    boxPiece([0.07, 0.03, 0.06], [length - 0.15, y + 0.07, gz], NEUTRAL.frame), // terminal box
  ];
  return { pieces, lamp: [length - 0.15, y + 0.092, gz] };
}

/**
 * Guard rails along a belt's two sides (PLAN 4.15c): a flat bar over each edge on short posts
 * from the side rail, broken wherever another component acts on that side (neighbours.ts
 * sideStretches), so a pushed or merging part never meets a rail.
 */
/** Where a belt's guard rails run on each side (local x from, to), between the gaps (PLAN 4.15c). */
export function guardRuns(g: ComponentGeometry, ctx: BuildContext, length: number): Record<number, [number, number][]> {
  const gaps = sideStretches(g, ctx);
  const out: Record<number, [number, number][]> = { [-1]: [], [1]: [] };
  for (const side of [-1, 1]) {
    const cuts = gaps.filter((s) => s.side === side).map((s) => [Math.max(0, s.from), Math.min(length, s.to)] as const).filter(([a, b]) => b > a);
    cuts.sort((a, b) => a[0] - b[0]);
    let x = 0.02;
    for (const [a, b] of cuts) {
      if (a - x > 0.15) out[side].push([x, a]);
      x = Math.max(x, b);
    }
    if (length - 0.02 - x > 0.15) out[side].push([x, length - 0.02]);
  }
  return out;
}

function guardPieces(g: ComponentGeometry, ctx: BuildContext, length: number, width: number): Piece[] {
  const pieces: Piece[] = [];
  const z = width / 2 + 0.02;
  const barY = 0.065; // the bar's centre above the belt top
  const all = guardRuns(g, ctx, length);
  for (const side of [-1, 1]) {
    for (const [a, b] of all[side]) {
      pieces.push(boxPiece([b - a, 0.03, 0.008], [(a + b) / 2, barY, side * z], NEUTRAL.structure));
      const posts = Math.max(2, Math.ceil((b - a) / 1.0) + 1);
      for (let i = 0; i < posts; i++) {
        const px = a + 0.03 + ((b - a - 0.06) * i) / (posts - 1);
        pieces.push(boxPiece([0.02, barY - 0.01, 0.012], [px, 0.01 + (barY - 0.01) / 2, side * z], NEUTRAL.frame)); // rail top to bar
      }
    }
  }
  return pieces;
}

export const beltConveyor: Builder = (g, ctx) => {
  const length = num(g, "length", 1);
  const width = num(g, "width", 0.5);
  const outer = placed(g);
  // PLAN 5.10: an incline's belt, rails and drums are drawn in a frame pitched about local z,
  // `length` along the slope; its legs stand plumb from the floor under it
  const incline = THREE.MathUtils.degToRad(num(g, "incline_deg", 0));
  const group = incline ? new THREE.Group() : outer;
  if (incline) {
    group.name = "incline";
    group.rotation.z = incline;
    outer.add(group);
  }

  const surface = beltSurface(length, width, 0);
  group.add(surface.belt, ...surface.marks);
  const frame = incline ? inclineFrame(g, ctx, length, width, incline, outer) : railsAndLegs(g, ctx, length, width);
  for (const x of [0, length]) frame.push(zCylinder(0.04, width, NEUTRAL.structure, [x, -0.045, 0]));
  group.add(...frame.filter((m) => m.parent === null));

  // PLAN 4.15c: guard rails and the drive, merged per colour; the lamp for the realistic view
  const pieces: Piece[] = guardPieces(g, ctx, length, width);
  let lamp: ReturnType<typeof driveLamp> | null = null;
  if (hasDrive(g, ctx)) {
    const drive = drivePieces(length, width, driveSide(g, ctx));
    pieces.push(...drive.pieces);
    lamp = driveLamp(drive.lamp);
    group.add(lamp);
  }
  group.add(...merged(pieces, "detail"));

  const arrow = directionArrow(g, length, width);
  if (arrow) group.add(arrow.mesh);

  let beltView: BeltView = ctx.beltView ?? "status";
  let running = false;
  const show = () => {
    surface.show(beltView, running);
    if (lamp) {
      lamp.visible = beltView === "realistic";
      setColor(lamp, running ? ISA101.running : ISA101.stopped);
    }
  };
  show();

  return {
    id: g.id,
    type: g.type,
    object: outer,
    labelAnchor: new THREE.Vector3(0, 0.12, -width / 2),
    pickable: [],
    housing: frame,
    // the frame model is straight and level: an incline keeps its primitive frame
    defaultHousing: incline ? undefined : frameModel(g, ctx, length, width, true),
    update(state) {
      arrow?.update(state);
      running = Boolean(state.running);
      show();
      surface.place(typeof state.travel_m === "number" ? state.travel_m : 0);
    },
    setBeltView(view) {
      beltView = view;
      show();
    },
  };
};

const ROLLER_R = 0.025;

/**
 * Direction arrow of a bidirectional conveyor (PLAN 2.5b): a flat arrowhead above the near side
 * rail at mid-length, pointing along the flow (+x) or, while the core reports `reverse`, back
 * toward the infeed end; green while running, grey when stopped. Null for a one-way conveyor.
 */
function directionArrow(g: ComponentGeometry, length: number, width: number) {
  if (g.bidirectional !== true) return null;
  const shape = new THREE.Shape();
  shape.moveTo(0.12, 0);
  shape.lineTo(-0.08, 0.07);
  shape.lineTo(-0.04, 0);
  shape.lineTo(-0.08, -0.07);
  shape.closePath();
  // a flat decal on the belt edge: a status mesh that casts no shadow (PLAN 4.14)
  const arrow = noShadow(asStatus(new THREE.Mesh(
    new THREE.ShapeGeometry(shape),
    new THREE.MeshStandardMaterial({ color: ISA101.stopped, side: THREE.DoubleSide }),
  )));
  arrow.name = "direction";
  arrow.rotation.x = -Math.PI / 2; // lie flat, the shape's +y toward -z
  arrow.position.set(length / 2, 0.03, width / 2 + 0.015);
  return {
    mesh: arrow,
    update(state: Record<string, unknown>) {
      arrow.rotation.z = state.reverse ? Math.PI : 0;
      setColor(arrow, state.running ? ISA101.running : ISA101.stopped);
    },
  };
}

/** Where a straight conveyor's floor legs stand (local x), and how tall they are; none if 0. */
function legs(g: ComponentGeometry, ctx: BuildContext, length: number): { xs: number[]; height: number } {
  const height = g.position[1] - RAIL_H - ctx.floorY;
  return { xs: height > 0.01 ? [0.15, length - 0.15] : [], height };
}

/**
 * The conveyor frame model (PLAN 4.2, `conveyor_frame` in tools/make_models.py) fitted to this
 * conveyor: channel rails, flanges outward, over the primitive rails' span; a leg, foot and low
 * brace where each primitive leg stands; and for a belt, the end drums with their bearing blocks.
 */
function frameModel(g: ComponentGeometry, ctx: BuildContext, length: number, width: number, drums: boolean): DefaultHousing {
  const parts: HousingPart[] = [];
  const side = (s: number) => s * (width / 2 + 0.003); // the rail web, just outside the belt
  for (const s of [-1, 1]) {
    // the model's flanges point to -z: the -z rail as drawn, the +z rail mirrored
    parts.push({ part: "rail", at: [-0.04, 0, side(s)], scale: [length + 0.08, 1, s < 0 ? 1 : -1] });
  }
  const { xs, height } = legs(g, ctx, length);
  for (const x of xs) {
    for (const s of [-1, 1]) {
      const z = s * (width / 2 + 0.015);
      parts.push({ part: "leg", at: [x, -RAIL_H, z], scale: [1, height - 0.012, 1] });
      parts.push({ part: "foot", at: [x, -RAIL_H - height, z] });
    }
    parts.push({ part: "crossbar", at: [x, -RAIL_H - 0.7 * height, 0], scale: [1, 1, width + 0.03] });
  }
  if (drums) {
    for (const x of [0, length]) {
      parts.push({ part: "drum", at: [x, -0.045, 0], scale: [1, 1, width] });
      for (const s of [-1, 1]) {
        parts.push({ part: "bearing", at: [x, -0.045, s * (width / 2 + 0.05)], scale: [1, 1, s] });
      }
    }
  }
  return { model: "conveyor_frame", parts };
}

/**
 * The turntable pedestal model (PLAN 4.2, `turntable` in tools/make_models.py) over the primitive
 * pedestal's span, from under the platform to the floor: the slewing bearing under the
 * platform, the round column stretched between it and the base, and the base plate on the
 * floor. None when the turntable stands too close to the floor for a column.
 */
function pedestalModel(pedestal: number): DefaultHousing | undefined {
  if (pedestal < 0.1) return undefined;
  const top = -RAIL_H - 0.04; // the platform's underside
  return {
    model: "turntable",
    parts: [
      { part: "bearing", at: [0, top, 0] },
      { part: "column", at: [0, top - 0.03, 0], scale: [1, pedestal - 0.03 - 0.016, 1] },
      { part: "base", at: [0, top - pedestal, 0] },
    ],
  };
}

/**
 * An incline's frame (PLAN 5.10): its side rails in the pitched frame, and two pairs of plumb legs
 * from the floor to the rails' underside, added to `outer` (the level group) where they stand.
 */
function inclineFrame(g: ComponentGeometry, ctx: BuildContext, length: number, width: number, pitch: number, outer: THREE.Group): THREE.Mesh[] {
  const parts: THREE.Mesh[] = [];
  for (const side of [-1, 1]) {
    parts.push(box([length + 0.08, RAIL_H, 0.03], NEUTRAL.frame, [length / 2, -RAIL_H / 2 + 0.01, side * (width / 2 + 0.015)]));
  }
  for (const along of [0.15, length - 0.15]) {
    const x = along * Math.cos(pitch);
    const top = g.position[1] + along * Math.sin(pitch) - RAIL_H;
    const height = top - ctx.floorY;
    if (height <= 0.01) continue;
    for (const side of [-1, 1]) {
      const leg = box([0.05, height, 0.05], NEUTRAL.frame, [x, -RAIL_H + along * Math.sin(pitch) - height / 2, side * (width / 2 + 0.015)]);
      outer.add(leg);
      parts.push(leg);
    }
  }
  return parts;
}

/** Side rails and floor legs of a straight conveyor: its fixed frame (PLAN 2.15 housing). */
function railsAndLegs(g: ComponentGeometry, ctx: BuildContext, length: number, width: number): THREE.Mesh[] {
  const parts: THREE.Mesh[] = [];
  for (const side of [-1, 1]) {
    parts.push(box([length + 0.08, RAIL_H, 0.03], NEUTRAL.frame, [length / 2, -RAIL_H / 2 + 0.01, side * (width / 2 + 0.015)]));
  }
  const { xs, height: legHeight } = legs(g, ctx, length);
  for (const x of xs) {
    for (const side of [-1, 1]) {
      parts.push(box([0.05, legHeight, 0.05], NEUTRAL.frame, [x, -RAIL_H - legHeight / 2, side * (width / 2 + 0.015)]));
    }
  }
  return parts;
}

/**
 * roller_conveyor: same frame as the belt, drawn as rollers across the flow every `roller_pitch`
 * m. The rollers turn with the core's travel_m (angle = travel / radius). Status view: the rollers
 * show status, running green, stopped grey; realistic view (PLAN 4.15b): they are lit metal and
 * the status shows on the lamp at the drive.
 */
export const rollerConveyor: Builder = (g, ctx) => {
  const length = num(g, "length", 1);
  const width = num(g, "width", 0.5);
  const pitch = num(g, "roller_pitch", 0.1);
  const group = placed(g);
  const frame = railsAndLegs(g, ctx, length, width);
  group.add(...frame);
  const rollers: THREE.Mesh[] = [];
  const count = Math.max(2, Math.floor(length / pitch) + 1);
  for (let i = 0; i < count; i++) {
    const x = Math.min(length, i * pitch);
    const roller = zCylinder(ROLLER_R, width, NEUTRAL.structure, [x, -ROLLER_R, 0]);
    roller.name = "roller";
    // a dark stripe along each roller makes its rotation visible
    roller.add(box([0.006, width * 0.98, 0.006], NEUTRAL.slat, [ROLLER_R, 0, 0]));
    rollers.push(roller);
    group.add(roller);
  }
  const pieces: Piece[] = guardPieces(g, ctx, length, width);
  let lamp: ReturnType<typeof driveLamp> | null = null;
  if (hasDrive(g, ctx)) {
    const drive = drivePieces(length, width, driveSide(g, ctx));
    pieces.push(...drive.pieces);
    lamp = driveLamp(drive.lamp);
    group.add(lamp);
  }
  group.add(...merged(pieces, "detail"));
  const arrow = directionArrow(g, length, width);
  if (arrow) group.add(arrow.mesh);
  let beltView: BeltView = ctx.beltView ?? "status";
  let running = false;
  const show = () => {
    const color = running ? ISA101.running : ISA101.stopped;
    for (const roller of rollers) {
      showStatus(roller, beltView === "status" ? color : null); // the roller only, not its stripe
      roller.userData.status = beltView === "status";
    }
    if (lamp) {
      lamp.visible = beltView === "realistic";
      setColor(lamp, color);
    }
  };
  show();
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, 0.12, -width / 2),
    pickable: [],
    housing: frame,
    defaultHousing: frameModel(g, ctx, length, width, false),
    update(state) {
      arrow?.update(state);
      running = Boolean(state.running);
      show();
      const travel = typeof state.travel_m === "number" ? state.travel_m : 0;
      for (const roller of rollers) roller.rotation.y = -travel / ROLLER_R; // about the roller's own axis
    },
    setBeltView(view) {
      beltView = view;
      show();
    },
  };
};

/**
 * turntable: origin at the deck centre (the pivot) at belt-top height. A round platform on a
 * pedestal carries the deck belt, which turns about +y with the core's angle_deg (0: flow along
 * local +x). The belt shows status like belt_conveyor; the platform rim is green while turning.
 */
export const turntable: Builder = (g, ctx) => {
  const length = num(g, "length", 1);
  const width = num(g, "width", 0.5);
  const group = placed(g);
  const radius = Math.hypot(length, width) / 2 + 0.03;
  const platform = asStatus(new THREE.Mesh(
    new THREE.CylinderGeometry(radius, radius, 0.04, 40),
    new THREE.MeshStandardMaterial({ color: ISA101.stopped, roughness: 0.7 }),
  ));
  platform.name = "platform";
  platform.position.y = -RAIL_H - 0.02;
  group.add(platform);
  const pedestal = g.position[1] - RAIL_H - 0.04 - ctx.floorY;
  const fixed: THREE.Mesh[] = [];
  if (pedestal > 0.01) fixed.push(box([0.2, pedestal, 0.2], NEUTRAL.frame, [0, -RAIL_H - 0.04 - pedestal / 2, 0]));
  if (fixed.length) group.add(...fixed); // add() with no argument logs an error
  const deck = new THREE.Group();
  deck.name = "deck";
  group.add(deck);
  const surface = beltSurface(length, width, -length / 2);
  deck.add(surface.belt, ...surface.marks);
  for (const side of [-1, 1]) {
    deck.add(box([length, RAIL_H, 0.03], NEUTRAL.frame, [0, -RAIL_H / 2 + 0.01, side * (width / 2 + 0.015)]));
  }
  // the deck belt's lamp (realistic view, PLAN 4.15b) on the deck's rail at its discharge end
  const lamp = driveLamp([length / 2 - 0.05, 0.017, width / 2 + 0.015]);
  deck.add(lamp);
  let beltView: BeltView = ctx.beltView ?? "status";
  let running = false;
  const show = () => {
    surface.show(beltView, running);
    lamp.visible = beltView === "realistic";
    setColor(lamp, running ? ISA101.running : ISA101.stopped);
  };
  show();
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, 0.15, -radius),
    pickable: [],
    housing: fixed,
    defaultHousing: pedestalModel(pedestal),
    update(state) {
      deck.rotation.y = THREE.MathUtils.degToRad(typeof state.angle_deg === "number" ? state.angle_deg : 0);
      running = Boolean(state.running);
      show();
      setColor(platform, state.turning ? ISA101.running : ISA101.stopped);
      surface.place(typeof state.travel_m === "number" ? state.travel_m : 0);
    },
    setBeltView(view) {
      beltView = view;
      show();
    },
  };
};

/**
 * lift: origin at the centre of the deck's infeed end, at deck-belt top height with the deck at the
 * bottom (PLAN 2.5b). Four guide posts stand from the floor past the top; the deck (belt, rails,
 * slats) rises with the core's height_m. The belt shows status like belt_conveyor; the posts are
 * green while the deck moves.
 */
export const lift: Builder = (g, ctx) => {
  const length = num(g, "length", 1);
  const width = num(g, "width", 0.5);
  const rise = num(g, "lift_height", 0.5);
  const group = placed(g);
  const postTop = rise + 0.15;
  const postBottom = ctx.floorY - g.position[1];
  const posts: THREE.Mesh[] = [];
  for (const x of [0.05, length - 0.05]) {
    for (const side of [-1, 1]) {
      const h = postTop - postBottom;
      const post = box([0.05, h, 0.05], NEUTRAL.frame, [x, postBottom + h / 2, side * (width / 2 + 0.06)]);
      post.name = "post";
      posts.push(post);
    }
  }
  group.add(...posts);
  const deck = new THREE.Group();
  deck.name = "deck";
  group.add(deck);
  const surface = beltSurface(length, width, 0);
  deck.add(surface.belt, ...surface.marks);
  for (const side of [-1, 1]) {
    deck.add(box([length, RAIL_H, 0.03], NEUTRAL.frame, [length / 2, -RAIL_H / 2 + 0.01, side * (width / 2 + 0.015)]));
  }
  const lamp = driveLamp([length - 0.05, 0.017, width / 2 + 0.015]); // realistic view (PLAN 4.15b)
  deck.add(lamp);
  let beltView: BeltView = ctx.beltView ?? "status";
  let running = false;
  const show = () => {
    surface.show(beltView, running);
    lamp.visible = beltView === "realistic";
    setColor(lamp, running ? ISA101.running : ISA101.stopped);
  };
  show();
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, postTop, -width / 2),
    pickable: [],
    housing: posts,
    update(state) {
      deck.position.y = typeof state.height_m === "number" ? state.height_m : 0;
      running = Boolean(state.running);
      show();
      for (const post of posts) showStatus(post, state.moving ? ISA101.running : null);
      surface.place(typeof state.travel_m === "number" ? state.travel_m : 0);
    },
    setBeltView(view) {
      beltView = view;
      show();
    },
  };
};
