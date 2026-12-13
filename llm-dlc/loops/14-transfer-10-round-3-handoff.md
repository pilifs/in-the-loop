---
queue.kind: product
queue.client: codex
queue.model: gpt-6.3-astra
queue.effort: max
queue.session: previous
queue.proofMode: as-briefed
queue.setup: none
queue.generate: none
---

# 14 · Run Transfer-10's three `schedule-cover-2` reassessments under a standalone family

**Turn 14** follows [13 · Consolidated proof backlog](13-proof-backlog-sweep.md) and precedes [15 · Kafka project affinity](apache-kafka-30-pr-project-affinity-brief.md) (the two stranded `unresolved/` BAU entries were withdrawn).

**Recorded supported-resume blocker on `in-the-loop-concurrency-transfer-10`.** The original parent entry `in-the-loop-concurrency-transfer-10` is `state: "done"` (ended `2026-12-09T04:43:02Z`; last seal: round 2 `b0d62ee5062f`; proving session `ad0032ad` closed). The watcher withdrew its staged round-3 declaration (`planSha256: 298cc7e38f5056d4d8a0da1828d3cd3a80a2c3d0bcca6d66a531761228858406`) at `04:35:07Z` on 9 December. Because `rounds.py:655-656` and `queue_state.py:233-252` have no supported transition from `done` to `domain`/`awaiting`, round 3 on the closed Transfer-10 parent is formally waived and recorded here. Per operator direction (2026-12-12), this standalone family (`transfer-10-round-3`) commissions the three `schedule-cover-2` reassessments cleanly with `proofMode: as-briefed` and fresh `proof-domain` sessions (`families.settings["transfer-10-round-3"] = {"members": {"domain": {"session": "fresh"}}}` — avoiding `two-pr-fork`'s shared Claude Fable proving session). Preserve the historical Transfer-10 withdrawal, round 1 score (0/6), and round 2 verdicts (3/6 core, 2/5 unchanged transfers), and cite each sealed Transfer-10 predecessor by review/seal digest on the new assessments rather than requiring `of.round`/`of.slot` on the closed parent. [Withdrawal][withdraw] · [Original declaration, full pins and views][declaration]

Leave the closed Transfer-10 family's four dead-letter entries untouched: `pr-rxjava-8405-92b4b095fdc8-brief` is locked by round 1's seal (`closed_with_round`) and does not block a fresh `schedule-cover-2` reassessment, and Flink #29386, Ratis #1617, and Lucene #15590 remain policy-held under VF-061.

**Question.** What does the landed explorer establish on these three original PR comparisons? RxJava drove none of its changes. Commons Pool and JUnit each requested a repair. Preserve their distinct roles, the frozen round 1 score and all round 2 verdicts.

## Setup · reuse first, repair by case

At turn 14, preserve the ordinary Opus high setup handoff for the original members. Compare the original slot, current BAU and family entries, prior numbered briefs, proof-follow-ups and subsequent reviews. Observe an already accepted result, and keep a still-running obligation with its owner. Restore existing closures by key in a clean workspace. Check upstream pair, ordered JARs and class digests, role-specific JDK release, caller/scenario hashes and previous evidence version. Return the five-section handoff with an input lock, per-case receipts and each missing role. Create or repair only a genuinely missing or mismatched preparation and retain original family records. [Setup procedure][setup] · [Reassessment contract][workflow]

| Member | Reuse when verified | What it covers |
| --- | --- | --- |
| RxJava #8405 · T3 | `transfer-10-rxjava-jdk26`, receipt `9eac4bba0977`. Parent `f5ba79bb54c6`, fix `18a771be5b16`. Restore the built JAR on each side and Temurin **26.0.2.1+1** for observer and checker. The previous batch handed over 25.0.5+8-LTS. Leave round 1's sealed dead-letter sibling `pr-rxjava-8405-92b4b095fdc8-brief` untouched as historical record (`closed_with_round`). [Corrected setup][rx] | Both archives are bound. The upstream test executed once on the fix. The parent is build-only. `python3 jobs/classpath.py write 9eac4bba0977 --module .` gives the module classpath. If exact 26 is unavailable, withhold T3 alone. |
| Commons Pool #452 · T1 | Receipt `26fb5522f53f`, JDK 21.0.13+9-LTS, parent `baa9891e9d05`, fix `e2c3d1f7eefb`. [Handoff][pool] | Reuse the round 2 caller and original T1.12, T1.16 and T1.17 scenarios by digest. |
| JUnit #6261 · T6 | Receipt `1a72b5b98efb`, JDK 25.0.5+8-LTS, parent `12f007f53186`, fix `2805ce8946de`. [Handoff][junit] | Restore the original engine/commons deployments and T6.8/T6.15 scenarios. Brief 03 republishes the historical receipt. A new schedule verdict requires a fresh explorer run. |

## One round under the recorded protocol

Declare one round under `transfer-10-round-3` with the three assisted `schedule-cover-2` reassessments (`assessment: "schedule-cover-2"`), each in a **fresh `proof-domain` session** (`members.domain.session=fresh`, Codex Astra 6.3 max, ordinary case view — no `two-pr-fork` inheritance). Preserve the sealed Transfer-10 predecessor links (by review path and digest) in each new assessment's provenance and in the closing report.

| Member (`assessment: schedule-cover-2`) | Sealed Transfer-10 predecessor |
| --- | --- |
| `t3-rxjava--schedule-cover-2` | `in-the-loop-concurrency-transfer-10` Round 1 · `t3-rxjava--original` |
| `t1-commons-pool--schedule-cover-2` | `in-the-loop-concurrency-transfer-10` Round 2 · `t1-commons-pool--schedule-cover-1` |
| `t6-junit--schedule-cover-2` | `in-the-loop-concurrency-transfer-10` Round 2 · `t6-junit--schedule-cover-1` |

Use assessor version 3 and the registered shared explorer, and verify their recorded digests (`daca331e46` explorer files have zero diff against `HEAD`, and all 21 asset digests in `3/declaration.json` still match). Keep the explorer and shared proof code frozen for this round; when running `frozen-baseline.json`'s `frozenCheck`, explicitly account for the intervening non-explorer shared-code changes landed after `daca331e46` (`examples/tools/targets/public_comparison.py`, `llm-dlc/tools/project_review.py`, `lib/python/lean_*.py`, `lib/src/*.rs`) rather than expecting an empty repo-wide diff. A defect gets a case-local proposal and its opening receipt. Freeze each run/time limit before output. The registered policy parks on budget, with a maximum of three jobs per case and one diagnosis and corrected attempt for a setup or harness failure. Rehearse qualification and publication before submitting. A renderer retry over retained evidence needs no proof job. Leave all policy-held members parked. [Round 3 case instructions and limits][r3]

- **RxJava.** In one job, run the historical public caller and each frozen route's first-stop check, then the schedule cover of `cancel()` against `setSubscription(s)` with demand of one. Record incoming/outgoing cancellations and requested demand. Keep both the no-cancellation and `cancelOnReplace` controls. Mark the delayed first observations as collected after the seal. A newly encountered JDK instruction or checker limit is a result.
- **Commons Pool.** Rerun unchanged claims on both pins. For T1.12 ask whether the explorer finds and repeats the parent's two-created/two-idle schedule itself. The run-7 development probe is a prediction. Predeclare the few-hundred-run limit. Retain separate zero-place and unlimited control outcomes.
- **JUnit.** For T6.8 check the fix's own-request rejection and whether the explorer finds and repeats the parent's blocked terminal. Keep T6.15, the second requester receiving the created value, under its own preregistered bound. Record any first remaining unsupported instruction.

## Stopping point

Return three dispositions with both source pins, setup and job receipts, checker identity, first result and any correction, actual run limits/counts, cost and blocker. Count a repaired transfer only with complete merged-side coverage under the registered sequentially consistent actor model, an accepted independent check/control and a parent counterexample the explorer discovered and repeated itself. Reaching the run limit permits a counterexample if that repeated witness exists. Report RxJava's transfer separately from the two repair-driven cases. Publish the three outcomes as follow-ups in the original family report, with links to the round seal or the exact outstanding handoff. Preserve the round 1 score of 0/6 and round 2’s 3/6 core results, including 2/5 unchanged transfers. Carry forward the disposition of all ten original positions in the closing table. Every spent, held and observed case remains visible. Any engine limitation stays with its product owner. [Scoring rule and baseline][score]

[hold]: https://github.com/pilifs/in-the-loop/blob/23c8981ef6acb4aa76353013d25a3ca40fe3571d/llm-dlc/loops/queue-journal/2026-12-09/20261209T102809.206679Z-77d17d0d97ca.json
[withdraw]: https://github.com/pilifs/in-the-loop/blob/443c14e576ce117d2b186885c51ad6913c9ae225/llm-dlc/loops/queue-journal/2026-12-09/20261209T043507.536064Z-4d9ab79d6b23.json
[declaration]: https://github.com/pilifs/in-the-loop/blob/443c14e576ce117d2b186885c51ad6913c9ae225/llm-dlc/loops/rounds/in-the-loop-concurrency-transfer-10/3/declaration.json
[score]: https://github.com/pilifs/in-the-loop/blob/443c14e576ce117d2b186885c51ad6913c9ae225/verification/experiments/concurrency-transfer-10/round-2-score.md
[r3]: https://github.com/pilifs/in-the-loop/blob/443c14e576ce117d2b186885c51ad6913c9ae225/verification/experiments/concurrency-transfer-10/round-3.md
[setup]: https://github.com/pilifs/in-the-loop/blob/443c14e576ce117d2b186885c51ad6913c9ae225/.claude/skills/orchestrate-run/setup.md
[workflow]: https://github.com/pilifs/in-the-loop/blob/443c14e576ce117d2b186885c51ad6913c9ae225/llm-dlc/project-proof.md
[rx]: https://github.com/pilifs/in-the-loop/blob/443c14e576ce117d2b186885c51ad6913c9ae225/verification/setups/transfer-10-rxjava-jdk26/setup-record.md
[pool]: https://github.com/pilifs/in-the-loop/blob/443c14e576ce117d2b186885c51ad6913c9ae225/verification/projects/apache/commons-pool/452/baa9891e9d05664481684c91ca087142c71bfa62-e2c3d1f7eefb972c554138867b69e7b43295ae97/assessments/schedule-cover-1/handoff.json
[junit]: https://github.com/pilifs/in-the-loop/blob/443c14e576ce117d2b186885c51ad6913c9ae225/verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/schedule-cover-1/handoff.json
