# Proof Workflow review

Apply the content deserializer before the string-list converter

**Parent `93a315d523ce`.** Open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent. The exact-source projection has separately registered support dependencies.

**Landed revision `f0354a00b2ec`.** Open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent. The exact-source projection has separately registered support dependencies.

[Landed comparison](https://github.com/FasterXML/jackson-databind/compare/93a315d523ce8e065595984bad86e9547658245a...f0354a00b2eccc6aaca6c3a0d4d184d9a6c88625) · [Submitted PR](https://github.com/fasterxml/jackson-databind/pull/6048) · [Registered plan](plan.json) · [Recorded setup](../../../../../setups/java-pr-project-depth/setup-record.json)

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

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

### Narrower obligation · q102

Parent ["CD!","AB!"] → landed ["cd!","ab!"].

All Jackson Databind Java sources and runtime resources from this exact revision on the sealed release versions of Jackson Core and Annotations. The subject release JAR is excluded. Reverse only the JSON array order to ["cd","ab"].

A content converter acts independently on each element, without reordering the collection.

Falsifier — The returned list has different values or order.

Independent control — q103

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

### Control · q103

Both return ["ab","cd"].

All Jackson Databind Java sources and runtime resources from this exact revision on the sealed release versions of Jackson Core and Annotations. The subject release JAR is excluded. Remove contentUsing, keeping Lower and the input ["AB","CD"].

The converter alone operates on ordinary strings.

Falsifier — A revision leaves an uppercase element.

Independent control — Independent expected readback: The converter alone operates on ordinary strings.

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

### Narrower obligation · q104

Parent records [D(ab),D(cd)]. Landed records [D(ab),C(AB!),D(cd),C(CD!)]. Check both the event order and the returned list.

All Jackson Databind Java sources and runtime resources from this exact revision on the sealed release versions of Jackson Core and Annotations. The subject release JAR is excluded. On the original input give the two callback objects one shared recording sink.

Each list position consumes one scalar, and the converter receives that scalar's deserialized result.

Falsifier — Combined output appears right but a callback is repeated, skipped, or receives the raw value.

Independent control — q103

- **parent** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.
- **fix** · open · open. Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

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

0 job attempt(s). 0 maintainer question(s).

## Setup limitation

Resolve the original tools.jackson:jackson-base:3.1.5-SNAPSHOT parent POM. The recorded fetch was withheld as absent.

- [First setup stop and release matches](setup-stop.json)
- [fetch absent](../../../../../results/2026/12/01/20261201-102337-resolve-8ea4418a6362-jackson-databind-60/result.json)
- [match all changed production source files and their binary release](../../../../../results/2026/12/01/20261201-100000-java-pr-project-dept-released-jackson-dat-ec670e8e/result.json)

All Jackson Databind Java sources and runtime resources from this exact revision on the sealed release versions of Jackson Core and Annotations. The subject release JAR is excluded. The original setup stop and its receipts are retained below. The original-build questions remain separate from the qualified projection.

[Job states, qualified conclusions and reproduction details](review.json)
