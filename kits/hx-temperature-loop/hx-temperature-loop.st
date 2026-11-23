(*
  OpenFactory example PLC program: hx-temperature-loop (scenes/hx-temperature-loop.yaml), a
  temperature loop of PLAN 5.8a closed through a plate heat exchanger with OpenPLC's PID block.
  Target: OpenPLC v3 runtime (IEC 61131-3 Structured Text), talking to the OpenFactory simulator
  as a Modbus TCP Slave Device. Setup: docs/guides/openplc-quickstart.md, then
  docs/guides/hx-temperature-loop.md for this scene.

  Training and demo use only. Not a safety-rated program and not a safety-rated simulation.

  The PID block is the one in OpenPLC's compiler library (matiec lib/pid_st.txt): XOUT := KP *
  (ERROR + ITERM.XOUT / TR + DTERM.XOUT * TD) with ERROR := PV - SP. The error is PV minus SP, so
  a heating loop that opens the hot-water valve on a low temperature needs a negative KP. It has
  no output limit and no anti-windup: LIMIT clamps the output here, and the block is held in
  manual while the pump is not proven running, so it cannot wind up with no hot water to give.

  Sequence of operations
    1. Start the circulation pump and keep it running while the hot-water tank's low level switch
       is off; on low level, stop it (it would run dry) and close the valve.
    2. Read the process water's temperature leaving the exchanger, raw 0 to 32767 for 0 to 100 C.
    3. PI control: the hot-water valve position is KP * (e + sum(e * 0.02 s) / TR) with
       e = temperature - 40 C, limited to 0 to 100 %, written raw 0 to 32767.
    4. While the pump is not proven running, the PID is held in manual at 0 % (no windup).
    5. Hot-water tank: the heater is on below 72 C and off above 76 C.

  I/O map: Modbus addresses come from the scene's int16_scaled lockfile
  (scenes/hx-temperature-loop.int16_scaled.modbus.yaml) and the exported I/O list CSV. OpenPLC
  places a Slave Device's points from address 100 onward, so a zero-based Modbus address N maps
  to %IX100.N, %QX100.N, %IW100+N, or %QW100+N.
*)
PROGRAM hx_temperature
  VAR
    (* Discrete inputs from the simulator (Modbus DI:0..2) *)
    P_01_RUN_DI AT %IX100.0 : BOOL;     (* DI:0 Hot Water Circulation Pump - running feedback *)
    TK_01_LSL_DI AT %IX100.1 : BOOL;    (* DI:1 Hot Water Tank - low level switch (LSL) *)
    SIM_HEARTBEAT_DI AT %IX100.2 : BOOL; (* DI:2 OpenFactory simulator heartbeat, 1 Hz; not used here, watch it for a sim-down watchdog *)
    (* Coils to the simulator (Modbus CO:0..1) *)
    EH_01_ON_DO AT %QX100.0 : BOOL;     (* CO:0 Hot Water Tank Immersion Heater - on command *)
    P_01_RUN_DO AT %QX100.1 : BOOL;     (* CO:1 Hot Water Circulation Pump - run command *)
    (* Input registers (Modbus IR:0..5) *)
    HX_01_FT_AI AT %IW100 : INT;        (* IR:0 Process Water Flow Transmitter, 0 to 32767 = 0 to 3 m3/h *)
    HX_01_TT_AI AT %IW101 : INT;        (* IR:1 Process Water Exchanger Outlet Temperature Transmitter, 0 to 32767 = 0 to 100 C *)
    TK_01_TT_AI AT %IW102 : INT;        (* IR:2 Hot Water Tank Immersion Heater - tank temperature, 0 to 32767 = 0 to 100 C *)
    TK_02_LT_AI AT %IW103 : INT;        (* IR:3 Process Water Buffer Tank - level, 0 to 32767 = 0 to 1.5 m *)
    TK_02_TT_AI AT %IW104 : INT;        (* IR:4 Process Water Buffer Tank - temperature, 0 to 32767 = 0 to 100 C *)
    TV_01_ZT_AI AT %IW105 : INT;        (* IR:5 Hot Water Temperature Control Valve - position feedback, 0 to 32767 = 0 to 100 % *)
    (* Holding registers to the simulator (Modbus HR:0) *)
    TV_01_POS_AO AT %QW100 : INT;       (* HR:0 Hot Water Temperature Control Valve - position command, 0 to 32767 = 0 to 100 % *)
  END_VAR
  VAR
    SP : REAL := 40.0;                  (* outlet temperature setpoint, C *)
    KP : REAL := -2.5;                  (* % per C; negative: the PID's error is PV - SP *)
    TR : REAL := 6.0;                   (* reset time, s *)
    HEAT_ON_C : REAL := 72.0;           (* heater on below this *)
    HEAT_OFF_C : REAL := 76.0;          (* heater off above this *)
    TIC : PID;                          (* the temperature controller *)
    OUTLET_C : REAL;
    TANK_C : REAL;
    LOOP_OK : BOOL;
    HEATING : BOOL;
    OUT_PCT : REAL;
  END_VAR

  (* 1. The pump runs unless the hot-water tank is low *)
  P_01_RUN_DO := NOT TK_01_LSL_DI;
  LOOP_OK := P_01_RUN_DI AND NOT TK_01_LSL_DI;

  (* 2. Outlet temperature in C *)
  OUTLET_C := INT_TO_REAL(HX_01_TT_AI) * 100.0 / 32767.0;

  (* 3. PI on the outlet temperature; 4. manual at 0 % until the pump is proven *)
  TIC(AUTO := LOOP_OK, PV := OUTLET_C, SP := SP, X0 := 0.0,
      KP := KP, TR := TR, TD := 0.0, CYCLE := T#20ms);
  IF LOOP_OK THEN
    OUT_PCT := LIMIT(0.0, TIC.XOUT, 100.0);
  ELSE
    OUT_PCT := 0.0;
  END_IF;
  TV_01_POS_AO := REAL_TO_INT(OUT_PCT * 32767.0 / 100.0);

  (* 5. The heater holds the hot water between 72 and 76 C *)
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
    PROGRAM instance0 WITH task0 : hx_temperature;
  END_RESOURCE
END_CONFIGURATION
