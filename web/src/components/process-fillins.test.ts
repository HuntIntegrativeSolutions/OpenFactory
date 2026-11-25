// PLAN 5.9: the viewer draws a check valve (cover green passing forward, yellow passing back), a
// relief valve (cap yellow while lifted), a filter (band yellow at its dp switch) and an agitator
// (motor green while it runs, impeller turning while it draws power). Colour marks only status
// and the abnormal (ISA-101).
import * as THREE from "three";
import { describe, expect, it } from "vitest";
import { ISA101 } from "../isa101";
import { buildComponent } from ".";

const ctx = { floorY: 0 };
const line = { position: [0, 1, 0] as [number, number, number], rotation_deg: 0, points: [[-1, 1, 0], [0, 1, 0], [1, 1, 0]] };

function hex(o: THREE.Object3D | undefined): number {
  return ((o as THREE.Mesh).material as THREE.MeshStandardMaterial).color.getHex();
}

describe("process fill-ins in the viewer (PLAN 5.9)", () => {
  it("shows a check valve passing forward in green, backward in yellow, shut in grey", () => {
    const view = buildComponent({ id: "CV_01", type: "check_valve", description: "Check", ...line }, ctx);
    const cover = view.object.getObjectByName("cover");
    view.update({ open: true, flow_m3h: 3 });
    expect(hex(cover)).toBe(ISA101.running);
    view.update({ open: true, flow_m3h: -1 });
    expect(hex(cover)).toBe(ISA101.alarmMedium);
    view.update({ open: false, flow_m3h: 0 });
    expect(hex(cover)).toBe(ISA101.stopped);
    const arrow = view.object.getObjectByName("arrow")!;
    expect(new THREE.Vector3(0, 1, 0).applyQuaternion(arrow.quaternion).x).toBeCloseTo(1, 6);
  });

  it("shows a lifted relief valve's cap in yellow, and grey seated", () => {
    const view = buildComponent({ id: "PSV_01", type: "relief_valve", description: "Relief", ...line }, ctx);
    view.update({ lifted: true, flow_m3h: 2 });
    expect(hex(view.object.getObjectByName("cap"))).toBe(ISA101.alarmMedium);
    view.update({ lifted: false, flow_m3h: 0 });
    expect(hex(view.object.getObjectByName("cap"))).toBe(ISA101.stopped);
  });

  it("shows a filter's band in yellow at its dp switch", () => {
    const view = buildComponent({ id: "F_01", type: "filter", description: "Filter", dp_switch_kpa: 60, ...line }, ctx);
    view.update({ dp_kpa: 59.9 });
    expect(hex(view.object.getObjectByName("band"))).toBe(ISA101.stopped);
    view.update({ dp_kpa: 60 });
    expect(hex(view.object.getObjectByName("band"))).toBe(ISA101.alarmMedium);
  });

  it("stands an agitator's motor on its shaft at the tank's top, green while it runs", () => {
    const view = buildComponent({ id: "AG_01", type: "agitator", description: "Agitator", position: [0, 0.3, 0], rotation_deg: 0, impeller_diameter: 0.3, shaft_m: 1.7 }, ctx);
    const motor = view.object.getObjectByName("motor")!;
    expect(motor.position.y).toBeGreaterThan(1.7);
    view.update({ running: true, power_kw: 0.1 });
    expect(hex(motor)).toBe(ISA101.running);
    const impeller = view.object.getObjectByName("impeller")!;
    const before = impeller.rotation.y;
    view.update({ running: true, power_kw: 0 }); // uncoupled: it runs and draws nothing
    expect(impeller.rotation.y).toBe(before);
  });
});
