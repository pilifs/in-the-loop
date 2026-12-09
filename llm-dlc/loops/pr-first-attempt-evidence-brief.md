---
queue.kind: product
queue.client: codex
queue.model: gpt-6.2-astra
queue.effort: max
queue.session: abaf5e8b-2258-41fb-b177-52fb6a14dcb7
queue.proofMode: single-parent
queue.setup: none
queue.generate: none
---

# 04 · Turn the right PR question into evidence on the first attempt

**Queue entry** `pr-first-attempt-evidence`. The shared Astra parent implements the qualifier and proves the disclosed examples. Brief 05 qualifies independent transfer workers.

## Outcome

A maintainer submits a PR through the ordinary Proof Workflow and can tell what changed for its consumer, whether the first attempt actually observed that change on the original revisions, and how strong the conclusion is. An operator can see the first missing input early enough to avoid a wasted job and can reopen a reported conclusion from its receipts.

Transfer-20 identified a specific loss. On nine behavior-changing PRs, the ordinary workflow chose a question that fully covered the independent requirement eight times, reached the central runtime path five times, and produced useful evidence on the first attempt four times. Of the five misses, three stopped at readiness, one expected a facade to load on a direct parser call, and one measured diagnostic behavior compatible with either answer to the central question. The eight directed cases are a separate population. [Study and scoring rule][study] · [Per-position accounting][first]

Ship the following four changes through ordinary planning, setup, job admission, and publication. Start with the landed workflow-operations and consumer-evidence changes. Retain the frozen study and use named successor assessments for new work. The recorded jobs, sources and deployments are available by key. Request additional setup through the pipeline only where a replay identifies a missing input. [Operations baseline][operations] · [Consumer-evidence baseline][consumer]

## Execution order and ownership

1. **Prepare the semantic changes independently.** With spare capacity during the commit redesign, audit the baseline, pin the registrations, prepare the provider and observer controls in sections 1–2, and implement the receipt qualifiers and small private fixtures for sections 3–4. Reuse archived deployments and receipts. Coordinate shared files with the recovery work. Give the writer’s acceptance run first claim on constrained execution capacity.
2. **Integrate one review path.** Use the existing project publisher’s qualification code and the staged review preparation from brief 01. Pass the pinned registration, source revision, deployment, receipt set and qualifier version into that path. Supply all changed JSON, Markdown and referenced outputs as one validated review generation. Let the publication consumer and canonical writer from brief 02 own visibility, retry and stale-generation checks. If that interface is still being built, freeze the fixture inputs and expected reports and resume integration when the interface passes its receipt-retry rehearsal. [Run-operations recovery](in-the-loop-run-operations-recovery-brief.md) · [Event-driven commits](02-event-driven-commits.md)
3. **Validate through the ordinary workflow.** Run the named successor assessments through planning, setup, admission and review. Run semantic negative controls on the same pinned inputs. When republishing identical receipts, expect matching semantic results, one current coherent review and zero new proof-job submissions. Record any fresh execution needed to produce a missing observation.
4. **Freeze the quality version before measuring live yield.** Record the plan, qualifier, publication and product revisions. Keep the Transfer-20 study audit fixed. The admission pilot and effort comparison can measure the resulting quality on an unseen cohort with a fixed version. If a version changes mid-cohort, label the boundary and compare like versions. Upstream merge discovery can proceed independently of this experiment. [Admission pilot](in-the-loop-continuous-merged-pr-verification-brief.md) · [Effort and live evaluation](09-merged-pr-effort-and-live-evaluation.md)

The shared Lean step in [10](in-the-loop-lean-kernel-check-brief.md) can later supply additional evidence to this same review path. The bounded streaming rule in [12](proof-follow-ups-brief.md) owns a different obligation. Accept 04 against its JVM and bytecode controls independently of their delivery.

Use the four contracts below to measure the accuracy and scope of the PR evidence. Brief 02 records publication lag and verifies recovery after dispatcher retries. [Original first-attempt brief][source]

## 1. Check the caller’s actual path to its artifacts before dispatch

Use one description of the required task, evidence level, JDK, ordered artifacts and provider classes from planning through execution. A mapped setup task already counts when its receipt satisfies the role. Extend that check to the specific public call each claim makes. For jsoup #2615 a direct parser call can correctly run without loading the jsoup facade. Check the origin of a class the call actually uses. A cheap launch against the prepared deployment is appropriate when static inspection cannot settle the binding. Reuse the launch evidence if the caller, inputs, and deployment still match.

**Acceptance.** Exercise the jsoup #2615 failure and a wrong-provider control. Reassess Spring #37234, jsoup #2595, and Resilience4j #2510 against their original pins, questions, and available setup receipts under new keys. Keep their original withdrawals in the study. For each successor, report whether the required inputs were admitted, whether the caller started, whether it obtained the central observation, and whether its independent control passed. If inputs are missing, the preflight names the exact role, artifact or class before the expensive job starts. Preserve evidence of any skipped changed tests. A successful launch alone earns no behavioral verdict. [Original stops and frozen plans][first]

## 2. Challenge what the observer measures

Before execution, record one plausible wrong implementation that could appear to pass the proposed check. State the public observation that would distinguish it and the independent control that should still hold. For a scoped preservation claim, state what central question remains open. Put this in the existing plan and carry it into the report. A prose prediction earns credit once the registered observer actually distinguishes the alternatives on its evidence.

**Acceptance.** On Jackson Core #1698, use a benign synthetic diagnostic and a configured limit. Observing the spelling or confirming the configuration was read cannot settle whether the limit affected the public diagnostic. On H2 #4572, a clean reopen with the expected value and sentinel can pass under different write/force orders. Exercise the distinction with a controlled trace whose order changes while its final readback stays the same. The regular report must keep a clean-reopen result scoped to persistence and require original implementation evidence for any ordering claim. A synthetic ordering trace can test the observer. It cannot establish crash durability. [Jackson judgment][jackson] · [H2 evidence and missing observation][h2]

## 3. Publish checked bytecode rules in the standard review

Six directed cases had standard publications that linked the study evidence while their generic primary verdict remained open. Extend the existing receipt qualifier to accept a checked rule for the exact registered method and claim. Bind the checker and rule identity, original class bytes, descriptor, caller, assumptions, input guard, and independent control. Show the per-side conclusion and how it answers the change question in both Markdown and JSON. A missing premise leaves the affected conclusion open and names it.

**Acceptance.** Reopen Commons Lang #1875’s signed-offset rule for its fixed string and width. Its domain covers 2,147,483,649 offsets, and the two releases differ on the lowest 17. Then reopen Guava #8850’s nested-search rule, retaining its valid range, earliest-match, termination and array-preservation conditions. Use the ordinary publisher and the archived receipts. A swapped method or revision, a changed loop, and a scalar-search certificate offered for the nested search must all lose qualification. Repeating publication from identical evidence reproduces both reports. [Signed-offset evidence][lang] · [Guava rule and altered classes][guava] · [Existing publisher controls][consumer]

## 4. Recognize a complete finite JVM check and its limits

All eight executed matched drivers had two or four selector values. Their receipts contain all 44 selector/revision observations. Make the ordinary qualifier check that the declared guard, complete selector set, deployed caller and recorded results agree. For deterministic histories on a pinned deployment, publish what held or failed over that finite domain. List any remaining symbolic inputs, environmental variation, or schedule obligations separately. Keep the strict checker’s own outcome visible. Three of the eight matched drivers exercised preservation alone.

**Acceptance.** Recount the eight registrations from their original receipts. For each side, either certify complete selector coverage or name the missing condition. On a deterministic case, removing a selector, duplicating one in its place, or substituting another deployment must prevent a complete-domain verdict. On a schedule-dependent fixture, visiting every selector must leave the schedule dimension open. Show one ordinary report that gives a maintainer a complete finite answer alongside an open strict proof, with a reason to spend more checker time only if a stronger question remains. Reuse the finite-census work already demonstrated on streaming cases. [Matched registrations][matched] · [Per-side observations and checker grades][grades] · [Finite-census precedent][streaming]

## Qualification controls for the first published result

Run these controls within the four contracts above. Reuse the source records and qualifiers already in the repository.

1. **Count what the named test actually exercised (N26, U19).** Pin the expected test scope and evidence-producing step on each side. A preparation or compilation step may legitimately run zero tests. Require the named step, or a declared whole-task aggregate, to read the step’s actual report directory and account for its expected population, changed tests, skips and reasons. Rehearse preparation followed by an executed named test, a missing named test, all skipped, and an executed parent failure that the fixed side passes. Retain that parent observation. A missing observation cannot earn agreement.
2. **Bind a separately compiled caller to its actual classes (N120, U59).** Reuse the existing class-binding SHA-256 and provider comparison for each claim-relevant class reached by the caller on each side. Record the ordered deployment, original prepared bytes, and loaded origin and digest. Place different bytes for the same class name in a second JAR ahead of the intended one, and substitute a separately compiled caller with the same name but a different digest. The ordinary path must withhold the affected conclusion and identify the mismatch even if the public call returned the expected value. Keep the positive control with the correct order. [Binding implementation][binding-control]
3. **Protect shared setup evidence during member reuse (N35, N36).** Where a member uses a family lock or setup receipt, resolve the owner and the roles the member actually needs before consuming it. Include a member whose original case lacks a comparison file and a member missing one required role. A reuse or refusal writes the member's own record and reason. Verify that the original family JSON and Markdown hashes and a valid sibling's outcome survive both cases.
4. **Require an observed population (U57).** For agreement and finite-domain claims, retain the declared nonempty eligible keys and match one actual result per required key and side to the correct deployment. Removing every key, omitting one side, or replacing a member with a duplicate must produce an explicit unassessed or incomplete verdict, including where two empty lists compare equal.
5. **Reject a stale generated job before spending its budget (N50, U30).** Reuse the existing `project_evidence.work_key` on the frozen project tree at admission. Exercise a changed adapter and a missing registered input. Name the stale or missing input before dispatch, retain the worker's independent check and admit an unchanged registration once. [Project work-key inputs][work-key]
6. **Keep the source decision that explains a re-pin (N40, U20).** On a re-pin that performs no fetch, retain the identity and provenance of an earlier unlisted source proposal alongside the current lock and separately dated approval status. A historical observation grants no access. Show that an ordinary explicit human grant updates the current status without erasing the original withhold.
7. **Make reuse after a checker soundness fix explicit (N124).** For legacy native verdicts this brief actually imports or republishes, identify the producing checker revision, rule or affected execution path and any existing recheck receipt. Reuse covered receipts. Where dispatch or refused-initializer behavior could change the answer and the revision or recheck is missing, withhold that grade until an applicable recheck supplies it. Show a known-covered and an affected or unknown fixture, preserved historical grade, current grade and reason. Count imports examined, already rechecked and still withheld. VF-055 already records 38 historical statements and 60 campaign statements rechecked. Its remaining audit has a different denominator. [VF-055 rechecks][soundness]

Update the setup guidance touched by these changes (N134). Its capability table should distinguish the supported Ivy routing and the S48 receipt for a real Maven Central fetch from still-unproven setup paths. [Repository door][door-layout] · [S48 results][door-results]

[work-key]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/llm-dlc/tools/project_evidence.py#L523-L540
[door-layout]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/jobs/door.py#L31-L59
[door-results]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/llm-dlc/loops/in-the-loop-door-online-follow-up-results.md#L9-L14
[binding-control]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/examples/tools/targets/class_binding.py#L145-L156
[soundness]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/verification/findings.md#L1480-L1496

## Stopping point

Deliver the product changes, regression tests at the owning layers, and one results page linking the ordinary reports and collector receipts. Show separate counts for central questions chosen, useful evidence on the first attempt, and qualified implementation proofs or original-JVM counterexamples. Keep initial attempts, assisted reassessments, and directed replays in separate columns. Charge cold preparation, reused inputs, worker effort, checker time and retries explicitly where measured. Label missing costs.

Run the existing study audit to verify the frozen baseline. Record which historical first stop each change removed, the first blocker that remains, and what the next unseen cohort can measure. Success here is a working capability with positive and negative evidence through the normal entry points. The continuous-PR pilot can measure its live yield on new merges. [Frozen study audit][audit] · [Continuous pilot measures][continuous]

Hand the landed revision, qualifier versions, ordinary submission command, and receipt-backed review lookup to [05 · First-attempt evidence hardening](05-first-attempt-evidence-hardening.md). Record the cases and materials disclosed here for that setup agent and the evaluator in [09](09-merged-pr-effort-and-live-evaluation.md). Prepare private controls while 02 is in progress. Use the accepted writer interface for shared publication, and route any defect observed in [03](03-event-driven-commits-hardening.md) to its writer owner.

[source]: https://github.com/pilifs/in-the-loop/blob/a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc/llm-dlc/loops/pr-first-attempt-evidence-brief.md
[study]: https://github.com/pilifs/in-the-loop/blob/3491ea2127f8e0483d87de6f547322926d324109/llm-dlc/loops/java-pr-proof-transfer-20-brief-results.md
[operations]: https://github.com/pilifs/in-the-loop/blob/3491ea2127f8e0483d87de6f547322926d324109/llm-dlc/loops/in-the-loop-proof-workflow-operations-brief-results.md
[consumer]: https://github.com/pilifs/in-the-loop/blob/3491ea2127f8e0483d87de6f547322926d324109/llm-dlc/loops/pr-consumer-evidence-brief-results.md
[first]: https://github.com/pilifs/in-the-loop/blob/3491ea2127f8e0483d87de6f547322926d324109/verification/experiments/pr-consumer-evidence/first-attempts.md
[jackson]: https://github.com/pilifs/in-the-loop/blob/3491ea2127f8e0483d87de6f547322926d324109/verification/experiments/java-pr-proof-transfer-20/reviews/03.md
[h2]: https://github.com/pilifs/in-the-loop/blob/3491ea2127f8e0483d87de6f547322926d324109/verification/experiments/java-pr-proof-transfer-20/reviews/19.md
[lang]: https://github.com/pilifs/in-the-loop/blob/3491ea2127f8e0483d87de6f547322926d324109/verification/experiments/java-pr-proof-transfer-20/assurance13/README.md
[guava]: https://github.com/pilifs/in-the-loop/blob/3491ea2127f8e0483d87de6f547322926d324109/verification/experiments/java-pr-proof-transfer-20/assurance/README.md
[grades]: https://github.com/pilifs/in-the-loop/blob/3491ea2127f8e0483d87de6f547322926d324109/verification/experiments/java-pr-proof-transfer-20/engine-grades.json
[matched]: https://github.com/pilifs/in-the-loop/blob/3491ea2127f8e0483d87de6f547322926d324109/verification/experiments/java-pr-proof-transfer-20/matched/matched.json
[streaming]: https://github.com/pilifs/in-the-loop/blob/3491ea2127f8e0483d87de6f547322926d324109/llm-dlc/loops/formal-verification-opportunities-brief-results.md
[continuous]: https://github.com/pilifs/in-the-loop/blob/3491ea2127f8e0483d87de6f547322926d324109/llm-dlc/loops/in-the-loop-continuous-merged-pr-verification-brief.md
[audit]: https://github.com/pilifs/in-the-loop/blob/3491ea2127f8e0483d87de6f547322926d324109/verification/experiments/java-pr-proof-transfer-20/audit.py
