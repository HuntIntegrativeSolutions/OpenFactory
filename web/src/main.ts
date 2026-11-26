// OpenFactory viewer (PLAN 1.11, 1.12): loads the scene from the core, builds one mesh per
// component from its type's builder (web/src/components/), streams /ws/state into component status,
// parts, and a HUD, and publishes window.__openfactory for tools/screenshot.py (PLAN 1.13). Orbit
// with the mouse; click a pushbutton to press it or a selector to turn it. Status colors are ISA-101
// (green running/active, grey stopped/idle). Geometry comes only from the scene JSON.
//
// Physics (PLAN 1.12, 2.0a): Rapier loads lazily and runs web/src/physics.ts at the core's dt,
// stepped only when a state frame arrives and exactly as many times as the core ticked since the
// previous frame (web/src/ticksync.ts, at most 10 per frame), never on wall-clock time. Each frame
// then sets belt speeds and pusher strokes for the next steps and adds or removes parts (the core
// decides which exist); parts render at their Rapier poses, eased between frames; photo-eye beam
// edges go upstream on /ws/events as {type: "sensor"} events carrying the core tick of their step. The core records them with its tick and never applies them (PLAN §3.3):
// The headless model is authoritative for PLC tags through Milestone 2; browser sensor events are parity-only.
// A part first seen in a frame is added before the step for its spawn tick + 1 (spawnStep), the
// tick the core first moved it in, so browser and core parts start on the same tick.
//
// Faults (PLAN 2.6): right-click (or long-press) a component for the fault menu (faultmenu.ts);
// a faulted component's label shows the fault in ISA-101 alarm yellow.
//
// Reconnect: when the state socket reconnects, the server may have restarted with another scene,
// so the viewer refetches /api/scene, rebuilds the plant if the document changed, and always starts
// a fresh physics world, part set, and event link (frames are ignored until that is done).
import { BurnerBanner } from "./burnerbanner";
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { TransformControls } from "three/addons/controls/TransformControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { CSS2DObject, CSS2DRenderer } from "three/addons/renderers/CSS2DRenderer.js";
import { BELT_TYPES, EventLink, fetchScene, streamInstructor, streamState, type PartState, type SceneDocument, type StateFrame, type Vec3 } from "./api";
import { loadRapier, offDeck, PlantPhysics, tiltDeg, type Rapier } from "./physics";
import { buildComponent, floorFor, type ComponentView } from "./components";
import { attachHousings } from "./housings";
import { attachMeshes } from "./meshes";
import { cssColor, ISA101 } from "./isa101";
import { ExamPanel, examPanelTop } from "./exampanel";
import { ChecksPanel } from "./checks";
import { TrendPanel } from "./trend";
import { FaultMenu } from "./faultmenu";
import { faultOf, isInstructorPath, tokenFromHash } from "./instructor";
import { EditorPanel } from "./editor/panel";
import { dimForeign, foreignFile } from "./editor/dim";
import { recolorGizmo } from "./editor/gizmo";
import { SnapMarker } from "./editor/markers";
import { findSnap, loadPorts, localPort, worldPort, type Snap } from "./editor/snap";
import { findRail, followersOn, MOUNT_TYPES, railsOf, type Follower, type RailDrop } from "./editor/mount";
import { placeNew, type Rect } from "./editor/place";
import { currentToken, rememberToken } from "./guarded";
import { PartMeshes } from "./parts";
import { ExplainPanel, stepPoints, trailPoints, type ExplainAnswer } from "./explainpanel";
import { PauseControls } from "./pausebar";
import { planSteps, spawnStep, strokeAt } from "./ticksync";
import { FrameStats } from "./framestats";
import { Flight, type FlightKey } from "./flight";
import { boxInView, fitPose, framedBounds, framePose, type VisibleArea } from "./framing";
import { aimPlan, grow, linkTouches, lookTargets, panelsShown, parseView, planFrame, scaleBar, viewParam } from "./views";
import { isJump, ReplayBar } from "./replaybar";
import { boundTags, LABEL_MODES, labelLines, parseLabels, showsValues, stackLabels, watchLine, type LabelMode, type LabelRect } from "./labels";
import { applyShadowRoles, buildStage, editOverlay, Lighting } from "./lighting";
import { SurroundingBatches } from "./surroundings";
import { initialSetting, PALETTE, readSetting, rememberSetting, SETTING_TOOLTIP, SETTINGS, type Setting } from "./setting";
import { runningLine } from "./running";
import { floatingPieces } from "./floating";
import { BELT_VIEW_TOOLTIP, BELT_VIEWS, initialBeltView, readBeltView, rememberBeltView, type BeltView } from "./beltview";
import { tintStage, type Stage } from "./stage";
import { StaticShadows } from "./staticshadow";
import { initialQuality, isAutomatedBrowser, QUALITIES, QUALITY_TOOLTIP, readStored, remember, type Quality } from "./quality";

/** localStorage, or null where reading it throws (blocked site data). */
function storage(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

window.__openfactory = {
  ready: false,
  scene: "",
  components: 0,
  frames: 0,
  simTime: 0,
  tick: 0,
  error: null,
  physics: "loading",
  sensorEvents: 0,
  physicsSteps: 0,
  droppedTicks: 0,
  maxTiltDeg: 0,
  maxOffDeckM: 0,
  offDeck: null,
  frameMs: null,
  frameP95Ms: null,
  renderMs: 0,
  drawCalls: 0,
  stateMs: 0,
  tilt: null,
  firstTick: null,
  reloads: 0,
  exam: false,
  viewers: 0,
  instructor: false, // PLAN 4.12: "connecting", "on" or "refused: <reason>" on /instructor
  faultMarkers: [] as string[], // ids whose label shows a fault marker

  panels: true, // false with ?panels=off
  meshes: { loaded: 0, failed: 0 },
  housings: { loaded: 0, failed: 0, types: [] as string[] },
  renderer: "", // PLAN 5.12a: what draws the frames
  flight: null as null | ReturnType<Flight["summary"]>, // PLAN 5.12a: the last flight's numbers
};

/** Phones report a device pixel ratio of 3 or more; rendering at that drops frames for no gain. */
const MAX_PIXEL_RATIO = 2;

const app = document.querySelector<HTMLDivElement>("#app");
if (!app) throw new Error("#app element missing from index.html");

/** `?panels=off` (ruled 2026-11-18, views.ts `panelsShown`): the panels are left out of the
 * picture by a class on <html> whose rules win over the display the panels set on every refresh. */
const panels = panelsShown(new URLSearchParams(window.location.search).get("panels"));
if (panels.warning) console.warn(`OpenFactory: ${panels.warning}`);
if (!panels.shown) {
  const style = document.createElement("style");
  style.textContent =
    ".of-no-panels #checks-panel, .of-no-panels #exam-panel, .of-no-panels #trend-panel, " +
    ".of-no-panels #trend-button { display: none !important; }";
  document.head.appendChild(style);
  document.documentElement.classList.add("of-no-panels");
}

window.__openfactory.panels = panels.shown;

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, MAX_PIXEL_RATIO));
renderer.setSize(window.innerWidth, window.innerHeight);
app.appendChild(renderer.domElement);

const labels = new CSS2DRenderer();
labels.setSize(window.innerWidth, window.innerHeight);
labels.domElement.style.cssText = "position:absolute;top:0;left:0;pointer-events:none";
app.appendChild(labels.domElement);

const hud = document.createElement("div");
hud.id = "hud";
hud.style.cssText =
  `position:absolute;top:12px;left:16px;font:14px/1.45 Arial,sans-serif;color:${cssColor("normalText")};` +
  // a dark translucent plate, as the labels have, so the text reads over the light floor (4.15a)
  "pointer-events:none;white-space:pre;background:rgba(31,42,54,0.75);border-radius:3px;padding:0 6px";
hud.textContent = "OpenFactory: connecting…";
app.appendChild(hud);

const scene = new THREE.Scene();
// PLAN 4.15a: the setting, light (the default) or dark; kept in the viewer, never in the scene
let setting: Setting = initialSetting(window.location.search, readSetting(storage()));
window.__openfactory.setting = setting;
// behind the sky (stage.ts), and all there is in the plan view: the horizon's colour
scene.background = new THREE.Color(PALETTE[setting].horizon);
// Lighting by quality level (PLAN 4.14, web/src/lighting.ts). The environment is three's own
// RoomEnvironment (MIT, in the three package), prefiltered once, the first time a level needs it.
const lighting = new Lighting(renderer, scene, () => {
  const pmrem = new THREE.PMREMGenerator(renderer);
  const texture = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  pmrem.dispose();
  return texture;
});
let quality: Quality = initialQuality(window.location.search, readStored(storage()), isAutomatedBrowser(navigator));
lighting.apply(quality);
lighting.setGround(PALETTE[setting].ground);
window.__openfactory.quality = quality;
// PLAN 5.11: surroundings drawn as instances, their shadows made once; ?staticshadows=off draws
// every caster every frame, as before 5.11 (for measuring the difference)
const surroundings = new SurroundingBatches();
const staticShadows = new StaticShadows(renderer, scene, lighting.sun);
staticShadows.enabled = new URLSearchParams(window.location.search).get("staticshadows") !== "off";

/** The quality control (PLAN 4.14): low, standard, high; a choice made here is remembered. */
const qualityControl = document.createElement("select");
qualityControl.id = "quality";
qualityControl.title = QUALITY_TOOLTIP;
qualityControl.style.cssText =
  // bottom left: the exam and editor panels hold the top right, the trend panel the bottom right
  `position:absolute;bottom:12px;left:16px;font:12px Arial,sans-serif;color:${cssColor("normalText")};` +
  "background:#1f2937;border:1px solid #4b5563;border-radius:3px;padding:2px 4px";
for (const level of QUALITIES) qualityControl.add(new Option(`quality: ${level}`, level));
qualityControl.value = quality;
qualityControl.addEventListener("change", () => {
  quality = qualityControl.value as Quality;
  remember(storage(), quality);
  lighting.apply(quality);
  if (stage) tintStage(stage, setting, quality); // PLAN 4.15a: the floor alike at every level
  staticShadows.invalidate();
  window.__openfactory.quality = quality;
});
app.appendChild(qualityControl);

/** The setting control (PLAN 4.15a): light or dark; a choice made here is remembered. */
const settingControl = document.createElement("select");
settingControl.id = "setting";
settingControl.title = SETTING_TOOLTIP;
settingControl.style.cssText =
  `position:absolute;bottom:12px;left:580px;font:12px Arial,sans-serif;color:${cssColor("normalText")};` +
  "background:#1f2937;border:1px solid #4b5563;border-radius:3px;padding:2px 4px";
for (const s of SETTINGS) settingControl.add(new Option(`setting: ${s}`, s));
settingControl.value = setting;
settingControl.addEventListener("change", () => {
  setting = settingControl.value as Setting;
  rememberSetting(storage(), setting);
  applySetting();
});
app.appendChild(settingControl);

// PLAN 4.15b: the belt view, status (the default) or realistic; kept as the setting is
let beltView: BeltView = initialBeltView(window.location.search, readBeltView(storage()));
window.__openfactory.belts = beltView;
/** The belt view control (PLAN 4.15b): status or realistic; a choice made here is remembered. */
const beltControl = document.createElement("select");
beltControl.id = "belts";
beltControl.title = BELT_VIEW_TOOLTIP;
beltControl.style.cssText =
  `position:absolute;bottom:12px;left:712px;font:12px Arial,sans-serif;color:${cssColor("normalText")};` +
  "background:#1f2937;border:1px solid #4b5563;border-radius:3px;padding:2px 4px";
for (const v of BELT_VIEWS) beltControl.add(new Option(`belts: ${v}`, v));
beltControl.value = beltView;
beltControl.addEventListener("change", () => {
  beltView = beltControl.value as BeltView;
  rememberBeltView(storage(), beltView);
  window.__openfactory.belts = beltView;
  for (const v of views) v.setBeltView?.(beltView);
  renderLabels();
});
app.appendChild(beltControl);
const camera = new THREE.PerspectiveCamera(45, window.innerWidth / window.innerHeight, 0.05, 200);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
/** The plan view (PLAN 5.14c, `?view=top`): a second camera, orthographic and straight down, with
 * its own controls (pan and zoom, no orbit); the same renderer draws through it. */
const planCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.05, 100);
let planControls: OrbitControls | null = null;
let planHalfHeight = 1;
/** The camera the plant is drawn, picked and projected through. */
let active: THREE.Camera = camera;
function inPlan(): boolean {
  return active === planCamera;
}
/** The plan view's scale bar and north arrow (bottom left, above the quality control). */
const scaleBox = document.createElement("div");
scaleBox.id = "scale-bar";
scaleBox.style.cssText =
  `display:none;position:absolute;bottom:44px;left:16px;font:12px Arial,sans-serif;color:${cssColor("normalText")};` +
  "background:rgba(31,42,54,0.75);border-radius:3px;padding:4px 8px;pointer-events:none";
let scaleShown = "";
function updateScaleBar(): void {
  if (!inPlan()) return;
  const pxPerMetre = (window.innerHeight * planCamera.zoom) / (planCamera.top - planCamera.bottom);
  const bar = scaleBar(pxPerMetre);
  const key = `${bar.label}:${bar.px.toFixed(1)}`;
  if (key === scaleShown) return;
  scaleShown = key;
  scaleBox.innerHTML = "";
  const north = document.createElement("div");
  north.textContent = "N ↑   plan view";
  north.style.marginBottom = "3px";
  const line = document.createElement("div");
  line.id = "scale-bar-line";
  line.style.cssText = `width:${bar.px.toFixed(1)}px;height:4px;border:1px solid ${cssColor("normalText")};border-top:none`;
  const text = document.createElement("div");
  text.id = "scale-bar-label";
  text.textContent = bar.label;
  scaleBox.append(north, line, text);
  window.__openfactory.scaleBar = { metres: bar.metres, px: bar.px, pxPerMetre };
}

/** Width of the editor panel the plant should be centred clear of (PLAN 4.1c), 0 outside edit
 * mode or when the window is too narrow for both. */
let panelWidth = 0;
/** How far the view's centre is shifted left for the panel, in CSS pixels (fitCamera). */
let viewShiftPx = 0;

/** Size the camera to the window; with the editor panel open, shift the view's centre left to
 * the middle of the part of the window the panel does not cover (a wider virtual view, of which
 * the window shows all but the panel's width on the left). */
function fitCamera(): void {
  const w = window.innerWidth;
  const h = window.innerHeight;
  const p = w - panelWidth >= 320 ? panelWidth : 0;
  viewShiftPx = p;
  camera.aspect = (w + p) / h;
  if (p) camera.setViewOffset(w + p, h, p, 0, w, h);
  else camera.clearViewOffset();
  camera.updateProjectionMatrix();
  planCamera.left = -planHalfHeight * (w / h);
  planCamera.right = planHalfHeight * (w / h);
  planCamera.updateProjectionMatrix();
  fitHud();
}

/** Keep the status lines clear of the editor panel (PLAN 4.1c fix 3): with the panel open they
 * wrap within the uncovered part of the window instead of running under it. */
function fitHud(): void {
  const panel = document.getElementById("editor-panel");
  const covered = panel ? panel.offsetWidth : 0;
  hud.style.maxWidth = covered ? `${Math.max(120, window.innerWidth - covered - 32)}px` : "";
  hud.style.whiteSpace = covered ? "pre-wrap" : "pre";
  hud.style.overflowWrap = covered ? "anywhere" : "";
}

window.addEventListener("resize", () => {
  fitCamera();
  renderer.setSize(window.innerWidth, window.innerHeight);
  labels.setSize(window.innerWidth, window.innerHeight);
});

/** A component's label (PLAN 5.14d): an outer element the CSS2D renderer places (it rewrites
 * its transform every frame) and an inner one holding the text, which stacking shifts down. */
function label(id: string): { object: CSS2DObject; text: HTMLDivElement } {
  const outer = document.createElement("div");
  const text = document.createElement("div");
  text.className = "of-label";
  text.dataset.labelId = id;
  text.textContent = id;
  text.style.cssText =
    `font:12px/1.3 Arial,sans-serif;color:${cssColor("normalText")};background:rgba(31,42,54,0.75);` +
    "padding:1px 5px;border-radius:3px;white-space:pre";
  outer.appendChild(text);
  return { object: new CSS2DObject(outer), text };
}

/** Point the camera at the components' bounds (web/src/framing.ts). */
function frameCamera(bounds: THREE.Box3): void {
  const pose = framePose(bounds, camera.fov);
  camera.position.copy(pose.position);
  controls.target.copy(pose.target);
  controls.update();
}

const parts = new PartMeshes();
scene.add(parts.group);

/** Why it happened (PLAN 5.14g, explainpanel.ts): a click on a part draws its trail and lists
 * its story; Esc or the panel's × clears both. Not in the editor. */
const trailGroup = new THREE.Group();
trailGroup.name = "explain-trail";
scene.add(trailGroup);
const explainPanel = new ExplainPanel(() => closeExplain());

function clearTrail(): void {
  for (const child of [...trailGroup.children]) {
    trailGroup.remove(child);
    const mesh = child as THREE.Mesh;
    mesh.geometry?.dispose();
    (mesh.material as THREE.Material | undefined)?.dispose();
  }
}

function drawTrail(answer: ExplainAnswer): void {
  clearTrail();
  const material = () => new THREE.MeshBasicMaterial({ color: ISA101.highlight, depthTest: false, transparent: true, opacity: 0.9 });
  const points = trailPoints(answer).map(([x, y, z]) => new THREE.Vector3(x, y, z));
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1];
    const b = points[i];
    const length = a.distanceTo(b);
    if (length < 1e-6) continue;
    const segment = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, length, 6), material());
    segment.position.copy(a).add(b).multiplyScalar(0.5);
    segment.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.clone().sub(a).normalize());
    segment.renderOrder = 10;
    trailGroup.add(segment);
  }
  for (const [x, y, z] of stepPoints(answer)) {
    const mark = new THREE.Mesh(new THREE.SphereGeometry(0.035, 12, 8), material());
    mark.position.set(x, y, z);
    mark.renderOrder = 11;
    trailGroup.add(mark);
  }
}

function closeExplain(): void {
  clearTrail();
  explainPanel.hide();
  window.__openfactory.explained = null;
}

/** Ask the server why, for one part, and show the answer. */
async function explainPart(id: string): Promise<void> {
  try {
    const res = await fetch("/api/explain", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ part: id }) });
    const answer = (await res.json()) as ExplainAnswer & { detail?: unknown };
    if (!res.ok) {
      clearTrail();
      explainPanel.showError(typeof answer.detail === "string" ? answer.detail : `refused (${res.status})`);
      window.__openfactory.explained = { error: res.status };
      return;
    }
    drawTrail(answer);
    explainPanel.show(answer);
    window.__openfactory.explained = { subject: answer.subject, steps: answer.steps.length, trail: answer.trail.length, meshes: trailGroup.children.length };
  } catch (err) {
    explainPanel.showError(String(err));
    window.__openfactory.explained = { error: String(err) };
  }
}

/** The part under a viewport point, if any. */
function pickPart(clientX: number, clientY: number): string | null {
  const raycaster = new THREE.Raycaster();
  raycaster.setFromCamera(new THREE.Vector2((clientX / window.innerWidth) * 2 - 1, -(clientY / window.innerHeight) * 2 + 1), active);
  const hit = raycaster.intersectObjects(parts.group.children, false)[0];
  return hit ? hit.object.name : null;
}
let views: ComponentView[] = [];
let plant: THREE.Object3D[] = []; // what buildScene added: component views, floor, grid
interface LabelEntry {
  label: CSS2DObject;
  text: HTMLDivElement;
  fault: string | null;
  shown: string | null; // the text on screen, null with no label
}
const labelsById = new Map<string, LabelEntry>();

/** Values in the picture (PLAN 5.14d, labels.ts): ids, tags with live values, or off; `?labels=`
 * and the labels control. Past 40 components only the selected component (`?look=`, else the
 * last one clicked) and what touches it show values. */
const askedLabels = parseLabels(new URLSearchParams(window.location.search).get("labels"));
if (askedLabels.warning) console.warn(`OpenFactory: ${askedLabels.warning}`);
let labelMode: LabelMode = askedLabels.mode;
let tagsOf = new Map<string, { name: string; dtype: string }[]>();
let selectedLive: string | null = null;
let valueFocus = new Set<string>();
window.__openfactory.labels = labelMode;

function renderLabel(id: string, entry: LabelEntry): void {
  const values = showsValues(doc?.components.length ?? 0, id, valueFocus);
  // PLAN 5.11: a surrounding's label shows only while it is selected, so pieces never pile up
  const quiet = surroundingIds.has(id) && id !== selectedLive && id !== editorSelected;
  const lines = quiet ? null : labelLines(labelMode, id, tagsOf.get(id) ?? [], lastFrame?.io ?? null, entry.fault, values);
  const shown = lines ? lines.join("\n") : null;
  // PLAN 4.15b: in the realistic view a conveyor's label plate carries its status, exact
  const plate = beltView === "realistic" && RUNS_A_BELT.has(typeOf.get(id) ?? "")
    ? cssColor(lastFrame?.components[id]?.running ? "running" : "stopped")
    : "";
  if (entry.text.dataset.plate !== plate) {
    entry.text.dataset.plate = plate;
    entry.text.style.borderLeft = plate ? `4px solid ${plate}` : "";
  }
  if (shown === entry.shown) return;
  entry.shown = shown;
  entry.label.visible = shown !== null; // the CSS2D renderer hides an invisible object's element
  if (shown !== null) entry.text.textContent = shown;
  stackDue = true;
}

/** Types whose belt's status the realistic view puts on the label plate (PLAN 4.15b). */
const RUNS_A_BELT = new Set([...BELT_TYPES, "turntable", "lift"]);
/** Component id -> type, for the label plate. */
const typeOf = new Map<string, string>();

/** The codes the scene's emitters give their parts, by part name (PLAN 5.10), for the labels on
 * the cartons (PLAN 4.15b): from the scene document, so no state frame carries them. */
function partCodes(d: SceneDocument): Map<string, string | number> {
  const codes = new Map<string, string | number>();
  for (const c of d.components) {
    for (const spec of (c.parts as { name?: string; code?: string | number }[] | undefined) ?? []) {
      if (spec.name && spec.code !== undefined && spec.code !== null) codes.set(spec.name, spec.code);
    }
  }
  return codes;
}

/** The stage the plant stands on (stage.ts), where it was last built: its floor and the plant's bounds. */
let stage: Stage | null = null;
let stageAt: { floorY: number; bounds: THREE.Box3 } | null = null;

/** Build the stage for the current setting, replacing the one there (PLAN 4.15a). */
function placeStage(): void {
  if (!stageAt) return;
  if (stage) {
    for (const o of [stage.floor, stage.grid, stage.sky, stage.lanes]) {
      scene.remove(o);
      o.traverse((m) => (m as THREE.Mesh).geometry?.dispose());
    }
    plant = plant.filter((o) => ![stage!.floor, stage!.grid, stage!.sky, stage!.lanes].includes(o));
  }
  stage = buildStage(stageAt.floorY, setting, stageAt.bounds);
  tintStage(stage, setting, quality);
  scene.add(stage.floor, stage.grid, stage.sky, stage.lanes);
  plant.push(stage.floor, stage.grid, stage.sky, stage.lanes);
}

/** Switch to the current setting: the stage, the background behind it, the light from below. */
function applySetting(): void {
  (scene.background as THREE.Color).setHex(PALETTE[setting].horizon);
  lighting.setGround(PALETTE[setting].ground);
  window.__openfactory.setting = setting;
  placeStage();
}

/** Surroundings (PLAN 5.11) in the scene, and the component the editor has selected. */
const surroundingIds = new Set<string>();
let editorSelected: string | null = null;

/** The views to frame and to fit the sun to: the plant, not the building round it (PLAN 5.11),
 * unless the scene is only surroundings. */
function plantViews(): ComponentView[] {
  const plantOnly = views.filter((v) => !surroundingIds.has(v.id));
  return plantOnly.length ? plantOnly : views;
}

function renderLabels(): void {
  for (const [id, entry] of labelsById) renderLabel(id, entry);
}

/** The selected component and what touches it, whose labels show values past 40 components. */
function focusOn(id: string | null): void {
  selectedLive = id;
  const boxes = new Map(views.map((v) => [v.id, framedBounds([v.object])]));
  valueFocus = new Set(id && doc ? lookTargets(doc, id, linkTouches(doc, boxes)) : []);
  window.__openfactory.labelFocus = [...valueFocus];
  renderLabels();
}

let stackDue = true;
let stackedAt = 0;
/** Stack labels that would overlap (labels.ts `stackLabels`): from the boxes the CSS2D renderer
 * placed (the outer elements, which a shift of the inner text does not move), at most every
 * 100 ms or after a label's text changed. */
function stackLabelsNow(now: number): void {
  if (!stackDue && now - stackedAt < 100) return;
  stackDue = false;
  stackedAt = now;
  const rects: LabelRect[] = [];
  const shown: [string, LabelEntry][] = [];
  for (const [id, entry] of labelsById) {
    const outer = entry.label.element;
    if (entry.shown === null || outer.style.display === "none" || !outer.isConnected) continue;
    const r = outer.getBoundingClientRect();
    rects.push({ id, left: r.left, top: r.top, width: r.width, height: r.height });
    shown.push([id, entry]);
  }
  const shift = stackLabels(rects);
  for (const [id, entry] of shown) {
    const dy = shift.get(id) ?? 0;
    const transform = dy ? `translateY(${dy.toFixed(1)}px)` : "";
    if (entry.text.style.transform !== transform) entry.text.style.transform = transform;
  }
}

/** The instructor view (PLAN 4.12): /instructor, fault markers even in exam mode, read-only
 * exam switches. A token in the URL fragment is kept for this tab and taken off the address bar. */
const INSTRUCTOR = isInstructorPath(location.pathname);
if (INSTRUCTOR) {
  const fromHash = tokenFromHash(location.hash);
  if (fromHash) {
    rememberToken(fromHash);
    history.replaceState(null, "", location.pathname + location.search);
  }
  window.__openfactory.instructor = "connecting";
}

/** Show a component's injected fault on its label (ISA-101 alarm yellow), or clear it. */
function markFault(id: string, fault: string | null): void {
  const entry = labelsById.get(id);
  if (!entry || entry.fault === fault) return;
  entry.fault = fault;
  window.__openfactory.faultMarkers = [...labelsById].filter(([, e]) => e.fault).map(([k]) => k);
  const el = entry.text;
  el.style.background = fault ? cssColor("alarmMedium") : "rgba(31,42,54,0.75)";
  el.style.color = fault ? cssColor("background") : cssColor("normalText");
  renderLabel(id, entry);
}

/** Remove the plant built by buildScene, labels included (CSS2D elements live in the DOM). */
function clearScene(): void {
  for (const object of plant) {
    object.traverse((o) => {
      if (o instanceof CSS2DObject) o.element.remove();
      if (o instanceof THREE.Mesh || o instanceof THREE.LineSegments) o.geometry.dispose();
    });
    scene.remove(object);
  }
  plant = [];
  stage = null;
  views = [];
  labelsById.clear();
  surroundings.clear();
  surroundingIds.clear();
}

function buildScene(doc: SceneDocument, frame = true): void {
  burnerBanner.update(doc.components.map((g) => g.type)); // PLAN 5.8c, ADR-0007 decision 9
  const floorY = floorFor(doc.components);
  // PLAN 4.15b/c: the belt view, and the scene a bracket or a guard rail's gap is derived from
  const context = { floorY, beltView, scene: { components: doc.components, connections: doc.connections } };
  views = doc.components.map((g) => buildComponent(g, context));
  parts.setCodes(partCodes(doc));
  for (const v of views) if (v.object.userData.surrounding) surroundingIds.add(v.id);
  typeOf.clear();
  for (const v of views) typeOf.set(v.id, v.type);
  tagsOf = boundTags(doc);
  for (const view of views) {
    scene.add(view.object);
    const tag = label(view.id);
    tag.object.position.copy(view.labelAnchor);
    view.object.add(tag.object);
    const entry: LabelEntry = { label: tag.object, text: tag.text, fault: null, shown: view.id };
    labelsById.set(view.id, entry);
    renderLabel(view.id, entry);
    applyShadowRoles(view.object);
  }
  // PLAN 5.11: every surrounding's parts as a few instanced meshes; their shadows made once
  surroundings.build(views);
  scene.add(surroundings.group);
  staticShadows.setStatics(surroundings.batches);
  window.__openfactory.surroundings = { pieces: surroundingIds.size, batches: surroundings.batches.length, instances: surroundings.instances };
  plant = [...views.map((v) => v.object), surroundings.group];
  const bounds = framedBounds(plantViews().map((v) => v.object));
  // PLAN 4.15a: the floor, sky and lane markings of the current setting, round the plant
  stageAt = { floorY, bounds: plantBox() };
  placeStage();
  if (frame) frameCamera(bounds);
  // the shadow camera covers the plant down to the floor its shadows land on (PLAN 4.14), after
  // every rebuild, edits included, even when the camera stays where the user left it; the
  // surroundings it covers are those within SURROUNDINGS_SHADOW_M of the plant (PLAN 5.11)
  lighting.fit(shadowBounds(bounds).expandByPoint(bounds.getCenter(new THREE.Vector3()).setY(floorY)));
  staticShadows.invalidate();
}

/** The plant's own bounds (no surroundings, no labels), for the lane markings (PLAN 4.15a). */
function plantBox(): THREE.Box3 {
  const box = new THREE.Box3();
  for (const v of plantViews()) box.expandByObject(v.object);
  return box;
}

/** How far round the plant the sun's shadow camera reaches for surroundings, m (PLAN 5.11). */
const SURROUNDINGS_SHADOW_M = 3;
/** Surroundings whose whole extent fits in a sphere this big are covered by the sun's shadow
 * camera whole, so none of their shadows is cut off in a straight line (blind review of
 * 2026-11-26); a bigger hall is covered only near the plant, which keeps the plant's shadows sharp. */
const WHOLE_SHADOW_RADIUS_M = 15;

/** The plant's bounds grown to take in the parts of the surroundings near it (PLAN 5.11). */
function shadowBounds(plantBounds: THREE.Box3): THREE.Box3 {
  const out = plantBounds.clone();
  if (out.isEmpty() || plantViews() === views) return out;
  const all = framedBounds(views.map((v) => v.object));
  if (all.getBoundingSphere(new THREE.Sphere()).radius <= WHOLE_SHADOW_RADIUS_M) return all;
  const near = plantBounds.clone().expandByScalar(SURROUNDINGS_SHADOW_M);
  const box = new THREE.Box3();
  for (const v of views) {
    if (!surroundingIds.has(v.id)) continue;
    for (const proxy of v.object.children) {
      if (!(proxy as THREE.Mesh).isMesh) continue;
      box.setFromObject(proxy);
      if (box.intersectsBox(near)) out.union(box.intersect(near));
    }
  }
  return out;
}

/** Next selector position on a click: a -> b -> a, or a -> center -> b -> a with 3 positions. */
function nextPosition(geometryPositions: unknown, current: string): string {
  const order = geometryPositions === 3 ? ["a", "center", "b"] : ["a", "b"];
  return order[(order.indexOf(current) + 1) % order.length];
}

function wireClicks(): void {
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  renderer.domElement.addEventListener("click", (e) => {
    if (!editing()) {
      const part = pickPart(e.clientX, e.clientY); // PLAN 5.14g: a part's story and trail
      if (part) {
        void explainPart(part);
        return;
      }
      const picked = pickComponent(e.clientX, e.clientY);
      if (picked && picked.id !== selectedLive) focusOn(picked.id); // past 40 components: its values
    }
    pointer.set((e.clientX / window.innerWidth) * 2 - 1, -(e.clientY / window.innerHeight) * 2 + 1);
    raycaster.setFromCamera(pointer, camera);
    const pickable = views.flatMap((v) => v.pickable.map((o) => [o, v] as const));
    const hit = raycaster.intersectObjects(pickable.map(([o]) => o), false)[0];
    const view = hit && pickable.find(([o]) => o === hit.object)?.[1];
    if (!view || !doc || !events || editing()) return;
    if (view.type === "pushbutton") events.send({ type: "press", id: view.id });
    if (view.type === "selector_switch") {
      const geometry = doc.components.find((c) => c.id === view.id);
      const current = String(lastFrame?.components[view.id]?.position ?? "a");
      events.send({ type: "select", id: view.id, value: nextPosition(geometry?.positions, current) });
    }
  });
}

const burnerBanner = new BurnerBanner(); // PLAN 5.8c: a scene with a burner says so
let doc: SceneDocument | null = null; // the scene the plant was built from
let loading = true; // (re)loading the scene: frames are ignored
let rapier: Rapier | null = null;
let lastFrame: StateFrame | null = null;
let physics: PlantPhysics | null = null;
let events: EventLink | null = null;

let lastTick: number | null = null; // core tick the physics world has reached
const strokes = new Map<string, number>(); // pusher stroke, stopper raise, deck angle at lastTick
const corePositions = new Map<string, Vec3>(); // each part's core position in the last frame
const coreYaws = new Map<string, number>(); // each part's drawn yaw in the last frame (PLAN 2.5b)

/** A part's yaw to draw, degrees (PLAN 2.5b): its own, plus the deck's angle while a turntable
 * carries it (the core sends it relative to the deck). */
function drawnYaw(p: PartState, frame: StateFrame): number {
  const own = typeof p.yaw_deg === "number" ? p.yaw_deg : 0;
  const deck = p.carrier ? views.find((v) => v.id === p.carrier) : undefined;
  return deck?.type === "turntable" ? own + Number(frame.components[deck.id]?.angle_deg ?? 0) : own;
}

/**
 * Advance the physics world to the frame's core tick (PLAN 2.0a): exactly (tick - lastTick) steps,
 * at most MAX_STEPS_PER_FRAME, with the inputs of the previous frame (as in the parity replay, a
 * tick moves parts with the inputs reached at the end of the tick before) and pusher strokes
 * interpolated across the steps. Each beam edge goes upstream with the core tick of its step.
 */
function stepToFrame(frame: StateFrame): void {
  if (!physics) return;
  const plan = planSteps(lastTick, frame.tick);
  const target = new Map<string, number>(); // pusher strokes (m)
  const raise = new Map<string, number>(); // stopper blades (fraction raised)
  const turn = new Map<string, number>(); // turntable decks (degrees)
  const swing = new Map<string, number>(); // diverter arms (degrees)
  const rise = new Map<string, number>(); // lift decks (m above the bottom)
  for (const view of views) {
    const state = frame.components[view.id];
    if (view.type === "pusher") target.set(view.id, Number(state?.position_m ?? 0));
    if (view.type === "stopper") raise.set(view.id, Number(state?.position ?? 0));
    if (view.type === "turntable") turn.set(view.id, Number(state?.angle_deg ?? 0));
    if (view.type === "diverter_arm") swing.set(view.id, Number(state?.angle_deg ?? 0));
    if (view.type === "lift") rise.set(view.id, Number(state?.height_m ?? 0));
  }
  // Parts the core places this frame (held, or on a turning deck) move from their last core
  // position to this frame's across the steps instead of being simulated (PLAN §3.3).
  const following = frame.parts.filter((p) => p.follow && physics!.hasPart(p.id));
  // A part the core stopped placing during these ticks is simulated again from its last placed
  // position for all of them, not held still until the next frame.
  for (const p of frame.parts) if (!p.follow) physics.release(p.id, p.velocity); // no-op unless it was followed
  // Parts the core spawned during this frame's ticks join on the tick it first moved them.
  const known = new Set(physics.partIds());
  const joining = new Map<number, PartState[]>();
  for (const p of frame.parts) {
    const i = known.has(p.id) || !p.spawn_position ? 0 : spawnStep(plan, p.spawn_tick);
    if (i) joining.set(i, [...(joining.get(i) ?? []), p]);
  }
  const status = window.__openfactory;
  for (let i = 1; i <= plan.steps; i++) {
    for (const p of joining.get(i) ?? []) physics.addPart(p.id, p.size, p.spawn_position ?? p.position, [0, 0, 0], drawnYaw(p, frame));
    for (const [id, to] of target) physics.setPusher(id, strokeAt(strokes.get(id) ?? to, to, i, plan.steps));
    for (const [id, to] of raise) physics.setStopper(id, strokeAt(strokes.get(id) ?? to, to, i, plan.steps));
    for (const [id, to] of turn) physics.setTurntable(id, strokeAt(strokes.get(id) ?? to, to, i, plan.steps));
    for (const [id, to] of swing) physics.setDiverter(id, strokeAt(strokes.get(id) ?? to, to, i, plan.steps));
    for (const [id, to] of rise) physics.setLift(id, strokeAt(strokes.get(id) ?? to, to, i, plan.steps));
    for (const p of following) {
      const from = corePositions.get(p.id) ?? p.position;
      const yaw = drawnYaw(p, frame);
      physics.follow(
        p.id,
        [0, 1, 2].map((a) => strokeAt(from[a], p.position[a], i, plan.steps)) as Vec3,
        strokeAt(coreYaws.get(p.id) ?? yaw, yaw, i, plan.steps),
      );
    }
    const tick = plan.firstTick + i - 1;
    for (const edge of physics.step()) {
      events?.send({ t: frame.t, tick, type: "sensor", id: edge.id, value: edge.blocked });
      status.sensorEvents = Number(status.sensorEvents) + 1;
    }
  }
  status.physicsSteps = Number(status.physicsSteps) + plan.steps;
  status.droppedTicks = Number(status.droppedTicks) + plan.dropped;
  lastTick = frame.tick;
  // Inputs for the steps of the next frame: belt speeds, plate strokes, and the part set (the
  // core decides which parts exist; a part not added above starts at the core's pose for this tick).
  for (const view of views) {
    const state = frame.components[view.id] ?? {};
    if (BELT_TYPES.has(view.type) || view.type === "turntable" || view.type === "lift") physics.setBelt(view.id, Number(state.speed_mps ?? 0));
  }
  for (const [id, to] of target) {
    strokes.set(id, to);
    if (plan.steps === 0) physics.setPusher(id, to);
  }
  for (const [id, to] of raise) {
    strokes.set(id, to);
    if (plan.steps === 0) physics.setStopper(id, to);
  }
  for (const [id, to] of turn) {
    strokes.set(id, to);
    if (plan.steps === 0) physics.setTurntable(id, to);
  }
  for (const [id, to] of swing) {
    strokes.set(id, to);
    if (plan.steps === 0) physics.setDiverter(id, to);
  }
  for (const [id, to] of rise) {
    strokes.set(id, to);
    if (plan.steps === 0) physics.setLift(id, to);
  }
  // Joining a run (or a restarted one): devices start at this frame's pose, not swept to it
  // through the parts added below during the next step (PLAN 2.9, the tipped box).
  if (plan.reset) physics.snapDevices();
  for (const p of frame.parts) {
    if (p.follow && plan.steps === 0) physics.follow(p.id, p.position, drawnYaw(p, frame));
    corePositions.set(p.id, p.position);
    coreYaws.set(p.id, drawnYaw(p, frame));
  }
  for (const id of corePositions.keys()) if (!frame.parts.some((p) => p.id === id)) corePositions.delete(id);
  for (const id of coreYaws.keys()) if (!frame.parts.some((p) => p.id === id)) coreYaws.delete(id);
  const alive = new Set(frame.parts.map((p) => p.id));
  for (const id of physics.partIds()) if (!alive.has(id)) physics.removePart(id);
  for (const p of frame.parts) physics.addPart(p.id, p.size, p.position, p.velocity, drawnYaw(p, frame));
  const carried = new Set(frame.parts.filter((p) => p.carrier).map((p) => p.id));
  const carrierOf = new Map(frame.parts.filter((p) => p.carrier && !p.follow).map((p) => [p.id, p.carrier!]));
  for (const id of physics.partIds()) {
    const pose = physics.part(id);
    if (!pose) continue;
    parts.setPose(id, pose.position, pose.rotation);
    // The core holds every part it carries upright: a drawn tilt there is the viewer departing
    // from it (PLAN 2.9). A falling part (off a belt end or pushed into a chute) may tumble.
    const tilt = carried.has(id) ? tiltDeg(pose.rotation) : 0;
    if (tilt > Number(status.maxTiltDeg)) {
      status.maxTiltDeg = tilt;
      status.tilt = { part: id, tick: frame.tick, deg: tilt, position: pose.position };
    }
    // ... and on its carrier's deck (the position check): a part drawn off it, such as a pushed box
    // thrown beyond the divert belt, is the viewer departing from the core too. Parts the core
    // places (follow) are drawn at its position anyway.
    const carrier = carrierOf.get(id);
    const deck = carrier === undefined ? undefined : doc?.components.find((g) => g.id === carrier);
    if (deck) {
      const off = offDeck(deck, pose.position, Number(frame.components[deck.id]?.angle_deg ?? 0));
      if (off > Number(status.maxOffDeckM)) {
        status.maxOffDeckM = off;
        status.offDeck = { part: id, carrier, tick: frame.tick, m: off, position: pose.position };
      }
    }
  }
}

function onFrame(frame: StateFrame): void {
  if (loading || !doc) return;
  const start = performance.now();
  lastFrame = frame;
  pauseControls.show(frame.sim_paused === true); // PLAN 5.14h: every viewer's banner
  window.__openfactory.simPaused = frame.sim_paused === true;
  for (const view of views) {
    const state = frame.components[view.id] ?? {};
    view.update(state);
    markFault(view.id, faultOf(frame, view.id));
  }
  // the values this frame's io gives (PLAN 5.14d); a belt's status on its label plate (4.15b)
  if (labelMode === "tags" || beltView === "realistic") renderLabels();
  parts.update(frame.parts, (p) => drawnYaw(p, frame));
  // PLAN 5.14f: a replay that seeks or steps back jumps there; its parts do not glide
  if (replaying() && isJump(shownTick, frame.tick, replayBar?.jumpLimit())) parts.snap();
  shownTick = frame.tick;
  replayBar?.frame(frame.tick);
  stepToFrame(frame);
  const status = window.__openfactory;
  status.frames += 1;
  status.simTime = frame.t;
  status.tick = frame.tick;
  status.labelsTick = frame.tick; // the tick the labels' values are from
  status.firstTick ??= frame.tick;
  status.parts = parts.count;
  status.viewers = frame.viewers ?? 1;
  if (frame.instructor) status.instructor = "on";
  examPanel?.sync(frame.io); // switches are the core's: another viewer's turn shows here (PLAN 4.3)
  status.ready = true;
  hud.textContent =
    `OpenFactory · ${doc.scene.name}${doc.mode === "replay" ? "   REPLAY" : ""}` +
    `${INSTRUCTOR ? "   INSTRUCTOR" : ""}\n` +
    `t = ${frame.t.toFixed(2)} s   tick ${frame.tick}   parts ${frame.parts.length}` +
    `${frame.viewers === undefined ? "" : `   viewers ${frame.viewers}`}\n` +
    `${runningLine(views, frame.components)}\n` + // every machine that runs (PLAN 4.15c)
    frameLine();
  // PLAN 5.14i: the stand-in script's own state, with the tags' values (labels=tags)
  const program = labelMode === "tags" ? watchLine(frame.watch) : null;
  if (program) hud.textContent += `\n${program}`;
  status.watchLine = program;
  examPanel?.avoid(hud); // below the status lines on a narrow screen
  placeChecks();
  stateCost.frame(start, performance.now() - start);
  status.stateMs = stateCost.renderMs; // main-thread ms per state frame: scene updates and physics
}

const stateCost = new FrameStats(40);
let shownTick: number | null = null; // the tick of the last frame drawn
let replayBar: ReplayBar | null = null; // `openfactory replay`'s pause, seek and step (PLAN 5.14f)
let examPanel: ExamPanel | null = null; // set in start(); synced from every state frame
let checksPanel: ChecksPanel | null = null; // the live checks (PLAN 4.1i), set in start()

/** The checks panel at the top right: below the exam panel when that is shown, else below the
 * status lines on a narrow screen, as the exam panel is placed. */
function placeChecks(): void {
  if (!checksPanel || checksPanel.element.style.display === "none") return;
  const exam = examPanel?.element;
  const top = exam && exam.style.display !== "none"
    ? exam.getBoundingClientRect().bottom + 8
    : examPanelTop(hud.getBoundingClientRect(), checksPanel.element.offsetWidth, window.innerWidth);
  checksPanel.placeAt(top);
}

const frameStats = new FrameStats();

/** The flight (PLAN 5.12a, flight.ts): tools/flight.py hands the viewer a path once; the
 * animation loop flies it and leaves the statistics in window.__openfactory.flight. */
let flight: Flight | null = null;
Object.assign(window, {
  __openfactoryFlight: {
    start(keys: FlightKey[]): void {
      flight = new Flight(keys);
      window.__openfactory.flight = null;
    },
  },
});
/** What draws the frames (PLAN 5.12a): the WebGL renderer's own name where the browser gives it
 * (a GPU, or SwiftShader in CI), for the flight's record. */
function rendererName(): string {
  const gl = renderer.getContext();
  const info = gl.getExtension("WEBGL_debug_renderer_info");
  return String(info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER));
}
window.__openfactory.renderer = rendererName();

/**
 * The stats overlay's frame line (PLAN 2.9): mean and p95 time between rendered frames, then
 * where the main thread's time goes: rendering per frame, and per 20 Hz state frame the scene
 * updates and viewer physics. A frame time well above those is spent on the GPU (or its driver).
 */
function frameLine(): string {
  const mean = frameStats.meanMs;
  const p95 = frameStats.p95Ms;
  if (mean === null || p95 === null) return "frame: measuring";
  return `frame ${mean.toFixed(1)} ms (${(1000 / mean).toFixed(0)} fps), p95 ${p95.toFixed(1)} ms   ` +
    `render ${frameStats.renderMs.toFixed(1)} ms   state ${stateCost.renderMs.toFixed(1)} ms   ` +
    `draw calls ${renderer.info.render.calls}   quality ${quality}   view: ${setting}, ${beltView}`; // which view (PLAN 4.15a, 4.15b)
}

/**
 * Fetch /api/scene and (re)build: the plant only if the document changed, and always a fresh
 * physics world, part set, tick sync, and event link, because a reconnect may follow a server
 * restart (ticks and part ids start again).
 */
/** A recording served by `openfactory replay` (PLAN 2.12): parts are drawn where it has them,
 * with no viewer physics, as when Rapier fails to load. */
/** The scene editor (PLAN 4.1, `openfactory edit`): no viewer physics, clicks select. */
function editing(): boolean {
  return doc?.mode === "edit";
}

function replaying(): boolean {
  return doc?.mode === "replay";
}

async function loadScene(): Promise<void> {
  await applyScene(await fetchScene());
}

/** Build the plant from a scene document (a fetched one, or an editor preview's). */
async function applyScene(next: SceneDocument): Promise<void> {
  loading = true;
  const status = window.__openfactory;
  if (!doc || JSON.stringify(next) !== JSON.stringify(doc)) {
    // an editor preview redraws the plant where the user is looking (PLAN 4.1c)
    const keepCamera = doc !== null && editing() && next.mode === "edit";
    if (doc) status.reloads = Number(status.reloads) + 1;
    clearScene();
    doc = next;
    buildScene(doc, !keepCamera);
    // custom housings (PLAN 2.15) are in place before the first frame is drawn, or have failed
    const specs = new Map(doc.components.filter((g) => g.mesh).map((g) => [g.id, g.mesh!]));
    status.meshes = await attachMeshes(views, specs);
    // default models (PLAN 4.2) for every other component whose type has one
    status.housings = await attachHousings(views, new Set(specs.keys()));
    // PLAN 5.4e: in a plant, another file's components are drawn dimmed (after their housings)
    status.dimmed = doc.edit ? dimForeign(doc, views) : [];
    // housings and custom meshes arrived after buildScene set the roles: set them again (PLAN 4.14)
    for (const view of views) applyShadowRoles(view.object);
    status.scene = doc.scene.name;
    status.components = doc.components.length;
  }
  physics?.free();
  physics = null;
  parts.clear();
  lastTick = null;
  strokes.clear();
  corePositions.clear();
  lastFrame = null;
  shownTick = null;
  events = new EventLink();
  if (rapier && !editing()) {
    physics = replaying() ? null : new PlantPhysics(rapier, { components: doc.components, connections: doc.connections, friction: doc.scene.friction, dt: doc.dt });
  }
  loading = false;
}

/** The component under a viewport point: the view whose object tree holds the first hit. */
function pickComponent(clientX: number, clientY: number): { id: string; type: string } | null {
  const raycaster = new THREE.Raycaster();
  raycaster.setFromCamera(new THREE.Vector2((clientX / window.innerWidth) * 2 - 1, -(clientY / window.innerHeight) * 2 + 1), active);
  const hits = raycaster.intersectObjects(views.map((v) => v.object), true);
  // Solid meshes first: an emitter's or remover's nearly transparent outline box should not hide
  // the equipment behind it; it is picked only when nothing solid is under the pointer.
  const ghost = (o: THREE.Object3D) => {
    const m = (o as THREE.Mesh).material as THREE.Material | undefined;
    return !m || (m.transparent && m.opacity < 0.2) || o instanceof THREE.LineSegments;
  };
  for (const hit of [...hits.filter((h) => !ghost(h.object)), ...hits.filter((h) => ghost(h.object))]) {
    for (let o: THREE.Object3D | null = hit.object; o; o = o.parent) {
      const view = views.find((v) => v.object === o);
      if (view) return { id: view.id, type: view.type };
    }
  }
  return null;
}

/** Where a component's origin, or `local` in its frame (PLAN 4.14 pixel test), is on screen, in
 * CSS pixels (for tools/screenshot.py and the integration tests). */
function screenOf(id: string, local?: [number, number, number]): [number, number] | null {
  const view = views.find((v) => v.id === id);
  if (!view) return null;
  const world = local ? view.object.localToWorld(new THREE.Vector3(...local)) : view.object.getWorldPosition(new THREE.Vector3());
  const p = world.project(active);
  return [((p.x + 1) / 2) * window.innerWidth, ((1 - p.y) / 2) * window.innerHeight];
}

/** A world point on screen through the camera in use, CSS pixels (PLAN 5.14c tests). */
function project(x: number, y: number, z: number): [number, number] {
  active.updateMatrixWorld();
  const p = new THREE.Vector3(x, y, z).project(active);
  return [((p.x + 1) / 2) * window.innerWidth, ((1 - p.y) / 2) * window.innerHeight];
}

/** The screen box of a component's drawn views (a composite instance's parts with it), as
 * [left, top, right, bottom] CSS pixels, or null when nothing is drawn for it. */
function screenBox(id: string): [number, number, number, number] | null {
  const drawn = views.filter((v) => v.id === id || (doc?.components.find((c) => c.id === v.id)?.composite as { id?: string } | undefined)?.id === id);
  if (!drawn.length) return null;
  const box = framedBounds(drawn.map((v) => v.object));
  let out: [number, number, number, number] = [Infinity, Infinity, -Infinity, -Infinity];
  for (const x of [box.min.x, box.max.x]) for (const y of [box.min.y, box.max.y]) for (const z of [box.min.z, box.max.z]) {
    const [sx, sy] = project(x, y, z);
    out = [Math.min(out[0], sx), Math.min(out[1], sy), Math.max(out[2], sx), Math.max(out[3], sy)];
  }
  return out;
}

/** Switch to the plan view (PLAN 5.14c): the whole plant from straight above, north up. */
function showPlan(): void {
  const bounds = framedBounds(views.map((v) => v.object));
  if (bounds.isEmpty()) return;
  const aspect = window.innerWidth / window.innerHeight;
  const frame = planFrame(bounds, aspect);
  const floor = Math.min(bounds.min.y, 0);
  planHalfHeight = frame.halfHeight;
  aimPlan(planCamera, frame, aspect, bounds.max.y, floor);
  planControls = new OrbitControls(planCamera, renderer.domElement);
  planControls.enableRotate = false;
  planControls.screenSpacePanning = true;
  planControls.target.set(frame.centre.x, floor, frame.centre.z);
  planControls.update();
  controls.enabled = false;
  active = planCamera;
  scaleBox.style.display = "block";
  updateScaleBar();
}

/** `?look=ID` and `?view=...` (PLAN 5.14c), once the plant is drawn. Anything not understood is the
 * default view with a console warning, never an exception. */
function applyUrlView(): void {
  const status = window.__openfactory;
  status.view = "default";
  try {
    const params = new URLSearchParams(window.location.search);
    const asked = parseView(params.get("view"));
    const look = params.get("look");
    if (asked.kind === "default" && asked.warning) console.warn(`OpenFactory: ${asked.warning}`);
    if (asked.kind !== "default" && look) console.warn(`OpenFactory: ?look=${look} is ignored: ?view= sets the camera`);
    if (asked.kind === "pose") {
      camera.position.copy(asked.position);
      controls.target.copy(asked.target);
      controls.update();
      status.view = "pose";
      return;
    }
    if (asked.kind === "top") {
      if (editing()) {
        console.warn("OpenFactory: ?view=top is not offered in the editor (its gizmo works in the 3D view)");
        return;
      }
      showPlan();
      status.view = "top";
      return;
    }
    if (look === null) return;
    const boxes = new Map(views.map((v) => [v.id, framedBounds([v.object])]));
    const ids = doc ? lookTargets(doc, look, linkTouches(doc, boxes)) : [];
    const objects = views.filter((v) => ids.includes(v.id)).map((v) => v.object);
    if (!objects.length) {
      console.warn(`OpenFactory: ?look=${look}: no such component; the default view is shown`);
      return;
    }
    const pose = fitPose(grow(framedBounds(objects)), camera.fov, { width: window.innerWidth, height: window.innerHeight, covered: viewShiftPx });
    camera.position.copy(pose.position);
    controls.target.copy(pose.target);
    controls.update();
    status.view = `look ${look}`;
    status.look = ids;
    focusOn(look);
  } catch (err) {
    console.warn(`OpenFactory: the view in the address was not applied (${String(err)}); the default view is shown`);
    status.view = "default";
  }
}

/** The labels control (PLAN 5.14d), bottom left beside Copy view. */
const labelsControl = document.createElement("select");
labelsControl.id = "labels";
labelsControl.title = "Labels: component ids, ids with each bound tag and its live value, or none (a fault is always shown)";
labelsControl.style.cssText =
  `position:absolute;bottom:12px;left:256px;font:12px Arial,sans-serif;color:${cssColor("normalText")};` +
  "background:#1f2937;border:1px solid #4b5563;border-radius:3px;padding:2px 4px";
for (const mode of LABEL_MODES) labelsControl.add(new Option(`labels: ${mode}`, mode));
labelsControl.value = labelMode;
labelsControl.addEventListener("change", () => {
  labelMode = labelsControl.value as LabelMode;
  window.__openfactory.labels = labelMode;
  renderLabels();
});

/** "Copy view" (PLAN 5.14c): the view on screen as `view=...`, on the clipboard. */
const copyViewButton = document.createElement("button");
copyViewButton.id = "copy-view";
copyViewButton.textContent = "Copy view";
copyViewButton.title = "Copy this view as ?view=... for the address bar or tools/screenshot.py --view";
copyViewButton.style.cssText =
  `position:absolute;bottom:12px;left:170px;font:12px Arial,sans-serif;color:${cssColor("normalText")};` +
  "background:#1f2937;border:1px solid #4b5563;border-radius:3px;padding:2px 6px;cursor:pointer";
copyViewButton.addEventListener("click", () => {
  const param = viewParam(inPlan(), camera.position, controls.target);
  window.__openfactory.copiedView = param;
  const done = (text: string) => {
    copyViewButton.textContent = text;
    window.setTimeout(() => (copyViewButton.textContent = "Copy view"), 1500);
  };
  if (navigator.clipboard?.writeText) navigator.clipboard.writeText(param).then(() => done("Copied"), () => done(param));
  else done(param);
});

/** Capture (PLAN 5.14e): "show the assistant what I see". The Capture button or the C key takes
 * the picture at that moment, then asks for a note; Enter sends both with the camera and the
 * selected component to POST /api/capture, which writes the folder (the server names it). Not
 * offered in the editor, in a replay, or to a trainee in exam mode. */
const captureButton = document.createElement("button");
captureButton.id = "capture";
captureButton.textContent = "Capture";
captureButton.title = "Capture what you see for the assistant: the picture, the camera, a note, the state and the last 60 s (C)";
captureButton.style.cssText =
  `position:absolute;bottom:12px;left:366px;font:12px Arial,sans-serif;color:${cssColor("normalText")};` +
  "background:#1f2937;border:1px solid #4b5563;border-radius:3px;padding:2px 6px;cursor:pointer";
const captureBox = document.createElement("div");
captureBox.id = "capture-box";
captureBox.style.cssText =
  `display:none;position:absolute;bottom:44px;left:16px;z-index:10;width:min(420px,calc(100vw - 32px));` +
  `font:12px Arial,sans-serif;color:${cssColor("normalText")};background:#111827;border:1px solid #4b5563;` +
  "border-radius:4px;padding:8px";
const captureNote = document.createElement("textarea");
captureNote.id = "capture-note";
captureNote.rows = 3;
captureNote.maxLength = 2000;
captureNote.placeholder = "A note for the assistant, e.g. box jammed here (Enter saves, Shift+Enter a new line, Esc cancels)";
captureNote.style.cssText =
  `width:100%;box-sizing:border-box;font:12px Arial,sans-serif;color:${cssColor("normalText")};background:#1f2937;` +
  "border:1px solid #4b5563;border-radius:3px;resize:vertical";
const captureStatus = document.createElement("div");
captureStatus.id = "capture-status";
captureStatus.style.cssText = `display:none;position:absolute;bottom:44px;left:16px;z-index:10;font:12px Arial,sans-serif;color:${cssColor("normalText")};background:rgba(31,42,54,0.9);border-radius:3px;padding:4px 8px;max-width:calc(100vw - 32px);overflow-wrap:anywhere`;
captureBox.append(captureNote);
let pendingCapture: Record<string, unknown> | null = null;

/** The picture as the person sees it: the plant drawn this moment, then the labels, the status
 * lines and the plan view's scale bar, which are page elements, drawn onto the same canvas. */
function grabPicture(): string {
  renderer.render(scene, active);
  labels.render(scene, active);
  const source = renderer.domElement;
  const out = document.createElement("canvas");
  out.width = source.width;
  out.height = source.height;
  const ctx = out.getContext("2d")!;
  ctx.drawImage(source, 0, 0);
  ctx.scale(source.width / window.innerWidth, source.height / window.innerHeight);
  const text = (el: HTMLElement, lines: string[], px: number, lineHeight: number, padX: number, padY: number) => {
    const r = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    if (style.backgroundColor && style.backgroundColor !== "rgba(0, 0, 0, 0)") {
      ctx.fillStyle = style.backgroundColor;
      ctx.fillRect(r.left, r.top, r.width, r.height);
    }
    ctx.fillStyle = style.color;
    ctx.font = `${px}px Arial, sans-serif`;
    ctx.textBaseline = "top";
    lines.forEach((line, i) => ctx.fillText(line, r.left + padX, r.top + padY + i * lineHeight + (lineHeight - px) / 2));
  };
  for (const entry of labelsById.values()) {
    if (entry.shown === null || entry.label.element.style.display === "none") continue;
    text(entry.text, entry.shown.split("\n"), 12, 15.6, 5, 1);
  }
  text(hud, (hud.textContent ?? "").split("\n"), 14, 20.3, 0, 0);
  if (inPlan()) {
    text(scaleBox, ["N ↑   plan view"], 12, 15, 8, 4);
    const bar = document.getElementById("scale-bar-line")?.getBoundingClientRect();
    const label = document.getElementById("scale-bar-label");
    if (bar && label) {
      ctx.strokeStyle = cssColor("normalText");
      ctx.strokeRect(bar.left, bar.top, bar.width, bar.height);
      text(label, [label.textContent ?? ""], 12, 14, 0, 0);
    }
  }
  return out.toDataURL("image/png");
}

function captureOffered(): boolean {
  return !editing() && !replaying() && !(window.__openfactory.exam && !INSTRUCTOR);
}

/** A capture being written: no other starts until it is (Part 1 of the 2026-11-18 review). */
let captureSaving = false;
/** The C that opened the note box is still held: its auto-repeats are not typed into the note. */
let heldC = false;

function openCapture(byKey = false): void {
  if (!captureOffered() || pendingCapture || captureSaving) return;
  heldC = byKey;
  const plan = inPlan();
  const position = plan ? planCamera.position : camera.position;
  const target = plan ? (planControls?.target ?? controls.target) : controls.target;
  pendingCapture = {
    image: grabPicture(), // what was on screen when Capture was pressed, before the note box
    camera: { position: position.toArray(), target: target.toArray(), plan },
    view: viewParam(plan, camera.position, controls.target),
    selected: selectedLive,
    viewer_tick: Number(window.__openfactory.tick),
    labels: labelMode,
  };
  captureStatus.style.display = "none";
  captureBox.style.display = "block";
  captureNote.value = "";
  captureNote.focus();
  window.__openfactory.capturing = true;
}

function closeCapture(): void {
  pendingCapture = null;
  captureBox.style.display = "none";
  window.__openfactory.capturing = false;
}

async function saveCapture(): Promise<void> {
  if (!pendingCapture) return;
  const body = { ...pendingCapture, note: captureNote.value };
  closeCapture();
  captureSaving = true;
  window.__openfactory.captureSaving = true;
  captureButton.disabled = true;
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const token = currentToken();
  if (token) headers["X-OpenFactory-Fault-Token"] = token;
  let shown: string;
  try {
    const res = await fetch("/api/capture", { method: "POST", headers, body: JSON.stringify(body) });
    const answer = (await res.json()) as { folder?: string; tick?: number; files?: string[]; detail?: unknown };
    if (res.ok) {
      window.__openfactory.lastCapture = answer;
      shown = `Captured to ${answer.folder}`;
    } else {
      window.__openfactory.lastCapture = { error: res.status, detail: answer.detail };
      shown = `Capture refused (${res.status}): ${typeof answer.detail === "string" ? answer.detail : "see the console"}`;
      console.warn("OpenFactory: capture refused", res.status, answer.detail);
    }
  } catch (err) {
    window.__openfactory.lastCapture = { error: String(err) };
    shown = `Capture failed: ${String(err)}`;
  } finally {
    captureSaving = false;
    window.__openfactory.captureSaving = false;
    captureButton.disabled = false;
  }
  captureStatus.textContent = shown;
  captureStatus.style.display = "block";
  window.setTimeout(() => (captureStatus.style.display = "none"), 5000);
}

const isC = (e: KeyboardEvent) => e.key === "c" || e.key === "C";
captureButton.addEventListener("click", () => openCapture());
captureNote.addEventListener("keydown", (e) => {
  e.stopPropagation(); // typing a note is not a shortcut
  if (heldC && e.repeat && isC(e)) {
    e.preventDefault(); // the C that opened the box, still held: not part of the note
    return;
  }
  heldC = false;
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    void saveCapture();
  } else if (e.key === "Escape") {
    closeCapture();
  }
});
/** A key typed into a text field (an input, a text area, a list, or an editable element) is
 * text, never a shortcut. */
function typingIn(target: EventTarget | null): boolean {
  return (
    target instanceof HTMLInputElement ||
    target instanceof HTMLTextAreaElement ||
    target instanceof HTMLSelectElement ||
    (target instanceof HTMLElement && target.isContentEditable)
  );
}
window.addEventListener("keydown", (e) => {
  if (typingIn(e.target) || e.ctrlKey || e.metaKey || e.altKey) return;
  if (isC(e)) {
    e.preventDefault();
    if (!e.repeat) openCapture(true); // a held key writes one capture, not a run of them
  }
});
window.addEventListener("keyup", (e) => {
  if (isC(e)) heldC = false;
});
window.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !typingIn(e.target) && window.__openfactory.explained) closeExplain();
});

/** Show the Capture button only where a capture is offered (refreshed with the exam state). */
function placeCapture(): void {
  captureButton.style.display = captureOffered() ? "block" : "none";
  pauseControls.offer(pauseOffered());
}

/** Pause and step a live run (PLAN 5.14h, pausebar.ts): Space, the Pause and Step buttons, and
 * the banner every viewer shows while the simulation is paused. */
async function pauseRequest(path: string, body: object): Promise<void> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const token = currentToken();
  if (token) headers["X-OpenFactory-Fault-Token"] = token;
  const res = await fetch(path, { method: "POST", headers, body: JSON.stringify(body) });
  const answer = (await res.json()) as { paused?: boolean; tick?: number; detail?: unknown };
  window.__openfactory.pauseAnswer = res.ok ? answer : { error: res.status, detail: answer.detail };
  if (res.ok && typeof answer.paused === "boolean") pauseControls.show(answer.paused);
}
const pauseControls = new PauseControls({
  pause: (paused) => pauseRequest("/api/pause", { paused }),
  step: () => pauseRequest("/api/step", { steps: 1 }),
});

function pauseOffered(): boolean {
  return !editing() && !replaying() && !(window.__openfactory.exam && !INSTRUCTOR);
}

window.addEventListener("keydown", (e) => {
  if (e.key !== " " || typingIn(e.target) || e.repeat || e.ctrlKey || e.metaKey || e.altKey) return;
  if (!pauseOffered()) return; // a replay's Space is its own bar's
  e.preventDefault();
  void pauseControls.toggle();
});

async function start(): Promise<void> {
  await loadScene();
  app!.append(scaleBox, copyViewButton, labelsControl, captureButton, captureBox, captureStatus, explainPanel.element, pauseControls.controls, pauseControls.banner, burnerBanner.element);
  if (pauseOffered()) {
    fetch("/api/pause")
      .then((r) => (r.ok ? r.json() : null))
      .then((s: { protocols?: string[] } | null) => s && pauseControls.setProtocols(s.protocols ?? []))
      .catch(() => void 0);
  }
  applyUrlView();
  wireClicks();
  const menu = new FaultMenu({ target: renderer.domElement, pick: pickComponent });
  const exam = new ExamPanel(INSTRUCTOR);
  examPanel = exam;
  const refreshExam = () =>
    exam.refresh().then((on) => {
      window.__openfactory.exam = on;
      placeCapture();
    });
  await refreshExam();
  // trend panel (PLAN 3.6): any AI tag's last ten minutes; ?trend=TAG opens it on that tag
  const trend = new TrendPanel();
  if (doc) trend.setScene(doc);
  const wanted = new URLSearchParams(window.location.search).get("trend");
  if (wanted) trend.open(wanted);
  Object.assign(window, {
    __openfactoryTrend: trend,
    // this browser's own camera (PLAN 4.3: each viewer orbits independently)
    __openfactoryCamera: () => camera.position.toArray(),
    // PLAN 4.15c: what each component costs to draw: its visible meshes and lines (a draw call
    // each, an instanced mesh one) and their triangles, for the cost per type that orders 4.15f
    __openfactoryCost: () => views.map((v) => {
      let calls = 0;
      let triangles = 0;
      v.object.traverseVisible((o) => {
        const m = o as THREE.Mesh;
        if (!(m.isMesh || (o as THREE.LineSegments).isLineSegments) || !m.geometry) return;
        if (m.isMesh && (m.material as THREE.Material).visible === false) return;
        calls += 1;
        if (!m.isMesh) return;
        const n = m.geometry.index ? m.geometry.index.count : (m.geometry.getAttribute("position")?.count ?? 0);
        triangles += (n / 3) * ((o as THREE.InstancedMesh).isInstancedMesh ? (o as THREE.InstancedMesh).count : 1);
      });
      return { id: v.id, type: v.type, calls, triangles: Math.round(triangles) };
    }),
    // PLAN 4.15c: the pieces of the plant (not its surroundings) that touch neither floor nor body
    __openfactoryFloating: () => (stageAt ? floatingPieces(views, stageAt.floorY, 0.01, (v) => !surroundingIds.has(v.id)) : null),
    // PLAN 4.15b tests: where a named part of a component is (the drive lamp), and a camera aimed
    __openfactoryWorldOf: (id: string, name: string) => {
      const part = views.find((v) => v.id === id)?.object.getObjectByName(name);
      return part ? part.getWorldPosition(new THREE.Vector3()).toArray() : null;
    },
    __openfactoryAim: (from: [number, number, number], at: [number, number, number]) => {
      camera.position.set(...from);
      controls.target.set(...at);
      controls.update();
    },
    __openfactoryFaultMenu: menu,
    __openfactoryScreenOf: screenOf,
    // PLAN 5.14c: projection through the camera in use, a component's screen box, the view's text
    __openfactoryProject: project,
    __openfactoryScreenBox: screenBox,
    __openfactoryViewParam: () => viewParam(inPlan(), camera.position, controls.target),
    // the component under a viewport point, for tests that click one (PLAN 4.1b)
    __openfactoryPick: (x: number, y: number) => pickComponent(x, y)?.id ?? null,
    __openfactoryPartTargets: () => parts.targets(),
    // PLAN 5.14g: the part under a point, and a part's story asked for as a click would
    __openfactoryPickPart: (x: number, y: number) => pickPart(x, y),
    __openfactoryExplain: (id: string) => explainPart(id),
    // PLAN 5.14f: every part drawn where its frame has it (the strip waits on this), and the
    // picture as a capture takes it (the strip's stills)
    __openfactoryPartsSettled: () => parts.settled(),
    __openfactoryGrab: () => grabPicture(),
    // PLAN 5.14d: each label on screen, its text and drawn box (after stacking)
    __openfactoryLabels: () =>
      [...labelsById]
        .filter(([, e]) => e.shown !== null && e.label.element.style.display !== "none")
        .map(([id, e]) => ({ id, text: e.text.textContent, box: e.text.getBoundingClientRect().toJSON() })),
    __openfactorySetLabels: (mode: LabelMode) => {
      labelsControl.value = mode;
      labelsControl.dispatchEvent(new Event("change"));
    },
  });
  if (editing()) {
    await startEditor();
    streamState(onFrame, () => void 0);
    return;
  }
  if (replaying()) {
    replayBar = new ReplayBar();
    app!.append(replayBar.element);
    await replayBar.start();
    window.setInterval(() => void replayBar?.refresh(), 1000); // the end of a replay shows play
  }
  placeCapture();
  // live checks (PLAN 4.1i): read-only, the trainee's view and the instructor's alike
  checksPanel = new ChecksPanel(INSTRUCTOR);
  checksPanel.start();
  Object.assign(window, { __openfactoryChecks: checksPanel });
  try {
    rapier = await loadRapier();
    if (doc && !replaying()) physics = new PlantPhysics(rapier, { components: doc.components, connections: doc.connections, friction: doc.scene.friction, dt: doc.dt });
    window.__openfactory.physics = replaying() ? "off: replay" : `rapier ${rapier.version()}`;
  } catch (err) {
    window.__openfactory.physics = `off: ${String(err)}`; // parts follow the core positions instead
  }
  const reload = () => {
    loadScene().then(refreshExam).then(() => doc && trend.setScene(doc)).catch((err: unknown) => {
      window.__openfactory.error = String(err);
      hud.textContent = `OpenFactory: ${String(err)}`;
    });
  };
  if (INSTRUCTOR) {
    streamInstructor(currentToken(), onFrame, (reason) => {
      window.__openfactory.instructor = `refused: ${reason}`;
      hud.textContent =
        `OpenFactory · INSTRUCTOR VIEW REFUSED\n${reason}\n` +
        "Open /instructor#token=<the server's fault token>.";
    }, reload);
  } else {
    streamState(onFrame, reload);
  }
}

/** Edit mode (PLAN 4.1b, 4.1c): the editor panel, click to select, a box around the selection,
 * and a gizmo that moves the selection on the floor or turns it about the vertical axis, on a
 * 0.05 m and 15 degree grid that Shift turns off. A composite instance moves as one: the gizmo
 * holds a handle at the instance's own position, and its parts follow it while dragging. */
async function startEditor(): Promise<void> {
  let selectedId: string | null = null;
  let outline: THREE.BoxHelper | THREE.Box3Helper | null = null;
  let suppressClick = false;
  const handle = new THREE.Object3D();
  scene.add(handle);
  const gizmo = new TransformControls(camera, renderer.domElement);
  recolorGizmo(gizmo); // no status color on any handle (PLAN 4.1c fix 2, editor/gizmo.ts)
  scene.add(editOverlay(gizmo.getHelper())); // no shadows from the gizmo (PLAN 4.14)
  const GRID_M = 0.05;
  const GRID_RAD = THREE.MathUtils.degToRad(15);
  const snap = (on: boolean) => {
    gizmo.setTranslationSnap(on ? GRID_M : null);
    gizmo.setRotationSnap(on ? GRID_RAD : null);
  };
  snap(true);
  let free = false; // Shift held: no grid, along a rail too
  window.addEventListener("keydown", (e) => e.key === "Shift" && ((free = true), snap(false)));
  window.addEventListener("keyup", (e) => e.key === "Shift" && ((free = false), snap(true)));
  const setMode = (mode: "move" | "turn") => {
    gizmo.setMode(mode === "move" ? "translate" : "rotate");
    gizmo.showX = mode === "move";
    gizmo.showY = mode === "turn";
    gizmo.showZ = mode === "move";
  };
  /** The views drawn for a component in the file: itself, or a composite instance's parts. */
  const boundsOf = (objects: THREE.Object3D[]) => {
    const box = new THREE.Box3();
    for (const o of objects) box.expandByObject(o);
    return box;
  };
  const viewsOf = (id: string) =>
    views.filter((v) => {
      if (v.id === id) return true;
      const g = doc?.components.find((c) => c.id === v.id);
      return (g?.composite as { id?: string } | undefined)?.id === id;
    });
  let dragStart: { handle: THREE.Matrix4; objects: [THREE.Object3D, THREE.Matrix4][] } | null = null;
  // snap ports (PLAN 4.1d): a conveyor dragged near another's end snaps to it on release
  const marker = new SnapMarker();
  scene.add(marker.object);
  let candidate: Snap | null = null;
  // mount ports (PLAN 4.1g1): a sensor, pusher, stopper or diverter dragged over a belt or
  // beside it drops on its nearer rail; the server places it (core/mounts.py, ruling 6)
  let railDrop: RailDrop | null = null;
  const railFor = (): RailDrop | null => {
    if (!selectedId || !doc || gizmo.mode !== "translate") return null;
    const mine = doc.components.find((c) => c.id === selectedId);
    if (!mine || !MOUNT_TYPES.includes(mine.type) || mine.composite) return null;
    // PLAN 5.4e: only the edited file's conveyors; another area's are not in this file
    const conveyors = doc.components
      .filter((c) => railsOf(c.snaps as never).length && foreignFile(doc, c.id) === null)
      .map((c) => ({ id: c.id, ports: railsOf(c.snaps as never) }));
    return findRail([handle.position.x, handle.position.y, handle.position.z], conveyors, !free);
  };
  const snapFor = (): Snap | null => {
    if (!selectedId || !doc || gizmo.mode !== "translate") return null;
    const mine = doc.components.find((c) => c.id === selectedId);
    const ports = loadPorts(mine?.snaps);
    if (!mine || !ports.length) return null; // not a conveyor (a composite instance moves as one)
    const others = doc.components
      .filter((c) => c.id !== selectedId && loadPorts(c.snaps).length && foreignFile(doc, c.id) === null)
      .map((c) => ({ id: c.id, ports: loadPorts(c.snaps) }));
    const published = { position: mine.position as [number, number, number], rotation_deg: mine.rotation_deg };
    const now = { position: [handle.position.x, handle.position.y, handle.position.z] as [number, number, number], rotation_deg: THREE.MathUtils.radToDeg(handle.rotation.y) };
    return findSnap(selectedId, ports, published, now, others);
  };
  const highlight = () => {
    if (outline) scene.remove(outline);
    outline = null;
    gizmo.detach();
    const drawn = selectedId ? viewsOf(selectedId) : [];
    const data = selectedId ? panel.componentData(selectedId) : null;
    if (!drawn.length) return;
    outline = editOverlay(drawn.length === 1
      ? new THREE.BoxHelper(drawn[0].object, new THREE.Color(cssColor("highlight")))
      : new THREE.Box3Helper(boundsOf(drawn.map((v) => v.object)), new THREE.Color(cssColor("highlight"))));
    // ISA-101 highlight at its exact color at every quality level; a line casts no shadow (PLAN 4.14)
    (outline.material as THREE.LineBasicMaterial).toneMapped = false;
    scene.add(outline);
    const position = data?.position as number[] | undefined;
    if (!position || drawn.some((v) => v.type === "pipe")) return; // a pipe is drawn from its path
    handle.position.set(position[0], position[1], position[2]);
    handle.rotation.set(0, THREE.MathUtils.degToRad(Number(data?.rotation_deg ?? 0)), 0);
    handle.updateMatrixWorld();
    gizmo.attach(handle);
  };
  const select = (id: string | null) => {
    selectedId = id;
    editorSelected = id; // a surrounding's label shows while it is selected (PLAN 5.11)
    panel.select(id);
    highlight();
    renderLabels();
  };
  /** The floor point (y 0, the plant's datum) at the centre of the uncovered view. */
  const viewCentre = (): THREE.Vector3 => {
    const ray = new THREE.Raycaster();
    ray.setFromCamera(new THREE.Vector2(-viewShiftPx / window.innerWidth, 0), camera);
    const hit = ray.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0, 1, 0), 0), new THREE.Vector3());
    return hit ?? controls.target.clone();
  };
  const placement = (): [number, number, number] => {
    const at = viewCentre();
    const round = (v: number) => Math.round(v / GRID_M) * GRID_M;
    return [Number(round(at.x).toFixed(3)), 0, Number(round(at.z).toFixed(3))];
  };
  /** Each file component's drawn footprint in the floor plane (a composite's parts as one). */
  const footprints = (): Record<string, Rect> => {
    const out: Record<string, Rect> = {};
    for (const v of views) {
      const g = doc?.components.find((c) => c.id === v.id);
      const id = (g?.composite as { id?: string } | undefined)?.id ?? v.id;
      const box = boundsOf([v.object]);
      if (!Number.isFinite(box.min.x)) continue;
      const r = out[id];
      out[id] = r
        ? { minX: Math.min(r.minX, box.min.x), minZ: Math.min(r.minZ, box.min.z), maxX: Math.max(r.maxX, box.max.x), maxZ: Math.max(r.maxZ, box.max.z) }
        : { minX: box.min.x, minZ: box.min.z, maxX: box.max.x, maxZ: box.max.z };
    }
    return out;
  };
  /** The part of the window the panel does not cover (fitCamera centres the view in it). */
  const visible = (): VisibleArea => ({ width: window.innerWidth, height: window.innerHeight, covered: viewShiftPx });
  /** PLAN 4.1j item 5: frame every drawn component in that part of the window. */
  const fitView = () => {
    const bounds = framedBounds(plantViews().map((v) => v.object));
    if (bounds.isEmpty()) return;
    const pose = fitPose(bounds, camera.fov, visible());
    camera.position.copy(pose.position);
    controls.target.copy(pose.target);
    controls.update();
  };
  const inView = (id: string) => viewsOf(id).every((v) => boxInView(boundsOf([v.object]), camera, visible()));
  // PLAN 5.5 (ruled 2026-11-20, rulings 2 and 10): a belt's laid-out devices ride with it,
  // found on its rails where it is drawn before it moves; every belt is asked, so a device
  // beside two belts rides only its own (review of 2026-11-20, second set, 1b)
  const followersOf = (id: string): Follower[] => {
    const comps = doc?.components ?? [];
    const moved = comps.find((c) => c.id === id);
    if (!moved || !railsOf(moved.snaps as never).length) return [];
    const belts = comps.filter((c) => railsOf(c.snaps as never).length).map((c) => ({ id: c.id, ports: railsOf(c.snaps as never) }));
    return followersOn({ id: moved.id, ports: railsOf(moved.snaps as never) },
      comps.map((c) => ({ ...c, ...(panel.componentData(c.id) ?? {}) })) as never, belts);
  };
  const panel = new EditorPanel({
    followersOf,
    fitView,
    inView,
    onScene: (next) => applyScene(next).then(highlight),
    onSelect: select,
    placement,
    setMode,
    drawn: (id) => viewsOf(id).length > 0,
    foreignFile: (id) => foreignFile(doc, id),
    editInfo: () => doc?.edit,
    settle: (id, position, rotationDeg) => {
      // PLAN 4.1e: the footprints (x, z) of what is drawn: the new component's, and every
      // other's, each with the id in the file it belongs to (a composite part's instance)
      const mine = viewsOf(id);
      if (!mine.length || !doc || mine.some((v) => v.type === "pipe")) return null; // a pipe runs from its ends
      const rectOf = (box: THREE.Box3): Rect => ({ minX: box.min.x, minZ: box.min.z, maxX: box.max.x, maxZ: box.max.z });
      const fileId = (viewId: string) => {
        const g = doc?.components.find((c) => c.id === viewId);
        return (g?.composite as { id?: string } | undefined)?.id ?? viewId;
      };
      const obstacles = views
        .filter((v) => !mine.includes(v))
        .map((v) => ({ id: fileId(v.id), rect: rectOf(boundsOf([v.object])) }))
        .filter((o) => Number.isFinite(o.rect.minX));
      const geometry = doc.components.find((c) => c.id === id);
      const conveyors = doc.components
        .filter((c) => c.id !== id && loadPorts(c.snaps).length)
        .map((c) => ({ id: c.id, ports: loadPorts(c.snaps) }));
      return placeNew(
        { id, position, rotation_deg: rotationDeg, rect: rectOf(boundsOf(mine.map((v) => v.object))), ports: loadPorts(geometry?.snaps) },
        obstacles,
        conveyors,
      );
    },
  });
  window.__openfactory.editor = panel.status;
  window.__openfactory.physics = "off: edit";
  gizmo.addEventListener("dragging-changed", (e) => {
    const dragging = Boolean((e as unknown as { value: boolean }).value);
    controls.enabled = !dragging;
    if (dragging) {
      handle.updateMatrixWorld();
      dragStart = {
        handle: handle.matrixWorld.clone(),
        objects: (selectedId ? viewsOf(selectedId) : []).map((v) => [v.object, v.object.matrix.clone()]),
      };
      return;
    }
    suppressClick = true; // the click that ends a drag does not change the selection
    if (!selectedId || !dragStart) return;
    // PLAN 5.5 (ruled 2026-11-20, ruling 2): a belt's laid-out devices ride with it, found on
    // its rails where it stood before the drag
    const followers = followersOf(selectedId);
    dragStart = null;
    marker.hide();
    panel.status.snapping = null;
    panel.status.mounting = null;
    const snapped = candidate;
    candidate = null;
    const dropped = railDrop;
    railDrop = null;
    if (dropped) {
      void panel.mountTo(selectedId, dropped);
      return;
    }
    if (snapped) {
      // the ends meet within 1 mm and face within 0.1 degrees: keep 0.1 mm and 0.0001 degrees
      const at = snapped.pose.position.map((v) => Number(v.toFixed(4))) as [number, number, number];
      const deg = Number(snapped.pose.rotation_deg.toFixed(4));
      panel.status.snap = { id: selectedId, mine: snapped.mine, theirs: snapped.theirs.id, port: snapped.theirs.port, connection: snapped.connection };
      panel.snapTo(selectedId, at, deg, snapped.connection, followers);
      return;
    }
    const p = handle.position;
    const position: [number, number, number] = [p.x, p.y, p.z].map((v) => Number(v.toFixed(3))) as [number, number, number];
    let deg = THREE.MathUtils.radToDeg(handle.rotation.y);
    deg = Number((((deg % 360) + 540) % 360 - 180).toFixed(1));
    const before = Number(panel.componentData(selectedId)?.rotation_deg ?? 0);
    panel.moveTo(selectedId, position, Math.abs(deg - before) > 1e-6 ? deg : null, followers);
  });
  gizmo.addEventListener("objectChange", () => {
    if (!dragStart) return;
    // move the drawn views with the handle until the preview redraws them
    handle.updateMatrixWorld();
    const delta = handle.matrixWorld.clone().multiply(dragStart.handle.clone().invert());
    for (const [object, start] of dragStart.objects) {
      object.matrix.copy(delta.clone().multiply(start));
      object.matrix.decompose(object.position, object.quaternion, object.scale);
    }
    if (outline instanceof THREE.BoxHelper) outline.update();
    else if (outline) outline.box.copy(boundsOf(dragStart.objects.map(([o]) => o)));
    if (dragStart.objects.some(([o]) => o.userData.surrounding)) {
      surroundings.sync(); // PLAN 5.11: the instances follow the dragged piece, and its shadow
      staticShadows.invalidate();
    }
    candidate = snapFor();
    panel.status.snapping = candidate ? `${candidate.mine} -> ${candidate.theirs.id}.${candidate.theirs.port}` : null;
    railDrop = candidate ? null : railFor();
    panel.status.mounting = railDrop ? `${railDrop.conveyor}.${railDrop.rail} at ${railDrop.along} m` : null;
    if (railDrop) {
      marker.show(railDrop.point, [handle.position.x, railDrop.point[1], handle.position.z]);
      return;
    }
    if (!candidate) {
      marker.hide();
      return;
    }
    const mine = doc!.components.find((c) => c.id === selectedId)!;
    const local = localPort(loadPorts(mine.snaps).find((p) => p.name === candidate!.mine)!, { position: mine.position as [number, number, number], rotation_deg: mine.rotation_deg });
    const now = worldPort(local, { position: [handle.position.x, handle.position.y, handle.position.z], rotation_deg: THREE.MathUtils.radToDeg(handle.rotation.y) });
    marker.show(candidate.theirs.position, now.position);
  });
  renderer.domElement.addEventListener("click", (e) => {
    if (suppressClick) {
      suppressClick = false;
      return;
    }
    const picked = pickComponent(e.clientX, e.clientY);
    // a part expanded from a composite (PLAN 2.16) selects its instance, which is what the file holds
    const geometry = picked ? doc?.components.find((c) => c.id === picked.id) : undefined;
    const instance = (geometry?.composite as { id?: string } | undefined)?.id;
    select(picked ? (instance ?? picked.id) : null);
  });
  window.addEventListener("keydown", (e) => {
    const typing = e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement || e.target instanceof HTMLSelectElement;
    if (!typing && e.key === "Delete") void panel.deleteSelected();
  });
  Object.assign(window, {
    /** Pan the view so Add drops at floor point (x, z) (tests, PLAN 4.1e). */
    __openfactoryEditorLook: (x: number, z: number) => {
      const at = viewCentre();
      const shift = new THREE.Vector3(x - at.x, 0, z - at.z);
      camera.position.add(shift);
      controls.target.add(shift);
      controls.update();
      return placement();
    },
    /** The components not wholly in the uncovered part of the window (tests, PLAN 4.1j). */
    __openfactoryEditorOutOfView: () => [...new Set(views.map((v) => v.id))].filter((id) => !inView(id)),
    /** Each component's drawn footprint (tests, PLAN 4.1e). */
    __openfactoryEditorFootprints: footprints,
    /** A component's values as the file with pending edits has them (tests, PLAN 4.1c). */
    __openfactoryEditorData: (id: string) => panel.componentData(id),
    /** Select a component as a click on it would (tests, PLAN 4.1c). */
    __openfactoryEditorSelect: (id: string | null) => select(id),
    /** Where the gizmo's handles are on screen, for tests that drag them (PLAN 4.1c): the
     * handle's origin, a point on the x arrow (move) and on the vertical-axis ring (turn). */
    __openfactoryGizmo: () => {
      if (!gizmo.object) return null;
      const origin = handle.getWorldPosition(new THREE.Vector3());
      const fov = camera.fov;
      const factor = origin.distanceTo(camera.position) * Math.min((1.9 * Math.tan((Math.PI * fov) / 360)) / camera.zoom, 7);
      const unit = (factor * gizmo.size) / 4;
      const along = (v: THREE.Vector3) => {
        const q = origin.clone().add(v.multiplyScalar(unit)).project(camera);
        return [((q.x + 1) / 2) * window.innerWidth, ((1 - q.y) / 2) * window.innerHeight];
      };
      return { origin: along(new THREE.Vector3()), xArrow: along(new THREE.Vector3(0.6, 0, 0)), zArrow: along(new THREE.Vector3(0, 0, 0.6)), ring: along(new THREE.Vector3(0, 0, 0.5)), unitPx: unit };
    },
  });
  panelWidth = panel.element.offsetWidth;
  fitCamera();
  await panel.start();
}

start().catch((err: unknown) => {
  window.__openfactory.error = String(err);
  hud.textContent = `OpenFactory: ${String(err)}`;
});

renderer.setAnimationLoop((now) => {
  const start = performance.now();
  (planControls ?? controls).update();
  if (flight && !flight.done) {
    const pose = flight.pose(flight.elapsed(now));
    camera.position.set(...pose.position);
    controls.target.set(...pose.target);
    camera.lookAt(controls.target);
  }
  updateScaleBar();
  parts.animate(); // eases meshes toward their latest pose between 20 Hz frames; never steps physics
  renderer.render(scene, active);
  labels.render(scene, active);
  stackLabelsNow(now);
  frameStats.frame(now, performance.now() - start);
  const status = window.__openfactory;
  status.frameMs = frameStats.meanMs;
  status.frameP95Ms = frameStats.p95Ms;
  status.renderMs = frameStats.renderMs;
  status.drawCalls = renderer.info.render.calls;
  staticShadows.endFrame(); // PLAN 5.11: the shadow pass's share of drawCalls this frame
  status.shadowCalls = staticShadows.lastCalls;
  status.shadowCaptures = staticShadows.captures;
  if (flight && !flight.done) {
    flight.record(now, renderer.info.render.calls, renderer.info.render.triangles, staticShadows.lastCalls);
    if (flight.done) status.flight = flight.summary();
  }
});
