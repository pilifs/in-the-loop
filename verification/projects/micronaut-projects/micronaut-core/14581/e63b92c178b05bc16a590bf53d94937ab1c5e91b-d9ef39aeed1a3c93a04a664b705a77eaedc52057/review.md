# Proof Workflow review

Compare the exact generated Micronaut metadata and schema bytes across two source permutations.

## What this review found

**Not as predicted on either revision — 3.** Neither revision bore out the prediction: the behaviour, the prediction or the fixture is wrong.

- `metadata` (Intent) · Generated metadata is stable on the landed processor. Both results retain both configurations' properties. The parent `e63b92c178b0` threw `java.lang.RuntimeException`, where it was predicted to return text containing `equal=false|left={alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}|right={alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}|bytes1=`. The merge `d9ef39aeed1a` threw `java.lang.RuntimeException`, where it was predicted to return text containing `equal=true|left={alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}|right={alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}|bytes1=`. [Claim](#intent--metadata) · [Evidence](runs/20261203-121500-verification-intake-micronaut-core-14581-b4a6c81f/observations.json) · candidate [`RC-f85e33fd0d`](../../../../../review-candidates.md#rc-f85e33fd0d)
- `schema` (Intent) · Landed schema bytes agree across declaration order and the schema still describes host and port. The parent `e63b92c178b0` threw `java.lang.RuntimeException`, where it was predicted to return text containing `equal=false|left={host=string, port=integer}|right={host=string, port=integer}|bytes1=`. The merge `d9ef39aeed1a` threw `java.lang.RuntimeException`, where it was predicted to return text containing `equal=true|left={host=string, port=integer}|right={host=string, port=integer}|bytes1=`. [Claim](#intent--schema) · [Evidence](runs/20261203-121500-verification-intake-micronaut-core-14581-b4a6c81f/observations.json) · candidate [`RC-cb2cb5ff15`](../../../../../review-candidates.md#rc-cb2cb5ff15)
- `control` (Control) · Both discovery orders preserve exactly the three registered names and types. The parent `e63b92c178b0` threw `java.lang.RuntimeException`, where it was predicted to return `{alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}|{alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}`. The merge `d9ef39aeed1a` threw `java.lang.RuntimeException`, where it was predicted to return `{alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}|{alpha.port=int, zeta.*.host=java.lang.String, zeta.*.port=int}`. [Claim](#control--control) · [Evidence](runs/20261203-121500-verification-intake-micronaut-core-14581-b4a6c81f/observations.json) · candidate [`RC-54dc3ee1c3`](../../../../../review-candidates.md#rc-54dc3ee1c3)

A control is among them: the harness or the fixture is the likelier cause.

**Primary intent — the parent and the merge both threw `java.lang.RuntimeException`, which neither prediction expected.** Two configurations, one schema and two permutations. Other orders, processors and JDKs remain open.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `e63b92c178b0`.** The original JVM observation was `{"throws": "java.lang.RuntimeException"}`.

**Landed revision `d9ef39aeed1a`.** The original JVM observation was `{"throws": "java.lang.RuntimeException"}`.

[Landed comparison](https://github.com/micronaut-projects/micronaut-core/compare/e63b92c178b05bc16a590bf53d94937ab1c5e91b...d9ef39aeed1a3c93a04a664b705a77eaedc52057) · [Submitted PR](https://github.com/micronaut-projects/micronaut-core/pull/14581) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · metadata

Generated metadata is stable on the landed processor. Both results retain both configurations' properties.

The same Alpha and Zeta configurations are compiled in opposite discovery orders, with the same declaration bytes.

Compare javac's raw emitted bytes before parsing. An independent JSON parser checks names and types against the source declarations.

Falsifier — A different registered return field on either revision or failure of the independently observed control control.

Independent control — control

- **parent** · finite original JVM · unexpected difference. {"throws": "java.lang.RuntimeException"} [Evidence](runs/20261203-121500-verification-intake-micronaut-core-14581-b4a6c81f/observations.json)
- **fix** · finite original JVM · unexpected difference. {"throws": "java.lang.RuntimeException"} [Evidence](runs/20261203-121500-verification-intake-micronaut-core-14581-b4a6c81f/observations.json)

### Intent · schema

Landed schema bytes agree across declaration order and the schema still describes host and port.

Compile @EachProperty with host and port declared in opposite order, keeping source discovery fixed.

Compare javac's raw emitted bytes before parsing. An independent JSON parser checks names and types against the source declarations.

Falsifier — A different registered return field on either revision or failure of the independently observed control control.

Independent control — control

- **parent** · finite original JVM · unexpected difference. {"throws": "java.lang.RuntimeException"} [Evidence](runs/20261203-121500-verification-intake-micronaut-core-14581-b4a6c81f/observations.json)
- **fix** · finite original JVM · unexpected difference. {"throws": "java.lang.RuntimeException"} [Evidence](runs/20261203-121500-verification-intake-micronaut-core-14581-b4a6c81f/observations.json)

### Control · control

Both discovery orders preserve exactly the three registered names and types.

Parse both generated metadata files with a separate JSON library and compare property names and Java types against the fixture.

Compare javac's raw emitted bytes before parsing. An independent JSON parser checks names and types against the source declarations.

Falsifier — A different registered return field on either revision or failure of the independently observed control control.

Independent control — control

- **parent** · finite original JVM · unexpected difference. {"throws": "java.lang.RuntimeException"} [Evidence](runs/20261203-121500-verification-intake-micronaut-core-14581-b4a6c81f/observations.json)
- **fix** · finite original JVM · unexpected difference. {"throws": "java.lang.RuntimeException"} [Evidence](runs/20261203-121500-verification-intake-micronaut-core-14581-b4a6c81f/observations.json)

## Preservation and coverage

Registered controls include control.

The finite observations recorded 3 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 55.7 minutes after submission.

[`20261203-121500-verification-intake-micronaut-core-14581-b4a6c81f` job specification](../../../../../jobs/2026/12/03/20261203-121500-verification-intake-micronaut-core-14581-b4a6c81f.json)

[Execution record and original classpath](runs/20261203-121500-verification-intake-micronaut-core-14581-b4a6c81f/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
