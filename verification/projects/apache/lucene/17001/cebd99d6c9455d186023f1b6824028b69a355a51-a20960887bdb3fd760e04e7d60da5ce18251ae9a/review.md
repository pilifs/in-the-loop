# Proof Workflow review

Emit tokens and offsets for both branches of a nondeterministic expression

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `cebd99d6c945`.** The original JVM observation was `{"return": "IllegalArgumentException"}`.

**Landed revision `a20960887bdb`.** The original JVM observation was `{"return": "[ab:1:3, ac:4:6]"}`.

The additional runtime on both original revisions passed its offline setup operation `0b207e4cfecf`. [Runtime setup and artifact digests](runtime-setup.json)

[Landed comparison](https://github.com/apache/lucene/compare/cebd99d6c9455d186023f1b6824028b69a355a51...a20960887bdb3fd760e04e7d60da5ce18251ae9a) · [Submitted PR](https://github.com/apache/lucene/pull/17001) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

The parent constructor rejects the nondeterministic automaton with IllegalArgumentException. The merge emits (ab,1,3), (ac,4,6) in that order, then exhausts.

Extract matches from xab!ac?.

Each substring matches exactly one alternative. Issue #16999 and the pinned regression identify the construction failure on this expression.

Falsifier — Construction succeeds on the parent or the merge rejects, drops, reorders or shifts a token.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be/change-plan/receipts/d7962668bd7246dae7eda1b3fd66c223cd15ff92ad6b742efee77bba561f52ad.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "IllegalArgumentException"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be/observations.json)
- **fix** · finite original JVM · matched. {"return": "[ab:1:3, ac:4:6]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be/observations.json)

### Variation · q2

Parent still rejects construction. Merge emits (ac,1,3), (ab,4,6), then exhausts.

Reverse only the order of the matches by using xac!ab?.

Exchanging two equal-length matches preserves their occupied intervals and reverses their texts.

Falsifier — The second run retains the first term ordering or an offset changes.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be/change-plan/receipts/28ee8319ea8d7ea7b5bb46a650a0f5fcdd6068ae4f3445ef27049ba47d4cddd3.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "IllegalArgumentException"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be/observations.json)
- **fix** · finite original JVM · matched. {"return": "[ac:1:3, ab:4:6]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be/observations.json)

### Control · q3

Both emit (ab,1,3), (ac,4,6).

Use `new SimplePatternTokenizer(Operations.determinize(new RegExp("ab\|ac").toAutomaton(), Operations.DEFAULT_DETERMINIZE_WORK_LIMIT))` on the original input.

A deterministic automaton for the same language has the same matches. The migration guide describes explicit determinization.

Falsifier — Either run emits a different span or term.

Independent control — Independent expected readback: A deterministic automaton for the same language has the same matches. The migration guide describes explicit determinization.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be/change-plan/receipts/914552d30e3bfde2247cd02ccbe4c947bb3b4926f76c0465d4faa3f90d23e78d.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[ab:1:3, ac:4:6]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be/observations.json)
- **fix** · finite original JVM · matched. {"return": "[ab:1:3, ac:4:6]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be/observations.json)

### Challenge · q4

Both emit the complementary gaps (x,0,1), (!,3,4), (?,6,7), then exhaust.

Feed the original input and pattern to the public String constructor of SimplePatternSplitTokenizer.

The parent split constructor determinizes this small pattern. The merge can run it lazily. The three gaps are exactly what the two extraction spans leave.

Falsifier — A separator becomes a token, a gap is lost, or offsets overlap an extracted span.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be/change-plan/receipts/15d7f0186af075d069df6ce50f12a270151d0c76fae676f3b58496800478e61a.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[x:0:1, !:3:4, ?:6:7]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be/observations.json)
- **fix** · finite original JVM · matched. {"return": "[x:0:1, !:3:4, ?:6:7]"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be/observations.json)

### Formal obligation · general

Emit tokens and offsets for both branches of a nondeterministic expression

All supported public inputs, configurations and operation histories at this entry.

The merged tests compare deterministic and nondeterministic runners and assert exact token text and offsets for a shared-prefix expression. The parent source distinguishes the extracting and splitting String constructors. A construction-only check would miss incomplete matches and offset drift.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 44.0 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-lucene-17001-e2be55be](runs/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-lucene-17001-e2be55be` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-lucene-17001-e2be55be/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
