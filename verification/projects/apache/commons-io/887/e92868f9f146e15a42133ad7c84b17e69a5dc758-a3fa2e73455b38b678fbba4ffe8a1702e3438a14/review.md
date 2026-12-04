# Proof Workflow review

Accept mixed option types when opening an in-memory channel

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Both are predicted to read back [30,20] at length 2. Reading APPEND in its standard end-of-content sense would produce [10,20,30]. Both revisions returned `1|1|2|2|[30, 20]`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/observations.json) · candidate [`RC-ef4f850691`](../../../../../review-candidates.md#rc-ef4f850691)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `e92868f9f146`.** The original JVM observation was `{"return": "ClassCastException"}`.

**Landed revision `a3fa2e73455b`.** The original JVM observation was `{"return": "1|1|2|2|[30, 20]"}`.

[Landed comparison](https://github.com/apache/commons-io/compare/e92868f9f146e15a42133ad7c84b17e69a5dc758...a3fa2e73455b38b678fbba4ffe8a1702e3438a14) · [Submitted PR](https://github.com/apache/commons-io/pull/887) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent fails to construct with ClassCastException. Landed writes one byte and reads [30,20].

Options [WRITE,NOFOLLOW_LINKS], using StandardOpenOption and LinkOption.

Java enum constants from unrelated enum classes cannot be sorted by their natural comparison. Only WRITE affects writability here.

Falsifier — Failure on either landed write or readback, or changed length.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/change-plan/receipts/2aa1039258ace1c921bdde784aca905ba05451167c233a7ad1c7c0294aeab828.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "ClassCastException"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/observations.json)
- **fix** · finite original JVM · matched. {"return": "1|1|2|2|[30, 20]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/observations.json)

### Variation · q2

Parent still fails construction with ClassCastException. Landed again reads [30,20].

Reverse only the options to [NOFOLLOW_LINKS,WRITE].

Option membership is invariant under reversal.

Falsifier — The writable result depends on enumeration order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/change-plan/receipts/3aa9122faf6a49db7f62f9ad057adf2e5fea97d1b6ae8a87110d64516478b35d.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "ClassCastException"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/observations.json)
- **fix** · finite original JVM · matched. {"return": "1|1|2|2|[30, 20]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/observations.json)

### Control · q3

Both throw NonWritableChannelException, leave position zero, and read [10,20].

Use READ alone. Attempt a write, then read.

A read-only channel must reject writes without modifying bytes.

Falsifier — Successful write or changed position/content.

Independent control — Independent expected readback: A read-only channel must reject writes without modifying bytes.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/change-plan/receipts/57925d77bd0a63668f07e6921271ed620330195f0f5ee4795ab0a265fb5df3f6.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NonWritableChannelException|0|2|2|[10, 20]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/observations.json)
- **fix** · finite original JVM · matched. {"return": "NonWritableChannelException|0|2|2|[10, 20]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/observations.json)

### Challenge · q4

Parent throws ClassCastException before yielding a channel. Landed constructs, rejects the write and reads [10,20].

With [NOFOLLOW_LINKS,READ], observe the same read-only post-failure state.

An unrelated option must not grant write access.

Falsifier — A writable mixed read-only channel or loss of the original bytes.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/change-plan/receipts/b26b7e29083ce895ef70f3e89dc61f5aff84585b82ae5bed1bd396190668adb0.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "ClassCastException"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/observations.json)
- **fix** · finite original JVM · matched. {"return": "NonWritableChannelException|0|2|2|[10, 20]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/observations.json)

### Remaining defect · q5

Both are predicted to read back [30,20] at length 2. Reading APPEND in its standard end-of-content sense would produce [10,20,30].

Use APPEND alone and write [30] immediately to the existing two-byte array.

The constructor only sets a writable flag and positional writes start at zero. This tests the meaning of APPEND beyond accepting that option.

Falsifier — The landed channel appends without an explicit seek and has length 3.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/change-plan/receipts/56d6f6b90130465fff6493a6e3d0d6c6e0f17d853e0925e1047114ca98579f9e.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "1|1|2|2|[30, 20]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/observations.json)
- **fix** · finite original JVM · matched. {"return": "1|1|2|2|[30, 20]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/observations.json)

### Formal obligation · general

Accept mixed option types when opening an in-memory channel

All supported public inputs, configurations and operation histories at this entry.

ByteArraySeekableByteChannelTest covers heterogeneous read-only and writable option arrays. The PR reports its test run. A successful get() alone cannot establish access permissions or byte preservation. APPEND semantics on this in-memory channel remain a separate question.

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
The first useful job result arrived 33.7 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-commons-io-887-3218f654](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-commons-io-887-3218f654` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-commons-io-887-3218f654.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-commons-io-887-3218f654/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
