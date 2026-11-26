// PLAN 4.15a: the light and dark views; where the choice is kept; colours kept clear of status.
import { describe, expect, it } from "vitest";
import { ISA101 } from "./isa101";
import { DEFAULT_SETTING, initialSetting, PALETTE, readSetting, rememberSetting, SETTING_KEY } from "./setting";

function rgb(hex: number): [number, number, number] {
  return [(hex >> 16) & 0xff, (hex >> 8) & 0xff, hex & 0xff];
}

/** Euclidean distance between two sRGB colours, in levels of 255. */
function distance(a: number, b: number): number {
  const [p, q] = [rgb(a), rgb(b)];
  return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]);
}

const STATUS = [ISA101.running, ISA101.stopped, ISA101.alarmHigh, ISA101.alarmMedium, ISA101.highlight];

describe("the setting (PLAN 4.15a)", () => {
  it("starts light, for a person and an automated browser alike; the URL wins over a stored choice", () => {
    expect(DEFAULT_SETTING).toBe("light");
    expect(initialSetting("", null)).toBe("light");
    expect(initialSetting("?setting=dark", "light")).toBe("dark");
    expect(initialSetting("", "dark")).toBe("dark");
    expect(initialSetting("?setting=dim", "nonsense")).toBe("light");
  });

  it("remembers a choice and survives storage that throws", () => {
    const kept = new Map<string, string>();
    const storage = { getItem: (k: string) => kept.get(k) ?? null, setItem: (k: string, v: string) => void kept.set(k, v) };
    rememberSetting(storage, "dark");
    expect(kept.get(SETTING_KEY)).toBe("dark");
    expect(readSetting(storage)).toBe("dark");
    const broken = { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("blocked"); } };
    expect(readSetting(broken)).toBeNull();
    expect(() => rememberSetting(broken, "light")).not.toThrow();
  });

  it("keeps the light floor, sky, horizon and lanes well clear of every status colour", () => {
    const light = PALETTE.light;
    for (const colour of [light.sky, light.horizon, light.lane]) {
      for (const status of STATUS) expect(distance(colour, status), `#${colour.toString(16)} vs #${status.toString(16)}`).toBeGreaterThan(40);
    }
    // the concrete's own colour is darker than it renders (it is lit; the rendered floor is held
    // clear of status grey by tests/integration/test_status_colors.py); still clear of every status
    for (const status of STATUS) expect(distance(light.floor, status)).toBeGreaterThan(25);
    // the lane paint is pale: far less saturated than the alarm yellow
    const [r, g, b] = rgb(light.lane);
    expect(b).toBeGreaterThan(rgb(ISA101.alarmMedium)[2] + 100);
    expect(Math.max(r, g, b) - Math.min(r, g, b)).toBeLessThan(90);
    // the horizon is a little darker than the sky above it
    expect(rgb(light.horizon).every((c, i) => c < rgb(light.sky)[i])).toBe(true);
  });

  it("keeps the dark view as it was before 4.15a", () => {
    expect(PALETTE.dark.sky).toBe(ISA101.background);
    expect(PALETTE.dark.floor).toBe(0x18222d);
  });
});
