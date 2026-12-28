(* open-loguito IEC 61131-3 Structured Text export *)
(* File: motor_starter_kop.lld *)
(* Format: lld; Version: 8.2; Hardware: LOGO!8.2 *)

(* ============================================================ *)
(* Diagram 1 of 1: MotorStarterLadder *)
(* ============================================================ *)
PROGRAM MotorStarterLadder

VAR
    I1 : Q1; (* StartBtn *)
    I2 : Q1; (* StopInterlock *)
    I3 : Q2; (* OverloadReset *)
    M1 : Q3; (* RunLatch *)
END_VAR

    I1();
    I2();
    I3();
    M1();
END_PROGRAM
