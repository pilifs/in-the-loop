# Proof Workflow review

Does a one-edit threshold admit an adjacent swap of two non-ASCII characters, and do equal inputs cost zero even when their elements are distinct objects?

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · The unlimited apply("CA", "ABC") overcounts the minimum of two edits on both revisions. Parent returns 3. Landing returns 3. Both revisions returned `3`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/observations.json) · candidate [`RC-c4a3740349`](../../../../../review-candidates.md#rc-c4a3740349)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** qualify the checker candidate violation independently

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| published-test-tooling | artifact-check |

[Pinned source and consumers](routing.json)

**Plan in force: revision 5** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`proof-line-9b5305e2ae9a484bec`), 2026-12-11T08:54:48Z: Bind the eight claims to their original JVM paths and retain the CJK box checks and same-receiver history. Why: The classifier build supplies both archives. Its main JAR matches the caller-runtime inventory byte for byte on each revision. The API and checker use the caller-runtime scope, while the packaged fixture consumer uses the classifier and its matching dependencies. Changes: check, control, observation, prediction, question, task. [Record](plan-revisions/1.json)
- Revision 2, by the domain phase (`proof-line-9b5305e2ae9a484bec`), 2026-12-11T08:55:18Z: Select the registered explicit launch manifest for both class paths. Why: The module-derived route asks the classifier receipt alone for a runtime scope it does not supply. The explicit manifest takes its two-entry API path from caller-runtime and its classifier path from attached-test-jar. Both receipts identify the same main archive on each pin. Changes: observation. [Record](plan-revisions/2.json)
- Revision 3, by the domain phase (`proof-line-9b5305e2ae9a484bec`), 2026-12-11T09:25:30Z: Verify the defining JUnit dependency in the packaged fixture consumer. Why: The first job measured all sixteen outcomes. Publication refused Arguments because a dependency cannot serve as a project archive provider. The consumer now checks its defining JAR name and SHA-256 directly on each fixture call. The same registered Commons Text providers, ordered archives, predictions, predicates, controls and JVM remain in force. Changes: observation. [Record](plan-revisions/3.json)
- Revision 4, by the domain phase (`proof-line-9b5305e2ae9a484bec`), 2026-12-11T09:36:59Z: Record the zero-score predicate for the equal singleton caller separately from its integer score. Why: Two passed jobs returned score 1 and predicate false on the parent, score 0 and predicate true on the landing. Publication stopped when it combined the finite score and open strict qualification under q4. Preserve all eight predictions, controls, first attempts and bounds. Give the already registered strict predicate a separate evidence row for each revision. Changes: check, question. **Made after results were collected** for what it registers (`20261211-074705-pr-commons-text-770-review-98eafa0b`): an attempt made under an earlier plan is listed under Execution, graded against the plan it ran under where it recorded finite observations. [Record](plan-revisions/4.json)
- Revision 5, by the domain phase (`proof-line-9b5305e2ae9a484bec`), 2026-12-11T09:37:12Z: Bind the singleton predicate to the strict worker’s pins classpath. Why: Job admission interpreted an explicit deployment field as a ninth public comparison trial. The strict worker already binds the predicate and replay to pins on both sides. Keep the public trials and the separate checker registration on their respective routes. Changes: check. [Record](plan-revisions/5.json)

## Maintainer input

- Does the public edit description promise unrestricted distance for overlapping edits, or is optimal string alignment the intended contract?

**Parent `52c1e545be7c`.** The original JVM observation was `{"return": "-1", "stdoutBytes": "ZGlzdGluY3QgYm94ZXM6IOS9oD10cnVlLCDlpb09dHJ1ZQo="}`.

**Landed revision `14657580972a`.** The original JVM observation was `{"return": "1", "stdoutBytes": "ZGlzdGluY3QgYm94ZXM6IOS9oD10cnVlLCDlpb09dHJ1ZQo="}`.

[Landed comparison](https://github.com/apache/commons-text/compare/52c1e545be7c0c0fad766e4133a055706f4a222d...14657580972a27e504d08c1057699aaa31e0e6bc) · [Submitted PR](https://github.com/apache/commons-text/pull/770) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent returns -1. Landing returns 1.

At threshold 1, apply("你好", "好你").

One adjacent swap suffices and zero edits cannot change the order. Identity comparisons miss both cross-matches on the specified JVM.

Falsifier — A landed rejection or any result other than the predicted score on either side.

Alternative implementation — Repair ordinary matching alone and leave the transposition guard comparing identities.

Distinguishing public observation — At threshold 1, apply("你好", "好你"). Read -1 on the parent and 1 on the landing.

Independent control — Both pins transpose "ab" to "ba" at threshold 1 for a score of 1.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "-1", "stdoutBytes": "ZGlzdGluY3QgYm94ZXM6IOS9oD10cnVlLCDlpb09dHJ1ZQo="} [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/observations.json)
- **fix** · finite original JVM · matched. {"return": "1", "stdoutBytes": "ZGlzdGluY3QgYm94ZXM6IOS9oD10cnVlLCDlpb09dHJ1ZQo="} [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/observations.json)

### Variation · q2

Parent returns -1. Landing returns 0.

Keep the receiver and left input fixed. Reverse only the right input to "你好" and repeat apply.

The two ordered inputs now agree at every position. On the parent both noncached values still mismatch.

Falsifier — Any nonzero landed score or acceptance by the parent.

Alternative implementation — Recognize a swap but charge one substitution for equal noncached elements.

Distinguishing public observation — Keep the receiver and left input fixed. Reverse only the right input to "你好" and repeat apply. Read -1 on the parent and 0 on the landing.

Independent control — Both pins transpose "ab" to "ba" at threshold 1 for a score of 1.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "-1", "stdoutBytes": "cHJpb3Igc3dhcD0tMQo="} [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/observations.json)
- **fix** · finite original JVM · matched. {"return": "0", "stdoutBytes": "cHJpb3Igc3dhcD0xCg=="} [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/observations.json)

### Control · q3

Parent returns 1. Landing returns 1.

At threshold 1, apply("ab", "ba").

One adjacent swap exchanges two distinct ASCII units, whose boxes are cached.

Falsifier — A rejection, zero, or any score above one.

Alternative implementation — Break transpositions of cached characters while repairing uncached ones.

Distinguishing public observation — At threshold 1, apply("ab", "ba"). Read 1 on the parent and 1 on the landing.

Independent control — Both pins score "a" against "b" as 1 without a threshold.

Remaining central question — Does value equality also govern uncached characters and generic tokens in the changed calls?

Independent control — q8

- **parent** · finite original JVM · matched. {"return": "1"} [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/observations.json)
- **fix** · finite original JVM · matched. {"return": "1"} [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/observations.json)

### Challenge · q4

Parent returns 1. Landing returns 0.

Without a threshold call the generic apply with two one-element `SimilarityInput<String>` arguments. Each holds its own new String("tile").

The two stored tokens are distinct objects with equal String values. Equal singleton sequences require zero edits.

Falsifier — The unlimited generic call returns 1 on the landing or 0 on the parent.

Alternative implementation — Fix Character comparison only, or use identity for non-Character tokens.

Distinguishing public observation — Without a threshold call the generic apply with two one-element `SimilarityInput<String>` arguments. Each holds its own new String("tile"). Read 1 on the parent and 0 on the landing.

Independent control — Both pins score "a" against "b" as 1 without a threshold.

Independent control — q8

- **parent** · finite original JVM · matched. {"return": "1"} [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/observations.json)
- **fix** · finite original JVM · matched. {"return": "0"} [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/observations.json)

### Remaining defect · q5

The unlimited apply("CA", "ABC") overcounts the minimum of two edits on both revisions. Parent returns 3. Landing returns 3.

Without a threshold, apply("CA", "ABC").

Under the public edit description, CA → AC → ABC takes two operations. One insertion cannot both grow the string and reverse C and A. The implementation uses optimal string alignment, which excludes this overlapping history.

Falsifier — A score of 2 on either side refutes the predicted missing unrestricted-distance property there.

Alternative implementation — The implementation permits a letter moved by transposition to participate in an overlapping edit as in unrestricted distance.

Distinguishing public observation — Without a threshold, apply("CA", "ABC"). Read 3 on the parent and 3 on the landing.

Independent control — Both pins transpose "ab" to "ba" at threshold 1 for a score of 1.

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "3"} [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/observations.json)
- **fix** · finite original JVM · matched. {"return": "3"} [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/observations.json)

### Artifact intent · q6

Parent returns []. Landing returns [(café,café,1,0),(你好,你好,1,0),(naïve,naïve,1,0),(caféè,cafèé,1,1),(你好,好你,1,1)].

Read the limited String argument provider from the attached tests archive. Retain tuples with any non-ASCII char in the left input, in stream order.

The landed provider appends five tuples to its formerly ASCII-only sequence. Each tuple gives left, right, threshold and expected score.

Falsifier — Any missing, extra, reordered or unequal tuple, or a different parent selection.

Alternative implementation — Ship the old provider or omit or reorder a new case despite updating the source.

Distinguishing public observation — Read the limited String argument provider from the attached tests archive. Retain tuples with any non-ASCII char in the left input, in stream order. Read [] on the parent and [(café,café,1,0),(你好,你好,1,0),(naïve,naïve,1,0),(caféè,cafèé,1,1),(你好,好你,1,1)] on the landing.

Independent control — The first limited tuple in the same packaged provider is ("","test",10,4) on both.

Independent control — q7

- **parent** · finite original JVM · matched. {"return": "[]"} [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/observations.json)
- **fix** · finite original JVM · matched. {"return": "[(café,café,1,0),(你好,你好,1,0),(naïve,naïve,1,0),(caféè,cafèé,1,1),(你好,好你,1,1)]"} [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/observations.json)

### Control · q7

Parent returns ("",test,10,4) / ("",test,4). Landing returns ("",test,10,4) / ("",test,4).

From the attached tests archive read the first tuple of the limited String provider, then the first of the unlimited String provider.

The original empty-to-four-character case remains first on both pins.

Falsifier — A missing or different first tuple.

Alternative implementation — Replace the original provider with just the new cases.

Distinguishing public observation — From the attached tests archive read the first tuple of the limited String provider, then the first of the unlimited String provider. Read ("",test,10,4) / ("",test,4) on the parent and ("",test,10,4) / ("",test,4) on the landing.

Independent control — On both pins the unlimited String provider begins with ("","test",4).

Remaining central question — Does the archive also expose all five newly added limited rows in order?

Independent control — q8

- **parent** · finite original JVM · matched. {"return": "(\"\",test,10,4) / (\"\",test,4)"} [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/observations.json)
- **fix** · finite original JVM · matched. {"return": "(\"\",test,10,4) / (\"\",test,4)"} [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/observations.json)

### Control · q8

Parent returns 1. Landing returns 1.

Without a threshold, apply("a", "b").

One substitution is necessary and sufficient.

Falsifier — Any return other than one.

Alternative implementation — Count every comparison as equal, including unequal tokens.

Distinguishing public observation — Without a threshold, apply("a", "b"). Read 1 on the parent and 1 on the landing.

Independent control — Both pins transpose "ab" to "ba" at threshold 1 for a score of 1.

Remaining central question — Does value equality also govern uncached characters and generic tokens in the changed calls?

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "1"} [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/observations.json)
- **fix** · finite original JVM · matched. {"return": "1"} [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/observations.json)

### Formal obligation · equal-singleton-score-is-zero

PublicCaller.equalSingleton(0) returns false on the parent and true on the landing. It tests whether the unlimited score of two distinct equal singleton tokens is zero.

Two one-element SimilarityInput<String> instances holding separate new String("tile") objects. PublicCaller#equalSingleton(int), selector == 0, assert result, JVM replay 0 on Temurin 21.0.13+9-LTS. Unwind 32, maximum array length 96.

Equal singleton values require zero edits. The original caller reads the integer independently. The unchanged unlimited substitution control costs one on each revision.

Falsifier — A true parent readback or false landed readback contradicts the corresponding prediction. A checker result without independent qualification leaves the formal conclusion open.

Independent control — q8

- **parent** · finite original JVM · refuted by original JVM. 1 direct predicate readbacks. Violating input(s) 0. The strict checker remains open at `qualify the checker candidate violation independently`. [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/native-parent.json)
- **fix** · finite original JVM · matched on every replayed input. 1 direct predicate readbacks. The strict checker remains open at `qualify the checker candidate verified independently`. [Evidence](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/native-fix.json)

## Preservation and coverage

Registered controls include q3, q7, q8.

The finite observations recorded 0 unexpected differences.

Direct JVM counterexamples refuted the proposed property equal-singleton-score-is-zero.

The changed-method denominator is unknown.

## Execution

3 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 88.7 minutes after submission.

Attempt `20261211-074705-pr-commons-text-770-review-98eafa0b` used an earlier registration. [Original execution](runs/20261211-074705-pr-commons-text-770-review-98eafa0b/execution.json)

Attempt `20261211-074705-pr-commons-text-770-review-98eafa0b` ran under revision 2 of the plan, and is graded against it: none of its 16 finite observation(s) contradicts that plan's predictions. This grades the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' binding to the setup is not checked again here.

[`20261211-074705-pr-commons-text-770-review-98eafa0b` job specification](../../../../../jobs/2026/12/11/20261211-074705-pr-commons-text-770-review-98eafa0b.json)

Attempt `20261211-074705-pr-commons-text-770-review-389e1cb0` used an earlier registration. [Original execution](runs/20261211-074705-pr-commons-text-770-review-389e1cb0/execution.json)

Attempt `20261211-074705-pr-commons-text-770-review-389e1cb0` ran under revision 3 of the plan, and is graded against it: none of its 16 finite observation(s) contradicts that plan's predictions. This grades the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' binding to the setup is not checked again here.

[`20261211-074705-pr-commons-text-770-review-389e1cb0` job specification](../../../../../jobs/2026/12/11/20261211-074705-pr-commons-text-770-review-389e1cb0.json)

[`20261211-074705-pr-commons-text-770-review-fe61ee86` job specification](../../../../../jobs/2026/12/11/20261211-074705-pr-commons-text-770-review-fe61ee86.json)

[Execution record and original classpath](runs/20261211-074705-pr-commons-text-770-review-fe61ee86/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
