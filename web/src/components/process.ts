// Process components (PLAN 3.2, ADR-0005): the viewer draws process state only (levels, valve
// positions, pumps turning) from the core's state frames; there is no process physics here, so
// there is nothing to disagree with the core (no parity trace). ISA-101: equipment in neutral
// greys, running green, the liquid a muted blue, overflow in alarm yellow.
import * as THREE from "three";
import { ISA101 } from "../isa101";
import { asStatus, box, type Builder, NEUTRAL, num, placed, setColor, showStatus } from "./types";

/** The liquid's colour: a muted blue, so it reads as liquid without competing with status. */
export const LIQUID = 0x4a6fa5;

function shell(geometry: THREE.BufferGeometry): THREE.Mesh {
  return new THREE.Mesh(
    geometry,
    new THREE.MeshStandardMaterial({
      color: NEUTRAL.frame,
      transparent: true,
      opacity: 0.18,
      depthWrite: false,
      roughness: 0.4,
      metalness: 0.2,
    }),
  );
}

/**
 * Tank: origin at the centre of the bottom. A translucent shell, and the liquid inside it at the
 * core's `level_m`; legs to the floor when the tank stands above it. Liquid turns alarm yellow
 * while overflowing.
 */
export const tank: Builder = (g, ctx) => {
  const height = num(g, "height", 2);
  const isBox = g.shape === "box";
  const diameter = num(g, "diameter", 1);
  const length = num(g, "length", 1);
  const width = num(g, "width", 1);
  const group = placed(g);
  const body = isBox
    ? shell(new THREE.BoxGeometry(length, height, width))
    : shell(new THREE.CylinderGeometry(diameter / 2, diameter / 2, height, 40, 1, true));
  body.name = "shell";
  body.position.y = height / 2;
  group.add(body);
  const unit = isBox ? new THREE.BoxGeometry(length * 0.98, 1, width * 0.98) : new THREE.CylinderGeometry(diameter * 0.49, diameter * 0.49, 1, 40);
  // slightly translucent, so an immersion heater or anything else inside the tank still shows
  const liquid = new THREE.Mesh(unit, new THREE.MeshStandardMaterial({ color: LIQUID, roughness: 0.3, metalness: 0.1, transparent: true, opacity: 0.7 }));
  liquid.name = "liquid";
  group.add(liquid);
  const showLevel = (level: number) => {
    const h = Math.min(Math.max(level, 0), height);
    liquid.visible = h > 1e-4;
    liquid.scale.y = Math.max(h, 1e-4);
    liquid.position.y = h / 2;
  };
  showLevel(num(g, "initial_level", 0));
  // the shell's outline, so an empty tank still reads as a tank: box edges, or a cylinder's
  // top and bottom rims and four seams
  const outline = new THREE.LineBasicMaterial({ color: NEUTRAL.structure });
  if (isBox) {
    const edges = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(length, height, width)), outline);
    edges.position.y = height / 2;
    group.add(edges);
  } else {
    const r = diameter / 2;
    for (const y of [0, height]) {
      const ring = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(
        Array.from({ length: 48 }, (_, i) => new THREE.Vector3(r * Math.cos((i / 48) * 2 * Math.PI), y, r * Math.sin((i / 48) * 2 * Math.PI))),
      ), outline);
      group.add(ring);
    }
    const seams = [0, 1, 2, 3].flatMap((i) => {
      const a = (i / 4) * 2 * Math.PI + Math.PI / 4;
      return [new THREE.Vector3(r * Math.cos(a), 0, r * Math.sin(a)), new THREE.Vector3(r * Math.cos(a), height, r * Math.sin(a))];
    });
    group.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(seams), outline));
  }
  const drop = g.position[1] - ctx.floorY;
  if (drop > 0.02) {
    const half = (isBox ? Math.min(length, width) : diameter) * 0.35;
    for (const [x, z] of [[half, half], [-half, half], [half, -half], [-half, -half]]) {
      group.add(box([0.06, drop, 0.06], NEUTRAL.frame, [x, -drop / 2, z]));
    }
  }
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, height + 0.12, 0),
    pickable: [body],
    update(state) {
      showLevel(Number(state.level_m ?? 0));
      showStatus(liquid, state.overflowing ? ISA101.alarmMedium : null); // opaque and exact while it overflows (PLAN 4.14)
    },
  };
};

/** A short flanged stub hanging below its connection point (the flange), for supplies and drains. */
function stub(color: number): THREE.Group {
  const g = new THREE.Group();
  const pipe = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.3, 20), new THREE.MeshStandardMaterial({ color, roughness: 0.5, metalness: 0.3 }));
  pipe.position.y = -0.15;
  const flange = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.03, 24), new THREE.MeshStandardMaterial({ color: NEUTRAL.frame, roughness: 0.6 }));
  flange.position.y = 0;
  g.add(pipe, flange);
  return g;
}

/** Supply: origin at the connection point; a flanged stub, green while it delivers, stopped grey otherwise. */
export const supply: Builder = (g) => {
  const group = placed(g);
  const body = stub(NEUTRAL.structure);
  const pipe = body.children[0] as THREE.Mesh;
  showStatus(pipe, ISA101.stopped); // PLAN 4.15c: a status end, stopped until liquid passes
  group.add(body);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, 0.15, 0),
    pickable: [],
    update(state) {
      // PLAN 4.15c: green while liquid passes this end, stopped grey otherwise
      showStatus(pipe, Number(state.flow_m3h ?? 0) > 1e-6 ? ISA101.running : ISA101.stopped);
    },
  };
};

/** Drain: origin at the connection point; a stub under a funnel, green while it takes flow. */
export const drain: Builder = (g) => {
  const group = placed(g);
  const body = stub(NEUTRAL.structure);
  const pipe = body.children[0] as THREE.Mesh;
  showStatus(pipe, ISA101.stopped); // PLAN 4.15c: a status end, stopped until liquid passes
  const funnel = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.05, 0.14, 24, 1, true), new THREE.MeshStandardMaterial({ color: NEUTRAL.frame, side: THREE.DoubleSide, roughness: 0.6 }));
  funnel.position.y = 0.07;
  group.add(body, funnel);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, 0.25, 0),
    pickable: [],
    update(state) {
      // PLAN 4.15c: green while liquid passes this end, stopped grey otherwise
      showStatus(pipe, Number(state.flow_m3h ?? 0) > 1e-6 ? ISA101.running : ISA101.stopped);
    },
  };
};

/** Junction: origin at the junction point; a small fitting. */
export const junction: Builder = (g) => {
  const group = placed(g);
  const fitting = new THREE.Mesh(new THREE.SphereGeometry(0.07, 16, 12), new THREE.MeshStandardMaterial({ color: NEUTRAL.structure, roughness: 0.5, metalness: 0.3 }));
  group.add(fitting);
  return { id: g.id, type: g.type, object: group, labelAnchor: new THREE.Vector3(0, 0.15, 0), pickable: [], update() {} };
};

/**
 * Pipe: drawn through the core's `points` (scene coordinates, its ends on the components it
 * joins), one cylinder per segment with a fitting at each bend. Neutral grey: a pipe carries
 * no status of its own.
 */
/** A link's drawn points (scene coordinates), or a 1 m stub from its origin without them. */
export function linkPoints(g: Parameters<Builder>[0]): THREE.Vector3[] {
  const raw = Array.isArray(g.points) ? (g.points as number[][]) : [];
  return (raw.length >= 2 ? raw : [g.position, [g.position[0] + 1, g.position[1], g.position[2]]]).map((p) => new THREE.Vector3(p[0], p[1], p[2]));
}

/** Pipe segments through `points` into `group`, a fitting at each bend. */
export function runs(group: THREE.Group, points: THREE.Vector3[], radius: number): void {
  const material = new THREE.MeshStandardMaterial({ color: NEUTRAL.structure, roughness: 0.5, metalness: 0.3 });
  for (let i = 0; i + 1 < points.length; i++) {
    const a = points[i], b = points[i + 1];
    const length = a.distanceTo(b);
    if (length < 1e-6) continue;
    const segment = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, length, 16), material);
    segment.name = `segment${i}`;
    segment.position.copy(a).add(b).multiplyScalar(0.5);
    segment.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.clone().sub(a).normalize());
    group.add(segment);
    if (i > 0) {
      const bend = new THREE.Mesh(new THREE.SphereGeometry(radius * 1.05, 12, 8), material);
      bend.position.copy(a);
      group.add(bend);
    }
  }
}

export const pipe: Builder = (g) => {
  const group = new THREE.Group();
  group.name = g.id;
  const points = linkPoints(g);
  runs(group, points, Math.max(num(g, "diameter", 0.05) / 2, 0.015));
  const mid = points[Math.floor(points.length / 2)];
  return { id: g.id, type: g.type, object: group, labelAnchor: mid.clone().add(new THREE.Vector3(0, 0.12, 0)), pickable: [], update() {} };
};

/**
 * A valve drawn at its origin, joined to its ends by short runs: a body and, on top, a handle
 * that turns with the opening (0 to 1: across the line to along it), green fully open.
 */
function valve(g: Parameters<Builder>[0], actuator: number): { group: THREE.Group; handle: THREE.Mesh; update(opening: number): void } {
  const group = new THREE.Group();
  group.name = g.id;
  runs(group, linkPoints(g), 0.025);
  const body = box([0.16, 0.12, 0.12], NEUTRAL.structure, [g.position[0], g.position[1], g.position[2]]);
  body.name = "body";
  const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, actuator, 16), new THREE.MeshStandardMaterial({ color: NEUTRAL.frame, roughness: 0.6 }));
  stem.position.set(g.position[0], g.position[1] + 0.06 + actuator / 2, g.position[2]);
  const handle = asStatus(box([0.2, 0.02, 0.04], ISA101.stopped, [g.position[0], g.position[1] + 0.07 + actuator, g.position[2]]));
  handle.name = "handle";
  group.add(body, stem, handle);
  return {
    group,
    handle,
    update(opening: number) {
      const along = THREE.MathUtils.degToRad(g.rotation_deg);
      handle.rotation.y = along + (1 - Math.min(Math.max(opening, 0), 1)) * (Math.PI / 2);
      setColor(handle, opening >= 0.999 ? ISA101.running : ISA101.stopped);
    },
  };
}

/** On/off valve: body, actuator, and a handle across the line shut, along it open. */
export const valveOnoff: Builder = (g) => {
  const v = valve(g, 0.14);
  v.update(0);
  return {
    id: g.id,
    type: g.type,
    object: v.group,
    labelAnchor: new THREE.Vector3(g.position[0], g.position[1] + 0.35, g.position[2]),
    pickable: [],
    update(state) {
      v.update(Number(state.opening ?? 0));
    },
  };
};

/** Control valve: body, a taller actuator, and a handle that turns with the stem position. */
export const valveControl: Builder = (g) => {
  const v = valve(g, 0.24);
  v.update(0);
  return {
    id: g.id,
    type: g.type,
    object: v.group,
    labelAnchor: new THREE.Vector3(g.position[0], g.position[1] + 0.45, g.position[2]),
    pickable: [],
    update(state) {
      v.update(Number(state.position ?? 0) / 100);
    },
  };
};

/**
 * Pump: a volute and its motor at the origin, joined to its ends; the volute is green while the
 * pump runs, and the coupling turns with its speed.
 */
export const pump: Builder = (g) => {
  const group = new THREE.Group();
  group.name = g.id;
  runs(group, linkPoints(g), 0.03);
  const at = new THREE.Vector3(g.position[0], g.position[1], g.position[2]);
  const volute = asStatus(new THREE.Mesh(new THREE.CylinderGeometry(0.13, 0.13, 0.1, 24), new THREE.MeshStandardMaterial({ color: ISA101.stopped, roughness: 0.5, metalness: 0.3 })));
  volute.name = "volute";
  volute.rotation.x = Math.PI / 2;
  volute.position.copy(at);
  const motor = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.26, 20), new THREE.MeshStandardMaterial({ color: NEUTRAL.frame, roughness: 0.6 }));
  motor.rotation.x = Math.PI / 2;
  motor.position.copy(at).add(new THREE.Vector3(0, 0, -0.2));
  const coupling = box([0.16, 0.03, 0.03], NEUTRAL.structure, [at.x, at.y, at.z - 0.06]);
  coupling.name = "coupling";
  const base = box([0.3, 0.04, 0.5], NEUTRAL.frame, [at.x, at.y - 0.15, at.z - 0.1]);
  group.add(volute, motor, coupling, base);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: at.clone().add(new THREE.Vector3(0, 0.3, 0)),
    pickable: [],
    update(state) {
      setColor(volute, state.running ? ISA101.running : ISA101.stopped);
      coupling.rotation.z += (Number(state.speed ?? 0) / 100) * 0.6;
    },
  };
};

/** The way a link passes, from its first drawn point to its last, on the scene's axes. */
function along(g: Parameters<Builder>[0]): THREE.Vector3 {
  const pts = linkPoints(g);
  const d = pts[pts.length - 1].clone().sub(pts[0]);
  d.y = 0;
  return d.lengthSq() > 1e-9 ? d.normalize() : new THREE.Vector3(1, 0, 0);
}

/**
 * Check valve (PLAN 5.9): a body in the line with its cover on top and an arrow the way it
 * passes. The cover is green while it passes forward, alarm yellow while it passes backward (the
 * `passing` fault), grey shut.
 */
export const checkValve: Builder = (g) => {
  const group = new THREE.Group();
  group.name = g.id;
  runs(group, linkPoints(g), 0.025);
  const at = new THREE.Vector3(g.position[0], g.position[1], g.position[2]);
  const body = box([0.18, 0.12, 0.12], NEUTRAL.structure, [at.x, at.y, at.z]);
  body.name = "body";
  const cover = asStatus(new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.03, 20), new THREE.MeshStandardMaterial({ color: ISA101.stopped })));
  cover.name = "cover";
  cover.position.set(at.x, at.y + 0.075, at.z);
  const arrow = new THREE.Mesh(new THREE.ConeGeometry(0.025, 0.07, 12), new THREE.MeshStandardMaterial({ color: NEUTRAL.frame, roughness: 0.6 }));
  arrow.name = "arrow";
  arrow.position.set(at.x, at.y + 0.1, at.z);
  arrow.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), along(g));
  group.add(body, cover, arrow);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: at.clone().add(new THREE.Vector3(0, 0.3, 0)),
    pickable: [],
    update(state) {
      const q = Number(state.flow_m3h ?? 0);
      setColor(cover, q > 0 ? ISA101.running : q < 0 ? ISA101.alarmMedium : ISA101.stopped);
    },
  };
};

/**
 * Relief valve (PLAN 5.9): a body in the line, a spring bonnet standing on it and a cap that is
 * alarm yellow while it is lifted (passing above its set), grey seated. A process element only.
 */
export const reliefValve: Builder = (g) => {
  const group = new THREE.Group();
  group.name = g.id;
  runs(group, linkPoints(g), 0.025);
  const at = new THREE.Vector3(g.position[0], g.position[1], g.position[2]);
  const body = box([0.16, 0.12, 0.12], NEUTRAL.structure, [at.x, at.y, at.z]);
  body.name = "body";
  const bonnet = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.06, 0.24, 20), new THREE.MeshStandardMaterial({ color: NEUTRAL.frame, roughness: 0.6, metalness: 0.2 }));
  bonnet.name = "bonnet";
  bonnet.position.set(at.x, at.y + 0.18, at.z);
  const cap = asStatus(new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 0.06, 16), new THREE.MeshStandardMaterial({ color: ISA101.stopped })));
  cap.name = "cap";
  cap.position.set(at.x, at.y + 0.33, at.z);
  group.add(body, bonnet, cap);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: at.clone().add(new THREE.Vector3(0, 0.5, 0)),
    pickable: [],
    update(state) {
      setColor(cap, state.lifted ? ISA101.alarmMedium : ISA101.stopped);
    },
  };
};

/**
 * Filter (PLAN 5.9): a round housing standing in the line with its cover; a band round it turns
 * alarm yellow while the drop across it is at or above its switch (`dp_switch_kpa`).
 */
export const filter: Builder = (g) => {
  const group = new THREE.Group();
  group.name = g.id;
  runs(group, linkPoints(g), 0.025);
  const at = new THREE.Vector3(g.position[0], g.position[1], g.position[2]);
  const housing = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 0.4, 24), new THREE.MeshStandardMaterial({ color: NEUTRAL.structure, roughness: 0.5, metalness: 0.3 }));
  housing.name = "housing";
  housing.position.set(at.x, at.y + 0.02, at.z);
  const cover = new THREE.Mesh(new THREE.CylinderGeometry(0.13, 0.13, 0.04, 24), new THREE.MeshStandardMaterial({ color: NEUTRAL.frame, roughness: 0.6 }));
  cover.position.set(at.x, at.y + 0.24, at.z);
  const band = asStatus(new THREE.Mesh(new THREE.CylinderGeometry(0.125, 0.125, 0.05, 24, 1, true), new THREE.MeshStandardMaterial({ color: ISA101.stopped, side: THREE.DoubleSide })));
  band.name = "band";
  band.position.set(at.x, at.y + 0.12, at.z);
  group.add(housing, cover, band);
  const limit = num(g, "dp_switch_kpa", 100);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: at.clone().add(new THREE.Vector3(0, 0.45, 0)),
    pickable: [],
    update(state) {
      setColor(band, Number(state.dp_kpa ?? 0) >= limit ? ISA101.alarmMedium : ISA101.stopped);
    },
  };
};

/**
 * Agitator (PLAN 5.9): origin at the impeller's centre; the impeller, its shaft up `shaft_m` to
 * the tank's top and the motor standing there, green while it runs. The impeller turns while it
 * draws power.
 */
export const agitator: Builder = (g) => {
  const group = placed(g);
  const r = Math.max(num(g, "impeller_diameter", 0.3) / 2, 0.05);
  const shaft = Math.max(num(g, "shaft_m", 1), 0.1);
  const impeller = new THREE.Group();
  impeller.name = "impeller";
  const hub = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.6, r * 0.6, 0.012, 20), new THREE.MeshStandardMaterial({ color: NEUTRAL.structure, roughness: 0.4, metalness: 0.5 }));
  impeller.add(hub);
  for (let i = 0; i < 6; i++) {
    const blade = box([r * 0.45, 0.05, 0.01], NEUTRAL.structure, [0, 0, 0]);
    const a = (i / 6) * Math.PI * 2;
    blade.position.set(Math.cos(a) * r * 0.78, 0, Math.sin(a) * r * 0.78);
    blade.rotation.y = -a;
    impeller.add(blade);
  }
  const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.015, 0.015, shaft, 10), new THREE.MeshStandardMaterial({ color: NEUTRAL.structure, roughness: 0.4, metalness: 0.5 }));
  rod.position.y = shaft / 2;
  const motor = asStatus(new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, 0.22, 20), new THREE.MeshStandardMaterial({ color: ISA101.stopped })));
  motor.name = "motor";
  motor.position.y = shaft + 0.16;
  const stand = box([0.22, 0.05, 0.22], NEUTRAL.frame, [0, shaft + 0.025, 0]);
  group.add(impeller, rod, stand, motor);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, shaft + 0.45, 0),
    pickable: [],
    update(state) {
      setColor(motor, state.running ? ISA101.running : ISA101.stopped);
      if (Number(state.power_kw ?? 0) > 0) impeller.rotation.y += 0.35;
    },
  };
};

/** Heater: origin at the element's centre; a coiled element, green while it heats (ISA-101: running). */
export const heater: Builder = (g) => {
  const group = placed(g);
  const element = asStatus(new THREE.Mesh(new THREE.TorusGeometry(0.15, 0.02, 8, 24), new THREE.MeshStandardMaterial({ color: ISA101.stopped, roughness: 0.4, metalness: 0.4 })));
  element.name = "element";
  element.rotation.x = Math.PI / 2;
  group.add(element);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, 0.15, 0),
    pickable: [],
    update(state) {
      setColor(element, Number(state.power_kw ?? 0) > 0 ? ISA101.running : ISA101.stopped);
    },
  };
};

/** Transmitter: origin where it is drawn; a round head on a short neck, the usual field device. */
export const transmitter: Builder = (g) => {
  const group = placed(g);
  const head = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.05, 20), new THREE.MeshStandardMaterial({ color: NEUTRAL.structure, roughness: 0.5, metalness: 0.3 }));
  head.rotation.x = Math.PI / 2;
  head.position.y = 0.08;
  const neck = box([0.03, 0.08, 0.03], NEUTRAL.frame, [0, 0.02, 0]);
  group.add(head, neck);
  return { id: g.id, type: g.type, object: group, labelAnchor: new THREE.Vector3(0, 0.2, 0), pickable: [], update() {} };
};

/** Drive cabinet: origin at the cabinet; its door green while the drive runs, red when tripped. */
export const vfdMotor: Builder = (g) => {
  const group = placed(g);
  const cabinet = box([0.4, 0.8, 0.3], NEUTRAL.frame, [0, 0.4, 0]);
  const door = asStatus(box([0.3, 0.5, 0.02], ISA101.stopped, [0, 0.45, 0.16]));
  door.name = "door";
  group.add(cabinet, door);
  return {
    id: g.id,
    type: g.type,
    object: group,
    labelAnchor: new THREE.Vector3(0, 0.95, 0),
    pickable: [],
    update(state) {
      setColor(door, state.fault ? ISA101.alarmHigh : state.running ? ISA101.running : ISA101.stopped);
    },
  };
};

/**
 * Heat exchanger (PLAN 5.8a, ADR-0007 decision 16): origin at the centre of the frame's foot. A
 * plate pack between a fixed cover (local −z, where the four connections are) and a pressure
 * plate, on two guide bars, and each side's runs through the core's `hot_points` and
 * `cold_points` (scene coordinates). Neutral greys: temperatures are values and labels, not
 * colours; fouled plates turn alarm yellow.
 */
export const heatExchanger: Builder = (g) => {
  const width = num(g, "width", 0.4);
  const height = num(g, "height", 1);
  const depth = num(g, "depth", 0.6);
  const root = new THREE.Group();
  root.name = g.id;
  const body = placed(g);
  body.name = "body";
  const plate = 0.05; // the cover's and the pressure plate's thickness
  for (const z of [-depth / 2 + plate / 2, depth / 2 - plate / 2]) {
    body.add(box([width, height, plate], NEUTRAL.frame, [0, height / 2, z]));
  }
  const pack = new THREE.Mesh(
    new THREE.BoxGeometry(width * 0.86, height * 0.9, depth * 0.55),
    new THREE.MeshStandardMaterial({ color: NEUTRAL.structure, roughness: 0.6, metalness: 0.4 }),
  );
  pack.name = "plates";
  pack.position.set(0, height / 2, -depth / 2 + plate + depth * 0.275);
  body.add(pack);
  // the plates' edges, so the pack reads as plates and not a block
  const ribs: THREE.Vector3[] = [];
  const n = 12;
  for (let i = 1; i < n; i++) {
    const z = pack.position.z - depth * 0.275 + (i / n) * depth * 0.55;
    ribs.push(new THREE.Vector3(-width * 0.43, height * 0.05, z), new THREE.Vector3(-width * 0.43, height * 0.95, z));
    ribs.push(new THREE.Vector3(width * 0.43, height * 0.05, z), new THREE.Vector3(width * 0.43, height * 0.95, z));
  }
  body.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(ribs), new THREE.LineBasicMaterial({ color: NEUTRAL.slat })));
  for (const y of [height * 0.97, height * 0.03]) {
    const bar = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, depth, 12), new THREE.MeshStandardMaterial({ color: NEUTRAL.frame }));
    bar.rotation.x = Math.PI / 2;
    bar.position.set(0, y, 0);
    body.add(bar);
  }
  // the four connections on the fixed cover (local −z), each a stub out to where its run starts
  // (components/heat_exchanger.py: hot in high and hot out low on the left, cold the other way)
  const stubLength = 0.12;
  for (const [x, y] of [[-width / 4, 0.8], [-width / 4, 0.2], [width / 4, 0.2], [width / 4, 0.8]]) {
    const nozzle = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, stubLength, 12), new THREE.MeshStandardMaterial({ color: NEUTRAL.frame }));
    nozzle.name = "connection";
    nozzle.rotation.x = Math.PI / 2;
    nozzle.position.set(x, y * height, -depth / 2 - stubLength / 2);
    body.add(nozzle);
  }
  root.add(body);
  for (const side of ["hot", "cold"]) {
    const raw = Array.isArray(g[`${side}_points`]) ? (g[`${side}_points`] as number[][]) : [];
    const group = new THREE.Group();
    group.name = `${side}-runs`;
    const pts = raw.map((p) => new THREE.Vector3(p[0], p[1], p[2]));
    // [from end, inlet, outlet, to end]: the run in and the run out; between the two
    // connections the stream is inside the plates, not a pipe
    const inRun = new THREE.Group(), outRun = new THREE.Group();
    // an air side (PLAN 5.8b: a coil in a duct) runs at duct size, not as a pipe
    const radius = g[`${side}_fluid`] === "air" ? 0.15 : 0.025;
    runs(inRun, pts.slice(0, 2), radius);
    runs(outRun, pts.slice(2, 4), radius);
    for (const run of [inRun, outRun]) {
      for (const segment of [...run.children]) group.add(segment);
    }
    root.add(group);
  }
  return {
    id: g.id,
    type: g.type,
    object: root,
    labelAnchor: new THREE.Vector3(g.position[0], g.position[1] + height + 0.12, g.position[2]),
    pickable: [pack],
    update(state) {
      showStatus(pack, state.fouled ? ISA101.alarmMedium : null);
    },
  };
};
