"""OpenFactory example stand-in PLC for scenes/hx-temperature-loop.yaml (PLAN 5.8a, 2.10).

Run it with no PLC at all:

    uv run openfactory run scenes/hx-temperature-loop.yaml \\
        --script examples/pyplc/hx-temperature-loop.py

A line-for-line port of examples/openplc/hx-temperature-loop.st, including OpenPLC's PID function
block (its compiler's standard library, matiec lib/pid_st.txt and integral_st.txt): the error is
PV − SP, so a heating loop that opens the hot-water valve on a low temperature has a negative
gain; the integral is a rectangular sum over the 20 ms task cycle; the output is clamped to the
valve's 0 to 100 %.

Sequence of operations
  1. Start the circulation pump and keep it running while the hot-water tank's low level switch
     is off; on low level, stop it (it would run dry) and close the valve.
  2. Read the process water's temperature leaving the exchanger, 0 to 100 °C.
  3. PI control: the hot-water valve position is KP·(e + Σe·dt / TR) with e = temperature −
     setpoint 40 °C, limited to 0 to 100 %.
  4. While the pump is not proven running, the controller is held in manual at 0 % (no windup).
  5. Hot-water tank: the heater is on below 72 °C and off above 76 °C.

Training and demo use only. Not a safety-rated program and not a safety-rated simulation.
"""

SETPOINT_C = 40.0  # ST: SP := 40.0
KP = -2.5  # % per °C; negative: the PID's error is PV - SP (reverse acting)
TR_S = 6.0  # reset time, s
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


def step(io, t):
    low = io["TK_01_LSL_DI"]
    # 1. The pump runs unless the hot-water tank is low
    io["P_01_RUN_DO"] = not low
    running = io["P_01_RUN_DI"]
    # 2., 3. PI on the outlet temperature; 4. manual at 0 % until the pump is proven
    out = TIC(running and not low, io["HX_01_TT_AI"], SETPOINT_C, 0.0, KP, TR_S)
    io["TV_01_POS_AO"] = min(max(out, 0.0), 100.0) if running and not low else 0.0
    # 5. The heater holds the hot water between 72 and 76 °C
    temp = io["TK_01_TT_AI"]
    if temp < HEAT_ON_C:
        HEATING[0] = True
    elif temp > HEAT_OFF_C:
        HEATING[0] = False
    io["EH_01_ON_DO"] = HEATING[0]
