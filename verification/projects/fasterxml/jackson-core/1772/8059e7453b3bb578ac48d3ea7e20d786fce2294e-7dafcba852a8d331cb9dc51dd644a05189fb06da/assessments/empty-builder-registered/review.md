# Proof Workflow review

Does the first negative-length write reject the slice and leave an empty builder usable?

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The strict caller target used unwind 32 after the earlier attempt at 32. [parent refuted](runs/20261211-221134-pr-jackson-core-1772-review-74e877db/receipts/reject-negative-length-parent/20261211T232406Z-d6505a67/result.json) · [fix unresolved](runs/20261211-221134-pr-jackson-core-1772-review-74e877db/receipts/reject-negative-length-fix/20261211T232408Z-bf54e67b/result.json) · [Original plan and scope](plan.json)

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: jackson-bom at 204a5f43292d (3.3.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 0dc36e0de6b1 (receipt dab9ccad2008). [Setup receipt](../../../../../../../readiness/receipts/a610eaca6311d4996f73fea41c3485317bd6274eba4bbacd5c37cb1a634da508.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`proof-line-2e21bd26382a73fafd`), 2026-12-11T23:09:40Z: Bind each finite claim to the prepared caller and builder class digests registered in its public history. Why: The first job measured matching loaded bytes, but the publisher left the claims open because the plan omitted the matching class pins. Copy the pre-run registrations from the public manifest and rerun with identical histories, predictions, controls, caller and archives. Changes: control, prediction. **Made after results were collected** for what it registers (`20261211-221134-pr-jackson-core-1772-review-f2546d70`): an attempt made under an earlier plan is listed under Execution, graded against the plan it ran under where it recorded finite observations. [Record](plan-revisions/1.json)

**Parent `8059e7453b3b`.** The original JVM observation was `{"return": "ok/0/"}`.

**Landed revision `7dafcba852a8`.** The original JVM observation was `{"return": "bounds/0/"}`.

[Landed comparison](https://github.com/fasterxml/jackson-core/compare/8059e7453b3bb578ac48d3ea7e20d786fce2294e...7dafcba852a8d331cb9dc51dd644a05189fb06da) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1772) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

ok/0/ → bounds/0/

Call write(src, 0, -1).

Negative length is invalid. The parent loop exits before copying. The landed range check precedes the loop.

Falsifier — Any parent tuple other than ok/0/ or landed tuple other than bounds/0/, including an unexpected exception.

Alternative implementation — A negative length succeeds as an empty write.

Distinguishing public observation — Read designated outcome, size and complete ordered bytes: ok/0/ on parent, bounds/0/ on landing.

Independent control — Q3 on a fresh builder. Call write(src, 1, 1).

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "ok/0/"} [Evidence](runs/20261211-221134-pr-jackson-core-1772-review-1d74b80b/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds/0/"} [Evidence](runs/20261211-221134-pr-jackson-core-1772-review-1d74b80b/observations.json)

### Variation · q2

ok/0/ → bounds/0/

Reverse only the source byte order to cb and repeat Q1.

Changing byte order leaves the invalid length and the empty destination fixed.

Falsifier — Any parent tuple other than ok/0/ or landed tuple other than bounds/0/, including an unexpected exception.

Alternative implementation — The first source byte determines whether an invalid write is rejected.

Distinguishing public observation — Read designated outcome, size and complete ordered bytes: ok/0/ on parent, bounds/0/ on landing.

Independent control — Q3 on a fresh builder. Call write(src, 1, 1).

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "ok/0/"} [Evidence](runs/20261211-221134-pr-jackson-core-1772-review-1d74b80b/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds/0/"} [Evidence](runs/20261211-221134-pr-jackson-core-1772-review-1d74b80b/observations.json)

### Control · q3

ok/1/c → ok/1/c

Call write(src, 1, 1).

The half-open slice [1,2) selects the second byte.

Falsifier — Any parent tuple other than ok/1/c or landed tuple other than ok/1/c, including an unexpected exception.

Alternative implementation — The write ignores the offset and copies b.

Distinguishing public observation — Read designated outcome, size and complete ordered bytes: ok/1/c on parent, ok/1/c on landing.

Independent control — Q4 on a fresh builder. Call write(src).

Remaining central question — Does the first negative-length write reject the slice and leave an empty builder usable?

Independent control — q4

- **parent** · finite original JVM · matched. {"return": "ok/1/c"} [Evidence](runs/20261211-221134-pr-jackson-core-1772-review-1d74b80b/observations.json)
- **fix** · finite original JVM · matched. {"return": "ok/1/c"} [Evidence](runs/20261211-221134-pr-jackson-core-1772-review-1d74b80b/observations.json)

### Control · q4

ok/2/bc → ok/2/bc

Call write(src).

A whole-array write selects both bytes in source order.

Falsifier — Any parent tuple other than ok/2/bc or landed tuple other than ok/2/bc, including an unexpected exception.

Alternative implementation — The builder reverses the two bytes or drops one.

Distinguishing public observation — Read designated outcome, size and complete ordered bytes: ok/2/bc on parent, ok/2/bc on landing.

Independent control — Q3 on a fresh builder. Call write(src, 1, 1).

Remaining central question — Does the first negative-length write reject the slice and leave an empty builder usable?

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "ok/2/bc"} [Evidence](runs/20261211-221134-pr-jackson-core-1772-review-1d74b80b/observations.json)
- **fix** · finite original JVM · matched. {"return": "ok/2/bc"} [Evidence](runs/20261211-221134-pr-jackson-core-1772-review-1d74b80b/observations.json)

### Challenge · q5

ok/1/c → bounds/1/c

Repeat Q1, then call write(src, 1, 1) on the same receiver after either exit.

A rejected first write leaves position zero available to the next valid slice.

Falsifier — Any parent tuple other than ok/1/c or landed tuple other than bounds/1/c, including an unexpected exception.

Alternative implementation — Rejection leaves the cursor advanced or makes the next write fail.

Distinguishing public observation — Read designated outcome, size and complete ordered bytes: ok/1/c on parent, bounds/1/c on landing.

Independent control — Q3 on a fresh builder. Call write(src, 1, 1).

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "ok/1/c"} [Evidence](runs/20261211-221134-pr-jackson-core-1772-review-1d74b80b/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds/1/c"} [Evidence](runs/20261211-221134-pr-jackson-core-1772-review-1d74b80b/observations.json)

### Control · q6

ok/1/22 on each revision.

Fresh ByteArrayBuilder(2), src contains decimal 17 then 34. Call write(src, 1, 1). Read size then the whole array in hex.

Index 1 selects decimal 34, hex 22.

Falsifier — Any exit other than normal, size other than one, or hex other than 22.

Alternative implementation — The slice ignores offset and copies decimal 17.

Distinguishing public observation — Read ok/1/22 on both. Copying the first marker yields ok/1/11.

Independent control — Q4 on a fresh builder. Call write(src).

Remaining central question — Does the first negative-length write reject the slice and leave an empty builder usable?

Independent control — q4

- **parent** · finite original JVM · matched. {"return": "ok/1/22"} [Evidence](runs/20261211-221134-pr-jackson-core-1772-review-1d74b80b/observations.json)
- **fix** · finite original JVM · matched. {"return": "ok/1/22"} [Evidence](runs/20261211-221134-pr-jackson-core-1772-review-1d74b80b/observations.json)

### Challenge · negative-length-on-empty

Reject with a bounds exception, leave size zero and materialize an empty array. False on parent, true on landing at each offset.

First write(src, offset, -1) with bc on a fresh ByteArrayBuilder(2), offset 0 or 1.

Negative length is invalid. The parent loop exits before copying. The landed range check precedes the loop.

Falsifier — A true parent readback or false landed readback at either offset.

Alternative implementation — Treat negative length as an empty slice.

Distinguishing public observation — Check exception family, size and array length together. Replay offsets 0 and 1 on each original JVM deployment.

Independent control — Q3 selects c at offset 1 and returns normally on both.

Independent control — q3

- **parent** · finite original JVM · refuted by original JVM. 2 direct predicate readbacks. Violating input(s) 0, 1. The strict native target is **refuted** under `offset >= 0 && offset <= 1` on 21.0.13+9-LTS. [Qualified target receipt](runs/20261211-221134-pr-jackson-core-1772-review-74e877db/receipts/reject-negative-length-parent/20261211T232406Z-d6505a67/result.json) The retry used unwind 32 and array bound 96. [Earlier attempt at unwind 32](runs/20261211-221134-pr-jackson-core-1772-review-1d74b80b/native-parent.json) [Evidence](runs/20261211-221134-pr-jackson-core-1772-review-1d74b80b/native-parent.json)
- **fix** · finite original JVM · matched on every replayed input. 2 direct predicate readbacks. The strict native target is **unresolved** under `offset >= 0 && offset <= 1` on 21.0.13+9-LTS. [Qualified target receipt](runs/20261211-221134-pr-jackson-core-1772-review-74e877db/receipts/reject-negative-length-fix/20261211T232408Z-bf54e67b/result.json) The retry used unwind 32 and array bound 96. [Earlier attempt at unwind 32](runs/20261211-221134-pr-jackson-core-1772-review-1d74b80b/native-fix.json) First unresolved operation — the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-static-method:jdk.internal.util.Preconditions.outOfBoundsCheckFromIndexSize(Ljava/util/function/BiFunction;III)Ljava/lang/RuntimeException;@jdk-21.0.13 (jdk.internal.util.Preconditions.outOfBoundsCheckFromIndexSize(java.util.function.BiFunction, int, int, int) at jdk.internal.util.Preconditions.checkFromIndexSize:397). It has no approximation under --gaps assume, since its value could only be made up: only a contract closes it (--gaps advised). [Evidence](runs/20261211-221134-pr-jackson-core-1772-review-1d74b80b/native-fix.json)

## Preservation and coverage

Registered controls include q3, q4, q6.

The finite observations recorded 0 unexpected differences.

Direct JVM counterexamples refuted the proposed property negative-length-on-empty.

The changed-method denominator is unknown.

## Execution

3 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 55.5 minutes after submission.

Attempt `20261211-221134-pr-jackson-core-1772-review-f2546d70` used an earlier registration. [Original execution](runs/20261211-221134-pr-jackson-core-1772-review-f2546d70/execution.json)

Attempt `20261211-221134-pr-jackson-core-1772-review-f2546d70` ran under the plan as frozen, and is graded against it: `q1` at the parent: open (observed {"return": "ok/0/"}); `q2` at the parent: open (observed {"return": "ok/0/"}); `q3` at the parent: open (observed {"return": "ok/1/c"}); `q4` at the parent: open (observed {"return": "ok/2/bc"}); `q5` at the parent: open (observed {"return": "ok/1/c"}); `q6` at the parent: open (observed {"return": "ok/1/22"}); `q1` at the fix: open (observed {"return": "bounds/0/"}); `q2` at the fix: open (observed {"return": "bounds/0/"}); `q3` at the fix: open (observed {"return": "ok/1/c"}); `q4` at the fix: open (observed {"return": "ok/2/bc"}); `q5` at the fix: open (observed {"return": "bounds/1/c"}); `q6` at the fix: open (observed {"return": "ok/1/22"}); the other 0 of its 12 finite observation(s) do not contradict that plan. This grades the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' binding to the setup is not checked again here.

[`20261211-221134-pr-jackson-core-1772-review-f2546d70` job specification](../../../../../../../jobs/2026/12/11/20261211-221134-pr-jackson-core-1772-review-f2546d70.json)

[`20261211-221134-pr-jackson-core-1772-review-1d74b80b` job specification](../../../../../../../jobs/2026/12/11/20261211-221134-pr-jackson-core-1772-review-1d74b80b.json)

[`20261211-221134-pr-jackson-core-1772-review-74e877db` job specification](../../../../../../../jobs/2026/12/11/20261211-221134-pr-jackson-core-1772-review-74e877db.json)

[Execution record and original classpath](runs/20261211-221134-pr-jackson-core-1772-review-74e877db/execution.json)

verification/projects/fasterxml/jackson-core/1772/8059e7453b3bb578ac48d3ea7e20d786fce2294e-7dafcba852a8d331cb9dc51dd644a05189fb06da/review.md measured a prefixed builder. Reuse its caller-runtime receipt for the same pins and record the defining bytes.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
