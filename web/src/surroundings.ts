// Plant surroundings (PLAN 5.11): columns, beams, platforms, wall panels, pipe rack bays, cabinets,
// motors and building outlines. The core sends each surrounding's parts (src/openfactory/core/
// surroundings.py: a unit box or cylinder, a finish, a colour, a centre, a size and a turn in the
// piece's frame), so what is drawn is what the lint and the footprints check.
//
// How they are drawn: every part of every surrounding in the scene is one instance of a shared
// InstancedMesh, one mesh per kind of part (box, cylinder) and finish, with the part's colour per
// instance. A building's columns are therefore a handful of draw calls however many there are.
// Each piece also keeps its own group of invisible proxy meshes, one per part, at the part's
// place: raycasts (picking, selection), bounds (framing, the selection outline, the editor) and
// the gizmo work on that group exactly as on any component, and `sync` copies the proxies'
// world matrices into the instances after a piece is moved. A proxy's material is not visible,
// so the renderer and the shadow pass skip it (three.js skips a mesh whose material is not
// visible; a raycast does not look at visibility).
//
// DOM-free (three.js objects only), so web/src/surroundings.test.ts runs under node.
import * as THREE from "three";
import type { ComponentGeometry } from "./api";
import type { Builder, ComponentView } from "./components/types";

export interface PartSpec {
  kind: "box" | "cylinder";
  finish: string;
  color: string;
  at: [number, number, number];
  size: [number, number, number];
  turn: [number, number, number];
}

/** One material per finish: painted steel, galvanised metal, cladding, concrete, dark parts. */
export const FINISHES: Record<string, { roughness: number; metalness: number }> = {
  paint: { roughness: 0.55, metalness: 0.15 },
  metal: { roughness: 0.35, metalness: 0.65 },
  cladding: { roughness: 0.8, metalness: 0.1 },
  concrete: { roughness: 0.95, metalness: 0.0 },
  dark: { roughness: 0.6, metalness: 0.2 },
};

const UNIT_BOX = new THREE.BoxGeometry(1, 1, 1);
const UNIT_CYLINDER = new THREE.CylinderGeometry(0.5, 0.5, 1, 20);
/** What a proxy is drawn with: nothing (see the header). */
const PROXY = new THREE.MeshBasicMaterial({ visible: false });

export function isSurrounding(g: ComponentGeometry): boolean {
  return g.type === "scenery" && typeof g.shape === "string" && g.shape !== "box" && Array.isArray(g.parts);
}

/** The part's matrix in its piece's frame: scale to `size`, turn y·z·x (Euler "YZX"), move to `at`. */
export function partMatrix(p: PartSpec, out = new THREE.Matrix4()): THREE.Matrix4 {
  const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(p.turn[0], p.turn[1], p.turn[2], "YZX"));
  return out.compose(new THREE.Vector3(...p.at), q, new THREE.Vector3(...p.size));
}

function key(p: { kind: string; finish: string }): string {
  return `${p.kind}/${p.finish in FINISHES ? p.finish : "paint"}`;
}

/** A surrounding's view: its group of proxies (see the header). Its label shows only while it
 * is selected (main.ts), so 500 pieces do not pile 500 labels over the plant. */
export const surrounding: Builder = (g): ComponentView => {
  const group = new THREE.Group();
  group.name = g.id;
  group.position.set(g.position[0], g.position[1], g.position[2]);
  group.rotation.y = THREE.MathUtils.degToRad(g.rotation_deg);
  let top = 0;
  for (const p of (g.parts as PartSpec[]) ?? []) {
    const proxy = new THREE.Mesh(p.kind === "cylinder" ? UNIT_CYLINDER : UNIT_BOX, PROXY);
    proxy.matrixAutoUpdate = false;
    partMatrix(p, proxy.matrix);
    proxy.userData.surroundingPart = { kind: p.kind, finish: p.finish, color: p.color };
    group.add(proxy);
    top = Math.max(top, p.at[1] + p.size[1] / 2);
  }
  group.userData.surrounding = true;
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, top + 0.1, 0),
    pickable: [],
    housing: [],
    update() {},
  };
};

interface Slot {
  proxy: THREE.Mesh;
  batch: THREE.InstancedMesh;
  index: number;
}

/**
 * Every surrounding's parts as instances: one InstancedMesh per kind of part and finish. Build it
 * after the views are placed in the scene; call `sync` after a surrounding moved.
 */
export class SurroundingBatches {
  readonly group = new THREE.Group();
  private slots: Slot[] = [];
  private readonly materials = new Map<string, THREE.MeshStandardMaterial>();

  constructor() {
    this.group.name = "surroundings";
    this.group.userData.staticShadow = true; // its shadows are made once (staticshadow.ts)
  }

  /** The instanced meshes, one per kind of part and finish in use. */
  get batches(): THREE.InstancedMesh[] {
    return this.group.children as THREE.InstancedMesh[];
  }

  /** How many parts are drawn, over every batch. */
  get instances(): number {
    return this.slots.length;
  }

  /** (Re)build the batches from the surroundings among `views`. */
  build(views: ComponentView[]): void {
    this.clear();
    const proxies = new Map<string, THREE.Mesh[]>();
    for (const view of views) {
      if (!view.object.userData.surrounding) continue;
      for (const child of view.object.children) {
        const part = child.userData.surroundingPart as { kind: string; finish: string } | undefined;
        if (!part) continue;
        const k = key(part);
        if (!proxies.has(k)) proxies.set(k, []);
        proxies.get(k)!.push(child as THREE.Mesh);
      }
    }
    for (const [k, list] of proxies) {
      const [kind, finish] = k.split("/");
      let material = this.materials.get(finish);
      if (!material) {
        material = new THREE.MeshStandardMaterial({ color: 0xffffff, ...FINISHES[finish] });
        this.materials.set(finish, material);
      }
      const batch = new THREE.InstancedMesh(kind === "cylinder" ? UNIT_CYLINDER : UNIT_BOX, material, list.length);
      batch.name = `surroundings ${k}`;
      batch.castShadow = true;
      batch.receiveShadow = true;
      const color = new THREE.Color();
      list.forEach((proxy, index) => {
        const c = (proxy.userData.surroundingPart as { color: string }).color;
        batch.setColorAt(index, color.set(c));
        this.slots.push({ proxy, batch, index });
      });
      this.group.add(batch);
    }
    this.sync();
  }

  /** Copy each proxy's world matrix into its instance (after a load or a move). */
  sync(): void {
    for (const s of this.slots) {
      s.proxy.updateWorldMatrix(true, false, true); // forced: a proxy's own matrix never auto-updates
      s.batch.setMatrixAt(s.index, s.proxy.matrixWorld);
    }
    for (const batch of this.batches) {
      batch.instanceMatrix.needsUpdate = true;
      if (batch.instanceColor) batch.instanceColor.needsUpdate = true;
      batch.computeBoundingBox();
      batch.computeBoundingSphere();
    }
  }

  clear(): void {
    for (const batch of this.batches) batch.dispose();
    this.group.clear();
    this.slots = [];
  }
}
