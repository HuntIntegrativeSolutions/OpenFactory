(*
  OpenFactory example PLC program: air-heating-coil (scenes/air-heating-coil.yaml), a supply-air
  temperature loop of PLAN 5.8b closed through a hot-water heating coil with OpenPLC's PID block.
  Target: OpenPLC v3 runtime (IEC 61131-3 Structured Text), talking to the OpenFactory simulator
  as a Modbus TCP Slave Device. Setup: docs/guides/openplc-quickstart.md, then
  docs/guides/air-heating-coil.md for this scene.

  Training and demo use only. Not a safety-rated program and not a safety-rated simulation.

  The PID block is the one in OpenPLC's compiler library (matiec lib/pid_st.txt): XOUT := KP *
  (ERROR + ITERM.XOUT / TR + DTERM.XOUT * TD) with ERROR := PV - SP. The error is PV minus SP, so
  a heating loop that opens the hot-water valve on a low temperature needs a negative KP. It has
  no output limit and no anti-windup: LIMIT clamps the output here, and the block is held in
  manual while the fan or the pump is not proven running.

  Sequence of operations
    1. Start the supply fan and the circulation pump; stop the pump on the hot-water tank's low
       level switch (it would run dry).
    2. The outside-air damper opens to 25 % (unoccupied), and to 100 % from 120 s after the
       program starts (occupied): the air flow steps up, the disturbance the loop rejects.
    3. Read the supply air temperature, raw 0 to 32767 for 0 to 60 C.
    4. PI control: the hot-water valve position is KP * (e + sum(e * 0.02 s) / TR) with
       e = temperature - 30 C, limited to 0 to 100 %, written raw 0 to 32767.
    5. While the fan or the pump is not proven running, the PID is held in manual at 0 %.
    6. Hot-water tank: the heater is on below 72 C and off above 76 C.

  I/O map: Modbus addresses come from the scene's int16_scaled lockfile
  (scenes/air-heating-coil.int16_scaled.modbus.yaml) and the exported I/O list CSV. OpenPLC
  places a Slave Device's points from address 100 onward, so a zero-based Modbus address N maps
  to %IX100.N, %QX100.N, %IW100+N, or %QW100+N.
*)
PROGRAM air_heating
  VAR
    (* Discrete inputs from the simulator (Modbus DI:0..5) *)
    DMP_01_ZSC_DI AT %IX100.0 : BOOL;   (* DI:0 Outside Air Damper - closed limit switch *)
    FAN_01_FSL_DI AT %IX100.1 : BOOL;   (* DI:1 Supply Air Fan - airflow switch *)
    FAN_01_RUN_DI AT %IX100.2 : BOOL;   (* DI:2 Supply Air Fan - running feedback *)
    P_01_RUN_DI AT %IX100.3 : BOOL;     (* DI:3 Hot Water Circulation Pump - running feedback *)
    TK_01_LSL_DI AT %IX100.4 : BOOL;    (* DI:4 Hot Water Tank - low level switch (LSL) *)
    SIM_HEARTBEAT_DI AT %IX100.5 : BOOL; (* DI:5 OpenFactory simulator heartbeat, 1 Hz; not used here, watch it for a sim-down watchdog *)
    (* Coils to the simulator (Modbus CO:0..2) *)
    EH_01_ON_DO AT %QX100.0 : BOOL;     (* CO:0 Hot Water Tank Immersion Heater - on command *)
    FAN_01_RUN_DO AT %QX100.1 : BOOL;   (* CO:1 Supply Air Fan - run command *)
    P_01_RUN_DO AT %QX100.2 : BOOL;     (* CO:2 Hot Water Circulation Pump - run command *)
    (* Input registers (Modbus IR:0..4) *)
    DMP_01_ZT_AI AT %IW100 : INT;       (* IR:0 Outside Air Damper - position feedback, 0 to 32767 = 0 to 100 % *)
    DU_01_TT_AI AT %IW101 : INT;        (* IR:1 Supply Air Temperature Transmitter, 0 to 32767 = 0 to 60 C *)
    FAN_01_FT_AI AT %IW102 : INT;       (* IR:2 Supply Air Flow Transmitter, 0 to 32767 = 0 to 5000 m3/h *)
    TK_01_TT_AI AT %IW103 : INT;        (* IR:3 Hot Water Tank Immersion Heater - tank temperature, 0 to 32767 = 0 to 100 C *)
    TV_01_ZT_AI AT %IW104 : INT;        (* IR:4 Heating Coil Hot Water Control Valve - position feedback, 0 to 32767 = 0 to 100 % *)
    (* Holding registers to the simulator (Modbus HR:0..1) *)
    DMP_01_POS_AO AT %QW100 : INT;      (* HR:0 Outside Air Damper - position command, 0 to 32767 = 0 to 100 % *)
    TV_01_POS_AO AT %QW101 : INT;       (* HR:1 Heating Coil Hot Water Control Valve - position command, 0 to 32767 = 0 to 100 % *)
  END_VAR
  VAR
    SP : REAL := 30.0;                  (* supply air temperature setpoint, C *)
    KP : REAL := -4.0;                  (* % per C; negative: the PID's error is PV - SP *)
    TR : REAL := 8.0;                   (* reset time, s *)
    UNOCCUPIED_PCT : REAL := 25.0;      (* outside-air damper before the occupied period, % *)
    HEAT_ON_C : REAL := 72.0;           (* heater on below this *)
    HEAT_OFF_C : REAL := 76.0;          (* heater off above this *)
    TIC : PID;                          (* the temperature controller *)
    OCCUPIED : TON;                     (* the occupied period begins 120 s after start *)
    SUPPLY_C : REAL;
    TANK_C : REAL;
    LOOP_OK : BOOL;
    HEATING : BOOL;
    OUT_PCT : REAL;
    DAMPER_PCT : REAL;
  END_VAR

  (* 1. The fan runs; the pump runs unless the hot-water tank is low *)
  FAN_01_RUN_DO := TRUE;
  P_01_RUN_DO := NOT TK_01_LSL_DI;
  LOOP_OK := FAN_01_RUN_DI AND P_01_RUN_DI AND NOT TK_01_LSL_DI;

  (* 2. The outside-air damper: 25 % unoccupied, 100 % occupied *)
  OCCUPIED(IN := TRUE, PT := T#120s);
  IF OCCUPIED.Q THEN
    DAMPER_PCT := 100.0;
  ELSE
    DAMPER_PCT := UNOCCUPIED_PCT;
  END_IF;
  DMP_01_POS_AO := REAL_TO_INT(DAMPER_PCT * 32767.0 / 100.0);

  (* 3. Supply air temperature in C *)
  SUPPLY_C := INT_TO_REAL(DU_01_TT_AI) * 60.0 / 32767.0;

  (* 4. PI on the supply air temperature; 5. manual at 0 % until the fan and pump are proven *)
  TIC(AUTO := LOOP_OK, PV := SUPPLY_C, SP := SP, X0 := 0.0,
      KP := KP, TR := TR, TD := 0.0, CYCLE := T#20ms);
  IF LOOP_OK THEN
    OUT_PCT := LIMIT(0.0, TIC.XOUT, 100.0);
  ELSE
    OUT_PCT := 0.0;
  END_IF;
  TV_01_POS_AO := REAL_TO_INT(OUT_PCT * 32767.0 / 100.0);

  (* 6. The heater holds the hot water between 72 and 76 C *)
  TANK_C := INT_TO_REAL(TK_01_TT_AI) * 100.0 / 32767.0;
  IF TANK_C < HEAT_ON_C THEN
    HEATING := TRUE;
  ELSIF TANK_C > HEAT_OFF_C THEN
    HEATING := FALSE;
  END_IF;
  EH_01_ON_DO := HEATING;
END_PROGRAM


CONFIGURATION Config0
  RESOURCE Res0 ON PLC
    TASK task0(INTERVAL := T#20ms, PRIORITY := 0);
    PROGRAM instance0 WITH task0 : air_heating;
  END_RESOURCE
END_CONFIGURATION
