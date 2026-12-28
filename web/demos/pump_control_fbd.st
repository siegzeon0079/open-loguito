(* open-loguito IEC 61131-3 Structured Text export *)
(* File: pump_control_fbd.lsc *)
(* Format: lsc; Version: 8.3; Hardware: LOGO!8.3 *)

(* ============================================================ *)
(* Diagram 1 of 1: PumpControlMain *)
(* ============================================================ *)
PROGRAM PumpControlMain

VAR
    B001 : BOOL; (* StartPermissive *)
    B002 : TON; (* StartDelay; time=5s *)
    B003 : CTU; (* CycleCounter *)
    B004 : INT; (* PressureLoop; sp=50; kc=2.5; ti=10 *)
    B005 : MSG; (* OperatorBanner; text=PUMP STATION 01 STATUS: RUNNING FLOW: [B004] L/m TIMER: [B003] s *)
    B006 : TON; (* RampDelay; time=3s *)
    M25 : BOOL; (* BMBacklight *)
    M28 : BOOL; (* BMAmberAlarm *)
END_VAR

    B001 := TRUE;
    B002(IN := B001, PT := T#5s); (* time=5s *)
    B004 := (NOT (B001) * 2.5) + 50; (* sp=50; kc=2.5; ti=10 *)
    B006(IN := B002.Q, PT := T#3s); (* time=3s *)
    B003(CU := B006.Q);
    B005(IN1 := B003.Q); (* text=PUMP STATION 01 STATUS: RUNNING FLOW: [B004] L/m TIMER: [B003] s *)
END_PROGRAM
