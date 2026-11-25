(*
  OpenFactory example PLC program: carton-check-line (scenes/carton-check-line.yaml), the scene
  of PLAN 5.10.
  Target: OpenPLC v3 runtime (IEC 61131-3 Structured Text), talking to the OpenFactory simulator
  as a Modbus TCP Slave Device. Setup: docs/guides/openplc-quickstart.md, then
  docs/guides/carton-check-line.md for this scene.

  Training and demo use only. Not a safety-rated program and not a safety-rated simulation.
  The emergency-stop station in the scene is a plain input, not safety-rated; reading it here is
  ordinary program logic and is not a safety function.

  Sequence of operations
    1. While the e-stop station reads healthy (ES_01_OK_DI), run every belt: the infeed, the
       curve, the incline, the reader belt, the checkweigher and the outfeed. Pressed, stop them
       all and stop the infeed.
    2. Feed cartons once the infeed belt has reported running for RUN_OK_T.
    3. The code reader: a good read of the code CODE_OK marks the carton on its way to the
       checkweigher as read; a no-read, or another code, marks it unread.
    4. On each rising edge of the checkweigher's discharge eye (PE_01_DI) the carton is on the
       platform: reject it if it weighs under MIN_RAW or was not read, then clear the mark.
    5. A rejected carton takes the next of four slots and its own TRAVEL_T timer from the eye to
       the pusher plate, then CYL_01 extends; it retracts as soon as its extended limit is made.
    6. The stack light: red while the station is pressed, amber for AMBER_T after each reject,
       green while the line runs.

  I/O map: Modbus addresses come from the scene's int16_scaled lockfile
  (scenes/carton-check-line.int16_scaled.modbus.yaml) and the exported I/O list CSV. OpenPLC
  places a Slave Device's points from address 100 onward, so a zero-based Modbus address N maps
  to %IX100.N (%IX101.N past 7), %QX100.N (%QX101.N past 7), or %IW100+N.
*)
PROGRAM carton_line
  VAR
    (* Discrete inputs from the simulator (Modbus DI:0..7) *)
    BCR_01_NR_DI AT %IX100.0 : BOOL;    (* DI:0 Carton Code Reader - no read *)
    BCR_01_RD_DI AT %IX100.1 : BOOL;    (* DI:1 Carton Code Reader - good read *)
    CONV_01_RUN_DI AT %IX100.2 : BOOL;  (* DI:2 Infeed Belt Conveyor - running feedback *)
    CYL_01_EXT_DI AT %IX100.3 : BOOL;   (* DI:3 Carton Reject Pusher - extended limit *)
    ES_01_OK_DI AT %IX100.4 : BOOL;     (* DI:4 Line E-Stop Station - healthy (NC), a plain input *)
    ES_01_PB_DI AT %IX100.5 : BOOL;     (* DI:5 Line E-Stop Station - pressed (NO); for display *)
    PE_01_DI AT %IX100.6 : BOOL;        (* DI:6 Checkweigher Discharge Photo Eye *)
    SIM_HEARTBEAT_DI AT %IX100.7 : BOOL; (* DI:7 OpenFactory simulator heartbeat, 1 Hz; not used here *)
    (* Coils to the simulator (Modbus CO:0..11) *)
    CONV_01_RUN_DO AT %QX100.0 : BOOL;  (* CO:0 Infeed Belt Conveyor - run *)
    CONV_02_RUN_DO AT %QX100.1 : BOOL;  (* CO:1 Curve Outfeed Belt Conveyor - run *)
    CONV_03_RUN_DO AT %QX100.2 : BOOL;  (* CO:2 Code Reader Belt Conveyor - run *)
    CONV_04_RUN_DO AT %QX100.3 : BOOL;  (* CO:3 Outfeed Belt Conveyor - run *)
    CRV_01_RUN_DO AT %QX100.4 : BOOL;   (* CO:4 Infeed Curve - run *)
    CW_01_RUN_DO AT %QX100.5 : BOOL;    (* CO:5 Carton Checkweigher - run *)
    CYL_01_EXT_DO AT %QX100.6 : BOOL;   (* CO:6 Carton Reject Pusher - extend *)
    EMT_01_EN_DO AT %QX100.7 : BOOL;    (* CO:7 Carton Infeed Source - enable *)
    INC_01_RUN_DO AT %QX101.0 : BOOL;   (* CO:8 Incline Belt Conveyor - run *)
    SL_01_AMB_DO AT %QX101.1 : BOOL;    (* CO:9 Line Stack Light - amber *)
    SL_01_GRN_DO AT %QX101.2 : BOOL;    (* CO:10 Line Stack Light - green *)
    SL_01_RED_DO AT %QX101.3 : BOOL;    (* CO:11 Line Stack Light - red *)
    (* Input registers (Modbus IR:0..1), 0 to 32767 over each range *)
    BCR_01_CODE_AI AT %IW100 : INT;     (* IR:0 Last code read, 0 to 32767 = the code *)
    CW_01_WT_AI AT %IW101 : INT;        (* IR:1 Checkweigher weight, 0 to 32767 = 0 to 10 kg *)
  END_VAR
  VAR
    CODE_OK : INT := 101;               (* the code a good carton carries *)
    MIN_RAW : INT := 5898;              (* 1.8 kg of 10 kg: the lightest good carton *)
    TRAVEL_T : TIME := T#2300ms;        (* PE_01 to the pusher plate at 0.5 m/s *)
    AMBER_T : TIME := T#2s;
    RUN_OK_T : TIME := T#1s;
    RUN_OK : TON;
    AMBER_TMR : TON;
    READ_RISE : R_TRIG;
    NOREAD_RISE : R_TRIG;
    EYE_RISE : R_TRIG;
    SLOT0_TMR : TON;
    SLOT1_TMR : TON;
    SLOT2_TMR : TON;
    SLOT3_TMR : TON;
    SLOT0 : BOOL;                       (* slot i holds a reject on its way to the pusher *)
    SLOT1 : BOOL;
    SLOT2 : BOOL;
    SLOT3 : BOOL;
    NEXT_SLOT : INT := 0;               (* ring index: the slot the next reject takes *)
    READ_OK : BOOL;                     (* the carton between reader and checkweigher was read *)
    PUSH : BOOL;                        (* pusher extend request, held until the extended limit *)
    AMBER : BOOL;
    HEALTHY : BOOL;
  END_VAR

  (* 1. belts run while the station reads healthy *)
  HEALTHY := ES_01_OK_DI;
  CONV_01_RUN_DO := HEALTHY;
  CRV_01_RUN_DO := HEALTHY;
  CONV_02_RUN_DO := HEALTHY;
  INC_01_RUN_DO := HEALTHY;
  CONV_03_RUN_DO := HEALTHY;
  CW_01_RUN_DO := HEALTHY;
  CONV_04_RUN_DO := HEALTHY;
  (* 2. feed once the infeed belt has run for RUN_OK_T *)
  RUN_OK(IN := HEALTHY AND CONV_01_RUN_DI, PT := RUN_OK_T);
  EMT_01_EN_DO := RUN_OK.Q;
  (* 3. the reader marks the carton on its way *)
  READ_RISE(CLK := BCR_01_RD_DI);
  IF READ_RISE.Q THEN
    READ_OK := BCR_01_CODE_AI = CODE_OK;
  END_IF;
  NOREAD_RISE(CLK := BCR_01_NR_DI);
  IF NOREAD_RISE.Q THEN
    READ_OK := FALSE;
  END_IF;
  (* 4. weigh at the discharge eye; 5. a reject takes the next slot *)
  EYE_RISE(CLK := PE_01_DI);
  IF EYE_RISE.Q THEN
    IF (CW_01_WT_AI < MIN_RAW) OR NOT READ_OK THEN
      IF NEXT_SLOT = 0 THEN SLOT0 := TRUE;
      ELSIF NEXT_SLOT = 1 THEN SLOT1 := TRUE;
      ELSIF NEXT_SLOT = 2 THEN SLOT2 := TRUE;
      ELSE SLOT3 := TRUE;
      END_IF;
      NEXT_SLOT := (NEXT_SLOT + 1) MOD 4;
      AMBER := TRUE;
    END_IF;
    READ_OK := FALSE;
  END_IF;
  SLOT0_TMR(IN := SLOT0, PT := TRAVEL_T);
  IF SLOT0_TMR.Q THEN SLOT0 := FALSE; PUSH := TRUE; END_IF;
  SLOT1_TMR(IN := SLOT1, PT := TRAVEL_T);
  IF SLOT1_TMR.Q THEN SLOT1 := FALSE; PUSH := TRUE; END_IF;
  SLOT2_TMR(IN := SLOT2, PT := TRAVEL_T);
  IF SLOT2_TMR.Q THEN SLOT2 := FALSE; PUSH := TRUE; END_IF;
  SLOT3_TMR(IN := SLOT3, PT := TRAVEL_T);
  IF SLOT3_TMR.Q THEN SLOT3 := FALSE; PUSH := TRUE; END_IF;
  IF CYL_01_EXT_DI THEN PUSH := FALSE; END_IF;
  CYL_01_EXT_DO := PUSH;
  (* 6. the stack light *)
  AMBER_TMR(IN := AMBER, PT := AMBER_T);
  IF AMBER_TMR.Q THEN AMBER := FALSE; END_IF;
  SL_01_RED_DO := NOT HEALTHY;
  SL_01_AMB_DO := AMBER;
  SL_01_GRN_DO := HEALTHY AND CONV_01_RUN_DI;
END_PROGRAM


CONFIGURATION Config0
  RESOURCE Res0 ON PLC
    TASK task0(INTERVAL := T#20ms, PRIORITY := 0);
    PROGRAM instance0 WITH task0 : carton_line;
  END_RESOURCE
END_CONFIGURATION
