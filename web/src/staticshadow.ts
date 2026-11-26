// Static shadows (PLAN 5.11, viewer practice 5 of PLAN 4.15): surroundings never move, so their
// shadows are drawn into the sun's shadow map once, when the scene is loaded or edited, the sun
// is refitted or the quality level changes, and kept. Every frame after that the shadow pass
// draws only what can move.
//
// How, in three.js r186: WebGLShadowMap clears the sun's map and then draws every caster in the
// scene, in scene order. `capture` draws the surroundings alone into the map and copies its depth
// into a cache (`WebGLRenderer.copyTextureToTexture`, which copies a depth texture by a
// framebuffer blit). From then on the surroundings cast no shadow of their own; the first object
// in the scene is a degenerate triangle (`restore`) whose `onBeforeShadow` copies the cache back
// into the cleared map before the moving bodies are drawn over it. The depth test keeps the
// nearer of the two, which is what one pass over everything would have kept.
// https://threejs.org/docs/#api/en/renderers/WebGLRenderer.copyTextureToTexture
// https://threejs.org/docs/#api/en/core/Object3D.onBeforeShadow
//
// It also counts the shadow pass's draw calls each frame (`calls`), for the flight and for PLAN
// 5.11's before-and-after: with `enabled` false it does nothing but count (the "before").
import * as THREE from "three";

/**
 * Why three's shadow map cannot be wrapped, or null if it can: StaticShadows replaces
 * `WebGLShadowMap.render(lights, scene, camera)`, which three r186 sets in its constructor but
 * does not document. A three upgrade that renames or reshapes it must fail here, plainly.
 */
export function shadowMapProblem(shadowMap: unknown): string | null {
  const render = (shadowMap as { render?: unknown } | null)?.render;
  if (typeof render !== "function") {
    return "three's WebGLShadowMap has no render() to wrap (re-check web/src/staticshadow.ts after a three upgrade, PLAN 4.9)";
  }
  if (render.length !== 3) {
    return `three's WebGLShadowMap.render takes ${render.length} arguments, not (lights, scene, camera) (re-check web/src/staticshadow.ts, PLAN 4.9)`;
  }
  return null;
}

export class StaticShadows {
  /** Cache the static casters' shadows (false: every caster every frame, as before 5.11). */
  enabled = true;
  /** Draw calls in the last frame's shadow pass; 0 in a frame without one (see endFrame). */
  lastCalls = 0;
  private calls = 0;
  /** How many times the static shadows were drawn. */
  captures = 0;
  private dirty = true;
  private statics: THREE.Mesh[] = [];
  private cache: THREE.WebGLRenderTarget | null = null;
  private readonly restore: THREE.Mesh;
  private readonly draw: (lights: THREE.Light[], scene: THREE.Object3D, camera: THREE.Camera) => void;

  private readonly renderer: THREE.WebGLRenderer;
  private readonly scene: THREE.Scene;
  private readonly sun: THREE.DirectionalLight;

  constructor(renderer: THREE.WebGLRenderer, scene: THREE.Scene, sun: THREE.DirectionalLight) {
    this.renderer = renderer;
    this.scene = scene;
    this.sun = sun;
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.Float32BufferAttribute(new Float32Array(9), 3));
    this.restore = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false }));
    this.restore.name = "static shadows";
    this.restore.frustumCulled = false;
    this.restore.castShadow = false;
    this.restore.onBeforeShadow = (r) => {
      const map = this.sun.shadow.map;
      if (!this.cache || !map?.depthTexture || !this.cache.depthTexture) return;
      r.copyTextureToTexture(this.cache.depthTexture, map.depthTexture);
      r.setRenderTarget(map as THREE.WebGLRenderTarget); // the copy unbinds the map's framebuffer; the pass draws on into it
    };
    scene.add(this.restore);
    const shadowMap = renderer.shadowMap as unknown as {
      render: (lights: THREE.Light[], scene: THREE.Object3D, camera: THREE.Camera) => void;
    };
    // `render` is three's own, not a public interface: a three upgrade must re-check it (PLAN 4.9)
    const problem = shadowMapProblem(shadowMap);
    if (problem) {
      this.enabled = false; // every caster every frame, as before 5.11; the picture is the same
      this.draw = () => {};
      console.warn(`static shadows off: ${problem}`);
      return;
    }
    this.draw = shadowMap.render.bind(shadowMap);
    shadowMap.render = (lights, s, camera) => {
      const before = renderer.info.render.calls;
      if (this.enabled && this.dirty && renderer.shadowMap.enabled) this.capture(camera);
      this.draw(lights, s, camera);
      this.calls = renderer.info.render.calls - before;
    };
  }

  /** Close a rendered frame: its shadow pass's draw calls become `lastCalls`. */
  endFrame(): void {
    this.lastCalls = this.calls;
    this.calls = 0;
  }

  /** The meshes that never move (the surroundings' batches); their shadows are drawn again. */
  setStatics(meshes: THREE.Mesh[]): void {
    for (const m of this.statics) m.castShadow = true;
    this.statics = meshes;
    this.invalidate();
  }

  /** Draw the static shadows again before the next shadow pass (a load, an edit, a refit). */
  invalidate(): void {
    this.dirty = true;
    for (const m of this.statics) m.castShadow = true;
    this.restore.castShadow = false;
  }

  /** Before the shadow pass: the statics alone into the map, their depth into the cache. */
  private capture(camera: THREE.Camera): void {
    this.dirty = false;
    // keep the restore object first, so it runs before any caster in the pass
    if (this.scene.children[0] !== this.restore) {
      this.scene.remove(this.restore);
      this.scene.children.unshift(this.restore);
      this.restore.parent = this.scene;
    }
    if (!this.statics.length || !this.sun.castShadow) {
      this.cache?.dispose();
      this.cache = null;
      return;
    }
    const moving: THREE.Object3D[] = [];
    this.scene.traverse((o) => {
      if (o.castShadow && !this.statics.includes(o as THREE.Mesh)) {
        moving.push(o);
        o.castShadow = false;
      }
    });
    for (const m of this.statics) m.castShadow = true;
    this.scene.updateMatrixWorld();
    const target = this.renderer.getRenderTarget();
    this.draw([this.sun], this.scene, camera);
    const map = this.sun.shadow.map;
    if (map?.depthTexture) {
      const depth = map.depthTexture;
      if (!this.cache || this.cache.width !== map.width || this.cache.height !== map.height) {
        this.cache?.dispose();
        const texture = new THREE.DepthTexture(map.width, map.height, depth.type);
        texture.format = depth.format;
        this.cache = new THREE.WebGLRenderTarget(map.width, map.height, { depthTexture: texture });
        this.renderer.initRenderTarget(this.cache);
      }
      this.renderer.copyTextureToTexture(depth, this.cache.depthTexture!);
      this.captures++;
    }
    this.renderer.setRenderTarget(target);
    for (const o of moving) o.castShadow = true;
    for (const m of this.statics) m.castShadow = false;
    this.restore.castShadow = this.cache !== null;
  }
}
