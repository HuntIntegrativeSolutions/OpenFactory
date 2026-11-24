// The air network (PLAN 5.8b, ADR-0007 decision 16): ducts along the core's points, round or
// rectangular; a fan's scroll housing with its wheel turning, green while it runs; a damper's
// frame with its blades at their position; inlet and outlet hoods and a plenum. Neutral greys
// (ISA-101: colour marks only what is abnormal, and running); temperatures are values and labels,
// never hues. No air physics here: the core is authoritative. Bodies match core/footprints.py.
import * as THREE from "three";
import { ISA101 } from "../isa101";
import { linkPoints, runs } from "./process";
import { asStatus, box, type Builder, NEUTRAL, num, placed, setColor } from "./types";

/** A duct's sheet metal: a lighter grey than pipework, so air and liquid read apart. */
export const SHEET = 0x949ba4;

/** The larger across of a duct or damper face, m (core/footprints.py `air_face`). */
export function airFace(g: Parameters<Builder>[0]): number {
  return g.diameter != null ? num(g, "diameter", 0.3) : Math.max(num(g, "width", 0.3), num(g, "height", 0.3));
}

/**
 * Rectangular duct runs through `points` into `group`: one box per run, `width` across and
 * `height` up (a vertical run: `width` along x), and a joint box at each bend.
 */
export function rectRuns(group: THREE.Group, points: THREE.Vector3[], width: number, height: number): void {
  const material = new THREE.MeshStandardMaterial({ color: SHEET, roughness: 0.55, metalness: 0.4 });
  for (let i = 0; i + 1 < points.length; i++) {
    const a = points[i], b = points[i + 1];
    const length = a.distanceTo(b);
    if (length < 1e-6) continue;
    const dir = b.clone().sub(a).normalize();
    const segment = new THREE.Mesh(new THREE.BoxGeometry(length, height, width), material);
    segment.name = `segment${i}`;
    segment.position.copy(a).add(b).multiplyScalar(0.5);
    if (Math.abs(dir.y) < 1e-6) segment.rotation.y = -Math.atan2(dir.z, dir.x);
    else segment.quaternion.setFromUnitVectors(new THREE.Vector3(1, 0, 0), dir);
    group.add(segment);
    if (i > 0) {
      const joint = new THREE.Mesh(new THREE.BoxGeometry(Math.max(width, height), height, Math.max(width, height)), material);
      joint.position.copy(a);
      group.add(joint);
    }
  }
}

/** Duct: drawn through the core's `points`, a cylinder of its `diameter` or a box of `width` by `height`. */
export const duct: Builder = (g) => {
  const group = new THREE.Group();
  group.name = g.id;
  const points = linkPoints(g);
  if (g.diameter != null) runs(group, points, num(g, "diameter", 0.3) / 2);
  else rectRuns(group, points, num(g, "width", 0.3), num(g, "height", 0.3));
  for (const c of group.children) {
    const m = (c as THREE.Mesh).material as THREE.MeshStandardMaterial | undefined;
    if (m && "color" in m) m.color.setHex(SHEET);
  }
  const mid = points[Math.floor(points.length / 2)];
  return { id: g.id, type: g.type, object: group, labelAnchor: mid.clone().add(new THREE.Vector3(0, airFace(g) / 2 + 0.12, 0)), pickable: [], update() {} };
};

/**
 * Fan: a scroll housing (radius 0.35 m, 0.4 m deep) at the origin with its wheel inside and its
 * motor behind (local +z), joined to its ends by duct stubs; the housing green while it runs, the
 * wheel turning with its speed.
 */
export const fan: Builder = (g) => {
  const root = new THREE.Group();
  root.name = g.id;
  runs(root, linkPoints(g), 0.12);
  const body = placed(g);
  const housing = asStatus(new THREE.Mesh(new THREE.CylinderGeometry(0.35, 0.35, 0.4, 32), new THREE.MeshStandardMaterial({ color: ISA101.stopped, roughness: 0.5, metalness: 0.3 })));
  housing.name = "housing";
  housing.rotation.x = Math.PI / 2;
  const wheel = new THREE.Group();
  wheel.name = "wheel";
  for (let i = 0; i < 6; i++) {
    const vane = box([0.5, 0.04, 0.02], NEUTRAL.slat, [0, 0, 0.21]);
    vane.rotation.z = (i / 6) * Math.PI;
    wheel.add(vane);
  }
  const motor = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 0.3, 20), new THREE.MeshStandardMaterial({ color: NEUTRAL.frame, roughness: 0.6 }));
  motor.rotation.x = Math.PI / 2;
  motor.position.z = 0.35;
  body.add(housing, wheel, motor);
  root.add(body);
  return {
    id: g.id,
    type: g.type,
    object: root,
    labelAnchor: new THREE.Vector3(g.position[0], g.position[1] + 0.5, g.position[2]),
    pickable: [],
    update(state) {
      setColor(housing, state.running ? ISA101.running : ISA101.stopped);
      wheel.rotation.z += (Number(state.speed ?? 0) / 100) * 0.8;
    },
  };
};

/**
 * Damper: a frame the size of its face plus 4 cm each side, across the flow (local x), and its
 * blades, across the flow shut and along it open, joined to its ends by duct stubs.
 */
export const damper: Builder = (g) => {
  const root = new THREE.Group();
  root.name = g.id;
  const face = airFace(g);
  const pts = linkPoints(g);
  if (g.diameter != null) runs(root, pts, face / 2);
  else rectRuns(root, pts, num(g, "width", 0.3), num(g, "height", 0.3));
  const body = placed(g);
  const half = face / 2 + 0.04;
  const frame = new THREE.Group();
  frame.name = "frame";
  for (const [y, z, h, w] of [[half - 0.02, 0, 0.04, 2 * half], [-half + 0.02, 0, 0.04, 2 * half], [0, half - 0.02, 2 * half, 0.04], [0, -half + 0.02, 2 * half, 0.04]]) {
    frame.add(box([0.12, h, w], NEUTRAL.frame, [0, y, z]));
  }
  body.add(frame);
  const n = Math.max(2, Math.round(face / 0.12));
  const pitch = (2 * half - 0.08) / n;
  const blades: THREE.Mesh[] = [];
  for (let i = 0; i < n; i++) {
    const blade = box([0.01, pitch * 0.95, 2 * half - 0.08], NEUTRAL.structure, [0, -half + 0.04 + pitch * (i + 0.5), 0]);
    blade.name = "blade";
    blades.push(blade);
    body.add(blade);
  }
  root.add(body);
  return {
    id: g.id,
    type: g.type,
    object: root,
    labelAnchor: new THREE.Vector3(g.position[0], g.position[1] + half + 0.12, g.position[2]),
    pickable: [],
    update(state) {
      const open = Math.min(Math.max(Number(state.position ?? 0) / 100, 0), 1);
      for (const blade of blades) blade.rotation.z = open * (Math.PI / 2);
    },
  };
};

function hood(g: Parameters<Builder>[0], lip: number): ReturnType<Builder> {
  const group = placed(g);
  const body = box([0.5, 0.5, 0.24], NEUTRAL.frame, [0, 0, 0]);
  body.name = "body";
  const louvres = new THREE.Group();
  for (let i = 0; i < 4; i++) louvres.add(box([0.44, 0.02, 0.02], NEUTRAL.slat, [0, -0.18 + i * 0.12, lip * 0.13]));
  group.add(body, louvres);
  return { id: g.id, type: g.type, object: group, labelAnchor: new THREE.Vector3(0, 0.4, 0), pickable: [], update() {} };
}

/** Air inlet: a louvred hood over the opening (local −z faces outside). */
export const airInlet: Builder = (g) => hood(g, -1);
/** Air outlet: a louvred grille over the opening (local +z faces the room or the sky). */
export const airOutlet: Builder = (g) => hood(g, 1);

/** Air junction: a plenum box, 0.4 m each way, at the junction point. */
export const airJunction: Builder = (g) => {
  const group = placed(g);
  const body = box([0.4, 0.4, 0.4], SHEET, [0, 0, 0]);
  body.name = "body";
  group.add(body);
  return { id: g.id, type: g.type, object: group, labelAnchor: new THREE.Vector3(0, 0.32, 0), pickable: [], update() {} };
};

/**
 * Burner (PLAN 5.8c, ADR-0007 decision 9): a casing round its duct, drawn joined to its ends, and
 * a flame cone inside it shown only while `flame` is true (the core's training signal, not a
 * flame detector). The casing turns alarm yellow under the `flame_out` fault. A heat source for a
 * temperature loop, a training picture only: it models no burner management and no combustion
 * safety (the viewer's banner says so while the scene is open).
 */
export const burner: Builder = (g) => {
  const root = new THREE.Group();
  root.name = g.id;
  runs(root, linkPoints(g), 0.12);
  const body = placed(g);
  const casing = asStatus(new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.6, 0.6), new THREE.MeshStandardMaterial({ color: SHEET, transparent: true, opacity: 0.35, roughness: 0.5, metalness: 0.3 })));
  casing.name = "casing";
  const flame = asStatus(new THREE.Mesh(new THREE.ConeGeometry(0.16, 0.5, 20), new THREE.MeshStandardMaterial({ color: ISA101.running, roughness: 0.8 })));
  flame.name = "flame";
  flame.rotation.z = -Math.PI / 2; // pointing downstream, along local +x
  flame.visible = false;
  body.add(casing, flame);
  root.add(body);
  return {
    id: g.id,
    type: g.type,
    object: root,
    labelAnchor: new THREE.Vector3(g.position[0], g.position[1] + 0.55, g.position[2]),
    pickable: [casing],
    update(state) {
      flame.visible = Boolean(state.flame);
      setColor(casing, state.flame_out ? ISA101.alarmMedium : SHEET);
    },
  };
};
