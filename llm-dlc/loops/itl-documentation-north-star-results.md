> **Retired (2026-12-23, change `plmltwnq`):** this page names `loop_review`, which is no longer in the repository. See [`llm-dlc/retired.md#factory-review`](../retired.md#factory-review) for what replaced it and the last commit that has it.

# Finding the right guidance after a fresh start or compaction

The [shared procedure](../../CLAUDE.md) routes local changes to their owners. The 465,716-byte root manual is gone.
[Design principles](../../docs/architecture.md) explain shared guarantees. Transfer the [temporary handoff](../../docs/planning-triage.md) to the project planning app and remove the page once every item has been transferred or explicitly disposed of.

[Brief, revision 4](../../briefs/accepted/itl-documentation-north-star.md) · Base `7c3a6c0afd9f116b45949e7b30507e299f41e6dd` · Latest implementation `c901e2158c4c10e8b14684390eb3de776d36f556`

The user kept this [direction open](#direction-in-progress) after the third cycle (`5628b4fd`).
The report describes verified changes in the private workspace. The writer still owns admission and integrity checks.

For the latest trials, see [recovering an exact citation](#recovering-an-exact-citation).
For earlier trial details, use the [retained input](../../briefs/README.md#recover-an-earlier-edition)
and the previous report commit.

```sh
python3 llm-dlc/tools/doc_links.py --result "$BRIEF" --at 07d850a215cdac5ebb05fdda4d043748baa888f5
```

## What changed

The base already included planner v2, the promotion corrections, the Gradle table, marker checks and the graph doctest.
We reviewed all 3,188 lines by section and reconciled changes since `6732ce79` with the code.
The [checkout audit](../../briefs/artifacts/itl-documentation-north-star/itl-doc-audit.py) ran by absolute path on both Git IDs in order with `--loop-review --json`.
The shared startup file shrank from 22,181 to 15,014 bytes (32%). The [fresh workspace procedure](../operating-notes.md#a-fresh-jj-workspace) fell from 6,129 to 1,728 bytes. Performance history has its own heading.
These sizes measure available text. Actual reading time and token savings are unknown.

The audit found 41 paths beyond two links from the factory review index. Local guides already covered 32, and seven were renderers.
We added the other two to the [guidance for offline pages and readers](../tools/loop_review/README.md#share-and-verify).
All 24 planning citations resolved at their pinned Git revisions. The adaptive effort study still lacks live pairs.

## Matched exercises

Fresh Sol sessions at medium effort simulated the same tasks on the base and the removal tree (implementation commit `3e290272`). Another pair received only the continuation and a synthetic progress record. No live publication, provider campaign or proof ran.

| Exercise | What the readers did |
|---|---|
| Local flag and shared guarantee | Both kept a display option with CLI help, catalog rendering, tests and guide. Both followed publication authority to enforcement and consumers. The principles now explain the stale-worker failure. |
| Recovery and Gradle | Both chose `unstale.py` and `--only`. The candidate surfaced failed recovery and whole-file checks. Both chose queued readiness with the init script, `--offline` only without a door, and human-only source approvals. The two Gradle modes remained in one 1,057-byte section. |
| Publication | Both stopped on `BLOCKS` despite exit zero and withheld publication without the protected public selection. |
| Plans and proofs | The old handoff led to an extra manual read on the base. The [planning route](../../briefs/README.md#plan-a-product-change) recovered the Rust writer proposal. Both reopened [Commons IO 338](../../loops/java-formal-verification/README.md#follow-a-claim-to-a-verdict), retaining the replayed parent refutation, 36-selector fix scope and controls. Job evidence alone leaves the submitting turn open. |
| Compaction | Both rejected duplicate inputs and set comparisons. Missing revision pins and a later trial mixing Intent and Challenge led to clearer author instructions. A fresh reader then recovered complete and blocked inputs and wrote distinct Intent, Variation, Control and Challenge rows. |

## Follow-up after the first report

The [section reader](../README.md#reviewing-guidance) works in partial checkouts.
Missed incoming links on a Python guide move and a clean merge led to broader coverage and checks against both parents.

On `839e7b64` a reader proposed `parents(@-)`. On `10bb9607` the next chose a parent from `jj log -r '@-'`.
A disposable jj trial preserved the merge and an unrelated edit. A simulated continuation recovered
[shared setup](../../jobs/README.md#one-setup-across-a-whole-brief) and a borrowed request.
A disposable queue accepted a registered ready position and refused raw and withheld submissions.

## Reopening a PR and preparing verification

From `215a9376` to `9efd084c`, Spring Boot #50489 moved from sixth in a broad search to
the sole [exact match](../../examples/README.md#find-an-example). Both readers checked the archive and
controls for 597. All 273 indexed PRs resolved. A reader repaired a wrong model description
and ignored-test filter. The next used the [job previews](../../verification/README.md#for-agents-making-changes-submitting-a-job)
unchanged. Simulated test counts of zero and one failed where two passed. Measurement still needs nextest.

In-memory Commons IO #879 controls exposed a false fix despite failed replay and a vacuous proof.
[Review](../project-proof.md#what-a-review-says-first) and reassessment now keep unqualified answers open.
A qualifying receipt survived a blocked retry in either order. Conflicting answers stopped.
None of 4,282 sides in 343 stored reviews showed the mismatch.

## Find the request, result and evidence separately

Four matched Sol trials compared `5628b4fd` with `5a5c82d8`.

- Manual header comparison became [separate request and result lookups](../../briefs/README.md#explore-the-result).
  A continuation found the PR controls via two outlines and nine sections with two detours.
  All 325 authored sections excluded settings and delivery. Thirteen accepted briefs had named reports and nine did not.
- Four guides became [three offline commands](../../.itl/README.md#ask-a-question-about-this-checkout).
  Both readers distinguished an explicit unknown from a timeout. A stricter draft in a disposable project
  mismatched only `0-2-ask`. The proposed question passed its three checks after application.
- Broad proof output was truncated. Eight sections sufficed to distinguish
  [a caller retry](../project-proof.md#exhausted-unwinding-and-retries) from a new numbered scope.
  Both readers kept stopped attempts open. The native checker entry fell from 114,644 to 2,184 bytes.
- Both readers tried the verifier library first. Its [tested API example](../../lib/README.md#library-use)
  links the [engine example](../../engine/README.md#check-the-graph-example).
  The scanner now rejects out-of-range lines. All 37 real citations were in bounds. Meaning still needs review.

## Recovering an exact citation

Five fresh Sol pairs at medium effort simulated assignments on `07d850a2` and the fifth implementation.
Both readers in each pair recovered the key qualifications. The new routes improved specific lookups.
Some readers still searched broadly and hit truncation. Reading times were unmeasured.

| Starting point | What changed and what the evidence supports |
|---|---|
| A tag and number after compaction | The section reader rejected the [vacuous proof tag](../../examples/README.md#tag-vacuous-proof). The repeat found 145 and 144 in 566 bytes. Searching for 146 as text ranked 288 first. [Exact lookup](../../examples/README.md#find-an-example) found 146. Its recorded diff changes two rows. Only the leader row enters the election model. Corrected 060 and 146, verified unchanged result, patch, SARIF and output hashes. Neither historical run has current input fingerprints. |
| A change note | The first reader searched history manually. The repeat used [the note](../history.md#recover-the-cited-report) to recover the 47,794-byte report at `7a6dffde`. It records 14 matching events and zero additions on reimport. The same paragraph survives in a different 68,904-byte file. Neither a paragraph nor a snapshot identifies an execution. Both readers also tried noisy history searches. |
| A shared report | The full path returned zero matches. [Source lookup](../../loops/README.md#review-a-run) by path or digest found both sweep commissions and their distinct admissions. A unique rename within the scanned set keeps attribution. A duplicate withholds it. |
| A held assignment | The first reader detoured through example 338. The repeat followed the [held case](../../loops/java-formal-verification/runs/README.md#reopen-a-held-assignment) to gRPC Java #13083. Both found six finite JVM observations and zero strict proofs. Only the registered cancel and start order and its controls were checked. Thirteen other assignments stayed outside the follow-up. |
| A disputed benchmark | Searching for bicycle found zero entries. The repeat opened the [pinned live report](../../loops/pelican-swarm-benchmark/runs/README.md) and verified it against the public change. Its timings show feasibility on one host. Private production records stayed outside review. The two scripted cover decisions remain separately comparable. |

All 202 product report citations verified at the introducing commits. **196 cited different bytes from the current page.**
Through `07d850a2`, all 426 edits found in the local histories of 13 reports accompanied their current brief revisions.
In a disposable amendment, an earlier input selected the earlier report only at the old commit.
A retained input reconstructed from revision 3 at `94339449` opened its request there and found no report.
The current checkout rejected it with empty stdout. Bad pins, changed notes and a symlink also failed.

All 105 tag and approach lists matched the index. Checked 531 IDs, 529 report outlines and two definitions.
The full list section went from 150,605 bytes to a 134-byte lookup hint.
The [Pelican preview](../../loops/pelican-swarm-benchmark/README.md#produce-a-book) went from 3,779 bytes to 882.
Its plan supplies the current roster. Paid judging has a separate section from offline comparisons.

## Verification

- Earlier selections, the failed Rust bridge check and its successful offline rebuild are recorded in the earlier report above.
  The [VF-136 control](../tools/loop_review/capacity.md#recognize-a-runner-after-a-collector-change) retained exact runner identities after a CPU warning changed. Timeout and submission changes still failed.
- Disposable controls caught malformed markers, broken moves, missing outputs, changed handoff bytes and wrong roles.
  The real readers parsed 24 stored definitions and 48 message pairs. A shareable record withheld two pairs.
  Rewording, valid anchors and a partial guide passed. Codex delivered both markers, Antigravity configuration passed and Claude used a stand-in.
- The public library example, three native units, ten simulated retry checks, graph doctest and strict graph Rustdoc links passed. A damaged graph example failed with E0599.
- The fifth cycle ran 1,121, 3,433 and 42 changed tests. Counts overlap. The first selection skipped three verifier or fixture checks.
  Both examples passed validation. The historical Java control checked 2,546 events, 282 phase runs, 21 returns and both sweeps.
  Nine press previews, a pilot plan and synthetic galleries before and after stand-in judging passed. Existing outputs were protected.
- Cost lint, retirement, 221 guides and live prompt checks passed. The [historical plugin citation](../../examples/README.md#subject-systems)
  remains advisory in a frozen proof input. No live proof, production, promotion suite, publication, tracker write or new service.

## Direction in progress

Use the admitted request for the goal and this report for evidence. The watcher decides whether to continue.
The incoming open-ending change `e1cc08fe` edited the deleted root manual. Keep the deletion and the incoming
[durable brief guide](../durable-briefs.md) at integration. Its domain ending section and watcher instructions
preserve the new rules. A disposable comparison with `1794b696` combined both guide edits and `test_single_run.py`
cleanly. Thirteen tests passed with host event observation disabled. The writer still owns generated records and integration.

Next, test recovery when a lookup returns nothing. Can a reader distinguish an incomplete checkout,
a changed report and a missing attribution without assuming that no work ran?
