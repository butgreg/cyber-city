(*
  Cyber City water system v0.5 - OpenPLC program (IEC 61131-3 Structured Text)

  One pump station (RTU-100: reservoir T-100, pump P-101, flow FT-101) fills
  two sector tanks (RTU-200: T-200 Tank A west, RTU-300: T-300 Tank B east),
  one tank at a time, by opening that tank's fill valve and running the pump.
  Each tank drains by gravity through its sector supply valve back to T-100.

  Address map: see water/plc/TAG_MAP.md (the single source of truth).
    %IX100.x %IW100-101  <- RTU-100      %QX100.x %QW100  -> RTU-100
    %IX101.x %IW110      <- RTU-200      %QX101.x %QW101  -> RTU-200
    %IX102.x %IW120      <- RTU-300      %QX102.x %QW102  -> RTU-300
    %QW0..%QW26  status for the HMI (Modbus holding registers 0-26)
    %MW0..%MW39  HMI requests and setpoints (Modbus holding registers 1024-1063)

  Task: one cyclic task, 100 ms.
  Values marked GUESS come from the v0.5 design and need commissioning.
*)

(* ---------------------------------------------------------------------- *)
(* Comms watchdog: TRUE while a counter written by the far end keeps changing *)
FUNCTION_BLOCK HeartbeatMonitor
  VAR_INPUT
    Counter : INT;
    Timeout : TIME;
  END_VAR
  VAR_OUTPUT
    Ok : BOOL;
  END_VAR
  VAR
    Last : INT;
    Stale : TON;
  END_VAR

  Stale(IN := (Counter = Last), PT := Timeout);
  Last := Counter;
  Ok := NOT Stale.Q;
END_FUNCTION_BLOCK

(* ---------------------------------------------------------------------- *)
(* One sector tower site, float-only level (Greg's call). Float heights, v0.5 jar
   (GUESS until measured; they are settings, used only for estimates and the HMI):
     LSL-x01  15 mm  service lights / emergency floor
     LSL-x02  45 mm  fill start
     LSH-x01 100 mm  fill stop
     LSHH-x01 115 mm hard trip (opens the fill valve coil through K-x01)
   The two alarms with no float are derived:
     HIGH = LSHH made, or LSH made 20 s after the fill valve closed while the
            sector is drawing water (the level should be falling)
     LOW  = LSL-x02 clear for LowDelayS while the tower is calling for fill *)
FUNCTION_BLOCK SectorTank
  VAR_INPUT
    LslWet : BOOL;          (* LSL-x01, emergency floor *)
    StartWet : BOOL;        (* LSL-x02, 60 mm *)
    StopWet : BOOL;         (* LSH-x01, 103 mm *)
    LshhHealthy : BOOL;     (* LSHH-x01 dry, K-x01 energised *)
    FillPowered : BOOL;     (* XV-x01 coil has power (after K-x01) *)
    FillCommanded : BOOL;   (* what the PLC is asking for XV-x01 *)
    SupplyOpen : BOOL;      (* sector supply valve XV-x02 commanded open *)
    CommsOk : BOOL;
    Enabled : BOOL;         (* operator fill enable *)
    Hand : BOOL;            (* HOA in HAND: K-HAND opens the fill valve in hardware *)
    FillingAlone : BOOL;    (* this tower is the only one filling and the pump is running *)
    Filling : BOOL;         (* this tower's fill valve is commanded and the pump is running *)
    FillTimeoutS : INT;     (* no float change for this long while filling: trip *)
    FlowMlMin : INT;        (* FT-101 *)
    LowDelayS : INT;
    LslMM : INT;            (* float heights, mm above the vessel floor *)
    StartMM : INT;
    StopMM : INT;
    HhMM : INT;
    MlPerMm : REAL;         (* vessel area *)
    Tick1s : BOOL;
    Reset : BOOL;
  END_VAR
  VAR_OUTPUT
    Band : INT;             (* 0 below LSL, 1 LSL-start, 2 start-stop, 3 stop-HH, 4 at HH *)
    LevelEst : INT;         (* mm, representative of the band, for stored volume *)
    FloatFault : BOOL;      (* floats disagree: latched, simple fallback control *)
    Calling : BOOL;         (* tower wants water *)
    BelowStartS : INT;      (* seconds since LSL-x02 went clear (while calling) *)
    HighHigh : BOOL;
    Alarms : WORD;          (* bit 0 HIGH, 1 LOW, 2 EMERG, 3 HH, 4 FLOATS, 5 COMMS, 6 FLOW, 7 VALVE *)
    DemandMlMin : INT;      (* sector demand, timed between floats *)
    TteS : INT;             (* seconds to the emergency floor at that demand, 32767 = n/a *)
    NoProgress : BOOL;      (* latched: filling with no float change for FillTimeoutS (leak trip) *)
    LeakSuspect : BOOL;     (* latched: delivered water went missing (flow mismatch); a pump trip *)
  END_VAR
  VAR
    FloatsBad : TON;
    HhNoStop : TON;
    ValveBad : TON;
    HighTon : TON;
    LastStart : BOOL := TRUE;
    LastStop : BOOL;
    LastLsl : BOOL := TRUE;
    LastHh : BOOL := TRUE;
    Draining : BOOL;
    DrainFrom : INT;        (* 2 = timing from the stop float, 1 = from the start float *)
    DrainSec : INT;
    LowBandMl : REAL;
    FillBandMl : REAL;
    FillVol : REAL;         (* mL delivered since the last float change *)
    FlowMismatch : BOOL;
    Demand : REAL := 150.0; (* GUESS starting estimate, mL/min *)
    Left : REAL;
    NoChangeS : INT;        (* seconds filling since the last float change *)
  END_VAR
  VAR CONSTANT
    MIN_MISMATCH_ML : REAL := 300.0;
  END_VAR

  (* --- float plausibility: a float can't be wet above a dry one ------ *)
  FloatsBad(IN := CommsOk AND ((StopWet AND NOT StartWet)
                            OR (StartWet AND NOT LslWet)),
            PT := T#3s);
  (* HH made with the fill-stop float dry: the stop float failed. LSHH only trips
     briefly before the level falls back, so this one has a short delay *)
  HhNoStop(IN := CommsOk AND (NOT LshhHealthy) AND NOT StopWet, PT := T#500ms);
  IF FloatsBad.Q OR HhNoStop.Q THEN FloatFault := TRUE; END_IF;    (* latched until RESET *)
  IF Reset THEN
    FloatFault := FALSE;
    FlowMismatch := FALSE;
    NoProgress := FALSE;
  END_IF;

  HighHigh := NOT LshhHealthy;
  IF HighHigh THEN Band := 4;
  ELSIF StopWet THEN Band := 3;
  ELSIF StartWet THEN Band := 2;
  ELSIF LslWet THEN Band := 1;
  ELSE Band := 0;
  END_IF;
  LowBandMl := INT_TO_REAL(StartMM - LslMM) * MlPerMm;
  FillBandMl := INT_TO_REAL(StopMM - StartMM) * MlPerMm;
  IF Band = 0 THEN LevelEst := LslMM / 2;
  ELSIF Band = 1 THEN LevelEst := (LslMM + StartMM) / 2;
  ELSIF Band = 2 THEN LevelEst := (StartMM + StopMM) / 2;
  ELSIF Band = 3 THEN LevelEst := (StopMM + HhMM) / 2;
  ELSE LevelEst := HhMM + 5;
  END_IF;

  (* --- fill call ---------------------------------------------------- *)
  IF NOT CommsOk OR NOT Enabled OR HighHigh OR StopWet THEN
    Calling := FALSE;
  ELSIF NOT StartWet AND NOT FloatFault THEN
    Calling := TRUE;
  ELSIF NOT LslWet THEN
    Calling := TRUE;                 (* fallback on a float fault: refill from the low float *)
  END_IF;
  IF Calling AND NOT StartWet THEN
    IF Tick1s AND BelowStartS < 32000 THEN BelowStartS := BelowStartS + 1; END_IF;
  ELSE
    BelowStartS := 0;
  END_IF;

  (* --- demand: time the drain between two floats with no fill ------- *)
  IF FillCommanded OR FillPowered OR NOT CommsOk THEN
    Draining := FALSE;
  ELSIF Tick1s AND Draining AND DrainSec < 32000 THEN
    DrainSec := DrainSec + 1;
  END_IF;
  IF CommsOk AND LastStop AND NOT StopWet THEN          (* drained past the stop float *)
    Draining := NOT FillCommanded AND NOT FillPowered; DrainFrom := 2; DrainSec := 0;
  END_IF;
  IF CommsOk AND LastStart AND NOT StartWet THEN        (* drained past the start float *)
    IF Draining AND DrainFrom = 2 AND DrainSec >= 10 THEN
      Demand := 0.5 * Demand + 0.5 * FillBandMl * 60.0 / INT_TO_REAL(DrainSec);
    END_IF;
    Draining := NOT FillCommanded AND NOT FillPowered; DrainFrom := 1; DrainSec := 0;
  END_IF;
  IF CommsOk AND LastLsl AND NOT LslWet THEN            (* drained past the low float *)
    IF Draining AND DrainFrom = 1 AND DrainSec >= 10 THEN
      Demand := 0.5 * Demand + 0.5 * LowBandMl * 60.0 / INT_TO_REAL(DrainSec);
    END_IF;
    Draining := FALSE;
  END_IF;
  DemandMlMin := REAL_TO_INT(Demand);

  (* --- time to the emergency floor ---------------------------------- *)
  IF NOT CommsOk OR Demand < 20.0 OR NOT SupplyOpen THEN
    TteS := 32767;
  ELSIF NOT LslWet THEN
    TteS := 0;
  ELSIF NOT StartWet THEN
    Left := LowBandMl - Demand * INT_TO_REAL(BelowStartS) / 60.0;
    TteS := REAL_TO_INT(MAX(0.0, Left) / Demand * 60.0);
  ELSE
    TteS := REAL_TO_INT(MIN(32767.0, INT_TO_REAL(LevelEst - LslMM) * MlPerMm / Demand * 60.0));
  END_IF;

  (* --- flow check: delivered water must reach the next float -------- *)
  (* Damage review C1: water that leaves the pump but never reaches the jar is a
     broken fill line. Count delivered flow less the sector's own demand. *)
  IF FillingAlone AND CommsOk THEN
    IF Tick1s THEN FillVol := FillVol + MAX(0.0, INT_TO_REAL(FlowMlMin) - Demand) / 60.0; END_IF;
  ELSE
    FillVol := 0.0;
  END_IF;
  (* fill progress: filling with no float change for FillTimeoutS is a trip, even if
     FT-101 lies or both towers share the flow *)
  IF Filling AND CommsOk THEN
    IF Tick1s AND NoChangeS < 32000 THEN NoChangeS := NoChangeS + 1; END_IF;
  ELSE
    NoChangeS := 0;
  END_IF;
  IF (StartWet <> LastStart) OR (StopWet <> LastStop) OR (LslWet <> LastLsl)
     OR (LshhHealthy <> LastHh) THEN
    FillVol := 0.0;
    NoChangeS := 0;
  END_IF;
  IF NoChangeS >= FillTimeoutS THEN
    NoProgress := TRUE;            (* latched *)
  END_IF;
  (* GUESS: 1.5 x the biggest band between floats, net of the sector's own demand *)
  IF FillVol > MAX(MIN_MISMATCH_ML, 1.5 * MAX(LowBandMl, FillBandMl)) THEN
    FlowMismatch := TRUE;          (* latched *)
  END_IF;
  LastStart := StartWet; LastStop := StopWet; LastLsl := LslWet; LastHh := LshhHealthy;
  LeakSuspect := FlowMismatch;

  (* --- valve feedback (HAND powers the valves in hardware) ----------- *)
  ValveBad(IN := CommsOk AND NOT Hand AND ((FillPowered AND NOT FillCommanded)
                                        OR (FillCommanded AND NOT FillPowered AND LshhHealthy)),
           PT := T#3s);

  (* --- alarms -------------------------------------------------------- *)
  HighTon(IN := CommsOk AND StopWet AND NOT FillCommanded AND SupplyOpen, PT := T#20s);
  Alarms := 16#0000;
  IF CommsOk AND (HighHigh OR HighTon.Q) THEN Alarms := Alarms OR 16#0001; END_IF;
  IF CommsOk AND BelowStartS >= LowDelayS THEN Alarms := Alarms OR 16#0002; END_IF;
  IF CommsOk AND NOT LslWet THEN Alarms := Alarms OR 16#0004; END_IF;
  IF CommsOk AND HighHigh THEN Alarms := Alarms OR 16#0008; END_IF;
  IF FloatFault THEN Alarms := Alarms OR 16#0010; END_IF;
  IF NOT CommsOk THEN Alarms := Alarms OR 16#0020; END_IF;
  IF FlowMismatch OR NoProgress THEN Alarms := Alarms OR 16#0040; END_IF;
  IF ValveBad.Q THEN Alarms := Alarms OR 16#0080; END_IF;
END_FUNCTION_BLOCK

(* ---------------------------------------------------------------------- *)
PROGRAM WaterStation
  VAR
    (* ===== RTU-100 pump station (polled by the Modbus master) ===== *)
    HS101_Hand     AT %IX100.0 : BOOL;
    HS101_Auto     AT %IX100.1 : BOOL;
    HS102_Local    AT %IX100.2 : BOOL;
    K1_ChainOk     AT %IX100.3 : BOOL;   (* E-stop, board-down and LSLL-100 all healthy *)
    YS101_Running  AT %IX100.4 : BOOL;
    XS101_EstopOk  AT %IX100.5 : BOOL;   (* E-stop released and board down *)
    LSL101_Wet     AT %IX100.6 : BOOL;   (* LSL-100 reservoir low float, 38 mm (alarm only) *)
    FD101_Powered  AT %IX100.7 : BOOL;   (* FD: a fill valve has power (hard-wired, diode-OR) *)
    FT101_MlMin    AT %IW100 : INT;
    RTU100_Hb      AT %IW101 : INT;
    P101_Run       AT %QX100.0 : BOOL;
    XA100_Beacon   AT %QX100.1 : BOOL;   (* on while any alarm is active; ACK does not clear it *)
    XA101_Horn     AT %QX100.2 : BOOL;   (* optional buzzer: on while an alarm is unacknowledged *)
    RTU100_Wd      AT %QW100 : INT;

    (* ===== RTU-200 Tank A (west) ===== *)
    LSL201_Wet      AT %IX101.0 : BOOL;   (* emergency floor: service lights *)
    XV201_Powered   AT %IX101.1 : BOOL;
    XV202_Powered   AT %IX101.2 : BOOL;
    LSHH201_Healthy AT %IX101.3 : BOOL;   (* HH float dry, K-201 energised *)
    LSL202_Wet      AT %IX101.4 : BOOL;   (* fill start *)
    LSH201_Wet      AT %IX101.5 : BOOL;   (* fill stop *)
    RTU200_Hb       AT %IW110 : INT;
    XV201_Open      AT %QX101.0 : BOOL;
    XV202_Open      AT %QX101.1 : BOOL;
    RTU200_Wd       AT %QW101 : INT;

    (* ===== RTU-300 Tank B (east) ===== *)
    LSL301_Wet      AT %IX102.0 : BOOL;   (* emergency floor: service lights *)
    XV301_Powered   AT %IX102.1 : BOOL;
    XV302_Powered   AT %IX102.2 : BOOL;
    LSHH301_Healthy AT %IX102.3 : BOOL;   (* HH float dry, K-301 energised *)
    LSL302_Wet      AT %IX102.4 : BOOL;   (* fill start *)
    LSH301_Wet      AT %IX102.5 : BOOL;   (* fill stop *)
    RTU300_Hb       AT %IW120 : INT;
    XV301_Open      AT %QX102.0 : BOOL;
    XV302_Open      AT %QX102.1 : BOOL;
    RTU300_Wd       AT %QW102 : INT;

    (* ===== Status for the HMI (holding registers 0-26) ===== *)
    S_Heartbeat   AT %QW0 : INT;
    S_Mode        AT %QW1 : INT;    (* 0 OFF, 1 AUTO, 2 MANUAL *)
    S_Local       AT %QW2 : INT;
    S_PumpState   AT %QW3 : INT;    (* 0 stopped, 1 starting, 2 running, 3 failed *)
    S_Alarms1     AT %QW4 : WORD;   (* Tank A bits 0-7, Tank B bits 8-15 *)
    S_Alarms2     AT %QW5 : WORD;   (* station alarms *)
    S_Unack1      AT %QW6 : WORD;
    S_Unack2      AT %QW7 : WORD;
    S_Interlocks  AT %QW8 : WORD;
    S_FillTarget  AT %QW9 : INT;    (* 0 none, 1 A, 2 B, 3 both *)
    S_BandA       AT %QW10 : INT;   (* 0 below LSL, 1 LSL-start, 2 start-stop, 3 stop-HH, 4 HH; frozen by VENDOR_TEST *)
    S_BandB       AT %QW11 : INT;
    S_ResState    AT %QW12 : INT;   (* 0 OK, 1 LOW, 2 LOW-LOW, 3 unknown (no comms) *)
    S_Flow        AT %QW13 : INT;
    S_Stored      AT %QW14 : INT;   (* mL stored in both towers *)
    S_TteA        AT %QW15 : INT;   (* s *)
    S_TteB        AT %QW16 : INT;
    S_DemandA     AT %QW17 : INT;   (* mL/min *)
    S_DemandB     AT %QW18 : INT;
    S_Starts      AT %QW19 : INT;
    S_RunMin      AT %QW20 : INT;
    S_TimerS      AT %QW21 : INT;
    S_Comms       AT %QW22 : WORD;  (* bit 0 RTU-100, 1 RTU-200, 2 RTU-300, 3 HMI *)
    S_FloatFault  AT %QW23 : WORD;  (* bit 0 Tank A floats disagree, bit 1 Tank B *)
    S_FillTimeS   AT %QW24 : INT;
    S_SafeToLift  AT %QW26 : INT;   (* 1 = pump stopped, fill valves shut, both towers below the low float *)
    S_Floats      AT %QW25 : WORD;  (* HMI-facing tower inputs, frozen by VENDOR_TEST:
                                       A bits 0-5 = LSL-x01, fill powered, supply powered,
                                       LSHH healthy, LSL-x02, LSH-x01; B bits 8-13 *)

    (* ===== HMI requests and setpoints (holding registers 1024-1063) ===== *)
    H_Heartbeat   AT %MW0 : INT;
    H_ModeReq     AT %MW1 : INT;
    H_ManualPump  AT %MW2 : INT;
    H_ManualFillA AT %MW3 : INT;
    H_ManualFillB AT %MW4 : INT;
    H_Ack         AT %MW5 : INT;    (* pulse: write 1, the PLC clears it *)
    H_Reset       AT %MW6 : INT;    (* pulse *)
    H_FillEnA     AT %MW7 : INT;
    H_FillEnB     AT %MW8 : INT;
    H_Priority    AT %MW9 : INT;    (* 1 = Tank A first, 2 = Tank B first *)
    H_VendorTest  AT %MW10 : INT;   (* DELIBERATE WEAKNESS for scenario 3: 1 Tank A, 2 Tank B *)
    H_SupplyA     AT %MW11 : INT;
    H_SupplyB     AT %MW12 : INT;
    SP_MinRunS    AT %MW20 : INT;
    SP_MinOffS    AT %MW21 : INT;
    SP_MaxFillS   AT %MW22 : INT;   (* swap towers after this long if the other is waiting *)
    SP_NoFlow     AT %MW23 : INT;   (* mL/min the pump must reach within 2 s *)
    SP_ShareS     AT %MW24 : INT;   (* waiting tower below fill start this long: fill both *)
    SP_LowS       AT %MW25 : INT;   (* LOW alarm: below fill start this long while calling *)
    (* Float heights and vessel size: they do not change control (the floats do that),
       only the estimates and the HMI drawing. Set them to the measured jar. *)
    SP_LslMM      AT %MW26 : INT;
    SP_StartMM    AT %MW27 : INT;
    SP_StopMM     AT %MW28 : INT;
    SP_HhMM       AT %MW29 : INT;
    SP_MlPerMmX100 AT %MW30 : INT;  (* vessel area: mL per mm x 100 *)
    SP_FillTimeoutS AT %MW31 : INT; (* no float change while filling for this long: leak trip *)
    (* %MW32-38 spare *)
    SP_InitMark   AT %MW39 : INT;

    (* ===== internal ===== *)
    Shadow : ARRAY[0..39] OF INT;   (* accepted values of %MW0-39 *)
    Init : BOOL := TRUE;
    i : INT;
    SpOk : BOOL;
    TickTimer : TON;
    Tick1s : BOOL;
    Hb100 : HeartbeatMonitor;
    Hb200 : HeartbeatMonitor;
    Hb300 : HeartbeatMonitor;
    HbHmi : HeartbeatMonitor;
    HmiWasOk : BOOL := TRUE;
    TankA : SectorTank;
    TankB : SectorTank;
    Mode : INT;
    Local : BOOL;
    Hand : BOOL;
    (* fill selection *)
    Target : INT;        (* 0 none, 1 A, 2 B *)
    Share : BOOL;
    FillSec : INT;
    ReqA : BOOL;
    ReqB : BOOL;
    ReqPump : BOOL;
    (* sequencer *)
    CmdA : BOOL;
    CmdB : BOOL;
    CmdPump : BOOL;
    OpenA1s : TON;
    OpenB1s : TON;
    PumpOff1s : TON;
    OkA : BOOL;
    OkB : BOOL;
    SinceChangeS : INT := 9999;
    LastCmdPump : BOOL;
    (* pump supervision *)
    FailStart : TON;
    NoFlow : TON;
    NoValve : TON;
    Uncommanded : TON;
    PumpFailed : BOOL;
    NoFlowTrip : BOOL;
    NoValveTrip : BOOL;
    ResLlStop : BOOL;
    ResLow : TON;
    ResFloatBad : TON;
    Stored : REAL;
    RunSecs : DINT;
    FrozenA : INT;
    FrozenB : INT;
    FloatsA : WORD;
    FloatsB : WORD;
    FrozenFA : WORD;
    FrozenFB : WORD;
    Hmi1 : WORD;
    FrozenSet : BOOL;
    Act1 : WORD;
    Act2 : WORD;
    Prev1 : WORD;
    Prev2 : WORD;
    Ilk : WORD;
    PumpPermit : BOOL;
    (* damage review fixes *)
    FillTimeoutTrip : BOOL;
    LeakTrip : BOOL;
    ResLowTrip : BOOL;
    K1Trip : BOOL;
    LastK1 : BOOL;
    LocalReset : BOOL;
    ResetAll : BOOL;
  END_VAR
  VAR CONSTANT
  END_VAR

  (* ================= first scan: default setpoints ================= *)
  IF Init THEN
    Init := FALSE;
    IF SP_InitMark <> 12345 THEN
      H_ModeReq := 1;  H_FillEnA := 1;  H_FillEnB := 1;  H_Priority := 2;
      H_SupplyA := 1;  H_SupplyB := 1;  H_VendorTest := 0;
      SP_MinRunS := 10; SP_MinOffS := 10; SP_MaxFillS := 180;
      SP_NoFlow := 400;   (* mL/min; GUESS: calibrate FT-101 *)
      SP_ShareS := 60;    (* about 60 -> 41 mm at 250 mL/min: the fire reserve *)
      SP_LowS := 90;
      (* v0.5 screw-lid jar, 95 mm ID: GUESS until Greg measures it *)
      SP_LslMM := 15; SP_StartMM := 45; SP_StopMM := 100; SP_HhMM := 115; SP_MlPerMmX100 := 710;
      SP_InitMark := 12345;
    END_IF;
    IF SP_FillTimeoutS < 30 OR SP_FillTimeoutS > 900 THEN
      SP_FillTimeoutS := 120;   (* GUESS: twice the slowest band at the measured fill flow *)
    END_IF;
    H_ManualPump := 0; H_ManualFillA := 0; H_ManualFillB := 0; H_Ack := 0; H_Reset := 0;
    Shadow[1] := H_ModeReq;   Shadow[2] := 0; Shadow[3] := 0; Shadow[4] := 0;
    Shadow[7] := H_FillEnA;   Shadow[8] := H_FillEnB; Shadow[9] := H_Priority;
    Shadow[10] := H_VendorTest; Shadow[11] := H_SupplyA; Shadow[12] := H_SupplyB;
    Shadow[20] := SP_MinRunS; Shadow[21] := SP_MinOffS; Shadow[22] := SP_MaxFillS; Shadow[23] := SP_NoFlow; Shadow[24] := SP_ShareS; Shadow[25] := SP_LowS;
    Shadow[26] := SP_LslMM; Shadow[27] := SP_StartMM; Shadow[28] := SP_StopMM; Shadow[29] := SP_HhMM; Shadow[30] := SP_MlPerMmX100;
    Shadow[31] := SP_FillTimeoutS;
  END_IF;

  (* ================= 1 s tick ================= *)
  (* 900 ms + the one scan the timer spends resetting = 1 s at the 100 ms task *)
  TickTimer(IN := NOT TickTimer.Q, PT := T#900ms);
  Tick1s := TickTimer.Q;

  (* ================= communications ================= *)
  Hb100(Counter := RTU100_Hb, Timeout := T#2s);
  Hb200(Counter := RTU200_Hb, Timeout := T#3s);
  Hb300(Counter := RTU300_Hb, Timeout := T#3s);
  HbHmi(Counter := H_Heartbeat, Timeout := T#5s);
  (* watchdogs the RTUs use for their own failsafe *)
  RTU100_Wd := (RTU100_Wd + 1) MOD 30000;
  RTU200_Wd := RTU100_Wd;
  RTU300_Wd := RTU100_Wd;

  (* ================= mode ================= *)
  Hand := Hb100.Ok AND HS101_Hand;
  Local := Hb100.Ok AND (HS102_Local OR NOT HS101_Auto);
  IF NOT Hb100.Ok OR (NOT HS101_Hand AND NOT HS101_Auto) THEN
    Mode := 0;
  ELSIF Hand THEN
    Mode := 2;                       (* hard-wired HAND, PLC only manages the valves *)
  ELSIF HS102_Local THEN
    Mode := 1;                       (* local automatic: HMI is view-only *)
  ELSE
    Mode := H_ModeReq;
  END_IF;

  (* HMI lost: automatic carries on; an unsupervised remote MANUAL drops to AUTO *)
  IF HmiWasOk AND NOT HbHmi.Ok AND H_ModeReq = 2 THEN
    H_ModeReq := 1;
    H_ManualPump := 0; H_ManualFillA := 0; H_ManualFillB := 0;
    Shadow[1] := 1; Shadow[2] := 0; Shadow[3] := 0; Shadow[4] := 0;
  END_IF;
  HmiWasOk := HbHmi.Ok;

  (* ================= accept or refuse HMI writes ================= *)
  IF Local THEN
    (* LOCAL: put every remote request back as it was, and ignore remote ACK and RESET.
       Only the HMI heartbeat is accepted. *)
    H_Ack := 0; H_Reset := 0;
    H_ModeReq := Shadow[1]; H_ManualPump := Shadow[2]; H_ManualFillA := Shadow[3]; H_ManualFillB := Shadow[4];
    H_FillEnA := Shadow[7]; H_FillEnB := Shadow[8]; H_Priority := Shadow[9]; H_VendorTest := Shadow[10];
    H_SupplyA := Shadow[11]; H_SupplyB := Shadow[12];
    SP_MinRunS := Shadow[20]; SP_MinOffS := Shadow[21]; SP_MaxFillS := Shadow[22]; SP_NoFlow := Shadow[23]; SP_ShareS := Shadow[24]; SP_LowS := Shadow[25];
    SP_LslMM := Shadow[26]; SP_StartMM := Shadow[27]; SP_StopMM := Shadow[28]; SP_HhMM := Shadow[29]; SP_MlPerMmX100 := Shadow[30];
    SP_FillTimeoutS := Shadow[31];
  ELSE
    SpOk := (H_ModeReq >= 0) AND (H_ModeReq <= 2)
        AND (H_Priority = 1 OR H_Priority = 2)
        AND (H_VendorTest >= 0) AND (H_VendorTest <= 2)
        (* damage review M8: a network write can no longer remove pump protection *)
        AND (SP_MinRunS >= 5) AND (SP_MinRunS <= 600) AND (SP_MinOffS >= 5) AND (SP_MinOffS <= 600)
        AND (SP_MaxFillS >= 30) AND (SP_MaxFillS <= 1800)
        AND (SP_NoFlow >= 100) AND (SP_NoFlow <= 1500)
        AND (SP_FillTimeoutS >= 30) AND (SP_FillTimeoutS <= 900)
        AND (SP_ShareS >= 0) AND (SP_ShareS <= 1800) AND (SP_LowS >= 10) AND (SP_LowS <= 1800)
        AND (SP_LslMM > 0) AND (SP_LslMM < SP_StartMM) AND (SP_StartMM < SP_StopMM)
        AND (SP_StopMM < SP_HhMM) AND (SP_HhMM <= 300)
        AND (SP_MlPerMmX100 >= 100) AND (SP_MlPerMmX100 <= 10000);
    IF SpOk THEN
      Shadow[1] := H_ModeReq; Shadow[2] := H_ManualPump; Shadow[3] := H_ManualFillA; Shadow[4] := H_ManualFillB;
      Shadow[7] := H_FillEnA; Shadow[8] := H_FillEnB; Shadow[9] := H_Priority; Shadow[10] := H_VendorTest;
      Shadow[11] := H_SupplyA; Shadow[12] := H_SupplyB;
      Shadow[20] := SP_MinRunS; Shadow[21] := SP_MinOffS; Shadow[22] := SP_MaxFillS; Shadow[23] := SP_NoFlow; Shadow[24] := SP_ShareS; Shadow[25] := SP_LowS;
    Shadow[26] := SP_LslMM; Shadow[27] := SP_StartMM; Shadow[28] := SP_StopMM; Shadow[29] := SP_HhMM; Shadow[30] := SP_MlPerMmX100;
      Shadow[31] := SP_FillTimeoutS;
    ELSE
      (* refused: put the last accepted values back *)
      H_ModeReq := Shadow[1]; H_Priority := Shadow[9];
      SP_MinRunS := Shadow[20]; SP_MinOffS := Shadow[21]; SP_MaxFillS := Shadow[22]; SP_NoFlow := Shadow[23]; SP_ShareS := Shadow[24]; SP_LowS := Shadow[25];
    SP_LslMM := Shadow[26]; SP_StartMM := Shadow[27]; SP_StopMM := Shadow[28]; SP_HhMM := Shadow[29]; SP_MlPerMmX100 := Shadow[30];
      SP_FillTimeoutS := Shadow[31];
    END_IF;
  END_IF;

  (* Latched trips reset from the HMI (RESET) or locally by turning Hand-Off-Auto to OFF,
     which also works in LOCAL, where remote RESET is ignored *)
  LocalReset := Hb100.Ok AND NOT HS101_Hand AND NOT HS101_Auto;
  ResetAll := (H_Reset <> 0) OR LocalReset;

  (* ================= tanks ================= *)
  TankA(LslWet := LSL201_Wet, StartWet := LSL202_Wet, StopWet := LSH201_Wet,
        LshhHealthy := LSHH201_Healthy, FillPowered := XV201_Powered, FillCommanded := CmdA,
        SupplyOpen := XV202_Open, CommsOk := Hb200.Ok, Enabled := (H_FillEnA <> 0), Hand := Hand,
        FillingAlone := CmdA AND NOT CmdB AND YS101_Running, FlowMlMin := FT101_MlMin,
        Filling := CmdA AND YS101_Running, FillTimeoutS := SP_FillTimeoutS,
        LowDelayS := SP_LowS, LslMM := SP_LslMM, StartMM := SP_StartMM, StopMM := SP_StopMM,
        HhMM := SP_HhMM, MlPerMm := INT_TO_REAL(SP_MlPerMmX100) / 100.0,
        Tick1s := Tick1s, Reset := ResetAll);
  TankB(LslWet := LSL301_Wet, StartWet := LSL302_Wet, StopWet := LSH301_Wet,
        LshhHealthy := LSHH301_Healthy, FillPowered := XV301_Powered, FillCommanded := CmdB,
        SupplyOpen := XV302_Open, CommsOk := Hb300.Ok, Enabled := (H_FillEnB <> 0), Hand := Hand,
        FillingAlone := CmdB AND NOT CmdA AND YS101_Running, FlowMlMin := FT101_MlMin,
        Filling := CmdB AND YS101_Running, FillTimeoutS := SP_FillTimeoutS,
        LowDelayS := SP_LowS, LslMM := SP_LslMM, StartMM := SP_StartMM, StopMM := SP_StopMM,
        HhMM := SP_HhMM, MlPerMm := INT_TO_REAL(SP_MlPerMmX100) / 100.0,
        Tick1s := Tick1s, Reset := ResetAll);

  (* ================= reservoir (floats only since v0.4) ================= *)
  (* LSLL-100 sits in the K1 chain; the chain is open with the E-stop released
     and the board down only when LSLL-100 is dry *)
  ResLlStop := Hb100.Ok AND XS101_EstopOk AND NOT K1_ChainOk;
  (* Both towers at their overflow still leave about 41 mm in T-100, so a dry
     LSL-100 (38 mm) means water has left the loop: a leak *)
  ResLow(IN := Hb100.Ok AND NOT LSL101_Wet, PT := T#3s);
  ResFloatBad(IN := Hb100.Ok AND LSL101_Wet AND ResLlStop, PT := T#3s);
  Stored := INT_TO_REAL(TankA.LevelEst + TankB.LevelEst) * INT_TO_REAL(SP_MlPerMmX100) / 100.0;

  (* ================= what to fill ================= *)
  IF Mode = 1 AND NOT Hand THEN
    (* AUTO.  (In HAND, K-HAND opens both fill valves in hardware; the PLC stands back.) *)
    IF Target = 1 AND NOT TankA.Calling THEN Target := 0; END_IF;
    IF Target = 2 AND NOT TankB.Calling THEN Target := 0; END_IF;
    IF Target = 0 THEN
      FillSec := 0;
      IF TankA.Calling AND TankB.Calling THEN
        Target := H_Priority;
      ELSIF TankA.Calling THEN
        Target := 1;
      ELSIF TankB.Calling THEN
        Target := 2;
      END_IF;
    ELSIF Tick1s THEN
      FillSec := FillSec + 1;
    END_IF;
    (* long fill while the other tank waits: swap (make before break) *)
    IF FillSec >= SP_MaxFillS THEN
      IF Target = 1 AND TankB.Calling THEN Target := 2; FillSec := 0;
      ELSIF Target = 2 AND TankA.Calling THEN Target := 1; FillSec := 0;
      END_IF;
    END_IF;
    (* waiting tank in its fire reserve: open both and share the flow *)
    Share := TankA.Calling AND TankB.Calling
             AND ((Target = 1 AND TankB.BelowStartS >= SP_ShareS)
               OR (Target = 2 AND TankA.BelowStartS >= SP_ShareS)
               OR (Share AND (TankA.BelowStartS > 0 OR TankB.BelowStartS > 0)));
    ReqA := (Target = 1) OR (Share AND TankA.Calling);
    ReqB := (Target = 2) OR (Share AND TankB.Calling);
    ReqPump := ReqA OR ReqB;
  ELSIF Mode = 2 AND NOT Hand THEN
    (* remote MANUAL from the HMI *)
    Target := 0; Share := FALSE; FillSec := 0;
    (* damage review H2: a manual fill ends at the fill-stop float, not at the HH trip,
       and needs a fresh command to fill again *)
    IF Hb200.Ok AND LSH201_Wet AND H_ManualFillA <> 0 THEN H_ManualFillA := 0; Shadow[3] := 0; END_IF;
    IF Hb300.Ok AND LSH301_Wet AND H_ManualFillB <> 0 THEN H_ManualFillB := 0; Shadow[4] := 0; END_IF;
    ReqA := (H_ManualFillA <> 0) AND Hb200.Ok AND NOT TankA.HighHigh AND NOT LSH201_Wet;
    ReqB := (H_ManualFillB <> 0) AND Hb300.Ok AND NOT TankB.HighHigh AND NOT LSH301_Wet;
    ReqPump := (H_ManualPump <> 0);
  ELSE
    Target := 0; Share := FALSE; FillSec := 0;
    ReqA := FALSE; ReqB := FALSE; ReqPump := FALSE;
  END_IF;
  (* a tank at high-high never gets its valve, in any mode *)
  ReqA := ReqA AND NOT TankA.HighHigh AND Hb200.Ok;
  ReqB := ReqB AND NOT TankB.HighHigh AND Hb300.Ok;

  (* ================= pump permissives and trips ================= *)
  IF Tick1s AND SinceChangeS < 9999 THEN SinceChangeS := SinceChangeS + 1; END_IF;
  (* no bypass since v0.4: the pump must see flow within 2 s, every time *)
  FailStart(IN := CmdPump AND NOT YS101_Running AND HS101_Auto AND Hb100.Ok, PT := T#3s);
  NoFlow(IN := CmdPump AND YS101_Running AND (FT101_MlMin < SP_NoFlow), PT := T#2s);
  NoValve(IN := YS101_Running AND Hb100.Ok AND NOT FD101_Powered, PT := T#2s);
  Uncommanded(IN := Hb100.Ok AND HS101_Auto AND YS101_Running AND NOT CmdPump, PT := T#5s);
  IF FailStart.Q THEN PumpFailed := TRUE; END_IF;
  IF NoFlow.Q THEN NoFlowTrip := TRUE; END_IF;
  IF NoValve.Q AND NOT Hand THEN NoValveTrip := TRUE; END_IF;
  (* damage review C1: a leak stops the pump instead of only raising an alarm *)
  FillTimeoutTrip := TankA.NoProgress OR TankB.NoProgress;
  IF TankA.LeakSuspect OR TankB.LeakSuspect THEN LeakTrip := TRUE; END_IF;
  IF ResLow.Q THEN ResLowTrip := TRUE; END_IF;
  (* damage review H1: once the K1 chain (E-stop, board-down, LSLL) drops, AUTO does not
     restart the pump by itself when it closes again *)
  IF Hb100.Ok THEN
    IF LastK1 AND NOT K1_ChainOk THEN K1Trip := TRUE; END_IF;
    LastK1 := K1_ChainOk;
  END_IF;
  IF ResetAll THEN
    PumpFailed := FALSE; NoFlowTrip := FALSE; NoValveTrip := FALSE;
    LeakTrip := FALSE; ResLowTrip := FALSE; K1Trip := FALSE;
  END_IF;

  OkA := OpenA1s.Q AND XV201_Powered AND FD101_Powered;
  OkB := OpenB1s.Q AND XV301_Powered AND FD101_Powered;
  Ilk := 16#0000;
  IF NOT K1_ChainOk THEN Ilk := Ilk OR 16#0001; END_IF;
  IF ResLlStop THEN Ilk := Ilk OR 16#0002; END_IF;
  IF PumpFailed OR NoFlowTrip OR NoValveTrip OR FillTimeoutTrip OR LeakTrip OR ResLowTrip OR K1Trip THEN
    Ilk := Ilk OR 16#0004;
  END_IF;
  IF NOT OkA AND NOT OkB THEN Ilk := Ilk OR 16#0008; END_IF;
  IF NOT CmdPump AND SinceChangeS < SP_MinOffS THEN Ilk := Ilk OR 16#0010; END_IF;
  IF NOT Hb100.Ok THEN Ilk := Ilk OR 16#0020; END_IF;
  IF NOT HS101_Auto THEN Ilk := Ilk OR 16#0040; END_IF;
  (* everything except "no valve open yet" and the min-off timer stops a running pump *)
  PumpPermit := (Ilk AND 16#0067) = 16#0000;

  (* ================= valve and pump sequencing ================= *)
  (* an automatic stop waits for the min run time: keep the valves as they are,
     except for a tower already at its fill-stop float (the jar fills ~2 mm/s, so
     LSHH is only ~8 s above fill stop) *)
  IF CmdPump AND Mode = 1 AND PumpPermit AND SinceChangeS < SP_MinRunS AND NOT ReqPump THEN
    ReqA := CmdA AND NOT TankA.HighHigh AND NOT LSH201_Wet AND Hb200.Ok;
    ReqB := CmdB AND NOT TankB.HighHigh AND NOT LSH301_Wet AND Hb300.Ok;
    ReqPump := ReqA OR ReqB;
  END_IF;
  (* stop: pump off first, the valves close 1 s later *)
  IF CmdPump AND (NOT ReqPump OR NOT PumpPermit) THEN
    CmdPump := FALSE;
  END_IF;
  (* a valve that must close while the pump runs needs another open valve,
     otherwise the pump stops first *)
  IF CmdPump AND CmdA AND NOT ReqA AND NOT ReqB THEN CmdPump := FALSE; END_IF;
  IF CmdPump AND CmdB AND NOT ReqB AND NOT ReqA THEN CmdPump := FALSE; END_IF;
  PumpOff1s(IN := NOT CmdPump AND NOT YS101_Running, PT := T#1s);
  (* open on request; close when the pump has stopped for 1 s, or the other valve is proven open *)
  IF ReqA THEN
    CmdA := TRUE;
  ELSIF CmdA AND (PumpOff1s.Q OR ((CmdPump OR YS101_Running) AND OkB)) THEN
    CmdA := FALSE;
  END_IF;
  IF ReqB THEN
    CmdB := TRUE;
  ELSIF CmdB AND (PumpOff1s.Q OR ((CmdPump OR YS101_Running) AND OkA)) THEN
    CmdB := FALSE;
  END_IF;
  (* HH and comms override the sequence at once *)
  IF TankA.HighHigh OR NOT Hb200.Ok THEN CmdA := FALSE; END_IF;
  IF TankB.HighHigh OR NOT Hb300.Ok THEN CmdB := FALSE; END_IF;
  OpenA1s(IN := CmdA, PT := T#1s);
  OpenB1s(IN := CmdB, PT := T#1s);
  OkA := OpenA1s.Q AND XV201_Powered AND FD101_Powered;
  OkB := OpenB1s.Q AND XV301_Powered AND FD101_Powered;
  (* start: a valve proven open for 1 s, then the pump *)
  (* the proven-open valve must also still be wanted, or a MANUAL stop at a float would
     restart the pump in the same scan *)
  IF NOT CmdPump AND ReqPump AND PumpPermit AND ((OkA AND ReqA) OR (OkB AND ReqB))
     AND SinceChangeS >= SP_MinOffS THEN
    CmdPump := TRUE;
  END_IF;
  IF CmdPump <> LastCmdPump THEN
    SinceChangeS := 0;
    IF CmdPump THEN S_Starts := (S_Starts + 1) MOD 30000; END_IF;
  END_IF;
  LastCmdPump := CmdPump;

  (* ================= outputs to the RTUs ================= *)
  P101_Run := CmdPump;
  XV201_Open := CmdA;
  XV301_Open := CmdB;
  XV202_Open := (H_SupplyA <> 0);
  XV302_Open := (H_SupplyB <> 0);

  (* ================= alarms ================= *)
  Act1 := TankA.Alarms OR SHL(TankB.Alarms, 8);
  (* DELIBERATE WEAKNESS (scenario 3): the vendor test mode hides that tower's LOW
     alarm from the HMI. The beacon below still uses the real alarms. *)
  Hmi1 := Act1;
  IF H_VendorTest = 1 THEN Hmi1 := Hmi1 AND 16#FFFD; END_IF;
  IF H_VendorTest = 2 THEN Hmi1 := Hmi1 AND 16#FDFF; END_IF;
  Act2 := 16#0000;
  IF ResLow.Q THEN Act2 := Act2 OR 16#0001; END_IF;       (* LSL-100 dry: water missing *)
  IF ResLlStop THEN Act2 := Act2 OR 16#0002; END_IF;      (* LSLL-100 tripped the pump *)
  IF ResFloatBad.Q THEN Act2 := Act2 OR 16#0004; END_IF;  (* LSLL dry but LSL wet *)
  IF Hb100.Ok AND NOT XS101_EstopOk THEN Act2 := Act2 OR 16#0010; END_IF;
  IF PumpFailed THEN Act2 := Act2 OR 16#0020; END_IF;
  IF NoFlowTrip THEN Act2 := Act2 OR 16#0040; END_IF;
  IF NoValveTrip THEN Act2 := Act2 OR 16#0080; END_IF;
  IF Uncommanded.Q THEN Act2 := Act2 OR 16#0100; END_IF;
  IF NOT Hb100.Ok THEN Act2 := Act2 OR 16#0200; END_IF;
  IF NOT HbHmi.Ok THEN Act2 := Act2 OR 16#0400; END_IF;
  IF FillTimeoutTrip THEN Act2 := Act2 OR 16#0800; END_IF;  (* filling, no float change: leak trip *)
  IF LeakTrip THEN Act2 := Act2 OR 16#1000; END_IF;         (* delivered water missing: leak trip *)
  IF ResLowTrip THEN Act2 := Act2 OR 16#2000; END_IF;       (* LSL-100 dry: pump tripped *)
  IF K1Trip THEN Act2 := Act2 OR 16#4000; END_IF;           (* K1 chain dropped: RESET or HOA OFF *)
  (* a newly active alarm is unacknowledged until ACK *)
  S_Unack1 := S_Unack1 OR (Hmi1 AND NOT Prev1);
  S_Unack2 := S_Unack2 OR (Act2 AND NOT Prev2);
  Prev1 := Hmi1;
  Prev2 := Act2;
  IF H_Ack <> 0 THEN
    S_Unack1 := 16#0000;
    S_Unack2 := 16#0000;
  END_IF;
  H_Ack := 0;
  H_Reset := 0;
  (* Greg's scenario 3 pick: the beacon stays on while any alarm condition is
     present; ACK only silences the horn *)
  XA100_Beacon := (Act1 <> 16#0000) OR (Act2 <> 16#0000);
  XA101_Horn := (S_Unack1 <> 16#0000) OR (S_Unack2 <> 16#0000);

  (* ================= status for the HMI ================= *)
  IF Tick1s AND YS101_Running THEN RunSecs := RunSecs + 1; END_IF;
  S_Heartbeat := (S_Heartbeat + 1) MOD 30000;
  S_Mode := Mode;
  IF Local THEN S_Local := 1; ELSE S_Local := 0; END_IF;
  IF PumpFailed OR NoFlowTrip OR NoValveTrip OR FillTimeoutTrip OR LeakTrip OR ResLowTrip OR K1Trip THEN
    S_PumpState := 3;
  ELSIF YS101_Running THEN
    S_PumpState := 2;
  ELSIF CmdPump THEN
    S_PumpState := 1;
  ELSE
    S_PumpState := 0;
  END_IF;
  S_Alarms1 := Hmi1;
  S_Alarms2 := Act2;
  S_Interlocks := Ilk;
  S_FillTarget := 0;
  IF CmdA THEN S_FillTarget := S_FillTarget + 1; END_IF;
  IF CmdB THEN S_FillTarget := S_FillTarget + 2; END_IF;
  (* vendor test: the HMI sees that tower's level frozen; control does not *)
  IF H_VendorTest <> 0 THEN
    IF NOT FrozenSet THEN FrozenA := TankA.Band; FrozenB := TankB.Band; FrozenSet := TRUE; END_IF;
  ELSE
    FrozenSet := FALSE;
  END_IF;
  FloatsA := 16#0000;
  IF LSL201_Wet THEN FloatsA := FloatsA OR 16#0001; END_IF;
  IF XV201_Powered THEN FloatsA := FloatsA OR 16#0002; END_IF;
  IF XV202_Powered THEN FloatsA := FloatsA OR 16#0004; END_IF;
  IF LSHH201_Healthy THEN FloatsA := FloatsA OR 16#0008; END_IF;
  IF LSL202_Wet THEN FloatsA := FloatsA OR 16#0010; END_IF;
  IF LSH201_Wet THEN FloatsA := FloatsA OR 16#0020; END_IF;
  FloatsB := 16#0000;
  IF LSL301_Wet THEN FloatsB := FloatsB OR 16#0001; END_IF;
  IF XV301_Powered THEN FloatsB := FloatsB OR 16#0002; END_IF;
  IF XV302_Powered THEN FloatsB := FloatsB OR 16#0004; END_IF;
  IF LSHH301_Healthy THEN FloatsB := FloatsB OR 16#0008; END_IF;
  IF LSL302_Wet THEN FloatsB := FloatsB OR 16#0010; END_IF;
  IF LSH301_Wet THEN FloatsB := FloatsB OR 16#0020; END_IF;
  IF H_VendorTest = 0 THEN FrozenFA := FloatsA; FrozenFB := FloatsB; END_IF;
  IF H_VendorTest = 1 THEN
    S_BandA := FrozenA; FloatsA := FrozenFA;
  ELSE
    S_BandA := TankA.Band;
  END_IF;
  IF H_VendorTest = 2 THEN
    S_BandB := FrozenB; FloatsB := FrozenFB;
  ELSE
    S_BandB := TankB.Band;
  END_IF;
  S_Floats := FloatsA OR SHL(FloatsB, 8);
  IF NOT Hb100.Ok THEN
    S_ResState := 3;
  ELSIF ResLlStop THEN
    S_ResState := 2;
  ELSIF ResLow.Q OR NOT LSL101_Wet THEN
    S_ResState := 1;
  ELSE
    S_ResState := 0;
  END_IF;
  S_Flow := FT101_MlMin;
  S_Stored := REAL_TO_INT(MIN(32767.0, MAX(0.0, Stored)));
  S_TteA := TankA.TteS;
  S_TteB := TankB.TteS;
  S_DemandA := TankA.DemandMlMin;
  S_DemandB := TankB.DemandMlMin;
  S_RunMin := DINT_TO_INT(RunSecs / 60 MOD 30000);
  IF NOT CmdPump AND SinceChangeS < SP_MinOffS AND (ReqPump) THEN
    S_TimerS := SP_MinOffS - SinceChangeS;
  ELSIF CmdPump AND SinceChangeS < SP_MinRunS THEN
    S_TimerS := SP_MinRunS - SinceChangeS;
  ELSE
    S_TimerS := 0;
  END_IF;
  S_Comms := 16#0000;
  IF Hb100.Ok THEN S_Comms := S_Comms OR 16#0001; END_IF;
  IF Hb200.Ok THEN S_Comms := S_Comms OR 16#0002; END_IF;
  IF Hb300.Ok THEN S_Comms := S_Comms OR 16#0004; END_IF;
  IF HbHmi.Ok THEN S_Comms := S_Comms OR 16#0008; END_IF;
  S_FloatFault := 16#0000;
  IF TankA.FloatFault THEN S_FloatFault := S_FloatFault OR 16#0001; END_IF;
  IF TankB.FloatFault THEN S_FloatFault := S_FloatFault OR 16#0002; END_IF;
  S_FillTimeS := FillSec;
  (* damage review M3: drained and stopped, so the board can be lifted *)
  IF Hb100.Ok AND Hb200.Ok AND Hb300.Ok AND NOT YS101_Running AND NOT LSL201_Wet AND NOT LSL301_Wet
     AND NOT XV201_Powered AND NOT XV301_Powered THEN
    S_SafeToLift := 1;
  ELSE
    S_SafeToLift := 0;
  END_IF;
END_PROGRAM

CONFIGURATION Config0
  RESOURCE Res0 ON PLC
    TASK MainTask(INTERVAL := T#100ms, PRIORITY := 0);
    PROGRAM Inst0 WITH MainTask : WaterStation;
  END_RESOURCE
END_CONFIGURATION
