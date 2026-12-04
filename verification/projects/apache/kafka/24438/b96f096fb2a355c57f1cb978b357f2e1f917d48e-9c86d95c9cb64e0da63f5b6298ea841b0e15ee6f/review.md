# Proof Workflow review

Keep the build-scan key out of JUnit's Gradle setup

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Both pins are predicted to list just the page-one scan. The completion job never creates a row for the page-two scan. Both revisions returned `pages=1|[build-scan-25-noflaky-nonew]`. [Claim](#remaining-defect--q5) · [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/observations.json) · candidate [`RC-4a4c86c25e`](../../../../../review-candidates.md#rc-4a4c86c25e)

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `b96f096fb2a3`.** The original JVM observation was `{"return": "DEVELOCITY_ACCESS_KEY|25"}`.

**Landed revision `9c86d95c9cb6`.** The original JVM observation was `{"return": "absent|25"}`.

[Landed comparison](https://github.com/apache/kafka/compare/b96f096fb2a355c57f1cb978b357f2e1f917d48e...9c86d95c9cb64e0da63f5b6298ea841b0e15ee6f) · [Submitted PR](https://github.com/apache/kafka/pull/24438) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent binds the access-key input to the repository's DEVELOCITY_ACCESS_KEY expression. Landed omits the input entirely. Both pass Java 25.

Inspect the Java 25 JUnit setup invocation

JUnit buffers the scan for later publication. A caller-supplied binding is visible in the action's input mapping without expanding a secret.

Falsifier — Landed still supplies the field, even with an empty value, or either entry targets a different JDK.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/change-plan/receipts/f18c797d4205896cc436c5caac38676d8bfe37c702e1c078f1371f6cc42cb677.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "DEVELOCITY_ACCESS_KEY|25"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/observations.json)
- **fix** · finite original JVM · matched. {"return": "absent|25"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/observations.json)

### Variation · q2

Parent still binds the key and landed still omits it. The resolved Java argument becomes 17 on both.

Change only the matrix's Java version from 25 to 17

Both supported JDKs share this setup step. The matrix changes the JDK argument alone in this observation.

Falsifier — An explicit key reappears on the landed Java 17 path or the setup remains at 25.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/change-plan/receipts/479afd745bcac59722f8e6d9513d111d33517b40b6c1e1d2363cb11592577f9b.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "DEVELOCITY_ACCESS_KEY|17"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/observations.json)
- **fix** · finite original JVM · matched. {"return": "absent|17"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/observations.json)

### Control · q3

Both pins supply the key expression and JDK 25.

Inspect the Gradle setup in the separate `validate` job

The validation job has its own setup for the compile-and-check step and explicitly selects its scan mode.

Falsifier — Removing the JUnit binding also removes the validation binding or changes its JDK.

Independent control — Independent expected readback: The validation job has its own setup for the compile-and-check step and explicitly selects its scan mode.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/change-plan/receipts/24aeebefa74203e6c21a9be91546211c98a1696174125d2cd176581c21755995.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "DEVELOCITY_ACCESS_KEY|25"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/observations.json)
- **fix** · finite original JVM · matched. {"return": "DEVELOCITY_ACCESS_KEY|25"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/observations.json)

### Challenge · q4

Both produce the name `build-scan-25-noflaky-nonew` for the JUnit run. The selector retains the 25 scan then the 17 scan, excluding XML. For the 25 matrix row, download selects that exact name and originating run ID. Its successful outcome enables the later publish step, whose job has the key binding.

Follow the Java 25, nonflaky, ordinary JUnit artifact into the completion workflow. Give its selector a fixture page containing, in sequence, a JUnit XML artifact, this scan and a distinct Java 17 scan

The artifact-name prefix and the downloaded name connect two different workflow files. The artifact selector preserves the order of the supplied response page.

Falsifier — The name misses the consumer prefix, retained names reverse, the download selects another name/run, or the publish step lacks its successful-download condition.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/change-plan/receipts/9bcde7703f6dfb76e997c7e9ae00367441f7fe9a0fa1cdc5f31a28df957d8998.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "build-scan-25-noflaky-nonew|[build-scan-25-noflaky-nonew, build-scan-17-noflaky-nonew]|build-scan-25-noflaky-nonew@314|true|DEVELOCITY_ACCESS_KEY"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/observations.json)
- **fix** · finite original JVM · matched. {"return": "build-scan-25-noflaky-nonew|[build-scan-25-noflaky-nonew, build-scan-17-noflaky-nonew]|build-scan-25-noflaky-nonew@314|true|DEVELOCITY_ACCESS_KEY"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/observations.json)

### Remaining defect · q5

Both pins are predicted to list just the page-one scan. The completion job never creates a row for the page-two scan.

Supply a synthetic paginated artifact listing. Put the Java 25 scan on page one and the Java 17 scan only on the linked next page. Inspect the configured request and resulting matrix input

The configured `gh api` command makes one list request without `--paginate` or a page loop. Its client documents follow-up requests as an option.

Falsifier — The command follows the next link and the published matrix includes both scan names in page order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/change-plan/receipts/3425b317d090d93aa33ddf35663dc14d9ac3e8fa538bc74600860790dd053740.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "pages=1|[build-scan-25-noflaky-nonew]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/observations.json)
- **fix** · finite original JVM · matched. {"return": "pages=1|[build-scan-25-noflaky-nonew]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/observations.json)

### Formal obligation · general

Keep the build-scan key out of JUnit's Gradle setup

All supported public inputs, configurations and operation histories at this entry.

KAFKA-21691 and the PR say JUnit scan uploads were already deferred. The landed diff removes only the JUnit setup input. Counting references throughout the workflow would still find the key in other jobs. The arguments, matrix and conditions above are observable from the two committed documents. Actual CI scheduling and successful publication remain unmeasured. The page-two omission is a separate prediction about the unchanged completion workflow.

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
The first useful job result arrived 23.0 minutes after submission.

[Change-plan attempt 20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/change-plan/result.json)

[`20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af.json)

[Execution record and original classpath](runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
