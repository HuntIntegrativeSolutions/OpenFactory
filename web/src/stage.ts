// The stage the plant stands on (PLAN 4.15a, docs/look.md "The setting"): a floor with no far
// edge, a sky, and in the light view lane markings round the plant. DOM-free (three.js objects
// only), so web/src/stage.test.ts runs under node.
//
// - The floor is a disc 400 m across, far wider than the camera's 200 m reach, whose colour fades
//   into the horizon colour with distance from the camera along the floor. The fade is done after
//   tone mapping and the sRGB output transform (it replaces the shader's last step), so the
//   faded floor ends at exactly the colour the sky has at the horizon, at every quality level,
//   and no edge or seam shows. The floor is matt and dithered, so its shading does not band.
// - The sky is a sphere round the camera, drawn after everything opaque and depth-tested, so only
//   the pixels nothing else covers are shaded (on a software renderer a full-screen pass costs
//   frame time; measured with the flight, PLAN 4.15a): the horizon colour
//   at and below the horizon, fading up to the sky colour overhead. It is unlit and left out of
//   tone mapping, as the status colours are. No fog is used anywhere: three applies fog to unlit
//   materials too, which would tint the status colours (docs/look.md defect 4).
// - Lane markings (light view): two thin pale-yellow rectangles round the plant's footprint, the
//   inner 0.8 m out from it and the outer 1.2 m further, the walkway between them. Paint on the
//   floor: they receive shadows and cast none.
// - The dark view keeps the grid of before 4.15a, its floor and background the dark blue-grey.
import * as THREE from "three";
import { mergeGeometries } from "three/addons/utils/BufferGeometryUtils.js";
import type { Quality } from "./quality";
import { albedo, PALETTE, type Setting } from "./setting";

/** How far the floor reaches, m; the camera sees 200 m (main.ts). */
export const FLOOR_RADIUS_M = 400;
/** The sky sphere's radius: inside the camera's 200 m far plane, beyond where the floor's fade
 * ends (at most 180 m), so the floor it hides out there is already the horizon's colour. */
export const SKY_RADIUS_M = 190;
/** Lane markings: the first line this far out from the plant, the walkway this wide, m. */
export const LANE = { inset: 0.8, walkway: 1.2, width: 0.05 } as const;

export interface Stage {
  floor: THREE.Mesh;
  /** The dark view's grid; an empty group in the light view. */
  grid: THREE.Object3D;
  sky: THREE.Mesh;
  /** The light view's lane markings; an empty group in the dark view. */
  lanes: THREE.Object3D;
}

/** A colour's sRGB components 0..1, for a shader that writes them without conversion. */
export function srgb(hex: number): THREE.Vector3 {
  return new THREE.Vector3(((hex >> 16) & 0xff) / 255, ((hex >> 8) & 0xff) / 255, (hex & 0xff) / 255);
}

/** Where the floor's fade starts and ends from the camera, m, for a plant of radius `radius`. */
export function fadeRange(radius: number): [number, number] {
  const near = Math.max(25, 2.5 * radius);
  return [near, Math.min(180, near * 3)];
}

function fadedFloor(setting: Setting, floorY: number, radius: number): THREE.Mesh {
  const colours = PALETTE[setting];
  const material = new THREE.MeshStandardMaterial({ color: albedo(setting, "standard").floor, roughness: 1, metalness: 0, dithering: true });
  const [near, far] = fadeRange(radius);
  const uniforms = { uHorizon: { value: srgb(colours.horizon) }, uFadeNear: { value: near }, uFadeFar: { value: far } };
  material.userData.fade = uniforms;
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\nvarying vec3 vFloorWorld;")
      .replace("#include <project_vertex>", "#include <project_vertex>\nvFloorWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\nvarying vec3 vFloorWorld;\nuniform vec3 uHorizon;\nuniform float uFadeNear;\nuniform float uFadeFar;")
      .replace(
        "#include <dithering_fragment>",
        "float floorFade = smoothstep(uFadeNear, uFadeFar, distance(vFloorWorld.xz, cameraPosition.xz));\n" +
          "gl_FragColor.rgb = mix(gl_FragColor.rgb, uHorizon, floorFade);\n#include <dithering_fragment>",
      );
  };
  material.customProgramCacheKey = () => "openfactory-floor";
  const floor = new THREE.Mesh(new THREE.CircleGeometry(FLOOR_RADIUS_M, 128), material);
  floor.name = "floor";
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = floorY - 0.001;
  floor.receiveShadow = true;
  return floor;
}

function sky(setting: Setting): THREE.Mesh {
  const colours = PALETTE[setting];
  const material = new THREE.ShaderMaterial({
    uniforms: { uTop: { value: srgb(colours.sky) }, uHorizon: { value: srgb(colours.horizon) } },
    vertexShader:
      "varying vec3 vDir;\nvoid main() {\n  vDir = position;\n  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);\n}",
    // sRGB out as given: no tone mapping, no colour-space step, a dither against banding
    fragmentShader:
      "uniform vec3 uTop;\nuniform vec3 uHorizon;\nvarying vec3 vDir;\nvoid main() {\n" +
      "  float h = clamp(normalize(vDir).y, 0.0, 1.0);\n" +
      "  vec3 c = mix(uHorizon, uTop, smoothstep(0.0, 0.45, h));\n" +
      "  c += (fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - 0.5) / 255.0;\n" +
      "  gl_FragColor = vec4(c, 1.0);\n}",
    side: THREE.BackSide,
    depthWrite: false,
    depthTest: true,
    toneMapped: false,
  });
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(SKY_RADIUS_M, 32, 16), material);
  mesh.name = "sky";
  mesh.renderOrder = 1000; // after the opaque plant and floor: only uncovered pixels are shaded
  mesh.frustumCulled = false;
  mesh.onBeforeRender = (_r, _s, camera) => mesh.position.copy(camera.position); // always round the eye
  mesh.userData.noShadow = true;
  return mesh;
}

/** The two lane rectangles round `plant` (its bounds) as one mesh at `floorY`. */
function lanes(plant: THREE.Box3, floorY: number): THREE.Object3D {
  const group = new THREE.Group();
  group.name = "lanes";
  if (plant.isEmpty()) return group;
  const pieces: THREE.BufferGeometry[] = [];
  for (const out of [LANE.inset, LANE.inset + LANE.walkway]) {
    const x0 = plant.min.x - out, x1 = plant.max.x + out, z0 = plant.min.z - out, z1 = plant.max.z + out;
    const w = LANE.width;
    const strip = (cx: number, cz: number, sx: number, sz: number) => {
      const g = new THREE.PlaneGeometry(sx, sz);
      g.rotateX(-Math.PI / 2);
      g.translate(cx, 0, cz);
      pieces.push(g);
    };
    strip((x0 + x1) / 2, z0, x1 - x0 + w, w);
    strip((x0 + x1) / 2, z1, x1 - x0 + w, w);
    strip(x0, (z0 + z1) / 2, w, z1 - z0 - w);
    strip(x1, (z0 + z1) / 2, w, z1 - z0 - w);
  }
  const paint = new THREE.MeshStandardMaterial({
    color: albedo("light", "standard").lane!, roughness: 0.85, metalness: 0, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2,
  });
  const mesh = new THREE.Mesh(mergeGeometries(pieces), paint);
  for (const g of pieces) g.dispose();
  mesh.name = "lane markings";
  mesh.position.y = floorY + 0.001;
  mesh.receiveShadow = true;
  mesh.castShadow = false;
  group.add(mesh);
  return group;
}

/** Give the floor and lanes the albedo of `quality` (the quality control changed the level). */
export function tintStage(stage: Stage, setting: Setting, quality: Quality): void {
  const a = albedo(setting, quality);
  (stage.floor.material as THREE.MeshStandardMaterial).color.setHex(a.floor);
  const lanes = stage.lanes.children[0] as THREE.Mesh | undefined;
  if (lanes && a.lane !== null) (lanes.material as THREE.MeshStandardMaterial).color.setHex(a.lane);
}

/**
 * The stage for `setting` at `floorY`, round a plant whose bounds are `plant` (its footprint sets
 * the lanes, its size how far off the floor fades).
 */
export function buildStage(floorY: number, setting: Setting = "light", plant: THREE.Box3 = new THREE.Box3()): Stage {
  const radius = plant.isEmpty() ? 10 : plant.getBoundingSphere(new THREE.Sphere()).radius;
  const floor = fadedFloor(setting, floorY, radius);
  let grid: THREE.Object3D = new THREE.Group();
  if (setting === "dark") {
    grid = new THREE.GridHelper(40, 80, 0x324152, 0x253240);
    grid.position.y = floorY;
  }
  grid.name = "grid";
  return { floor, grid, sky: sky(setting), lanes: setting === "light" ? lanes(plant, floorY) : new THREE.Group() };
}
