(*
  OpenFactory example PLC program: transfer-filter-mix (scenes/transfer-filter-mix.yaml), the
  scene of PLAN 5.9.
  Target: OpenPLC v3 runtime (IEC 61131-3 Structured Text), talking to the OpenFactory simulator
  as a Modbus TCP Slave Device. Setup: docs/guides/openplc-quickstart.md, then
  docs/guides/transfer-filter-mix.md for this scene.

  Training and demo use only. Not a safety-rated program and not a safety-rated simulation.
  The relief valve in the scene is a process element: not a sizing tool, and it models no
  safety function. Nothing in this program is a safety function either.

  Sequence of operations
    1. From 1 s, run the transfer pump P_01 and open the dilution water valve XV_02.
    2. Hold the mix tank between LO_RAW and HI_RAW with its inlet valve XV_01: open below LO_RAW,
       shut above HI_RAW (on/off with a deadband). While XV_01 is shut the pump runs on through
       the relief valve PSV_01 back to the feed tank, and the check valve CV_01 keeps the pump's
       pressure out of the water line.
    3. Run the agitator AG_01 while its impeller is covered: on at AG_ON_RAW, off below
       AG_OFF_RAW.
    4. When the strainer's drop reaches DP_STOP_RAW (or its dp switch trips), stop the pump and
       shut the valves until the program is restarted: the element needs changing.

  I/O map: Modbus addresses come from the scene's int16_scaled lockfile
  (scenes/transfer-filter-mix.int16_scaled.modbus.yaml) and the exported I/O list CSV. OpenPLC
  places a Slave Device's points from address 100 onward, so a zero-based Modbus address N maps
  to %IX100.N, %QX100.N, or %IW100+N. Each analog input spans its range in 0 to 32767.
*)
PROGRAM transfer_mix
  VAR
    (* Discrete inputs from the simulator (Modbus DI:0..4) *)
    AG_01_RUN_DI AT %IX100.0 : BOOL;    (* DI:0 Mix Tank Agitator - running feedback *)
    F_01_PDSH_DI AT %IX100.1 : BOOL;    (* DI:1 Transfer Line Basket Strainer - dp high switch *)
    PSV_01_ZSO_DI AT %IX100.2 : BOOL;   (* DI:2 Bypass Relief Valve - lifted switch; for display *)
    P_01_RUN_DI AT %IX100.3 : BOOL;     (* DI:3 Transfer Pump - running feedback *)
    SIM_HEARTBEAT_DI AT %IX100.4 : BOOL; (* DI:4 OpenFactory simulator heartbeat, 1 Hz; not used here *)
    (* Coils to the simulator (Modbus CO:0..3) *)
    AG_01_RUN_DO AT %QX100.0 : BOOL;    (* CO:0 Mix Tank Agitator - run command *)
    P_01_RUN_DO AT %QX100.1 : BOOL;     (* CO:1 Transfer Pump - run command *)
    XV_01_OPEN_DO AT %QX100.2 : BOOL;   (* CO:2 Mix Tank Inlet On/Off Valve - open command *)
    XV_02_OPEN_DO AT %QX100.3 : BOOL;   (* CO:3 Dilution Water On/Off Valve - open command *)
    (* Input registers (Modbus IR:0..5), 0 to 32767 over each range *)
    AG_01_JI_AI AT %IW100 : INT;        (* IR:0 Agitator motor power, 0 to 0.18 kW; for display *)
    CV_01_FT_AI AT %IW101 : INT;        (* IR:1 Dilution water flow, -5 to 5 m3/h; for display *)
    F_01_PDT_AI AT %IW102 : INT;        (* IR:2 Strainer differential pressure, 0 to 1 bar *)
    J_01_PT_AI AT %IW103 : INT;         (* IR:3 Pump discharge pressure, 0 to 4 bar; for display *)
    TK_01_LT_AI AT %IW104 : INT;        (* IR:4 Feed tank level, 0 to 2.5 m; for display *)
    TK_02_LT_AI AT %IW105 : INT;        (* IR:5 Mix tank level, 0 to 2 m *)
  END_VAR
  VAR
    LO_RAW : INT := 19660;              (* 1.2 m of 2 m: open the inlet below it *)
    HI_RAW : INT := 26214;              (* 1.6 m: shut the inlet above it *)
    AG_ON_RAW : INT := 9011;            (* 0.55 m: the agitator's impeller covered *)
    AG_OFF_RAW : INT := 8192;           (* 0.5 m: stop it below *)
    DP_STOP_RAW : INT := 19660;         (* 0.6 bar of 1 bar: the strainer needs changing *)
    START_DELAY : TIME := T#1s;         (* run from 1 s after start *)
    STARTED : TON;
    FILLING : BOOL;                     (* the inlet valve is open (seal-in) *)
    AGITATE : BOOL;
    BLOCKED : BOOL;                     (* the strainer's drop stopped the transfer (latched) *)
    RUN : BOOL;
  END_VAR

  STARTED(IN := TRUE, PT := START_DELAY);
  (* 4. a blinded strainer stops the transfer until restart *)
  BLOCKED := BLOCKED OR (F_01_PDT_AI >= DP_STOP_RAW) OR F_01_PDSH_DI;
  RUN := STARTED.Q AND NOT BLOCKED;
  (* 1. the pump and the dilution water *)
  P_01_RUN_DO := RUN;
  XV_02_OPEN_DO := RUN;
  (* 2. the level band on the inlet valve *)
  FILLING := RUN AND ((TK_02_LT_AI < LO_RAW) OR (FILLING AND (TK_02_LT_AI < HI_RAW)));
  XV_01_OPEN_DO := FILLING;
  (* 3. the agitator while its impeller is covered *)
  AGITATE := (TK_02_LT_AI >= AG_ON_RAW) OR (AGITATE AND (TK_02_LT_AI >= AG_OFF_RAW));
  AG_01_RUN_DO := AGITATE;
END_PROGRAM


CONFIGURATION Config0
  RESOURCE Res0 ON PLC
    TASK task0(INTERVAL := T#20ms, PRIORITY := 0);
    PROGRAM instance0 WITH task0 : transfer_mix;
  END_RESOURCE
END_CONFIGURATION
