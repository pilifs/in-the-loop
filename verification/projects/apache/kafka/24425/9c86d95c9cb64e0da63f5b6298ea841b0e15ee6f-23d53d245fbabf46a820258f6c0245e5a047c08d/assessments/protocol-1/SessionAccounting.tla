------------------------- MODULE SessionAccounting -------------------------
EXTENDS Naturals

VARIABLES peer, owner, total, refreshed, phase, enteredWith, attempts, emptyEvents, ignored
vars == <<peer, owner, total, refreshed, phase, enteredWith, attempts, emptyEvents, ignored>>

PeerPartitions == IF peer THEN 3 ELSE 0
MemberPartitions == CASE owner = "initial" -> 2 [] owner = "next" -> 5 [] OTHER -> 0

Init == /\ peer \in BOOLEAN
        /\ owner = "initial" /\ total = 2 + PeerPartitions
        /\ refreshed = FALSE /\ phase = "idle" /\ enteredWith = "unset" /\ attempts = 0
        /\ emptyEvents = 0 /\ ignored = FALSE

\* One client installs the next generation. The other delivers a departure for the initial one.
Refresh == /\ ~refreshed
           /\ owner' = "next" /\ refreshed' = TRUE
           /\ total' = total - (IF owner = "initial" THEN 2 ELSE 0) + 5
           /\ UNCHANGED <<peer, phase, enteredWith, attempts, emptyEvents, ignored>>

Begin == /\ phase = "idle"
         /\ phase' = "inside" /\ enteredWith' = owner /\ attempts' = 1
         /\ UNCHANGED <<peer, owner, total, refreshed, emptyEvents, ignored>>

Fail == /\ phase = "inside"
        /\ phase' = "failed"
        /\ UNCHANGED <<peer, owner, total, refreshed, enteredWith, attempts, emptyEvents, ignored>>

Retry == /\ phase = "failed" /\ attempts = 1
         /\ phase' = "inside" /\ enteredWith' = owner /\ attempts' = 2
         /\ UNCHANGED <<peer, owner, total, refreshed, emptyEvents, ignored>>

Complete == /\ phase = "inside"
            /\ phase' = "done"
            /\ IF owner = "initial"
               THEN /\ owner' = "none" /\ total' = total - 2
                    /\ emptyEvents' = IF peer THEN emptyEvents ELSE emptyEvents + 1
               ELSE UNCHANGED <<owner, total, emptyEvents>>
            /\ UNCHANGED <<peer, refreshed, enteredWith, attempts, ignored>>

UnknownConnection == /\ ~ignored /\ ignored' = TRUE
                     /\ UNCHANGED <<peer, owner, total, refreshed, phase, enteredWith, attempts, emptyEvents>>

Next == Refresh \/ Begin \/ Fail \/ Retry \/ Complete \/ UnknownConnection
Spec == Init /\ [][Next]_vars

TypeOK == /\ peer \in BOOLEAN /\ refreshed \in BOOLEAN /\ ignored \in BOOLEAN
          /\ owner \in {"initial", "next", "none"} /\ total \in 0..8
          /\ phase \in {"idle", "inside", "failed", "done"}
          /\ enteredWith \in {"unset", "initial", "next", "none"}
          /\ attempts \in 0..2 /\ emptyEvents \in 0..1
Accounting == total = MemberPartitions + PeerPartitions
NewOwnerRetained == refreshed => owner = "next"
FailedLeaveRetainsOwner == (phase = "failed" /\ ~refreshed) => owner = "initial"
GenuineLeaveCompletes == (phase = "done" /\ ~refreshed) => owner = "none"
EmptyNotification == /\ (emptyEvents = 1 => (~peer /\ phase = "done"))
                     /\ ((~peer /\ ~refreshed /\ phase = "done") => emptyEvents = 1)
=============================================================================
