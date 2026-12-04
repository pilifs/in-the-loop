# Proof Workflow review

Detect an ordered map that moves surviving entries after removal

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `16a9447acdc5`.** The original JVM observation was `{"return": "pass,absent,absent,absent|c=[B, A]/b=[A, C]/a=[C, B]"}`.

**Landed revision `0934bda08fa7`.** The original JVM observation was `{"return": "pass,pass,assertion,pass|c=[B, A]/b=[A, C]/a=[C, B]"}`.

[Landed comparison](https://github.com/google/guava/compare/16a9447acdc549fd23866bb1af2d2077f03c7e7b...0934bda08fa75a2d3bfb30ba721904b436dd82d3) · [Submitted PR](https://github.com/google/guava/pull/8919) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent yields `[pass, absent, absent, absent]`. Landed yields `[pass, pass, assertion failure, pass]`. Middle removal returns b and leaves keys `[A,C]` against expected `[C,A]`.

Samples `[C,B,A]`, diagnostic map

Removing B from the generator’s order preserves the relative positions of C and A. Size, values and membership all remain correct.

Falsifier — Missing landed methods, a passing middle check, an error in place of its assertion, or a first/last failure.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/change-plan/receipts/925f8f1a427e945350e06d78b5d466225bb4b65d32c930c6a3a9a7e8f866c492.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "pass,absent,absent,absent|c=[B, A]/b=[A, C]/a=[C, B]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/observations.json)
- **fix** · finite original JVM · matched. {"return": "pass,pass,assertion,pass|c=[B, A]/b=[A, C]/a=[C, B]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/observations.json)

### Variation · q2

Parent gives the same four outcomes as above. Landed gives four passes. The same faulty middle removal now leaves the expected `[A,C]`.

Reverse only the three used sample entries to `[A,B,C]`

Sorting the two survivors happens to preserve their insertion order in this direction.

Falsifier — The landed middle check still fails, or any parent order-test leaf appears.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/change-plan/receipts/198439a5fae139cf41c96a382d37665a3a74ebf8b4b67494d9537a273a35db7a.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "pass,absent,absent,absent|a=[B, C]/b=[A, C]/c=[A, B]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/observations.json)
- **fix** · finite original JVM · matched. {"return": "pass,pass,pass,pass|a=[B, C]/b=[A, C]/c=[A, B]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/observations.json)

### Control · q3

Parent gives `[pass, absent, absent, absent]`. All four landed checks pass. First, middle and last removal leave `[B,A]`, `[C,A]` and `[C,B]`, respectively.

Original samples, ordinary `LinkedHashMap` with no sorting on removal

Removing one key from an insertion-ordered map preserves the relative order of the other two.

Falsifier — Any order failure on the conforming map or an incorrect survivor sequence.

Independent control — Independent expected readback: Removing one key from an insertion-ordered map preserves the relative order of the other two.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/change-plan/receipts/51b71a4f20539340367b47c3b47b75ecc1ccc168c67b4d540d5c3797db29843a.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "pass,absent,absent,absent|c=[B, A]/b=[C, A]/a=[C, B]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/observations.json)
- **fix** · finite original JVM · matched. {"return": "pass,pass,pass,pass|c=[B, A]/b=[C, A]/a=[C, B]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/observations.json)

### Challenge · q4

Parent gives `[pass, absent, absent, absent]`. Landed gives four passes. The three order tests remove A, B and C respectively, leaving `[B,C]`, `[A,C]`, `[A,B]`.

Original input order, but a `TreeMap` generator that declares ascending key order in `order`

Both generation and removal expectations follow the sorted map’s contract even though its input arrives as C, B, A.

Falsifier — A landed failure or removal of C as the first ordered entry.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/change-plan/receipts/5b155638ac3868138956ce6d0c32c3981f4a526880e98f5da7f5359934eab1d5.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "pass,absent,absent,absent|a=[B, C]/b=[A, C]/c=[A, B]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/observations.json)
- **fix** · finite original JVM · matched. {"return": "pass,pass,pass,pass|a=[B, C]/b=[A, C]/c=[A, B]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/observations.json)

### Control · q5

Both pins return b and retain the ordered entries C=c, A=a.

Remove B from a fresh ordinary LinkedHashMap made by the public test generator with C, B, A in insertion order.

Deleting the middle mapping from an insertion-ordered map preserves the relative position and values of the survivors.

Falsifier — A different returned value, survivor value or entry order.

Independent control — The independently known deletion of B from C,B,A.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/change-plan/receipts/b1ec58c266a243993d76d5d17c6b957b64dd043723c85ff688c442bbffac8301.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "b|[C=c, A=a]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/observations.json)
- **fix** · finite original JVM · matched. {"return": "b|[C=c, A=a]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/observations.json)

### Formal obligation · general

Detect an ordered map that moves surviving entries after removal

All supported public inputs, configurations and operation histories at this entry.

Issue #2097 describes the missing test-suite coverage. The earlier contribution #8914 reports running meta-tests against several map implementations. The landed patch here changes only the two copies of `MapRemoveTester`. Its old `testRemove_present` checked value, size and absence, allowing both orders of the survivors to escape detection. The deliberately faulty map and its two input directions are predictions for the public suite.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3, q5.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 49.8 minutes after submission.

Earlier stop in `20261201-180000-java-pr-intake-2026-guava-8919-73f7bbd8`. compile the public caller and read its registered observations on both original JVMs: registered parent q5: com.google.common.collect.testing.testers.MapRemoveTester did not load from guava-testlib-999.0.0-HEAD-jre-SNAPSHOT.jar. 

[First failed operation](runs/20261201-180000-java-pr-intake-2026-guava-8919-73f7bbd8/first-stop.json)

[`20261201-180000-java-pr-intake-2026-guava-8919-73f7bbd8` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-guava-8919-73f7bbd8.json)

[Change-plan attempt 20261201-180000-java-pr-intake-2026-guava-8919-259528ae](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/change-plan/result.json)

[`20261201-180000-java-pr-intake-2026-guava-8919-259528ae` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-guava-8919-259528ae.json)

## Setup limitation

Verify the MapRemoveTester class origin during q5 on the parent. The public comparison requires its deployment provider to load in every history. The direct map control uses the generator alone. The successor binds the common public generator and checks the origin of each actual tester leaf where one runs.

- [First failed provider check on the original parent JVM](runs/20261201-180000-java-pr-intake-2026-guava-8919-73f7bbd8/first-stop.json)

[Execution record and original classpath](runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
