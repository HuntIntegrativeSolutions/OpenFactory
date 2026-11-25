"""OpenFactory example stand-in PLC for scenes/carton-check-line.yaml (PLAN 5.10, 2.10).

Run it with no PLC at all:

    uv run openfactory run scenes/carton-check-line.yaml \
        --script examples/pyplc/carton-check-line.py

A line-for-line port of examples/openplc/carton-check-line.st: same sequence, same tag names.

Sequence of operations
  1. While the e-stop station reads healthy (ES_01_OK_DI), run every belt: the infeed, the curve,
     the incline, the reader belt, the checkweigher and the outfeed. Pressed, stop them all and
     stop the infeed. The station is a plain input and this is ordinary program logic: neither
     is a safety function.
  2. Feed cartons once the infeed belt has reported running for 1 s.
  3. The code reader: a good read (BCR_01_RD_DI) of the code CODE_OK marks the carton on its way
     to the checkweigher as read; a no-read (BCR_01_NR_DI), or another code, marks it unread.
     The reader is closer to the checkweigher than the cartons are to each other, so one mark
     is enough.
  4. On each rising edge of the checkweigher's discharge eye (PE_01_DI) the carton is on the
     platform: reject it if it weighs under MIN_KG or was not read, then clear the mark.
  5. A rejected carton takes the next of REJECT_SLOTS slots and its own TRAVEL_S timer from the
     eye to the pusher plate, then CYL_01 extends; it retracts as soon as its extended limit is
     made.
  6. The stack light: red while the e-stop station is pressed, amber for AMBER_S after each
     reject, green while the line runs.

Training and demo use only. Not a safety-rated program and not a safety-rated simulation.
"""

from openfactory.pyplc import R_TRIG, TON

CODE_OK = 101  # the code a good carton carries
MIN_KG = 1.8  # lightest good carton, kg
TRAVEL_S = 2.3  # PE_01 to the plate at 0.5 m/s
AMBER_S = 2.0
RUN_OK_S = 1.0
REJECT_SLOTS = 4

READ_RISE = R_TRIG()
NOREAD_RISE = R_TRIG()
EYE_RISE = R_TRIG()
RUN_OK_TMR = TON(RUN_OK_S)
AMBER_TMR = TON(AMBER_S)
REJECT_TMR = [TON(TRAVEL_S) for _ in range(REJECT_SLOTS)]
reject_pend = [False] * REJECT_SLOTS
next_slot = 0
read_ok = False  # the carton between the reader and the checkweigher was read
push_cmd = False
amber = False


def step(io, t):
    global next_slot, read_ok, push_cmd, amber

    # 1. belts run while the station reads healthy
    healthy = io["ES_01_OK_DI"]
    io["CONV_01_RUN_DO"] = healthy
    io["CRV_01_RUN_DO"] = healthy
    io["CONV_02_RUN_DO"] = healthy
    io["INC_01_RUN_DO"] = healthy
    io["CONV_03_RUN_DO"] = healthy
    io["CW_01_RUN_DO"] = healthy
    io["CONV_04_RUN_DO"] = healthy
    # 2. feed once the infeed belt has run for RUN_OK_S
    io["EMT_01_EN_DO"] = RUN_OK_TMR(healthy and io["CONV_01_RUN_DI"], t)
    # 3. the reader marks the carton on its way
    if READ_RISE(io["BCR_01_RD_DI"]):
        read_ok = round(io["BCR_01_CODE_AI"]) == CODE_OK
    if NOREAD_RISE(io["BCR_01_NR_DI"]):
        read_ok = False
    # 4. weigh at the discharge eye; 5. a reject takes a slot and its travel timer
    if EYE_RISE(io["PE_01_DI"]):
        if io["CW_01_WT_AI"] < MIN_KG or not read_ok:
            reject_pend[next_slot] = True
            next_slot = (next_slot + 1) % REJECT_SLOTS
            amber = True
        read_ok = False
    for i in range(REJECT_SLOTS):
        if REJECT_TMR[i](reject_pend[i], t):
            reject_pend[i] = False
            push_cmd = True
    if io["CYL_01_EXT_DI"]:
        push_cmd = False
    io["CYL_01_EXT_DO"] = push_cmd
    # 6. the stack light
    if AMBER_TMR(amber, t):
        amber = False
    io["SL_01_RED_DO"] = not healthy
    io["SL_01_AMB_DO"] = amber
    io["SL_01_GRN_DO"] = healthy and io["CONV_01_RUN_DI"]
