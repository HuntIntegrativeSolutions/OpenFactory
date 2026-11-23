// PLAN 5.8b (ADR-0007 decision 16): the viewer draws ducts (round or rectangular, along their
// points), fans turning, damper blades at their position, inlet and outlet hoods and plenums, in
// neutral greys; a fan running in ISA-101 green. Temperatures are values, not hues. The bodies
// match the core's footprints (core/footprints.py), which lint's W217 checks.
import * as THREE from "three";
import { describe, expect, it } from "vitest";
import { ISA101 } from "../isa101";
import { buildComponent } from ".";

const ctx = { floorY: 0 };
const at = [2, 1, 0] as [number, number, number];
const base = { description: "Air item", position: at, rotation_deg: 0 };

function bounds(o: THREE.Object3D): THREE.Box3 {
  o.updateMatrixWorld(true);
  return new THREE.Box3().setFromObject(o);
}

describe("the air network in the viewer (PLAN 5.8b)", () => {
  it("draws a rectangular duct as one box per run, at its width and height", () => {
    const view = buildComponent({ ...base, id: "DU_01", type: "duct", width: 0.5, height: 0.4,
      points: [[0, 1, 0], [3, 1, 0], [3, 1, 2]] }, ctx);
    const segments: THREE.Mesh[] = [];
    view.object.traverse((o) => { if (o.name.startsWith("segment")) segments.push(o as THREE.Mesh); });
    expect(segments.length).toBe(2);
    const first = bounds(segments[0]);
    expect(first.max.x - first.min.x).toBeCloseTo(3, 2);
    expect(first.max.y - first.min.y).toBeCloseTo(0.4, 2);
    expect(first.max.z - first.min.z).toBeCloseTo(0.5, 2);
  });

  it("draws a round duct as a cylinder of its diameter", () => {
    const view = buildComponent({ ...base, id: "DU_02", type: "duct", diameter: 0.3,
      points: [[0, 1, 0], [2, 1, 0]] }, ctx);
    const seg = view.object.getObjectByName("segment0") as THREE.Mesh;
    expect(seg.geometry).toBeInstanceOf(THREE.CylinderGeometry);
    const b = bounds(seg);
    expect(b.max.y - b.min.y).toBeCloseTo(0.3, 2);
  });

  it("turns a fan's wheel with its speed, green while it runs", () => {
    const view = buildComponent({ ...base, id: "FAN_01", type: "fan", points: [[0, 1, 0], at, [4, 1, 0]] }, ctx);
    const housing = view.object.getObjectByName("housing") as THREE.Mesh;
    const wheel = view.object.getObjectByName("wheel") as THREE.Object3D;
    const b = bounds(housing);
    expect(b.max.x - b.min.x).toBeCloseTo(0.7, 2); // the footprint's 0.35 each side
    view.update({ running: false, speed: 0 });
    expect((housing.material as THREE.MeshStandardMaterial).color.getHex()).toBe(ISA101.stopped);
    const before = wheel.rotation.z;
    view.update({ running: true, speed: 100 });
    expect(wheel.rotation.z).not.toBe(before);
    expect((housing.material as THREE.MeshStandardMaterial).color.getHex()).toBe(ISA101.running);
  });

  it("sets a damper's blades across the flow shut and along it open", () => {
    const view = buildComponent({ ...base, id: "DMP_01", type: "damper", width: 0.4, height: 0.3,
      points: [[0, 1, 0], at, [4, 1, 0]] }, ctx);
    const blades: THREE.Object3D[] = [];
    view.object.traverse((o) => { if (o.name === "blade") blades.push(o); });
    expect(blades.length).toBeGreaterThan(1);
    view.update({ position: 0 });
    expect(blades[0].rotation.z).toBeCloseTo(0, 6);
    view.update({ position: 100 });
    expect(Math.abs(blades[0].rotation.z)).toBeCloseTo(Math.PI / 2, 6);
    const frame = bounds(view.object.getObjectByName("frame") as THREE.Object3D);
    expect(frame.max.z - frame.min.z).toBeCloseTo(0.4 + 0.08, 2); // the footprint's face + 0.04
  });

  it("draws inlet and outlet hoods and a plenum the size of their footprints", () => {
    for (const [type, size] of [["air_inlet", [0.5, 0.5, 0.24]], ["air_outlet", [0.5, 0.5, 0.24]], ["air_junction", [0.4, 0.4, 0.4]]] as const) {
      const view = buildComponent({ ...base, id: "X_01", type }, ctx);
      const b = bounds(view.object.getObjectByName("body") as THREE.Object3D);
      expect(b.max.x - b.min.x).toBeCloseTo(size[0], 2);
      expect(b.max.y - b.min.y).toBeCloseTo(size[1], 2);
      expect(b.max.z - b.min.z).toBeCloseTo(size[2], 2);
    }
  });

  it("draws a coil's air side runs at duct size, not as a pipe", () => {
    const view = buildComponent({
      ...base, id: "HC_01", type: "heat_exchanger", width: 0.6, height: 1.2, depth: 0.4,
      hot_points: [[0, 1, 0], [1.9, 1, 0], [1.9, 0.2, 0], [0, 0.2, 0]],
      cold_points: [[0, 1, 2], [2.1, 1, 0.3], [2.1, 1, -0.3], [4, 1, 2]], cold_fluid: "air",
    }, ctx);
    const cold = view.object.getObjectByName("cold-runs") as THREE.Group;
    const seg = cold.children.find((c) => c.name.startsWith("segment")) as THREE.Mesh;
    const b = bounds(seg);
    expect(Math.min(b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z)).toBeGreaterThan(0.2);
  });
});
