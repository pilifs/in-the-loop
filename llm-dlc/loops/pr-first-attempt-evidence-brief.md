---
queue.kind: product
queue.setup: none
---
# Turn the right PR question into evidence on the first attempt

## Outcome

A maintainer submits a PR through the ordinary Proof Workflow and can tell what changed for its consumer, whether the first attempt actually observed that change on the original revisions, and how strong the conclusion is. An operator can see the first missing input early enough to avoid a wasted job and can reopen a reported conclusion from its receipts.

Transfer-20 identified a specific loss. On nine behavior-changing PRs, the ordinary workflow chose a question that fully covered the independent requirement eight times, reached the central runtime path five times, and produced useful evidence on the first attempt four times. Of the five misses, three stopped at readiness, one expected a facade to load on a direct parser call, and one measured diagnostic behavior compatible with either answer to the central question. The eight directed cases are a separate population. [Study and scoring rule][study] · [Per-position accounting][first]

Ship the following four changes through ordinary planning, setup, job admission, and publication. Start with the landed workflow-operations and consumer-evidence changes. Retain the frozen study and use named successor assessments for new work. The recorded jobs, sources and deployments are available by key; request additional setup through the pipeline only where a replay identifies a missing input. [Operations baseline][operations] · [Consumer-evidence baseline][consumer]

## 1. Check the caller’s actual path to its artifacts before dispatch

Use one description of the required task, evidence level, JDK, ordered artifacts and provider classes from planning through execution. A mapped setup task already counts when its receipt satisfies the role. Extend that check to the specific public call each claim makes. For jsoup #2615 a direct parser call can correctly run without loading the jsoup facade. Check the origin of a class the call actually uses. A cheap launch against the prepared deployment is appropriate when static inspection cannot settle the binding. Reuse the launch evidence if the caller, inputs, and deployment still match.

**Acceptance.** Exercise the jsoup #2615 failure and a wrong-provider control. Reassess Spring #37234, jsoup #2595, and Resilience4j #2510 against their original pins, questions, and available setup receipts under new keys. Keep their original withdrawals in the study. Report four facts for each successor: whether the required inputs were admitted, the caller started, the central observation was obtained, and its independent control passed. If inputs are missing, the preflight names the exact role, artifact or class before the expensive job starts. Preserve evidence of any skipped changed tests. A successful launch alone earns no behavioral verdict. [Original stops and frozen plans][first]

## 2. Challenge what the observer measures

Before execution, record one plausible wrong implementation that could appear to pass the proposed check. State the public observation that would distinguish it and the independent control that should still hold. For a scoped preservation claim, state what central question remains open. Put this in the existing plan and carry it into the report. A prose prediction earns credit once the registered observer actually distinguishes the alternatives on its evidence.

**Acceptance.** On Jackson Core #1698, use a benign synthetic diagnostic and a configured limit. Observing the spelling or confirming the configuration was read cannot settle whether the limit affected the public diagnostic. On H2 #4572, a clean reopen with the expected value and sentinel can pass under different write/force orders. Exercise the distinction with a controlled trace whose order changes while its final readback stays the same. The regular report must keep a clean-reopen result scoped to persistence and require original implementation evidence for any ordering claim. A synthetic ordering trace can test the observer. It cannot establish crash durability. [Jackson judgment][jackson] · [H2 evidence and missing observation][h2]

## 3. Publish checked bytecode rules in the standard review

Six directed cases had standard publications that linked the study evidence while their generic primary verdict remained open. Extend the existing receipt qualifier to accept a checked rule for the exact registered method and claim. Bind the checker and rule identity, original class bytes, descriptor, caller, assumptions, input guard, and independent control. Show the per-side conclusion and how it answers the change question in both Markdown and JSON. A missing premise leaves the affected conclusion open and names it.

**Acceptance.** Reopen Commons Lang #1875’s signed-offset rule for its fixed string and width. Its domain covers 2,147,483,649 offsets, and the two releases differ on the lowest 17. Then reopen Guava #8850’s nested-search rule, retaining its valid range, earliest-match, termination and array-preservation conditions. Use the ordinary publisher and the archived receipts. A swapped method or revision, a changed loop, and a scalar-search certificate offered for the nested search must all lose qualification. Repeating publication from identical evidence reproduces both reports. [Signed-offset evidence][lang] · [Guava rule and altered classes][guava] · [Existing publisher controls][consumer]

## 4. Recognize a complete finite JVM check and its limits

All eight executed matched drivers had two or four selector values. Their receipts contain all 44 selector/revision observations. Make the ordinary qualifier check that the declared guard, complete selector set, deployed caller and recorded results agree. For deterministic histories on a pinned deployment, publish what held or failed over that finite domain. List any remaining symbolic inputs, environmental variation, or schedule obligations separately. Keep the strict checker’s own outcome visible. Three of the eight matched drivers exercised preservation alone.

**Acceptance.** Recount the eight registrations from their original receipts. For each side, either certify complete selector coverage or name the missing condition. On a deterministic case, removing a selector, duplicating one in its place, or substituting another deployment must prevent a complete-domain verdict. On a schedule-dependent fixture, visiting every selector must leave the schedule dimension open. Show one ordinary report that gives a maintainer a complete finite answer alongside an open strict proof, with a reason to spend more checker time only if a stronger question remains. Reuse the finite-census work already demonstrated on streaming cases. [Matched registrations][matched] · [Per-side observations and checker grades][grades] · [Finite-census precedent][streaming]

## Stopping point

Deliver the product changes, regression tests at the owning layers, and one results page linking the ordinary reports and collector receipts. Show separate counts for central questions chosen, useful evidence on the first attempt, and qualified implementation proofs or original-JVM counterexamples. Keep initial attempts, assisted reassessments, and directed replays in separate columns. Charge cold preparation, reused inputs, worker effort, checker time and retries explicitly where measured. Label missing costs.

Run the existing study audit to verify the frozen baseline. Record which historical first stop each change removed, the first blocker that remains, and what the next unseen cohort can measure. Success here is a working capability with positive and negative evidence through the normal entry points. The continuous-PR pilot can measure its live yield on new merges. [Frozen study audit][audit] · [Continuous pilot measures][continuous]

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
