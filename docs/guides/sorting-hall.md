# Sorting hall

`scenes/sorting-hall.yaml` is the scene of PLAN 5.11. It is the
[sorting-by-height](openplc-quickstart.md) line as it is (the same conveyors, photo eye, pusher,
emitter and removers, the same Modbus addresses, the same checks and the same programs) standing
in a hall: the plant's surroundings, drawn by OpenFactory's own code from a few parametric
shapes. Open it to see how a plant looks among its structure.

Training and demo use only. Not a safety-rated simulation, and the programs are not safety-rated
programs.

## The surroundings

| Component | Shape | What it is |
|---|---|---|
| `BLDG_01` | building | The hall's frame, 16 m by 12 m, eaves at 6 m: columns at most 6 m apart, eaves and roof beams, a clad wall 1.2 m high between the columns |
| `WL_01`, `WL_02` | wall | A partition wall behind the line, two 6 m panels 4 m high |
| `PLT_01` | platform | An access platform behind the line, its deck 2 m up, a handrail and a stair down on its -x side |
| `MCC_01` to `MCC_03` | cabinet | A run of motor control and PLC cabinets along the back wall |
| `PR_01`, `PR_02` | pipe_rack | Two pipe rack bays along the hall's -x side |
| `MTR_01`, `MTR_02` | motor | Two utility motors beside the racks |

Surroundings have no I/O and no physics: they bind no tag, a part passes through them, and they
change nothing the program sees. The floor is 0.75 m below the belts, and every surrounding
stands on it. In the viewer, all their parts are drawn as a few instanced meshes and their
shadows are made once; their labels show only when one is selected. The shapes and their
parameters are in [the component reference](../components.md), `scenery`, and
[the scene format](../scene-format.md).

## Run it

With the stand-in program, no PLC needed:

```bash
uv run openfactory run scenes/sorting-hall.yaml --script examples/pyplc/sorting-hall.py
```

With OpenPLC, follow [the OpenPLC quickstart](openplc-quickstart.md) with
`examples/openplc/sorting-hall.st`: it is the sorting-by-height program, and the lockfiles
`scenes/sorting-hall.*.modbus.yaml` hold the same addresses.

## Checks

The same as sorting-by-height: over 60 s, short boxes reach `REM_01` and tall boxes `REM_02`,
none is lost, and none takes longer than 10 s from the emitter to its remover.

| Program | 60 s | 300 s |
|---|---|---|
| Stand-in (`examples/pyplc/sorting-hall.py`) | 9 short, 9 tall | 47 short, 51 tall |
| OpenPLC v3 (`b5d4135`, native, 100 ms polling) | 9 short, 9 tall | 47 short, 51 tall |

A program that does nothing fails both `parts_reached` checks, at 60 s and at 300 s: no box
reaches either remover.
