# Proof Workflow review

The same external client invoking ValueMetaBase(String,int) fails access on the parent and returns the specified name and type on landed.

**Primary intent — the change was observed as predicted, on the parent and on the merge.** One binary client and the measured factory startup.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| unresolved | unknown |

[Pinned source and consumers](routing.json)

**Parent `bd9aed9af4ed`.** The original JVM observation was `{"throws": "java.lang.IllegalAccessError"}`.

**Landed revision `e4602eca94be`.** The original JVM observation was `{"return": "legacy|2"}`.

[Landed comparison](https://github.com/apache/hop/compare/bd9aed9af4ed272216d198495b50122d58ced3b1...e4602eca94bec2a89788b90252ec2c0903402449) · [Submitted PR](https://github.com/apache/hop/pull/9538) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · legacy

One external class compiled against landed receives the parent access error and succeeds on landed.

Named calibration.client.LegacyField, legacy string field name, TYPE_STRING (2).

Compile once against landed, hash the external class, observe invocation and class origin in each original JVM.

Falsifier — Different caller bytes, another linkage outcome, a wrong field or a failed factory control.

Independent control — factory

- **parent** · finite original JVM · matched. {"throws": "java.lang.IllegalAccessError"} [Evidence](runs/20261203-202000-guided-java-pr-calib-hop-9538-42a8244f/observations.json)
- **fix** · finite original JVM · matched. {"return": "legacy|2"} [Evidence](runs/20261203-202000-guided-java-pr-calib-hop-9538-42a8244f/observations.json)

### Control · factory

The public factory returns the original named string field on both sides.

Register the original annotated ValueMetaString plugin with the original registry before calling ValueMetaFactory.

Compile once against landed, hash the external class, observe invocation and class origin in each original JVM.

Falsifier — Different caller bytes, another linkage outcome, a wrong field or a failed factory control.

Independent control — factory

- **parent** · finite original JVM · matched. {"return": "factory|2"} [Evidence](runs/20261203-202000-guided-java-pr-calib-hop-9538-42a8244f/observations.json)
- **fix** · finite original JVM · matched. {"return": "factory|2"} [Evidence](runs/20261203-202000-guided-java-pr-calib-hop-9538-42a8244f/observations.json)

## Preservation and coverage

Registered controls include factory.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 26.0 minutes after submission.

[`20261203-202000-guided-java-pr-calib-hop-9538-42a8244f` job specification](../../../../../jobs/2026/12/03/20261203-202000-guided-java-pr-calib-hop-9538-42a8244f.json)

[Execution record and original classpath](runs/20261203-202000-guided-java-pr-calib-hop-9538-42a8244f/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
