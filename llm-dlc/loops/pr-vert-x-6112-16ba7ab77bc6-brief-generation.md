# Vert.x #6112 — brief generation record

**eclipse-vertx/vert.x#6112 — written.** The sole submitted PR has one [case section][brief] and an [assessment-local plan][plan] with 25 claims. The next phase can use the setup request recorded in the case.

## Checks at authoring time

- Gave the same one-element JSON array of `url`, `before` and `after` from [comparison.json][pair] to `brief_queue.py classify` and `earlier_work.py`. The [complete classification][index] matched the frozen two-file decision, digest `72fc9812e5fa541ce8f5c7bb80cf9f85e253a12c71dcf770806ced714c98660c`. The [lookup][lookup] found the same-pair project, its reviewed caller and both prepared tasks. It proposed zero shared fixtures. Both lookup evidence paths and its exact results-page sentence occur in the brief.
- Read the GitHub API records on 2026-12-08. [PR #6112][pr] was merged May 13 as one commit changing two files. [Issue #6111][issue] explains the missing predecessor. Its closing comment points to [PR #6114][backport], the 4.x backport. The saved API responses in `$TMPDIR` for this session are `vertx-6112-pr.json` (SHA-256 `f28a9acfe92f258acc04d19b9e074ee3638be7c1949309bd6b75ba6205103139`), `vertx-6111-issue.json` (`156d98d0cadde72b4c6be91c72c95679e0033b3c078b3ffb60f6f922e614d839`), `vertx-6111-comments.json` (`28c6a83a15feee42fe82490e6277e5aa8c1bddd5f288d300354e2782c821490a`) and `vertx-6114-pr.json` (`407a09ba00dfa2fa9f25de8f2e5fcb15c2f29887aa25ca51e6b1d808c5e7a4ff`).
- Read the two revisions from the existing mirror. The first parent of `064ee057242bae94eb9268b26045055a7ad179de` is `bbcaea29509111af4e830d6f0635a40f24582312`. Compared both paths and all four Git blobs with the submitted head against its own parent. They match. The complete landed diff is `~/.cache/in-the-loop/agent-tmp/d872e38e-4fe3-49d1-9ec2-f8cba6859286/vertx-6112.diff`, SHA-256 `a19b71d16ea458fd616dbe72c9075f5fde48675556f6207412481db0b90fdecd`.
- Read both pool implementations, their API comments, the codec entry, module POM and three unchanged test classes. A one-stripe pool forces both calls to the same cell. The prior link is stored after successful publication on the parent and before each CAS on the landing. In the existing many-thread tests a latch completes the acquisition phase before the releases. In both bindings a three-stripe request selects among four stacks and scans three for occupancy. Checked the Java 21 atomic-array contract and Java Language Specification §17.4.5 for the separate memory-model question.
- Read the five hints in the comparison, the prior plan, setup receipts, runtime manifest, caller, [first attempt][first] and [review][review]. The earlier review matched 20 histories on both pins and its original schedule checker explored zero states. The repair’s ordinary-only development probe identified three parent terminals and two fix terminals. The new plan preserves the 40 exact finite predictions. T5.24 and T5.25 give unrestricted empty starts distinct IDs because their permitted outcomes include an acquire that finishes with a fresh recycler. T5.5 and T5.16 force the release to publish first.
- The handoff check resolved every local reference and verified the source and test paths in the pinned trees. All 25 brief rows match the plan by ID and role. The generation gate recovered their subjects, controls and falsifiers. The predecessor’s handoff satisfies the plan’s three environment roles. `case_material.py check` found no flagged material. The changed-test selector chose no executable tests. Authoring consisted of source and record reads and plan validation.

## Four-rule counts

| Rule | Count |
|---|---|
| Variation rows | **3, all 3 reversals**. T5.2 and T5.13 reverse actor completion from the same publication stop. T5.19 reverses the link read relative to the publisher finishing, with the head already read. |
| Orders left open | **1 scheduling order across 4 rows** (T5.7, T5.8, T5.24, T5.25). The concurrent-call contract admits overlap. Each possible return and chain is an ordered pair, and every directed return, drain and stripe vector has a fixed order. |
| More than public calls | **20 of 25 registered observations**. Eleven directed histories establish the schedule inside a method, four schedule covers require the explorer, one memory-model question needs a qualified argument, and four occupancy histories retain a private read of the fourth head. The public statistics and identity drain suffice for the occupancy discrepancy itself. The other five histories use public calls alone. |
| Remaining defect rows | **2**. T5.10 and T5.22 cover undercounted fourth-stripe occupancy in the ordinary and v3 bindings respectively. The prior review observed both on both pins. |

## Open questions

The assessment still needs a checked schedule cover and an explorer-discovered parent witness for each occupied binding, plus its empty-start control. The future scenario sources and digests belong to the pre-job registration. T5.9 remains open under the Java memory model. Maintainer intent for non-power-of-two occupancy remains open. The historical snapshot bytes behind the reconstructed build are unknown. There was no audit request or proposed routing correction.

[brief]: pr-vert-x-6112-16ba7ab77bc6-brief.md
[plan]: ../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/assessments/schedule-cover-1/plan.json
[pair]: ../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/assessments/schedule-cover-1/comparison.json
[index]: pr-vert-x-6112-16ba7ab77bc6-brief.routing.json
[lookup]: pr-vert-x-6112-16ba7ab77bc6-brief.earlier-work.json
[pr]: https://github.com/eclipse-vertx/vert.x/pull/6112
[issue]: https://github.com/eclipse-vertx/vert.x/issues/6111
[backport]: https://github.com/eclipse-vertx/vert.x/pull/6114
[first]: ../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/first-attempt.json
[review]: ../../verification/projects/eclipse-vertx/vert.x/6112/bbcaea29509111af4e830d6f0635a40f24582312-064ee057242bae94eb9268b26045055a7ad179de/review.md
