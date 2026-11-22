"""OpenFactory example stand-in PLC for scenes/silo-batch-weigh.yaml (PLAN 5.7a, 5.7b, 2.10).

Run it with no PLC at all:

    uv run openfactory run scenes/silo-batch-weigh.yaml \
        --script examples/pyplc/silo-batch-weigh.py

Sequence of operations
  Silo intake, on its own (PLAN 5.7b): when the silo's net weight falls below INTAKE_ON_KG the
  line starts downstream first: the bucket elevator BE_01, and when its speed switch is made
  the intake belt BB_01, and when the belt's speed switch is made the feed gate SG_01 opens.
  When the net weight reaches INTAKE_OFF_KG - INTAKE_PREACT_KG (what is still on the belt and
  the elevator, and the gate's closing) the gate closes, the belt runs out for its travel time
  and a margin, then stops, and the elevator runs out likewise. If the elevator's speed switch
  drops (a trip or a slipping belt) or its head plugs, the gate closes at once and the belt
  stops: nothing more is fed onto a lift that cannot take it. INTAKE_KG totals the belt
  scale's rate, the flour received this delivery.

  Batching, a loop:
  1. FAST: the screw SC_01 runs and the airlock RV_01 turns at full speed until the hopper's net
     weight reaches TARGET_KG - FAST_PREACT_KG. The screw carries more than the airlock feeds
     (12 kg/s against 10 kg/s), so it never backs up and its plug switch stays off; what is on
     it then (the airlock's rate times the screw's travel time) is still to come.
  2. SLOW: the airlock turns at SLOW_PCT until the net weight reaches TARGET_KG - SLOW_PREACT_KG,
     what the screw carries at that rate in its travel time (the in-flight allowance).
  3. EMPTYING: the airlock stops; the screw runs on for its travel time and a margin, so what
     was on it reaches the hopper, then stops.
  4. DISCHARGE: the hopper's gate SG_02 opens and stays open until the hopper is empty, then
     closes. When its closed limit switch is made the next batch starts.
  The airlock never runs unless the screw is running and not plugged.

Training and demo use only. Not a safety-rated program and not a safety-rated simulation.
"""

SILO_TARE_KG = 1800.0
HOPPER_TARE_KG = 180.0
INTAKE_ON_KG = 1500.0
INTAKE_OFF_KG = 6000.0
INTAKE_PREACT_KG = 330.0  # on the belt and elevator at 25 kg/s (8 s + 4 s = 300 kg), the gate's stroke
BELT_RUN_OUT_S = 9.0  # its 8 s of travel and a margin
ELEVATOR_RUN_OUT_S = 5.0  # its 4 s of travel and a margin
DT_S = 0.02  # this script's scan, for the belt-scale total
TARGET_KG = 250.0
FAST_PREACT_KG = 65.0  # on the screw at full feed (10 kg/s x 5 s = 50 kg) and a margin
SLOW_PCT = 20.0  # 10 kg/s x 20 % = 2 kg/s
SLOW_PREACT_KG = 10.0  # 2 kg/s x 5 s on the screw
SCREW_RUN_ON_S = 6.0  # its travel time, 5 s, and a margin
EMPTY_KG = 0.5

intake = "IDLE"
intake_since = 0.0
intake_kg = 0.0
state = "FAST"
since = 0.0


def step(io, t):
    global intake, intake_since, intake_kg, state, since

    silo = io["SILO_01_WT_AI"] - SILO_TARE_KG
    lift_ok = io["BE_01_ZSS_DI"] and not io["BE_01_PLUG_DI"]
    if intake == "IDLE" and silo < INTAKE_ON_KG:
        intake, intake_kg = "START_ELEVATOR", 0.0
    elif intake == "START_ELEVATOR" and lift_ok:
        intake = "START_BELT"
    elif intake == "START_BELT" and io["BB_01_ZSS_DI"]:
        intake = "FILLING"
    elif intake == "FILLING" and (silo >= INTAKE_OFF_KG - INTAKE_PREACT_KG or not lift_ok):
        intake, intake_since = "BELT_RUN_OUT", t
    elif intake == "BELT_RUN_OUT" and (t - intake_since >= BELT_RUN_OUT_S or not lift_ok):
        intake, intake_since = "ELEVATOR_RUN_OUT", t
    elif intake == "ELEVATOR_RUN_OUT" and t - intake_since >= ELEVATOR_RUN_OUT_S:
        intake = "IDLE"
    io["BE_01_RUN_DO"] = intake != "IDLE"
    io["BB_01_RUN_DO"] = intake in ("START_BELT", "FILLING", "BELT_RUN_OUT") and lift_ok
    io["SG_01_OPEN_DO"] = intake == "FILLING" and lift_ok and io["BB_01_ZSS_DI"]
    intake_kg += io["BB_01_FT_AI"] * DT_S
    io.watch("INTAKE_KG", intake_kg)

    net = io["WH_01_WT_AI"] - HOPPER_TARE_KG
    screw_ok = io["SC_01_RUN_DI"] and not io["SC_01_PLUG_DI"]
    if state == "FAST" and net >= TARGET_KG - FAST_PREACT_KG:
        state = "SLOW"
    elif state == "SLOW" and net >= TARGET_KG - SLOW_PREACT_KG:
        state, since = "EMPTYING", t
    elif state == "EMPTYING" and t - since >= SCREW_RUN_ON_S:
        state = "DISCHARGE"
    elif state == "DISCHARGE" and net <= EMPTY_KG:
        state = "CLOSING"
    elif state == "CLOSING" and io["SG_02_ZSC_DI"]:
        state = "FAST"

    io["SC_01_RUN_DO"] = state in ("FAST", "SLOW", "EMPTYING")
    feeding = state in ("FAST", "SLOW") and screw_ok
    io["RV_01_RUN_DO"] = feeding
    io["RV_01_SPD_AO"] = 100.0 if state == "FAST" else SLOW_PCT
    io["SG_02_OPEN_DO"] = state == "DISCHARGE"
