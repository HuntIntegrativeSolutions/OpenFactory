// PLAN 4.15c (ruling 5 of 2026-11-26): the readout names everything that runs, not only belts, so
// a pump, fan or motor shown green is never beside "running: none"; and the supply and drain ends
// liquid is passing, which are green too.
import { describe, expect, it } from "vitest";
import { runningLine } from "./running";

const views = [
  { id: "CONV_01", type: "belt_conveyor" },
  { id: "P_01", type: "pump" },
  { id: "FAN_01", type: "fan" },
  { id: "EH_01", type: "heater" },
  { id: "SC_01", type: "screw_conveyor" },
  { id: "SUP_01", type: "supply" },
  { id: "DR_01", type: "drain" },
  { id: "TT_01", type: "turntable" },
];

describe("the readout's running line", () => {
  it("names every machine running and every end with liquid passing", () => {
    const state = {
      CONV_01: { running: false }, P_01: { running: true, flow_m3h: 3 }, FAN_01: { running: true },
      EH_01: { power_kw: 12 }, SC_01: { running: true, turning: true }, SUP_01: { flow_m3h: 2 },
      DR_01: { flow_m3h: 0 }, TT_01: { running: false, turning: true },
    };
    expect(runningLine(views, state)).toBe("running: P_01, FAN_01, EH_01, SC_01, TT_01   flowing: SUP_01");
  });

  it("says none when nothing runs, and leaves flowing out when nothing flows", () => {
    expect(runningLine(views, {})).toBe("running: none");
    expect(runningLine(views, { CONV_01: { running: true } })).toBe("running: CONV_01");
  });
});
