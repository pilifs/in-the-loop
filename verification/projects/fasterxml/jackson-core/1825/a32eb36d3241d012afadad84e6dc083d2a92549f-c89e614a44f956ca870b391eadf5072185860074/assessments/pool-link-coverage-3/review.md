# Proof Workflow review

Follow a detached pool link across a new installation before callback entry, including a second installation of the identical pool.

[Previous assessment](../pool-link-coverage-2/review.md)

**Primary intent — open on both revisions.** Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)


| Subject | Registered method |
|---|---|
| unresolved | unknown |
| shipped-runtime | controlled-schedule |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: jackson-bom at 7643214f68f5 (3.3.1-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 95516428efc1 (receipt 13771c05f14b). [Setup receipt](../../../../../../../readiness/receipts/90334fd130f24888a9bd707ac67665ae86308e939631820e15916f162c6f3412.json)


**Bounded protocol model — open.** Every successful installation supplies one permission for its pool. A release moves the selected permission from the slot to its actor. Entry at that pool spends it once, including when another actor installs the same pool before entry or the callback later throws. No finite prefix enters a callback twice for one installation.

One initially empty pool slot, pool identities A and B and two non-reentrant actors. Each actor can hold at most one pending delivery. Each abstract action is sequentially consistent. Either actor can link, exchange, enter the callback it selected, then return or throw. The two exits are distinct actions. The finite state space covers every finite operation prefix.

The unbounded prefix length belongs to this finite abstract relation. A Java conclusion requires a correspondence receipt for every admitted original bytecode edge, including another actor acting after the PC 12 exchange and before PC 22 dispatch. Constructor publication, reentrant or arbitrary callbacks, further writers, weak-memory outcomes, fairness and liveness are outside the model.

[Model registration](protocol-question.json)

First stop — collect the model execution record

Job `20261206-071605-pr-jackson-core-1825-pool-link-permission-3e588eb7` · collect the model execution record [Collector receipt](model-runs/20261206-071605-pr-jackson-core-1825-pool-link-permission-3e588eb7/collector-receipt.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-jackson-core-1825-c56f36d76d7b-brief`), 2026-12-06T08:08:30Z: Bind the finite release schedules, installation-mark control and fix-only strict projection to case callers. Why: The bytecode cut needs two real actor frames. A same-identity mark substitution distinguishes provenance even when the public log is identical. A bounded strict caller independently tests whether the shared checker can cover overlapping releases. Changes: check, prediction. [Record](plan-revisions/1.json)

## Maintainer input

- When an already-linked recycler receives withPool(null), should the existing owner take precedence so callers can catch IllegalStateException, or is rejecting null first with NullPointerException the intended behavior?

**Parent `a32eb36d3241`.** Open. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)


**Landed revision `c89e614a44f9`.** Open. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)


[Landed comparison](https://github.com/fasterxml/jackson-core/compare/a32eb36d3241d012afadad84e6dc083d2a92549f...c89e614a44f956ca870b391eadf5072185860074) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1825) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent under this schedule: R gets exactly IllegalStateException, L enters A(r,false), drain silent. Fix: R gets r, L enters A(r,true), R's drain enters B(r,false). Both finish unlinked.

After L has saved A in its release, let R finish r.withPool(B), then let L finish its release. R drains r once after both finish.

An occupied link rejects replacement. The owner's callback belongs to the installation captured by the release. The fix removes A when it captures A, so B can already be installed at A's entry.

Falsifier — On the fixed schedule R is rejected, L enters B, A observes false, the drain misses B, or any identity, order or final state differs.

Independent control — q3

- **parent** · open · open. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)

- **fix** · open · open. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)


### Variation · q2

Both: L enters A(r,false) and returns normally. R receives r from the link. Its drain enters B(r,false), returns normally and leaves r unlinked.

Reverse only the order of the same two actions: L finishes its release before R tries r.withPool(B). Keep the initial link, actors, arguments, callbacks, samples and final drain.

The old installation completed before the second link. Each pool can now observe the receiver on its own release. A caller can realize this order by waiting for L to return.

Falsifier — B is rejected, either callback sees a live link, either pool receives the wrong recycler, or the log differs from A then B.

Independent control — q3

- **parent** · open · open. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)

- **fix** · open · open. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)


### Control · q3

Both: false and zero entries across the empty release. The link returns r. B raises exactly IllegalStateException with (true,0) at catch. The next release enters A(r,false) once. The last release is silent and r ends unlinked.

On fresh r sample the empty state and release. Link A, try a distinct non-null B while A is still linked, catch, release, then release once more.

The public owner contract gives a fresh recycler no delivery. The rejected attempt creates no second owner. The eventual callback independently identifies the retained owner.

Falsifier — An early entry, B receiving r, loss of A, a second delivery, a different exception or a linked final read.

Independent control — q4

- **parent** · open · open. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)

- **fix** · open · open. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)


### Control · q4

Both: first A(r,false), then r unlinked, s linked, zero entries at B and readback identical to m. Releasing r again adds nothing. Only then B(s,false). Both end unlinked.

Link r to A. Park m = r.allocByteBuffer(0) using r.releaseByteBuffer(0,m). Link a second exact recycler s to B. Release r, read both links and allocate byte lane 0 again. Release r once more, then release s.

Each allocation owns its own pool cell. Public buffer readback independently identifies the adjacent live array element, and releasing s identifies its owner.

Falsifier — A wrong owner, callback argument, linked bit, count or order, or a different marker array.

Independent control — q3

- **parent** · open · open. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)

- **fix** · open · open. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)


### Challenge · q5

Parent: R gets IllegalStateException, L enters A(r,false) for installation 1, drain silent. Fix: R gets r. L enters A(r,true) for installation 1, then R enters A(r,false) for installation 2. End unlinked.

Use Q1's schedule and change the second link argument from B to the identical A. Mark the first successful installation. Keep both named pool objects, actor identities and drain.

Reinstalling an identical pool creates a fresh right to one callback. The release actor's saved value and the intervening successful installation distinguish the two in the original instruction trace.

Falsifier — An incorrect public sequence, or a checked trace attributing L's entry to installation 2, losing installation 2, or spending installation 1 twice even with the expected public log.

Independent control — q4

- **parent** · open · open. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)

- **fix** · open · open. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)


### Remaining defect · q6

Parent enters the duplicate handler with IllegalStateException. Fix reaches the outer handler with NullPointerException. Both show (true,0) at catch and (false,1) after the sole A(r,false) delivery.

On r already linked to A, invoke withPool(null) inside a duplicate-binding handler catching IllegalStateException. Record handler and exact class, link and entry count at catch, then release.

Previous q6 observed this handler difference. The occupied non-null rejection in Q3 controls for duplicate binding. This caller’s handler selection depends on exception precedence, which WithPool leaves unspecified.

Falsifier — A different class or handler on either pin, loss of A's link at catch or an extra, missing or misdirected delivery.

Independent control — q3

- **parent** · open · open. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)

- **fix** · open · open. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)


### Preservation · q7

Both: A(r,false), throw E by identity, (false,1) at catch. The retry is silent. Relink returns r. The last release enters A(r,false) once and returns normally. End (false,2).

Have A record entry then throw the same marker E on its first call only. Link A to r, release and catch E, release again, relink A, then release.

The callback is entered after unlink. An exceptional exit cannot give the spent return permission back. A later successful link to A grants a new one.

Falsifier — An exception wrapper, a restored link, a replay on retry, rejection of the new link, a missing second entry or a different receiver.

Independent control — q3

- **parent** · open · open. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)

- **fix** · open · open. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)


### Formal obligation · q8

The parent has recorded concurrency violations and a separate read and clear. On the fix, at every admitted prefix after a selected installation succeeds, its right is in the cell, in exactly one pending release, or spent at exactly one callback entry at the installed pool with the identical r. A pending release may remain outstanding.

On the fix bind both actors' original bytecode to the pool slot, release locals, and callback entries/exits. Select any successful installation, including a repeated installation of the same A. Begin with the Q1/Q5 gap.

For any selected installation, its unspent right is in the slot or one pending release, or it was spent at entry. No other actor can read a release's local. The complete independent abstract successor check supplies the target relation.

Falsifier — One checked original edge copies, loses, misattributes or replays the permission, or reaches the wrong callback. A missing actor, instruction, exceptional edge or correspondence receipt leaves precisely that obligation open.

Independent control — q4

- **parent** · open · open. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)

- **fix** · open · open. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)


## Preservation and coverage

Registered controls include q3, q4.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)

Earlier stop in `20261206-071605-pr-jackson-core-1825-review-7b6d4662`. Reconcile the recorded instruction cut, original locals, callback entries and both exits. fix-same-L-after-none JVM scheduling operation: Exception in thread "main" com.sun.jdi.InternalException: Unexpected JDWP Error: 35
	at jdk.jdi/com.sun.tools.jdi.JDWPException.toJDIException(JDWPException.java:80)
	at jdk.jdi/com.sun.tools.jdi.StackFrameImpl.getArgumentValues(StackFrameImpl.java:371)
	at PoolSchedule.hit(PoolSchedule.java:133)
	at PoolSchedule.observe(PoolSchedule.java:192)
	at PoolSchedule.run(PoolSchedule.java:222)
	at PoolSchedule.main(PoolSchedule.java:240)


[First failed operation](runs/20261206-071605-pr-jackson-core-1825-review-7b6d4662/first-stop.json)

[Change-plan attempt 20261206-071605-pr-jackson-core-1825-review-7b6d4662](runs/20261206-071605-pr-jackson-core-1825-review-7b6d4662/change-plan/result.json)

[`20261206-071605-pr-jackson-core-1825-review-7b6d4662` job specification](../../../../../../../jobs/2026/12/06/20261206-071605-pr-jackson-core-1825-review-7b6d4662.json)

Adapt EW-1 (#1695) and #1693's callback identity check. Reuse the setup, six serial histories, original strict exchange and model controls with their own paths, revisions and bounds.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
