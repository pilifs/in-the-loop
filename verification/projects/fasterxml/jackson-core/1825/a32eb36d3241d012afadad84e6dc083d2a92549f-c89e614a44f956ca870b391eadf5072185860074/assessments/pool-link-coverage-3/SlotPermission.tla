---------------------------- MODULE SlotPermission ----------------------------
EXTENDS Integers

\* A negative token marks the single installation whose callback entries we count.
\* Its absolute value is the pool identity. Every other installation is ordinary.
VARIABLES slot, left, right, inLeft, inRight, chosen, entries, previous, action
vars == <<slot, left, right, inLeft, inRight, chosen, entries, previous, action>>
Bit(b) == IF b THEN 1 ELSE 0
StateNumber == ((((((slot + 2) * 5 + left + 2) * 5 + right + 2)
                * 2 + Bit(inLeft)) * 2 + Bit(inRight)) * 2 + Bit(chosen)) * 3 + entries

Init == /\ slot = 0 /\ left = 0 /\ right = 0
        /\ inLeft = FALSE /\ inRight = FALSE /\ chosen = FALSE /\ entries = 0
        /\ previous = -1 /\ action = -1

Local(i) == IF i = 0 THEN left ELSE right
Inside(i) == IF i = 0 THEN inLeft ELSE inRight
Move(i, op, cell, local, inside, picked, count) ==
    /\ slot' = cell /\ chosen' = picked /\ entries' = count
    /\ left' = IF i = 0 THEN local ELSE left
    /\ right' = IF i = 1 THEN local ELSE right
    /\ inLeft' = IF i = 0 THEN inside ELSE inLeft
    /\ inRight' = IF i = 1 THEN inside ELSE inRight
    /\ previous' = StateNumber /\ action' = i * 8 + op

Link(i, pool) == /\ Local(i) = 0
                 /\ Move(i, pool - 1, IF slot = 0 THEN pool ELSE slot, 0, FALSE, chosen, entries)
Pick(i, pool) == /\ Local(i) = 0 /\ slot = 0 /\ ~chosen
                 /\ Move(i, pool + 1, -pool, 0, FALSE, TRUE, entries)
Release(i) == /\ Local(i) = 0
              /\ Move(i, 4, 0, slot, FALSE, chosen, entries)
Enter(i) == /\ Local(i) # 0 /\ ~Inside(i)
            /\ Move(i, 5, slot, Local(i), TRUE, chosen, entries + Bit(Local(i) < 0))
Leave(i, op) == /\ Inside(i) /\ Move(i, op, slot, 0, FALSE, chosen, entries)
Next == \E i \in 0..1:
          \/ \E pool \in 1..2: Link(i, pool) \/ Pick(i, pool)
          \/ Release(i) \/ Enter(i) \/ Leave(i, 6) \/ Leave(i, 7)
Spec == Init /\ [][Next]_vars

Types == /\ slot \in -2..2 /\ left \in -2..2 /\ right \in -2..2
         /\ inLeft \in BOOLEAN /\ inRight \in BOOLEAN /\ chosen \in BOOLEAN
         /\ (inLeft => left # 0) /\ (inRight => right # 0) /\ entries \in 0..2
Conservation == Bit(slot < 0) + Bit(left < 0 /\ ~inLeft) + Bit(right < 0 /\ ~inRight)
                + entries = Bit(chosen)
AtMostOnce == entries <= 1
=============================================================================
