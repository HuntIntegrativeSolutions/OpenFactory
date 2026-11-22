"""Test stand-in for the scene scaffolded from tests/takeoffs/flour-feed.takeoff.yaml (PLAN 5.7b):
everything runs and both gates stand open, so material goes the whole way, and it reads each
input the takeoff lists. A fixture, not a shipped program. Training and demo use only. Not a
safety-rated program and not a safety-rated simulation."""

seen = {}


def step(io, t):
    io["HV_1_OPEN_DO"] = True
    io["BC_1_RUN_DO"] = True
    io["BE_1_RUN_DO"] = True
    io["RV_1_RUN_DO"] = True
    io["SC_1_RUN_DO"] = True
    io["HV_2_OPEN_DO"] = True
    seen["rate"] = io["BC_1_RATE_AI"]
    seen["lift"] = io["BE_1_MOTION_DI"]
    seen["silo"] = io["SI_1_LEVEL_AI"]
    seen["hopper"] = io["WH_1_WEIGHT_AI"]
