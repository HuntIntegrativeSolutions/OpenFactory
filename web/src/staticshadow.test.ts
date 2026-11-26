// PLAN 5.11 and 4.9: StaticShadows wraps three's WebGLShadowMap.render, which is three's own and
// not a public interface. These tests fail with a plain message when a three upgrade takes it
// away or changes it, and when the wrapper no longer captures the static shadows.
import * as THREE from "three";
import { describe, expect, it, vi } from "vitest";
import { StaticShadows, shadowMapProblem } from "./staticshadow";

describe("three's shadow map, as StaticShadows uses it", () => {
  it("still has render(lights, scene, camera) set by its constructor", async () => {
    // not exported from "three": the module itself, as WebGLRenderer builds it
    const path = "three/src/renderers/webgl/WebGLShadowMap.js";
    const { WebGLShadowMap } = (await import(/* @vite-ignore */ path)) as {
      WebGLShadowMap: new (renderer: unknown, objects: unknown, capabilities: unknown) => unknown;
    };
    const map = new WebGLShadowMap({}, {}, { maxTextureSize: 4096 });
    expect(shadowMapProblem(map), "three changed WebGLShadowMap.render: re-check web/src/staticshadow.ts (PLAN 4.9)").toBeNull();
  }, 60_000); // the module's first import compiles much of three

  it("names the problem when render is missing or reshaped", () => {
    expect(shadowMapProblem({})).toMatch(/has no render\(\)/);
    expect(shadowMapProblem({ render: (a: unknown) => a })).toMatch(/takes 1 arguments/);
    expect(shadowMapProblem({ render: (a: unknown, b: unknown, c: unknown) => [a, b, c] })).toBeNull();
  });
});

/** A renderer with just what StaticShadows touches, its shadow map's own render a spy. */
function fakeRenderer(render?: (lights: THREE.Light[], scene: THREE.Object3D, camera: THREE.Camera) => void) {
  const info = { render: { calls: 0 } };
  const shadowMap: Record<string, unknown> = { enabled: true };
  if (render) shadowMap.render = render;
  return {
    info,
    shadowMap,
    copyTextureToTexture: vi.fn(),
    initRenderTarget: vi.fn(),
    getRenderTarget: () => null,
    setRenderTarget: vi.fn(),
  };
}

function sunWithMap(): THREE.DirectionalLight {
  const sun = new THREE.DirectionalLight();
  sun.castShadow = true;
  const map = new THREE.WebGLRenderTarget(64, 64, { depthTexture: new THREE.DepthTexture(64, 64) });
  sun.shadow.map = map;
  return sun;
}

describe("StaticShadows", () => {
  it("captures the statics once, through three's render, and draws the moving bodies every pass", () => {
    const passes: number[] = [];
    let renderer: ReturnType<typeof fakeRenderer>;
    const render = function (this: unknown, _l: THREE.Light[], s: THREE.Object3D, _c: THREE.Camera) {
      let casters = 0;
      s.traverse((o) => { if (o.castShadow) casters++; });
      passes.push(casters);
      renderer.info.render.calls += casters;
    };
    renderer = fakeRenderer(render);
    const scene = new THREE.Scene();
    const sun = sunWithMap();
    const shadows = new StaticShadows(renderer as unknown as THREE.WebGLRenderer, scene, sun);
    const wall = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshStandardMaterial());
    const part = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshStandardMaterial());
    wall.castShadow = part.castShadow = true;
    scene.add(wall, part);
    shadows.setStatics([wall]);
    const camera = new THREE.PerspectiveCamera();
    const pass = renderer.shadowMap.render as (l: THREE.Light[], s: THREE.Object3D, c: THREE.Camera) => void;
    expect(pass, "StaticShadows did not replace the shadow map's render").not.toBe(render);
    pass([sun], scene, camera);
    pass([sun], scene, camera);
    expect(shadows.captures, "the static shadows were not captured once").toBe(1);
    expect(renderer.copyTextureToTexture).toHaveBeenCalled();
    // the capture draws the wall alone; each pass after it the part and the restore, never the wall
    expect(passes).toEqual([1, 2, 2]);
    expect(wall.castShadow).toBe(false);
  });

  it("turns itself off, with a plain warning, when three's render is missing", () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    const renderer = fakeRenderer();
    const shadows = new StaticShadows(renderer as unknown as THREE.WebGLRenderer, new THREE.Scene(), sunWithMap());
    expect(shadows.enabled).toBe(false);
    expect(warn).toHaveBeenCalledWith(expect.stringMatching(/static shadows off: three's WebGLShadowMap has no render\(\)/));
    warn.mockRestore();
  });
});
