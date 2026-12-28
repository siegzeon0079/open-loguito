(* open-loguito IEC 61131-3 Structured Text export *)
(* File: plant_network_project.lnp *)
(* Format: lnp; Version: 8.3; Hardware: LOGO!8.3 *)

(* ============================================================ *)
(* Diagram 1 of 1: MasterLogic *)
(* ============================================================ *)
PROGRAM MasterLogic

VAR_INPUT
    B001 : BOOL; (* RemoteStart *)
END_VAR
VAR_OUTPUT
    B003 : BOOL; (* CmdValveA *)
END_VAR
VAR
    B002 : BOOL; (* LocalEnable *)
END_VAR

    B002 := B001;
    B003 := B002;
END_PROGRAM
