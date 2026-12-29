(* open-loguito IEC 61131-3 Structured Text export *)
(* File: motor_starter_kop.lld *)
(* Format: lld; Version: 8.2; Hardware: LOGO!8.2 *)

(* ============================================================ *)
(* Diagram 1 of 1: MotorStarterLadder *)
(* ============================================================ *)
PROGRAM MotorStarterLadder

VAR_INPUT
    I1 : BOOL; (* StartBtn *)
    I2 : BOOL; (* StopInterlock *)
    I3 : BOOL; (* OverloadTrip; OverloadFault *)
END_VAR
VAR_OUTPUT
    Q1 : BOOL; (* MotorCoil; RunLatch; RunAux *)
    Q2 : BOOL; (* RunLamp *)
    Q3 : BOOL; (* FaultLamp *)
END_VAR

    Q1 := ((I1 OR Q1) AND NOT (I2)) AND NOT (I3);
    Q2 := Q1;
    Q3 := I3;
END_PROGRAM
