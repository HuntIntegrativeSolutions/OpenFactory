// PLAN 5.10: the viewer draws an incline's belt on its slope with plumb legs, a code reader's beam
// green on a read and yellow on a no-read, and a scale's platform under the belt it weighs.
import * as THREE from "three";
import { describe, expect, it } from "vitest";
import { ISA101 } from "../isa101";
import { buildComponent } from ".";

const ctx = { floorY: -0.8 };

function hex(o: THREE.Object3D | undefined): number {
  return ((o as THREE.Mesh).material as THREE.MeshStandardMaterial).color.getHex();
}

describe("discrete fill-ins in the viewer (PLAN 5.10)", () => {
  it("pitches an incline's belt by its incline_deg and stands its legs plumb", () => {
    const view = buildComponent({ id: "CONV_02", type: "belt_conveyor", description: "Incline", position: [0, 0, 0], rotation_deg: 0, length: 2, width: 0.5, incline_deg: 15 }, ctx);
    const pitched = view.object.getObjectByName("incline")!;
    expect(pitched.rotation.z).toBeCloseTo((15 * Math.PI) / 180, 9);
    const belt = view.object.getObjectByName("belt")!;
    expect(belt.parent).toBe(pitched);
    const end = new THREE.Vector3(2, 0, 0);
    pitched.localToWorld(end);
    view.object.updateMatrixWorld(true);
    expect(pitched.localToWorld(new THREE.Vector3(2, 0, 0)).y).toBeCloseTo(2 * Math.sin((15 * Math.PI) / 180), 6);
    const legs = view.object.children.filter((c) => c !== pitched);
    expect(legs.length).toBe(4);
    for (const leg of legs) expect(leg.rotation.z).toBe(0);
  });

  it("draws a level belt with no pitched frame", () => {
    const view = buildComponent({ id: "CONV_01", type: "belt_conveyor", description: "Belt", position: [0, 0, 0], rotation_deg: 0, length: 2, width: 0.5 }, ctx);
    expect(view.object.getObjectByName("incline")).toBeUndefined();
  });

  it("shows a code reader's beam green on a read and yellow on a no-read", () => {
    const view = buildComponent({ id: "BCR_01", type: "code_reader", description: "Reader", position: [0, 1, 0], rotation_deg: 0, axis: "-y", beam_length: 0.5 }, ctx);
    const beam = view.object.getObjectByName("beam");
    view.update({ reading: true, no_read: false, distance_m: 0.3 });
    expect(hex(beam)).toBe(ISA101.running);
    view.update({ reading: false, no_read: true, distance_m: 0.3 });
    expect(hex(beam)).toBe(ISA101.alarmMedium);
    view.update({ reading: false, no_read: false, distance_m: 0.5 });
    expect(hex(beam)).toBe(ISA101.stopped);
    expect(view.object.getObjectByName("head")).toBeDefined();
  });

  it("draws a scale's platform under the belt top, its length by its width", () => {
    const view = buildComponent({ id: "WT_01", type: "scale", description: "Scale", position: [1, 0.5, 0], rotation_deg: 0, length: 0.8, width: 0.5 }, ctx);
    const plate = view.object.getObjectByName("platform") as THREE.Mesh<THREE.BoxGeometry>;
    expect(plate.geometry.parameters.width).toBeCloseTo(0.8, 9);
    expect(plate.position.y).toBeLessThan(-0.02); // below the belt's underside
  });
});
