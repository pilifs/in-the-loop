# Proof Workflow review

A reader positioned partway through a sequence should skip at most the characters still available, even when the request is the largest positive long.

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `841736875c17`.** The original JVM returned `{"return": "-1,98,99"}`.

**Landed revision `8b35938f9809`.** The original JVM returned `{"return": "1,-1,99"}`.

[Landed comparison](https://github.com/apache/commons-io/compare/841736875c179084964a688753c3857003e709a1...8b35938f980905e35a0f5274d0afaf5f2d5e2bd9) · [Submitted PR](https://github.com/apache/commons-io/pull/932) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent: −1 skipped, then `b`. Landed: 1 skipped, then EOF. Reset yields `c` on both.

Use `n = Long.MAX_VALUE` at index 2.

Only one character remains. On the parent, adding the request to index 2 wraps and narrowing the result yields index 1.

Falsifier — A different count, next character, or restored position.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917/change-plan/receipts/9239944933d9eed9c6acc1d933a90b8fe4ad625e9160bfb4da29d54b258163c0.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "-1,98,99"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917/observations.json)
- **fix** · finite original JVM · matched. {"return": "1,-1,99"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917/observations.json)

### Variation · q2

Parent: −2 skipped, then `a`. Landed: 1 skipped, then EOF. Reset still yields `c`.

Change only the request to `Long.MAX_VALUE - 1`.

The overflowing parent sum now narrows to zero. The remaining extent stays one.

Falsifier — The parent returns −1 again, or the landed reader rewinds.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917/change-plan/receipts/a605a611b5cebdb4fdd7fce4a76867208dbdbe8206a5f38e113fb407742ec62a.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "-2,97,99"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917/observations.json)
- **fix** · finite original JVM · matched. {"return": "1,-1,99"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917/observations.json)

### Control · q3

Both return 1, reach EOF and reset to `c`.

From the same mark request exactly 1.

The exact remaining distance fits in both arithmetic types.

Falsifier — A wrong count or position on either pin.

Independent control — Independent expected readback: The exact remaining distance fits in both arithmetic types.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917/change-plan/receipts/8dda6851340e7bf93b20d78bf7944b5440de1fa9f77f9525f112fcf568f56ae2.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "1,-1,99"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917/observations.json)
- **fix** · finite original JVM · matched. {"return": "1,-1,99"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917/observations.json)

### Challenge · q4

Both return 0 while the cursor lies beyond the current end. After regrowth the next character is `c`.

Back the reader with `StringBuilder("abc")`. After marking at index 2 shrink it to length 1, request the maximum skip, then restore `bc` and read.

Changing the backing length does not move the saved cursor. Regrowth makes its position observable.

Falsifier — A zero count followed by `b` or EOF after regrowth.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917/change-plan/receipts/75e0df0cbcc3294e4f6de07d98dca89b8e9beeb5684611004b9db01f2afee129.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "0,99"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917/observations.json)
- **fix** · finite original JVM · matched. {"return": "0,99"} [Evidence](runs/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917/observations.json)

### Formal obligation · general

A reader positioned partway through a sequence should skip at most the characters still available, even when the request is the largest positive long.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR reports the maximum-count example. The pinned tests exercise large requests, subsequences, reset, and a shrinking sequence. The adjacent-count parent result follows from Java long and int arithmetic. A count assertion alone misses cursor corruption.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 17.5 minutes after submission.

The change-plan attempt `20261201-074000-java-pr-fast-follow-commons-io-932-799417d2` first stopped at the JVM did not load the declared caller from the bound entry provider. [Original receipt](runs/20261201-074000-java-pr-fast-follow-commons-io-932-799417d2/change-plan/receipts/bfeecde62b22d533dd940c26ffba234aaa0f219fcfaaf1eac7b0aff5c79d2023.json)

[`20261201-074000-java-pr-fast-follow-commons-io-932-799417d2` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-io-932-799417d2.json)

[Change-plan attempt 20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917](runs/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-commons-io-932-b8b43917/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
