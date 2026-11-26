// Fixed detail drawn by code (PLAN 4.15c): brackets, posts, guard rails, a conveyor's motor and
// gearbox, an emitter's hopper, a remover's chute. A component's pieces are merged into one mesh
// per colour, and every component shares one material per colour, so a conveyor's rails, posts
// and drive cost a draw call or two, not one per piece (PLAN 4.15c item e). Every size and place
// comes from the component's own geometry and its neighbours' (scene JSON stays the only source of
// geometry); nothing here knows a position. Visual only: physics and the core never see it.
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";

/** A box, or a cylinder along x, y or z; a cylinder's size is [radius, length, radius]. */
export interface Piece {
  shape: "box" | "xcyl" | "ycyl" | "zcyl";
  size: [number, number, number];
  at: [number, number, number];
  color: number;
  /** A box turned about z (radians): a sloping chute side or a brace. */
  tilt?: number;
  /** Then turned about y (radians), +x toward -z as three turns it. */
  yaw?: number;
}

const materials = new Map<number, THREE.MeshStandardMaterial>();

/** The one lit material every component's detail of this colour shares (painted steel). */
export function detailMaterial(color: number): THREE.MeshStandardMaterial {
  let m = materials.get(color);
  if (!m) {
    m = new THREE.MeshStandardMaterial({ color, roughness: 0.6, metalness: 0.25 });
    materials.set(color, m);
  }
  return m;
}

function geometryOf(piece: Piece): THREE.BufferGeometry {
  const [x, y, z] = piece.size;
  let g: THREE.BufferGeometry;
  if (piece.shape === "box") g = new THREE.BoxGeometry(x, y, z);
  else {
    g = new THREE.CylinderGeometry(x, x, y, 16);
    if (piece.shape === "xcyl") g.rotateZ(Math.PI / 2);
    if (piece.shape === "zcyl") g.rotateX(Math.PI / 2);
  }
  if (piece.tilt) g.rotateZ(piece.tilt);
  if (piece.yaw) g.rotateY(piece.yaw);
  g.translate(...piece.at);
  return g;
}

/**
 * The pieces merged into one mesh per colour, named `name` (and the colour when there are
 * several). Empty for no pieces.
 */
export function merged(pieces: Piece[], name: string): THREE.Mesh[] {
  const byColor = new Map<number, THREE.BufferGeometry[]>();
  for (const p of pieces) byColor.set(p.color, [...(byColor.get(p.color) ?? []), geometryOf(p)]);
  const out: THREE.Mesh[] = [];
  for (const [color, geometries] of byColor) {
    const geometry = geometries.length === 1 ? geometries[0] : mergeGeometries(geometries, false);
    if (geometries.length > 1) for (const g of geometries) g.dispose();
    const mesh = new THREE.Mesh(geometry, detailMaterial(color));
    mesh.name = byColor.size === 1 ? name : `${name} #${color.toString(16).padStart(6, "0")}`;
    mesh.userData.detail = name;
    out.push(mesh);
  }
  return out;
}

/** A plain box piece. */
export function boxPiece(size: [number, number, number], at: [number, number, number], color: number, tilt?: number): Piece {
  return { shape: "box", size, at, color, tilt };
}

/**
 * A square post from `top` down to `bottom` (local y) at (x, z), with a base plate where it meets
 * the floor (`onFloor`) or a flat foot where it meets a body.
 */
export function post(x: number, z: number, top: number, bottom: number, color: number, plate: number, onFloor = true, side = 0.04): Piece[] {
  const h = top - bottom;
  if (h <= 0.005) return [];
  const pieces: Piece[] = [boxPiece([side, h, side], [x, bottom + h / 2, z], color)];
  if (onFloor) pieces.push(boxPiece([side * 3, 0.012, side * 3], [x, bottom + 0.006, z], plate));
  return pieces;
}

/** A bar of `thick` x `tall` section from point a to point b, level (their y averaged). */
export function bar(a: [number, number, number], b: [number, number, number], thick: number, tall: number, color: number): Piece {
  const dx = b[0] - a[0];
  const dz = b[2] - a[2];
  const length = Math.hypot(dx, dz);
  return {
    shape: "box",
    size: [length, tall, thick],
    at: [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2],
    color,
    yaw: Math.atan2(-dz, dx),
  };
}
