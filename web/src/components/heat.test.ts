// PLAN 5.8a (ADR-0007 decision 16): the viewer draws a heat exchanger's frame and plate pack at
// its origin and each side's runs through the core's points, in neutral greys; fouled plates in
// alarm yellow (ISA-101: colour marks only what is abnormal; temperatures are values, not hues).
import * as THREE from "three";
import { describe, expect, it } from "vitest";
import { ISA101 } from "../isa101";
import { buildComponent } from ".";

const ctx = { floorY: 0 };
const hx = {
  id: "HX_01", type: "heat_exchanger", description: "Plate Heat Exchanger",
  position: [2, 0, 1] as [number, number, number], rotation_deg: 0, width: 0.4, height: 1.0, depth: 0.6,
  hot_points: [[0, 1, 0], [1.9, 0.8, 0.58], [1.9, 0.2, 0.58], [4, 0.2, 0]],
  cold_points: [[0, 0.2, 2], [2.1, 0.2, 0.58], [2.1, 0.8, 0.58], [4, 0.8, 2]],
};

describe("the heat exchanger in the viewer (PLAN 5.8a)", () => {
  it("stands its frame on its origin, as tall as its height", () => {
    const view = buildComponent(hx, ctx);
    const plates = view.object.getObjectByName("plates") as THREE.Mesh;
    expect(plates).toBeDefined();
    const bounds = new THREE.Box3().setFromObject(view.object.getObjectByName("body") as THREE.Object3D);
    expect(bounds.min.y).toBeCloseTo(0, 3);
    expect(bounds.max.y).toBeCloseTo(1.0, 2);
    expect((bounds.min.x + bounds.max.x) / 2).toBeCloseTo(2, 3);
  });

  it("runs each side from its ends through its connections", () => {
    const view = buildComponent(hx, ctx);
    const stubs: THREE.Object3D[] = [];
    view.object.traverse((o) => { if (o.name === "connection") stubs.push(o); });
    expect(stubs.length).toBe(4);
    for (const side of ["hot", "cold"]) {
      const runs = view.object.getObjectByName(`${side}-runs`) as THREE.Group;
      // in and out, never a pipe outside between its two connections
      expect(runs.children.filter((c) => c.name.startsWith("segment")).length).toBe(2);
    }
  });

  it("turns fouled plates alarm yellow and leaves clean ones grey", () => {
    const view = buildComponent(hx, ctx);
    const plates = view.object.getObjectByName("plates") as THREE.Mesh;
    view.update({ duty_kw: 40, fouled: false });
    const clean = (plates.material as THREE.MeshStandardMaterial).color.getHex();
    expect(clean).not.toBe(ISA101.alarmMedium);
    view.update({ duty_kw: 20, fouled: true });
    expect((plates.material as THREE.MeshStandardMaterial).color.getHex()).toBe(ISA101.alarmMedium);
  });
});
