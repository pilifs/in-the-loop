# Proof Workflow review

Stopping an output-stream appender should finish the encoded stream and stop the encoder.

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q7` · Predict one close attempt and a reported failure on both, with the stream still retained and open. The parent leaves the encoder running. The merge stops the encoder despite the unclosed stream. The parent `1c6f0bd52888` returned `HXF,false,true,[footer, close]|true,true`. The merge `564e55695d01` returned `HXF,false,false,[footer, close, stop:true]|true,true`. [Claim](#remaining-defect--q7) · [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/observations.json) · candidate [`RC-f377f54567`](../../../../../review-candidates.md#rc-f377f54567)

**Left in place by the pull request — 2.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Both are predicted to mark the appender stopped on the write error and return from stop with the stream still unclosed and encoder still started. Both revisions returned `H,false,true,[]`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/observations.json) · candidate [`RC-93572f87a6`](../../../../../review-candidates.md#rc-93572f87a6)
- `q6` · On both pins the exception is predicted to escape, with the stream open and encoder and appender still started. Both revisions returned `IllegalStateException|HX,true,true,[footer]`. [Claim](#remaining-defect--q6) · [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/observations.json) · candidate [`RC-936b9f5c3a`](../../../../../review-candidates.md#rc-936b9f5c3a)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `1c6f0bd52888`.** The original JVM returned `{"return": "HXF,false,true,[footer, close]|HXF,false,false,[footer, close, stop:true]"}`.

**Landed revision `564e55695d01`.** The original JVM returned `{"return": "HXF,false,false,[footer, close, stop:true]|HXF,false,false,[footer, close, stop:true, stop:false]"}`.

[Landed comparison](https://github.com/qos-ch/logback/compare/1c6f0bd528882cfb75e760116f3c5f5f0e277ae3...564e55695d01fe9aea9c14f28997f53e79f2c610) · [Submitted PR](https://github.com/qos-ch/logback/pull/1072) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

The appender stop emits `F` then closes on both. Before, its return leaves appender stopped and encoder started. The explicit stop releases it. After, appender stop itself releases the encoder following close, leaving both stopped at return. Final bytes are `HXF`.

Stop the appender first, then explicitly stop the encoder.

A footer must still be writable before closing. An independent lifecycle read between the calls identifies the owner of cleanup.

Falsifier — Merged appender stop returns with an active encoder, stops it before close, or changes byte order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/change-plan/receipts/c858615bcaea518c8bb93c1e1c1eec08941a4bec7c7600e9379bb68ab9bb4615.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "HXF,false,true,[footer, close]|HXF,false,false,[footer, close, stop:true]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/observations.json)
- **fix** · finite original JVM · matched. {"return": "HXF,false,false,[footer, close, stop:true]|HXF,false,false,[footer, close, stop:true, stop:false]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/observations.json)

### Variation · q2

Both record effective encoder stop, footer, then stream close. The merged appender adds zero encoder-stop calls to an already stopped encoder. Both flags end false and bytes are `HXF`.

Reverse only the two stop calls: explicitly stop encoder first, then appender.

The encoder supplies its fixed footer even when inactive. Its prior public state makes the guard observable.

Falsifier — Either merged order differs or the appender calls the inactive encoder’s stop again.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/change-plan/receipts/c70132acce3480f0f8c735efe1114bfae9afa8c2324d0442172d268db1abab98.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "HXF,false,false,[stop:true, footer, close]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/observations.json)
- **fix** · finite original JVM · matched. {"return": "HXF,false,false,[stop:true, footer, close]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/observations.json)

### Control · q3

Both expose emitted bytes `HX`, both flags true, and zero closes and encoder-stop calls.

After start and one append, inspect state before either stop.

Stopping semantics should not change ordinary event encoding or ownership while open.

Falsifier — A missing header/event or a premature stop or close.

Independent control — Independent expected readback: Stopping semantics should not change ordinary event encoding or ownership while open.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/change-plan/receipts/6f61f934953a29d4843103967087a4f239de65a415e26987761c193514f34c08.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "HX,true,true,[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/observations.json)
- **fix** · finite original JVM · matched. {"return": "HX,true,true,[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/observations.json)

### Challenge · q4

Before, no encoder stop and one close in total. After, one encoder stop and one close in total. Both retain `HXF`.

After appender stop call appender stop again, without explicitly stopping the encoder.

Repeated stop on the stopped appender should not append a second footer or repeat cleanup.

Falsifier — The second stop changes the output or callback counts.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/change-plan/receipts/e63c0f83763b8178688dbba563dc4ac2cfa95b9bce13a8bd669b1648f45d4643.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "HXF,false,true,[footer, close]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/observations.json)
- **fix** · finite original JVM · matched. {"return": "HXF,false,false,[footer, close, stop:true]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/observations.json)

### Remaining defect · q5

Both are predicted to mark the appender stopped on the write error and return from stop with the stream still unclosed and encoder still started.

Make the stream throw `IOException` only when writing event byte `X`. Leave header/footer/close operational. Append once, then call `appender.stop()`.

`subAppend` clears the started flag on I/O failure. The subsequent public stop checks that flag before performing either cleanup.

Falsifier — The merge releases both resources after this write failure.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/change-plan/receipts/09e62f0d95e4cd007c7214d060edad15919b3ff965d1c8bee4dd40cf78dd9824.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "H,false,true,[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/observations.json)
- **fix** · finite original JVM · matched. {"return": "H,false,true,[]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/observations.json)

### Remaining defect · q6

On both pins the exception is predicted to escape, with the stream open and encoder and appender still started.

Instead have `footerBytes()` throw an unchecked `IllegalStateException` while the encoder and appender are running. Invoke appender stop once.

Footer generation precedes close and lifecycle transitions. The exception handling there covers `IOException` only.

Falsifier — The exception is handled or resource readbacks show successful cleanup.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/change-plan/receipts/68d64457539dc9da20dd013e8f990b0dd2235e19d64f1e34fcdcf0aa78f6efb8.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "IllegalStateException|HX,true,true,[footer]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/observations.json)
- **fix** · finite original JVM · matched. {"return": "IllegalStateException|HX,true,true,[footer]"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/observations.json)

### Remaining defect · q7

Predict one close attempt and a reported failure on both, with the stream still retained and open. The parent leaves the encoder running. The merge stops the encoder despite the unclosed stream.

Have the first close() throw IOException without closing the recording stream. A second close would succeed. Call appender.stop() twice, then inspect getOutputStream(), status events and close count.

The stream field is cleared only after successful close. Once the appender is stopped its guard suppresses another cleanup attempt.

Falsifier — A successful retry through stop(), a released stream, or a different final lifecycle state.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/change-plan/receipts/f085561fe6d06521e916ee797bd6af54c5f162569867e5361ed1dd39a129352e.json) · [Change plan](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "HXF,false,true,[footer, close]|true,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/observations.json)
- **fix** · finite original JVM · matched. {"return": "HXF,false,false,[footer, close, stop:true]|true,true"} [Evidence](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/observations.json)

### Formal obligation · general

Stopping an output-stream appender should finish the encoded stream and stop the encoder.

All supported inputs and caller histories at this public entry on the two pinned revisions.

`OutputStreamAppenderEncoderLifeCycleTest` checks the two encoder states. The PR associates the old behavior with accumulated encoder resources on reconfiguration. The observation measures lifecycle ownership without a heap-growth benchmark. The two exceptional paths remain predictions.

Falsifier — One in-domain caller history that contradicts the public contract.

Independent control — q3

- **parent** · open · open. The registered finite histories do not exhaust the public input and startup domain.
- **fix** · open · open. The registered finite histories do not exhaust the public input and startup domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 31.5 minutes after submission.

[Change-plan attempt 20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/change-plan/result.json)

[`20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7` job specification](../../../../../jobs/2026/12/01/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7.json)

[Execution record and original classpath](runs/20261201-074000-java-pr-fast-follow-logback-1072-e670dfa7/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
