(*
  OpenFactory example PLC program: bulk-dryer-moisture (scenes/bulk-dryer-moisture.yaml), a grain
  dryer's exhaust temperature loop of PLAN 5.8c closed through a burner's firing rate with
  OpenPLC's PID block.

  This scene models no burner management and no combustion safety. Neither does this program:
  it has no purge, no flame proving, no airflow trip and no lockout, and it uses no signal to
  trip the burner. The simulated burner is a heat source for a temperature loop and nothing else.

  Target: OpenPLC v3 runtime (IEC 61131-3 Structured Text), talking to the OpenFactory simulator
  as a Modbus TCP Slave Device. Setup: docs/guides/openplc-quickstart.md, then
  docs/guides/bulk-dryer-moisture.md for this scene.

  Training and demo use only. Not a safety-rated program and not a safety-rated simulation.

  The PID block is the one in OpenPLC's compiler library (matiec lib/pid_st.txt): XOUT := KP *
  (ERROR + ITERM.XOUT / TR + DTERM.XOUT * TD) with ERROR := PV - SP. The error is PV minus SP, so
  a heating loop that raises the firing rate on a low temperature needs a negative KP. It has no
  output limit and no anti-windup: LIMIT clamps the output here, and the block is held in manual
  until the fire command has been on for the burner's light-off time.

  Sequence of operations
    1. Start the supply fan and the dryer drum. Command the burner to fire 3 s after the program
       starts (the fan first).
    2. PI control: the firing rate is KP * (e + sum(e * 0.02 s) / TR) with e = exhaust
       temperature - 70 C, limited to 0 to 100 %, written raw 0 to 32767; held in manual at 0 %
       until the fire command has been on for 2 s (the burner's light-off time).
    3. Feed: the airlock starts at 70 % once the exhaust passes 60 C (the dryer warmed), and runs
       at 100 % from 120 s after start (more wet grain): the disturbance the loop rejects.

  I/O map: Modbus addresses come from the scene's int16_scaled lockfile
  (scenes/bulk-dryer-moisture.int16_scaled.modbus.yaml) and the exported I/O list CSV. OpenPLC
  places a Slave Device's points from address 100 onward, eight bits a byte: a zero-based
  discrete address N maps to %IX(100 + N / 8).(N mod 8), a register N to %IW100+N or %QW100+N.
*)
PROGRAM grain_dryer
  VAR
    (* Discrete inputs from the simulator (Modbus DI:0..8) *)
    BRN_01_FL_DI AT %IX100.0 : BOOL;    (* DI:0 Dryer Air Burner - flame (a training signal; not used here) *)
    DRY_01_PLUG_DI AT %IX100.1 : BOOL;  (* DI:1 Grain Rotary Dryer - plug switch *)
    DRY_01_RUN_DI AT %IX100.2 : BOOL;   (* DI:2 Grain Rotary Dryer - running feedback *)
    DRY_01_ZSS_DI AT %IX100.3 : BOOL;   (* DI:3 Grain Rotary Dryer - zero-speed switch *)
    FAN_01_FS_DI AT %IX100.4 : BOOL;    (* DI:4 Dryer Supply Air Fan - airflow switch *)
    FAN_01_RUN_DI AT %IX100.5 : BOOL;   (* DI:5 Dryer Supply Air Fan - running feedback *)
    RV_01_PLUG_DI AT %IX100.6 : BOOL;   (* DI:6 Dryer Feed Rotary Airlock - plug switch *)
    RV_01_RUN_DI AT %IX100.7 : BOOL;    (* DI:7 Dryer Feed Rotary Airlock - running feedback *)
    SIM_HEARTBEAT_DI AT %IX101.0 : BOOL; (* DI:8 OpenFactory simulator heartbeat, 1 Hz; not used here, watch it for a sim-down watchdog *)
    (* Coils to the simulator (Modbus CO:0..3) *)
    BRN_01_RUN_DO AT %QX100.0 : BOOL;   (* CO:0 Dryer Air Burner - fire command *)
    DRY_01_RUN_DO AT %QX100.1 : BOOL;   (* CO:1 Grain Rotary Dryer - run command *)
    FAN_01_RUN_DO AT %QX100.2 : BOOL;   (* CO:2 Dryer Supply Air Fan - run command *)
    RV_01_RUN_DO AT %QX100.3 : BOOL;    (* CO:3 Dryer Feed Rotary Airlock - run command *)
    (* Input registers (Modbus IR:0..2) *)
    MT_01_AI AT %IW100 : INT;           (* IR:0 Dried Grain Moisture, 0 to 32767 = 0 to 40 % *)
    TT_01_AI AT %IW101 : INT;           (* IR:1 Dryer Exhaust Air Temperature, 0 to 32767 = 0 to 150 C *)
    TT_02_AI AT %IW102 : INT;           (* IR:2 Dryer Inlet Air Temperature, 0 to 32767 = 0 to 300 C *)
    (* Holding registers to the simulator (Modbus HR:0..1) *)
    BRN_01_FR_AO AT %QW100 : INT;       (* HR:0 Dryer Air Burner - firing rate, 0 to 32767 = 0 to 100 % *)
    RV_01_SPD_AO AT %QW101 : INT;       (* HR:1 Dryer Feed Rotary Airlock - speed, 0 to 32767 = 0 to 100 % *)
  END_VAR
  VAR
    SP : REAL := 70.0;                  (* exhaust temperature setpoint, C *)
    KP : REAL := -8.0;                  (* % per C; negative: the PID's error is PV - SP *)
    TR : REAL := 10.0;                  (* reset time, s *)
    WARM_C : REAL := 60.0;              (* the feed starts once the exhaust passes this *)
    FEED_PCT : REAL := 70.0;            (* the airlock's speed before the step, % *)
    TIC : PID;                          (* the exhaust temperature controller *)
    FIRE : TON;                         (* the fire command, 3 s after start *)
    AUTO : TON;                         (* the loop in auto, 2 s (light-off) after the fire command *)
    FEED_STEP : TON;                    (* the feed step, 120 s after start *)
    EXHAUST_C : REAL;
    OUT_PCT : REAL;
    FEEDING : BOOL := FALSE;
  END_VAR

  (* 1. The fan and the drum run; the burner is commanded to fire after the fan has started *)
  FAN_01_RUN_DO := TRUE;
  DRY_01_RUN_DO := TRUE;
  FIRE(IN := TRUE, PT := T#3s);
  BRN_01_RUN_DO := FIRE.Q;
  (* 2. PI on the exhaust temperature, in auto once the fire command has run its light-off *)
  AUTO(IN := FIRE.Q, PT := T#2s);
  EXHAUST_C := INT_TO_REAL(TT_01_AI) * 150.0 / 32767.0;
  TIC(AUTO := AUTO.Q, PV := EXHAUST_C, SP := SP, X0 := 0.0,
      KP := KP, TR := TR, TD := 0.0, CYCLE := T#20ms);
  IF AUTO.Q THEN
    OUT_PCT := LIMIT(0.0, TIC.XOUT, 100.0);
  ELSE
    OUT_PCT := 0.0;
  END_IF;
  BRN_01_FR_AO := REAL_TO_INT(OUT_PCT * 32767.0 / 100.0);
  (* 3. The feed: on once the dryer is warm, stepped up 120 s after start *)
  IF EXHAUST_C >= WARM_C THEN
    FEEDING := TRUE;
  END_IF;
  RV_01_RUN_DO := FEEDING;
  FEED_STEP(IN := TRUE, PT := T#120s);
  IF FEED_STEP.Q THEN
    RV_01_SPD_AO := 32767;
  ELSE
    RV_01_SPD_AO := REAL_TO_INT(FEED_PCT * 32767.0 / 100.0);
  END_IF;
END_PROGRAM


CONFIGURATION Config0
  RESOURCE Res0 ON PLC
    TASK task0(INTERVAL := T#20ms, PRIORITY := 0);
    PROGRAM instance0 WITH task0 : grain_dryer;
  END_RESOURCE
END_CONFIGURATION
