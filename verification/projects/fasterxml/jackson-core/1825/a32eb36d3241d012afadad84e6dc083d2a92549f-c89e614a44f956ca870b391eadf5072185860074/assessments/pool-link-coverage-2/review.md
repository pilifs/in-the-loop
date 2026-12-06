# Proof Workflow review

Observe pool ownership and exception dispatch on both original Jackson Core builds. Check the repaired release’s exchange of the exact receiver’s pool reference with null on one serial path.

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q6` · Parent enters the handler with exactly IllegalStateException. Fix bypasses it with exactly NullPointerException. Both give (true,0) at catch and then (false,1) with only A(r,false) after a normal release. The parent `a32eb36d3241` returned `IllegalStateException|duplicate-handler|true:0,false:1|A(r,false)|normal-release`. The merge `c89e614a44f9` returned `NullPointerException|outer-handler|true:0,false:1|A(r,false)|normal-release`. [Claim](#remaining-defect--q6) · [Evidence](runs/20261206-041120-pr-jackson-core-1825-review-f4f464eb/observations.json) · candidate [`RC-064735ddb9`](../../../../../../../review-candidates.md#rc-064735ddb9)

**Primary intent — the property holds on the parent and on the merge.** Keep the first missing bytecode or JDK binding and its raw receipt if the qualified transition cannot be reached.

| Subject | Registered method |
|---|---|
| unresolved | unknown |
| shipped-runtime | controlled-schedule |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: jackson-bom at 7643214f68f5 (3.3.1-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 95516428efc1 (receipt 13771c05f14b). [Setup receipt](verification/readiness/receipts/90334fd130f24888a9bd707ac67665ae86308e939631820e15916f162c6f3412.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-jackson-core-1825-0fd665985893-brief`), 2026-12-06T05:07:01Z: Bind Q1–Q6 to the paired public histories and Q7 to the fix-only numbered target. Ask whether the changed exception precedence is intended. Why: The public worker records exact per-side values and checks each pair through the change plan. The numbered adapter checks the first linked release on the original class with the empty and independent-storage readbacks. Intent affects classification of Q6 alone. Changes: check, observation, other, question. [Record](plan-revisions/1.json)

## Maintainer input

- When an already-linked recycler receives withPool(null), should the existing owner take precedence so callers can catch IllegalStateException, or is rejecting null first with NullPointerException the intended behavior?

**Parent `a32eb36d3241`.** The original JVM observation was `{"return": "r|true:0,false:1,false:1|A(r,false)@2|normal"}`.

**Landed revision `c89e614a44f9`.** The original JVM observation was `{"return": "r|true:0,false:1,false:1|A(r,false)@2|normal"}`.

[Landed comparison](https://github.com/fasterxml/jackson-core/compare/a32eb36d3241d012afadad84e6dc083d2a92549f...c89e614a44f956ca870b391eadf5072185860074) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1825) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both pins return r from link. The three (linked, entries) samples are (true,0), (false,1), (false,1). The sole entry is A(r,false) during the first release. All calls return normally.

On a fresh r, run link, release, final release. Query the link after each call.

WithPool promises fluent identity and return to the owning pool. The pool contract places unlink before callback. One successful link supplies one return.

Falsifier — A different receiver or argument, a late detach, an extra entry, a wrong sample or an exception.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261206-041120-pr-jackson-core-1825-review-76244766/change-plan/receipts/24b14c7a546a81516996fdc31344ab49f53d2a11d75a13e80f9ccc0c2d7b9796.json) · [Change plan](runs/20261206-041120-pr-jackson-core-1825-review-76244766/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "r|true:0,false:1,false:1|A(r,false)@2|normal"} [Evidence](runs/20261206-041120-pr-jackson-core-1825-review-f4f464eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "r|true:0,false:1,false:1|A(r,false)@2|normal"} [Evidence](runs/20261206-041120-pr-jackson-core-1825-review-f4f464eb/observations.json)

### Variation · q2

Both pins yield (false,0), (true,0), (false,1). Link returns r. Only the final release enters A(r,false). All calls return normally.

Reverse only the first two calls of Q1. Run release, link, final release. Keep the recorder, queries and final release fixed.

The first release sees an empty recycler. The link then creates the sole owner available to the final release.

Falsifier — An entry during the first release, a different ordered trace, a different link return or an exception.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261206-041120-pr-jackson-core-1825-review-76244766/change-plan/receipts/542c6690dd9c31f3f84133cbedfb0875754cefa7526161b18f1f452f9ec31b0b.json) · [Change plan](runs/20261206-041120-pr-jackson-core-1825-review-76244766/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "r|false:0,true:0,false:1|A(r,false)@3|normal"} [Evidence](runs/20261206-041120-pr-jackson-core-1825-review-f4f464eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "r|false:0,true:0,false:1|A(r,false)@3|normal"} [Evidence](runs/20261206-041120-pr-jackson-core-1825-review-f4f464eb/observations.json)

### Control · q3

Both pins give (false,0) before and after. Release returns normally and the callback log stays empty.

Release a fresh, never-linked r once. Query before and after.

Construction supplies no owner to call.

Falsifier — Any callback, linked read or exception.

Independent control — q4

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261206-041120-pr-jackson-core-1825-review-76244766/change-plan/receipts/0cdead9e7f89962c5c4cee97cd3475ff0ced48d8a5cd920b523dc9234c52da0b.json) · [Change plan](runs/20261206-041120-pr-jackson-core-1825-review-76244766/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "false:0,false:0|[]|normal"} [Evidence](runs/20261206-041120-pr-jackson-core-1825-review-f4f464eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "false:0,false:0|[]|normal"} [Evidence](runs/20261206-041120-pr-jackson-core-1825-review-f4f464eb/observations.json)

### Control · q4

Both pins reject B with exactly IllegalStateException. At catch the state is (true,0). Release returns normally with (false,1) and only A(r,false).

Link r to A. Try r.withPool(B) with a distinct non-null B, catch the exception, then release.

The first owner retains the return right. Public release identifies that owner independently of the exception.

Falsifier — B accepts the second link, another exception class is seen, or the wrong owner, state or count follows.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261206-041120-pr-jackson-core-1825-review-76244766/change-plan/receipts/2817ac7081b6e054afb3ed8827f17486d73bf2e055d52b6d4896d1aede620221.json) · [Change plan](runs/20261206-041120-pr-jackson-core-1825-review-76244766/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "IllegalStateException|true:0,false:1|A(r,false)|normal-release"} [Evidence](runs/20261206-041120-pr-jackson-core-1825-review-f4f464eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "IllegalStateException|true:0,false:1|A(r,false)|normal-release"} [Evidence](runs/20261206-041120-pr-jackson-core-1825-review-f4f464eb/observations.json)

### Challenge · q5

Both pins enter A(r,false) first. At its return r is unlinked, s is linked, B has zero entries and r.allocByteBuffer(0) returns the identical marker. The final release on r adds nothing. Releasing s enters B(s,false) once and leaves s unlinked. No call throws.

Keep Q1’s link and releases on r. Before its first release, park a known byte array in r and link a second exact recycler s to B. Read both recyclers and the byte buffer after that release, then finish Q1 and release s.

Distinct allocations give two owner cells. The pool link and byte-buffer slot have different public consumers. Their readbacks distinguish an exchange on the wrong receiver or the adjacent live slot.

Falsifier — B fires early, either link state is wrong, the marker differs, or the two callback identities, counts or order differ.

Independent control — q4

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261206-041120-pr-jackson-core-1825-review-76244766/change-plan/receipts/d2e438487136b67681783a04f61d16137f1a17b936d359baf0a58801a269ccaa.json) · [Change plan](runs/20261206-041120-pr-jackson-core-1825-review-76244766/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"} [Evidence](runs/20261206-041120-pr-jackson-core-1825-review-f4f464eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "after-first=false,true,1,0,same-marker|A(r,false),B(s,false)|end=false,false,1,1|normal"} [Evidence](runs/20261206-041120-pr-jackson-core-1825-review-f4f464eb/observations.json)

### Remaining defect · q6

Parent enters the handler with exactly IllegalStateException. Fix bypasses it with exactly NullPointerException. Both give (true,0) at catch and then (false,1) with only A(r,false) after a normal release.

Repeat Q4, changing only the rejected argument from B to null. Record whether the duplicate-link handler for IllegalStateException ran. Capture any other exception at the outer boundary and release in either case.

The parent checks occupancy first. The fix validates the argument first. Q4 controls for ordinary duplicate binding. This is a compatibility prediction for that handler. The API leaves exception precedence for this invalid argument unspecified.

Falsifier — The wrong handler or exception class on either pin, loss of the original link, an early callback or a different subsequent delivery.

Independent control — q4

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261206-041120-pr-jackson-core-1825-review-76244766/change-plan/receipts/95de0c1823e928b162f4adfa9bc4121a771de37a7a70f81491da4bb0a8683758.json) · [Change plan](runs/20261206-041120-pr-jackson-core-1825-review-76244766/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "IllegalStateException|duplicate-handler|true:0,false:1|A(r,false)|normal-release"} [Evidence](runs/20261206-041120-pr-jackson-core-1825-review-f4f464eb/observations.json)
- **fix** · finite original JVM · matched. {"return": "NullPointerException|outer-handler|true:0,false:1|A(r,false)|normal-release"} [Evidence](runs/20261206-041120-pr-jackson-core-1825-review-f4f464eb/observations.json)

### Formal obligation · q7

Parent supplies the Q1 public baseline by plain accesses. On the fix the selected exchange must return the exact previous A and leave null in r’s own slot before dispatch to A.releasePooled(r). The strict attempt is fix-only.

At Q1’s first linked release on the fix, bind the executed reference exchange to r and its pool slot. Use Q5 as the independent JVM readback.

The Java 21 getAndSet contract specifies the previous value and update of the selected variable. Q3 distinguishes an empty cell. Q5 reads independent storage through other public calls.

Falsifier — A checked wrong address, index, prior value, replacement or post-state refutes the claim. A missing binding or unreached instruction leaves it open.

Independent control — q3

- **parent** · open · open. Keep the first missing bytecode or JDK binding and its raw receipt if the qualified transition cannot be reached.
- **fix** · formal proof · established. Assumption `code == 0`, assertion `result == 1`, bounds `{"unwind": 32, "maxArrayLength": 96}`. Original JAR SHA-256 `f24ef139a1c187614221f188ec05816909bd14dc29eae0a7c5ea2ea6980557aa`. [Evidence](runs/20261206-041120-pr-jackson-core-1825-review-f4f464eb/receipts/q7-fix/20261206T052030Z-52b66455/result.json) [Adapter correspondence](runs/20261206-041120-pr-jackson-core-1825-review-f4f464eb/receipts/q7-fix/executions/20261206T052030Z-52b66455/correspondence.json)

## Preservation and coverage

Registered controls include q3, q4.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 61.8 minutes after submission.

[Change-plan attempt 20261206-041120-pr-jackson-core-1825-review-76244766](runs/20261206-041120-pr-jackson-core-1825-review-76244766/change-plan/result.json)

[`20261206-041120-pr-jackson-core-1825-review-76244766` job specification](../../../../../../../jobs/2026/12/06/20261206-041120-pr-jackson-core-1825-review-76244766.json)

[Change-plan attempt 20261206-041120-pr-jackson-core-1825-review-f4f464eb](runs/20261206-041120-pr-jackson-core-1825-review-f4f464eb/change-plan/result.json)

[`20261206-041120-pr-jackson-core-1825-review-f4f464eb` job specification](../../../../../../../jobs/2026/12/06/20261206-041120-pr-jackson-core-1825-review-f4f464eb.json)

[Execution record and original classpath](runs/20261206-041120-pr-jackson-core-1825-review-f4f464eb/execution.json)

The pool recorder adapts the ordered events in Jackson Core #1695 and the argument-identity check in #1693. The exact fixture paths, evidence revisions and the limits of example 650 are recorded in [the case evidence notes](evidence-notes.md).

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
