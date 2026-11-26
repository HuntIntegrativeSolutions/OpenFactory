// The flight (PLAN 5.12a): a fixed camera path flown on the viewer's own frame clock, and the
// frame statistics it gathers. tools/flight.py builds the path from the scene and hands it over
// once (window.__openfactoryFlight.start); the viewer moves the camera every frame by elapsed
// time, so a slow frame skips ahead rather than slowing the path, and every run of a path covers
// the same ground. DOM-free so web/src/flight.test.ts runs under node.

/** A point of the path: at `t` seconds from the start, the camera at `position` looking at `target`. */
export interface FlightKey {
  t: number;
  position: [number, number, number];
  target: [number, number, number];
}

export interface FlightSummary {
  frames: number;
  seconds: number;
  median_ms: number;
  p95_ms: number;
  p99_ms: number;
  worst_ms: number;
  draw_calls: { mean: number; max: number };
  /** The shadow pass's share of draw_calls (PLAN 5.11; 0 below quality high). */
  shadow_calls: { mean: number; max: number };
  triangles: { mean: number; max: number };
}

/** The `q` quantile (0 to 1) of ascending `sorted`, the nearest rank: the value at or below which
 * that share of the samples falls. */
export function quantile(sorted: number[], q: number): number {
  if (!sorted.length) return 0;
  return sorted[Math.min(sorted.length - 1, Math.max(0, Math.ceil(q * sorted.length) - 1))];
}

/** Ease in and out between keys, so the camera does not jerk at each one. */
function smooth(x: number): number {
  return x * x * (3 - 2 * x);
}

function lerp(a: [number, number, number], b: [number, number, number], f: number): [number, number, number] {
  return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f];
}

export class Flight {
  readonly keys: FlightKey[];
  readonly duration: number;
  private startMs: number | null = null;
  private lastMs: number | null = null;
  private readonly intervals: number[] = [];
  private readonly calls: number[] = [];
  private readonly shadowCalls: number[] = [];
  private readonly triangles: number[] = [];
  done = false;

  /** `keys` in ascending `t`, the first at 0; the flight lasts until the last. */
  constructor(keys: FlightKey[]) {
    if (keys.length < 2) throw new Error("a flight needs at least two keys");
    this.keys = [...keys].sort((a, b) => a.t - b.t);
    this.duration = this.keys[this.keys.length - 1].t;
  }

  /** The camera's pose `seconds` into the flight, held at the last key after it. */
  pose(seconds: number): { position: [number, number, number]; target: [number, number, number] } {
    const keys = this.keys;
    if (seconds <= keys[0].t) return { position: keys[0].position, target: keys[0].target };
    for (let i = 1; i < keys.length; i++) {
      if (seconds <= keys[i].t) {
        const a = keys[i - 1];
        const b = keys[i];
        const f = smooth((seconds - a.t) / Math.max(b.t - a.t, 1e-9));
        return { position: lerp(a.position, b.position, f), target: lerp(a.target, b.target, f) };
      }
    }
    const last = keys[keys.length - 1];
    return { position: last.position, target: last.target };
  }

  /** Seconds into the flight at frame time `now` (ms); the first call starts its clock. */
  elapsed(now: number): number {
    if (this.startMs === null) this.startMs = now;
    return (now - this.startMs) / 1000;
  }

  /** Record a rendered frame at `now` (ms) with its draw calls and triangles; ends the flight
   * once it has run its duration. */
  record(now: number, drawCalls: number, triangles: number, shadowCalls = 0): void {
    if (this.done) return;
    if (this.lastMs !== null) this.intervals.push(now - this.lastMs);
    this.lastMs = now;
    this.calls.push(drawCalls);
    this.shadowCalls.push(shadowCalls);
    this.triangles.push(triangles);
    if (this.elapsed(now) >= this.duration) this.done = true;
  }

  summary(): FlightSummary {
    const d = [...this.intervals].sort((a, b) => a - b);
    const mean = (v: number[]) => (v.length ? v.reduce((a, b) => a + b, 0) / v.length : 0);
    return {
      frames: this.calls.length,
      seconds: this.startMs !== null && this.lastMs !== null ? (this.lastMs - this.startMs) / 1000 : 0,
      median_ms: quantile(d, 0.5),
      p95_ms: quantile(d, 0.95),
      p99_ms: quantile(d, 0.99),
      worst_ms: d.length ? d[d.length - 1] : 0,
      draw_calls: { mean: mean(this.calls), max: Math.max(0, ...this.calls) },
      shadow_calls: { mean: mean(this.shadowCalls), max: Math.max(0, ...this.shadowCalls) },
      triangles: { mean: mean(this.triangles), max: Math.max(0, ...this.triangles) },
    };
  }
}
