# Proof Workflow review

Use a getter annotated for both map keys and scalar values in either context

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `b4bd3ef340c1`.** The original JVM observation was `{"return": "InvalidDefinitionException|0"}`.

**Landed revision `a95ad4fc2e30`.** The original JVM observation was `{"return": "[\"va\",\"vb\"]"}`.

[Landed comparison](https://github.com/FasterXML/jackson-databind/compare/b4bd3ef340c123aef0d77eb2973a1b7fb23e6e44...a95ad4fc2e30708bfae411e4b313129852d47c51) · [Submitted PR](https://github.com/fasterxml/jackson-databind/pull/6241) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent fails with InvalidDefinitionException on the first outer value. Landed emits the JSON array of strings ["va","vb"] in order.

List [A,B] as ordinary values

@JsonValue selects the nested value accessor and List order is contractual. The PR identifies the getter being registered only for keys.

Falsifier — Empty objects, key strings, a reversed list or rejection on landed.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e/change-plan/receipts/b089d5613aff0a7829731a3a914184e808cc7cb92d39cfd0d419ca2226550c11.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "InvalidDefinitionException|0"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e/observations.json)
- **fix** · finite original JVM · matched. {"return": "[\"va\",\"vb\"]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e/observations.json)

### Variation · q2

Parent fails on B. Landed yields ["vb","va"].

Reverse only the list order to [B,A]

The selected scalar belongs to the current instance, including after a serializer has been cached.

Falsifier — Landed repeats the first scalar or retains the original order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e/change-plan/receipts/60041149d78056ed03c48fea9027b666876ed6f530e5b3eb0ef4cbd48d78b22d.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "InvalidDefinitionException|0"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e/observations.json)
- **fix** · finite original JVM · matched. {"return": "[\"vb\",\"va\"]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e/observations.json)

### Control · q3

Both yield the one property ka with string value ok.

Serialize a singleton map mapping A to the literal string ok

@JsonKey already governed the key path before the change.

Falsifier — A field called va or an empty key.

Independent control — Independent expected readback: @JsonKey already governed the key path before the change.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e/change-plan/receipts/537e7cea12c033db339996573ad60c8593f36d8165a89e695f7b0a1471d20d04.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "{\"ka\":\"ok\"}"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e/observations.json)
- **fix** · finite original JVM · matched. {"return": "{\"ka\":\"ok\"}"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e/observations.json)

### Challenge · q4

Parent fails on the first map value. Landed gives (ka,vb) then (kb,va) and the object ends.

Serialize a LinkedHashMap mapping A→B then B→A. Read its output with an independent streaming parser and record field names and text values in sequence

One graph uses both key and value accessors on both objects. Field order follows LinkedHashMap with key sorting disabled by default.

Falsifier — Correct root-list result but wrong field/value pairing or an extra property.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e/change-plan/receipts/23b7dd8d2c0f6c3ba6a0da5defc29b484e0a75cb4309cf563563223985996013.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "InvalidDefinitionException|-1"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e/observations.json)
- **fix** · finite original JVM · matched. {"return": "[START_OBJECT, FIELD_NAME=ka, VALUE_STRING=vb, FIELD_NAME=kb, VALUE_STRING=va, END_OBJECT]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e/observations.json)

### Formal obligation · general

Use a getter annotated for both map keys and scalar values in either context

All supported public inputs, configurations and operation histories at this entry.

The PR reports an empty-bean InvalidDefinitionException and gives results for its Java 21 verification. The regression distinguishes root, key, map-value and disabled-annotation cases. Key-only serialization by itself cannot expose the defect.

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
The first useful job result arrived 34.5 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e](runs/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-jackson-databind-624-c1bb6a4e/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
