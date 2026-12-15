---
queue.kind: product
queue.client: agy
queue.model: gemini-4-carbon
queue.effort: xhigh
queue.session: 9a057f35-c194-4906-bc67-6470f826665b
queue.proofMode: single-parent
queue.setup: none
queue.generate: none
queue.reviewClient: codex
queue.review: gpt-6.3-astra
queue.reviewEffort: max
---

# 14b · Run Transfer-10's `schedule-cover-2` reassessments of Commons Pool and JUnit in this session

This brief replaces [14 · transfer-10-round-3-handoff](14-transfer-10-round-3-handoff.md), which the user stopped on 2026-12-15 because it was queued with the wrong settings. **You do all of the work yourself, in this session:** checking the setups, submitting and reading jobs, qualifying, publishing and scoring. Don't declare rounds, delegate, fork or start other sessions.

**Where things stand.** Your earlier turn's work is on the line (`59cf79406d`, merged by `d0503b0541`). The setup closures, provenance table and freeze checks in [`turn-14-handoff.md`](../../verification/experiments/concurrency-transfer-10/turn-14-handoff.md) still hold, and so does the resume-blocker record in [`14-transfer-10-round-3-handoff-results.md`](14-transfer-10-round-3-handoff-results.md). Reuse them for Commons Pool and JUnit. The stopped attempt also left a round declaration under `llm-dlc/loops/rounds/14-transfer-10-round-3-handoff/` and three queue entries: `pr-rxjava-8405-aaa43262486a`, `pr-commons-pool-452-63115d433f4c` and `pr-junit-framework-6261-07dd92915d79`. Treat these as history only. Don't use, resume, land or delete them.

**RxJava #8405 (T3) is not run here.** In the stopped attempt, OpenAI's content filter stopped T3's brief generation (`pr-rxjava-8405-aaa43262486a`, Codex gpt-6.3-astra ultra, 2026-12-15 04:16 UTC), and the entry is held under VF-061. By the user's decision (2026-12-15), T3 is not rerun on another model. Report it as held under VF-061 in the closing table, beside its earlier disposition.

**The original study.** The queue entry `in-the-loop-concurrency-transfer-10` is `state: "done"`. It ended `2026-12-09T04:43:02Z`, its last seal is round 2 `b0d62ee5062f`, and its proving session `ad0032ad` is closed. The watcher withdrew its staged round-3 declaration (`planSha256: 298cc7e38f5056d4d8a0da1828d3cd3a80a2c3d0bcca6d66a531761228858406`) at `04:35:07Z` on 9 December. This brief runs two of those reassessments instead. Preserve the historical withdrawal, the round 1 score (0/6) and the round 2 verdicts (3/6 core, 2/5 unchanged transfers). Cite each sealed predecessor by its review or seal digest in the new assessments' provenance. [Withdrawal][withdraw] · [Original declaration, full pins and views][declaration]

Leave the original study's four dead-letter entries untouched:
- `pr-rxjava-8405-92b4b095fdc8-brief` is locked by round 1's seal (`closed_with_round`).
- Flink #29386, Ratis #1617 and Lucene #15590 remain policy-held under VF-061.

**Question.** What does the landed explorer establish on the Commons Pool and JUnit comparisons? Both asked for a repair to the explorer. Preserve their roles as repair-driven cases, the frozen round 1 score and all round 2 verdicts.

## Setup · already verified, reuse first

There is no setup phase. Your earlier turn verified both closures on this host with zero missing roles. Before the first job, check the digests again: the upstream pair, ordered JARs and class digests, the role-specific JDK release, caller and scenario hashes, and the previous evidence version. If something is genuinely missing or mismatched, repair that case alone with `/run-setup`, and keep the original records. [Setup procedure][setup] · [Reassessment contract][workflow]

| Case | Reuse when verified | What it covers |
| --- | --- | --- |
| Commons Pool #452 · T1 | Receipt `26fb5522f53f`, JDK 21.0.13+9-LTS, parent `baa9891e9d05`, fix `e2c3d1f7eefb`. [Handoff][pool] | Reuse the round 2 caller and the original T1.12, T1.16 and T1.17 scenarios by digest. |
| JUnit #6261 · T6 | Receipt `1a72b5b98efb`, JDK 25.0.5+8-LTS, parent `12f007f53186`, fix `2805ce8946de`. [Handoff][junit] | Restore the original engine and commons deployments and the T6.8 and T6.15 scenarios. Brief 03 republishes the historical receipt. A new schedule verdict needs a fresh explorer run. |

## The two reassessments

Run two `schedule-cover-2` assessments (`assessment: "schedule-cover-2"`) in this session:

| Assessment | Sealed Transfer-10 predecessor |
| --- | --- |
| `t1-commons-pool--schedule-cover-2` | `in-the-loop-concurrency-transfer-10` round 2 · `t1-commons-pool--schedule-cover-1` |
| `t6-junit--schedule-cover-2` | `in-the-loop-concurrency-transfer-10` round 2 · `t6-junit--schedule-cover-1` |

Use assessor version 3 and the registered shared explorer, and verify their recorded digests:
- the `daca331e46` explorer files have zero diff against `HEAD`;
- all 21 asset digests in `llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/3/declaration.json` still match.

**Keep the explorer and shared proof code frozen.** When you run `frozen-baseline.json`'s `frozenCheck`, account explicitly for the non-explorer shared-code changes that landed after `daca331e46` (`examples/tools/targets/public_comparison.py`, `llm-dlc/tools/project_review.py`, `lib/python/lean_*.py`, `lib/src/*.rs`). Don't expect an empty repository-wide diff.

**Limits:**
- A defect gets a case-local proposal and its opening receipt.
- Freeze each run and time limit before output.
- The registered policy parks on budget, with at most three jobs per case.
- A setup or harness failure gets one diagnosis and one corrected attempt.
- Rehearse qualification and publication before submitting.
- A renderer retry over retained evidence needs no proof job.
- Leave every policy-held case parked.

[Case instructions and limits][r3]

- **Commons Pool.** Rerun the unchanged claims on both pins. For T1.12, ask whether the explorer finds the parent's two-created/two-idle schedule and repeats it by itself. The run-7 development probe is a prediction. Declare the few-hundred-run limit beforehand. Keep the zero-place and unlimited control outcomes separate.
- **JUnit.** For T6.8, check the fix's rejection of its own request, and whether the explorer finds and repeats the parent's blocked terminal. Keep T6.15 (the second requester receives the created value) under its own preregistered bound. Record the first unsupported instruction that remains, if any.

## Stopping point

**Return two dispositions.** Each gives:
- both source pins;
- the setup and job receipts;
- the checker's identity;
- the first result and any correction;
- the actual run limits and counts;
- the cost and the blocker.

**Count a repaired transfer only when all three hold:**
- complete merged-side coverage under the registered sequentially consistent actor model;
- an accepted independent check or control;
- a parent counterexample that the explorer discovered and repeated by itself.

Reaching the run limit still permits a counterexample if that repeated witness exists.

**Reporting:**
- Report both cases as repair-driven, apart from unchanged transfers. Show T3 RxJava as held under VF-061.
- Publish the two outcomes as a follow-up section of the original study's results ([`in-the-loop-concurrency-transfer-10-brief-results.md`](in-the-loop-concurrency-transfer-10-brief-results.md)), linking each case's review and job receipts, and in this brief's own results page.
- Preserve the round 1 score of 0/6 and round 2's 3/6 core results, including 2/5 unchanged transfers.
- Carry forward the disposition of all ten original positions in the closing table. Every spent, held and observed case stays visible.
- Any engine limitation stays with its product owner.

[Scoring rule and baseline][score]

[withdraw]: https://github.com/pilifs/in-the-loop/blob/443c14e576ce117d2b186885c51ad6913c9ae225/llm-dlc/loops/queue-journal/2026-12-09/20261209T043507.536064Z-4d9ab79d6b23.json
[declaration]: https://github.com/pilifs/in-the-loop/blob/443c14e576ce117d2b186885c51ad6913c9ae225/llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/3/declaration.json
[score]: https://github.com/pilifs/in-the-loop/blob/443c14e576ce117d2b186885c51ad6913c9ae225/verification/experiments/concurrency-transfer-10/round-2-score.md
[r3]: https://github.com/pilifs/in-the-loop/blob/443c14e576ce117d2b186885c51ad6913c9ae225/verification/experiments/concurrency-transfer-10/round-3.md
[setup]: https://github.com/pilifs/in-the-loop/blob/443c14e576ce117d2b186885c51ad6913c9ae225/.claude/skills/orchestrate-run/setup.md
[workflow]: https://github.com/pilifs/in-the-loop/blob/443c14e576ce117d2b186885c51ad6913c9ae225/llm-dlc/project-proof.md
[pool]: https://github.com/pilifs/in-the-loop/blob/443c14e576ce117d2b186885c51ad6913c9ae225/verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/assessments/schedule-cover-1/handoff.json
[junit]: https://github.com/pilifs/in-the-loop/blob/443c14e576ce117d2b186885c51ad6913c9ae225/verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-1/handoff.json

## Review & Fixer Notes

Reviewed `5f4968478170..97320b5397c7` against job source `0bac0e9187a5` and collector `843160971d95`. Both primary claims still count as repair-driven. Round 1 stays at 0/6 and Round 2 at 3/6 core, including 2/5 unchanged transfers. All policy holds stand.

### Fixes applied

- `smrnskvntyqn` / `b8a044fac89a` corrected the checker, publisher and reused JSON digests, JUnit caller line counts, elapsed and step times, witness replay counts and the order of JUnit’s two unparks. Updated the review bindings and change notes. Both [14b results](14b-transfer-10-round-3-single-parent-results.md) and the [original study](in-the-loop-concurrency-transfer-10-brief-results.md) now link the collector receipts and use the sealed Flink, Lucene and Ratis pins.
- Verification passed for all 196 tests selected by `python3 lib/tools/test_costs.py run --changed`, six schedule qualification tests, three review preparation tests and `python3 lib/tools/test_costs.py lint`. Checked 21 frozen assets, 52 collector outputs, all ten closing rows and both review renderings. Read back 1,523 archived schedules and 13 replays, requalifying all five complete searches and checking the limits and outcomes of the five bounded searches. No proof job was rerun.

### Notes / follow-ups

- The [batch manifest](../../verification/experiments/concurrency-transfer-10/14b-schedule-cover-2.manifest.json) specifies a 35-minute estimate. Both receipts record an 8,400-second timeout. The plans pin run counts but leave the time cap to runner policy. A future registration should pin the timeout explicitly. The original plans and job inputs remain unchanged.
- In the [JUnit adapter](../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-2/public/adapter/review_own_value_request_schedules.py), `explored_product_waits` records the last unpark. In T6.15 run 5 the scenario gate enabled B earlier on both pins. Before reuse, check the target actor and enabled set at each wake. The adapter is part of the prepared job identity.
- T1.16 on the parent, the extra T1.17 empty-pool check and both T6.15 sides remain open at their registered bounds. Search reduction and more precise `Unsafe` access tracking remain with the [shared explorer](../../examples/tools/targets/schedule_explorer.py) and [checker](../../lib/python/schedule_cover.py).
