"""OpenFactory example stand-in PLC for scenes/bulk-dryer-moisture.yaml (PLAN 5.8c, 2.10).

This scene models no burner management and no combustion safety. Neither does this program: it
has no purge, no flame proving, no airflow trip, no lockout, and it uses no signal to trip the
burner. The simulated burner is a heat source for a temperature loop and nothing else.

Run it with no PLC at all:

    uv run openfactory run scenes/bulk-dryer-moisture.yaml \\
        --script examples/pyplc/bulk-dryer-moisture.py

A line-for-line port of examples/openplc/bulk-dryer-moisture.st, including OpenPLC's PID function
block (matiec lib/pid_st.txt and integral_st.txt): the error is PV − SP, so a heating loop has a
negative gain; the integral is a rectangular sum over the 20 ms task cycle; the output is clamped
to the firing rate's 0 to 100 %.

Sequence of operations
  1. Start the supply fan and the dryer drum. Command the burner to fire from 3 s (the fan first).
  2. PI control: the burner's firing rate is KP·(e + Σe·dt / TR) with e = exhaust temperature −
     setpoint 70 °C, limited to 0 to 100 %; held in manual at 0 % until the fire command has been
     on for the burner's light-off time.
  3. Feed: the airlock starts at 70 % once the exhaust passes 60 °C (the dryer warmed), and runs
     at 100 % from 120 s (more wet grain): the disturbance the loop rejects.

Training and demo use only. Not a safety-rated program and not a safety-rated simulation.
"""

SETPOINT_C = 70.0  # ST: SP := 70.0
KP = -8.0  # % per °C; negative: the PID's error is PV - SP (reverse acting)
TR_S = 10.0  # reset time, s
FIRE_AT_S = 3.0  # the fan first, then the fire command
LIGHT_OFF_S = 2.0  # the burner's light_off_s: the loop goes to auto after it
WARM_C = 60.0  # the feed starts once the exhaust passes this
FEED_PCT = 70.0  # the airlock's speed before the step
STEP_S = 120.0  # the feed steps to 100 % from here
CYCLE_S = 0.02  # the OpenPLC task interval, T#20ms


class PID:
    """matiec's PID with D = 0: ITERM integrates the error (rectangular), reset to
    TR·(X0 − error) in manual so XOUT = KP·X0 there."""

    def __init__(self) -> None:
        self.iterm = 0.0

    def __call__(self, auto: bool, pv: float, sp: float, x0: float, kp: float, tr: float) -> float:
        error = pv - sp
        if not auto:
            self.iterm = tr * (x0 - error)
        else:
            self.iterm += error * CYCLE_S
        return kp * (error + self.iterm / tr)


TIC = PID()
CLOCK = [0.0]  # ST: the program's own timer, in 20 ms cycles
FEEDING = [False]  # the feed's latch: once warm, it stays on


def step(io, t):
    CLOCK[0] += CYCLE_S
    # 1. The fan and the drum run; the burner is commanded to fire after the fan has started
    io["FAN_01_RUN_DO"] = True
    io["DRY_01_RUN_DO"] = True
    fire = CLOCK[0] >= FIRE_AT_S
    io["BRN_01_RUN_DO"] = fire
    # 2. PI on the exhaust temperature, in auto once the fire command has run its light-off
    auto = CLOCK[0] >= FIRE_AT_S + LIGHT_OFF_S
    out = TIC(auto, io["TT_01_AI"], SETPOINT_C, 0.0, KP, TR_S)
    io["BRN_01_FR_AO"] = min(max(out, 0.0), 100.0) if auto else 0.0
    # 3. The feed: on once the dryer is warm, stepped up at 120 s
    if io["TT_01_AI"] >= WARM_C:
        FEEDING[0] = True
    io["RV_01_RUN_DO"] = FEEDING[0]
    io["RV_01_SPD_AO"] = 100.0 if CLOCK[0] >= STEP_S else FEED_PCT
