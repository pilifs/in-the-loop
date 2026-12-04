# Proof Workflow review

Preserve grouped key and value order in the Android sized multimap builder

**Primary intent — the property holds on the parent and on the merge.**

**Parent `cdb3863e02e9`.** The original JVM observation was `{"return": "[A, B, C]|[A=1, A=3, B=2, C=4]"}`.

**Landed revision `16a9447acdc5`.** The original JVM observation was `{"return": "[A, B, C]|[A=1, A=3, B=2, C=4]"}`.

[Landed comparison](https://github.com/google/guava/compare/cdb3863e02e9e728848727b3c132f94f8c22cd26...16a9447acdc549fd23866bb1af2d2077f03c7e7b) · [Submitted PR](https://github.com/google/guava/pull/8920) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both yield keys `[A,B,C]` and entries `[A=1,A=3,B=2,C=4]`.

Positive hint 1 and the four specified puts

Group keys by first encounter. Retain the order of values within each group even when another key intervenes between two puts.

Falsifier — An exception when the hint is exceeded, an entry in a different position, or a missing value.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/change-plan/receipts/89ce25a974f78ff5e2941ee45b555fae28784bb59e712be2ec0c90d6da9505c6.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[A, B, C]|[A=1, A=3, B=2, C=4]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/observations.json)
- **fix** · finite original JVM · matched. {"return": "[A, B, C]|[A=1, A=3, B=2, C=4]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/observations.json)

### Variation · q2

Both yield keys `[C,A,B]` and entries `[C=4,A=3,A=1,B=2]`.

Reverse only the put sequence to `C=4,A=3,B=2,A=1`

Reversal changes both the first encounter of keys and the order of A’s two values.

Falsifier — Keys appear sorted or in the previous order, or A’s values remain `[1,3]`.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/change-plan/receipts/887286a6f386f4b80e4559cd7cb839c784cdf8a2f22d9e9c1a6b77ad5a2f7df3.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[C, A, B]|[C=4, A=3, A=1, B=2]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/observations.json)
- **fix** · finite original JVM · matched. {"return": "[C, A, B]|[C=4, A=3, A=1, B=2]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/observations.json)

### Control · q3

Both yield `[A,B,C]` and `[A=1,A=3,B=2,C=4]`.

Change only the hint to 0 on the original fixture

Zero follows the unchanged lazy unsized factory, which the public builder documents as semantically equivalent.

Falsifier — A different sequence solely from choosing the zero hint.

Independent control — Independent expected readback: Zero follows the unchanged lazy unsized factory, which the public builder documents as semantically equivalent.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/change-plan/receipts/1a4340da8e56e0a803c23c8a242a794fa843077c179149d57d65fc8347dd7896.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[A, B, C]|[A=1, A=3, B=2, C=4]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/observations.json)
- **fix** · finite original JVM · matched. {"return": "[A, B, C]|[A=1, A=3, B=2, C=4]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/observations.json)

### Challenge · q4

On both pins the first result still yields `[A=1,A=3,B=2,C=4]`. The second yields `[A=1,A=3,A=1,B=2,B=5,C=4]`.

Retain the original built result. On its builder append `B=5` and a duplicate `A=1`, then build again.

Each built list multimap is immutable. Builder reuse appends within existing groups, including duplicate mappings, without moving the keys.

Falsifier — The first snapshot changes, the duplicate disappears, or B shifts position.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/change-plan/receipts/57d9566858937030c1a989b269b690ba20d323a12467f93bcb822b635e2ab19d.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[A=1, A=3, B=2, C=4]|[A=1, A=3, A=1, B=2, B=5, C=4]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/observations.json)
- **fix** · finite original JVM · matched. {"return": "[A=1, A=3, B=2, C=4]|[A=1, A=3, A=1, B=2, B=5, C=4]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/observations.json)

### Formal obligation · general

Preserve grouped key and value order in the Android sized multimap builder

All supported public inputs, configurations and operation histories at this entry.

The one-line change is confined to the Android `Platform` factory. The existing expected-key tests check a single mapping for zero and positive hints. The PR attributes lower per-entry allocation to the compact representation. These ordered public results check semantic preservation through growth and reuse. Map equality alone could hide a change in first-key encounter order, and these histories do not measure allocation or throughput.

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
The first useful job result arrived 22.9 minutes after submission.

[Change-plan attempt 20261201-180000-java-pr-intake-2026-guava-8920-ae690092](runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/change-plan/result.json)

[`20261201-180000-java-pr-intake-2026-guava-8920-ae690092` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-guava-8920-ae690092.json)

[Execution record and original classpath](runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
