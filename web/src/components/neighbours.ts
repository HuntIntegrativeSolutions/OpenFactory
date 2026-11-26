// What a component's supports are derived from (PLAN 4.15c): the belts beside or under it, the
// devices beside a belt, and the floor. Pure functions of the scene JSON (scene positions and
// rotations, each type's own dimensions), so a bracket, a post or a gap in a guard rail is never
// typed into TypeScript as a position. A rotation turns local +x toward -z (three's rotation.y,
// geometry.py): world = position + Ry(rotation_deg) * local.
import * as THREE from "three";
import type { ComponentGeometry } from "../api";
import { isSurrounding } from "../surroundings";
import type { BuildContext } from "./types";

type V3 = [number, number, number];

const STRAIGHT_BELTS = new Set(["belt_conveyor", "roller_conveyor"]);

function n(g: ComponentGeometry, key: string, fallback: number): number {
  const v = g[key];
  return typeof v === "number" ? v : fallback;
}

/** A local point of `g` in world coordinates. */
export function toWorld(g: ComponentGeometry, local: V3): V3 {
  const t = THREE.MathUtils.degToRad(g.rotation_deg);
  const c = Math.cos(t);
  const s = Math.sin(t);
  return [g.position[0] + local[0] * c + local[2] * s, g.position[1] + local[1], g.position[2] - local[0] * s + local[2] * c];
}

/** A world point in `g`'s local frame. */
export function toLocal(g: ComponentGeometry, world: V3): V3 {
  const t = THREE.MathUtils.degToRad(g.rotation_deg);
  const c = Math.cos(t);
  const s = Math.sin(t);
  const dx = world[0] - g.position[0];
  const dz = world[2] - g.position[2];
  return [dx * c - dz * s, world[1] - g.position[1], dx * s + dz * c];
}

/** The straight belts of the scene (the curve's segments among them), not `self`. */
export function belts(ctx: BuildContext, self?: string): ComponentGeometry[] {
  return (ctx.scene?.components ?? []).filter((c) => STRAIGHT_BELTS.has(c.type) && c.id !== self);
}

/** A belt found beside or under a world point, and where the point is in its frame. */
export interface BeltNear {
  belt: ComponentGeometry;
  /** The point in the belt's frame (an incline's x is along the floor, not the slope). */
  local: V3;
  width: number;
  /** World y of the belt's top at the point (an incline's slope taken in). */
  top: number;
  /** +1 or -1: the side of the belt's centre line the point is on (+z or -z). */
  side: number;
}

/**
 * The belt whose frame holds `world` within its length (plus `along` m at each end) and within
 * `across` m outside its rails, nearest first; null if none.
 */
export function beltNear(ctx: BuildContext, world: V3, across = 0.3, along = 0.05, self?: string): BeltNear | null {
  let best: BeltNear | null = null;
  let bestOff = Infinity;
  for (const b of belts(ctx, self)) {
    const local = toLocal(b, world);
    const length = n(b, "length", 1);
    const width = n(b, "width", 0.5);
    const pitch = THREE.MathUtils.degToRad(n(b, "incline_deg", 0));
    const run = length * Math.cos(pitch);
    if (local[0] < -along || local[0] > run + along) continue;
    const off = Math.abs(local[2]) - width / 2;
    if (off > across) continue;
    if (off < bestOff) {
      bestOff = off;
      const x = Math.min(Math.max(local[0], 0), run);
      best = { belt: b, local, width, top: b.position[1] + x * Math.tan(pitch), side: local[2] >= 0 ? 1 : -1 };
    }
  }
  return best;
}

/**
 * Where other components act on a belt's sides (PLAN 4.15c guard rails): each a stretch of the
 * belt's length (local x, m) on one side (+1 or -1). A pusher's plate, a diverter arm, a photo
 * eye's heads, an emitter's hopper legs, a remover beside the belt, another belt's end that
 * joins from the side and a belt running alongside, edge to edge, each leave a gap there, so a
 * part never meets a rail where it is meant to pass.
 */
export function sideStretches(belt: ComponentGeometry, ctx: BuildContext): { side: number; from: number; to: number }[] {
  const width = n(belt, "width", 0.5);
  const out: { side: number; from: number; to: number }[] = [];
  const mark = (world: V3, half: number, band = 0.45) => {
    const local = toLocal(belt, world);
    const off = Math.abs(local[2]) - width / 2;
    if (off < -0.12 || off > band) return;
    out.push({ side: local[2] >= 0 ? 1 : -1, from: local[0] - half, to: local[0] + half });
  };
  for (const c of ctx.scene?.components ?? []) {
    if (c.id === belt.id || isSurrounding(c)) continue;
    switch (c.type) {
      case "pusher": {
        const half = n(c, "plate_width", 0.3) / 2 + 0.06;
        mark(c.position as V3, half);
        mark(toWorld(c, [0, 0, n(c, "stroke", 0.5)]), half); // the far side, if it pushes across
        break;
      }
      case "diverter_arm": {
        const length = n(c, "length", 0.8);
        for (const f of [0, 0.5, 1]) mark(toWorld(c, [length * f, 0, 0]), 0.12, 0.6);
        break;
      }
      case "photo_eye": {
        const half = n(c, "beam_length", 0.5) / 2 + 0.02;
        for (const s of [-1, 1]) mark(toWorld(c, [0, 0, s * half]), 0.06);
        break;
      }
      case "box_emitter": {
        const parts = (c.parts as { size: number[] }[] | undefined) ?? [];
        const size = Math.max(0.2, ...parts.map((p) => Math.max(p.size[0] ?? 0, p.size[2] ?? 0))) * 1.4;
        for (const s of [-1, 1]) mark(toWorld(c, [0, 0, s * (width / 2 + 0.05)]), size / 2 + 0.06);
        break;
      }
      case "part_remover": {
        const size = (c.size as number[] | undefined) ?? [0.3, 0.3, 0.3];
        mark(c.position as V3, Math.max(size[0], size[2]) / 2 + 0.05, 0.6);
        break;
      }
      case "belt_conveyor":
      case "roller_conveyor": {
        // a belt that ends at this one's side (a merge), or runs alongside it, edge to edge, so
        // parts cross from one to the other (pushed or swept across): no rail where they meet
        const other = n(c, "width", 0.5);
        const length = n(c, "length", 1);
        const steps = Math.max(1, Math.ceil(length / 0.2));
        for (let i = 0; i <= steps; i++) mark(toWorld(c, [(length * i) / steps, 0, 0]), 0.15, other / 2 + 0.12);
        break;
      }
      default:
        break;
    }
  }
  return out;
}

/**
 * Whether a belt carries a drive (motor and gearbox) at its discharge end: every conveyor does,
 * except a segment of a composite (the curve) that hands on to another belt of the same
 * composite, so a curve has one drive, on its last segment.
 */
export function hasDrive(belt: ComponentGeometry, ctx: BuildContext): boolean {
  const owner = (belt.composite as { id?: string } | undefined)?.id;
  if (!owner || !ctx.scene) return true;
  const byId = new Map(ctx.scene.components.map((c) => [c.id, c]));
  return !ctx.scene.connections.some((k) => {
    if (k.from !== belt.id) return false;
    const next = byId.get(k.to);
    return !!next && STRAIGHT_BELTS.has(next.type) && (next.composite as { id?: string } | undefined)?.id === owner;
  });
}

/**
 * The side (+1 or -1, local z) a belt's drive hangs on: the one with less acting on it near the
 * discharge end, +z when both are alike.
 */
export function driveSide(belt: ComponentGeometry, ctx: BuildContext): number {
  const length = n(belt, "length", 1);
  const busy = { [1]: 0, [-1]: 0 } as Record<number, number>;
  for (const s of sideStretches(belt, ctx)) if (s.to > length - 0.6 && s.from < length + 0.3) busy[s.side]++;
  return busy[1] <= busy[-1] ? 1 : -1;
}
