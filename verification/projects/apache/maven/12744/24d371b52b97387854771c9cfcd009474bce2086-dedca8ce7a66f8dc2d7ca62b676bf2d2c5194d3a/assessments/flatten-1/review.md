# Proof Workflow review

With consumer POM flattening explicitly enabled, observe nonmatching profile retention versus removal, JDK-gated serialization and the Maven 3 dependency readback.

[Previous assessment](../../review.md)

**Primary intent — open on both revisions.** Observed serialization and resolution can decide predictions. Only the maintainer can resolve intended retention versus removal.

| Subject | Registered method |
|---|---|
| shipped-runtime | controlled-schedule |
| repository-test | pinned-source |
| repository-test | pinned-source |
| repository-test | pinned-source |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

## Maintainer input

- Should a nonmatching packaging profile survive publication, as the PR description requests, or be dropped, as the landed transformation specifies?

**Parent `24d371b52b97`.** Open. Inspect actual emitted profile on both revisions.

**Landed revision `dedca8ce7a66`.** Open. Inspect actual emitted profile on both revisions.

[Landed comparison](https://github.com/apache/maven/compare/24d371b52b97387854771c9cfcd009474bce2086...dedca8ce7a66f8dc2d7ca62b676bf2d2c5194d3a) · [Submitted PR](https://github.com/apache/maven/pull/12744) · [Registered plan](plan.json) · [Recorded setup](../../../../../../../setups/guided-java-pr-calibration-10/setup-record.json)

## Caller claims

### Intent · keep

A WAR-only profile survives publication unchanged as the PR description predicts.

Producer CLI with maven.consumer.pom.flatten=true. One plain packaging match, one nonmatch and one packaging-plus-JDK match with local sentinel dependencies.

Emit the non-POM project's consumer POM on both pins, parse it independently, then use a pinned Maven 3 consumer to resolve distinguishable local dependencies.

Falsifier — Different serialized profiles, stripped JDK gate, missing positive sentinel or a downstream result obtained without reading the emitted POM.

Independent control — resolve

- **parent** · open · open. Inspect actual emitted profile on both revisions.
- **fix** · open · open. Inspect actual emitted profile on both revisions.

### Intent · drop

Landed omits that nonmatching profile as its implementation predicts.

Producer CLI with maven.consumer.pom.flatten=true. One plain packaging match, one nonmatch and one packaging-plus-JDK match with local sentinel dependencies.

Emit the non-POM project's consumer POM on both pins, parse it independently, then use a pinned Maven 3 consumer to resolve distinguishable local dependencies.

Falsifier — Different serialized profiles, stripped JDK gate, missing positive sentinel or a downstream result obtained without reading the emitted POM.

Independent control — resolve

- **parent** · open · open. The emitted profile itself distinguishes this from a retained inactive profile.
- **fix** · open · open. The emitted profile itself distinguishes this from a retained inactive profile.

### Variation · matching

The plain match contributes its sentinel and the mixed match keeps its JDK gate.

Producer CLI with maven.consumer.pom.flatten=true. One plain packaging match, one nonmatch and one packaging-plus-JDK match with local sentinel dependencies.

Emit the non-POM project's consumer POM on both pins, parse it independently, then use a pinned Maven 3 consumer to resolve distinguishable local dependencies.

Falsifier — Different serialized profiles, stripped JDK gate, missing positive sentinel or a downstream result obtained without reading the emitted POM.

Independent control — resolve

- **parent** · open · open. Open emitted POM and inspect the older Maven runtime resolution.
- **fix** · open · open. Open emitted POM and inspect the older Maven runtime resolution.

### Control · resolve

Maven 3 resolves the unconditional sentinel JAR and reads its contents in isolation.

Producer CLI with maven.consumer.pom.flatten=true. One plain packaging match, one nonmatch and one packaging-plus-JDK match with local sentinel dependencies.

Emit the non-POM project's consumer POM on both pins, parse it independently, then use a pinned Maven 3 consumer to resolve distinguishable local dependencies.

Falsifier — Different serialized profiles, stripped JDK gate, missing positive sentinel or a downstream result obtained without reading the emitted POM.

Independent control — resolve

- **parent** · open · open. Require an independent positive project and the same local repository.
- **fix** · open · open. Require an independent positive project and the same local repository.

## Preservation and coverage

Registered controls include resolve.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

0 job attempt(s). 1 maintainer question(s).

## Setup limitation

Qualify each registered observation using the original collector receipts and case-owned readbacks.

- [Original two-revision setup record](../../../../../../../setups/guided-java-pr-calibration-10/setup-record.json)
- [Original upstream build or test job](../../../../../../../results/2026/12/03/20261203-170600-guided-java-pr-calib-maven-12744-landed-t-95ea1a79/result.json)

Default-mode publication on the same pair retained all three named profiles. Its source, emitted bytes, controls and first receipts remain in the original comparison.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
