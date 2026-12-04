# Proof Workflow review

Jupiter should honor cancellation between setup callbacks and the test body while still executing cleanup.

## What this review found

**Not as predicted on the merge — 2.** The parent bore out its prediction, or was not observed, and the merge did not bear out its own.

- `q1` (Intent) · Parent should record [A-in,A-out,B,test,after]. Merge should record [A-in,A-out,after]. The parent `d5bb51782c9c` returned `[A-in, A-out, B, test, after]`. The merge `7d2f611ee153` returned `[A-in, A-out]`, where it was predicted to return `[A-in, A-out, after]`. [Claim](#intent--q1) · [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/observations.json) · candidate [`RC-8c69506abe`](../../../../../review-candidates.md#rc-8c69506abe)
- `q2` (Variation) · Parent should record [B,A-in,A-out,test,after]; merge [B,A-in,A-out,after]. The parent `d5bb51782c9c` returned `[B, A-in, A-out, test, after]`. The merge `7d2f611ee153` returned `[B, A-in, A-out]`, where it was predicted to return `[B, A-in, A-out, after]`. [Claim](#variation--q2) · [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/observations.json) · candidate [`RC-52103eaf3c`](../../../../../review-candidates.md#rc-52103eaf3c)

**Primary intent — the parent behaves as predicted; the merge does not.**

**Parent `d5bb51782c9c`.** The original JVM returned `{"return": "[A-in, A-out, B, test, after]"}`.

**Landed revision `7d2f611ee153`.** The original JVM returned `{"return": "[A-in, A-out]"}`.

The additional runtime on both original revisions passed its offline setup operation `90234648adde`. [Runtime setup and artifact digests](runtime-setup.json)

[Landed comparison](https://github.com/junit-team/junit-framework/compare/d5bb51782c9c66addfdecb22b9cd7cdd1609f57b...7d2f611ee153f8cf031ef03093c393c26520ad6d) · [Submitted PR](https://github.com/junit-team/junit-framework/pull/6281) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent should record [A-in,A-out,B,test,after]. Merge should record [A-in,A-out,after].

Register A then B.

Cancellation is cooperative. The callback already executing can finish. The next before callback and test body should be skipped while cleanup still runs.

Falsifier — The merge cuts off A, enters B or the test, or omits cleanup.

Independent control — q3

The change plan reports **refuted** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/change-plan/receipts/5b8f169d56df35356b2797fac039ed853d2749e3aa1ada508ec318be20698ca4.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[A-in, A-out, B, test, after]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/observations.json)
- **fix** · finite original JVM · unexpected difference. {"return": "[A-in, A-out]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/observations.json)

### Variation · q2

Parent should record [B,A-in,A-out,test,after]; merge [B,A-in,A-out,after].

Reverse only the @ExtendWith registration order to B then A.

Declarative registration fixes extension order; B is already complete when A cancels.

Falsifier — The merge drops the earlier B, admits the test, or puts cleanup before A-out.

Independent control — q3

The change plan reports **refuted** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/change-plan/receipts/e8364874198958658f171922860e048f68ff3f3654f60c60540742ec643c66fc.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[B, A-in, A-out, test, after]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/observations.json)
- **fix** · finite original JVM · unexpected difference. {"return": "[B, A-in, A-out]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/observations.json)

### Control · q3

Both record [A-in,A-out,B,test,after].

Use the A-then-B registration with A recording the same two markers but leaving the token untouched.

Normal lifecycle order supplies the baseline and checks the fixture can execute the body.

Falsifier — Missing or reordered events on either pin.

Independent control — Independent expected readback: Normal lifecycle order supplies the baseline and checks the fixture can execute the body.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/change-plan/receipts/c336dbdbf8a35b28591cb0c85c29e220128e3fd64044ffae1564be9147b86e77.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[A-in, A-out, B, test, after]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/observations.json)
- **fix** · finite original JVM · matched. {"return": "[A-in, A-out, B, test, after]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/observations.json)

### Challenge · q4

Both should record [A-in,A-out,B,T-in,T-out,after].

Move the cancellation into the test body between markers T-in and T-out. Keep both before callbacks non-cancelling and the same cleanup.

A late request cannot roll back completed setup or interrupt a running method. Cleanup is still owed.

Falsifier — A skipped marker or cleanup on either pin.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/change-plan/receipts/f6890a3274aeb60bb1ad4b9585d3b71006c0419c46723cf1067cac0ed397e8cd.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[A-in, A-out, B, T-in, T-out, after]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/observations.json)
- **fix** · finite original JVM · matched. {"return": "[A-in, A-out, B, T-in, T-out, after]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/observations.json)

### Narrower obligation · q5

An extension AfterEachCallback still runs after a BeforeEachCallback cancels the test. The annotated AfterEach method and extension callback have distinct positions in the landed execution.

The A-then-B cancellation history, with an AfterEachCallback on the same extension A and a separately observable annotated AfterEach method.

TestMethodTestDescriptor invokes extension after-each callbacks outside its shouldContinue guard. The annotated after-each methods are inside the outer guard. This predicts different callback traces.

Falsifier — The landed extension cleanup is omitted, the annotated method runs, or the current before callback stops before its return marker.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/change-plan/receipts/018c47903df32d464a72361f38b7220bdc9311bb40c53a58308f46cd9a8c3861.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[A-in, A-out, B, test, after, after-callback]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/observations.json)
- **fix** · finite original JVM · matched. {"return": "[A-in, A-out, after-callback]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/observations.json)

### Formal obligation · general

Jupiter should honor cancellation between setup callbacks and the test body while still executing cleanup.

All supported inputs and caller histories at this public entry on the two pinned revisions.

The PR and issue #6268 distinguish cancellation before node preparation from cancellation inside a running lifecycle. ExecutionCancellationTests exercise user lifecycle stages. A successful launcher return alone cannot show which callbacks ran.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 2 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 57.0 minutes after submission.

Attempt `20261201-074000-java-pr-fast-follow-junit-framework-6281-be0e16b7` used an earlier registration. [Original execution](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-be0e16b7/execution.json)

[Change-plan attempt 20261201-074000-java-pr-fast-follow-junit-framework-6281-be0e16b7](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-be0e16b7/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-junit-framework-6281-be0e16b7` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-junit-framework-6281-be0e16b7.json)

[Change-plan attempt 20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/fresh-builds.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-junit-framework-6281-7976ad14/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
