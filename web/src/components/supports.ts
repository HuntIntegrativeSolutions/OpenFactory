// What holds a device up (PLAN 4.15c, docs/look.md "Nothing floats"): a post down to the floor, or
// a bracket to the side rail of the belt it stands beside, or a post beside the belt with an arm
// over it for a sensor that looks down. Every piece is derived from the device's own geometry, the
// belts near it (neighbours.ts) and the floor; nothing is a position typed here. Pieces are in the
// device's local frame, for detail.ts to merge.
import type { ComponentGeometry } from "../api";
import { bar, boxPiece, post, type Piece } from "./detail";
import { beltNear, toLocal, toWorld } from "./neighbours";
import { NEUTRAL, type BuildContext } from "./types";

type V3 = [number, number, number];

/** A belt's side rail: its outer face is this far out from the belt's centre line past width/2. */
const RAIL_FACE = 0.03;
/** The rail's middle, below the belt top (the rail runs from +0.01 to -0.07). */
const RAIL_MID = -0.03;
const STEEL = NEUTRAL.frame;
const PLATE = NEUTRAL.frame; // the posts' own colour: a base plate adds no merged mesh (the sorter stays under 45 calls, PLAN 4.2)

/** A point of belt `b`'s frame (x, z) at world height `y`, in `g`'s local frame. */
function fromBelt(g: ComponentGeometry, b: ComponentGeometry, x: number, z: number, y: number): V3 {
  const w = toWorld(b, [x, 0, z]);
  return toLocal(g, [w[0], y, w[2]]);
}

/**
 * Pieces that hold up a body whose underside is at `at` (local): a post down onto the side rail of
 * a belt it stands over the edge of, a post and a tab to the rail's outer face when it stands just
 * outside a belt, else a post to the floor on a base plate. `onBelt` false: always to the floor
 * (a body that watches no belt does not reach over to one).
 */
export function supportUnder(g: ComponentGeometry, ctx: BuildContext, at: V3, side = 0.025, onBelt = true): Piece[] {
  const world = toWorld(g, at);
  const near = onBelt ? beltNear(ctx, world, 0.25, 0.05, g.id) : null;
  if (!near || near.top > world[1]) {
    return post(at[0], at[2], at[1], ctx.floorY - g.position[1], STEEL, PLATE, true, side);
  }
  const face = near.width / 2 + RAIL_FACE;
  const off = Math.abs(near.local[2]);
  if (off <= face) {
    // over the rail: a post straight down onto its top
    return post(at[0], at[2], at[1], near.top + 0.01 - g.position[1], STEEL, PLATE, false, side);
  }
  const y = near.top + RAIL_MID - g.position[1]; // local height of the rail's middle
  const pieces = post(at[0], at[2], at[1], y - 0.02, STEEL, PLATE, false, side);
  const rail = fromBelt(g, near.belt, near.local[0], near.side * (face - 0.005), near.top + RAIL_MID);
  pieces.push(bar([at[0], y, at[2]], [rail[0], y, rail[2]], side, 0.04, STEEL));
  return pieces;
}

/**
 * A sensor looking down at a belt (axis -y): a post standing on the belt's side rail, beside it,
 * up past the sensor's top, and an arm across to the sensor, which hangs from it. `top` is the
 * sensor body's top (local y). With no belt under it, a post down to the floor.
 */
export function overheadStand(g: ComponentGeometry, ctx: BuildContext, top: number): Piece[] {
  const world = toWorld(g, [0, 0, 0]);
  const near = beltNear(ctx, world, 0, 0.05, g.id);
  if (!near) return post(0, 0, 0, ctx.floorY - g.position[1], STEEL, PLATE, true, 0.03);
  const side = near.local[2] < -0.01 ? -1 : 1;
  const face = near.width / 2 + RAIL_FACE;
  const armY = top + 0.0125;
  const base = fromBelt(g, near.belt, near.local[0], side * (face + 0.02), near.top + RAIL_MID);
  const pieces: Piece[] = [
    ...post(base[0], base[2], armY + 0.0125, base[1] - 0.02, STEEL, PLATE, false, 0.03),
    bar([base[0], armY, base[2]], [0, armY, 0], 0.025, 0.025, STEEL),
  ];
  const rail = fromBelt(g, near.belt, near.local[0], side * (face - 0.005), near.top + RAIL_MID);
  pieces.push(bar([base[0], base[1], base[2]], [rail[0], base[1], rail[2]], 0.03, 0.04, STEEL));
  return pieces;
}

/** A flat foot plate, for a stand that ends on a body rather than the floor. */
export function footPlate(at: V3, size: number): Piece {
  return boxPiece([size, 0.01, size], at, PLATE);
}

/**
 * Whether a local point of `g` lies on or in a body a panel device mounts on (a scenery box or a
 * drive cabinet, as lint's panel hosts), within 2 cm.
 */
export function onBody(g: ComponentGeometry, ctx: BuildContext, at: V3): boolean {
  const world = toWorld(g, at);
  for (const c of ctx.scene?.components ?? []) {
    if (c.id === g.id) continue;
    let half: V3 | null = null;
    let centre: V3 = [0, 0, 0];
    if (c.type === "scenery") {
      const size = Array.isArray(c.size) && c.size.length === 3 ? (c.size as V3) : [1, 1, 1];
      half = [size[0] / 2, size[1] / 2, size[2] / 2];
    } else if (c.type === "vfd_motor") {
      half = [0.2, 0.45, 0.17]; // the drive cabinet (process.ts): 0.4 x 0.9 x 0.34 m, standing on its origin
      centre = [0, 0.45, 0];
    }
    if (!half) continue;
    const local = toLocal(c, world);
    if ([0, 1, 2].every((i) => Math.abs(local[i] - centre[i]) <= half![i] + 0.02)) return true;
  }
  return false;
}

/**
 * A panel device (a button, lamp, selector or display) with no body behind it: a pedestal post
 * from under its plate to the floor, on a base plate. None when it is on a body.
 */
export function panelPedestal(g: ComponentGeometry, ctx: BuildContext, plateBottom: number, plateBack: number): Piece[] {
  if (onBody(g, ctx, [0, 0, plateBack - 0.01])) return [];
  return post(0, plateBack + 0.01, plateBottom, ctx.floorY - g.position[1], STEEL, PLATE, true, 0.04);
}
