// "Nothing floats" (PLAN 4.15c item d, docs/look.md defect 1), told from the drawn geometry: a
// component's solid meshes are grouped into pieces that touch one another (their world boxes
// within `gap`), and each piece must reach the floor or touch a mesh of another component (a
// belt's frame, a stand, a panel). Beams, decals and outline volumes (marked noShadow) join
// nothing: a photo eye's two heads are two pieces, each needing its own support. Boxes are
// axis-aligned, so a piece near a body may pass when only its box touches; a piece that is clear
// of everything by more than `gap` is always found.
import * as THREE from "three";
import type { ComponentView } from "./components/types";

function solidMeshes(view: ComponentView): THREE.Mesh[] {
  const out: THREE.Mesh[] = [];
  const walk = (o: THREE.Object3D, hidden: boolean) => {
    if (!o.visible || o.userData.noShadow) return;
    const mesh = o as THREE.Mesh;
    if (mesh.isMesh && !hidden) {
      const m = mesh.material as THREE.Material;
      if (m.visible !== false && !(m.transparent && m.opacity < 0.5)) out.push(mesh);
    }
    for (const c of o.children) walk(c, hidden);
  };
  walk(view.object, false);
  return out;
}

function boxOf(mesh: THREE.Mesh): THREE.Box3 {
  return new THREE.Box3().setFromObject(mesh);
}

/** Pieces of touching boxes (union-find over the boxes grown by `gap`). */
function pieces(boxes: THREE.Box3[], gap: number): THREE.Box3[] {
  const parent = boxes.map((_, i) => i);
  const find = (i: number): number => (parent[i] === i ? i : (parent[i] = find(parent[i])));
  const grown = boxes.map((b) => b.clone().expandByScalar(gap));
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) if (grown[i].intersectsBox(boxes[j])) parent[find(i)] = find(j);
  }
  const out = new Map<number, THREE.Box3>();
  boxes.forEach((b, i) => {
    const root = find(i);
    out.set(root, (out.get(root) ?? new THREE.Box3()).union(b));
  });
  return [...out.values()];
}

/**
 * The views (ids) with a piece that touches neither the floor at `floorY` nor another view's
 * mesh, and where that piece is. `only` limits which views are checked (all are supports).
 */
export function floatingPieces(views: ComponentView[], floorY: number, gap = 0.01, only?: (v: ComponentView) => boolean): { id: string; at: [number, number, number] }[] {
  for (const v of views) v.object.updateMatrixWorld(true);
  const meshesOf = new Map(views.map((v) => [v.id, solidMeshes(v).map(boxOf)]));
  const found: { id: string; at: [number, number, number] }[] = [];
  for (const v of views) {
    if (only && !only(v)) continue;
    const own = meshesOf.get(v.id) ?? [];
    for (const piece of pieces(own, gap)) {
      if (piece.min.y <= floorY + gap) continue;
      const grown = piece.clone().expandByScalar(gap);
      let held = false;
      for (const [id, boxes] of meshesOf) {
        if (id === v.id) continue;
        if (boxes.some((b) => grown.intersectsBox(b))) {
          held = true;
          break;
        }
      }
      if (!held) found.push({ id: v.id, at: piece.getCenter(new THREE.Vector3()).toArray() as [number, number, number] });
    }
  }
  return found;
}
