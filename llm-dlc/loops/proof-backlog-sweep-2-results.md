# Proof backlog sweep 2 · 13 December 2026

**All 14 assignments have a disposition.** Eleven PRs produced new measurements across the two briefs. One closed from existing evidence and one stays held. The sole example reached the checker and remains open.

[Machine-readable roster](proof-backlog-sweep-2-roster.json) · [Job ledger][ledger] · [Original commission](13-proof-backlog-sweep.md) · [Successor](13b-proof-backlog-sweep-2.md) · [Other owners and prior receipts][owners]

## Results

Links open the exact assessments. The roster gives the pins, prior grades, setup and deployment identities, claims, controls, next owners and read-only commands. The first six reviews were already published by 13. Brief 13b read those records without repeating the measurements.

| Assignment | Evidence and disposition | Next owner or condition |
| --- | --- | --- |
| [Jackson Dataformats Binary #905][905] | Both defaults read ten integers and preserve unframed −98. Only the landed opt-in reads 7 then 42 to EOF. The parent lacks the option. | Settled on the reconstructed Avro inputs. |
| [Commons CLI #443][443] | Header and row align at every padding 3–8. The submitted head follows `max(7,p+2)+p`. The earlier fixed-column prediction was a claim error. | VF-093 corrected. VF-092 owns strict output modeling. |
| [Jackson Databind #6048][6048] | Only the fix calls the converter after each deserializer. The ordered, reversed and converter-only histories match on the reconstructed 3.1.5-SNAPSHOT closure. | Jackson input owner needs historical published bytes or independent identity evidence. Keep the four source projections separate. |
| [Caffeine #1982][1982] | CAMP and GD-Wheel evict once on the fourth heavy key only on the fix, in either order. CAMP's separate heavier-hit `finished()` still throws on both. | Simulator owner for the residual invariant. |
| [Caffeine #1990][1990] | Only the fix leaves the stream open for the marker and second report. All eight complete streams match their individual predictions. | Settled for those sequences. |
| [Caffeine #2028][2028] | Omitted flags default to false on the fix. Both reject the wrong type. Explicit null yields false/true on the fix. | JCache maintainers decide null intent. |
| [Arrow Java #1459][1459] | At rejection, before close, the child retained 49,156 bytes on parent and zero on fix. Both successes bound text and 42 and closed at zero. | Arrow owner for the distinct allocation-failure path. |
| [JUnit #6046][6046] | With two fresh requests, draw 17 twice reached the same marker on both pins. Draws 17 and 29 isolated it. | Forced collision settled. [Receipt adapter][adapter] for another rendering. |
| [Agrona #385][385] | Four rejected heap copies grew the parent receiver from 4 to 6. The fix preserved capacity and contents. All four successful controls copied in order. | Native and off-heap overloads unexercised. Deployment owner needs separate inputs. |
| [Reactor Core #4440][4440] | **Parent prediction refuted.** Cancellation returned before connection. No disconnect followed on parent. Fix avoided the connection. Ordinary controls balanced. | One actor on P18 only. Aggregate attribution and schedules remain separate. |
| [Commons Lang #1519][1519] | Already settled by P15. Parent overload absent, 240 ordered histories on fix, both mutants rejected, legacy control preserved. | Assumes successful allocation and standard reflection, arithmetic and native copy. Aggregate patch remains unresolved. |
| [Gradle #39630][39630] | Both original tasks hit after timestamp-only change on fix and missed on parent. Both missed after class change. **Relocation refuted** on fix. | Other archive digests also changed in the class trial. Isolated attribution needs frozen downstream inputs. |
| [Example 109][109] | **Unverifiable.** Auto fell back at `StandardCharsets.UTF_16`. The strict qualifier refused four throwing initializers in Hex and CharEncoding despite JBMC's checked properties. | VF-015 needs sound charset initialization or proof that throws are unreachable. Stop here. |
| gRPC Java #13083 | **held: VF-061 stop 22** · [Finding][hold] · [VF-105 decision][decision] | No conclusion. The operator decides whether and where to resume. |

## Reconciliation

Brief 13 started setup and domain work in queue turn 37. Its [setup record](13-proof-backlog-sweep.md#setup-record) and landed change `532bd7e12783` precede this single-parent continuation at `9718e8b0d26a` in turn 39. The roster records the starting revisions, prior results, runner and qualifier identities. No case was delegated or conditionally added.

- **Setup.** Eight PRs reused existing upstream preparation with zero new upstream setup tasks, including Lang. Four required targeted preparation, with six tasks sharing one pin job. The local example and held PR account for the other two assignments. Six read-only input views are counted as jobs below. [Caffeine toolchains][jdks] confirm simulator release 26 and JCache release 11. All six callers ran on 26.
- **Claims.** Brief 13 measured all 40 finite JVM questions, including 14 controls. It published 25. Brief 13b published the other 15 from the four retained jobs. Across 80 sides, 79 predictions matched and one was refuted. These are finite observations. The imported Lang evidence, the three Gradle questions and the one strict example are counted separately. Examples 354 and 359 were already established and are outside the 14.
- **Attempts.** The [ledger][ledger] prices each job once. The four failed starts used 1,852 elapsed seconds and 4,957 CPU seconds. Brief 13 corrected the CLI input mount. Brief 13b corrected both excluded Gradle producers and the incomplete offline Hex mirror once each. The parent Gradle stop was a harness fault. The first Hex job never reached the checker. The corrected job preserved the historical harness and old class digests and delivered the [strict decision][outcome].

| Producer | Submitted and started | Passed | Failed | Job elapsed seconds | Step CPU seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| 13 setup | 13 | 13 | 0 | 5,072 | 11,019.3 |
| 13 domain | 19 | 15 | 4 | 3,603 | 8,368.4 |
| 13b domain | 4 | 4 | 0 | 2,306 | 6,634.5 |
| **Total** | **36** | **32** | **4** | **10,981** | **26,022.2** |

Elapsed seconds include preparation and overlap across jobs. A passed job can deliver a refutation or refusal. No runner dollar rate is attached. Model spend remains with the phase ledgers, outside this receipt total. No additional unchanged attempt remains.

## Stopping point

**13b reached its stopping point.** Every runnable measurement has a collected receipt. The [separate handoffs][owners] include S16, Petclinic, example 290, brief 14 and the other owners. Brief 13's full behavioral coverage remains incomplete because of the hold, the refused strict claim and the open input and scope limits above. A refuted prediction is a completed comparison. No new paid start is needed to reopen this report.

From the repository root, run `python3 verification/experiments/proof-backlog-sweep/confirm.py --roster`. In a worker awaiting landing, append the collector checkout path if the four newest receipts live there. The audit reads receipts and checks digests, controls, task events, grades and costs. It submits no jobs.

[ledger]: ../../verification/experiments/proof-backlog-sweep/jobs.json
[owners]: ../../verification/experiments/proof-backlog-sweep/other-owners.md
[jdks]: ../../verification/experiments/proof-backlog-sweep/caffeine-toolchains.md
[adapter]: ../../verification/experiments/proof-backlog-sweep/junit_review.py
[hold]: ../../verification/findings.md#vf-061-openais-filter-stops-clustered-on-raw-bytecode-lean-work-precautions-for-more-lean-work
[decision]: ../../verification/findings.md#vf-105-grpc-13083s-r8-files-are-taken-by-digests-pinned-on-first-receipt
[109]: ../../verification/findings.md#vf-015-example-109s-old-todigit-refuted-but-its-witness-cant-be-replayed-the-interpreter-cant-read-standardcharsetsutf_8
[905]: ../../verification/projects/fasterxml/jackson-dataformats-binary/905/bf62063ba958ab87da720d80b207988b9d054572-fc173b57683278d55aadaef7a1e8b8e0ebdf9abc/assessments/backlog-13-v1/review.md
[443]: ../../verification/projects/apache/commons-cli/443/340b50c30ef3774403518e4210c17bbf61572635-b263d66d990f30200ed9e647f7f227d9db784330/assessments/backlog-13-v1/review.md
[6048]: ../../verification/projects/fasterxml/jackson-databind/6048/93a315d523ce8e065595984bad86e9547658245a-f0354a00b2eccc6aaca6c3a0d4d184d9a6c88625/assessments/backlog-13-v1/review.md
[1982]: ../../verification/projects/ben-manes/caffeine/1982/ca8d5a554f31312008fb69e6f2448dc5787ec575-a9454a0486cbd6e4949ff42eb2801e3b759b56fc/assessments/backlog-13-v1/review.md
[1990]: ../../verification/projects/ben-manes/caffeine/1990/37b9bd971a122eb36f0dcd13c80deb263df1f935-b1a39030476a7667bc1b78de687d901686d93618/assessments/backlog-13-v1/review.md
[2028]: ../../verification/projects/ben-manes/caffeine/2028/6d66c47b7d86a5ad5a4ab930529f09f84e4d4de5-b9e876532a618690936c933f593911d0e3a9ce63/assessments/backlog-13-v1/review.md
[1459]: ../../verification/projects/apache/arrow-java/1459/1ba29db6142f94329e3db8367b1e3fd4e48b6f30-1c571606649af3065d3352a8499d7ab811ac9670/assessments/backlog-13-v1/review.md
[6046]: ../../verification/projects/junit-team/junit-framework/6046/2f834cd3f44d5aad9cf1f1e2b33d40ea38542b08-17ce9f1d4fd65fb01f5f23c87c3daecf7a185c94/assessments/backlog-13-v1/review.md
[385]: ../../verification/projects/aeron-io/agrona/385/d001aad20e49bc5d21b0dc0e37a20a2aaa7468b0-35faefdf13054e7bf284d6f9982bde51d040c682/assessments/backlog-13-v1/review.md
[4440]: ../../verification/projects/reactor/reactor-core/4440/23630dfe55bc874ff4e2f375f04380d228f8ec46-4879646289bab14c87c9704fa518b1f1cd55152a/assessments/backlog-13-v1/review.md
[1519]: ../../verification/experiments/java-pr-proof-transfer-20/reviews/15.md
[39630]: ../../verification/projects/gradle/gradle/39630/edc867e695aa0b086c1444f2d3c2cefbe32fccfb-bf7cd196d2c4dd7c687e00cbb13520b1a6e81c55/assessments/backlog-13-v1/evidence-notes.md
[outcome]: ../../verification/experiments/proof-backlog-sweep/hex/runs/20261213-192542-example-109-strict-ascii-check-from-comp-5df886e28cb4/outcome.json
