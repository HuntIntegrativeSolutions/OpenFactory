// PLAN 5.11: surroundings are drawn as instances, one mesh per kind of part and finish, while each
// piece keeps its own group for picking, bounds, the label and the editor.
import * as THREE from "three";
import { describe, expect, it } from "vitest";
import type { ComponentGeometry } from "./api";
import { buildComponent, floorFor } from "./components";
import { partMatrix, SurroundingBatches, type PartSpec } from "./surroundings";

function part(kind: "box" | "cylinder", finish: string, at: [number, number, number], size: [number, number, number] = [0.2, 1, 0.2]): PartSpec {
  return { kind, finish, color: "#5f6b78", at, size, turn: [0, 0, 0] };
}

function piece(id: string, x: number, parts: PartSpec[], shape = "column"): ComponentGeometry {
  return { id, type: "scenery", description: id, position: [x, 0, 0], rotation_deg: 0, shape, size: [1, 1, 1], color: "#5f6b78", parts };
}

describe("surroundings (PLAN 5.11)", () => {
  const scene = [
    piece("COL_01", 0, [part("box", "paint", [0, 0.5, 0]), part("box", "paint", [0, 1.5, 0])]),
    piece("COL_02", 3, [part("box", "paint", [0, 0.5, 0]), part("cylinder", "metal", [0, 0.2, 0], [0.1, 0.4, 0.1])]),
    piece("WALL_01", 6, [part("box", "cladding", [0, 1, 0], [2, 2, 0.1])], "wall"),
  ];

  it("draws every part as an instance: one mesh per kind of part and finish", () => {
    const views = scene.map((g) => buildComponent(g, { floorY: 0 }));
    const world = new THREE.Scene();
    for (const v of views) world.add(v.object);
    const batches = new SurroundingBatches();
    batches.build(views);
    expect(batches.batches.map((b) => b.name).sort()).toEqual([
      "surroundings box/cladding", "surroundings box/paint", "surroundings cylinder/metal"]);
    expect(batches.instances).toBe(5);
    const paint = batches.batches.find((b) => b.name.endsWith("box/paint"))!;
    expect(paint.count).toBe(3);
    const m = new THREE.Matrix4();
    paint.getMatrixAt(2, m); // COL_02's first part
    expect(new THREE.Vector3().setFromMatrixPosition(m).toArray()).toEqual([3, 0.5, 0]);
    expect(paint.castShadow && paint.receiveShadow).toBe(true);
  });

  it("keeps each piece pickable and bounded by its own invisible proxies, which draw nothing", () => {
    const view = buildComponent(scene[0], { floorY: 0 });
    view.object.updateMatrixWorld(true);
    const proxies = view.object.children as THREE.Mesh[];
    expect(proxies).toHaveLength(2);
    expect(proxies.every((p) => (p.material as THREE.Material).visible === false)).toBe(true);
    const box = new THREE.Box3().setFromObject(view.object);
    expect(box.min.toArray()).toEqual([-0.1, 0, -0.1]);
    expect(box.max.toArray()).toEqual([0.1, 2, 0.1]);
    const ray = new THREE.Raycaster(new THREE.Vector3(0, 1, 5), new THREE.Vector3(0, 0, -1));
    expect(ray.intersectObject(view.object, true).length).toBeGreaterThan(0);
    expect(view.labelAnchor.y).toBeCloseTo(2.1);
  });

  it("moves a piece's instances with its group when synced (the editor's drag)", () => {
    const views = scene.map((g) => buildComponent(g, { floorY: 0 }));
    const batches = new SurroundingBatches();
    batches.build(views);
    views[2].object.position.x = 10;
    batches.sync();
    const clad = batches.batches.find((b) => b.name.endsWith("box/cladding"))!;
    const m = new THREE.Matrix4();
    clad.getMatrixAt(0, m);
    expect(new THREE.Vector3().setFromMatrixPosition(m).x).toBe(10);
  });

  it("turns a part y·z·x, as the core's footprints do", () => {
    const m = partMatrix({ ...part("box", "paint", [0, 0, 0], [1, 1, 1]), turn: [0, Math.PI / 2, 0] });
    const x = new THREE.Vector3(1, 0, 0).applyMatrix4(m);
    expect([x.x, x.y, x.z].map((v) => Math.round(v * 1e9) / 1e9)).toEqual([0, 0, -1]);
    // about two axes, where the order shows: the core's surroundings.rotation gives these columns
    // (Ry·Rz·Rx); a turn of one axis alone, as above, reads the same in every order
    const round = (v: THREE.Vector3) => v.toArray().map((n) => Math.round(n * 1e9) / 1e9 + 0);
    const at = (turn: [number, number, number], v: [number, number, number]) =>
      round(new THREE.Vector3(...v).applyMatrix4(partMatrix({ ...part("box", "paint", [0, 0, 0], [1, 1, 1]), turn })));
    expect(at([Math.PI / 2, Math.PI / 2, 0], [0, 1, 0])).toEqual([1, 0, 0]);
    expect(at([Math.PI / 2, Math.PI / 2, 0], [1, 0, 0])).toEqual([0, 0, -1]);
    expect(at([Math.PI / 2, 0, Math.PI / 2], [1, 0, 0])).toEqual([0, 1, 0]);
    expect(at([Math.PI / 2, 0, Math.PI / 2], [0, 1, 0])).toEqual([0, 0, 1]);
  });

  it("never sets the floor: surroundings stand on the one the plant sets", () => {
    const belt: ComponentGeometry = { id: "CONV_01", type: "belt_conveyor", description: "b", position: [0, 0, 0], rotation_deg: 0 };
    expect(floorFor([belt, piece("COL_09", 0, [part("box", "paint", [0, 0.5, 0])])])).toBe(-0.75);
    expect(floorFor([{ ...piece("COL_09", 0, [part("box", "paint", [0, 0.5, 0])]), position: [0, -0.75, 0] }])).toBe(-0.75);
  });
});
