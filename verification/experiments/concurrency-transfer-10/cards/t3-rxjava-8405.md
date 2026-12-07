# T3 · RxJava #8405: cancellation between the fast check and acquisition

Core transfer. [Pull request](https://github.com/ReactiveX/RxJava/pull/8405) · parent `f5ba79bb54c689918fed2345d5ba865a46b07ed4` · fix `18a771be5b165cd99535cba511d4296016171299` · [Registration all ten share](../registration.md)

**Prepared.** Both pins built offline with Gradle 9.9.2 (daemon on Temurin 25.0.5+8, compiled on Temurin 26.0.2.1+1, which the build's toolchain names), receipt `4e5175f25385`; the upstream race test `SubscriptionArbiterIsolatedTest.setSubscriptionRaceWithCancel` ran on the fix, and the parent side is build-only because the parent has no copy of that class. Class path from `python3 jobs/classpath.py write 4e5175f25385 --module .`. Earlier numbered examples on RxJava cancellation are 415, 440, 578 and 581: record what is reused as an input, and count this 4.x original once.

**What the change is meant to establish.** A `SubscriptionArbiter.setSubscription(s)` that takes the fast path after a concurrent `cancel()` has already drained still cancels `s`.

**Primary property.** A 4.x `SubscriptionArbiter` with outstanding demand of one, a recording incoming subscription `s`, and two actors: one calls `cancel()`, one calls `setSubscription(s)`. The order of interest: the setter has checked cancellation, the cancelling actor completes its drain, the setter then acquires the work-in-progress counter. Once both calls have returned:
- on the fix, `s` has received `cancel()`, for every schedule;
- on the parent, that order leaves `s` not cancelled.

Observed by the recording subscription: its cancel count and the demand it was sent. Keep the incoming and the outgoing subscription identities apart.

**Domain.** Two actors, one call each, already running. Sequential consistency over the arbiter's own counter (it extends `AtomicInteger`) and its `cancelled` flag.

**Controls, each a row of its own.**
- No cancellation: the replacement subscription receives the outstanding demand of one.
- `cancelOnReplace` varied alone, so that an old subscription legitimately kept under one configuration is not held against the wrong claim.
- The upstream race test is the public oracle. The transfer needs coverage of the internal fast-path window, which the public test reaches only by chance.

**Open in the library at the baseline:** `AtomicInteger` operations on a receiver that is itself the atomic, and field instructions on an upstream caller, have no receipt (the Reactor transfer reached none); thread construction.

**Counts as** a frozen core transfer when exhaustive SC coverage of the fix's original `setSubscription` and `cancel` gives a cancelled `s` on every schedule and the parent's window is found by the same route. The parent witness counts when the window is replayed on the original parent classes.
