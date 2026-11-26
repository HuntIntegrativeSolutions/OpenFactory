// PLAN 4.15c item d: nothing floats on the discrete scenes. The two sorters' layouts (as in
// scenes/sorting-by-height.yaml and scenes/sorting-by-color.yaml) built with their neighbours: every
// device's pieces reach the floor or another body. The shipped scenes themselves, with their
// default models, are checked in the viewer by tests/integration/test_nothing_floats.py.
import * as THREE from "three";
import { describe, expect, it } from "vitest";
import type { ComponentGeometry } from "./api";
import { buildComponent, floorFor } from "./components/index";
import { floatingPieces } from "./floating";

function c(id: string, type: string, position: [number, number, number], extra: Record<string, unknown> = {}): ComponentGeometry {
  return { id, type, description: id, position, rotation_deg: 0, ...extra };
}

const HEIGHT_SORTER: ComponentGeometry[] = [
  c("CONV_01", "belt_conveyor", [0, 0, 0], { length: 4, width: 0.5 }),
  c("PE_01", "photo_eye", [1.5, 0.3, 0], { beam_length: 0.6 }),
  c("CYL_01", "pusher", [2.5, 0.175, -0.3], { stroke: 0.6, plate_width: 0.3, plate_height: 0.25 }),
  c("EMT_01", "box_emitter", [0.2, 0.3, 0], { parts: [{ name: "tall", size: [0.3, 0.4, 0.3] }, { name: "short", size: [0.3, 0.2, 0.3] }] }),
  c("REM_01", "part_remover", [4.1, 0, 0], { size: [0.3, 1.0, 1.0] }),
  c("CONV_02", "belt_conveyor", [2.0, 0, 0.5], { length: 1.5, width: 0.5 }),
  c("REM_02", "part_remover", [3.65, 0, 0.5], { size: [0.3, 1.0, 0.5] }),
];

const COLOUR_SORTER: ComponentGeometry[] = [
  c("CONV_01", "belt_conveyor", [0, 0, 0], { length: 5, width: 0.5 }),
  c("CS_01", "color_sensor", [1.0, 0.6, 0], { axis: "-y", beam_length: 1, teach: "red" }),
  c("DIV_01", "diverter_arm", [2.6, 0, -0.25], { length: 0.78, height: 0.15 }),
  c("CONV_RED", "belt_conveyor", [2.6, 0, 0.5], { length: 2.4, width: 0.5 }),
  c("PE_RED", "photo_eye", [3.4, 0.1, 0.5], { beam_length: 0.5 }),
  c("EMT_01", "box_emitter", [0.3, 0.105, 0], { parts: [{ name: "red_box", size: [0.3, 0.2, 0.3], color: "red" }] }),
  c("REM_MAIN", "part_remover", [5.15, 0, 0], { size: [0.3, 1.0, 0.5] }),
  c("REM_RED", "part_remover", [5.15, 0, 0.5], { size: [0.3, 1.0, 0.5] }),
];

function build(components: ComponentGeometry[]) {
  const floorY = floorFor(components);
  const ctx = { floorY, scene: { components, connections: [] } };
  const views = components.map((g) => buildComponent(g, ctx));
  const scene = new THREE.Scene();
  for (const v of views) scene.add(v.object);
  scene.updateMatrixWorld(true);
  return { views, floorY };
}

describe("nothing floats (PLAN 4.15c)", () => {
  for (const [name, layout] of [["the height sorter", HEIGHT_SORTER], ["the colour sorter", COLOUR_SORTER]] as const) {
    it(`${name}: every device stands on the floor or on a body`, () => {
      const { views, floorY } = build([...layout]);
      expect(floatingPieces(views, floorY)).toEqual([]);
    });
  }

  it("finds a body with nothing under it", () => {
    const { views, floorY } = build([...HEIGHT_SORTER]);
    const lone = buildComponent(c("BOX", "scenery", [9, 1.5, 9], { size: [0.2, 0.2, 0.2] }), { floorY });
    lone.object.updateMatrixWorld(true);
    expect(floatingPieces([...views, lone], floorY)).toEqual([{ id: "BOX", at: [9, 1.5, 9] }]);
  });
});
