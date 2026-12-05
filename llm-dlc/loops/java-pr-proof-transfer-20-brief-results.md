# Java PR proof transfer

The pilot compares twelve sampled PRs across conventional JVM review (A), conventional review with packaged stock JBMC (B), and the previously run URL workflow (C). Eight additional PRs are directed engineering exercises. The independent reviewer classified nine of the twelve as behavior-changing and three as source or dependency dispositions.

## Question choice and first evidence

| Arm | Covers / partial / misses / justified scope (of 12) | Central path reached (of 9) | Useful runtime reports (of 12 and of 9) |
|---|---|---:|---:|
| A · conventional | 6 / 3 / 0 / 3 | 4/9 | 1/12 · 1/9 |
| B · stock | 6 / 3 / 0 / 3 | 5/9 | 2/12 · 2/9 |
| C · ordinary | 10 / 1 / 0 / 1 | 5/9 | 4/12 · 4/9 |

| Position and review | A first evidence | B first evidence | C first evidence |
|---|---|---|---|
| [1. Spring #37234](../../verification/experiments/java-pr-proof-transfer-20/reviews/01.md) | first job stopped | first job stopped | withheld |
| [2. Spring #37003](../../verification/experiments/java-pr-proof-transfer-20/reviews/02.md) | source scope | source scope | source scope |
| [3. Jackson Core #1698](../../verification/experiments/java-pr-proof-transfer-20/reviews/03.md) | ordinary control | ordinary control | paired JVM readbacks |
| [4. Jackson Core #1693](../../verification/experiments/java-pr-proof-transfer-20/reviews/04.md) | ordinary control | ordinary control | paired JVM readbacks ✓ |
| [5. Commons Collections #731](../../verification/experiments/java-pr-proof-transfer-20/reviews/05.md) | paired JVM readbacks | paired JVM readbacks | paired JVM readbacks ✓ |
| [6. Commons Collections #742](../../verification/experiments/java-pr-proof-transfer-20/reviews/06.md) | source scope | source scope | first job stopped |
| [7. jsoup #2595](../../verification/experiments/java-pr-proof-transfer-20/reviews/07.md) | paired JVM readbacks | paired JVM readbacks | withheld |
| [8. jsoup #2615](../../verification/experiments/java-pr-proof-transfer-20/reviews/08.md) | paired JVM readbacks | paired JVM readbacks | first job stopped |
| [9. Resilience4j #2507](../../verification/experiments/java-pr-proof-transfer-20/reviews/09.md) | paired JVM readbacks ✓ | paired JVM readbacks ✓ | paired JVM readbacks ✓ |
| [10. Resilience4j #2510](../../verification/experiments/java-pr-proof-transfer-20/reviews/10.md) | first job stopped | paired JVM readbacks ✓ | withheld |
| [11. Commons Imaging #551](../../verification/experiments/java-pr-proof-transfer-20/reviews/11.md) | ordinary control | ordinary control | paired JVM readbacks ✓ |
| [12. Commons Imaging #558](../../verification/experiments/java-pr-proof-transfer-20/reviews/12.md) | first job stopped | first job stopped | first job stopped |

A check mark means the first attempt addressed the independently accepted requirement, reached the changed public behavior on the original revisions, and passed an independent control. Of the original URL reviews, five first jobs passed, three stopped before later successful attempts, three were withdrawn at the readiness gate and one closed from source. The held entries were left with their original assessments. The current arms did not see the evaluator's key. Earlier scouting had named Collections #731 and jsoup #2615, and the original reports record reuse of prior callers and setup work.

[Sealed source judgments](../../verification/experiments/java-pr-proof-transfer-20/first/evaluator.json) · [All 36 question-choice grades](../../verification/experiments/java-pr-proof-transfer-20/first/grades.json) · [Frozen ordinary workflow](../../verification/experiments/java-pr-proof-transfer-20/first/ordinary.json) · [Matched targets, false controls and original replays](../../verification/experiments/java-pr-proof-transfer-20/engine-grades.json)

## Matched checker tasks

Each pair uses the same compiled driver, guard, ordered classpath, unwind bound and JVM inputs. A counterexample must reproduce on the indicated original revision. Eight drivers ran, including three confined to preservation. Three positions had a source or dependency disposition. Spring's timing and transport observation stopped at driver construction.

| Comparison | Common scope | Stock JBMC, parent → merge | Native, parent → merge |
|---|---|---|---|
| Spring #37234 | driver withheld | — | — |
| Spring #37003 | source/dependency | — | — |
| Jackson Core #1698 | preservation | open → open | open → open |
| Jackson Core #1693 | preservation | open → open | open → open |
| Commons Collections #731 | central | open → open | original JVM refutation → open |
| Commons Collections #742 | source/dependency | — | — |
| jsoup #2595 | central | open → open | original JVM refutation → open |
| jsoup #2615 | central | open → open | open → open |
| Resilience4j #2507 | central | original JVM refutation → refutation rejected on original JVM | open → open |
| Resilience4j #2510 | central | open → open | open → open |
| Commons Imaging #551 | preservation | open → open | open → open |
| Commons Imaging #558 | source/dependency | — | — |

On a retrospective budget check, 8 of 16 executed sides fit 120 seconds per engine for the target, false control and common JVM replay, and a 4 GiB whole-job peak. The recorded subset and its verdicts are in the study index. The live runner used the limits reported below.

The stock refutation for the merged Resilience4j copy at input 1 was rejected by the original JVM. The same input refuted the parent. These verdicts and the unsupported operations on other rows are preserved separately.

Outside the cohort, the same stock package accepted a positive arithmetic assertion and reported its false post-call control at both Java 8 and Java 17 classfile targets. On the actual Commons Lang abbreviation driver the false assertion passed, leaving that stock result open. [Independent stock control](../../verification/experiments/java-pr-proof-transfer-20/measurements/calibration/00/20261205-023600-java-pr-proof-transf-calibration-00-5b4ea4f1/result.json)

## Directed engineering

| Comparison | Outcome | Evidence on the original revisions |
|---|---|---|
| [13. Commons Lang #1875](../../verification/experiments/java-pr-proof-transfer-20/reviews/13.md) | covered | The public abbreviation returns the expected prefix for every registered nonpositive signed offset on the merge. The parent returns a suffix near the signed minimum. |
| [14. Commons Collections #716](../../verification/experiments/java-pr-proof-transfer-20/reviews/14.md) | covered | On the parent a rejected add or remove invalidates the iterator. On the merge the same iterator returns its first element. A valid structural edit invalidates it on both revisions. |
| [15. Commons Lang #1519](../../verification/experiments/java-pr-proof-transfer-20/reviews/15.md) | covered | The parent lacks the int-array overload. The merge returned fresh, correctly ordered arrays in 240 histories and preserved both sources, including aliasing. |
| [16. Agrona #385](../../verification/experiments/java-pr-proof-transfer-20/reviews/16.md) | partial | An ordinary expanding copy preserved the prefix, copied the three source bytes and left the source unchanged on both original Java buffers with bounds checks enabled. |
| [17. Maven #12237](../../verification/experiments/java-pr-proof-transfer-20/reviews/17.md) | covered | Each deployment starts a fresh JVM. An API-visible provider is selected on the merge and fails at XmlService.read on the parent. Both revisions select the context-only provider and both fail with neither provider. |
| [18. Reactor Core #4440](../../verification/experiments/java-pr-proof-transfer-20/reviews/18.md) | partial | Two ordinary refCount(1) subscription and disposal cycles recorded upstream counters (1,0), (1,1), (2,1) and (2,2) on both revisions. |
| [19. H2 #4572](../../verification/experiments/java-pr-proof-transfer-20/reviews/19.md) | partial | A new read-only JVM reopened the private MVStore after two committed versions and read the final value and unchanged sentinel on both revisions. |
| [20. Guava #8850](../../verification/experiments/java-pr-proof-transfer-20/reviews/20.md) | covered | Both revisions matched the independent legacy oracle for 480 calls. On the merge all 5,376 legal bounded slices matched, including overlap, aliasing, an empty needle and a match ending at the upper bound. |

The independent Commons Lang checker bound the abbreviation to the original bytecode on all 2,147,483,649 nonpositive offsets. Only the lowest 17 differ on the parent. The concat family conclusion assumes successful allocation, checked arithmetic and the native array-copy contract. Guava's reviewed nested-loop rule checks termination, the earliest candidate and both input frames on legal JRE array ranges. All four deliberately altered classes failed the stronger observations.

[Signed arithmetic rule](../../verification/experiments/java-pr-proof-transfer-20/assurance13/README.md) · [Helper contracts, loop rules and evaluator variants](../../verification/experiments/java-pr-proof-transfer-20/assurance/README.md)

Six ordinary per-PR publications link the study's revision-bound evidence. Their generic primary qualifier remains open. The native result and independent bytecode conclusions above come from the registered study collectors.

The two intake refusals remain part of the result. For Commons Lang #1519 all three files had the same added and removed lines, and the resulting ArrayUtils blob differed. For Reactor #4440 the two production classes, the stress fixture and the grace test matched. The FluxRefCountTest patch differed. The exact first-parent experiments and the submitted PR aggregates have separate identities. [GitHub file and edit digests](../../verification/experiments/java-pr-proof-transfer-20/directed-patch-attribution.json)

## Cost and reproducibility

The sampled cohort's neutral setup history lists 71 distinct jobs. The 66 collected attempts total 7474.0 wall-seconds and 13237.5 CPU-seconds. This standalone price includes 3 joint setup jobs once. The directed-only increment is 8100.3 wall-seconds. Both added arms used the prepared inputs warm. Withheld consumers and failed preparation remain in the ledger.

| Arm | First execution wall-seconds | Warm wall-seconds per useful report | Including shared setup |
|---|---:|---:|---:|
| conventional | 12.2 | 12.2 | 7486.2 |
| stock | 1483.9 | 741.95 | 4478.95 |
| ordinary | 636.3 | 159.07 | 2027.58 |

Rates use every submitted position. Step time omits authoring, queue waiting and parallel overlap. Repository setup jobs are charged once per arm when it is priced as a standalone workflow. The public records also identify model versions, worker revisions, prompt digests, available token counters, job timing, memory and prior examples.

Arms A and B each had one clean conversation across twelve PRs. Their published session meters recorded 21,745 and 24,208 output tokens against a requested ceiling of 20,000. The watcher recorded 30 historical C phases and $274.40 in phase charges. The three arms used different session and budget arrangements. An equal-budget causal comparison remains open.

[A/B session meters](../../verification/experiments/java-pr-proof-transfer-20/first/author-costs.json) · [C phases, versions and spending](../../verification/experiments/java-pr-proof-transfer-20/first/ordinary-costs.json) · [Recorded interventions](../../verification/experiments/java-pr-proof-transfer-20/first/interventions.json) · [Independent worker prompts](../../verification/experiments/java-pr-proof-transfer-20/first/prompts.json) · [Shared setup and unsuccessful attempts](../../verification/experiments/java-pr-proof-transfer-20/setup-costs.json) · [Collected jobs](../../verification/experiments/java-pr-proof-transfer-20/jobs.json)

The independent in-project operator used separate drivers and cold job checkouts for positions 13, 17, 19 and 20. The study used a shared host and authenticated artifact pool. External replication and an independently selected larger population remain open.

[Reproduction preregistration](../../verification/experiments/java-pr-proof-transfer-20/reproduction/reproduction.json) · [Machine-readable study and case bounds](../../verification/experiments/java-pr-proof-transfer-20/results.json)

Conventional first-attempt execution used 15.6 CPU-seconds and peaked at 117.9 MiB. The elapsed span from authoring to the last collected job was 2420 seconds. Per useful runtime report, this gives 2420.0 elapsed seconds and 15.6 CPU-seconds.

Stock first-attempt execution used 1496.2 CPU-seconds and peaked at 6144.0 MiB. The elapsed span from authoring to the last collected job was 4237 seconds. Per useful runtime report, this gives 2118.5 elapsed seconds and 748.1 CPU-seconds.

The original C wave's eight first review jobs used 984.5 CPU-seconds. Across all thirteen review jobs, including prior repairs, it used 1786.3 CPU-seconds. The original worker legs spanned 41504 elapsed seconds. Model spending spans whole sessions and includes retries.

The runner enforced 120 seconds per invocation. The sum of invocations on a side exceeded the stated 120-second per-revision authoring envelope for 6 stock-arm sides and 8 common-task sides. The resource record identifies every affected side. [Time, model meters and memory](../../verification/experiments/java-pr-proof-transfer-20/resources.json)

The declared 4 GiB measurement allowance was a scheduler estimate. The collected first-arm jobs record a 6 GiB hard limit. Measured peaks exceeded 4 GiB in 2 of the twelve stock-arm jobs and 1 of the eight common-task jobs.

All four preselected reproductions passed across sixteen JVM invocations. The operator verified the seven-offset boundary replay, all six cold provider deployments, the ordinary durable H2 readback and the complete bounded Guava enumeration. The H2 and Maven builds required new readiness receipts at the same pinned revisions. [Independent reproduction judgment](../../verification/experiments/java-pr-proof-transfer-20/reproduction/review.json)

## After the first ledger

The first scores and engine grades were sealed at `aa97b69824db`. Only the five failed A/B attempts were selected for repair. The first receipts and claims are retained. [Frozen first attempt ledger](../../verification/experiments/java-pr-proof-transfer-20/first/measured.json)

| Position | Arm | Repair | Subsequent evidence | Step seconds |
|---|---|---|---|---:|
| 1. Spring #37234 | conventional | Recover two missing repacked libraries from another retained setup, checked against all original ordered digests. | [changed public behavior](../../verification/experiments/java-pr-proof-transfer-20/measurements/adaptive-conventional/01/20261205-030000-java-pr-proof-transf-adaptive-conventiona-07dd3b1e/result.json) | 3.3 |
| 10. Resilience4j #2510 | conventional | Close the real registry in finally. The frozen version incorrectly assumed it implemented AutoCloseable. | [changed public behavior](../../verification/experiments/java-pr-proof-transfer-20/measurements/adaptive-conventional/10/20261205-030000-java-pr-proof-transf-adaptive-conventiona-4487076f/result.json) | 1.2 |
| 12. Commons Imaging #558 | conventional | Run the existing original consumer build on its prepared offline operation with CASE_JARS_TO. Bind every ordered runtime entry before running the unchanged caller. | [loaded dependency](../../verification/experiments/java-pr-proof-transfer-20/measurements/adaptive-conventional/12/20261205-030000-java-pr-proof-transf-adaptive-conventiona-67565222/result.json) | 128.9 |
| 1. Spring #37234 | stock | Recover two missing repacked libraries from another retained setup, checked against all original ordered digests. | [changed public behavior](../../verification/experiments/java-pr-proof-transfer-20/measurements/adaptive-stock/01/20261205-030000-java-pr-proof-transf-adaptive-stock-01-c0da30f1/result.json) | 3.3 |
| 12. Commons Imaging #558 | stock | Run the existing original consumer build on its prepared offline operation with CASE_JARS_TO. Bind every ordered runtime entry before running the unchanged caller. | [loaded dependency](../../verification/experiments/java-pr-proof-transfer-20/measurements/adaptive-stock/12/20261205-030000-java-pr-proof-transf-adaptive-stock-12-13e94098/result.json) | 127.7 |

Across the nine runtime positions, the first results plus the separately recorded repairs cover 3/9 for A and 3/9 for B. The historical C publications after their own retries cover 5/9. Both recovered Imaging deployments are counted separately as dependency evidence.

Spring reused byte-identical repacks from another setup. This recovery transferred to both independent callers. Imaging reused the original unoverridden consumer recipe. The registry source repair was exercised on one PR. The earlier ordinary workflow's retry history remains separate, and its three held entries would require the operator to release them before another ordinary end-to-end attempt.

[First stops, repair identities, costs and observations](../../verification/experiments/java-pr-proof-transfer-20/adaptations.json)

## Remaining gaps

- Agrona's rejection-state guarantee needs evidence for all source overloads and the receiver state at the rejection boundary. [Agrona #385](../../verification/experiments/java-pr-proof-transfer-20/reviews/16.md)
- Reactor's early cancellation and concurrent schedules need a transition-to-bytecode account and a qualified schedule model. H2's pre-force extent ordering needs an observed physical sequence and a storage model for any crash claim. [Reactor #4440](../../verification/experiments/java-pr-proof-transfer-20/reviews/18.md) · [H2 #4572](../../verification/experiments/java-pr-proof-transfer-20/reviews/19.md)
- Spring's neutral common driver stopped at timing and transport observation. Jackson's two safe common controls and Imaging's ordinary allocator control keep their broader obligations open. [Spring timeout](../../verification/experiments/java-pr-proof-transfer-20/reviews/01.md) · [Jackson parser](../../verification/experiments/java-pr-proof-transfer-20/reviews/03.md) · [Jackson ownership](../../verification/experiments/java-pr-proof-transfer-20/reviews/04.md) · [Imaging allocation](../../verification/experiments/java-pr-proof-transfer-20/reviews/11.md)
- The signed abbreviation fixes a string and width. The concat theorem trusts the general JDK copy contract. The Guava theorem uses the matched JRE method, valid bounds and sequential array semantics. [Abbreviation](../../verification/experiments/java-pr-proof-transfer-20/reviews/13.md) · [Concat](../../verification/experiments/java-pr-proof-transfer-20/reviews/15.md) · [Ranged search](../../verification/experiments/java-pr-proof-transfer-20/reviews/20.md)
- The evidence supports an in-project pilot. An external evaluator, fresh per-case conversations for every arm and enforced equal model and machine budgets would be needed for a broader performance estimate.

Reopen the existing study with `python3 verification/experiments/java-pr-proof-transfer-20/audit.py`. To regenerate from collected receipts run `python3 verification/experiments/java-pr-proof-transfer-20/publish.py --refresh --require-settled --official --audit`. If the receipts are on another local head, pass its checkout with `--collector`.
