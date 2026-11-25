// Viewer physics (PLAN 1.12): a Rapier world for the plant, DOM-free so the viewer and the node
// parity test (physics.parity.test.ts) run the same code.
//
// - Belts: `kinematicVelocityBased` bodies (a cuboid whose top face is the belt surface). Before
//   every step each belt is teleported back to `home` with setTranslation and given its surface
//   velocity with setLinvel, so the solver drags parts by friction while the belt never drifts
//   more than v·dt (docs/research/libraries.md, "Rapier conveyor approach"; contact-based surface
//   velocity is Rust-only). The viewer draws belt meshes at home, never at the body.
// - Parts: dynamic boxes. Belts and parts use the scene's friction μ, so the default Average
//   combine rule gives μ, and parts accelerate at μ·g like core/kinematics.py. A roller conveyor
//   with its own `friction` μr uses combine rule Min (μr < μ) or Max (μr > μ), so the contact
//   friction is exactly μr, as in the headless model.
// - Pusher plates: `kinematicPositionBased`, driven with setNextKinematicTranslation to the
//   core's stroke. The plate is frictionless (combine rule Min) so it pushes along its axis only,
//   like the headless model. A part resting on a conveyor in the path of an advancing plate is
//   pushed as the core pushes it (PLAN 2.9, the divert overshoot): kinematic, its back face on the
//   plate face, still moving with the belt, and dynamic again with no speed along the plate axis
//   once the plate stops advancing (pushParts).
// - Photo eyes: a thin sensor cuboid along the beam with collision events; a beam is blocked
//   while any part intersects it. step() returns the beam edges, which the viewer sends upstream.
// - Stopper blades (PLAN 2.5): `kinematicPositionBased` cuboids rising out of the belt to the core's
//   raised fraction, frictionless like the pusher plate. A part already over the blade line when
//   the blade starts to rise passes, as in the headless model: a contact-pair hook
//   (filterContactPair) ignores the blade's contacts with those parts until they leave its
//   footprint.
//
// - Diverter arms (PLAN 2.5): frictionless `kinematicPositionBased` cuboids turned about their
//   pivot to the core's angle (positive swing_deg toward local +z), like the pusher plate.
// - Turntable decks (PLAN 2.5): a belt body whose heading is the scene rotation plus the core's
//   turn angle, re-posed about the deck centre before every step.
// - Lift decks (PLAN 2.5b): a belt body whose home rises by the core's deck height before every
//   step.
// - Parts the core places (PLAN §3.3: held by a gripper, or on a turning or moving deck) become
//   `kinematicPositionBased` and are driven to the core's position (follow); release() makes them
//   dynamic again with the core's velocity.
//
// Frames: geometry.py's convention (x along flow, y up, rotation_deg about +y) is three.js's.
import type * as RapierNs from "@dimforge/rapier3d-compat";
import { BELT_TYPES, type ComponentGeometry, type Vec3 } from "./api";

export type Rapier = typeof RapierNs;

export const GRAVITY = 9.81;
const BELT_HALF_THICKNESS = 0.05;
const BEAM_HALF_THICKNESS = 0.001;
const PLATE_HALF_DEPTH = 0.01;

export interface PhysicsScene {
  components: ComponentGeometry[];
  friction: number;
  dt: number;
  /** The scene's conveyor connections (PLAN 2.9): where two belts meet end to end. */
  connections?: { from: string; to: string }[];
}

export interface SensorEdge {
  id: string;
  blocked: boolean;
}

/** Rotate a local vector about +y (same as geometry.rotate_y and three.js rotation.y). */
export function rotateY(v: Vec3, degrees: number): Vec3 {
  const r = (degrees * Math.PI) / 180;
  const c = Math.cos(r);
  const s = Math.sin(r);
  return [v[0] * c + v[2] * s, v[1], -v[0] * s + v[2] * c];
}

export function toWorld(origin: Vec3, degrees: number, local: Vec3): Vec3 {
  const w = rotateY(local, degrees);
  return [origin[0] + w[0], origin[1] + w[1], origin[2] + w[2]];
}

/**
 * Degrees between a body's up axis (its local +y turned by quaternion `q` = [x, y, z, w]) and
 * world +y. The core holds every part upright, so this is how far a drawn part has tipped from
 * the core's pose (PLAN 2.9).
 */
export function tiltDeg(q: [number, number, number, number]): number {
  const [x, , z] = q;
  const up = 1 - 2 * (x * x + z * z); // y component of the rotated +y axis
  return (Math.acos(Math.max(-1, Math.min(1, up))) * 180) / Math.PI;
}

/**
 * How far (m) point `p` lies outside the footprint of conveyor deck `g` seen from above, 0 inside
 * (PLAN 2.9, the position check). A belt, roller or lift deck runs from its position along local
 * +x for its length; a turntable deck is centred on its position and turned by `angleDeg` (its
 * `angle_deg` state) on top of its scene rotation. The core keeps a part it carries on its
 * carrier's deck, so a drawn part off it is the viewer departing from the core.
 */
export function offDeck(g: ComponentGeometry, p: Vec3, angleDeg = 0): number {
  const length = num(g, "length", 1);
  const width = num(g, "width", 0.5);
  const turntable = g.type === "turntable";
  const [lx, , lz] = rotateY([p[0] - g.position[0], 0, p[2] - g.position[2]], -(g.rotation_deg + (turntable ? angleDeg : 0)));
  const x = turntable ? lx : lx - length / 2;
  const outX = Math.max(0, Math.abs(x) - length / 2);
  const outZ = Math.max(0, Math.abs(lz) - width / 2);
  return Math.hypot(outX, outZ);
}

function quatY(degrees: number) {
  const half = (degrees * Math.PI) / 360;
  return { x: 0, y: Math.sin(half), z: 0, w: Math.cos(half) };
}

const vec = (v: Vec3) => ({ x: v[0], y: v[1], z: v[2] });

/** Belt edges are rounded by this radius so a part driven across a level seam between two belts
 * (side by side, as under a diverter arm) slides over it instead of catching on the edge. */
const BELT_EDGE_RADIUS = 0.005;

/** A belt's collider: top face at the belt surface, edges rounded by BELT_EDGE_RADIUS. */
function beltCollider(R: Rapier, length: number, width: number): RapierNs.ColliderDesc {
  const r = BELT_EDGE_RADIUS;
  return R.ColliderDesc.roundCuboid(length / 2 - r, BELT_HALF_THICKNESS - r, width / 2 - r, r);
}
const num = (g: ComponentGeometry, key: string, fallback: number) =>
  typeof g[key] === "number" ? (g[key] as number) : fallback;

interface Belt {
  body: RapierNs.RigidBody;
  /** The belt's length and width (m). */
  length: number;
  width: number;
  home: Vec3;
  flow: Vec3;
  speed: number;
  /** Turntable deck: the centre it turns about, its scene rotation, and the core's turn angle. */
  deck?: { centre: Vec3; rotation: number; angle: number };
  /** Lift deck: its home at the bottom and the core's deck height above it. */
  lift?: { bottom: Vec3; height: number };
}

interface Plate {
  body: RapierNs.RigidBody;
  origin: Vec3;
  rotation: number;
  width: number;
  height: number;
  /** Face travel from retracted (m) now, and for the next step (setPusher). */
  stroke: number;
  next: number;
}

/** A part a plate is pushing (pushParts): the velocity it keeps across the plate's axis. */
interface Pushed {
  carry: Vec3;
}

/** Yaw in degrees about +y of quaternion `q`, for a body near upright. */
function yawOf(q: { x: number; y: number; z: number; w: number }): number {
  return (2 * Math.atan2(q.y, q.w) * 180) / Math.PI;
}

interface Blade {
  body: RapierNs.RigidBody;
  collider: number;
  origin: Vec3;
  rotation: number;
  width: number;
  height: number;
  thickness: number;
  raised: number; // fraction 0..1 for the next step
  /** Part collider handles over the blade line when it started to rise: contacts ignored. */
  exempt: Set<number>;
}

export class PlantPhysics {
  readonly world: RapierNs.World;
  private readonly R: Rapier;
  private readonly friction: number;
  private readonly events: RapierNs.EventQueue;
  private readonly belts = new Map<string, Belt>();
  private readonly plates = new Map<string, Plate>();
  private readonly arms = new Map<string, { body: RapierNs.RigidBody; g: ComponentGeometry }>();
  private readonly beams = new Map<number, string>(); // sensor collider handle -> eye id
  private readonly inBeam = new Map<string, Set<number>>(); // eye id -> part collider handles
  /** Collider handles of parts: only these block a beam, as in the core's photo eye. */
  private readonly partHandles = new Set<number>();
  private readonly parts = new Map<string, RapierNs.RigidBody>();
  /** Parts the core places (follow), and parts a plate is pushing (pushParts). */
  private readonly followed = new Set<string>();
  private readonly pushed = new Map<string, Pushed>();
  private readonly sizes = new Map<string, Vec3>();
  private readonly blades = new Map<string, Blade>();
  private readonly bladeColliders = new Map<number, Blade>();
  private readonly hooks: RapierNs.PhysicsHooks;
  private readonly reported = new Map<string, boolean>(); // eye id -> last state step() returned
  /** Connected conveyor pairs, upstream belt first (PLAN 2.9, seams). */
  private readonly seams: [Belt, Belt][] = [];
  /** Part colliders whose contacts Rapier recomputes every step: those at an equal-speed seam. */
  private fresh = new Set<number>();

  constructor(R: Rapier, scene: PhysicsScene) {
    this.R = R;
    this.friction = scene.friction;
    this.world = new R.World({ x: 0, y: -GRAVITY, z: 0 });
    this.world.timestep = scene.dt;
    this.events = new R.EventQueue(true);
    for (const g of scene.components) {
      if (BELT_TYPES.has(g.type)) this.addBelt(g);
      else if (g.type === "pusher") this.addPlate(g);
      else if (g.type === "photo_eye") this.addBeam(g);
      else if (g.type === "stopper") this.addBlade(g);
      else if (g.type === "turntable") this.addDeck(g);
      else if (g.type === "lift") this.addLift(g);
      else if (g.type === "diverter_arm") this.addArm(g);
    }
    for (const { from, to } of scene.connections ?? []) {
      const up = this.belts.get(from);
      const down = this.belts.get(to);
      if (!up || !down) continue;
      this.seams.push([up, down]);
    }
    const blades = this.bladeColliders;
    this.hooks = {
      filterContactPair: (c1, c2) => {
        const blade = blades.get(c1) ?? blades.get(c2);
        const other = blades.has(c1) ? c2 : c1;
        return blade && blade.exempt.has(other) ? R.SolverFlags.EMPTY : R.SolverFlags.COMPUTE_IMPULSE;
      },
      filterIntersectionPair: () => true,
    };
  }

  private addArm(g: ComponentGeometry): void {
    const { R } = this;
    const length = num(g, "length", 0.8);
    const height = num(g, "height", 0.15);
    const clearance = num(g, "clearance", 0.005);
    const thickness = num(g, "thickness", 0.02);
    const body = this.world.createRigidBody(R.RigidBodyDesc.kinematicPositionBased());
    this.world.createCollider(
      R.ColliderDesc.cuboid(length / 2, (height - clearance) / 2, thickness / 2)
        .setFriction(0)
        .setFrictionCombineRule(R.CoefficientCombineRule.Min),
      body,
    );
    this.arms.set(g.id, { body, g });
    this.poseArm(g.id, 0, true);
  }

  private poseArm(id: string, angle: number, now = false): void {
    const arm = this.arms.get(id);
    if (!arm) return;
    const { body, g } = arm;
    const length = num(g, "length", 0.8);
    const height = num(g, "height", 0.15);
    const clearance = num(g, "clearance", 0.005);
    const t = (angle * Math.PI) / 180;
    const centre = toWorld(g.position, g.rotation_deg, [
      (Math.cos(t) * length) / 2, clearance + (height - clearance) / 2, (Math.sin(t) * length) / 2,
    ]);
    const rotation = quatY(g.rotation_deg - angle); // local +x turned toward +z by `angle`
    if (now) {
      body.setTranslation(vec(centre), true);
      body.setRotation(rotation, true);
    } else {
      body.setNextKinematicTranslation(vec(centre));
      body.setNextKinematicRotation(rotation);
    }
  }

  /** Diverter arm angle in degrees from rest (the core's `angle_deg` state), for the next step. */
  setDiverter(id: string, angle: number): void {
    this.poseArm(id, angle);
  }

  private addDeck(g: ComponentGeometry): void {
    const { R } = this;
    const length = num(g, "length", 1);
    const width = num(g, "width", 0.5);
    const home: Vec3 = [g.position[0], g.position[1] - BELT_HALF_THICKNESS, g.position[2]];
    const body = this.world.createRigidBody(
      R.RigidBodyDesc.kinematicVelocityBased().setTranslation(...home).setRotation(quatY(g.rotation_deg)),
    );
    this.world.createCollider(beltCollider(R, length, width).setFriction(this.friction).setRestitution(0), body);
    this.belts.set(g.id, {
      body, length, width, home, flow: rotateY([1, 0, 0], g.rotation_deg), speed: 0,
      deck: { centre: g.position, rotation: g.rotation_deg, angle: 0 },
    });
  }

  private addLift(g: ComponentGeometry): void {
    this.addBelt(g);
    const belt = this.belts.get(g.id)!;
    belt.lift = { bottom: [...belt.home] as Vec3, height: 0 };
  }

  /** Lift deck height in m above the bottom (the core's `height_m` state), for the next step. */
  setLift(id: string, height: number): void {
    const lift = this.belts.get(id)?.lift;
    if (lift) lift.height = height;
  }

  /** Turntable deck angle in degrees (the core's `angle_deg` state), for the next step. */
  setTurntable(id: string, angle: number): void {
    const deck = this.belts.get(id)?.deck;
    if (deck) deck.angle = angle;
  }

  /** Drive a part to the core's position for the next step (PLAN §3.3); it stops being simulated. */
  follow(id: string, position: Vec3, yawDeg = 0): void {
    const body = this.parts.get(id);
    if (!body) return;
    this.pushed.delete(id);
    this.followed.add(id);
    if (!body.isKinematic()) body.setBodyType(this.R.RigidBodyType.KinematicPositionBased, true);
    body.setNextKinematicTranslation(vec(position));
    body.setNextKinematicRotation(quatY(yawDeg)); // the core's yaw (PLAN 2.5b): turning with a deck
  }

  /** Hand a followed part back to the simulation, moving at `velocity` (m/s). */
  release(id: string, velocity: Vec3 = [0, 0, 0]): void {
    const body = this.parts.get(id);
    if (!body || !this.followed.delete(id)) return;
    body.setBodyType(this.R.RigidBodyType.Dynamic, true);
    body.setLinvel(vec(velocity), true);
  }

  private addBlade(g: ComponentGeometry): void {
    const { R } = this;
    const width = num(g, "width", 0.5);
    const height = num(g, "height", 0.05);
    const thickness = num(g, "thickness", 0.02);
    const body = this.world.createRigidBody(
      R.RigidBodyDesc.kinematicPositionBased()
        .setTranslation(...toWorld(g.position, g.rotation_deg, [thickness / 2, -height / 2, 0]))
        .setRotation(quatY(g.rotation_deg)),
    );
    const collider = this.world.createCollider(
      R.ColliderDesc.cuboid(thickness / 2, height / 2, width / 2)
        .setFriction(0)
        .setFrictionCombineRule(R.CoefficientCombineRule.Min)
        .setActiveHooks(R.ActiveHooks.FILTER_CONTACT_PAIRS),
      body,
    );
    const blade: Blade = {
      body, collider: collider.handle, origin: g.position, rotation: g.rotation_deg,
      width, height, thickness, raised: 0, exempt: new Set(),
    };
    this.blades.set(g.id, blade);
    this.bladeColliders.set(collider.handle, blade);
  }

  private addBelt(g: ComponentGeometry): void {
    const { R } = this;
    const length = num(g, "length", 1);
    const width = num(g, "width", 0.5);
    // PLAN 5.10: an incline pitches the body about its local z; its surface runs up the slope
    const pitch = (num(g, "incline_deg", 0) * Math.PI) / 180;
    const [c, s] = [Math.cos(pitch), Math.sin(pitch)];
    const local: Vec3 = pitch ? [(length / 2) * c + BELT_HALF_THICKNESS * s, (length / 2) * s - BELT_HALF_THICKNESS * c, 0] : [length / 2, -BELT_HALF_THICKNESS, 0];
    const home = toWorld(g.position, g.rotation_deg, local);
    const yaw = quatY(g.rotation_deg);
    const rotation = pitch ? { x: yaw.y * Math.sin(pitch / 2), y: yaw.y * Math.cos(pitch / 2), z: yaw.w * Math.sin(pitch / 2), w: yaw.w * Math.cos(pitch / 2) } : yaw;
    const body = this.world.createRigidBody(
      R.RigidBodyDesc.kinematicVelocityBased().setTranslation(...home).setRotation(rotation),
    );
    const own = typeof g.friction === "number" ? g.friction : this.friction;
    const collider = beltCollider(R, length, width).setFriction(own).setRestitution(0);
    if (own < this.friction) collider.setFrictionCombineRule(R.CoefficientCombineRule.Min);
    if (own > this.friction) collider.setFrictionCombineRule(R.CoefficientCombineRule.Max);
    this.world.createCollider(collider, body);
    this.belts.set(g.id, { body, length, width, home, flow: rotateY(pitch ? [c, s, 0] : [1, 0, 0], g.rotation_deg), speed: 0 });
  }

  private addPlate(g: ComponentGeometry): void {
    const { R } = this;
    const body = this.world.createRigidBody(
      R.RigidBodyDesc.kinematicPositionBased()
        .setTranslation(...toWorld(g.position, g.rotation_deg, [0, 0, -PLATE_HALF_DEPTH]))
        .setRotation(quatY(g.rotation_deg)),
    );
    this.world.createCollider(
      R.ColliderDesc.cuboid(num(g, "plate_width", 0.3) / 2, num(g, "plate_height", 0.15) / 2, PLATE_HALF_DEPTH)
        .setFriction(0)
        .setFrictionCombineRule(R.CoefficientCombineRule.Min),
      body,
    );
    this.plates.set(g.id, {
      body, origin: g.position, rotation: g.rotation_deg,
      width: num(g, "plate_width", 0.3), height: num(g, "plate_height", 0.15), stroke: 0, next: 0,
    });
  }

  private addBeam(g: ComponentGeometry): void {
    const { R } = this;
    const body = this.world.createRigidBody(
      R.RigidBodyDesc.fixed().setTranslation(...g.position).setRotation(quatY(g.rotation_deg)),
    );
    const collider = this.world.createCollider(
      R.ColliderDesc.cuboid(BEAM_HALF_THICKNESS, BEAM_HALF_THICKNESS, num(g, "beam_length", 0.5) / 2)
        .setSensor(true)
        .setActiveEvents(R.ActiveEvents.COLLISION_EVENTS)
        // Rapier's default leaves out kinematic-vs-fixed pairs, and a part the core places (held,
        // against an arm, on a turning deck, §3.3) is kinematic: without this it is invisible to
        // the beam (the pick eye cleared 8 ticks early the moment the gripper took the box).
        .setActiveCollisionTypes(R.ActiveCollisionTypes.DEFAULT | R.ActiveCollisionTypes.KINEMATIC_FIXED),
      body,
    );
    this.beams.set(collider.handle, g.id);
    this.inBeam.set(g.id, new Set());
    this.reported.set(g.id, false);
  }

  /** Belt surface speed in m/s along its flow (the core's `speed_mps` state). */
  setBelt(id: string, speed: number): void {
    const belt = this.belts.get(id);
    if (belt) belt.speed = speed;
  }

  /**
   * Put every plate, blade and arm at the pose its last setter asked for now, instead of moving
   * it there during the next step (PLAN 2.9). For a viewer joining a run already going (the
   * first frame, or a restarted run): there, a raised stopper would otherwise rise out of the
   * belt in one step, through the box the core holds against it, and throw it into the air.
   * Call it before adding the frame's parts.
   */
  snapDevices(): void {
    const bodies = [...this.plates.values(), ...this.blades.values(), ...this.arms.values()];
    for (const { body } of bodies) {
      body.setTranslation(body.nextTranslation(), true);
      body.setRotation(body.nextRotation(), true);
    }
    for (const plate of this.plates.values()) plate.stroke = plate.next;
  }

  /**
   * Seam crossing (PLAN 2.9). Rapier recycles a contact pair's contacts while the two bodies barely
   * move relative to each other, and a box riding a belt hardly moves relative to the belt it
   * meets at a seam, so the contacts against that belt's rounded entry edge go stale: the box's
   * leading bottom edge (sunk about 0.4 mm into the belt, Rapier's allowed penetration) strikes it
   * and loses about 7 mm, 1.2-1.5 ticks at 0.5 m/s, where the core loses nothing. Rapier never
   * recycles a pair that has active hooks, so each step every part within reach of a seam between
   * two connected belts in line, level, and running at the same non-zero speed gets the
   * contact-pair hook (which keeps its contacts), and every other part goes without it, as before.
   * At unequal speeds, where the faster belt pulls the box across, nothing changes.
   */
  private refreshSeamContacts(): void {
    const now = new Set<number>();
    for (const [up, down] of this.seams) {
      if (up.speed === 0 || Math.abs(up.speed - down.speed) > 1e-9) continue; // stopped, or unequal
      if (up.flow[0] * down.flow[0] + up.flow[2] * down.flow[2] < Math.cos((1 * Math.PI) / 180)) continue; // turned away
      if (Math.abs(up.home[1] - down.home[1]) > 1e-3) continue; // a lift above or below
      const top = up.home[1] + BELT_HALF_THICKNESS;
      const seamX = up.home[0] + (up.flow[0] * up.length) / 2;
      const seamZ = up.home[2] + (up.flow[2] * up.length) / 2;
      for (const [id, body] of this.parts) {
        if (body.isKinematic()) continue; // placed by the core
        const size = this.sizes.get(id)!;
        const t = body.translation();
        if (Math.abs(t.y - size[1] / 2 - top) > 0.01) continue; // not resting at belt height
        const dx = t.x - seamX;
        const dz = t.z - seamZ;
        const reach = Math.hypot(size[0], size[2]) / 2 + 0.05;
        const along = dx * up.flow[0] + dz * up.flow[2];
        const across = -dx * up.flow[2] + dz * up.flow[0];
        if (Math.abs(along) < reach && Math.abs(across) < up.width / 2 + reach) now.add(body.collider(0).handle);
      }
    }
    const { R } = this;
    for (const handle of this.fresh) {
      if (!now.has(handle) && this.partHandles.has(handle)) this.world.getCollider(handle).setActiveHooks(R.ActiveHooks.NONE);
    }
    for (const handle of now) if (!this.fresh.has(handle)) this.world.getCollider(handle).setActiveHooks(R.ActiveHooks.FILTER_CONTACT_PAIRS);
    this.fresh = now;
  }

  /**
   * Pushing (PLAN 2.9, the divert overshoot). The core moves a pushed part kinematically: each
   * step the plate advances from z0 to z1, every part overlapping the plate's width and height and
   * lying partly ahead of the old face is placed with its back face on the new face, and it keeps
   * no speed along the plate axis afterwards. Left to Rapier, a tall box driven at the plate's
   * 1.5 m/s caught its leading bottom edge on the next belt's rounded side edge, tipped over the
   * plate, and was flung off the divert belt beyond it. So a part resting on a conveyor in the
   * path of an advancing plate becomes kinematic for the step and is moved to the core's pose,
   * upright at its yaw, still carried at its velocity across the plate axis (the belt it rides).
   * When the plate stops advancing, or the part leaves its path, it is dynamic again with that
   * velocity: no momentum along the axis, as in the core. A part not resting on a conveyor
   * (falling, or pushed off one) is left to Rapier's contact with the plate.
   */
  private pushParts(): void {
    const dt = this.world.timestep;
    const now = new Set<string>();
    for (const plate of this.plates.values()) {
      const z0 = plate.stroke;
      const z1 = plate.next;
      if (z1 <= z0 + 1e-9) continue; // holding or retracting: retracting plates do not pull
      const axis = rotateY([0, 0, 1], plate.rotation);
      for (const [id, body] of this.parts) {
        if (this.followed.has(id) || now.has(id)) continue;
        const size = this.sizes.get(id)!;
        if (!this.pushed.has(id) && !this.resting(body, size)) continue;
        const t = body.translation();
        const [lx, ly, lz] = rotateY([t.x - plate.origin[0], t.y - plate.origin[1], t.z - plate.origin[2]], -plate.rotation);
        const yaw = yawOf(body.rotation());
        const r = ((yaw - plate.rotation) * Math.PI) / 180;
        const hx = (Math.abs(Math.cos(r)) * size[0] + Math.abs(Math.sin(r)) * size[2]) / 2;
        const hz = (Math.abs(Math.sin(r)) * size[0] + Math.abs(Math.cos(r)) * size[2]) / 2;
        if (Math.abs(lx) >= plate.width / 2 + hx || Math.abs(ly) >= plate.height / 2 + size[1] / 2) continue;
        if (!(lz - hz < z1 && lz + hz > z0)) continue; // behind the old face, or beyond the new one
        let pushed = this.pushed.get(id);
        if (!pushed) {
          const v = body.linvel();
          const along = v.x * axis[0] + v.z * axis[2];
          pushed = { carry: [v.x - along * axis[0], 0, v.z - along * axis[2]] };
          this.pushed.set(id, pushed);
          body.setBodyType(this.R.RigidBodyType.KinematicPositionBased, true);
        }
        const [x, y, z] = toWorld(plate.origin, plate.rotation, [lx, ly, Math.max(lz, z1 + hz)]);
        body.setNextKinematicTranslation(vec([x + pushed.carry[0] * dt, y, z + pushed.carry[2] * dt]));
        body.setNextKinematicRotation(quatY(yaw));
        now.add(id);
      }
    }
    for (const [id, pushed] of this.pushed) {
      if (now.has(id)) continue;
      const body = this.parts.get(id)!;
      body.setBodyType(this.R.RigidBodyType.Dynamic, true);
      body.setLinvel(vec(pushed.carry), true);
      body.setAngvel({ x: 0, y: 0, z: 0 }, true);
      this.pushed.delete(id);
    }
  }

  /** True if a part rests on a conveyor: its bottom at a deck's surface, its centre over the deck. */
  private resting(body: RapierNs.RigidBody, size: Vec3): boolean {
    const t = body.translation();
    for (const belt of this.belts.values()) {
      const top = belt.home[1] + BELT_HALF_THICKNESS;
      if (Math.abs(t.y - size[1] / 2 - top) > 0.01) continue;
      const dx = t.x - belt.home[0];
      const dz = t.z - belt.home[2];
      const along = dx * belt.flow[0] + dz * belt.flow[2];
      const across = -dx * belt.flow[2] + dz * belt.flow[0];
      if (Math.abs(along) <= belt.length / 2 && Math.abs(across) <= belt.width / 2) return true;
    }
    return false;
  }

  /** Pusher plate travel in m from retracted (the core's `position_m` state), for the next step. */
  setPusher(id: string, stroke: number): void {
    const plate = this.plates.get(id);
    if (plate) {
      plate.next = stroke;
      plate.body.setNextKinematicTranslation(vec(toWorld(plate.origin, plate.rotation, [0, 0, stroke - PLATE_HALF_DEPTH])));
    }
  }

  /** Stopper blade raised fraction 0..1 (the core's `position` state), for the next step. */
  setStopper(id: string, raised: number): void {
    const blade = this.blades.get(id);
    if (!blade) return;
    if (blade.raised <= 0 && raised > 0) {
      for (const [partId, body] of this.parts) {
        if (this.overBlade(blade, body, this.sizes.get(partId)!)) blade.exempt.add(body.collider(0).handle);
      }
    }
    blade.raised = raised;
    // Fully lowered, the blade is flush with the belt surface, where a part's bottom edge would
    // catch its top corner; the headless model never blocks then, so neither does the collider.
    this.world.getCollider(blade.collider).setEnabled(raised > 0);
    const top = blade.height * raised;
    blade.body.setNextKinematicTranslation(
      vec(toWorld(blade.origin, blade.rotation, [blade.thickness / 2, top - blade.height / 2, 0])),
    );
  }

  /** True if a part's box overlaps the blade's footprint (its line across the belt). */
  private overBlade(blade: Blade, body: RapierNs.RigidBody, size: Vec3): boolean {
    const t = body.translation();
    const d: Vec3 = [t.x - blade.origin[0], 0, t.z - blade.origin[2]];
    const [lx, , lz] = rotateY(d, -blade.rotation);
    const r = (-blade.rotation * Math.PI) / 180;
    const hx = (Math.abs(Math.cos(r)) * size[0] + Math.abs(Math.sin(r)) * size[2]) / 2;
    const hz = (Math.abs(Math.sin(r)) * size[0] + Math.abs(Math.cos(r)) * size[2]) / 2;
    return lx + hx > 0 && lx - hx < blade.thickness && Math.abs(lz) < blade.width / 2 + hz;
  }

  /** Add a dynamic box; `velocity` (m/s) starts it moving as the core's part already is. */
  addPart(id: string, size: Vec3, position: Vec3, velocity: Vec3 = [0, 0, 0], yawDeg = 0): void {
    if (this.parts.has(id)) return;
    const { R } = this;
    const body = this.world.createRigidBody(
      R.RigidBodyDesc.dynamic().setTranslation(...position).setLinvel(...velocity).setRotation(quatY(yawDeg)),
    );
    const collider = this.world.createCollider(
      R.ColliderDesc.cuboid(size[0] / 2, size[1] / 2, size[2] / 2).setFriction(this.friction).setRestitution(0),
      body,
    );
    this.partHandles.add(collider.handle);
    this.parts.set(id, body);
    this.sizes.set(id, size);
    // A part placed over a raised blade's line is one the core let pass (the blade rose under it,
    // or the viewer joined after it did), so it passes here too instead of being thrown off it.
    for (const blade of this.blades.values()) {
      if (blade.raised > 0 && this.overBlade(blade, body, size)) blade.exempt.add(collider.handle);
    }
  }

  removePart(id: string): void {
    const body = this.parts.get(id);
    if (!body) return;
    for (let i = 0; i < body.numColliders(); i++) {
      const handle = body.collider(i).handle;
      for (const handles of this.inBeam.values()) handles.delete(handle);
      this.partHandles.delete(handle);
    }
    this.followed.delete(id);
    this.pushed.delete(id);
    for (const blade of this.blades.values()) blade.exempt.delete(body.collider(0).handle);
    this.world.removeRigidBody(body);
    this.parts.delete(id);
    this.sizes.delete(id);
  }

  hasPart(id: string): boolean {
    return this.parts.has(id);
  }

  partIds(): string[] {
    return [...this.parts.keys()];
  }

  part(id: string): { position: Vec3; rotation: [number, number, number, number] } | null {
    const body = this.parts.get(id);
    if (!body) return null;
    const t = body.translation();
    const q = body.rotation();
    return { position: [t.x, t.y, t.z], rotation: [q.x, q.y, q.z, q.w] };
  }

  blocked(eyeId: string): boolean {
    return (this.inBeam.get(eyeId)?.size ?? 0) > 0;
  }

  /**
   * One fixed step. Returns the photo-eye beams whose blocked state changed since the last step,
   * including changes from parts removed between steps.
   */
  step(): SensorEdge[] {
    for (const belt of this.belts.values()) {
      if (belt.deck) {
        const heading = belt.deck.rotation + belt.deck.angle;
        belt.flow = rotateY([1, 0, 0], heading);
        belt.body.setRotation(quatY(heading), true);
      }
      if (belt.lift) {
        const [x, y, z] = belt.lift.bottom;
        belt.home = [x, y + belt.lift.height, z];
      }
      belt.body.setTranslation(vec(belt.home), true); // never let the belt drift
      belt.body.setLinvel(vec([belt.flow[0] * belt.speed, 0, belt.flow[2] * belt.speed]), true);
    }
    for (const blade of this.blades.values()) {
      for (const handle of blade.exempt) {
        const id = [...this.parts].find(([, b]) => b.collider(0).handle === handle)?.[0];
        if (id === undefined || !this.overBlade(blade, this.parts.get(id)!, this.sizes.get(id)!)) blade.exempt.delete(handle);
      }
    }
    this.refreshSeamContacts();
    this.pushParts();
    this.world.step(this.events, this.hooks);
    for (const plate of this.plates.values()) plate.stroke = plate.next;
    this.events.drainCollisionEvents((h1, h2, started) => {
      const eye = this.beams.get(h1) ?? this.beams.get(h2);
      if (eye === undefined) return;
      const other = this.beams.has(h1) ? h2 : h1;
      // Beams see kinematic bodies too (core-placed parts, below), so ignore plates, blades, arms
      // and belts that cross one: only parts block a beam, as in the core's photo eye.
      if (!this.partHandles.has(other)) return;
      const set = this.inBeam.get(eye)!;
      if (started) set.add(other);
      else set.delete(other);
    });
    const edges: SensorEdge[] = [];
    for (const [id, was] of this.reported) {
      const now = this.blocked(id);
      if (now !== was) {
        edges.push({ id, blocked: now });
        this.reported.set(id, now);
      }
    }
    return edges;
  }

  free(): void {
    this.events.free();
    this.world.free();
  }
}

/** Load Rapier's WASM (about 4 MB, so the viewer imports this lazily). */
export async function loadRapier(): Promise<Rapier> {
  const R = await import("@dimforge/rapier3d-compat");
  await R.init();
  return R;
}
