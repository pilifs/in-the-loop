# Proof Workflow review

Update an AtomicReference when the value deserializer has no update opinion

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

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/change-plan/receipts/1369cdaf5fe383f949926052bad114b7361f5c1e2ee5c99e2bb1cffa876c6503.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NullPointerException|a"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|b|b"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/observations.json)

### Variation · q2

Both return the original ref containing "b".

Change only the update opinion to Boolean.TRUE.

An affirmative response selects the merge route on both pins.

Falsifier — Either pin throws or fails to update the supplied holder.

Independent control — q3

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — Compare the parent readback for ['2'] with the registered prediction. Expected {'return': 'true|b|b'}, observed {'return': 'NullPointerException|a'}. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/change-plan/receipts/82604da8df5dd2c0f552128f6b783e007920ec09af47e07422fe11a34f4ce6d1.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/change-plan/result.json)

- **parent** · finite original JVM · unexpected difference. {"return": "NullPointerException|a"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|b|b"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/observations.json)

### Control · q3

Both return the original holder with a newly deserialized "b".

Use Boolean.FALSE with the same input.

The value may be replaced while its enclosing reference is updated.

Falsifier — The supplied reference retains "a" or identity changes.

Independent control — Independent expected readback: The value may be replaced while its enclosing reference is updated.

The change plan reports **open** for this enumerated pair of caller histories. First unresolved operation — Compare the parent readback for ['3'] with the registered prediction. Expected {'return': 'true|b|b'}, observed {'return': 'NullPointerException|a'}. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/change-plan/receipts/2b45c0f6e0680fa6d25a129dd8457c219d30368c06124c762422cb05fbcc78b3.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/change-plan/result.json)

- **parent** · finite original JVM · unexpected difference. {"return": "NullPointerException|a"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|b|b"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/observations.json)

### Challenge · q4

Parent alias remains "a" after failure. Landed alias reads "b".

Keep the null opinion and add a second Java alias pointing to the original holder. Read that alias immediately after the call.

Observation through an independent alias distinguishes mutation from a replacement holder.

Falsifier — The return looks right but the alias has stale contents.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/change-plan/receipts/32cbb5e51ed125ec92878c723af9a8c20a47d4e2c43e956d7c3bd642d3cef4e6.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NullPointerException|a"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|b|b"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/observations.json)

### Remaining defect · q5

Parent still fails and the original remains empty. Landed is predicted to return a different AtomicReference holding "b" while the original stays empty.

Keep the null opinion and change the holder's initial value to null.

The empty-content branch calls referenceValue, bypassing updateReference. This loses the updating reader's holder identity.

Falsifier — Landed fills the original and returns that same reference.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/change-plan/receipts/1c127934371472e7b4dec4cbb1cf552efca1e87d49eda6f79c23ef5be37c84f9.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NullPointerException|null"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/observations.json)
- **fix** · finite original JVM · matched. {"return": "false|b|null"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/observations.json)

### Formal obligation · general

Update an AtomicReference when the value deserializer has no update opinion

All supported public inputs, configurations and operation histories at this entry.

The issue and landed regression cover the unknown opinion with non-null prior content. The older failure and the new empty-holder prediction follow different branches. Reading only the returned contents hides the second discrepancy.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 2 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 34.8 minutes after submission.

The change-plan attempt `20261201-142000-java-pr-project-dept-jackson-databind-646-70488189` first stopped at Compare the parent readback for ['2'] with the registered prediction. Expected {'return': 'true|b|b'}, observed {'return': 'NullPointerException|a'}. [Original receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/change-plan/receipts/82604da8df5dd2c0f552128f6b783e007920ec09af47e07422fe11a34f4ce6d1.json)

[`20261201-142000-java-pr-project-dept-jackson-databind-646-70488189` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-jackson-databind-646-70488189/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
