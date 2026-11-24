// PLAN 5.8c (ADR-0007 decisions 9, 10 and 16): the viewer draws a burner's flame only while its
// `flame` signal is true, its casing alarm yellow under `flame_out`; a dryer's drum with its
// product as a carrier's ridge; and a banner with the burner's sentence while a scene with a burner
// is open. Colour marks only status and the abnormal (ISA-101).
import * as THREE from "three";
import { describe, expect, it } from "vitest";
import { BURNER_SENTENCE, burnerBannerText } from "../burnerbanner";
import { ISA101 } from "../isa101";
import { buildComponent } from ".";

const ctx = { floorY: 0 };

function hex(o: THREE.Object3D | undefined): number {
  return ((o as THREE.Mesh).material as THREE.MeshStandardMaterial).color.getHex();
}

describe("burner and dryer in the viewer (PLAN 5.8c)", () => {
  it("shows a burner's flame only while its flame signal is true, and flame_out in yellow", () => {
    const view = buildComponent({ id: "BRN_01", type: "burner", description: "Burner",
      position: [0, 1, 0], rotation_deg: 0, points: [[-1, 1, 0], [0, 1, 0], [1, 1, 0]] }, ctx);  // prettier-ignore
    const flame = view.object.getObjectByName("flame")!;
    view.update({ flame: false });
    expect(flame.visible).toBe(false);
    view.update({ flame: true });
    expect(flame.visible).toBe(true);
    view.update({ flame: false, flame_out: true });
    expect(flame.visible).toBe(false);
    expect(hex(view.object.getObjectByName("casing"))).toBe(ISA101.alarmMedium);
  });

  it("draws a dryer's product as a ridge along its drum and its motor green while it turns", () => {
    const view = buildComponent({ id: "DRY_01", type: "dryer", description: "Dryer",
      position: [0, 1, 0], rotation_deg: 0, length: 6, diameter: 1.5, points: [] }, ctx);  // prettier-ignore
    view.update({ turning: true, load: [1, 0.5, ...Array(14).fill(0)], plugged: false });
    const load: THREE.Object3D[] = [];
    view.object.traverse((o) => o.name === "load" && load.push(o));
    expect(load.length).toBe(16);
    expect(load.map((o) => o.visible).slice(0, 3)).toEqual([true, true, false]);
    expect(load[1].scale.y).toBeCloseTo(load[0].scale.y / 2, 6);
    expect(hex(view.object.getObjectByName("motor"))).toBe(ISA101.running);
    const drum = new THREE.Box3().setFromObject(view.object.getObjectByName("drum")!);
    expect(drum.max.x - drum.min.x).toBeCloseTo(6, 2);
    view.update({ turning: false, load: [], plugged: true });
    expect(hex(view.object.getObjectByName("motor"))).toBe(ISA101.stopped);
    expect(hex(view.object.getObjectByName("plug"))).toBe(ISA101.alarmMedium);
  });

  it("puts the burner's sentence in a banner for a scene with a burner, and none without", () => {
    expect(BURNER_SENTENCE).toBe("This scene models no burner management and no combustion safety.");
    expect(burnerBannerText(["fan", "burner", "dryer"])).toBe(BURNER_SENTENCE);
    expect(burnerBannerText(["fan", "duct"])).toBeNull();
  });
});
