// A carton drawn by code (PLAN 4.15b, docs/look.md "Detail by kind of body"): a box in its
// cardboard tone (or a coloured part's own colour), a tape strip along the top that runs down over
// both ends, and a paper label on its +z face, with the part's code printed on it in seven-segment
// figures when its emitter gives one. Everything is one geometry with a colour per vertex, drawn
// with one material every carton shares, so the tape and the label add no draw call and no
// texture; the code is looked up once, when the carton first appears, and costs nothing per frame.
// Visual only: physics and the core keep the declared box.
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { NEUTRAL } from "./components/types";
import { SEGMENTS, segmentAt } from "./segments";

/** The tape on a carton of the main tone (docs/look.md); other tones take a darker shade of theirs. */
export const TAPE = NEUTRAL.productAlt;
/** Label paper, an off-white well apart from ISA-101 normal text and status grey. */
export const PAPER = 0xd9d2c1;
/** The code's ink. */
export const INK = 0x2e2e2e;
/** How far tape and label stand off the faces, so they never fight the box for depth. */
const LIFT = 0.0008;

function tinted(geometry: THREE.BufferGeometry, hex: number): THREE.BufferGeometry {
  const c = new THREE.Color(hex); // sRGB hex, stored linear as three's colour management wants
  const n = geometry.getAttribute("position").count;
  const data = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) data.set([c.r, c.g, c.b], i * 3);
  geometry.setAttribute("color", new THREE.BufferAttribute(data, 3));
  return geometry;
}

/** A flat quad `w` by `h` facing `normal` (+y, +z, +x or -x), centred at `at`. */
function quad(w: number, h: number, facing: "+y" | "+z" | "+x" | "-x", at: [number, number, number], hex: number): THREE.BufferGeometry {
  const g = new THREE.PlaneGeometry(w, h); // faces +z
  if (facing === "+y") g.rotateX(-Math.PI / 2);
  if (facing === "+x") g.rotateY(Math.PI / 2);
  if (facing === "-x") g.rotateY(-Math.PI / 2);
  g.translate(...at);
  return tinted(g, hex);
}

/** The tape's colour for a carton of `tone`. */
export function tapeFor(tone: number): number {
  if (tone === NEUTRAL.product) return TAPE;
  return new THREE.Color(tone).multiplyScalar(0.72).getHex();
}

/** A carton of `size` [x, y, z] in `tone`, with its tape, its label and, if given, its code. */
export function cartonGeometry(size: [number, number, number], tone: number, code?: string | null): THREE.BufferGeometry {
  const [sx, sy, sz] = size;
  const parts: THREE.BufferGeometry[] = [tinted(new THREE.BoxGeometry(sx, sy, sz), tone)];
  // tape: along the top over the flaps' seam, and 5 cm down each end
  const tape = tapeFor(tone);
  const tw = Math.min(0.05, sz * 0.2);
  const drop = Math.min(0.05, sy * 0.4);
  parts.push(quad(sx, tw, "+y", [0, sy / 2 + LIFT, 0], tape));
  parts.push(quad(tw, drop, "+x", [sx / 2 + LIFT, sy / 2 - drop / 2, 0], tape));
  parts.push(quad(tw, drop, "-x", [-sx / 2 - LIFT, sy / 2 - drop / 2, 0], tape));
  // the label on the +z face, toward the infeed end's lower corner
  const lw = Math.min(0.11, sx * 0.45);
  const lh = Math.min(0.07, sy * 0.45);
  const lx = -sx / 2 + lw / 2 + Math.min(0.03, sx * 0.08);
  const ly = -sy / 2 + lh / 2 + Math.min(0.03, sy * 0.1);
  parts.push(quad(lw, lh, "+z", [lx, ly, sz / 2 + LIFT], PAPER));
  const text = code == null ? "" : String(code).slice(0, 6);
  if (text) {
    const digits = [...text].filter((ch) => ch in SEGMENTS);
    const pitch = Math.min(lw * 0.8 / Math.max(1, digits.length), lh * 0.45);
    const w = pitch * 0.6;
    const h = Math.min(lh * 0.6, pitch * 1.4);
    const t = Math.max(0.0015, h * 0.12);
    digits.forEach((ch, i) => {
      const cx = lx + (i - (digits.length - 1) / 2) * pitch;
      for (const name of SEGMENTS[ch]) {
        const seg = segmentAt(name, w, h);
        parts.push(quad(seg.across ? w : t, seg.across ? t : h / 2, "+z", [cx + seg.x, ly + seg.y, sz / 2 + 2 * LIFT], INK));
      }
    });
  }
  const merged = mergeGeometries(parts, false);
  for (const g of parts) g.dispose();
  return merged;
}

let shared: THREE.MeshStandardMaterial | null = null;

/** The one material every carton shares: matt cardboard, its colours from the geometry. */
export function cartonMaterial(): THREE.MeshStandardMaterial {
  shared ??= new THREE.MeshStandardMaterial({ color: 0xffffff, vertexColors: true, roughness: 0.9 });
  return shared;
}
