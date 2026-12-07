## What I set out to do, the approach I took, and what worked

I followed a successful link from the repaired public method through typed entry and all returns. I factored the two-actor graph at the single shared-cell access in each invocation. Each factor kept the complete JVM stack, including suspended callers. I registered the unrestricted histories and the quiescent waves separately and used the shared permission graph to check every enabled actor and marking choice.

## Major snags

- A second installation can use the same pool object while the first actor still holds the earlier installation. The observer can identify the object but cannot distinguish occurrences from identity alone. I selected each successful CAS in turn, retained its mark in the original stack and checked the two delivery orders with fresh occurrence numbers. Both same-pool selections and the distinct-pool controls ran in the first job. In snapshot `938ac3217b6a`, search for `later A substituted`.
- The occupied-link exit formats the attempted pool. The peer can return and relink during that formatting. I followed the original non-null JDK path into a final leaf with a constant string result. The proof retained that actor until its exception reached its caller. The first 83.8-second proof step covered both domains and both JVM controls. In the same snapshot, search for `peer-during-formatting`.
- A closed wave needs the peer's real public return even after typed entry has occurred. I kept the public exits in the debugger record and rejected an early next wave. The publishing unit test separately admits the same overlap in the unrestricted domain. Search for `test_wave_needs_both_public_returns` in snapshot `0662a9efc1dd`.

## What to reuse

- `permission-history.json`, `leaf-definition.zip` and `public/caller/LeafObserver.java` pin the leaf bytes and count typed entries without modifying the callback.
- `public/adapter/leaf_steps.py` binds the original instructions and JDK dispatch. `public/adapter/history_cover.py` supplies the independent local equations and both cyclic schedule domains.
- `readback/check_cover.py` reconstructed both complete transition digests and all event counts from the collected private frames in one second. `readback/collector.json` authenticates that check. `evidence-notes.md` links the original witnesses and open operations.

## What I would tell the next fork, and open questions

A graph state needs both invocation boundaries and the selected installation's location. The losing CAS and the empty exchange are visible actor steps even when the shared slot stays unchanged. The counts apply to two initialized actors and the exact returning leaf. A more general callback, weak memory or creation of the actors needs its own binding. Q10–Q12 retain their original two-revision endpoints. The occupied-null precedence question remains with its maintainer candidate.
