// PLAN 4.15a: the stage. A floor with no far edge, a sky round the eye, lane markings round the
// plant in the light view, the grid of before in the dark view.
import * as THREE from "three";
import { describe, expect, it } from "vitest";
import { albedo, LIGHT_ALBEDO, PALETTE } from "./setting";
import { buildStage, fadeRange, FLOOR_RADIUS_M, LANE, SKY_RADIUS_M, srgb, tintStage } from "./stage";

const plant = new THREE.Box3(new THREE.Vector3(0, -0.2, -0.5), new THREE.Vector3(4, 0.5, 0.8));

describe("the stage (PLAN 4.15a)", () => {
  it("reaches past what the camera sees and fades fully into the horizon before its edge", () => {
    const stage = buildStage(-0.75, "light", plant);
    const radius = (stage.floor.geometry as THREE.CircleGeometry).parameters.radius;
    expect(radius).toBe(FLOOR_RADIUS_M);
    const [near, far] = fadeRange(plant.getBoundingSphere(new THREE.Sphere()).radius);
    expect(near).toBeGreaterThanOrEqual(25);
    expect(far).toBeLessThanOrEqual(180); // the camera sees 200 m: the fade ends inside that
    expect(far).toBeLessThan(FLOOR_RADIUS_M);
    const fade = (stage.floor.material as THREE.Material).userData.fade;
    expect(fade.uHorizon.value.toArray()).toEqual(srgb(PALETTE.light.horizon).toArray());
    expect(stage.floor.position.y).toBeCloseTo(-0.751);
    expect([stage.floor.castShadow, stage.floor.receiveShadow]).toEqual([false, true]);
  });

  it("draws a sky behind everything, last and depth-tested, unlit and out of tone mapping, the horizon where the floor fades to", () => {
    const { sky } = buildStage(0, "light", plant);
    const m = sky.material as THREE.ShaderMaterial;
    expect([m.depthTest, m.depthWrite, m.toneMapped, m.side]).toEqual([true, false, false, THREE.BackSide]);
    expect(sky.renderOrder).toBeGreaterThan(0); // after the opaque plant: only uncovered pixels
    expect(SKY_RADIUS_M).toBeGreaterThan(fadeRange(1e6)[1]); // the floor it hides is faded already
    expect(m.uniforms.uHorizon.value.toArray()).toEqual(srgb(PALETTE.light.horizon).toArray());
    expect(m.uniforms.uTop.value.toArray()).toEqual(srgb(PALETTE.light.sky).toArray());
    expect((sky.geometry as THREE.SphereGeometry).parameters.radius).toBe(SKY_RADIUS_M);
    expect(m.fragmentShader).not.toContain("tonemapping");
    expect([sky.castShadow, sky.receiveShadow]).toEqual([false, false]);
  });

  it("paints lane markings round the plant's footprint in the light view only", () => {
    const light = buildStage(-0.75, "light", plant);
    const lanes = light.lanes.children[0] as THREE.Mesh;
    lanes.geometry.computeBoundingBox();
    const box = lanes.geometry.boundingBox!;
    const out = LANE.inset + LANE.walkway + LANE.width / 2;
    expect(box.min.x).toBeCloseTo(plant.min.x - out);
    expect(box.max.z).toBeCloseTo(plant.max.z + out);
    expect([lanes.castShadow, lanes.receiveShadow]).toEqual([false, true]);
    expect((lanes.material as THREE.MeshStandardMaterial).color.getHex()).toBe(new THREE.Color(albedo("light", "high").lane!).getHex());
    expect(light.grid.children).toHaveLength(0);
    const dark = buildStage(-0.75, "dark", plant);
    expect(dark.lanes.children).toHaveLength(0);
    expect(dark.grid).toBeInstanceOf(THREE.GridHelper);
    expect((dark.floor.material as THREE.MeshStandardMaterial).color.getHex()).toBe(new THREE.Color(PALETTE.dark.floor).getHex());
  });

  it("tints the light floor and lanes per quality level, so they render alike at every level", () => {
    const stage = buildStage(0, "light", plant);
    const floor = stage.floor.material as THREE.MeshStandardMaterial;
    tintStage(stage, "light", "low");
    expect(floor.color.getHex()).toBe(new THREE.Color(LIGHT_ALBEDO.low.floor).getHex());
    tintStage(stage, "light", "high");
    expect(floor.color.getHex()).toBe(new THREE.Color(LIGHT_ALBEDO.lit.floor).getHex());
    const dark = buildStage(0, "dark", plant);
    tintStage(dark, "dark", "low");
    expect((dark.floor.material as THREE.MeshStandardMaterial).color.getHex()).toBe(new THREE.Color(PALETTE.dark.floor).getHex());
  });
});
