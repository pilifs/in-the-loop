---
format: durable-brief/v1
briefId: finite-words-and-schedule-checks
revision: 2
definitionSha256: b3e1f9eab81c8c120b78cfc7b757c2daf19ef94ac5373a35d2c8474fb11378c1
predecessor: 9f704d4407978ffa8c615bfd89630e1f7fba833f33defd9a414cece7a457f3a3
recordKind: runnable
---

# Solve finite words without an external solver and run JVM schedule checks through the ordinary PR worker

Give proof authors reusable support for work they currently repeat in case directories. Start in `lib/`. Demonstrate each change on a recorded failure or a measured cost, then use a second case or an independent control that could show the change is wrong. The evidence baseline is [develop at `700fee8a4912`][base], 15 December 2026.

This brief holds items 3 and 4 of [`registered-schedule-checks`][parent], split off to run on their own under their original numbers. Items 1 and 2 ran first as [`boolean-predicates-and-word-lemmas`][boolean]. Reuse what it lands and leave its work items to it. The parent keeps items 5 and 6: two strict JDK gaps and the live checksum view. Leave those to it.

## Work order

| Priority | Product change | First evidence of success |
|---|---|---|
| 3 | Portable finite word diagrams | ThreeTen’s fixed clock proof finishes inside the original budget without a Bitwuzla installation |
| 4 | JVM schedule execution and cheaper independent checking | Pool and JUnit need no case-specific Python runner and preserve the evidence below |

Treat these as separately verifiable changes. Start with the library improvement in item 3. While jobs are pending, advance independent work. Keep the schedule deliverable intact. Record the next unsupported operation if a complete proof still needs a broader model.

Read `ARCHITECTURE.md` and the library’s [proof output and ownership rules][libdocs]. Check the starting revision and reuse later fixes. In particular [Brief 20][b20] already advanced the initializer, charset, atomic array and JDK 8 models. The accepted [proof backlog stages 2–3][backlog] own the unchanged Jackson #1698 and example 341 replays and their own quantified cases. Keep those baselines independent and use new assessment identities for this work.

## 3. Make exact finite word solving available without an external solver

The [December ThreeTen measurement][time310] with CaDiCaL hit a 600-second deadline. Solving took 590.533 of 609.700 seconds. In an [earlier comparison][finite310] on the 192 × 192 clock grid, the fixed clock took 5.365 checker seconds. The diagrams answered all 3,123 queries. Both reversal proofs also used diagrams alone. The same-day obligation needed **2,771 backing-solver calls**. These historical runs used different builds. Compare strategies afresh before quoting a speedup.

Expose an explicit, bounded diagram strategy over [`finite_words.rs`][finite] through the [solver interface][sat]. Today `bitwuzla-finite` loads Bitwuzla even for a diagram-only run. CaDiCaL accepts clauses, while the [word encoder][bits] sends terms instead of defining clauses. Simply substituting the backing solver would lose constraints.

Start with diagram-only execution and an explicit unresolved result on limits. Compare against CaDiCaL on the same checker revision, and against the existing finite strategy when its verified solver is available. If adding fallback, reconstruct the whole query from the original inputs with all definitions, assertions and assumptions under the remaining deadline. Preserve default and explicitly selected solvers. Record strategy, limits, actual query counts, fallback, solver identity and proof-cache identity. Keep clause-transcript certification unavailable for term-only answers.

Use a successor to [the timing driver][measure] that records the chosen strategy instead of clearing it. Match the original classpath, observed chronology, guard, assertion, unwind 32, array bound 8 and deadline. Check all 36,864 ordered pairs against the [direct JVM oracle][oracle310]. Require a complete non-vacuous fixed clock, a reproduced parent violation and both reversal checks. Use same-day and forced input/node exhaustion to test fallback or honest refusal. Check overflow, signed division, shifts and model extraction. Report CPU, wall, peak RSS and query counts. The observed chronology premise stays visible.

## 4. Run JVM schedule checks through the ordinary PR worker

A proof author should be able to supply a Java scenario, its allowed outcomes and the search limits, then use the same `project-job` and review workflow as any other public comparison. **Eliminate the per-PR Python runner.** Keep the explorer and the independent checker separate. Make large searches cheaper to check and let a caller who only needs a counterexample stop at a replayable witness.

Demonstrate the change on Commons Pool #452 and JUnit #6261. A maintainer must be able to tell which schedules were covered, which claim failed on a repeated schedule, and which questions remain open, including controls. This is product work using existing comparisons as regression fixtures. Leave the transfer study and its scores intact.

### What the runs exposed

The analysis covers the 8–15 December 2026 schedule jobs on [develop at `700fee8a4912`][base]. The [six Round 2 reviews][round] and [two later reassessments][later] are the eight `assessments/schedule-cover-[12]` directories with a `review.json` under `verification/projects`. Count each assessment once, then follow its attempts to the [collector][dec]. The workload includes reassessments of the same PR on different versions. Keep their study scores separate.

| Work observed | Why it matters |
|---|---|
| 8 Python adapters across 6 PRs, 3,224 lines including diagnostics | Each `public/adapter/*.py` defines `review`, `schedule_rows`, `explore_one` and `records_of` and calls `run_public`, `explore_case` and `verify`. [Pulsar][pulsar], [JUnit][junit1] and [Resilience4j][x4] describe copying the preceding step. Keep domain diagnostics with the cases. |
| 11 jobs, 25,455 summed job seconds including preparation and overlapping runs | All used case commands. None declared `projectWork`. The [latest manifest][manifest] still calls two scripts totaling 658 lines. |
| 23 registered questions, 43 requested sides | The final reviews show 21 established, 8 refuted and 14 open. Two open Pulsar sides have no accepted schedule summary. Counting only checked receipts drops those failures. |

**A duplicate result cost a second 58-minute job.** On [Resilience4j X4.7][x4], one observation mixed original and diagnostic classes. The adapter tried to set it aside but emitted both a finite result and an open result for the same side. The job passed and publication refused it. The corrected job took 3,501 seconds in total, including another 950 schedule runs across X4.6, X4.19 and X4.20. [Pulsar T2.13][pulsar] shows a second problem. Its adapter reported a missing receipt when the explorer had written one and the checker had rejected the records.

**The gap is reproducible without a job.** At local revision `0079e58c13f1`, calling `project_evidence.job_manifest` in memory on each `schedule-cover-2` comparison yielded 15 inputs. Both lists included the custom script but omitted the question file itself, Java scenarios, explorer and controller. The plan does pin the question digest. [The worker][worker] runs the public comparison without dispatching schedules. [The publisher][publisher] already knows how to qualify a supplied row. The [current instructions][workflow] leave the connecting code to each case. Check this again on the starting revision, preserving recent artifact retention and runtime checks.

### Make the registered question executable

Start with a failing test through the real manifest and worker. Use the [RACY and LOCKED stand-ins][fixtures] at the explorer boundary. Require a repeated parent counterexample and a complete fix cover. The current path misses both rows. Keep an ordinary finite comparison as the clean control.

- Give new `public-comparison` plans an explicit, versioned way to request shared execution through `route.scheduleCover`. Reuse the [question format][workflow]. Register each claim, requested sides, scenario sources and hashes, class, actors, allowed observations, predictions, deployment, wait assumptions, per-side run limits and search objective before measurement. Bind the step timeout separately from the estimate. [Brief 14b][limits] estimated 35 minutes per job and recorded an 8,400-second timeout. Preserve old questions, records and custom jobs. Refuse unsupported combinations explicitly.
- Assign each `(claim, side)` to one producer before launch. Reject overlapping finite, schedule, native or diagnostic rows, invalid bounds, missing sources and unknown IDs. Keep mixed diagnostics separate. Check uniqueness again after the finite step **before** starting a search and check completeness before writing results. Model the X4.7 duplicate on a copy and prove it starts zero searches. Preserve [role admission][roles] and control dependencies. Validate the full registration before filtering to eligible claims. A withheld side has one explicit reason.
- Extend [manifest generation][generator] and the shared [input inventory][inputs] so generation, admission from committed bytes and execution agree. Bind the registered question, all scenario inputs, explorer, controller, launcher and relevant shared code. Check the same source identity when qualifying. A change to any of these after registration must fail at the earliest boundary that can see it. Test changed and missing files and a changed search policy.
- Inside the ordinary worker, while the verified classpath is still available, run [`explore_case`][explorer] once per eligible claim and side. Reuse the public comparison’s pinned JDK and **ordered** deployment. Derive original and dependency roles from the prepared artifacts. JUnit has an external dependency between two originals. Verify the effective load order, roles and executed digests. The launcher and compiled scenario precede the archives even though `classpath.json` lists the scenario last. Reject a scenario helper shadowing a project class. Preserve the distinction between archive identity and entry equivalence. Keep JVM readback reuse independent of schedule evidence. Avoid double dispatch for legacy callers of `run_public`.
- Retain the receipt, classpath and compressed records per side. Distinguish failure before a receipt, controller refusal, limit reached, checker rejection and completed search. Preserve the failing stage and evidence. Never turn rejected or missing evidence into a verdict. Have the publisher independently reopen collector outputs, rederive the verdict and witness from the records and compare with the prediction. Test wrong predictions, swapped sides, reordered dependencies, altered source or records, and a receipt present but rejected as in T2.13. Keep valid sibling evidence.

### Check the same evidence with less copying

[`schedule_cover.verify`][checker] constructs `tuple(record["choices"][:position])` for every transition and stores full prefixes as dictionary keys. I checked each compressed file against its receipt and counted choice lengths in the [Pool][pool] and [JUnit][junit] records. Excluding `replayOf` rows, the ten searches contain **1,523 runs and 1,112,062 transitions**. Summing `n × (n − 1) / 2` for each run length `n` gives **504,687,646 references copied by that slice alone**. This is a structural count. Measure elapsed time and memory separately.

On T6.15 fix, 335,541 transitions yield 41,636 distinct nonempty actor prefixes. Their lengths sum to 40,772,187 slots, about 311 MiB of pointers at eight bytes per slot in one key set. Reproduce by sorting choice sequences within each search and counting each suffix beyond its common prefix with the preceding sequence.

Use exact prefix sharing, for example a node per `(parent node, actor)` with the checked transition and enabled set, and a per-run vector of node IDs for race lookups. Avoid retaining full prefixes or relying on hashes alone. Preserve the independent race calculation, determinism tests, enabled actors, refusals, replay checks and complete-search obligations. Share storage only. Pruning schedules requires a separate proof.

Benchmark the old and new checker in fresh processes on the **same** archived records, including the 13 replays, with matched resources. Compare full summaries and first failures, CPU, wall time and peak RSS. Require verdict parity on intact records. Document any intentional rejection of previously accepted damaged evidence. Report the large sides separately. Require elimination of quadratic prefix copying and a measured reduction in peak memory on T6.15 fix. Investigate regressions before shipping. Delete a required alternative, change an enabled set after a shared prefix, and alter a replay on independent copies. None may gain a stronger result.

### Stop early only when one witness settles the question

Keep exhaustive exploration as the default. For an explicitly registered single-property search, allow the explorer to stop when it finds a disallowed terminal and repeats that schedule from the original state. Record the stopping reason and `complete=false`. Derive the first witness index from the records and cross-check the receipt. Require the same choices, instruction sequence including local tails, terminal kind, observation and actor endings. Test a changed index, a changed tail, conflicting replays and a blocked terminal mislabeled as complete. Missing or divergent replay must leave that witness unqualified. An incomplete search can never establish coverage. A prediction must never select the policy.

Use T1.12 parent as the efficiency test. [The explorer][pool] first saw `created=2 idle=2 fifo=[B,A]` at zero-based run 7 of 450. With unchanged order, eight search runs plus replay should suffice. That would avoid 442 search runs. Measure actual time separately. Do not seed the search with a witness. Compare against the retained full-budget record and report actual search and replay counts separately. Keep complete censuses, secondary checks such as T1.17’s empty-pool question, and all ordinary controls on the default path.

### Acceptance on two existing deployments

Use new, separately named product assessments. Pin the prior [Pool][pool] and [JUnit][junit] reviews, unchanged Java callers, scenarios, guards and controls. Reuse the [verified setup handoffs][setup] after checking availability and identities. Both use `landed-tests`. Pool uses Temurin 21 and receipt `26fb5522f53f…`. JUnit uses Temurin 25 and `1a72b5b98efb…`. Request any missing inputs through `/run-setup`. Leave sealed attempts, withdrawn entries, VF-061 holds and the parked VF-127 campaign alone.

Design against Pool. Freeze shared code before applying it to JUnit. Label any subsequent JUnit-driven repair separately. Generate both jobs through the ordinary product path with **zero case-specific Python runners or command edits**. Use the [14b resources][manifest] as starting estimates and record actual limits. Follow the repository’s manifest procedure for jobs of the same shape. Queue heavy comparisons and proof work through `jobs/pipeline.py`. Run the changed tests, cost inventory checks and relevant cheap controls under the repository rules.

| Fixture | Parent | Fix |
|---|---|---|
| Pool T1.12, two additions with one free place | Repeated overflow witness, early stop enabled | Complete cover |
| Pool T1.16, zero places | Open at 150 runs | Complete cover |
| Pool T1.17, unlimited | Refuted, separate empty-pool check open at 300 | Complete cover |
| JUnit T6.8, creator requests its own value | Repeated blocked terminal | Complete cover |
| JUnit T6.15, second requester | Open at 300 | Open at 300 |

Reproduce all 32 Pool and 26 JUnit finite observations and account for all ten main schedule sides, including the three open control sides. Recheck the separate T1.17 prediction on the same records. Keep case-specific diagnostics outside the shared worker. Treat the table as a regression oracle. Investigate any difference against the first divergent record. Never tune bounds to recover a prediction. Keep sequential consistency, the fixed initial state, actor limits and wait assumptions visible. No Java memory model, unbounded-history or strict native claim follows.

## Verification and delivery

Reopen the linked registrations, pins, toolchains and readiness receipts before use. The [ThreeTen setup][setup310] and [schedule jobs][manifest] identify the prepared inputs. Request missing material through `/run-setup`. Use ordinary changed-test and cost checks, including the cheapest failing and passing controls per change. Submit heavy runs and proof-tier checks through `jobs/pipeline.py`, grouping like jobs in a manifest. Keep old results, frozen recipes and sealed evaluations immutable. Use fresh jobs for changed claims or bindings.

## Other opportunities considered

Keep these independent of the two deliverables.

- **More precise memory access records.** In [JUnit T6.15][junit] the checker conservatively treats `Unsafe` accesses on one object as conflicting. Extend [the controller][controller] and [independent footprint checks][foot] together only when the JDK build, receiver and non-overlapping field locations can be established. Preserve conflicts on alias, unknown offset or overlapping width. Validate against the full search on small cases before measuring a larger bound.
- **Search reduction.** [Round 2][round] found only 218 distinct partial orders in 3,785 Pulsar runs. Skipping equivalent orders needs an independently checkable certificate. This brief changes neither the dependence relation nor the obligations for a complete cover.

## Stopping point

Return a results page with one row per work item, linked to the implementation, registered inputs, test or job receipts, strongest conclusion, cost and first remaining blocker. Include before/after timings under matched conditions, how much case code the author still needs and which second consumer worked without changes. Update `lib/README.md`, `ARCHITECTURE.md` and `llm-dlc/project-proof.md` where their contracts change, with minimal usage examples. Verify JSON and Markdown through normal review preparation and readback. Distinguish prepared from published.

Stop once every work item has its comparison or a reproducible first blocker with the next experiment named. Never relax a guard, add trust, treat a job exit as proof or increase a bound to meet a target. Resolve faulty controls before crediting the affected route. Leave the next naturally occurring schedule case a check for adoption without a copied script.

[base]: https://github.com/pilifs/in-the-loop/tree/700fee8a491240afe8bd20cc9a92f72f14fe7ca8
[round]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/concurrency-transfer-10/round-2-score.md
[later]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/14b-transfer-10-round-3-single-parent-results.md
[dec]: https://github.com/pilifs/in-the-loop/tree/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/results/2026/12
[manifest]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/concurrency-transfer-10/14b-schedule-cover-2.manifest.json
[worker]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/tools/project_worker.py
[publisher]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/tools/project_schedule_cover.py
[workflow]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/project-proof.md#schedules-on-the-jvm
[fixtures]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/tools/test_project_schedule_cover.py
[generator]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/tools/project_evidence.py
[inputs]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/jobs/project_inputs.py
[explorer]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/examples/tools/targets/schedule_explorer.py
[checker]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/python/schedule_cover.py#L178-L263
[setup]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/concurrency-transfer-10/turn-14-handoff.md
[pulsar]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/assessments/schedule-cover-1/evidence-notes.md
[x4]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/projects/resilience4j/resilience4j/2506/fc5636b379e5d94247fe1ad8d7521241eb26e9ea-7e3ab5252ed380b596e25240f19376a4435570b8/assessments/schedule-cover-1/evidence-notes.md
[pool]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/assessments/schedule-cover-2/evidence-notes.md
[junit1]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-1/evidence-notes.md
[junit]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-2/evidence-notes.md
[roles]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/tools/project_environment.py
[limits]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/14b-transfer-10-round-3-single-parent.md#L113-L117
[libdocs]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/README.md#proof-output
[b20]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/llm-dlc/loops/20-strict-native-pr-verifier-expansion-results.md
[time310]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/jvmcontract-18/after/310.json
[finite310]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/examples/310-threeten-complete-hours/records/finite-solver-comparison.json
[finite]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/bmc/finite_words.rs
[sat]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/bmc/sat.rs
[bits]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/src/bmc/bits.rs
[measure]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/experiments/jvmcontract-18/measure.py
[oracle310]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/examples/310-threeten-complete-hours/README.md
[backlog]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/briefs/accepted/proof-backlog-stages-2-3.md
[setup310]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/verification/setups/jvmcontract-18-threeten/setup-record.md
[foot]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/lib/python/schedule_cover.py#L77-L115
[controller]: https://github.com/pilifs/in-the-loop/blob/700fee8a491240afe8bd20cc9a92f72f14fe7ca8/examples/tools/targets/java/schedules/ScheduleController.java#L876-L950
[parent]: registered-schedule-checks.md
[boolean]: boolean-predicates-and-word-lemmas.md

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {},
  "identity": {
    "briefId": "finite-words-and-schedule-checks",
    "family": null,
    "intent": "product",
    "lineage": {
      "kind": "amendment"
    },
    "predecessor": "9f704d4407978ffa8c615bfd89630e1f7fba833f33defd9a414cece7a457f3a3",
    "queueName": "finite-words-and-schedule-checks",
    "revision": 2
  },
  "members": {},
  "prompts": {
    "domain": {
      "continue": "Continue to review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.",
      "continueInline": false,
      "first": "Review and implement {brief}. Be aspirational with how you approach the work to maximize quality and efficiency.",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief"
      ],
      "templateName": "aspirational-product",
      "templatePath": "llm-dlc/loops/domain-prompt-aspirational-product.md",
      "templateSha256": "e86aca12b336281e47a37c5adc9fa11758e36fc5bc0355e029b6fd7eebad8229"
    },
    "review": {
      "continue": "Continue as the pre-landing FIXER / REVIEW AGENT for {brief} (reviewing `{base}..{head}` from `{domain_run}`). Finish any remaining check, apply only confident fixes with targeted verification, update `{section}` in {brief}, commit via `python3 llm-dlc/tools/sync.py commit` leaving a clean working copy, and stop with a concise summary.",
      "continueInline": false,
      "first": "You are the pre-landing FIXER / REVIEW AGENT for {brief}. You are reviewing the unlanded commits `{base}..{head}` produced by `{domain_run}` in this workspace before they land.\n\nCommits under review:\n{commits}\n\nInspect the brief ({brief}) and the diff (`jj --no-pager diff --from {base} --to {head}` and `jj --no-pager log -r '{base}..{head}'`). Your goal is to catch bugs, edge cases, regressions, missing or weak tests, inventory/doc drift (`lib/tests/costs.json`, `ARCHITECTURE.md`), or unmet brief requirements in this single cycle without stalling landing:\n\n1. **Fix confidently.** When you find a concrete issue you are confident how to fix, make the minimal, clean fix, verify with targeted tests (`python3 lib/tools/test_costs.py run --changed` or the affected test suites, plus `python3 lib/tools/test_costs.py lint` if tests changed), and commit via `python3 llm-dlc/tools/sync.py commit`.\n2. **Note uncertainties — never block.** If something is ambiguous, higher-risk, or outside a clean quick fix, leave the code untouched and record a clear follow-up note so a person can revisit it later without holding up the queue.\n3. **Update {brief}.** Add or update a `{section}` section at the end of {brief} summarizing:\n   - **Fixes applied:** what you fixed, commit/change IDs, and verification run (or `None`).\n   - **Notes / follow-ups:** any uncertain findings, trade-offs, or caveats with file paths (or `None`).\n   Commit the brief update via `python3 llm-dlc/tools/sync.py commit` so the working copy is completely clean.\n\nKeep edits tightly scoped to `{base}..{head}`. The queue returns substantive fixes to the original domain agent for a single final pass. Leave that handover to the watcher. Do not push, promote, or start any runs (VF-045). End with a brief summary of what you fixed and noted.",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief",
        "base",
        "head",
        "commits",
        "domain_run",
        "section"
      ],
      "templateName": "review-agent",
      "templatePath": "llm-dlc/loops/review-agent-template.md",
      "templateSha256": "7d2dcd7dd95cfb1a2a5a0dab10166f47a69c9dc9f57877e30c408030c8327e89"
    }
  },
  "recordKind": "runnable",
  "runtimeRules": {
    "hostAuthority": [
      "capacity",
      "sourceGrants",
      "credentials",
      "liveBudgets",
      "queueHolds"
    ],
    "phases": {
      "domain": {
        "enabled": true,
        "handover": {
          "bindingPoint": "phase-start",
          "rule": "compact",
          "threshold": "1k"
        },
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "client": "agy",
            "kind": "product"
          },
          "value": "previous"
        }
      },
      "generate": {
        "enabled": false,
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "generateClient": "codex",
            "generateKind": "pull-requests"
          },
          "value": "previous"
        }
      },
      "review": {
        "enabled": true,
        "handover": {
          "bindingPoint": "review-start",
          "rule": "compact",
          "threshold": "450k"
        },
        "profile": {
          "bindingPoint": "review-start",
          "rule": "explicit"
        },
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "reviewClient": "codex"
          },
          "value": "previous"
        }
      },
      "setup": {
        "enabled": false,
        "session": {
          "bindingPoint": "phase-start",
          "rule": "new",
          "scope": {
            "client": "claude"
          },
          "value": "new"
        }
      }
    }
  },
  "schema": "durable-brief/v1",
  "settings": {
    "artifacts": {
      "enabled": false
    },
    "defaultsSnapshot": {
      "kindsFile": "llm-dlc/loops/brief-kinds.json",
      "kindsSha256": "39ca8228eef0c035765a8bf0cbab31a9c49c43f735e9635f28d9e6bbed2b9bda"
    },
    "execution": {
      "aimsToUnblock": [],
      "cycles": "0",
      "earlySetup": "no",
      "holdAfter": "no",
      "kind": "product",
      "memory": "20G",
      "placement": {
        "other": "boolean-predicates-and-word-lemmas",
        "position": "after"
      },
      "workspace": "foundation-domain-streams"
    },
    "launchArgs": {},
    "origins": {
      "aimsToUnblock": "built-in",
      "client": "front matter",
      "continue": "built-in",
      "cycles": "built-in",
      "earlySetup": "built-in",
      "effort": "front matter",
      "first": "built-in",
      "generate": "front matter",
      "generateClient": "built-in",
      "generateCompactAt": "built-in",
      "generateEffort": "built-in",
      "generateKind": "built-in",
      "generateSession": "built-in",
      "generatedBrief": "built-in",
      "handover": "kind product",
      "handoverCompactAt": "review override",
      "holdAfter": "amended",
      "kind": "front matter",
      "memory": "built-in",
      "model": "front matter",
      "prompt": "kind product",
      "proofMode": "front matter",
      "review": "front matter",
      "reviewClient": "front matter",
      "reviewCompactAt": "kind product",
      "reviewContinue": "built-in",
      "reviewCycles": "front matter",
      "reviewEffort": "front matter",
      "reviewFirst": "built-in",
      "reviewHandover": "kind product",
      "reviewSession": "kind product",
      "session": "front matter",
      "setup": "front matter",
      "setupClient": "built-in",
      "setupContinue": "built-in",
      "setupEffort": "kind product",
      "setupFirst": "built-in",
      "workspace": "built-in"
    },
    "phases": {
      "domain": {
        "client": "agy",
        "effort": "high",
        "enabled": true,
        "handover": "compact",
        "handoverCompactAt": "1k",
        "model": "gemini-4-carbon",
        "prompt": "aspirational-product",
        "proofMode": "single-parent",
        "session": "previous"
      },
      "generate": {
        "client": "codex",
        "compactAt": "600k",
        "effort": "ultra",
        "enabled": false,
        "generatedBrief": "next",
        "kind": "pull-requests",
        "model": "none",
        "session": "previous"
      },
      "review": {
        "client": "codex",
        "compactAt": "450k",
        "cycles": "2",
        "effort": "max",
        "enabled": true,
        "handover": "compact",
        "model": "gpt-6.3-astra",
        "raw": {
          "client": "codex",
          "effort": "max",
          "model": "gpt-6.3-astra"
        },
        "session": "previous"
      },
      "setup": {
        "client": "claude",
        "effort": "high",
        "enabled": false,
        "model": "none"
      }
    },
    "requestedEnvelope": {
      "cycles": 0,
      "memory": "20G",
      "reviewCycles": 2
    }
  },
  "wholeBrief": {},
  "withheld": []
}
```
</details>
<!-- durable-brief:definition:end -->

<!-- durable-brief:delivery:start -->
## Durable Brief Record

- **Brief ID:** `finite-words-and-schedule-checks` · **Revision:** `2` · **Record kind:** `runnable`
- **Definition SHA-256:** `b3e1f9eab81c8c120b78cfc7b757c2daf19ef94ac5373a35d2c8474fb11378c1` · **Predecessor:** `9f704d4407978ffa8c615bfd89630e1f7fba833f33defd9a414cece7a457f3a3`

### Runs and Results

**Status:** `completed` · **Publication:** `pending-publication` · **Result revision:** `a71e286b0ec25691c7d62f382bb2034268b7474f`

Domain run finite-words-and-schedule-checks landed at a71e286b0ec25691c7d62f382bb2034268b7474f.

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| domain | 1 | original | established | agy / gemini-4-carbon (high) | `9a057f35-c19` | $41.29 | `a71e286b0ec2` |
| review | 1 | original | established | codex / gpt-6.3-astra (max) | `c88146a7-11c` | $46.40 | `a71e286b0ec2` |
| final | 1 | original | established | agy / gemini-4-carbon (high) | `9a057f35-c19` | $3.70 | `a71e286b0ec2` |

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | inactive | disabled | admission | `—` | — |
| domain | completed | previous | phase-start | `9a057f35-c194-4906-bc67-6470f826665b` | — |
| review | completed | previous | phase-start | `c88146a7-11cb-481d-bd5b-2c9ac27d2cd5` | — |
| final | completed | fixed | phase-start | `9a057f35-c194-4906-bc67-6470f826665b` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-21T04:40:02Z | — → 1 | created | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | definition, body | Items 3-4 of registered-schedule-checks split into their own brief to run after boolean-predicates-and-word-lemmas; same settings as that br… |
| 2026-12-21T07:48:49Z | 1 → 2 | settings-change | Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f | identity.lineage.kind, settings.execution.holdAfter, settings.origins.holdAfter | Operator removed all holds; the queue continues after this brief |
| 2026-12-21T11:07:03Z | 2 → 2 | review-notes | finite-words-and-schedule-checks-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from finite-words-and-schedule-checks-review |
| 2026-12-21T11:28:26Z | 2 → 2 | review-notes | finite-words-and-schedule-checks-review | annotations.reviewNotes | Recorded pre-landing review & fixer notes from finite-words-and-schedule-checks-review |
| 2026-12-21T11:57:01Z | 2 → 2 | result-recorded | brief_queue.py | result-recorded | Landed finite-words-and-schedule-checks at a71e286b0ec25691c7d62f382bb2034268b7474f |

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [
    {
      "at": "2026-12-21T11:07:03Z",
      "causalOrder": [
        "2026-12-21T11:07:03Z",
        "review-notes-finite-words-and-schedule-checks-review-114880db048a"
      ],
      "eventId": "review-notes-finite-words-and-schedule-checks-review-114880db048a",
      "kind": "review-notes",
      "reviewRun": "finite-words-and-schedule-checks-review",
      "sha256": "114880db048a012ac06261570b31375ab86e2e65701b3b45ac1f67238e6809ec",
      "text": "## Review & Fixer Notes\n\nReviewed `3833d92373a6..8d6e964f6429` against prepared revision 2. The [results page](../../llm-dlc/loops/finite-words-and-schedule-checks-results.md) reports measurements from the original jobs. The review checked the saved evidence without submitting jobs or rerunning proofs.\n\n### Fixes applied\n\n- `swmzmpqwomtt` / `3b0baae633c5` fixed an incorrect unsatisfiable answer when a direct SAT caller used variable 1 as a free input. Reconstruction now folds the encoder’s constant only when asserted and counts variables used only in assumptions. All 28 targeted Rust tests passed.\n- `znwwyznnnkpy` / `92db0cac6539` fixed verdicts for observations containing ` | `, checked enabled actors across sibling choices, and tightened refusal, replay and witness checks. All 34 selected non-proof tests passed. The ten historical summaries and separate T1.17 check matched. Six damaged copies were rejected, including three with identical first failures to the baseline.\n- `zqvootpstntw` / `59636ce1dca5` restored original collector paths for retained assessments and the legacy Pool row format. All 70 targeted Python tests passed. Reopened four retained JUnit and ten legacy Pool/JUnit sides against their saved reviews.\n- `opzmuvytyqtp` / `e3107392350e` bound published schedule results to the stage, source revision, runtime, JDK, run and transition limits, file digests and independently checked verdict. Fixed a test that assumed a particular thread start order. All 111 targeted Python tests passed.\n- `kpzkxwpspyrm` / `c11fd3baf8c6` rejected missing and unexpected producers before search, rechecked them at publication, checked the compiled scenario and actual setup member inventories, and enforced the registered step timeout at admission. All 132 targeted tests passed, with one proof-tier JVM sweep skipped. Both original job specifications passed offline input checks and rejected the estimate substituted for the timeout.\n- `ylqqkpuuvmnl` / `152e9a3c08ba` bound the ThreeTen driver to the measured Bitwuzla file, checked strategy and original JVM replay, and tightened same-day validation. Checked 26 saved measurements, six execution pins and three library layouts. All 64 altered copies were rejected.\n- `wymnzyquzrkz` / `a10973437577` corrected timing rows, limits, archive coverage and the documented ThreeTen command. Verified 94 links, six frozen source digests, all measurement and benchmark rows and 116 changed tests.\n\nCost inventory lint passed. Collector `1029a0338ac4` supplied 49 Pool and JUnit outputs. All 58 finite observations and ten schedule sides matched on requalification. Both staged Markdown reviews reproduced byte for byte.\n\n### Notes / follow-ups\n\n- The executed `verification/experiments/finite-words-and-schedule-checks/prelanding_{pool,junit}.manifest.json` jobs kept the generated commands but omitted `projectWork`. The original Pool `60feeefd` and JUnit `0c690d55` jobs remain queued on their prepared revision. Full live runner admission is still unobserved. JUnit’s four-CPU run reported throttling. Leave admission, handover and landing to the watcher.\n- In `jobs/project_inputs.py`, the public comparison and Java observation launcher enter the work key only for explicit claim deployments. The measurement key in `llm-dlc/tools/project_reuse.py` covers them independently. Consider versioning the input inventory to pin all measurement helpers without invalidating queued jobs.\n- `examples/tools/targets/schedule_explorer.py` checks ordinary archive class names. A follow-up should verify effective providers for manifest class paths and version-only entries in multi-release JARs. `llm-dlc/tools/project_schedule_cover.py` still needs a separate policy for partially written outputs, such as a receipt without its compressed records. A failure while decoding such files can interrupt sibling qualification.\n- The ThreeTen conclusions retain the observed Chronology premise. The schedule results remain bounded by the registered actors, initial state, waits and sequential consistency. T1.16 parent, both T6.15 sides and the separate T1.17 empty-pool question remain open."
    },
    {
      "at": "2026-12-21T11:28:26Z",
      "causalOrder": [
        "2026-12-21T11:28:26Z",
        "review-notes-finite-words-and-schedule-checks-review-2b24181d10a8"
      ],
      "eventId": "review-notes-finite-words-and-schedule-checks-review-2b24181d10a8",
      "kind": "review-notes",
      "reviewRun": "finite-words-and-schedule-checks-review",
      "sha256": "2b24181d10a871a5da80f4673c21462b02b37974ce991b8506df0b559afb5b16",
      "text": "## Review & Fixer Notes\n\nReviewed `3833d92373a6..8d6e964f6429` against the frozen revision 2. The first review annotation is in `873d226bc531`. The [results page](../../llm-dlc/loops/finite-words-and-schedule-checks-results.md) reports the original jobs. Both review passes used the saved records. No new proof or deployment jobs were submitted.\n\n### Fixes applied\n\n- `swmzmpqwomtt` / `3b0baae633c5` preserved free DIMACS variable 1 and assumption-only inputs in reconstructed CaDiCaL queries. All 28 focused Rust tests passed.\n- `znwwyznnnkpy` / `92db0cac6539` kept whole observations including ` | `, checked actors across sibling choices and tightened witness and replay checks. All 34 selected tests passed. The archived summaries and T1.17 secondary check matched, and the six damaged copies were rejected.\n- `zqvootpstntw` / `59636ce1dca5` restored retained collector paths and legacy schedule rows. All 70 selected tests passed. Four retained JUnit sides and ten historical Pool and JUnit sides matched the original reviews.\n- `opzmuvytyqtp` / `e3107392350e` verified stages, source commits, deployments, digests, execution limits and verdicts at readback. Removed test dependence on worker thread start order. All 111 selected tests passed.\n- `kpzkxwpspyrm` / `c11fd3baf8c6` checked producers before search and at publication, used the setup member inventory, and enforced the registered step timeout. All 132 selected tests passed, with one proof-tier sweep skipped. The original job specifications passed offline admission and rejected a changed timeout.\n- `ylqqkpuuvmnl` / `152e9a3c08ba` checked the measured Bitwuzla library, strategy identity, JVM replay and same-day evidence in the ThreeTen driver. Validated 26 measurements, six pins and three library layouts. All 64 altered copies were rejected.\n- `wymnzyquzrkz` / `a10973437577` corrected timings, controls, archive coverage and the ThreeTen command. Checked 94 links, six frozen source hashes, measurement rows and benchmark rows. All 116 selected tests passed.\n- `rnnyqrqpyxkn` / `0e38f62dd0cc` fixed a false refutation when a replay disabled its own chosen actor. Both paths now compare enabled and waiting actors. The checker validates actor IDs and instruction records and matches any controller refusal to the final explored run. All 50 focused schedule, architecture and writer tests passed. The proof-tier JVM sweep was skipped. The broader changed-test selection had two baseline failures described below.\n- `opqzmuknzssn` / `8aff0c76d0f6` extended independent classpath checks to both nested launcher classes. All 77 tests across the schedule, PR, plan and observation reuse suites passed. An unrelated helper remained acceptable.\n\nCost inventory lint passed. The final check reopened all 49 outputs for Pool and JUnit at collector revision `1029a0338ac4`. All 58 finite observations and ten schedule sides matched the staged JSON. Both Markdown reviews reproduced byte for byte. The ten historical summaries, secondary T1.17 check and six damaged controls kept their outcomes. Among 63 archived searches below 50,000 transitions the only rejected record was Pulsar T2.13 fix, with the same first failure.\n\n### Notes / follow-ups\n\n- `python3 lib/tools/test_costs.py run --changed` passed 208 of 210 targets (receipt `7e3495f332c0441e97b8c196b0c7f6ff`). Both errors persisted on retry and reproduced on an isolated export of `3833d92373a6`. `llm-dlc/tools/test_loop_inventory.py:65` expects a `contractSha256` missing from the runner inventory. Review clock recognition in `llm-dlc/tools/loop_review/capacity_versions.py`. `llm-dlc/tools/test_writer_upcoming.py:142` reaches `llm-dlc/tools/upcoming_work.py:402`, which reads the missing `queue_keeping.COLLECTION_WINDOW`. Reconcile the forecast with the collection policy in `llm-dlc/tools/queue_keeping.py`. These files are outside the review range.\n- The original Pool `60feeefd` and JUnit `0c690d55` jobs with `projectWork` are still queued. The executed `verification/experiments/finite-words-and-schedule-checks/prelanding_{pool,junit}.manifest.json` jobs kept the commands but omitted that field. Live admission of the new inventory remains unobserved. JUnit's four-CPU job reported throttling. Leave admission and landing to the watcher.\n- In a synthetic role check, withholding all finite questions while admitting an independent schedule produced an empty comparison in `llm-dlc/tools/project_worker.py`. `examples/tools/targets/public_comparison.py` refused it before the search. Decide how to retain deployment and provider checks in that case without claiming any finite readback. Neither demonstration had this shape.\n- In `jobs/project_inputs.py`, public comparison code and the observation launcher enter the work key only for explicit claim deployments. The measurement key in `llm-dlc/tools/project_reuse.py` already covers them. Consider versioning the input inventory to keep the queued jobs valid if this binding changes.\n- Check manifest class paths and version-only providers in multi-release JARs in `examples/tools/targets/schedule_explorer.py`. In `llm-dlc/tools/project_schedule_cover.py`, decide how to preserve valid siblings if a receipt exists but its compressed records are absent or unreadable.\n- ThreeTen retains the observed Chronology premise. Schedule conclusions assume the registered actors, initial state, waits and sequential consistency. T1.16 parent, both T6.15 sides and the separate T1.17 empty-pool question remain open at their limits."
    }
  ],
  "appliedEvents": {
    "ev-c508577def78d7b5": {
      "at": "2026-12-21T07:48:49Z",
      "kind": "settings-change"
    },
    "ev-c58029c57f975b0e": {
      "at": "2026-12-21T04:40:02Z",
      "kind": "created"
    },
    "land-bind-c7e58f899b8254": {
      "at": "2026-12-21T11:57:01Z",
      "causalOrder": [
        "2026-12-21T11:57:01Z",
        "1-land",
        "c7e58f899b8254"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-e513792cb75ed2": {
      "at": "2026-12-21T11:57:01Z",
      "causalOrder": [
        "2026-12-21T11:57:01Z",
        "1-land",
        "e513792cb75ed2"
      ],
      "kind": "runtime-binding"
    },
    "land-bind-efd8a0bf60e46c": {
      "at": "2026-12-21T11:57:01Z",
      "causalOrder": [
        "2026-12-21T11:57:01Z",
        "1-land",
        "efd8a0bf60e46c"
      ],
      "kind": "runtime-binding"
    },
    "land-res-c7e58f899b8254": {
      "at": "2026-12-21T11:57:01Z",
      "causalOrder": [
        "2026-12-21T11:57:01Z",
        "land-res-c7e58f899b8254"
      ],
      "kind": "result-recorded"
    },
    "land-run-c7e58f899b8254": {
      "at": "2026-12-21T11:57:01Z",
      "causalOrder": [
        "2026-12-21T11:57:01Z",
        "1-land",
        "c7e58f899b8254"
      ],
      "kind": "run-recorded"
    },
    "land-run-e513792cb75ed2": {
      "at": "2026-12-21T11:57:01Z",
      "causalOrder": [
        "2026-12-21T11:57:01Z",
        "1-land",
        "e513792cb75ed2"
      ],
      "kind": "run-recorded"
    },
    "land-run-efd8a0bf60e46c": {
      "at": "2026-12-21T11:57:01Z",
      "causalOrder": [
        "2026-12-21T11:57:01Z",
        "1-land",
        "efd8a0bf60e46c"
      ],
      "kind": "run-recorded"
    },
    "launch-bind-201e0b70915d63": {
      "at": "2026-12-21T11:33:02Z",
      "causalOrder": [
        "2026-12-21T11:33:02Z",
        "0-launch",
        "201e0b70915d63"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-52b9344facdb20": {
      "at": "2026-12-21T10:40:57Z",
      "causalOrder": [
        "2026-12-21T10:40:57Z",
        "0-launch",
        "52b9344facdb20"
      ],
      "kind": "runtime-binding"
    },
    "launch-bind-aa419db2dcd672": {
      "at": "2026-12-21T07:50:07Z",
      "causalOrder": [
        "2026-12-21T07:50:07Z",
        "0-launch",
        "aa419db2dcd672"
      ],
      "kind": "runtime-binding"
    },
    "launch-run-201e0b70915d63": {
      "at": "2026-12-21T11:33:02Z",
      "causalOrder": [
        "2026-12-21T11:33:02Z",
        "0-launch",
        "201e0b70915d63"
      ],
      "kind": "run-recorded"
    },
    "launch-run-52b9344facdb20": {
      "at": "2026-12-21T10:40:57Z",
      "causalOrder": [
        "2026-12-21T10:40:57Z",
        "0-launch",
        "52b9344facdb20"
      ],
      "kind": "run-recorded"
    },
    "launch-run-aa419db2dcd672": {
      "at": "2026-12-21T07:50:07Z",
      "causalOrder": [
        "2026-12-21T07:50:07Z",
        "0-launch",
        "aa419db2dcd672"
      ],
      "kind": "run-recorded"
    },
    "review-notes-finite-words-and-schedule-checks-review-114880db048a": {
      "at": "2026-12-21T11:07:03Z",
      "causalOrder": [
        "2026-12-21T11:07:03Z",
        "review-notes-finite-words-and-schedule-checks-review-114880db048a"
      ],
      "kind": "annotation"
    },
    "review-notes-finite-words-and-schedule-checks-review-2b24181d10a8": {
      "at": "2026-12-21T11:28:26Z",
      "causalOrder": [
        "2026-12-21T11:28:26Z",
        "review-notes-finite-words-and-schedule-checks-review-2b24181d10a8"
      ],
      "kind": "annotation"
    }
  },
  "briefId": "finite-words-and-schedule-checks",
  "changelog": [
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-21T04:40:02Z",
      "changes": [],
      "eventId": "ev-c58029c57f975b0e",
      "eventRef": null,
      "kind": "created",
      "newDefinitionSha256": "9f704d4407978ffa8c615bfd89630e1f7fba833f33defd9a414cece7a457f3a3",
      "newRevision": 1,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "Items 3-4 of registered-schedule-checks split into their own brief to run after boolean-predicates-and-word-lemmas; same settings as that brief (agy Carbon high, Codex Astra 6.3 max review x2); the same agy session is compacted before the first text (handoverCompactAt 1k); the queue holds after it."
    },
    {
      "actor": "Claude Code session 6c5c7798-21e3-46a5-b989-5313736bdc7f",
      "affected": [
        "identity.lineage.kind",
        "settings.execution.holdAfter",
        "settings.origins.holdAfter"
      ],
      "at": "2026-12-21T07:48:49Z",
      "changes": [
        {
          "after": "amendment",
          "before": "commissioned",
          "field": "identity.lineage.kind"
        },
        {
          "after": "no",
          "before": "yes",
          "field": "settings.execution.holdAfter"
        },
        {
          "after": "amended",
          "before": "front matter",
          "field": "settings.origins.holdAfter"
        }
      ],
      "eventId": "ev-c508577def78d7b5",
      "eventRef": null,
      "kind": "settings-change",
      "newDefinitionSha256": "b3e1f9eab81c8c120b78cfc7b757c2daf19ef94ac5373a35d2c8474fb11378c1",
      "newRevision": 2,
      "priorDefinitionSha256": "9f704d4407978ffa8c615bfd89630e1f7fba833f33defd9a414cece7a457f3a3",
      "priorRevision": 1,
      "reason": "Operator removed all holds; the queue continues after this brief"
    },
    {
      "actor": "finite-words-and-schedule-checks-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-21T11:07:03Z",
      "causalOrder": [
        "2026-12-21T11:07:03Z",
        "review-notes-finite-words-and-schedule-checks-review-114880db048a"
      ],
      "changes": [],
      "eventId": "review-notes-finite-words-and-schedule-checks-review-114880db048a",
      "eventRef": "finite-words-and-schedule-checks-review",
      "kind": "review-notes",
      "newDefinitionSha256": "b3e1f9eab81c8c120b78cfc7b757c2daf19ef94ac5373a35d2c8474fb11378c1",
      "newRevision": 2,
      "priorDefinitionSha256": "b3e1f9eab81c8c120b78cfc7b757c2daf19ef94ac5373a35d2c8474fb11378c1",
      "priorRevision": 2,
      "reason": "Recorded pre-landing review & fixer notes from finite-words-and-schedule-checks-review"
    },
    {
      "actor": "finite-words-and-schedule-checks-review",
      "affected": [
        "annotations.reviewNotes"
      ],
      "at": "2026-12-21T11:28:26Z",
      "causalOrder": [
        "2026-12-21T11:28:26Z",
        "review-notes-finite-words-and-schedule-checks-review-2b24181d10a8"
      ],
      "changes": [],
      "eventId": "review-notes-finite-words-and-schedule-checks-review-2b24181d10a8",
      "eventRef": "finite-words-and-schedule-checks-review",
      "kind": "review-notes",
      "newDefinitionSha256": "b3e1f9eab81c8c120b78cfc7b757c2daf19ef94ac5373a35d2c8474fb11378c1",
      "newRevision": 2,
      "priorDefinitionSha256": "b3e1f9eab81c8c120b78cfc7b757c2daf19ef94ac5373a35d2c8474fb11378c1",
      "priorRevision": 2,
      "reason": "Recorded pre-landing review & fixer notes from finite-words-and-schedule-checks-review"
    },
    {
      "actor": "brief_queue.py",
      "affected": [
        "result-recorded"
      ],
      "at": "2026-12-21T11:57:01Z",
      "causalOrder": [
        "2026-12-21T11:57:01Z",
        "land-res-c7e58f899b8254"
      ],
      "changes": [],
      "eventId": "land-res-c7e58f899b8254",
      "eventRef": "land-res-c7e58f899b8254",
      "kind": "result-recorded",
      "newDefinitionSha256": "b3e1f9eab81c8c120b78cfc7b757c2daf19ef94ac5373a35d2c8474fb11378c1",
      "newRevision": 2,
      "priorDefinitionSha256": "b3e1f9eab81c8c120b78cfc7b757c2daf19ef94ac5373a35d2c8474fb11378c1",
      "priorRevision": 2,
      "reason": "Landed finite-words-and-schedule-checks at a71e286b0ec25691c7d62f382bb2034268b7474f"
    }
  ],
  "definitionSha256": "b3e1f9eab81c8c120b78cfc7b757c2daf19ef94ac5373a35d2c8474fb11378c1",
  "results": {
    "_fieldCausalOrder": {
      "consumedDefinitionSha256": [
        "2026-12-21T11:57:01Z",
        "land-res-c7e58f899b8254"
      ],
      "consumedRevision": [
        "2026-12-21T11:57:01Z",
        "land-res-c7e58f899b8254"
      ],
      "publicationState": [
        "2026-12-21T11:57:01Z",
        "land-res-c7e58f899b8254"
      ],
      "resultRevision": [
        "2026-12-21T11:57:01Z",
        "land-res-c7e58f899b8254"
      ],
      "status": [
        "2026-12-21T11:57:01Z",
        "land-res-c7e58f899b8254"
      ],
      "summary": [
        "2026-12-21T11:57:01Z",
        "land-res-c7e58f899b8254"
      ]
    },
    "bootstrapRecovered": false,
    "caveats": [],
    "consumedDefinitionSha256": "b3e1f9eab81c8c120b78cfc7b757c2daf19ef94ac5373a35d2c8474fb11378c1",
    "consumedRevision": 2,
    "evidenceLinks": [],
    "items": [],
    "publicationState": "pending-publication",
    "resultRevision": "a71e286b0ec25691c7d62f382bb2034268b7474f",
    "scope": null,
    "status": "completed",
    "summary": "Domain run finite-words-and-schedule-checks landed at a71e286b0ec25691c7d62f382bb2034268b7474f."
  },
  "runs": [
    {
      "at": "2026-12-21T11:57:01Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "szvkvszxnzzuuzoltnrtvlktylzqxypp",
      "briefRevision": 2,
      "causalOrder": [
        "2026-12-21T11:57:01Z",
        "1-land",
        "c7e58f899b8254"
      ],
      "client": "agy",
      "definitionSha256": "b3e1f9eab81c8c120b78cfc7b757c2daf19ef94ac5373a35d2c8474fb11378c1",
      "effort": "high",
      "endedAt": "2026-12-21T10:40:18Z",
      "eventId": "land-run-c7e58f899b8254",
      "landedRevision": "a71e286b0ec25691c7d62f382bb2034268b7474f",
      "model": "gemini-4-carbon",
      "phase": "domain",
      "runId": "finite-words-and-schedule-checks",
      "session": "9a057f35-c194-4906-bc67-6470f826665b",
      "startedAt": "2026-12-21T07:50:07Z",
      "status": "established",
      "usage": {
        "source": "single-finite-words-and-schedule-checks/turns.jsonl",
        "unknownTurns": 0,
        "usd": 41.2888
      },
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-21T11:57:01Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "ynsszztpktuxtprmrnnrtonluvywvzrq",
      "briefRevision": 2,
      "causalOrder": [
        "2026-12-21T11:57:01Z",
        "1-land",
        "efd8a0bf60e46c"
      ],
      "client": "codex",
      "definitionSha256": "b3e1f9eab81c8c120b78cfc7b757c2daf19ef94ac5373a35d2c8474fb11378c1",
      "effort": "max",
      "endedAt": "2026-12-21T11:32:30Z",
      "eventId": "land-run-efd8a0bf60e46c",
      "landedRevision": "a71e286b0ec25691c7d62f382bb2034268b7474f",
      "model": "gpt-6.3-astra",
      "phase": "review",
      "runId": "finite-words-and-schedule-checks-review",
      "session": "c88146a7-11cb-481d-bd5b-2c9ac27d2cd5",
      "startedAt": "2026-12-21T10:40:57Z",
      "status": "established",
      "usage": {
        "source": "single-finite-words-and-schedule-checks-review/turns.jsonl",
        "unknownTurns": 0,
        "usd": 46.4019
      },
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-21T11:57:01Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "vsspupvslslnsqtnmrwlzkxmvxtprqlx",
      "briefRevision": 2,
      "causalOrder": [
        "2026-12-21T11:57:01Z",
        "1-land",
        "e513792cb75ed2"
      ],
      "client": "agy",
      "definitionSha256": "b3e1f9eab81c8c120b78cfc7b757c2daf19ef94ac5373a35d2c8474fb11378c1",
      "effort": "high",
      "endedAt": "2026-12-21T11:56:01Z",
      "eventId": "land-run-e513792cb75ed2",
      "landedRevision": "a71e286b0ec25691c7d62f382bb2034268b7474f",
      "model": "gemini-4-carbon",
      "phase": "final",
      "runId": "finite-words-and-schedule-checks-final",
      "session": "9a057f35-c194-4906-bc67-6470f826665b",
      "startedAt": "2026-12-21T11:33:02Z",
      "status": "established",
      "usage": {
        "source": "single-finite-words-and-schedule-checks-final/turns.jsonl",
        "unknownTurns": 0,
        "usd": 3.7003
      },
      "workspace": "foundation-domain-streams"
    }
  ],
  "runtimeBindings": [
    {
      "bindingPoint": "admission",
      "phase": "generate",
      "selectionRule": "disabled",
      "state": "inactive"
    },
    {
      "bindingPoint": "admission",
      "phase": "setup",
      "selectionRule": "disabled",
      "state": "inactive"
    },
    {
      "at": "2026-12-21T11:57:01Z",
      "attempt": 1,
      "baseRevision": "szvkvszxnzzuuzoltnrtvlktylzqxypp",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-21T11:57:01Z",
        "1-land",
        "c7e58f899b8254"
      ],
      "client": "agy",
      "definitionSha256": "b3e1f9eab81c8c120b78cfc7b757c2daf19ef94ac5373a35d2c8474fb11378c1",
      "effort": "high",
      "eventId": "land-bind-c7e58f899b8254",
      "handover": {
        "basis": "the usage of its last model call",
        "compactedSince": false,
        "contextTokens": 373228,
        "did": "compact-first",
        "session": "9a057f35-c194-4906-bc67-6470f826665b",
        "setting": "compact",
        "threshold": 1000,
        "why": "373,228 tokens of context, at or over the 1,000 of handoverCompactAt: the run's first cycle begins with a compaction, before its first text (handover=compact)"
      },
      "hostAdmission": {
        "admitted": {
          "cycles": null,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "0",
          "memory": "20G"
        }
      },
      "landedRevision": "a71e286b0ec25691c7d62f382bb2034268b7474f",
      "model": "gemini-4-carbon",
      "phase": "domain",
      "requestedSession": "previous",
      "resolvedSession": {
        "availableOnHost": true,
        "bindingFile": "llm-dlc/loop-summaries/agent-sessions/9a057f35-c194-4906-bc67-6470f826665b.json",
        "client": "agy",
        "parent": {
          "client": "claude",
          "session": "6c5c7798-21e3-46a5-b989-5313736bdc7f"
        },
        "session": "9a057f35-c194-4906-bc67-6470f826665b",
        "threadOrConversationId": "46286424-a39d-4ccd-b96d-0dcce912cec6"
      },
      "revision": 2,
      "run": "finite-words-and-schedule-checks",
      "selectionRule": "previous",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-21T11:57:01Z",
      "attempt": 1,
      "baseRevision": "ynsszztpktuxtprmrnnrtonluvywvzrq",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-21T11:57:01Z",
        "1-land",
        "efd8a0bf60e46c"
      ],
      "client": "codex",
      "definitionSha256": "b3e1f9eab81c8c120b78cfc7b757c2daf19ef94ac5373a35d2c8474fb11378c1",
      "effort": "max",
      "eventId": "land-bind-efd8a0bf60e46c",
      "handover": {
        "basis": "the usage of its last model call",
        "compactedSince": false,
        "contextTokens": 45092,
        "did": "nothing",
        "session": "c88146a7-11cb-481d-bd5b-2c9ac27d2cd5",
        "setting": "compact",
        "threshold": 450000,
        "why": "45,092 tokens of context, under the 450,000 of handoverCompactAt"
      },
      "hostAdmission": {
        "admitted": {
          "cycles": 2,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "2",
          "memory": "20G"
        }
      },
      "landedRevision": "a71e286b0ec25691c7d62f382bb2034268b7474f",
      "model": "gpt-6.3-astra",
      "phase": "review",
      "requestedSession": "previous",
      "resolvedSession": {
        "availableOnHost": true,
        "bindingFile": "llm-dlc/loop-summaries/agent-sessions/c88146a7-11cb-481d-bd5b-2c9ac27d2cd5.json",
        "client": "codex",
        "parent": {
          "client": "claude",
          "session": "6c5c7798-21e3-46a5-b989-5313736bdc7f"
        },
        "session": "c88146a7-11cb-481d-bd5b-2c9ac27d2cd5",
        "threadOrConversationId": "01a26d76-d8fc-7552-9a77-685c63367850"
      },
      "revision": 2,
      "run": "finite-words-and-schedule-checks-review",
      "selectionRule": "previous",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    },
    {
      "at": "2026-12-21T11:57:01Z",
      "attempt": 1,
      "baseRevision": "vsspupvslslnsqtnmrwlzkxmvxtprqlx",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-21T11:57:01Z",
        "1-land",
        "e513792cb75ed2"
      ],
      "client": "agy",
      "definitionSha256": "b3e1f9eab81c8c120b78cfc7b757c2daf19ef94ac5373a35d2c8474fb11378c1",
      "effort": "high",
      "eventId": "land-bind-e513792cb75ed2",
      "hostAdmission": {
        "admitted": {
          "cycles": 1,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": "1",
          "memory": "20G"
        }
      },
      "landedRevision": "a71e286b0ec25691c7d62f382bb2034268b7474f",
      "model": "gemini-4-carbon",
      "phase": "final",
      "resolvedSession": {
        "availableOnHost": true,
        "bindingFile": "llm-dlc/loop-summaries/agent-sessions/9a057f35-c194-4906-bc67-6470f826665b.json",
        "client": "agy",
        "parent": {
          "client": "claude",
          "session": "6c5c7798-21e3-46a5-b989-5313736bdc7f"
        },
        "session": "9a057f35-c194-4906-bc67-6470f826665b",
        "threadOrConversationId": "46286424-a39d-4ccd-b96d-0dcce912cec6"
      },
      "revision": 2,
      "run": "finite-words-and-schedule-checks-final",
      "selectionRule": "fixed",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
