// PLAN 4.15c item c (ruling 5 of 2026-11-26): a status colour that says running while nothing
// runs is wrong information. For every type that shows running, the test reads its status
// surfaces with the component idle and with it running: running green only while it runs (or,
// for a supply or drain end, while liquid passes it), stopped grey otherwise; and an emitter shows
// no status at all.
import * as THREE from "three";
import { describe, expect, it } from "vitest";
import type { ComponentGeometry } from "../api";
import { ISA101 } from "../isa101";
import { buildComponent } from "./index";

const ctx = { floorY: -1 };

function geom(type: string, extra: Record<string, unknown> = {}): ComponentGeometry {
  return { id: `${type.toUpperCase()}_01`, type, description: type, position: [0, 0.5, 0], rotation_deg: 0, ...extra };
}

/** The colours of the view's status surfaces (unlit, exact), as hex. */
function statusColours(object: THREE.Object3D): number[] {
  const out: number[] = [];
  object.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (!mesh.isMesh || !o.visible) return;
    const m = mesh.material as THREE.Material;
    if (m instanceof THREE.MeshBasicMaterial && m.toneMapped === false) out.push(m.color.getHex());
  });
  return out;
}

const line = { points: [[-1, 0.5, 0], [0, 0.5, 0], [1, 0.5, 0]] };

/** type, its geometry, its state idle and running */
const CASES: [string, ComponentGeometry, Record<string, unknown>, Record<string, unknown>][] = [
  ["pump", geom("pump", line), { running: false, flow_m3h: 0 }, { running: true, flow_m3h: 5 }],
  ["fan", geom("fan", line), { running: false }, { running: true }],
  ["agitator", geom("agitator", { impeller_diameter: 0.3, shaft_m: 1.2 }), { running: false, power_kw: 0 }, { running: true, power_kw: 0.1 }],
  ["heater", geom("heater"), { power_kw: 0 }, { power_kw: 12 }],
  ["vfd_motor", geom("vfd_motor"), { running: false, fault: false }, { running: true, fault: false }],
  ["supply", geom("supply"), { flow_m3h: 0 }, { flow_m3h: 2 }],
  ["drain", geom("drain"), { flow_m3h: 0 }, { flow_m3h: 2 }],
  ["rotary_airlock", geom("rotary_airlock", line), { running: false, rate_kg_s: 0 }, { running: true, rate_kg_s: 1 }],
  ["screw_conveyor", geom("screw_conveyor", { length: 3, diameter: 0.25 }), { running: false, turning: false }, { running: true, turning: true }],
  ["bucket_elevator", geom("bucket_elevator", { height: 8, width: 0.5 }), { running: false }, { running: true }],
  ["bulk_belt", geom("bulk_belt", line), { running: false }, { running: true }],
  ["bulk_supply", geom("bulk_supply"), { rate_kg_s: 0 }, { rate_kg_s: 1 }],
  ["bulk_discharge", geom("bulk_discharge"), { rate_kg_s: 0 }, { rate_kg_s: 1 }],
];

describe("status follows state on every type that runs (PLAN 4.15c)", () => {
  for (const [type, g, idle, running] of CASES) {
    it(`${type}: stopped grey while idle, running green only while it runs`, () => {
      const view = buildComponent(g, ctx);
      view.update(idle);
      const still = statusColours(view.object);
      expect(still, `${type} idle shows running`).not.toContain(ISA101.running);
      expect(still, `${type} idle shows no stopped grey`).toContain(ISA101.stopped);
      view.update(running);
      expect(statusColours(view.object), `${type} running shows no running green`).toContain(ISA101.running);
      view.update(idle);
      expect(statusColours(view.object), `${type} stays green after it stops`).not.toContain(ISA101.running);
    });
  }

  it("box_emitter: no status colour at all, enabled or not (its frame is not a status)", () => {
    const view = buildComponent(geom("box_emitter", { parts: [{ name: "carton", size: [0.3, 0.2, 0.3] }] }), ctx);
    for (const enabled of [false, true]) {
      view.update({ enabled });
      expect(statusColours(view.object)).toEqual([]);
    }
  });
});
