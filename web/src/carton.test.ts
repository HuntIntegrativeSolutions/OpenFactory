// PLAN 4.15b: cartons drawn by code, a tape strip along the top and a label on one side, with no
// draw call added per carton (docs/look.md, "Detail by kind of body").
import * as THREE from "three";
import { describe, expect, it } from "vitest";
import type { PartState } from "./api";
import { NEUTRAL } from "./components/types";
import { PART_COLORS, PartMeshes } from "./parts";

function part(extra: Partial<PartState> = {}): PartState {
  return { id: "P000001", name: "carton", size: [0.3, 0.2, 0.3], position: [0, 0.1, 0], carrier: null, ...extra };
}

/** The distinct vertex colours of a mesh, as sRGB hex. */
function colours(mesh: THREE.Mesh): Set<number> {
  const c = mesh.geometry.getAttribute("color");
  const out = new Set<number>();
  const color = new THREE.Color();
  for (let i = 0; i < c.count; i++) out.add(color.setRGB(c.getX(i), c.getY(i), c.getZ(i), THREE.LinearSRGBColorSpace).getHex());
  return out;
}

/** Vertices of a given colour, and where they lie. */
function where(mesh: THREE.Mesh, hex: number): THREE.Box3 {
  const c = mesh.geometry.getAttribute("color");
  const p = mesh.geometry.getAttribute("position");
  const color = new THREE.Color();
  const box = new THREE.Box3();
  for (let i = 0; i < c.count; i++) {
    if (color.setRGB(c.getX(i), c.getY(i), c.getZ(i), THREE.LinearSRGBColorSpace).getHex() === hex) {
      box.expandByPoint(new THREE.Vector3(p.getX(i), p.getY(i), p.getZ(i)));
    }
  }
  return box;
}

const TAPE = 0x8c7356;

describe("cartons (PLAN 4.15b)", () => {
  it("draw a carton as one mesh and its edge lines: no draw call added for tape or label", () => {
    const parts = new PartMeshes();
    parts.update([part()]);
    const mesh = parts.group.children[0] as THREE.Mesh;
    const drawn: THREE.Object3D[] = [];
    mesh.traverse((o) => { if ((o as THREE.Mesh).isMesh || (o as THREE.LineSegments).isLineSegments) drawn.push(o); });
    expect(drawn).toHaveLength(2); // the carton and its outline, as before 4.15b
    expect((mesh.material as THREE.MeshStandardMaterial).vertexColors).toBe(true);
  });

  it("carry a tape strip along the top and a paper label on one side face, in cardboard", () => {
    const parts = new PartMeshes();
    parts.update([part()]);
    const mesh = parts.group.children[0] as THREE.Mesh;
    const tones = colours(mesh);
    expect(tones.has(NEUTRAL.product)).toBe(true);
    expect(tones.has(TAPE)).toBe(true);
    const tape = where(mesh, TAPE);
    expect(tape.max.y).toBeGreaterThan(0.1); // on the top face
    expect(tape.max.x - tape.min.x).toBeGreaterThanOrEqual(0.3); // the whole length
    expect(tape.max.z - tape.min.z).toBeLessThan(0.1); // a strip, not the whole lid
    const label = [...tones].find((t) => t !== NEUTRAL.product && t !== TAPE && t !== 0x2e2e2e)!;
    const box = where(mesh, label);
    expect(box.min.z).toBeGreaterThan(0.149); // on the +z face
    expect(box.max.x - box.min.x).toBeLessThan(0.3);
  });

  it("print the part's code on its label when the emitter gives one, and none when it does not", () => {
    const withCode = new PartMeshes();
    withCode.setCodes(new Map([["carton", 101]]));
    withCode.update([part()]);
    const plain = new PartMeshes();
    plain.update([part()]);
    const ink = 0x2e2e2e;
    expect(colours(withCode.group.children[0] as THREE.Mesh).has(ink)).toBe(true);
    expect(colours(plain.group.children[0] as THREE.Mesh).has(ink)).toBe(false);
  });

  it("keep a coloured part's own colour on its body", () => {
    const parts = new PartMeshes();
    parts.update([part({ color: "red" })]);
    expect(colours(parts.group.children[0] as THREE.Mesh).has(PART_COLORS.red)).toBe(true);
  });
});
