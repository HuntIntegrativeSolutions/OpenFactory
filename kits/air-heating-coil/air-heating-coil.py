"""OpenFactory example stand-in PLC for scenes/air-heating-coil.yaml (PLAN 5.8b, 2.10).

Run it with no PLC at all:

    uv run openfactory run scenes/air-heating-coil.yaml \\
        --script examples/pyplc/air-heating-coil.py

A line-for-line port of examples/openplc/air-heating-coil.st, including OpenPLC's PID function
block (its compiler's standard library, matiec lib/pid_st.txt and integral_st.txt): the error is
PV − SP, so a heating loop that opens the hot-water valve on a low temperature has a negative
gain; the integral is a rectangular sum over the 20 ms task cycle; the output is clamped to the
valve's 0 to 100 %.

Sequence of operations
  1. Start the supply fan and the circulation pump; stop the pump on the hot-water tank's low
     level switch (it would run dry).
  2. The outside-air damper opens to 25 % (unoccupied), and to 100 % from 120 s (occupied): the
     air flow steps up, the disturbance the loop rejects.
  3. Read the supply air temperature, 0 to 60 °C.
  4. PI control: the hot-water valve position is KP·(e + Σe·dt / TR) with e = temperature −
     setpoint 30 °C, limited to 0 to 100 %.
  5. While the fan or the pump is not proven running, the controller is held in manual at 0 %.
  6. Hot-water tank: the heater is on below 72 °C and off above 76 °C.

Training and demo use only. Not a safety-rated program and not a safety-rated simulation.
"""

SETPOINT_C = 30.0  # ST: SP := 30.0
KP = -4.0  # % per °C; negative: the PID's error is PV - SP (reverse acting)
TR_S = 8.0  # reset time, s
OCCUPIED_S = 120.0  # the damper opens fully from here
HEAT_ON_C = 72.0  # heater on below this
HEAT_OFF_C = 76.0  # heater off above this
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
HEATING = [False]  # the heater's latch
CLOCK = [0.0]  # ST: the program's own timer, in 20 ms cycles


def step(io, t):
    CLOCK[0] += CYCLE_S
    low = io["TK_01_LSL_DI"]
    # 1. The fan runs; the pump runs unless the hot-water tank is low
    io["FAN_01_RUN_DO"] = True
    io["P_01_RUN_DO"] = not low
    # 2. The outside-air damper: 25 % unoccupied, 100 % occupied
    io["DMP_01_POS_AO"] = 100.0 if CLOCK[0] >= OCCUPIED_S else 25.0
    proven = io["FAN_01_RUN_DI"] and io["P_01_RUN_DI"] and not low
    # 3., 4. PI on the supply air temperature; 5. manual at 0 % until both are proven
    out = TIC(proven, io["DU_01_TT_AI"], SETPOINT_C, 0.0, KP, TR_S)
    io["TV_01_POS_AO"] = min(max(out, 0.0), 100.0) if proven else 0.0
    # 6. The heater holds the hot water between 72 and 76 °C
    temp = io["TK_01_TT_AI"]
    if temp < HEAT_ON_C:
        HEATING[0] = True
    elif temp > HEAT_OFF_C:
        HEATING[0] = False
    io["EH_01_ON_DO"] = HEATING[0]
