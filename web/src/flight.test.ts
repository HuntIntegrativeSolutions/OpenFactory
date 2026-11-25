// PLAN 5.12a: the flight's path and its statistics.
import { describe, expect, it } from "vitest";
import { Flight, quantile } from "./flight";

describe("the flight (PLAN 5.12a)", () => {
  const keys = [
    { t: 0, position: [0, 10, 0] as [number, number, number], target: [0, 0, 0] as [number, number, number] },
    { t: 10, position: [10, 10, 0] as [number, number, number], target: [10, 0, 0] as [number, number, number] },
  ];

  it("eases between keys and holds the last pose after the end", () => {
    const f = new Flight(keys);
    expect(f.duration).toBe(10);
    expect(f.pose(0).position).toEqual([0, 10, 0]);
    expect(f.pose(5).position[0]).toBeCloseTo(5, 9); // the midpoint of a smoothstep
    expect(f.pose(2.5).position[0]).toBeLessThan(2.5); // eased in
    expect(f.pose(99).target).toEqual([10, 0, 0]);
  });

  it("times frames by their intervals and ends once its duration has passed", () => {
    const f = new Flight(keys);
    const frames = [0, 10, 20, 30, 80, 90, 100, 10_000];
    for (const t of frames) f.record(1000 + t, 5, 1000);
    expect(f.done).toBe(true);
    const s = f.summary();
    expect(s.frames).toBe(frames.length);
    expect(s.worst_ms).toBe(9900);
    expect(s.median_ms).toBe(10);
    expect(s.draw_calls).toEqual({ mean: 5, max: 5 });
    f.record(99_999, 9, 9); // after the end: not counted
    expect(f.summary().frames).toBe(frames.length);
  });

  it("takes the nearest-rank quantile", () => {
    const v = Array.from({ length: 100 }, (_, i) => i + 1);
    expect(quantile(v, 0.5)).toBe(50);
    expect(quantile(v, 0.95)).toBe(95);
    expect(quantile(v, 0.99)).toBe(99);
    expect(quantile([], 0.5)).toBe(0);
  });
});
