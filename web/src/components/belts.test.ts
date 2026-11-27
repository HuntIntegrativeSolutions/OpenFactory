// PLAN 4.15b: the two belt views and the belt's visible motion (docs/look.md, "Two views").
// Status view: the belt surface is status green or grey, exact and unlit; motion shows as short
// marks along the belt's two edges, so the middle of the belt (where the status-colour pixel test
// reads, tests/integration/test_status_colors.py) is never crossed by a mark. Realistic view: dark
// lit rubber with marks across it, and the status on a lamp at the drive end.
import * as THREE from "three";
import { describe, expect, it } from "vitest";
import type { ComponentGeometry } from "../api";
import { ISA101 } from "../isa101";
import { buildComponent } from "./index";

const ctx = { floorY: -0.75 };

function belt(extra: Record<string, unknown> = {}, type = "belt_conveyor"): ComponentGeometry {
  return { id: "CONV_01", type, description: "belt", position: [0, 0, 0], rotation_deg: 0, length: 4, width: 0.5, ...extra };
}

function hex(o: THREE.Object3D | undefined): number {
  return ((o as THREE.Mesh).material as THREE.MeshBasicMaterial).color.getHex();
}

/** Each instance's local position. */
function instances(mesh: THREE.InstancedMesh): THREE.Vector3[] {
  const m = new THREE.Matrix4();
  return Array.from({ length: mesh.count }, (_, i) => {
    mesh.getMatrixAt(i, m);
    return new THREE.Vector3().setFromMatrixPosition(m);
  });
}

function marks(view: ReturnType<typeof buildComponent>, name: string): THREE.InstancedMesh {
  const mesh = view.object.getObjectByName(name) as THREE.InstancedMesh | undefined;
  expect(mesh, `no ${name}`).toBeInstanceOf(THREE.InstancedMesh);
  return mesh!;
}

describe("belt views (PLAN 4.15b)", () => {
  it("status view: marks run along the two edges only, clear of the belt's middle", () => {
    const view = buildComponent(belt(), ctx);
    const edge = marks(view, "edge marks");
    expect(edge.visible).toBe(true);
    expect(marks(view, "rubber marks").visible).toBe(false);
    const halfWidth = 0.25;
    for (const p of instances(edge)) {
      expect(Math.abs(p.z)).toBeGreaterThan(halfWidth - 0.06); // within 6 cm of an edge
      expect(Math.abs(p.z)).toBeLessThan(halfWidth);
    }
    // the mark's own depth (z) keeps it inside that band
    const size = new THREE.Box3().setFromBufferAttribute(edge.geometry.getAttribute("position") as THREE.BufferAttribute);
    expect(size.max.z - size.min.z).toBeLessThanOrEqual(0.04);
    // the belt itself is a status surface, exact and unlit
    view.update({ running: true, travel_m: 0 });
    expect(hex(view.object.getObjectByName("belt"))).toBe(ISA101.running);
    expect((view.object.getObjectByName("belt") as THREE.Mesh).material).toBeInstanceOf(THREE.MeshBasicMaterial);
  });

  it("realistic view: lit dark rubber with marks across it, status on a lamp at the drive end", () => {
    const view = buildComponent(belt(), { ...ctx, beltView: "realistic" });
    const surface = view.object.getObjectByName("belt") as THREE.Mesh;
    expect(surface.material).toBeInstanceOf(THREE.MeshStandardMaterial); // lit, not a status colour
    const rubber = (surface.material as THREE.MeshStandardMaterial).color;
    expect(Math.max(rubber.r, rubber.g, rubber.b)).toBeLessThan(0.05); // dark grey-black (linear)
    expect(marks(view, "rubber marks").visible).toBe(true);
    expect(marks(view, "edge marks").visible).toBe(false);
    const lamp = view.object.getObjectByName("drive lamp") as THREE.Mesh;
    expect(lamp.visible).toBe(true);
    expect(lamp.material).toBeInstanceOf(THREE.MeshBasicMaterial);
    view.update({ running: false, travel_m: 0 });
    expect(hex(lamp)).toBe(ISA101.stopped);
    view.update({ running: true, travel_m: 0 });
    expect(hex(lamp)).toBe(ISA101.running);
    expect(surface.material).toBeInstanceOf(THREE.MeshStandardMaterial); // running changes no belt colour
    // the lamp sits at the drive (discharge) end
    view.object.updateMatrixWorld(true);
    expect(lamp.getWorldPosition(new THREE.Vector3()).x).toBeGreaterThan(3.5);
  });

  it("switches view in place, and the status view's belt keeps following state", () => {
    const view = buildComponent(belt(), ctx);
    view.update({ running: true, travel_m: 0 });
    view.setBeltView!("realistic");
    expect((view.object.getObjectByName("belt") as THREE.Mesh).material).toBeInstanceOf(THREE.MeshStandardMaterial);
    expect(hex(view.object.getObjectByName("drive lamp"))).toBe(ISA101.running);
    view.setBeltView!("status");
    expect(hex(view.object.getObjectByName("belt"))).toBe(ISA101.running);
    expect(view.object.getObjectByName("drive lamp")!.visible).toBe(false);
    view.update({ running: false, travel_m: 0 });
    expect(hex(view.object.getObjectByName("belt"))).toBe(ISA101.stopped);
  });

  it("the marks travel speed x time with the core's travel_m, in both views, and stand still when stopped", () => {
    for (const beltView of ["status", "realistic"] as const) {
      const view = buildComponent(belt(), { ...ctx, beltView });
      const mesh = marks(view, beltView === "status" ? "edge marks" : "rubber marks");
      const speed = 0.5;
      const at = (t: number) => {
        view.update({ running: true, travel_m: speed * t });
        return instances(mesh).map((p) => p.x);
      };
      const start = at(10);
      const later = at(10.12); // 6 cm on
      start.forEach((x, i) => {
        const moved = (later[i] - x + 4) % 4; // wrapped round the belt's length
        expect(moved).toBeCloseTo(speed * 0.12, 6);
      });
      // stopped: the core's travel_m holds, so the marks hold
      view.update({ running: false, travel_m: speed * 10.12 });
      expect(instances(mesh).map((p) => p.x)).toEqual(later);
    }
  });

  it("an incline's marks lie in its pitched frame, and a roller conveyor's rollers are lit metal in realistic", () => {
    const incline = buildComponent(belt({ incline_deg: 12 }), ctx);
    const pitched = incline.object.getObjectByName("incline")!;
    expect(pitched.getObjectByName("edge marks")).toBeDefined();
    const rollers = buildComponent(belt({ roller_pitch: 0.1 }, "roller_conveyor"), { ...ctx, beltView: "realistic" });
    rollers.update({ running: true, travel_m: 0.2 });
    const roller = rollers.object.children.find((o) => o.name === "roller") as THREE.Mesh;
    expect(roller.material).toBeInstanceOf(THREE.MeshStandardMaterial);
    expect(hex(rollers.object.getObjectByName("drive lamp"))).toBe(ISA101.running);
  });
});

describe("guard rails (PLAN 4.15c)", () => {
  it("run along both sides of a belt, broken where a pusher acts and where a belt runs alongside", async () => {
    const { guardRuns } = await import("./conveyor");
    const conv: ComponentGeometry = { id: "CONV_01", type: "belt_conveyor", description: "", position: [0, 0, 0], rotation_deg: 0, length: 4, width: 0.5 };
    const components: ComponentGeometry[] = [
      conv,
      { id: "CYL_01", type: "pusher", description: "", position: [2.5, 0.175, -0.3], rotation_deg: 0, stroke: 0.6, plate_width: 0.3 },
      { id: "CONV_02", type: "belt_conveyor", description: "", position: [2.0, 0, 0.5], rotation_deg: 0, length: 1.5, width: 0.5 },
    ];
    const runs = guardRuns(conv, { floorY: -0.75, scene: { components, connections: [] } }, 4);
    const covers = (side: number, x: number) => runs[side].some(([a, b]) => a <= x && x <= b);
    expect(covers(-1, 1.0)).toBe(true); // the pusher's side, before it
    expect(covers(-1, 2.5)).toBe(false); // where its plate passes
    expect(covers(-1, 3.5)).toBe(true);
    expect(covers(1, 1.0)).toBe(true); // the far side, before the belt alongside
    for (const x of [2.1, 2.75, 3.4]) expect(covers(1, x)).toBe(false); // open to CONV_02
    // a belt alone: one rail each side, end to end
    const alone = guardRuns(conv, { floorY: -0.75, scene: { components: [conv], connections: [] } }, 4);
    expect(alone).toEqual({ [-1]: [[0.02, 3.98]], [1]: [[0.02, 3.98]] });
  });
});

describe("supports (PLAN 4.15c)", () => {
  it("an eye stands on the belt its beam crosses; one whose beam misses the belt stands on the floor", () => {
    const conveyor = belt();
    const eye = (z: number, beam: number): ComponentGeometry => ({ id: "PE_01", type: "photo_eye", description: "eye", position: [2, 0.1, z], rotation_deg: 0, beam_length: beam });
    const box = (z: number, beam = 0.5) => {
      const g = eye(z, beam);
      const view = buildComponent(g, { ...ctx, scene: { components: [conveyor, g], connections: [] } });
      view.object.updateMatrixWorld(true);
      return new THREE.Box3().setFromObject(view.object);
    };
    // heads at z = +-0.27, 0.02 m outside the rails: brackets onto the belt, nothing to the floor
    const atRail = box(0);
    expect(atRail.min.y).toBeGreaterThan(ctx.floorY + 0.5);
    // a 1 m beam moved 0.9 m off (the editor clears a dropped eye so, with a margin): its near
    // head is 0.13 m outside the rail, but the beam misses the belt, so both heads stand on posts
    // to the floor and no tab reaches back to the rail (at z 0.275; the base plate ends at 0.34)
    const clear = box(0.9, 1);
    expect(clear.min.y).toBeCloseTo(ctx.floorY, 2);
    expect(clear.min.z).toBeGreaterThan(0.3);
  });
});
