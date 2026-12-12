# Proof Workflow review

Does a single equal accented character cost zero on the public CharSequence overload?

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · The unlimited apply("CA", "ABC") overcounts the minimum of two edits on both revisions. Parent returns 3. Landing returns 3. Both revisions returned `3`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/observations.json) · candidate [`RC-c4a3740349`](../../../../../../../review-candidates.md#rc-c4a3740349)

[Previous assessment](../single-character-registered/review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The strict caller target used unwind 32 after the earlier attempt at 32. [parent refuted](runs/20261212-002413-pr-commons-text-770-review-219cf136/receipts/equal-accent-zero-parent/20261212T010123Z-404416e0/result.json) · [fix established](runs/20261212-002413-pr-commons-text-770-review-219cf136/receipts/equal-accent-zero-fix/20261212T010125Z-284cac35/result.json) · [Original plan and scope](plan.json)

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| published-test-tooling | artifact-check |

[Pinned source and consumers](routing.json)

## Maintainer input

- Does the public edit description promise unrestricted distance for overlapping edits, or is optimal string alignment the intended contract?

**Parent `52c1e545be7c`.** The original JVM observation was `{"return": "1"}`.

**Landed revision `14657580972a`.** The original JVM observation was `{"return": "0"}`.

[Landed comparison](https://github.com/apache/commons-text/compare/52c1e545be7c0c0fad766e4133a055706f4a222d...14657580972a27e504d08c1057699aaa31e0e6bc) · [Submitted PR](https://github.com/apache/commons-text/pull/770) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent returns 1. Landing returns 0.

apply("é", "é")

Equal sequences require no edits. The pinned adapter boxes each UTF-16 unit, and the parent compares identities.

Falsifier — Any exception or returned Integer other than 1 on the parent or 0 on the landing.

Alternative implementation — Repair the swap guard alone and continue charging for an equal uncached singleton.

Distinguishing public observation — apply("é", "é") Read 1 then 0 across the revisions.

Independent control — Unlimited apply("a", "b") costs one on both.

Independent control — q8

- **parent** · finite original JVM · matched. {"return": "1"} [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/observations.json)
- **fix** · finite original JVM · matched. {"return": "0"} [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/observations.json)

### Variation · q2

Parent returns 1. Landing returns 1.

On the same receiver change only the right argument from "é" to "è" and repeat apply("é", "è").

One substitution suffices and zero edits cannot change U+00E9 into U+00E8.

Falsifier — Any exception or returned Integer other than 1 on the parent or 1 on the landing.

Alternative implementation — Treat all non-ASCII characters as equal.

Distinguishing public observation — On the same receiver change only the right argument from "é" to "è" and repeat apply("é", "è"). Read 1 then 1 across the revisions.

Independent control — Unlimited apply("a", "b") costs one on both.

Remaining central question — Does the equal accented singleton cost zero?

Independent control — q8

- **parent** · finite original JVM · matched. {"return": "1"} [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/observations.json)
- **fix** · finite original JVM · matched. {"return": "1"} [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/observations.json)

### Control · q3

Parent returns 0. Landing returns 0.

apply("a", "a")

Empty edit history suffices for identical ASCII characters, whose boxes are cached.

Falsifier — Any exception or returned Integer other than 0 on the parent or 0 on the landing.

Alternative implementation — Charge a substitution even for identical cached characters.

Distinguishing public observation — apply("a", "a") Read 0 then 0 across the revisions.

Independent control — Unlimited apply("a", "b") costs one on both.

Remaining central question — Does the equal accented singleton cost zero?

Independent control — q8

- **parent** · finite original JVM · matched. {"return": "0"} [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/observations.json)
- **fix** · finite original JVM · matched. {"return": "0"} [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/observations.json)

### Challenge · q4

Parent returns 1. Landing returns 0.

Without a threshold call the generic apply with two one-element `SimilarityInput<String>` arguments. Each holds its own new String("tile").

The two stored tokens are distinct objects with equal String values. Equal singleton sequences require zero edits.

Falsifier — The unlimited generic call returns 1 on the landing or 0 on the parent.

Alternative implementation — Fix Character comparison only, or use identity for non-Character tokens.

Distinguishing public observation — Without a threshold call the generic apply with two one-element `SimilarityInput<String>` arguments. Each holds its own new String("tile"). Read 1 on the parent and 0 on the landing.

Independent control — Both pins score "a" against "b" as 1 without a threshold.

Independent control — q8

- **parent** · finite original JVM · matched. {"return": "1"} [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/observations.json)
- **fix** · finite original JVM · matched. {"return": "0"} [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/observations.json)

### Remaining defect · q5

The unlimited apply("CA", "ABC") overcounts the minimum of two edits on both revisions. Parent returns 3. Landing returns 3.

Without a threshold, apply("CA", "ABC").

Under the public edit description, CA → AC → ABC takes two operations. One insertion cannot both grow the string and reverse C and A. The implementation uses optimal string alignment, which excludes this overlapping history.

Falsifier — A score of 2 on either side refutes the predicted missing unrestricted-distance property there.

Alternative implementation — The implementation permits a letter moved by transposition to participate in an overlapping edit as in unrestricted distance.

Distinguishing public observation — Without a threshold, apply("CA", "ABC"). Read 3 on the parent and 3 on the landing.

Independent control — Unlimited apply("a", "b") costs one on both.

Independent control — q8

- **parent** · finite original JVM · matched. {"return": "3"} [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/observations.json)
- **fix** · finite original JVM · matched. {"return": "3"} [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/observations.json)

### Artifact intent · q6

Parent returns []. Landing returns [(café,café,1,0),(你好,你好,1,0),(naïve,naïve,1,0),(caféè,cafèé,1,1),(你好,好你,1,1)].

Read the limited String argument provider from the attached tests archive. Retain tuples with any non-ASCII char in the left input, in stream order.

The landed provider appends five tuples to its formerly ASCII-only sequence. Each tuple gives left, right, threshold and expected score.

Falsifier — Any missing, extra, reordered or unequal tuple, or a different parent selection.

Alternative implementation — Ship the old provider or omit or reorder a new case despite updating the source.

Distinguishing public observation — Read the limited String argument provider from the attached tests archive. Retain tuples with any non-ASCII char in the left input, in stream order. Read [] on the parent and [(café,café,1,0),(你好,你好,1,0),(naïve,naïve,1,0),(caféè,cafèé,1,1),(你好,好你,1,1)] on the landing.

Independent control — The first limited tuple in the same packaged provider is ("","test",10,4) on both.

Independent control — q7

- **parent** · finite original JVM · matched. {"return": "[]"} [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/observations.json)
- **fix** · finite original JVM · matched. {"return": "[(café,café,1,0),(你好,你好,1,0),(naïve,naïve,1,0),(caféè,cafèé,1,1),(你好,好你,1,1)]"} [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/observations.json)

### Control · q7

Parent returns ("",test,10,4) / ("",test,4). Landing returns ("",test,10,4) / ("",test,4).

From the attached tests archive read the first tuple of the limited String provider, then the first of the unlimited String provider.

The original empty-to-four-character case remains first on both pins.

Falsifier — A missing or different first tuple.

Alternative implementation — Replace the original provider with just the new cases.

Distinguishing public observation — From the attached tests archive read the first tuple of the limited String provider, then the first of the unlimited String provider. Read ("",test,10,4) / ("",test,4) on the parent and ("",test,10,4) / ("",test,4) on the landing.

Independent control — q8: Unlimited apply("a", "b") costs one on both pins.

Remaining central question — Does the archive also expose all five newly added limited rows in order?

Independent control — q8

- **parent** · finite original JVM · matched. {"return": "(\"\",test,10,4) / (\"\",test,4)"} [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/observations.json)
- **fix** · finite original JVM · matched. {"return": "(\"\",test,10,4) / (\"\",test,4)"} [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/observations.json)

### Control · q8

Parent returns 1. Landing returns 1.

Without a threshold, apply("a", "b").

One substitution is necessary and sufficient.

Falsifier — Any return other than one.

Alternative implementation — Count every comparison as equal, including unequal tokens.

Distinguishing public observation — Without a threshold, apply("a", "b"). Read 1 on the parent and 1 on the landing.

Independent control — Unlimited apply("a", "a") costs zero on both.

Remaining central question — Does value equality also govern uncached characters and generic tokens in the changed calls?

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "1"} [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/observations.json)
- **fix** · finite original JVM · matched. {"return": "1"} [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/observations.json)

### Formal obligation · accent-score-is-zero

The public score equals zero. Predict false on the parent and true on the landing.

PublicCaller#accentScoreIsZero(int), selector == 0. Use the unlimited CharSequence call on U+00E9 against itself. Unwind 32 and maximum array length 96.

An empty edit sequence maps the singleton to itself.

Falsifier — A true parent readback or false landed readback contradicts the corresponding prediction. A checker result without independent qualification leaves the formal conclusion open.

Alternative implementation — Special-case equal ASCII and retain identity comparison elsewhere.

Distinguishing public observation — Replay selector 0 through the separately compiled caller on pins and compare its Boolean with the independent Integer readback.

Independent control — Unlimited apply("a", "b") costs one on both.

Independent control — q8

- **parent** · finite original JVM · refuted by original JVM. 1 direct predicate readbacks. Violating input(s) 0. The strict native target is **refuted** under `selector == 0` on 21.0.13+9-LTS. [Qualified target receipt](runs/20261212-002413-pr-commons-text-770-review-219cf136/receipts/equal-accent-zero-parent/20261212T010123Z-404416e0/result.json) The retry used unwind 32 and array bound 96. [Earlier attempt at unwind 32](runs/20261212-002413-pr-commons-text-770-review-db71bb57/native-parent.json) [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/native-parent.json)
- **fix** · finite original JVM · matched on every replayed input. 1 direct predicate readbacks. The strict native target is **established** under `selector == 0` on 21.0.13+9-LTS. [Qualified target receipt](runs/20261212-002413-pr-commons-text-770-review-219cf136/receipts/equal-accent-zero-fix/20261212T010125Z-284cac35/result.json) The retry used unwind 32 and array bound 96. [Earlier attempt at unwind 32](runs/20261212-002413-pr-commons-text-770-review-db71bb57/native-fix.json) [Evidence](runs/20261212-002413-pr-commons-text-770-review-db71bb57/native-fix.json)

## Preservation and coverage

Registered controls include q3, q7, q8.

The finite observations recorded 0 unexpected differences.

Direct JVM counterexamples refuted the proposed property accent-score-is-zero.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 1 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 32.3 minutes after submission.

[`20261212-002413-pr-commons-text-770-review-db71bb57` job specification](../../../../../../../jobs/2026/12/12/20261212-002413-pr-commons-text-770-review-db71bb57.json)

[`20261212-002413-pr-commons-text-770-review-219cf136` job specification](../../../../../../../jobs/2026/12/12/20261212-002413-pr-commons-text-770-review-219cf136.json)

[Execution record and original classpath](runs/20261212-002413-pr-commons-text-770-review-219cf136/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
