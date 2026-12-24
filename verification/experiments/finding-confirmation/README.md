# Finding confirmation pilot

**15 December 2026 · local rehearsal.** One external finding has two witnesses. Spring Batch's code and description copy operations both drop the same kind of state. The [pilot input](pilot.json) also gives readers two questions about public APIs, an internal mismatch and dated explanations for old links. These are proposed judgments on specific evidence. The original predictions, proof outcomes, register entries, filing choices and deployed viewer remain unchanged.

The eight [December 9](https://github.com/pilifs/in-the-loop/commit/4e07bdb48ec36416bc41059f9f892f837b4b41a0) public IDs overlap the twelve [December 14 register links](https://github.com/pilifs/in-the-loop/blob/011ba9a5841d00c92bb0a70203df1e373cc383ea/verification/review-candidates.md) in seven IDs. That gives 13 distinct candidates. I rechecked the same inputs at [7511971e](https://github.com/pilifs/in-the-loop/commit/7511971e1533e22de90f9314a3a6274f1d434180) and the factory workspace base `ff644b1185b3`. The following tables describe that baseline. Future decisions belong in [the decision store](../../review-candidates.json). Rerun the preview to check the current worklist.

## The eight public links

Each ID below links to its recorded evidence. Retain the dated public URL when disclosure still permits it. Each decision stands alone. A later review that skipped a history gives no evidence of a repair.

| ID and case | December 9 | Origin and strongest evidence | Proposed display and reason |
|---|---|---|---|
| [RC-f422f19834][q7read] · Jackson #1693 q7 | Left in place | Both builds replace the outer read exception when close reuses that object | History. Recheck the cause chain and identity obligation. |
| [RC-06f827b619][q8pool] · Jackson #1693 q8 | Regression | Introduced. Pool occupancy returns to one on the parent and stays zero on the merge | History. Separate the missed return from a claim of long-term resource costs. |
| [RC-7b7aa07c58][q5recycler] · Jackson #1695 q5 | Regression | Introduced on a custom recycler that fails during release | History. A supported throwing callback is unestablished. Reopen on a supported caller. |
| [RC-90e7f11e8c][q6write] · Jackson #1695 q6 | Regression | Introduced when write and close throw the same object. Distinct failures produce the expected suppressed list. | History. The lower-level writer result needs a released caller and an identity policy. |
| [RC-9dafe4c4e9][q5nan] · Jackson #1818 q5 | Left in place | Both builds convert NaN differently after an int read | History. The [PR](https://github.com/FasterXML/jackson-core/pull/1818) acknowledges the case. The later decimals check omitted it. |
| [RC-f640fc9808][q6round] · Jackson #1818 q6 | Regression | Introduced rounding at 2⁵³ + 1, also seen in 2.23.0 and 2.23.1 | Explained. Binary64 conversion accounts for the rounded value. |
| [RC-ec0cc6d6f6][q7overflow] · Jackson #1818 q7 | Regression | Introduced loss of overflow signalling at 2⁶³ after decimal access. Reproduced on 2.23.0 and 2.23.1. | Maintainer question. Does the [contract](https://github.com/FasterXML/jackson-core/blob/89da16dd1a3eaab702d911b10a949aecac8d78ed/src/main/java/com/fasterxml/jackson/core/JsonParser.java#L1925-L1944) require rejection? |
| [RC-7c2907a2fd][q5name] · Logback #1077 q5 | Left in place | The generic helper missed a generated name on both revisions. The merged fixed-date matcher captured the index. | Internal mismatch. [The collision check](https://github.com/qos-ch/logback/blob/a82d3fa6e3a928a81bf01e0639c45feb362a203a/logback-core/src/main/java/ch/qos/logback/core/rolling/RollingFileAppender.java#L108-L120) uses the generic helper. No file loss was tested. |

## The twelve VF-065 links

The old v2 rule selected all seven current linked rows. Three carry positive classifications. One is explicitly intended. Three have no classification. Entries 30, 31 and 32 also contain five earlier observations omitted by the narrower follow-ups. These three categories of current evidence call for different decisions.

| [Entry](../../findings.md#vf-065-real-world-bugs-the-runs-found-in-other-projects-to-confirm-and-report) | Candidate | At the audit pin | Proposed treatment |
|---|---|---|---|
| 30 | [RC-9dafe4c4e9][q5nan] | Omitted in release-confirm-1 | Preserve the original NaN scope. |
| 30 | [RC-f640fc9808][q6round] | Current, intended | Archive the old label and show the explanation. |
| 30 | [RC-ec0cc6d6f6][q7overflow] | Current, regression | Draft one question about overflow. |
| 31 | [RC-f422f19834][q7read] | Omitted in first-evidence-v1 | Keep the pre-existing exception history separate. |
| 31 | [RC-06f827b619][q8pool] | Omitted in first-evidence-v1 | Keep the pool-return change separate. |
| 31 | [RC-7b7aa07c58][q5recycler] | Current, regression | Hold for a supported extension contract. |
| 31 | [RC-90e7f11e8c][q6write] | Current, regression | Hold for writer policy and a supported released caller. |
| 32 | [RC-2459a9c1ba][q9wrapper] | Omitted in first-evidence-v1 | Internal review only. The file remained readable on both pins. Establish who owns closure after a wrapper fails. |
| 32 | [RC-374d74c99e][q10error] | Omitted in first-evidence-v1 | Internal review only. Both builds skip cleanup for AssertionError. Establish the scope of the exceptional-exit guarantee. |
| 33 | [RC-6faa6ff922][boot] | Current, unclassified | Maintainer question. The escaped colon already broke lookup. Throwing is new. The [basic parser](https://github.com/spring-projects/spring-boot/blob/a8113be3b9b1263fbebafcf50c6c17d9341c68e6/core/spring-boot/src/main/java/org/springframework/boot/json/BasicJsonParser.java#L19-L30) limits its JSON support. |
| 34 | [RC-352996179f][code] | Current, unclassified | Primary for one external finding. Both builds lose the exception when replacing the exit code. |
| 34 | [RC-5481539ce2][append] | Current, unclassified | Second witness. Appending a description has the same cause, preservation obligation and remedy. |

The Spring Batch pair has an explicit [preservation promise](https://github.com/spring-projects/spring-batch/blob/c91b8ac7b34b9738b2aba93ebe28b4024062545b/spring-batch-core/src/main/java/org/springframework/batch/core/ExitStatus.java#L252-L293), a public input and a control that retains the original exception. Confirmation here covers the two original builds. A released artifact and the proposed standalone regression test still need checking before filing.

On 15 December I searched open and closed issues and PRs for both draft topics. The Jackson search used `getLongValue`, overflow and the boundary literal. [Issue #550](https://github.com/FasterXML/jackson-core/issues/550) concerns rejection within range. The Spring search used `ExitStatus`, `getExitException` and `replaceExitCode`. [Issue #5366](https://github.com/spring-projects/spring-batch/issues/5366) and [PR #5367](https://github.com/spring-projects/spring-batch/pull/5367) concern shared mutation. [PR #5430](https://github.com/spring-projects/spring-batch/pull/5430) concerns step descriptions. Neither search surfaced an exact match. Other pilot cases keep their individual upstream status. The pilot uses existing executions throughout.

## Calibration and outstanding work

- [Commons CLI #443][cli] contradicted an absolute column formula. The successor's header and value align at each tested padding. Keep the refutation and correct the prediction.
- [Micronaut #14581][micronaut] failed the control and both tested outputs. A later replay isolated missing annotations and repeated the checks with a complete processor path. Three IDs record a fixture diagnosis.
- [lz4-java #181][lz4] has four witnesses to one checksum-width incompatibility in an unmerged proposal. The released controls passed. Keep the feedback outside shipped totals.
- [libGDX #7278.3][libgdx] uses a typed source reference. Reuse of an output polygon reproduced stale bounds on 1.13.0. In [the comparison with the repair](https://github.com/libgdx/libgdx/compare/e61454599581bbeade4b6a2a1514f35d70bf6322...1.14.2), the 1.14.2 tag is 206 commits ahead and zero behind. The same caller and fresh-polygon control passed there. Retain [PR #7522](https://github.com/libgdx/libgdx/pull/7522) without claiming the earliest fixed version.

The proposal covers 21 of 118 triggered RCs plus the libGDX example. Of those 21, two support one external report, one is internal, two are questions, five are explained, four concern a proposal and seven remain unresolved within the reviewed scope. The other 27 of the original 145 candidates comprise 23 questions and four unobserved predictions outside the automatic investigation rule.

**97 triggered IDs across 61 PRs remain for investigation** in this rehearsal. Of these, 85 still appear in the latest assessment, ten were omitted and two have been revisited under a later claim. Five cases in Kafka and Guava have the Refuted trigger only in earlier assessments. A worklist based solely on the final verdict would miss them. The five outstanding contradicted predictions come from [Maven #12744](https://github.com/apache/maven/pull/12744) and [JUnit #6281](https://github.com/junit-team/junit-framework/pull/6281).

The pilot predates the [safety question](../../../llm-dlc/finding-confirmation.md#first-ask-whether-it-could-be-a-security-problem).
Today's preview requires an answer for each proposal. Keep the dated input intact. To try the preview from
the repository root, start with a private copy.

```sh
lab=$(mktemp -d "$HOME/.cache/in-the-loop/confirmation-XXXXXXXX")
cp verification/experiments/finding-confirmation/pilot.json "$lab/proposals.json"
```

Review each proposal you want to preview and add its own `attack` answer in the copy. Follow the hold
procedure above if you cannot rule out harm. Remove any proposals you did not review, keeping groups together.

```sh
python3 llm-dlc/tools/review_candidates.py preview "$lab/proposals.json" --output "$lab/preview"
```

The output contains the local assessments, proposed public records, frozen request and remaining worklist. This fixture omits draft copy. Supply a separate private file with `--drafts` when reviewing draft wording. A preview does not submit a decision to the writer.

[q7read]: ../../projects/fasterxml/jackson-core/1693/0bbc66d7d41a0f92f59316b4367fce3b94dca398-67f2d5fea86c02ef951f1513e29c1c579419de46/evidence-notes.md
[q8pool]: ../../projects/fasterxml/jackson-core/1693/0bbc66d7d41a0f92f59316b4367fce3b94dca398-67f2d5fea86c02ef951f1513e29c1c579419de46/evidence-notes.md
[q9wrapper]: ../../projects/fasterxml/jackson-core/1693/0bbc66d7d41a0f92f59316b4367fce3b94dca398-67f2d5fea86c02ef951f1513e29c1c579419de46/evidence-notes.md
[q10error]: ../../projects/fasterxml/jackson-core/1693/0bbc66d7d41a0f92f59316b4367fce3b94dca398-67f2d5fea86c02ef951f1513e29c1c579419de46/evidence-notes.md
[q5recycler]: ../../projects/fasterxml/jackson-core/1695/bed91e176ec56a132c08bf55e8377954fdd79670-05ad83b681e60f5724c1a72094065d28a2069f74/review.md
[q6write]: ../../projects/fasterxml/jackson-core/1695/bed91e176ec56a132c08bf55e8377954fdd79670-05ad83b681e60f5724c1a72094065d28a2069f74/review.md
[q5nan]: ../../projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/review.md
[q6round]: ../../projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/evidence-notes.md
[q7overflow]: ../../projects/fasterxml/jackson-core/1818/fe1625a9d56849b459501488c484343e767ac2ab-dfd3a5f6f09810759836313530d3fcf2d36e0789/assessments/release-confirm-1/evidence-notes.md
[q5name]: ../../projects/qos-ch/logback/1077/c74b5f592959c2df6740b3a3cf1c951f561d02b3-a82d3fa6e3a928a81bf01e0639c45feb362a203a/review.md
[boot]: ../../projects/spring-projects/spring-boot/52528/26538599508a0a95c00c41298f8f2356a5a0436b-a8113be3b9b1263fbebafcf50c6c17d9341c68e6/evidence-notes.md
[code]: ../../projects/spring-projects/spring-batch/5367/2dd83d7342fe29e37147ecde4c389dacbdde906c-c91b8ac7b34b9738b2aba93ebe28b4024062545b/evidence-notes.md
[append]: ../../projects/spring-projects/spring-batch/5367/2dd83d7342fe29e37147ecde4c389dacbdde906c-c91b8ac7b34b9738b2aba93ebe28b4024062545b/evidence-notes.md
[cli]: ../../projects/apache/commons-cli/443/340b50c30ef3774403518e4210c17bbf61572635-b263d66d990f30200ed9e647f7f227d9db784330/assessments/backlog-13-v1/review.md
[micronaut]: ../../projects/micronaut-projects/micronaut-core/14581/e63b92c178b05bc16a590bf53d94937ab1c5e91b-d9ef39aeed1a3c93a04a664b705a77eaedc52057/assessments/processor-path-1/evidence-notes.md
[lz4]: ../../projects/lz4/lz4-java/181/a9c1b3a7d51115694ecee0976884f91cf9053d5a-d0106013a0e28ad9b8b70216ff8939ffceddc904/evidence-notes.md
[libgdx]: ../../merged-pr-links/m01-m10/upstream.md#libgdx-repaired-the-reused-bounds
