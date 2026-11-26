// Parts drawn from the core's state frames: one box per part id, created when a part first
// appears and removed when the core removes it (the core decides which parts exist). With viewer
// physics (PLAN 1.12) each mesh takes its Rapier body's pose via setPose(); without it (Rapier
// failed to load) its target is the core's kinematic position. Either way the mesh eases toward its
// target every rendered frame, because poses arrive only with 20 Hz state frames (PLAN 2.0a: physics
// steps on core ticks, not between frames).
import * as THREE from "three";
import type { PartState } from "./api";
import { cartonGeometry, cartonMaterial } from "./carton";
import { NEUTRAL } from "./components/types";

const EASE = 0.35;
/** Product tones for colored parts (PLAN 2.7): muted, so they do not read as ISA-101 status colors. */
export const PART_COLORS: Record<string, number> = {
  red: 0xa8473c,
  green: 0x4f8a4c,
  blue: 0x3f6aa8,
  yellow: 0xc9a63a,
  white: 0xe2ded4,
  black: 0x2e2e2e,
};
/** A pose this far from the mesh is a jump (respawn, reset): snap instead of easing. */
const SNAP_M = 0.5;

const UP = new THREE.Vector3(0, 1, 0);

export class PartMeshes {
  readonly group = new THREE.Group();
  private meshes = new Map<
    string,
    { mesh: THREE.Mesh; target: THREE.Vector3; turn: THREE.Quaternion; physics: boolean }
  >();
  /** Part name -> cardboard tone, alternating by the order names first appear. */
  private tones = new Map<string, number>();
  /** Part name -> the code its emitter prints on it (PLAN 4.15b; scene document, emitter parts). */
  private codes = new Map<string, string | number>();

  /** The codes the scene's emitters give their parts, by part name (PLAN 5.10, 4.15b). */
  setCodes(codes: Map<string, string | number>): void {
    this.codes = codes;
  }

  /** A part's tone: its own colour (PLAN 2.7), else one of two cardboard tones by name. */
  private tone(name: string, color?: string | null): number {
    if (color && color in PART_COLORS) return PART_COLORS[color];
    let t = this.tones.get(name);
    if (t === undefined) {
      t = this.tones.size % 2 ? NEUTRAL.productAlt : NEUTRAL.product;
      this.tones.set(name, t);
    }
    return t;
  }

  /** Sync with a frame's part list. */
  update(parts: PartState[], yawOf: (p: PartState) => number = () => 0): void {
    const seen = new Set<string>();
    for (const p of parts) {
      seen.add(p.id);
      let entry = this.meshes.get(p.id);
      if (!entry) {
        // PLAN 4.15b: tape and label in the carton's own geometry, one material for every carton
        const code = this.codes.get(p.name);
        const mesh = new THREE.Mesh(cartonGeometry(p.size, this.tone(p.name, p.color), code === undefined ? null : String(code)), cartonMaterial());
        mesh.name = p.id;
        // parts opt in to shadows here (PLAN 4.14): they are solid, and they are not under a
        // component, so lighting.ts applyShadowRoles never sees them; their edge lines stay out
        mesh.castShadow = true;
        mesh.receiveShadow = true;
        mesh.position.set(...p.position);
        const edges = new THREE.LineSegments(
          new THREE.EdgesGeometry(new THREE.BoxGeometry(...p.size)), // the box's edges, not the tape's
          new THREE.LineBasicMaterial({ color: 0x3f3428 }),
        );
        mesh.add(edges);
        entry = { mesh, target: new THREE.Vector3(...p.position), turn: new THREE.Quaternion(), physics: false };
        this.meshes.set(p.id, entry);
        this.group.add(mesh);
      }
      if (!entry.physics) {
        entry.target.set(...p.position);
        // without physics (replay), the core's yaw (PLAN 2.5b) turns the mesh
        entry.turn.setFromAxisAngle(UP, THREE.MathUtils.degToRad(yawOf(p)));
      }
    }
    for (const [id, entry] of this.meshes) {
      if (!seen.has(id)) {
        this.group.remove(entry.mesh);
        entry.mesh.geometry.dispose();
        for (const child of entry.mesh.children) (child as THREE.LineSegments).geometry?.dispose();
        this.meshes.delete(id);
      }
    }
  }

  /** Pose from the physics world; from then on it is the mesh's target instead of the core position. */
  setPose(id: string, position: [number, number, number], rotation: [number, number, number, number]): void {
    const entry = this.meshes.get(id);
    if (!entry) return;
    entry.target.set(...position);
    entry.turn.set(...rotation);
    if (!entry.physics || entry.mesh.position.distanceTo(entry.target) > SNAP_M) {
      entry.mesh.position.copy(entry.target); // first pose, or a jump: no easing
      entry.mesh.quaternion.copy(entry.turn);
    }
    entry.physics = true;
  }

  /** Where each part is headed (the core's position without physics), for tests and replay. */
  targets(): Record<string, [number, number, number]> {
    return Object.fromEntries([...this.meshes].map(([id, e]) => [id, [e.target.x, e.target.y, e.target.z]]));
  }

  /** Call once per rendered frame. */
  animate(): void {
    for (const { mesh, target, turn } of this.meshes.values()) {
      mesh.position.lerp(target, EASE);
      mesh.quaternion.slerp(turn, EASE);
    }
  }

  /** Put every mesh at its target at once (PLAN 5.14f: a replay that seeks jumps, it does not
   * glide). */
  snap(): void {
    for (const { mesh, target, turn } of this.meshes.values()) {
      mesh.position.copy(target);
      mesh.quaternion.copy(turn);
    }
  }

  /** Every mesh within `metres` of its target (the strip waits for this before each still). */
  settled(metres = 1e-4): boolean {
    for (const { mesh, target } of this.meshes.values()) if (mesh.position.distanceTo(target) > metres) return false;
    return true;
  }

  /** Drop every mesh (the server restarted: part ids start again from P000001). */
  clear(): void {
    this.update([]);
  }

  get count(): number {
    return this.meshes.size;
  }
}
