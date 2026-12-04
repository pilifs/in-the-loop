# Proof Workflow review

Update an AtomicReference when the value deserializer has no update opinion

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · Parent still fails and the original remains empty. Landed is predicted to return a different AtomicReference holding "b" while the original stays empty. The parent `03bfcb748120` returned `NullPointerException|null`. The merge `1019408ac599` returned `false|b|null`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json) · candidate [`RC-c0448d264d`](../../../../../review-candidates.md#rc-c0448d264d)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `03bfcb748120`.** The original JVM observation was `{"return": "NullPointerException|a"}`.

**Landed revision `1019408ac599`.** The original JVM observation was `{"return": "true|b|b"}`.

[Landed comparison](https://github.com/FasterXML/jackson-databind/compare/03bfcb7481207dc53e6d09be6389bad77576f0e4...1019408ac599fe3a283791a64fad6f2f5cb58b3c) · [Submitted PR](https://github.com/fasterxml/jackson-databind/pull/6462) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent fails with NullPointerException at the update decision (inspect the cause if wrapped) and ref still contains "a". Landed returns the original ref containing "b".

supportsUpdate returns null.

Null means capability unknown. The pinned test asserts reference identity and content.

Falsifier — A different value or reference is returned, or the failed call modifies its input.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/receipts/0d22b6debb6910f82e67257c6dcdc3b240da49b2d3c13dd765321ed7eaf9aede.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NullPointerException|a"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|b|b"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json)

### Variation · q2

Both return the original ref containing "b".

Change only the update opinion to Boolean.TRUE.

An affirmative response selects the merge route on both pins.

Falsifier — Either pin throws or fails to update the supplied holder.

Independent control — q3

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — Compare the parent readback for ['2'] with the registered prediction. Expected {'return': 'true|b|b'}, observed {'return': 'NullPointerException|a'}. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/receipts/8f069246aff4ffcffd26ba9542697fd150e736e51e2f2eba3564dc0943050cb7.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/result.json)

- **parent** · finite original JVM · unexpected difference. {"return": "NullPointerException|a"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|b|b"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json)

### Control · q3

Both return the original holder with a newly deserialized "b".

Use Boolean.FALSE with the same input.

The value may be replaced while its enclosing reference is updated.

Falsifier — The supplied reference retains "a" or identity changes.

Independent control — Independent expected readback: The value may be replaced while its enclosing reference is updated.

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — Compare the parent readback for ['3'] with the registered prediction. Expected {'return': 'true|b|b'}, observed {'return': 'NullPointerException|a'}. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/receipts/cf8af2b5f7512f192abb2500c342d76a49b2ea241531f1b72daeb68877aa8345.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/result.json)

- **parent** · finite original JVM · unexpected difference. {"return": "NullPointerException|a"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|b|b"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json)

### Challenge · q4

Parent alias remains "a" after failure. Landed alias reads "b".

Keep the null opinion and add a second Java alias pointing to the original holder. Read that alias immediately after the call.

Observation through an independent alias distinguishes mutation from a replacement holder.

Falsifier — The return looks right but the alias has stale contents.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/receipts/0237f0460e84c1dfb5f508dc1df772ff43b5930772223bc96ecb8e6600165eed.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NullPointerException|a"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|b|b"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json)

### Remaining defect · q5

Parent still fails and the original remains empty. Landed is predicted to return a different AtomicReference holding "b" while the original stays empty.

Keep the null opinion and change the holder's initial value to null.

The empty-content branch calls referenceValue, bypassing updateReference. This loses the updating reader's holder identity.

Falsifier — Landed fills the original and returns that same reference.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/receipts/9e72ada5841e0c117c0dadaa94f8ae80d6ef4a719377c29f338ed8352f6bcc07.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NullPointerException|null"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json)
- **fix** · finite original JVM · matched. {"return": "false|b|null"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json)

### Control · q6

Both original mappers return a distinct holder containing b and leave the original a unchanged.

Non-updating reader with explicit AtomicReference<String> type, JSON string b, and a separate holder containing a.

Ordinary typed deserialization constructs a value, independently of whether an updater consults its custom value deserializer.

Falsifier — The read fails, mutates the separate holder or returns anything other than b.

Independent control — Independent construction and alias readback.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/receipts/b24ecb231596bd23d4bf4631a1cdc7fa3c8628b32fa628ade3f1faf6574cad85.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "b|a|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json)
- **fix** · finite original JVM · matched. {"return": "b|a|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json)

### Narrower obligation · q7

Both pins consult the custom true opinion and update the same holder to b.

Supply the AtomicReference<String> JavaType to readerFor(...).withValueToUpdate(holder). The registered StringDeserializer reports true and records every supportsUpdate call.

An explicit JavaType retains the element class when selecting the reference content deserializer. The holder alias reads the independent poststate.

Falsifier — The hook is absent or repeated, an exception escapes, or either the identity or the new content differs.

Independent control — q6

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/receipts/c47483fa5687dfc23851bc5812e202ab675b23b53113d301bed17a7047567c19.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true|b|b|[true]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|b|b|[true]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json)

### Narrower obligation · q8

Both pins consult the custom false opinion and update the same holder to b.

Supply the AtomicReference<String> JavaType to readerFor(...).withValueToUpdate(holder). The registered StringDeserializer reports false and records every supportsUpdate call.

An explicit JavaType retains the element class when selecting the reference content deserializer. The holder alias reads the independent poststate.

Falsifier — The hook is absent or repeated, an exception escapes, or either the identity or the new content differs.

Independent control — q6

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/receipts/1c806c8e5b9519dc4344cfcef282bd3fcb962348ad3f09b7ef0630f99b6747f2.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true|b|b|[false]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|b|b|[false]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json)

### Narrower obligation · q9

The erased updating reader does not consult this StringDeserializer. Parent fails before changing a and the landing fills the original holder with b.

Use readerForUpdating on a plain AtomicReference with a false-opinion recording StringDeserializer. Record callback invocations alongside outcome and independent alias.

ObjectMapper.readerForUpdating derives its JavaType from the raw receiver class. Selecting a generic content deserializer does not make the configured string hook observable.

Falsifier — The custom hook is called or a pin yields a different holder state.

Independent control — q6

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/receipts/4e03f4350dd40ff297404b0437648824293346b4be228a31e241a7c142fca5cc.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NullPointerException|a|[]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|b|b|[]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/observations.json)

### Formal obligation · general

Update an AtomicReference when the value deserializer has no update opinion

All supported public inputs, configurations and operation histories at this entry.

The issue and landed regression cover the unknown opinion with non-null prior content. The older failure and the new empty-holder prediction follow different branches. Reading only the returned contents hides the second discrepancy.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3, q6.

The finite observations recorded 2 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 34.8 minutes after submission.

Attempt `20261201-142000-java-pr-project-dept-jackson-databind-646-70488189` used an earlier registration. [Original execution](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/execution.json)

The change-plan attempt `20261201-142000-java-pr-project-dept-jackson-databind-646-70488189` first stopped at Compare the parent readback for ['2'] with the registered prediction. Expected {'return': 'true|b|b'}, observed {'return': 'NullPointerException|a'}. [Original receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/change-plan/receipts/82604da8df5dd2c0f552128f6b783e007920ec09af47e07422fe11a34f4ce6d1.json)

[`20261201-142000-java-pr-project-dept-jackson-databind-646-70488189` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189.json)

The change-plan attempt `20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8` first stopped at Compare the parent readback for ['2'] with the registered prediction. Expected {'return': 'true|b|b'}, observed {'return': 'NullPointerException|a'}. [Original receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/change-plan/receipts/8f069246aff4ffcffd26ba9542697fd150e736e51e2f2eba3564dc0943050cb7.json)

[`20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8.json)

## Paired-check limitation

The change plan requires the original parent to satisfy its frozen prediction before it can qualify the change. The independent caller confirmed the differing parent result in this attempt. [First operation and receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/change-plan/receipts/82604da8df5dd2c0f552128f6b783e007920ec09af47e07422fe11a34f4ce6d1.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-661c40e8/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
