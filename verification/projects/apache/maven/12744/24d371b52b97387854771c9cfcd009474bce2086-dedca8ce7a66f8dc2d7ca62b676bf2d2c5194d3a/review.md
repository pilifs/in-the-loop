# Proof Workflow review

For nonmatching packaging the PR description predicts profile retention, whereas the landed source predicts removal. A plain match contributes its dependency and a mixed match retains its JDK gate.

## What this review found

**Not as predicted on the merge — 2.** The parent bore out its prediction, or was not observed, and the merge did not bear out its own.

- `drop` (Intent) · Landed omits that nonmatching profile as its implementation predicts. The parent `24d371b52b97` gave `true`. The merge `dedca8ce7a66` gave `true`. [Claim](#intent--drop) · [Evidence](measurements/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068/result.json) · candidate [`RC-50b970859c`](../../../../../review-candidates.md#rc-50b970859c)
- `matching` (Variation) · The plain match contributes its sentinel and the mixed match keeps its JDK gate. The parent `24d371b52b97` gave `false`. The merge `dedca8ce7a66` gave `false`. [Claim](#variation--matching) · [Evidence](measurements/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068/result.json) · candidate [`RC-45db2288b0`](../../../../../review-candidates.md#rc-45db2288b0)

## Consumer observations

### Original assessment · default producer settings

- Parent `24d371b52b97` — Profiles plain-match (packaging jar), nonmatch (packaging war), mixed (packaging jar) (JDK [21,22)). Maven 3.10.0 resolved gated, unconditional. Independent control resolved unconditional
- Fix `dedca8ce7a66` — Profiles plain-match (packaging jar), nonmatch (packaging war), mixed (packaging jar) (JDK [21,22)). Maven 3.10.0 resolved gated, unconditional. Independent control resolved unconditional

| Frozen question and observed field | Parent prediction and result | Landed prediction and result | Independent control |
|---|---|---|---|
| keep · profileRetained | predicted `true`, observed `true` (matched) | predicted `true`, observed `true` (matched) | resolve |
| drop · profileRetained | observed `true` (observation only) | predicted `false`, observed `true` (unexpected difference) | resolve |
| matching · plainResolvedWithGate | observed `false` (observation only) | predicted `true`, observed `false` (unexpected difference) | resolve |
| resolve · control | predicted `true`, observed `true` (matched) | predicted `true`, observed `true` (matched) | resolve |

[Plan](plan.json) · [Registration](observer-inputs.json) · [Deployment](../../../../../readiness/receipts/73631777f43572a777072f0ee816d99b6dbb82a521b4200af297f0968f15d35d.json) · [Setup](../../../../../results/2026/12/03/20261203-170600-guided-java-pr-calib-maven-12744-landed-t-95ea1a79/result.json) · [Receipt](../../../../../results/2026/12/03/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068/result.json) · [Observer](observer/consumer.py) · [Measurement](measurements/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068/result.json) · [Parent pom](measurements/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068/consumer-parent.pom) · [Fix pom](measurements/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068/consumer-fix.pom)

### flatten-1 · opt-in flattening

- Parent `24d371b52b97` — Profiles plain-match (packaging jar), nonmatch (packaging war), mixed (packaging jar) (JDK [21,22)). Maven 3.10.0 resolved gated, unconditional. Independent control resolved unconditional
- Fix `dedca8ce7a66` — Profiles mixed (JDK [21,22)). Maven 3.10.0 resolved gated, plain, unconditional. Independent control resolved unconditional

| Frozen question and observed field | Parent prediction and result | Landed prediction and result | Independent control |
|---|---|---|---|
| keep · profileRetained | predicted `true`, observed `true` (matched) | predicted `true`, observed `false` (unexpected difference) | resolve |
| drop · profileRetained | observed `true` (observation only) | predicted `false`, observed `false` (matched) | resolve |
| matching · plainResolvedWithGate | observed `false` (observation only) | predicted `true`, observed `true` (matched) | resolve |
| resolve · control | predicted `true`, observed `true` (matched) | predicted `true`, observed `true` (matched) | resolve |

[Plan](assessments/flatten-1/plan.json) · [Registration](assessments/flatten-1/observer-inputs.json) · [Deployment](../../../../../readiness/receipts/73631777f43572a777072f0ee816d99b6dbb82a521b4200af297f0968f15d35d.json) · [Setup](../../../../../results/2026/12/03/20261203-170600-guided-java-pr-calib-maven-12744-landed-t-95ea1a79/result.json) · [Receipt](../../../../../results/2026/12/03/20261203-203600-guided-java-pr-calib-maven-12744-flatten-9f9d6bf7/result.json) · [Observer](assessments/flatten-1/observer/consumer.py) · [Measurement](assessments/flatten-1/measurements/20261203-203600-guided-java-pr-calib-maven-12744-flatten-9f9d6bf7/result.json) · [Parent pom](assessments/flatten-1/measurements/20261203-203600-guided-java-pr-calib-maven-12744-flatten-9f9d6bf7/consumer-parent.pom) · [Fix pom](assessments/flatten-1/measurements/20261203-203600-guided-java-pr-calib-maven-12744-flatten-9f9d6bf7/consumer-fix.pom)

**Primary intent — `keep`: the property holds on the parent and on the merge; `drop`: the parent was observed, with no prediction registered; the property fails on the merge.** Observed serialization and resolution can decide predictions. Only the maintainer can resolve intended retention versus removal.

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

**Parent `24d371b52b97`.** The original JVM observation was `true`.

**Landed revision `dedca8ce7a66`.** The original JVM observation was `true`.

[Landed comparison](https://github.com/apache/maven/compare/24d371b52b97387854771c9cfcd009474bce2086...dedca8ce7a66f8dc2d7ca62b676bf2d2c5194d3a) · [Submitted PR](https://github.com/apache/maven/pull/12744) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · keep

A WAR-only profile survives publication unchanged as the PR description predicts.

One plain packaging match, one nonmatch and one packaging-plus-JDK match with local sentinel dependencies.

Emit the non-POM project's consumer POM on both pins, parse it independently, then use a pinned Maven 3 consumer to resolve distinguishable local dependencies.

Falsifier — Different serialized profiles, stripped JDK gate, missing positive sentinel or a downstream result obtained without reading the emitted POM.

Independent control — resolve

- **parent** · original consumer observation · matched. true [Evidence](measurements/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068/result.json)
- **fix** · original consumer observation · matched. true [Evidence](measurements/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068/result.json)

### Intent · drop

Landed omits that nonmatching profile as its implementation predicts.

One plain packaging match, one nonmatch and one packaging-plus-JDK match with local sentinel dependencies.

Emit the non-POM project's consumer POM on both pins, parse it independently, then use a pinned Maven 3 consumer to resolve distinguishable local dependencies.

Falsifier — Different serialized profiles, stripped JDK gate, missing positive sentinel or a downstream result obtained without reading the emitted POM.

Independent control — resolve

- **parent** · original consumer observation · observed only. true [Evidence](measurements/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068/result.json)
- **fix** · original consumer observation · unexpected difference. true [Evidence](measurements/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068/result.json)

### Variation · matching

The plain match contributes its sentinel and the mixed match keeps its JDK gate.

One plain packaging match, one nonmatch and one packaging-plus-JDK match with local sentinel dependencies.

Emit the non-POM project's consumer POM on both pins, parse it independently, then use a pinned Maven 3 consumer to resolve distinguishable local dependencies.

Falsifier — Different serialized profiles, stripped JDK gate, missing positive sentinel or a downstream result obtained without reading the emitted POM.

Independent control — resolve

- **parent** · original consumer observation · observed only. false [Evidence](measurements/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068/result.json)
- **fix** · original consumer observation · unexpected difference. false [Evidence](measurements/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068/result.json)

### Control · resolve

Maven 3 resolves the unconditional sentinel JAR and reads its contents in isolation.

One plain packaging match, one nonmatch and one packaging-plus-JDK match with local sentinel dependencies.

Emit the non-POM project's consumer POM on both pins, parse it independently, then use a pinned Maven 3 consumer to resolve distinguishable local dependencies.

Falsifier — Different serialized profiles, stripped JDK gate, missing positive sentinel or a downstream result obtained without reading the emitted POM.

Independent control — resolve

- **parent** · original consumer observation · matched. true [Evidence](measurements/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068/result.json)
- **fix** · original consumer observation · matched. true [Evidence](measurements/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068/result.json)

## Preservation and coverage

Registered controls include resolve.

The finite observations recorded 2 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 1 maintainer question(s).
The first useful job result arrived 22.4 minutes after submission.

[Execution record and original classpath](measurements/20261203-203600-guided-java-pr-calib-maven-12744-4cf15068/result.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
