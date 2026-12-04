# Proof Workflow review

Apply the content deserializer before the string-list converter

**Primary intent — open on both revisions.**

**Parent `93a315d523ce`.** Open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent. The exact-source projection has separately registered support dependencies.

**Landed revision `f0354a00b2ec`.** Open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent. The exact-source projection has separately registered support dependencies.

[Landed comparison](https://github.com/FasterXML/jackson-databind/compare/93a315d523ce8e065595984bad86e9547658245a...f0354a00b2eccc6aaca6c3a0d4d184d9a6c88625) · [Submitted PR](https://github.com/fasterxml/jackson-databind/pull/6048) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent ["AB!","CD!"] → landed ["ab!","cd!"].

JSON texts array ["ab","cd"]

Uppercase plus punctuation records the first callback and lowercase records the second.

Falsifier — Either revision gives another list, including plain lowercase without the exclamation marks.

Independent control — q3

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent. The exact-source projection has separately registered support dependencies.

### Variation · q2

Parent ["CD!","AB!"] → landed ["cd!","ab!"].

Reverse only the JSON array order to ["cd","ab"].

A content converter acts independently on each element, without reordering the collection.

Falsifier — The returned list has different values or order.

Independent control — q3

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent. The exact-source projection has separately registered support dependencies.

### Control · q3

Both return ["ab","cd"].

Remove contentUsing, keeping Lower and the input ["AB","CD"].

The converter alone operates on ordinary strings.

Falsifier — A revision leaves an uppercase element.

Independent control — Independent expected readback: The converter alone operates on ordinary strings.

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent. The exact-source projection has separately registered support dependencies.

### Challenge · q4

Parent records [D(ab),D(cd)]. Landed records [D(ab),C(AB!),D(cd),C(CD!)]. Check both the event order and the returned list.

On the original input give the two callback objects one shared recording sink.

Each list position consumes one scalar, and the converter receives that scalar's deserialized result.

Falsifier — Combined output appears right but a callback is repeated, skipped, or receives the raw value.

Independent control — q3

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent. The exact-source projection has separately registered support dependencies.

### Narrower obligation · q101

Parent ["AB!","CD!"] → landed ["ab!","cd!"].

All Jackson Databind Java sources and runtime resources from this exact revision on the sealed release versions of Jackson Core and Annotations. The subject release JAR is excluded. JSON texts array ["ab","cd"]

Uppercase plus punctuation records the first callback and lowercase records the second.

Falsifier — Either revision gives another list, including plain lowercase without the exclamation marks.

Independent control — q103

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5/change-plan/receipts/cfb7d7e2871c2dbc0d745e8bd686c986a320ae81c4203d8fea9f8faf599df009.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[AB!, CD!]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5/observations.json)
- **fix** · finite original JVM · matched. {"return": "[ab!, cd!]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5/observations.json)

### Narrower obligation · q102

Parent ["CD!","AB!"] → landed ["cd!","ab!"].

All Jackson Databind Java sources and runtime resources from this exact revision on the sealed release versions of Jackson Core and Annotations. The subject release JAR is excluded. Reverse only the JSON array order to ["cd","ab"].

A content converter acts independently on each element, without reordering the collection.

Falsifier — The returned list has different values or order.

Independent control — q103

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5/change-plan/receipts/6746977c458e24b2ac131e49be22212059cb0de5bdb7391efa4a3921b9fa4647.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[CD!, AB!]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5/observations.json)
- **fix** · finite original JVM · matched. {"return": "[cd!, ab!]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5/observations.json)

### Control · q103

Both return ["ab","cd"].

All Jackson Databind Java sources and runtime resources from this exact revision on the sealed release versions of Jackson Core and Annotations. The subject release JAR is excluded. Remove contentUsing, keeping Lower and the input ["AB","CD"].

The converter alone operates on ordinary strings.

Falsifier — A revision leaves an uppercase element.

Independent control — Independent expected readback: The converter alone operates on ordinary strings.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5/change-plan/receipts/303fcb1301be5076d31d358c7751361193369d2c62fd85d8d16b015d3dd597f8.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[ab, cd]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5/observations.json)
- **fix** · finite original JVM · matched. {"return": "[ab, cd]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5/observations.json)

### Narrower obligation · q104

Parent records [D(ab),D(cd)]. Landed records [D(ab),C(AB!),D(cd),C(CD!)]. Check both the event order and the returned list.

All Jackson Databind Java sources and runtime resources from this exact revision on the sealed release versions of Jackson Core and Annotations. The subject release JAR is excluded. On the original input give the two callback objects one shared recording sink.

Each list position consumes one scalar, and the converter receives that scalar's deserialized result.

Falsifier — Combined output appears right but a callback is repeated, skipped, or receives the raw value.

Independent control — q103

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5/change-plan/receipts/f652ba09f6f9571725ba532e1363dc3777b39c239e97cf2bcf4c8ba869137e20.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[AB!, CD!]|[D(ab), D(cd)]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5/observations.json)
- **fix** · finite original JVM · matched. {"return": "[ab!, cd!]|[D(ab), C(AB!), D(cd), C(CD!)]"} [Evidence](runs/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5/observations.json)

### Formal obligation · general

Apply the content deserializer before the string-list converter

All supported public inputs, configurations and operation histories at this entry.

The landed ConvertingDeserializerTest asserts the combined path on one element. The parent only looks for the converter in its unresolved-deserializer branch. The two-element callback history is a prediction beyond the singleton regression.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3, q103.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 81.8 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5](runs/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5.json)

## Setup limitation

Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

- [First setup stop and release matches](setup-stop.json)
- [fetch absent](../../../../../results/2026/12/01/20261201-102337-resolve-8ea4418a6362-jackson-databind-60/result.json)
- [match all changed production source files and their binary release](../../../../../results/2026/12/01/20261201-100000-java-pr-project-dept-released-jackson-dat-ec670e8e/result.json)

The supplemental build uses the same revision pair as the [original input lock](../../../../../setups/java-pr-project-depth/input-lock.json). [Original setup record](../../../../../setups/java-pr-project-depth/setup-record.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-jackson-databind-604-29f9dda5/execution.json)

All Jackson Databind Java sources and runtime resources from this exact revision on the sealed release versions of Jackson Core and Annotations. The subject release JAR is excluded. The original setup stop and its receipts are retained below. The original-build questions remain separate from the qualified projection.

[Job states, qualified conclusions and reproduction details](review.json)
