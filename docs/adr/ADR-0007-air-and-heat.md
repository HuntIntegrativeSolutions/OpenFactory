# ADR-0007: Air and heat: an air network beside the liquid one, energy solved across both

**Status:** Accepted, 2026-11-22 (third set of rulings). Proposed earlier the same day. The
thirteen questions at the end are answered as recommended, the burner's sentence as written;
three amendments were written in before acceptance (decision 1, "No flow, and the start";
decision 10, "The zone's update"; decision 18, "Ambient") and a warning on a burner's rise
(decision 9). Built in the order of question 11: 5.8a, 5.8b, 5.8c. Two amendments of
2026-11-24 record where 5.8c was built differently (decision 10, "The product in the zone";
decision 13, "The dryer's water").
**Deciders:** HIS Controls (owner), Claude Opus 5.5 (proposal)
**Applies to:** PLAN 5.8 (air and heat): fans and blowers, dampers, ducts, burners, heat
exchangers and dryers, and temperature carried through the liquid flow network.

OpenFactory is a training and demo tool. **It is not a safety-rated simulation.** It models no
combustion safety and no burner management function: no purge, no ignition sequence, no flame
safeguard, no safety shut-off valve, no proving of any interlock. A simulated burner is a heat
source that a PLC program turns on and off and sets a firing rate for, so a trainee can see a
temperature loop respond. Real burner management systems are designed to codes such as NFPA 85,
*Boiler and Combustion Systems Hazards Code*, and NFPA 86, *Standard for Ovens and Furnaces*
(National Fire Protection Association; titles as nfpa.org lists them, read 2026-11-22), by
qualified people, with listed equipment; nothing here stands in for any of that. **Every scene
with a burner says so** (decision 9).

## Context

PLAN 5.8 asks for "temperature added to the flow network. Then fan or blower, damper, heat
exchanger, dryer, burner". PLAN does not list ducts; the owner's brief for this ADR does
(2026-11-22), and fans and dampers need them to meet a system curve. A scene in 5.8 must be able
to show:

- **Fans and blowers** moving air through ducts, with a run command, a speed, running feedback and
  an airflow switch, and the flow falling as a damper closes or a filter loads.
- **Dampers** throttling or shutting a duct on a position command, with position feedback and limit
  switches.
- **Ducts** that join them, with their pressure drop, so a fan meets a system curve.
- **Burners** heating an air stream on a fire command and a firing rate, for a temperature loop.
- **Heat exchangers** passing heat between two streams without mixing them: liquid to liquid (a
  plate exchanger on a hot-water loop) and liquid to air (a coil in a duct).
- **Dryers** taking wet bulk product from the solids network and hot air from the air network,
  and giving back drier product and moist, cooler air, so a trainee can close a loop on exhaust
  temperature or product moisture.

What exists today (ADR-0005, ADR-0006): the liquid network solves heads and flows each tick;
each tank is well mixed and holds one temperature, junctions mix inflows by flow weight, and a
`heater` adds heat to a tank, but a stream's temperature does not change along a link. The solids
network moves dry mass only, with no temperature and no moisture (ADR-0006 decision 9 left
temperature to 5.8). There is no air.

## Decision

1. **Temperature through the links (the liquid network first).** A link may change the
   temperature of what passes through it: a heat exchanger's side does, a plain pipe, valve or
   pump does not. After each tick's hydraulic solves, **one linear energy solve** finds every
   junction's temperature and every link's outlet temperature, in both fluid networks together,
   from the solved flows and the temperatures of the nodes that hold state (tanks, bins, a
   dryer's air zone, supplies and inlets), which are known from the end of the last tick. Every
   relation in it is linear in the temperatures once the flows are fixed (flow-weighted mixing at
   a junction; a heat exchanger's outlets as below), so it is solved exactly by the same dense
   Gaussian elimination the hydraulic solve uses, including a recirculation loop with no tank in
   it, which a pass in flow order could not close. The nodes that hold state then advance by
   forward Euler with the solved inflow temperatures, as tanks do now. Properties of the liquid
   stay water's, constant (ADR-0005 decision 8).

   **No flow, and the start (amendment, ruled 2026-11-22, third set, ruling 2b).** A junction
   that no flow enters in a solve, and a link with no flow (its flow exactly 0, as an idle, shut
   or cut-off link's is), keeps the temperature it last had; it is not an unknown of the solve,
   so it cannot make the solve singular. One more case has no unique answer: a loop of junctions
   and links that flow enters only from itself (a recirculation with no tank, supply or other
   node that holds state feeding it, and no heat exchanger passing heat into it in that solve).
   Any one temperature all round such a loop satisfies its mixing equations. The solve finds the
   strongly connected parts of the network's dependency graph and takes them in flow order; a
   part fed by nothing outside itself keeps the temperatures it last had. Links and junctions
   hold no liquid, so neither rule moves any energy, and every other part has exactly one
   solution and is solved, so the elimination never meets a singular matrix:
   - a part that is not a loop by substitution in flow order: each junction is the
     flow-weighted mean of what enters it, summed in scene order exactly as the mixing before
     this ADR summed it, so a scene with no heat exchanger records the same bytes;
   - a loop by the dense elimination.
   Every junction starts at the scene's `ambient_c` (decision 18), so a scene that starts with
   no flow starts at ambient.

2. **An air network, solved like the liquid one.** A second instance of ADR-0005's solver (the
   Global Gradient Algorithm, warm-started, with the same tolerances, caps and status checks),
   with air in place of water:
   - The unknowns are **link mass flows** (kg/s) and **junction pressures** (Pa, gauge).
   - Each link's **density** comes from its upstream temperature and humidity at the start of the
     tick, as an ideal gas at standard atmospheric pressure, and is fixed for that tick's solve.
     Fan and duct pressures are a few kPa, a few per cent of the atmosphere, so density does not
     follow them; it follows temperature, which matters: air at 200 °C is about 0.6 times as
     dense as at 20 °C, and a fan moves volume, not mass.
   - **Nodes of known pressure** are `air_inlet` and `air_outlet`, open to the atmosphere at 0 Pa
     gauge. An inlet gives air at its own temperature and humidity (outside air).
   - **Quasi-static:** no volume holds air from one tick to the next; air mass balances at every
     junction every tick. There is no elevation and no stack effect.
   A fan is the pump of ADR-0005 decision 1 in pressure: `Δp = ω²·A − B·ω^(2−n)·Qⁿ`, with `Q` the
   volume flow at its inlet density, so its affinity laws hold by speed; it never runs backwards.
   A duct, a damper and a dryer's or heat exchanger's air side are resistances,
   `Δp = r·ṁ·|ṁ|/ρ`, with `r` from the item's geometry or its design point.

3. **What is conserved, and tested every tick:**
   - **Liquid volume** (ADR-0005), unchanged.
   - **Air mass:** continuity at every junction; what enters at the inlets leaves at the outlets.
   - **Dry solids mass** (ADR-0006), unchanged.
   - **Water mass:** the water in the product (bins and carrier slots) plus the water in the air
     streams changes only by what supplies and inlets bring and discharges and outlets take.
     What a dryer drives off the product enters its air.
   - **Energy** (enthalpy above 0 °C, in every tank, bin, carrier slot and dryer zone): changes by
     heat added (heaters, burners) less declared losses to ambient, plus the enthalpy that enters
     at supplies and inlets, less what leaves at drains, discharges and outlets.
   Each is a headless invariant, checked on every shipped scene every tick, to float rounding, as
   ADR-0005 and ADR-0006 hold volume and mass.

4. **Air properties.** Dry air is an ideal gas with a constant specific heat, both from Lemmon,
   Jacobsen, Penoncello and Friend, "Thermodynamic Properties of Air and Mixtures of Nitrogen,
   Argon, and Oxygen From 60 to 2000 K at Pressures to 2000 MPa", *Journal of Physical and
   Chemical Reference Data* 29 (3), 2000, pp. 331 to 385, doi:10.1063/1.1285884 (the values fixed
   when built, at 20 °C). Moisture is a **humidity ratio** (kg water per kg dry air), mixed by mass
   flow as ingredients are mixed today. Moist air's enthalpy uses a constant vapour specific heat
   and water's latent heat, from the NIST Chemistry WebBook (NIST Standard Reference Database 69).
   **Relative humidity**, for a transmitter, comes from the saturation pressure of Alduchov and
   Eskridge, "Improved Magnus Form Approximation of Saturation Vapor Pressure", *Journal of
   Applied Meteorology* 35 (4), 1996, pp. 601 to 609,
   doi:10.1175/1520-0450(1996)035<0601:IMFAOS>2.0.CO;2. There is **no condensation**: a stream
   above saturation keeps its water, is counted in the network's statistics, and fails the
   `never_saturated` check (decision 13).

5. **Fan** (`fan`): a link of the air network with the curve of decision 2 from its design point
   (`design_flow_m3h`, `design_pressure_pa`), by the pump's single-point rule (shutoff at 133 %
   of the design pressure, none at twice the design flow), or from `shutoff_pressure_pa` when
   given. Ports: `run` DO, `speed` AO, `running` DI, `flow_sw` DI (an
   airflow switch: on while the pressure it develops is above `flow_sw_pa`). Faults: `trip` (it
   stops, `running` false while `run` is on), `slipping` (a belt drive: it turns at `factor` of
   its speed while `running` stays true and `flow_sw` may drop, as ADR-0006 decision 16 does for a
   belt). It drives no fan inertia: it reaches its speed in the tick it is commanded.

6. **Duct** (`duct`): a resistance with `length`, a round `diameter` or a rectangle's `width` and
   `height` (its hydraulic diameter), a constant Darcy `friction_factor` (no Reynolds dependence,
   as ADR-0005 decision 7 has for pipes) and `fittings_k`, the summed loss coefficients of its
   bends and fittings, so `Δp = (f·L/D + Σk)·ρv²/2`. Optional `ua_w_per_k`, a loss to ambient
   (default 0). Its `path` draws it, as a pipe's does.

7. **Damper** (`damper`): a resistance whose loss rises as it closes: open, its `open_k`; closed,
   a `leakage` fraction of its open flow at the same pressure drop; between, a `characteristic`,
   `linear` or `equal_percentage`, the two inherent forms a control valve has (ADR-0005). Ports:
   `position` AO (unbound: holds `opening`, a hand damper), `position_fb` AI, `opened` DI,
   `closed` DI. `fail: closed | open | last`, as `valve_control`. It strokes in `travel_s`.
   Faults: `stuck` (holds where it is).

8. **Heat exchanger** (`heat_exchanger`): one component with two sides, `hot` and `cold`, each a
   link with its own `from` and `to` in one network: liquid to liquid, liquid to air, or air to
   air. No mass passes between the sides. Heat passes by the effectiveness-NTU method with a
   fixed overall conductance `ua_w_per_k` (Shah and Sekulić, *Fundamentals of Heat Exchanger
   Design*, Wiley, 2003, doi:10.1002/9780470172605): `Q = ε·C_min·(T_hot,in − T_cold,in)`, with
   `ε` from `NTU = UA / C_min`, the capacity ratio and the `arrangement`, `counterflow` or
   `parallel`. With the flows fixed for the tick, each outlet temperature is linear in the two
   inlet temperatures, so it is part of decision 1's solve. Each side's pressure drop is a
   resistance from its design flow and design drop. A side with no flow passes no heat. Ports:
   none of its own; transmitters read its outlet temperatures (decision 14). Faults: `fouled`
   (`factor` × its UA).

9. **Burner** (`burner`): a link of the air network, in a duct, that **adds heat to the air
   passing through it** and nothing else: `Q = firing × max_kw`, the net heat to the air at full
   fire. Ports: `run` DO (fire), `firing_rate` AO (0 to 100 %, held at `min_fire_pct` or above
   while firing), `flame` DI. `flame` is a training signal for the program's logic, not a model
   of a flame detector: it goes true `light_off_s` after `run` while air flows through the burner
   above `min_air_kg_s`, and false at once when `run` drops, the air falls below that, or the
   `flame_out` fault is set. With `flame` false the burner adds no heat. It models **no fuel and
   no combustion**: no fuel flow, no combustion air ratio, no flue gas, no oxygen or CO, no water
   from combustion, no emissions, no ignition, no purge, no flame stability, no explosion. **A
   scene with a burner says so:** the schema requires the scene's `description` to hold the
   sentence "This scene models no burner management and no combustion safety." (lint error
   otherwise), the viewer shows that sentence in a banner while the scene is open, and the
   component reference's section on `burner` opens with it. Faults: `flame_out` (no flame, no
   heat, until cleared), `drift` on `firing_rate`.

   **A burner's rise (ruled 2026-11-22, third set, ruling 3).** A burner whose full fire at its
   minimum air would raise that air by more than 500 K gets a lint warning naming the rise,
   `max_kw / (min_air_kg_s × cp_air)`. The temperature is not clamped: a scene may run hotter,
   and the warning says the numbers deserve a second look. The limit is this ADR's choice: no
   training scene this ADR foresees heats air by half that, and the constant specific heat of
   decision 4, fixed at 20 °C, grows less right the hotter the air.

10. **Dryer** (`dryer`): both a **carrier of the solids network** (a ring of slots, ADR-0006
    decision 3, with `capacity_kg_s` and `travel_s`; a rotary drum or a belt dryer) and a **link
    of the air network** (its air side, a resistance from its design air flow and drop), with
    **one well-mixed air zone** between them that has a temperature and a small heat capacity
    (`zone_heat_capacity_kj_per_k`). Air leaves the dryer at the zone's temperature and humidity.
    In each tick, each slot of product loses water toward its material's equilibrium moisture at
    a first-order rate, the thin-layer form of Lewis, "The Rate of Drying of Solid Materials",
    *Journal of Industrial & Engineering Chemistry* 13 (5), 1921, pp. 427 to 432,
    doi:10.1021/ie50137a021 (see also Mujumdar (ed.), *Handbook of Industrial Drying*, CRC Press,
    2014, doi:10.1201/b17208): `dX/dt = −k·(X − X_e)`, `X` the dry-basis moisture, with `k` the
    material's `drying_constant_per_s` at the dryer's `design_air_c`, scaled by the zone's rise
    above ambient over the design's rise (no drying at ambient). The water driven off enters the
    zone's air. The zone's temperature advances by the heat the air brings, less the latent heat
    of what evaporated, less the heat that brings the product to the zone's temperature, less
    its loss to ambient; the product leaves at the zone's temperature.

    **The zone's update (amendment, ruled 2026-11-22, third set, ruling 2a).** The zone advances
    by an implicit (backward Euler) step:

    `T_new = (C·T_old + dt·Σ w_i·T_i) / (C + dt·Σ w_i)`

    Here `C` is its heat capacity. Each `w_i ≥ 0` is a conductance in W/K and `T_i` the
    temperature it pulls toward:
    - the air entering, `ṁ·cp`, at its inlet temperature;
    - the loss, `ua_w_per_k`, at ambient;
    - the product's heating, `ṁ_product·c_product`, at the product's inlet temperature;
    - the latent heat of what evaporates. The drying rate is linear in the zone's rise above
      ambient, so this term is a conductance at ambient too. There is no drying below ambient:
      a solution below it is solved again without the term.
    All the weights are non-negative and the result is a weighted mean of the old temperature
    and the pulls. So the zone cannot oscillate or overshoot at any flow, however small `C` or
    large `ṁ`. The equation is linear in `T_new` and in its inflow's temperature, so the zone is
    one more unknown of decision 1's solve. The air leaving it at `T_new` is the air that solve
    sends downstream, so energy closes exactly.

    This was chosen over a lint warning on the zone's time constant (as W211 warns of a tank)
    because lint cannot know the flow a scene will reach: a fan's speed and a damper's position
    are the PLC's to set at run time, and the zone's time constant `C / (ṁ·cp)` falls as the flow
    rises. A warning sized on the design flow would pass a scene that fails at full fan speed.

    The same rule holds for any later small heat capacity fed by a flow. A tank keeps ADR-0005's
    forward update, for two reasons:
    - Its update is a weighted mean too while one tick draws less than the tank holds. With a
      square-root drain that fails only when the level's time constant is under two ticks.
    - W211 warns at ten ticks, at the initial level. Ports: `run` DO, `speed`
    AO, `running` DI, `motion` DI, `plugged` DI (as the carriers), `temp` AI (the zone, the
    exhaust temperature a PLC controls on), `moisture` AI (product moisture at its outlet, %, an
    on-line moisture meter, optional). Faults: those of a carrier, and `wet_feed` (the product
    entering carries `factor` × its moisture).

    **The product in the zone (amendment, 2026-11-24, recording what 5.8c built).** The
    product on the ring is not a separate pull at its inlet temperature, as the list above has
    it: the zone and every slot of the ring are solved as one heat capacity. Each step the zone
    and all the product in it come to one temperature, with the slots' enthalpy as the state,
    so `ṁ_product·c_product` becomes the ring's storage, and product just in joins the lump at
    its own temperature on the next step. Evaporation is linear in the rise and the vapour's
    enthalpy is taken at the new temperature, so the step's balance is a quadratic in `T_new`,
    solved in closed form by the root that tends to the linear one; energy closes to rounding
    with no iteration. The update is still implicit and stays between the old temperature and
    the pulls. Its discriminant is negative only far outside any dryer (a zone of a few J/K
    under air thousands of degrees hot); a solve that meets one stops with a `FlowNetError`
    naming the dryer and its air temperature (review of 5.8c, 2026-11-24).

11. **Moisture and temperature in the solids network.** `materials:` gains `moisture` (the
    water a supply's product carries, wet basis, default 0), `specific_heat` (the dry solid's,
    kJ/(kg·K)), `equilibrium_moisture` and `drying_constant_per_s` (decision 10). Each bin and
    each carrier slot holds dry mass, water mass and an enthalpy; a bin is well mixed in both.
    Every link moves dry mass by ADR-0006's rules and carries the water and heat in proportion.
    A bin's weight reads dry mass plus water; its level uses the material's bulk density on the
    total mass, unchanged by moisture (the density's change with moisture is not modelled). A
    scene with no `moisture` and no dryer runs exactly as today: water mass zero, temperatures
    unread. (This amends ADR-0006 decision 1: dry mass and water are conserved separately; total
    mass as before.)

12. **Where the networks meet.**
    - **Liquid and air:** only through a heat exchanger. Heat passes; no mass does.
    - **Air and solids:** only through a dryer. Heat and water pass; no dry mass does.
    - **Liquid and solids:** nowhere in 5.8 (bulk into a liquid tank is PLAN 5.7c).
    - **Heat enters** only by a heater, a burner, an inlet's or supply's temperature, and a
      declared ambient exchange; nothing else makes or loses energy.
    A link end naming a component of another network is a lint error, as ADR-0006's E108 is
    today.

13. **Tick order.** Conveyor kinematics; the liquid hydraulic solve; the air hydraulic solve
    (densities from the last tick's temperatures); the energy and humidity solve of decision 1
    across both networks; the solids step (a dryer drying with its zone's temperature from the
    end of the last tick); then the nodes that hold state advance, and the components step in
    scene order so transmitters and switches read what this tick produced. All actuator states
    (fan speeds, damper positions, firing rates) are from the end of the last tick: the PLC sees
    the plant one tick behind its commands, as it does today.

    **The dryer's water (amendment, 2026-11-24, recording what 5.8c built).** The solids step
    does not dry the product with the last tick's zone. The water leaves the slots and enters
    the air inside the air solve, in the same tick: decision 10's implicit zone needs the
    water it drives off at the temperature it is solved at. A solve with a dryer mixes
    humidity and solves temperatures again until the dryers' outlet humidities agree, so the
    air downstream carries this tick's water; the slots lose it after the solve (in the air
    network's accounting), before the solids step moves them. A recirculation loop through a
    dryer is refused at run time.

14. **Transmitters and checks.** `transmitter.measures` reaches the air network as it reaches the
    liquid one: `<item>.temperature`, `<item>.pressure`, `<item>.flow` (m³/h at actual
    conditions) and `<item>.humidity` (%RH) on a duct, damper, fan, junction or a side of a heat
    exchanger (`<HX>.hot.temperature`). Checks gain, each with the no-easy-pass rules of today:
    `temperature_within` on any air point or dryer zone as well as a tank; `never_above` (a
    temperature never exceeded, e.g. a product's limit in a dryer); `moisture_within` (the
    mass-weighted moisture of product arriving in a bin or discharge after a time, within a
    band; no product arrived fails); `never_saturated` (no air stream above 100 %RH).

15. **Lint**, with the first type that needs each: an air network with no `air_inlet` or no
    `air_outlet` (error); an air end naming a liquid or bulk component, or a liquid end naming an
    air one (error); a heat exchanger side whose two ends lie in different networks (error); a
    scene with a burner whose `description` lacks the sentence of decision 9 (error); a burner
    no fan can move air through (warning); a fan whose shutoff pressure is below the system's
    pressure drop at its design flow (warning, the pump's rule); a dryer whose air side or
    product side is not joined (error); a burner whose full fire at its minimum air raises the
    air more than 500 K (warning, decision 9).

16. **The viewer** draws ducts (round or rectangular, along their `path`), fans turning, damper
    blades at their position, a heat exchanger's body, a burner's flame while `flame` is true
    (alarm yellow under `flame_out`), and a dryer's drum or belt with its product ridge as a
    carrier's. ISA-101: temperature is shown as values and labels, not as a colour gradient;
    colour marks only what is abnormal. No air physics in the browser; the core is
    authoritative.

17. **What it will not model:** compressible flow (Mach number, choking), pressure transients and
    surge in volumes, fan stall and surge, duct leakage, acoustics, radiation, heat conducted
    along walls, condensation and frost, steam and any two-phase flow, combustion of any kind
    (decision 9), flue gas and stack draft, the product's temperature and moisture inside a
    particle (case hardening, quality), a sorption isotherm (the equilibrium moisture is a
    constant, not a function of the air's humidity), co-current against counter-current flow
    inside a dryer (one well-mixed zone), dust and its explosion, and any safety function.

18. **Ambient (amendment, ruled 2026-11-22, third set, ruling 2c).** Ambient is one scene-level
    value, `scene.ambient_c` (°C, default 20).
    - ADR-0005 has no ambient. Before this ADR the only one was the `heater`'s own `ambient_c`
      (default 20) for its tank's loss.
    - That parameter becomes optional. Unset, it takes the scene's. Set, it must equal the
      scene's, or the scene does not load, with a message to move the value to
      `scene.ambient_c`. No shipped scene sets it.
    - Every use of ambient takes the scene's value:
      - every loss to ambient (a heater's tank, a duct's or a dryer's `ua_w_per_k`);
      - the dryer's rate scaling (decision 10);
      - a junction's starting temperature (decision 1);
      - an `air_inlet`'s default `temperature_c`.

### The types and their ports

`Δp` in Pa; flows in m³/h at actual conditions on ports, kg/s inside; temperatures in °C;
humidity in %RH; moisture in % wet basis. DO and AO are written by the PLC, DI and AI read by it.

| Type | What it is | Parameters | I/O ports | Network ends |
|---|---|---|---|---|
| `air_inlet` | outside air into the network | `temperature_c`, `humidity_pct` | | `outlet` (air) |
| `air_outlet` | air leaving to the atmosphere (a stack, an exhaust) | | | `inlet` (air) |
| `air_junction` | a tee where ducts meet | | | `node` (air) |
| `duct` | a duct run | `length`, `diameter` or `width` and `height`, `friction_factor`, `fittings_k`, `ua_w_per_k`, `path`, `from`, `to` | | `inlet`, `outlet` (air) |
| `fan` | a fan or blower | `design_flow_m3h`, `design_pressure_pa`, `shutoff_pressure_pa`, `flow_sw_pa`, `from`, `to` | `run` DO, `speed` AO, `running` DI, `flow_sw` DI | `inlet`, `outlet` (air) |
| `damper` | a control or shut-off damper | `open_k`, `leakage`, `characteristic`, `travel_s`, `opening`, `fail`, `from`, `to` | `position` AO, `position_fb` AI, `opened` DI, `closed` DI | `inlet`, `outlet` (air) |
| `heat_exchanger` | a plate exchanger, a coil in a duct, a recuperator | `ua_w_per_k`, `arrangement`, `hot: {from, to, design_flow, design_drop}`, `cold: {...}` | | each side's `inlet`, `outlet` (liquid or air) |
| `burner` | a heat source in an air stream (training picture only) | `max_kw`, `min_fire_pct`, `light_off_s`, `min_air_kg_s`, `from`, `to` | `run` DO, `firing_rate` AO, `flame` DI | `inlet`, `outlet` (air) |
| `dryer` | a continuous dryer: product through it, hot air across it | `capacity_kg_s`, `travel_s`, `design_air_c`, `design_air_m3h`, `design_drop_pa`, `zone_heat_capacity_kj_per_k`, `ua_w_per_k`, `from`, `to`, `air_from`, `air_to` | `run` DO, `speed` AO, `running` DI, `motion` DI, `plugged` DI, `temp` AI, `moisture` AI | product `inlet`, `outlet` (solids); air `inlet`, `outlet` (air) |

Each type, when built, has the usual Done-when (PLAN 5.7 to 5.11): a unit test, a docstring
spec, a section in [the component reference](../components.md), and a shipped scene that passes
its checks at 60 s and 300 s.

### As built: 5.8a (2026-11-22)

- **The energy solve** is `Network.solve_temperatures` in `core/flownet.py`, run in each
  sub-step of a tick where the volumes advance, so a split tick solves again. Its unknowns are:
  - every junction that flow enters;
  - every heat exchanger side that flows.
  A plain link passes its inlet's temperature on by substitution. The dependency graph is split
  into strongly connected parts (Tarjan, iterative) and taken in flow order. A part of one
  junction is summed exactly as the mixing before 5.8a summed it, so every shipped scene
  recorded the same bytes at 60 s with the solve wired in.
- **Ingredient fractions** still go through the mixing passes of ADR-0005. They are a passive
  scalar no exchanger changes, and leaving them alone keeps every recording's bytes. Moving
  them into the solve waits for 5.8b's humidity ratio, which needs it.
- **Energy accounts:** a tank's `heat_added` and `overflow_heat`, and a supply's, drain's or
  demand's `heat_delivered` and `heat_received`. These are J above 0 °C, in no state, so no
  recording carries them. With them the tanks' enthalpy balances every tick to rounding
  (`tests/unit/test_flownet_energy.py`).
- **Naming a side:** a side's network id is `HX_01.hot` or `HX_01.cold`. A link joins it by
  that name (`to: HX_01.hot`), and the side names the link back (`hot: {from: TV_01, ...}`),
  as two links do (ADR-0005 decision 3). The resolver looks up a whole id before splitting at
  the dot.
- **A side flowing backwards** meets the other stream the other way round, so with one side
  reversed counterflow is solved as parallel flow, and the reverse.
- **A side's design point** is `design_flow_m3h` and `design_drop_kpa`; 5.8b's air sides will
  take `design_drop_pa`.
- **Transmitters** read `HX.hot.temperature`, `HX.cold.temperature`, and also a side's `flow`.
- **The viewer** draws a frame, a plate pack on two guide bars, four connection stubs on the
  fixed cover, and each side's run in and run out. The plates turn alarm yellow while
  `fouled`.
- **Lint** needs nothing new for liquid-to-liquid:
  - the schema refuses a side's end on its own exchanger, an end with no side named, a join
    one side does not name back, and a transmitter with or without a side where the target
    has none or needs one;
  - W217 has the exchanger's body;
  - E102, E103 and W211 see its sides as the resistances they are.
- **The takeoff** names a side as a line end (`HX-1.hot`) and checks for one row in and one row
  out of each side. Scaffold joins a side to what its rows name with no pipe, since a side is
  itself a resistance. Layout stands the exchanger on the floor on the process line, in flow
  order.

### As built: 5.8b (2026-11-22)

- **The air network** is `AirNetwork` in `core/flownet.py`, a second instance of the solver
  with heads in Pa (gauge; implicit junctions take no elevation) and flows in **kilograms of dry
  air per second**. Dry air is the flow because the humidity ratio is per kilogram of dry air:
  mixing then weighs by the flow itself, and dry air and water each balance exactly at every
  junction. Moist air's density and its specific volume per kilogram of dry air go into each
  link's coefficients: `Δp = r_geom·ρ·Q²` with `Q = ṁ·v`, so `r = r_geom·(1 + w)·v`. The
  tolerances keep their values and change their units: the head error is 1 mPa, the low-flow
  linear region 1e-6 kg/s.
- **Order in the tick.** The air network's densities are set and it is solved before the
  liquid network steps; the liquid network's energy solve then takes in the air network
  (`Network.partners`), in each of its sub-steps, with the air flows fixed for the tick. Decision
  13 has the air solve after the liquid one; both are solved before any temperature, so the
  order of the two hydraulic solves changes nothing. A scene with air and no liquid solves its
  energy alone (`AirNetwork.finish`).
- **The fan law.** A fan's curve and an air side's design point are stated at standard air,
  1.2 kg/m³ (ANSI/AMCA 210), and the pressure a fan develops is scaled by its inlet density:
  `Δp = (ρ/ρ_std)·(ω²·a − b·ω^(2−n)·Qⁿ)`. Decision 2 wrote the curve in pressure without the
  density; with it, a fan moves the same volume of hot air as of cold, which is what "a fan moves
  volume, not mass" asks, and a hot and a cold duct at one speed carry mass flows in the ratio of
  their densities (`tests/unit/test_airnet.py`).
- **Properties.** Dry air's molar mass 28.9586 g/mol (Lemmon et al. 2000) and the CODATA molar
  gas constant give R = 287.117 J/(kg·K); cp of dry air 1006.1 and of vapour 1864 J/(kg·K), and
  water's latent heat at 0 °C 2500.9 kJ/kg (NIST SRD 69); the standard atmosphere, 101.325 kPa.
  An inlet's humidity the air cannot hold at that pressure (50 %RH at 200 °C) does not load.
- **Energy.** One solve over both networks (`solve_energy`): humidity first, by dry-air mass
  flow (`mix_scalars`, which also mixes the liquid's ingredient fractions now; every shipped scene
  recorded the same bytes with that change), then temperatures, an air link weighing
  `ṁ·(cp_a + w·cp_v)` and a liquid one its volume flow. A duct's `ua_w_per_k` makes it an
  unknown, `T_amb + (T_in − T_amb)·exp(−UA/C)`, and counts its loss. Inlets and outlets count
  dry air, moist air, water and enthalpy; with the tanks' accounts, energy balances across both
  networks every tick to rounding.
- **A damper's face.** Decision 7 gave a damper `open_k` and no size; it takes `diameter` or
  `width` and `height`, as a duct does. Its relative capacity is
  `leakage + (1 − leakage)·g(x)`, so it passes `leakage` shut and never shuts tight. Its sticking
  fault is `jammed`, the name the control valve's has (decision 7 wrote `stuck`).
- **A fan's power** is `Q·Δp / efficiency` (`efficiency`, default 0.65), for its state.
- **Transmitters** read an air point's `temperature`, `pressure` (Pa; a link's at its `to` end),
  `flow` (m³/h at its inlet's conditions) and `humidity` (%RH), and an air side's temperature,
  flow and humidity. A pressure on an air point defaults to Pa.
- **Checks.** `value_within` (ruled 2026-11-22, fourth set) grades any transmitter, so
  `temperature_within` on an air point and `never_above` were not added: a transmitter on the
  point with a band does both. `never_saturated` was added: it covers every stream, where a
  transmitter covers one point. `moisture_within` waits for 5.8c.
- **Lint**, the air codes of decision 15: E110 (a part of the air network with no inlet or no
  outlet) and W219 (a fan whose shutoff is below its run's drop at its design flow). An air end
  naming a liquid or bulk component, a liquid end naming an air one, and a side whose ends lie in
  different networks are refused when the scene loads, as a liquid link naming a bulk item is
  (E100 says which). The burner's and dryer's codes wait for 5.8c.
- **The takeoff** has the five air types as rows and a duct as a connection row, sized from its
  line number (`500x400-SA-1`, `315-SA-3`); a connection between an air item and a liquid one is
  an error. Layout puts the air items on their own line beside the process line.

### As built: 5.8c (2026-11-23)

- **The burner** is `Burner` in `core/flownet.py`, an air link whose outlet is `T_in + Q/(ṁ·cp)`:
  in the energy solve, its inlet's temperature plus a constant term. It adds heat only in a solve
  where at least `min_air_kg_s` of air flows through it (the no-flow rule), so nothing heats still
  air; `flame` follows decision 9 (light-off after `run` with that air, false at once otherwise).
  Its pressure drop is a resistance from `design_air_m3h` and `design_drop_pa` (decision 9 gave it
  none). Its `drift` fault walks its firing rate. Lint E111 (the sentence), W220 (no fan in its part
  of the air network), W221 (the rise). Every shipped burner scene carries the sentence in its
  header, description, guide and CONTEXT (`tests/unit/test_burner_scenes.py`); `context_md` writes
  it on its own line; the viewer's banner shows it.
- **The dryer** is a `DryerRing` (a carrier, `core/solidsnet.py`) and a `DryerAir` (an air link,
  `core/flownet.py`) on one component. Decision 10's zone takes the product on the ring into its
  lump: the zone and every slot come to one temperature each step, with the slots' enthalpy as
  state, so the term `ṁ_product·c_product` at the inlet temperature becomes the ring's storage, and
  product just in joins at the next step at its own temperature. With evaporation linear in the
  rise and the vapour's enthalpy taken at the zone's new temperature, the step's balance is a
  quadratic in `T_new`; it is solved in closed form (the root that tends to the linear one), so
  energy closes to rounding with no iteration. Below ambient it is solved without drying; where the
  rate would take a slot below its equilibrium in a step, all the excess goes. The water leaves the
  slots and enters the air in the same step: the air solve runs before the solids step (decision 13
  has the solids step dry with the last tick's zone; the implicit zone of decision 10's amendment
  needs the water with the zone it is solved with). A solve with a dryer mixes humidity and solves
  temperatures twice, so downstream air carries the water; a recirculation loop through a dryer is
  refused at run time (not modelled in 5.8c). Lint E112 (an air end naming nothing or a non-air
  item). The `wet_feed` fault's extra water is counted (`injected_water`, `injected_heat`).
- **Moisture in the solids network** (decision 11) is a `wet` mode of the network, on when a
  material has moisture or a scene has a dryer: water and enthalpy beside each kg of dry solid, in
  bins (well mixed), slots, supplies (`water_ratio`, `heat_per_kg` from the material and the
  supply's `temperature_c`) and discharges. Capacities, slots and rates are dry mass; a bin's
  `initial_mass_kg`, capacity, weight and level are on the total. Every bulk scene with neither
  records the same bytes.
- **The largest tick.** The scheduler has one rate, 50 Hz (`Runtime`, `DEFAULT_RATE_HZ`), so the
  stability test runs at 0.02 s and at 0.002 s.
- **Checks and transmitters.** `moisture_within` on a bin or a bulk discharge: in each whole window
  (`window_s`, default 10 s) from `after_s`, the mass-weighted moisture of what arrived in the band;
  a window with nothing arriving fails. A transmitter reads `<bin or carrier>.moisture` and a
  dryer's `temperature` (its zone), `flow`, `pressure` and `humidity`.
- **The scene** is `bulk-dryer-moisture` (question 12 named it `grain-dryer`; renamed by the round's
  order, 2026-11-23): a rotary airlock feeding wet grain into a rotary dryer, a fan and a burner,
  a PI loop on the exhaust temperature, and a feed step at 120 s.
- **The takeoff** has `burner` (an air link, joined by connection rows) and `dryer` (a bulk link by
  `params.from`/`to`, its air side a line end `DR-1.air` with one connection in and one out, joined
  directly as an exchanger's side is), and the materials' moisture keys. Scaffold writes the
  sentence into a scene with a burner.

## Options rejected, and why

- **Compressible air with pressure dynamics** (air stored in ducts and chambers, solved in time).
  Fan systems run at a few kPa: the density change from pressure is a few per cent and the
  pressure settles in far less than a tick. A transient solver would cost a stiff integration,
  add determinism risk and teach a PLC nothing it can act on in a 20 ms scan.
- **Air at a constant density.** A dryer's exhaust at 150 °C or more is far lighter than inlet
  air; with constant density a fan would move the wrong volume and the damper loop would tune
  wrongly. Density from the last tick's temperature keeps the solve linear in structure and right
  in its effect.
- **Temperatures in a pass along the flow** (each node after its upstream ones). It cannot close a
  loop with no tank in it, such as a recirculating hot-water loop through a heat exchanger. The
  linear solve of decision 1 is exact for any network and costs one more small elimination.
- **A combustion model** (fuel flow, air-fuel ratio, flue gas, flame temperature). It would look
  like a burner simulator for training burner technicians, which this is not and must not appear
  to be (decision 9); a PLC's temperature loop needs only the heat.
- **A dryer as a heated bin.** It would lose the transport delay a dryer has, which is the dead
  time a moisture loop must allow for (ADR-0006 decision 4 gives carriers that delay).
- **Particle-level drying** (moisture and temperature profiles inside each grain). ADR-0006
  rejected particles; a first-order rate per slot gives the falling-rate shape a PLC sees.

## Consequences

- `core/flownet.py` gains the energy solve of decision 1 (link outlet temperatures, junction
  temperatures in one elimination), first with no heat exchanger, so every shipped liquid scene
  records the same bytes; a second network instance for air beside it.
- `core/solidsnet.py` gains water and enthalpy per bin and slot (decision 11), zero in every
  scene that declares no moisture, so every shipped bulk scene records the same bytes.
- The scene format gains the types above, `materials:` keys, and checks: a minor release under
  the versioning policy (optional keys and new types).
- The takeoff and the authoring guide learn the new types with them; `openfactory layout` needs a
  rule for ducts (routed as pipes are) and for a dryer (under its feed, as a carrier).
- About 600 lines of core and their tests over three rounds, in the order of question 11
  (ruled 2026-11-22: 5.8a, then 5.8b, then 5.8c).

## Questions for the owner, and the rulings

Each with the recommended answer. **Ruled 2026-11-22 (third set, ruling 1): yes to each of the
thirteen, as recommended. The burner's sentence (question 5) stands as written: "This scene
models no burner management and no combustion safety."**

1. **The air solver: a second instance of ADR-0005's solver, in mass flow, or a separate, simpler
   fan-and-duct solver?** Recommended: the second instance (decision 2). It already handles
   branches, loops, status checks and determinism, and is tested.
2. **Air density: from each link's temperature at the start of the tick, or a constant 1.2
   kg/m³?** Recommended: from temperature (decision 2; the rejected option says why).
3. **Humidity: tracked, with %RH transmitters and a `never_saturated` check, or not tracked?**
   Recommended: tracked as a passive humidity ratio with no condensation (decision 4). Without
   it the water a dryer drives off leaves the mass balance.
4. **Temperatures: one linear solve across both networks each tick (decision 1)?** Recommended:
   yes.
5. **The burner: heat only, with a firing rate and a `flame` training signal, the statement
   required in the scene's description by lint, and a banner in the viewer (decision 9)?**
   Recommended: yes, with the sentence "This scene models no burner management and no
   combustion safety." The owner may prefer other words; the lint checks whichever are chosen.
6. **Burner faults: `flame_out` and `drift` only?** Recommended: yes. No fault makes a burner
   fire when it is not commanded to, or fire with no air: such a fault would invite training on
   burner safety behaviour this simulation does not model.
7. **The dryer: one well-mixed air zone, product in a carrier ring, first-order drying toward a
   constant equilibrium moisture with the rate scaled by the zone's temperature (decision 10)?**
   Recommended: yes for 5.8. Co-current and counter-current zones, and a sorption isotherm, wait
   for a scene that needs them.
8. **Moisture and temperature in the solids network, amending ADR-0006 (decision 11)?**
   Recommended: yes, so water and energy balance across the dryer; zero in every scene that
   does not use them.
9. **Heat exchanger arrangements in 5.8: `counterflow` and `parallel` only?** Recommended: yes;
   crossflow when a scene needs it (the same reference gives its relation).
10. **Units on ports: air flow in m³/h at actual conditions, pressure in Pa, temperature in °C,
    humidity in %RH, product moisture in % wet basis?** Recommended: yes. A flow station that
    reports standard conditions is a scaling the PLC applies, as decision 18 of ADR-0006 left
    t/h to the PLC.
11. **Order: 5.8a temperature through links and the liquid-to-liquid heat exchanger, with a
    scene; 5.8b the air network (inlet, outlet, junction, duct, fan, damper) and the air side of
    a heat exchanger; 5.8c burner, dryer and moisture in the solids network, with a scene?**
    Recommended: yes. Each round is useful alone and keeps every shipped scene's bytes until it
    adds its own.
12. **Shipped scenes: `hx-temperature-loop` (5.8a: a hot-water loop heating a process stream
    through a plate exchanger, a control valve on the hot side, an outlet temperature loop) and
    `grain-dryer` (5.8c: a fan drawing outside air through a burner into a dryer fed from a bin
    by a screw, the dried product to a second bin, loops on exhaust temperature and product
    moisture)?** Recommended: yes, each with checks that a do-nothing or wrong program fails at
    300 s.
13. **Transmitters on air points through `transmitter.measures` (decision 14), rather than ports
    on each air type?** Recommended: yes, as the liquid network does it; a fan's airflow switch
    and a dryer's own `temp` and `moisture` are the exceptions, being parts of those machines.
