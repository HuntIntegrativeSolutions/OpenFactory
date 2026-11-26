// The readout's "running" line (PLAN 4.15c, ruling 5 of 2026-11-26): every component whose status
// surface shows running green, by what its state says, so the readout and the picture agree. A
// machine runs while its state says `running` or `turning` (a turntable's deck, a screw) or it
// draws power (a heater); a supply or drain end is listed apart, as flowing, while liquid passes.

const ENDS = new Set(["supply", "drain"]);

function runs(state: Record<string, unknown> | undefined): boolean {
  if (!state) return false;
  return state.running === true || state.turning === true || Number(state.power_kw ?? 0) > 0;
}

/** "running: A, B   flowing: C", or "running: none". */
export function runningLine(views: { id: string; type: string }[], state: Record<string, Record<string, unknown> | undefined>): string {
  const running = views.filter((v) => !ENDS.has(v.type) && runs(state[v.id])).map((v) => v.id);
  const flowing = views.filter((v) => ENDS.has(v.type) && Number(state[v.id]?.flow_m3h ?? 0) > 1e-6).map((v) => v.id);
  return `running: ${running.join(", ") || "none"}` + (flowing.length ? `   flowing: ${flowing.join(", ")}` : "");
}
