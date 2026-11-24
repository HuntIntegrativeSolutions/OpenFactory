"""Exercise checks (PLAN 2.11): grade a run against a scene's ``checks:`` block.

Behavior spec
-------------
:func:`evaluate` reads the end state of a run (the world's removal log, the parts still in the
scene, and the lost count) and returns one :class:`CheckResult` per check the scene declares:

- ``parts_reached: {REMOVER: name | [names]}``, one result per remover and name: at least one part
  of that name reached that remover, and none reached another. A stopped line therefore fails
  (nothing reached anything), as does a sorter that sends a part the wrong way.
- ``none_lost: true``: no part fell out of the scene.
- ``max_cycle_s: S``: every removed part took at most S seconds from its spawn tick to the tick a
  remover took it, and no part still in the scene at the end is older than S. A jammed line, where
  nothing is removed, fails on the parts piling up behind the jam.

Process checks (PLAN 3.3, ADR-0005 decision 10), from the run's
:class:`~openfactory.core.process_watch.ProcessWatch`:

- ``level_within: {TANK: {band: [lo, hi], after_s: T}}``: from T to the end the level stays in the
  band, and the run reached T (a run that ends first fails, as does a tank that never filled).
- ``never_overflow: [TANK, ...]``: the tank never overflowed.
- ``never_dry: [PUMP, ...]``: the pump never ran while its suction tank was dry.
- ``max_starts: {PUMP: N}``: the pump started at most N times, and at least once (a pump that
  never ran fails: the easy pass is closed, as for ``parts_reached``).
- ``max_reversals: {VALVE_OR_PUMP: N}``: its command (a control valve's position, an on/off
  valve's open command or a pump's speed setpoint while it runs, each as 0 to 100 %) turned back
  at most N times, counting only turns back by more than 10 % of the span
  (:data:`~openfactory.core.process_watch.REVERSAL_DEADBAND_PCT`), and it moved at least once.
- ``fractions_within: {TANK: {fractions: {INGREDIENT: [lo, hi]}, after_s: T}}``: from T to the
  end, each ingredient's share of the tank's volume (%) stays in its band, the tank is never
  empty, and the run reached T. An ingredient no inflow brought is 0 %.
- ``temperature_within: {TANK: {band: [lo, hi], after_s: T}}``: from T to the end the tank's
  temperature (°C) stays in the band, the tank is never empty, and the run reached T. An empty
  tank fails both: it holds no batch to grade.

- ``value_within: {TRANSMITTER: {band: [lo, hi], after_s: T}}`` (PLAN 5.8b): from T to the end
  the value the transmitter measures (after its ``lag_s``, before its noise and any injected
  fault, so a failed instrument fails the program that trusted it, not the plant) stays in the
  band, in the transmitter's units, and the run reached T. It grades a process value where it is
  measured: an exchanger's outlet, a duct's air.

- ``moisture_within: {BIN_OR_DISCHARGE: {band: [lo, hi], after_s: T, window_s: W}}`` (PLAN 5.8c,
  ADR-0007 decision 14): from T to the end, in each whole window of W seconds (default 10), the
  mass-weighted moisture (% wet basis) of the product arriving is within the band. A window with
  no product arriving fails (a stopped line is not a dry product), and so does a run that ends
  before T and one window.
- ``never_saturated: true`` (PLAN 5.8b, ADR-0007 decisions 4 and 14): no air stream (any link
  of the air network, at what it delivers) was ever above 100 %RH. Air keeps its water, with no
  condensation, so a stream cooled below its dew point stays above saturation and fails this.

Bulk checks (PLAN 5.7a, ADR-0006), from the same watch:

- ``never_empty: [BIN, ...]``: the bin never held nothing, from start to end.
- ``never_full: [BIN, ...]``: the bin never filled to its capacity.
- ``batch_within: {BIN: {target_kg: M, tolerance_kg: T}}``: a batch starts when a link starts
  taking from the bin (after a tick when none took) and either it is the bin's first batch, or
  material has come into the bin on a tick when no link took from it, since one last did. Its
  mass then (before that tick's flows) is the batch. Every batch is within T of M; a run with no
  batch fails. So a discharge shut or blocked for a moment and then finished is one batch,
  graded at the mass it started with, and a bin refilled between two discharges makes two
  (review of 2026-11-22: before, each restart counted a second, light batch). Material that
  comes in while a link is taking (a surge hopper fed as it empties) does not start a batch:
  the rule asks for a fill between discharges, not merely a fill since the batch began.

``duration_s`` is not a check; it is how long ``openfactory test`` runs.

Live (PLAN 4.1i, 2026-11-13): each result also says whether a failure is ``settled``, that is,
running longer cannot undo it (a part reached the wrong remover, a part was lost, a part took or has
already taken longer than ``max_cycle_s``, a level or a transmitter's value left its band after
``after_s``, a tank overflowed, a pump ran dry or started too often, a command reversed too often, a
batch tank emptied or left its band). :func:`live` turns that into what the viewer's checks panel
shows while a scene runs: ``failed`` as soon as a failure is settled, ``pending`` otherwise, and at
``duration_s`` (when ``openfactory test`` would grade the run) the graded result, ``passed`` or
``failed``, which then stays.

Where a failure starts (PLAN 5.14g): a failed result carries ``at_tick`` and ``subject`` when
the run's logs give them: for ``parts_reached`` the first part of that name a remover other than
the named one took, and its tick; for ``none_lost`` the first part lost; for ``max_cycle_s`` the
first part over the limit and the tick it went over; for a process check the component it names
(no tick). The live panel's failed rows carry them too; ``format_results`` does not print them,
so ``openfactory test``'s output and the run references are unchanged.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from typing import Any

from openfactory.core.schema import Checks


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    detail: str
    #: A failure that running longer cannot undo (see the module docstring).
    settled: bool = False
    #: The tick of the first failure, when the run's own logs give one (PLAN 5.14g).
    at_tick: int | None = None
    #: The part (a part check) or component (a process check) the first failure is about.
    subject: str | None = None


def tick_s(loaded: Any) -> float:
    """Seconds per tick of a run (the scheduler's fixed dt), from its elapsed time."""
    return loaded.time / loaded.tick if loaded.tick else 0.0


def evaluate(checks: Checks, loaded: Any) -> list[CheckResult]:
    world, dt = loaded.world, tick_s(loaded)
    results: list[CheckResult] = []
    by_name: dict[str, Counter[str]] = defaultdict(Counter)  # part name -> remover -> count
    for r in world.removals:
        by_name[r.name][r.by] += 1
    for remover, names in checks.reached().items():
        for name in names:
            got = by_name.get(name, Counter())
            here, elsewhere = got[remover], {k: v for k, v in got.items() if k != remover}
            passed = here > 0 and not elsewhere
            if passed:
                detail = f"{here} reached {remover}, none anywhere else"
            elif here == 0 and not elsewhere:
                detail = f"no {name} part reached any remover"
            else:
                wrong = ", ".join(f"{v} to {k}" for k, v in sorted(elsewhere.items()))
                detail = f"{here} reached {remover}, but {wrong}"
            wrong = [r for r in world.removals if r.name == name and r.by != remover]
            first = wrong[0] if wrong else None  # removals are in tick order
            results.append(
                CheckResult(
                    f"parts_reached {remover}: {name}", passed, detail, bool(elsewhere),
                    first.tick if first else None, first.part_id if first else None,
                )
            )  # fmt: skip
    if checks.none_lost:
        lost = dict(world.lost)
        detail = f"lost {lost}" if lost else "no part lost"
        gone = world.losses[0] if world.losses else None
        results.append(
            CheckResult(
                "none_lost", not lost, detail, bool(lost),
                gone.tick if gone else None, gone.part_id if gone else None,
            )
        )  # fmt: skip
    if checks.max_cycle_s is not None:
        limit = checks.max_cycle_s
        dwell = [(r.tick - r.spawn_tick) * dt for r in world.removals]
        age = [(world.tick - p.spawn_tick) * dt for p in world.parts.values()]
        worst_dwell, oldest = max(dwell, default=0.0), max(age, default=0.0)
        passed = worst_dwell <= limit + 1e-9 and oldest <= limit + 1e-9
        detail = (
            f"longest spawn-to-remover {worst_dwell:.2f} s over {len(dwell)} parts; oldest part "
            f"still in the scene {oldest:.2f} s; limit {limit:g} s"
        )
        # a part over the limit, removed or not, can only fail: it only gets older
        at = subject = None
        if not passed:  # the first part over the limit, and the tick it went over
            over = [
                (r.spawn_tick + limit / dt, r.part_id)
                for r in world.removals
                if (r.tick - r.spawn_tick) * dt > limit + 1e-9
            ]
            over += [(p.spawn_tick + limit / dt, p.id) for p in world.parts.values()
                     if (world.tick - p.spawn_tick) * dt > limit + 1e-9]  # fmt: skip
            if over:
                when, subject = min(over)
                at = math.ceil(when - 1e-9)
        results.append(
            CheckResult(f"max_cycle_s {limit:g}", passed, detail, not passed, at, subject)
        )
    results += _process(checks, loaded)
    return results


def _process(checks: Checks, loaded: Any) -> list[CheckResult]:
    watch = getattr(loaded, "watch", None)
    if not checks.watches_process():
        return []
    assert watch is not None, "a scene with process checks builds a ProcessWatch"
    out: list[CheckResult] = []
    for tid, spec in checks.level_within.items():
        lo, hi = spec.band
        band = watch.bands[tid]
        name = f"level_within {tid}: {lo:g} to {hi:g} m after {spec.after_s:g} s"
        if not band.reached:
            out.append(CheckResult(name, False, f"the run ended before {spec.after_s:g} s"))
            continue
        passed = lo - 1e-9 <= band.lo and band.hi <= hi + 1e-9
        out.append(CheckResult(name, passed, f"level {band.lo:.3f} to {band.hi:.3f} m", not passed))
    for tid in checks.never_overflow:
        spilled = loaded.component(tid).node.overflow
        detail = f"overflowed {spilled * 1000:.1f} L" if spilled else "never overflowed"
        out.append(CheckResult(f"never_overflow {tid}", spilled == 0, detail, spilled != 0))
    for pid in checks.never_dry:
        ticks = watch.dry_ticks[pid]
        detail = f"ran dry {ticks * tick_s(loaded):.2f} s" if ticks else "never ran dry"
        out.append(CheckResult(f"never_dry {pid}", ticks == 0, detail, ticks != 0))
    for pid, limit in checks.max_starts.items():
        starts = watch.starts[pid]
        detail = (
            f"{starts} start{'s' if starts != 1 else ''}; limit {limit}"
            if starts
            else ("never started")
        )
        out.append(
            CheckResult(f"max_starts {pid}: {limit}", 1 <= starts <= limit, detail, starts > limit)
        )
    for cid, limit in checks.max_reversals.items():
        rev = watch.reversals[cid]
        detail = (
            f"{rev.count} reversal{'s' if rev.count != 1 else ''}; limit {limit}"
            if rev.moved
            else "the command never moved"
        )
        passed = rev.moved and rev.count <= limit
        out.append(CheckResult(f"max_reversals {cid}: {limit}", passed, detail, rev.count > limit))
    for tid, fspec in checks.fractions_within.items():
        recipe = watch.fractions[tid]
        wanted = ", ".join(f"{n} {lo:g} to {hi:g} %" for n, (lo, hi) in fspec.fractions.items())
        name = f"fractions_within {tid}: {wanted} after {fspec.after_s:g} s"
        out.append(_recipe(name, recipe, fspec.fractions, "%"))
    for tid, tspec in checks.temperature_within.items():
        name = f"temperature_within {tid}: {tspec.band[0]:g} to {tspec.band[1]:g} °C after "
        name += f"{tspec.after_s:g} s"
        out.append(_recipe(name, watch.temperatures[tid], {"temperature": tspec.band}, "°C"))
    for tid, vspec in checks.value_within.items():
        lo, hi = vspec.band
        after_s, seen, transmitter = watch.values[tid]
        unit = transmitter.config.units_text
        name = f"value_within {tid}: {lo:g} to {hi:g} {unit} after {after_s:g} s"
        if not seen.reached:
            out.append(CheckResult(name, False, f"the run ended before {after_s:g} s"))
            continue
        passed = lo - 1e-9 <= seen.lo and seen.hi <= hi + 1e-9
        detail = f"{seen.lo:.2f} to {seen.hi:.2f} {unit}"
        out.append(CheckResult(name, passed, detail, not passed))
    if checks.never_saturated:
        air = getattr(loaded, "airnet", None)
        ticks = air.air.saturated_ticks if air is not None else 0
        detail = (
            f"above 100 %RH in {ticks} solve{'s' if ticks != 1 else ''}, first at "
            f"{air.air.first_saturated}"  # type: ignore[union-attr]
            if ticks
            else "no air stream above 100 %RH"
        )
        out.append(CheckResult("never_saturated", ticks == 0, detail, ticks != 0))
    for bid in checks.never_empty:
        at = watch.empty_at[bid]
        detail = (
            f"empty at {at:.2f} s"
            if at is not None
            else f"never empty; least {watch.least[bid]:.1f} kg"
        )
        out.append(CheckResult(f"never_empty {bid}", at is None, detail, at is not None))
    for bid in checks.never_full:
        at = watch.full_at[bid]
        detail = (
            f"full at {at:.2f} s"
            if at is not None
            else f"never full; most {watch.most[bid]:.1f} kg"
        )
        out.append(CheckResult(f"never_full {bid}", at is None, detail, at is not None))
    for bid, bspec in checks.batch_within.items():
        lo, hi = bspec.target_kg - bspec.tolerance_kg, bspec.target_kg + bspec.tolerance_kg
        made = watch.batches[bid]
        bad = [m for m in made if not lo - 1e-9 <= m <= hi + 1e-9]
        name = f"batch_within {bid}: {bspec.target_kg:g} ± {bspec.tolerance_kg:g} kg"
        if not made:
            out.append(CheckResult(name, False, "no batch: nothing ever left it"))
            continue
        detail = (f"{len(made)} batch{'es' if len(made) != 1 else ''}, {min(made):.2f} to "
                  f"{max(made):.2f} kg")  # fmt: skip
        out.append(CheckResult(name, not bad, detail, bool(bad)))

    for cid, mspec in checks.moisture_within.items():  # PLAN 5.8c
        lo, hi = mspec.band
        name = f"moisture_within {cid}: {lo:g} to {hi:g} % after {mspec.after_s:g} s"
        whole = int((watch.reached - mspec.after_s + 1e-9) // mspec.window_s)
        windows = watch.arrivals[cid][: max(whole, 0)]
        if whole < 1:
            out.append(CheckResult(name, False, f"the run ended before {mspec.after_s:g} s and "
                                   f"one {mspec.window_s:g} s window"))  # fmt: skip
            continue
        empty = [i for i, (d, _) in enumerate(windows) if d <= 0.0]
        if empty:
            at = mspec.after_s + empty[0] * mspec.window_s
            out.append(CheckResult(name, False, f"no product arrived in the window from {at:g} s",
                                   True))  # fmt: skip
            continue
        values = [100.0 * w / (d + w) for d, w in windows]
        bad = [v for v in values if not lo - 1e-9 <= v <= hi + 1e-9]
        detail = (f"{len(values)} window{'s' if len(values) != 1 else ''} of "
                  f"{mspec.window_s:g} s, {min(values):.2f} to {max(values):.2f} %")  # fmt: skip
        out.append(CheckResult(name, not bad, detail, bool(bad)))

    # PLAN 5.14g: a failed process check's subject is the tank, pump or valve it names
    def subject(r: CheckResult) -> str | None:
        words = r.name.split()
        if len(words) > 1:
            return words[1].rstrip(":")
        air = getattr(loaded, "airnet", None)  # never_saturated: the first stream saturated
        return air.air.first_saturated if air is not None else None

    return [r if r.passed else replace(r, subject=subject(r)) for r in out]


def _recipe(
    name: str, recipe: Any, bands: dict[str, tuple[float, float]], unit: str
) -> CheckResult:
    if not recipe.reached:
        return CheckResult(name, False, f"the run ended before {recipe.after_s:g} s")
    if recipe.empty_at is not None:
        return CheckResult(name, False, f"the tank was empty at {recipe.empty_at:.2f} s", True)
    parts, passed = [], True
    for key, (lo, hi) in bands.items():
        seen = recipe.bands[key]
        passed &= lo - 1e-9 <= seen.lo and seen.hi <= hi + 1e-9
        label = "" if key == "temperature" else f"{key} "
        parts.append(f"{label}{seen.lo:.2f} to {seen.hi:.2f} {unit}")
    return CheckResult(name, passed, "; ".join(parts), not passed)


def live(checks: Checks, loaded: Any, graded: list[CheckResult] | None) -> list[dict[str, Any]]:
    """Each check's state for the viewer's live panel: the graded results once the run reached
    ``duration_s`` (``graded``), else ``failed`` for a settled failure and ``pending`` for the
    rest, each with ``evaluate``'s detail as of now."""

    def first(r: CheckResult) -> dict[str, Any]:  # PLAN 5.14g: where a failure starts
        return {k: v for k, v in (("at_tick", r.at_tick), ("subject", r.subject)) if v is not None}

    if graded is not None:
        return [
            {"name": r.name, "state": "passed" if r.passed else "failed", "detail": r.detail}
            | (first(r) if not r.passed else {})
            for r in graded
        ]
    out = []
    for r in evaluate(checks, loaded):
        failed = r.settled and not r.passed
        row = {"name": r.name, "state": "failed" if failed else "pending", "detail": r.detail}
        out.append(row | (first(r) if failed else {}))
    return out


def format_results(results: list[CheckResult]) -> str:
    lines = [f"  {'PASS' if r.passed else 'FAIL'}  {r.name}: {r.detail}" for r in results]
    passed = sum(r.passed for r in results)
    verdict = "PASS" if passed == len(results) else "FAIL"
    return "\n".join(["checks:", *lines, f"{verdict}: {passed} of {len(results)} checks passed"])
