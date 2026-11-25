"""OpenFactory example stand-in PLC for scenes/transfer-filter-mix.yaml (PLAN 5.9, 2.10).

Run it with no PLC at all:

    uv run openfactory run scenes/transfer-filter-mix.yaml \
        --script examples/pyplc/transfer-filter-mix.py

A line-for-line port of examples/openplc/transfer-filter-mix.st: same sequence, same tag names.

Sequence of operations
  1. From 1 s, run the transfer pump P_01 and open the dilution water valve XV_02.
  2. Hold the mix tank between LO_M and HI_M with its inlet valve XV_01: open below LO_M, shut
     above HI_M (on/off with a deadband). While XV_01 is shut the pump runs on through the
     relief valve PSV_01 back to the feed tank, and the check valve CV_01 keeps the pump's
     pressure out of the water line.
  3. Run the agitator AG_01 while its impeller is covered: on at AG_ON_M, off below AG_OFF_M.
  4. When the strainer's drop reaches DP_STOP_BAR (or its dp switch trips), stop the pump and
     shut the valves until the program is restarted: the element needs changing.

Training and demo use only. Not a safety-rated program and not a safety-rated simulation.
"""

LO_M, HI_M = 1.2, 1.6  # mix tank level band, m
AG_ON_M, AG_OFF_M = 0.55, 0.5  # agitator on and off levels, m (its impeller covered)
DP_STOP_BAR = 0.6  # strainer drop that stops the transfer, bar

filling = False  # the inlet valve is open (seal-in)
agitate = False
blocked = False  # the strainer's drop stopped the transfer (latched)


def step(io, t):
    global filling, agitate, blocked

    level = io["TK_02_LT_AI"]
    # 4. a blinded strainer stops the transfer until restart
    blocked = blocked or io["F_01_PDT_AI"] >= DP_STOP_BAR or io["F_01_PDSH_DI"]
    run = t >= 1.0 and not blocked
    # 1. the pump and the dilution water
    io["P_01_RUN_DO"] = run
    io["XV_02_OPEN_DO"] = run
    # 2. the level band on the inlet valve
    filling = run and (level < LO_M or (filling and level < HI_M))
    io["XV_01_OPEN_DO"] = filling
    # 3. the agitator while its impeller is covered
    agitate = level >= AG_ON_M or (agitate and level >= AG_OFF_M)
    io["AG_01_RUN_DO"] = agitate
