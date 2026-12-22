> **Retired (2026-12-22, change `zqpnmsmw`):** this page names `brief_queue.py rules`, which is no longer in the repository. See [`llm-dlc/retired.md#generation-phase`](../retired.md#generation-phase) for what replaced it and the last commit that has it.

# Generation record for the Pulsar eviction brief

| Input position | Case | State | Deliverable |
|---|---|---|---|
| 1 of 1 | apache/pulsar#25988 | written | [Brief](pr-pulsar-25988-a5e936821734-brief.md) and [successor plan](../../verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/assessments/writer03-eviction-receipt/plan.json) |

### Authoring checks

- Read the URL list, its comparison, frozen routing and assessment hint. Generated the ordered one-row PINS from the comparison’s `url`, `before` and `after`. Ran `brief_queue.py classify` before selecting claims. Its [first position](pr-pulsar-25988-a5e936821734-brief.routing.json) equals the comparison-local decision, including its canonical digest, one changed main source, both blobs and no missing input. No audit or routing correction was proposed.
- Read the upstream PR explanation. A cached PR page still showed “Open”. A single read of GitHub’s PR API confirmed a June 10, 2026 merge, one commit, one changed file and the exact landing, submitted head and target tip in the comparison. The local source mirror confirms the landed first parent. Full-index diffs from the submitted head and landed commit against their respective parents were byte-identical. The complete landed diff is in `~/.cache/in-the-loop/agent-tmp/f3ee063b-6615-4950-987d-7a4555bf170a/pulsar-25988.diff` (SHA-256 `ce5a4b5a9d6a34b07c05a16afe465eb4385731bca2da4923bcac1b7d72befe1d`). [GitHub PR record](https://api.github.com/repos/apache/pulsar/pulls/25988)
- Read the manager on both pins, landed public interface and implementation, `managed-ledger/build.gradle.kts` and `EntryCacheManagerTest.simple`. Both managers use a strict 98% threshold and complete the future before clearing the marker. A successful public insertion discards the trigger’s optional. The submitted and landed manager blobs match. No upstream regression was added.
- Ran `earlier_work.py` with the same ordered pins. Read the [lookup](pr-pulsar-25988-a5e936821734-brief.earlier-work.json), earlier reviews, original observations and setup material. Both indexed evidence paths appear in the brief and the reuse-report sentence is verbatim. There were zero shared-fixture proposals. The setup receipt reaches `builds` on both sides.
- Compared the revision-1 plan with its historical job source `0f45a83ecb03abb3c8101f4e8ce018606e91845f` and collector receipt. Verified the historic question manifest, runtime manifest, three caller source digests, lock and receipt. The registered runtime has 143 entries per side. The current top-level caller also implements revision 2. Froze the eight revision-1 finite rows and their original controls in the successor, with its two registration JSON files copied byte for byte. The plan identifies the three source files for domain work by commit, path and SHA-256. No caller or verifier ran during authoring.
- Validated the successor using `project_evidence.registered_plan` and `pinned_runtime`. The role check against the existing handoff admitted all eight rows. All 16 prior JVM readbacks match both the revision-1 caller registration and the successor’s side predictions. T2.11 matched the later observation on both sides. These checks establish provenance. The successor’s job ID, attempts, actual values and output digests belong to its future receipt.

### Final check

One submitted PR, one case, both full revisions, immutable diff, exact setup request and both routing links. All case rows identify the caller, ordered history, revision predictions, independent basis and a refuting observation. The local references resolve. `case_material.py check` found no raw material. `brief_queue.py rules` counted one case with a Variation, three Remaining defect rows and zero orders left open. The repository’s changed-file test selector found no applicable Rust or Python tests for these seven files.

| Rule | Count |
|---|---|
| Variation rows | 1, a reversal (T2.2) |
| Orders left open | 0 |
| Observations requiring more than the public API | 7 of 9 rows. Six of eight fresh histories need the package bridge, three of those also need a debugger child JVM. Historical T2.11 needs both. T2.5 and T2.7 use public calls and the in-process executor. |
| Remaining defect rows | 3. T2.7 and T2.8 belong to the one fresh job. T2.11 belongs to the historical revision-2 receipt. |

The question about returning pending work below a raised threshold and the question about an insertion during cleanup remain open for maintainers. The finite histories do not establish behavior over arbitrary eviction epochs. The brief is complete for 1 pull request.
