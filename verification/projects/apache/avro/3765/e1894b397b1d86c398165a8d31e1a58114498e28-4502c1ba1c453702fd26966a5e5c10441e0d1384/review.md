# Proof Workflow review

Register a record before resolving its fields while keeping dependency order

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `e1894b397b1d`.** The original JVM observation was `{"return": "[A:false, B:false]|[Leaf, A, B]|[A, B]"}`.

**Landed revision `4502c1ba1c45`.** The original JVM observation was `{"return": "[A:true, B:true]|[Leaf, A, B]|[A, B]"}`.

[Landed comparison](https://github.com/apache/avro/compare/e1894b397b1d86c398165a8d31e1a58114498e28...4502c1ba1c453702fd26966a5e5c10441e0d1384) · [Submitted PR](https://github.com/apache/avro/pull/3765) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent hook trace [A:false,B:false] → landed [A:true,B:true]. Both return named types [Leaf,A,B] with request types [A,B].

Parameters [A,B] sharing Leaf.

A schema must be available by name while its fields are being resolved. Its completed definition belongs after the definitions it depends on.

Falsifier — No registration is visible on the merge, or the type list moves Leaf after either container.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3765-eff0735d/change-plan/receipts/0046b4e644b28594d11afb4bfc0957eb1a4e886249e8b09f350f2e85566a217e.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3765-eff0735d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[A:false, B:false]|[Leaf, A, B]|[A, B]"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3765-eff0735d/observations.json)
- **fix** · finite original JVM · matched. {"return": "[A:true, B:true]|[Leaf, A, B]|[A, B]"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3765-eff0735d/observations.json)

### Variation · q2

Parent [B:false,A:false] → landed [B:true,A:true]. Both return types [Leaf,B,A] and request [B,A].

Reverse only the parameter order in the same one-method protocol.

The resolver visits parameters in declaration order while emitting each shared type once.

Falsifier — Registration occurs for only the first argument, the type list is sorted by class name, or Leaf appears twice.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3765-eff0735d/change-plan/receipts/b538ecec0437637a882cc9e9c3aec029c70e11746ef85bff673db404952272e9.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3765-eff0735d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[B:false, A:false]|[Leaf, B, A]|[B, A]"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3765-eff0735d/observations.json)
- **fix** · finite original JVM · matched. {"return": "[B:true, A:true]|[Leaf, B, A]|[B, A]"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3765-eff0735d/observations.json)

### Control · q3

Both return INT and the hook trace stays empty.

Obtain getSchema(int.class) through the same extension instance with an empty recording list.

A primitive declares no record fields.

Falsifier — An unexpected callback or record type.

Independent control — Independent expected readback: A primitive declares no record fields.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3765-eff0735d/change-plan/receipts/d3355218bfd67ea3cac3154ad6f9a1157b26572810005461420655e78d541ace.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3765-eff0735d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "INT|[]"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3765-eff0735d/observations.json)
- **fix** · finite original JVM · matched. {"return": "INT|[]"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3765-eff0735d/observations.json)

### Challenge · q4

Both give the same named Leaf definition with value of type INT and the protocol still enumerates [Leaf,A,B].

Through the ordinary uninstrumented ReflectData read the original protocol. Fetch the field schema for each containing type by public field lookup and inspect both child types.

The extension only observed the registry. Independent consumers must still receive complete field definitions and a usable order.

Falsifier — A child points at an empty, incomplete or differently named schema.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-avro-3765-eff0735d/change-plan/receipts/7fe7c73110d397125e7e586448843a2a7723dd38345bad58a53909c9f9775f4a.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-avro-3765-eff0735d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[Leaf, A, B]|[Leaf:INT, Leaf:INT]"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3765-eff0735d/observations.json)
- **fix** · finite original JVM · matched. {"return": "[Leaf, A, B]|[Leaf:INT, Leaf:INT]"} [Evidence](runs/20261201-142000-java-pr-project-dept-avro-3765-eff0735d/observations.json)

### Formal obligation · general

Register a record before resolving its fields while keeping dependency order

All supported public inputs, configurations and operation histories at this entry.

AVRO-4209 reports the historical failure on recursive POJOs. The pinned TestReflect checks nullable child branches point to the root. The trace above observes the changed registration timing directly on a bounded acyclic schema, with no recursion needed. A successful getProtocol alone would miss that timing.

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
The first useful job result arrived 37.0 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-avro-3765-eff0735d](runs/20261201-142000-java-pr-project-dept-avro-3765-eff0735d/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-avro-3765-eff0735d` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-avro-3765-eff0735d.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-avro-3765-eff0735d/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
