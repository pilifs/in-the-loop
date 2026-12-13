---
queue.kind: product
queue.client: codex
queue.model: gpt-6.3-astra
queue.effort: max
queue.session: new
queue.proofMode: single-parent
queue.prompt: aspirational-product
queue.setup: none
queue.generate: none
---

# 13b · Finish the proof backlog without gRPC #13083

**Successor to [13 · Finish the ready proof backlog](13-proof-backlog-sweep.md), at the user's word (2026-12-13).** Brief 13's domain run was stopped by the provider's filter at 14:57 UTC on 2026-12-13 (VF-061, stop 22), a minute after it took up gRPC Java #13083. That case is held and stays unfinished. This brief finishes the rest of 13's roster in a **new** Codex session. Keep 13's queue entry, its held state, its spend and its records as they are. Name this entry `proof-backlog-sweep-2`, with 13 as its predecessor.

Brief 13's text is the commission for every case below: its roster, its evidence requirements per case, its stopping point and its report levels all still apply. This brief changes only what is in scope and where to start.

## What is out of scope, and must stay out

- **gRPC Java #13083.** Record it as **held: VF-061 stop 22**. Do not register, measure or review it, and do not re-check its r8 pins. VF-105's decision stands in the record; a later pass decides whether and where the case is taken up.
- **Projects with a standing VF-061 hold.** As in 13: Flink #29386, Ratis #1617, Lucene #15590, Kafka #24425, Reactor #3707, Commons Collections #701 and Jackson Core #1769. Also the 12 / 12b scope (Codec XXH32, lz4-java, Jackson #1818), which belongs to `proof-follow-ups-2`.
- **The stopped session and its content.** Do not open, resume, fork or compact `2ab7c9c1-055d-4180-a5ee-34dfe37bf6bd`, `d338b519-2940-401f-ae58-7a6af38bc9dc` or `abaf5e8b-2258-41fb-b177-52fb6a14dcb7`, and do not read their transcripts, handovers or run summaries. What carries over is what 13 committed and landed (below), read from the repository.

## Where 13 stopped: start from the line, not from scratch

13's domain turn landed these commits (merged into the line as `532bd7e127`). Treat them as done, and verify them by reading the published records, not by re-running:

| Roster item | State on the line | What 13b owes |
| --- | --- | --- |
| Jackson Dataformats Binary #905 | Published (`3d4abb79e9`): eight original JVM observations. Both defaults read ten integers and preserve −98, and only the opted-in decoder reads 7, then 42, on the reconstruction. | Nothing new; carry it into the results page. |
| Commons CLI #443 | Published (`9aee6e17ca`) after the review job was re-run with receipt `ac3ecfb51729` mounted. | Carry into the results page. |
| Jackson Databind #6048 | Callback results published (`9aee6e17ca`), on the reconstructed 3.1.5-SNAPSHOT closure. | Carry into the results page, keeping the published-SNAPSHOT obligation open. |
| Caffeine #1982, #1990, #2028 | Published (`968458b758`): 14 predictions matched on both revisions; 8 report streams byte-equal; CAMP's `finished()` check fails on both pins under the heavier hit. The run also found that the simulator's toolchain overrides the Java 11 default. | Record the module toolchain settings separately from the JDKs offered, as 13 intended. Otherwise carry into the results page. |
| Commons Lang #1519 | Checked against Transfer-20 (240 histories, both rejected mutants, legacy control). | Close by receipt if not already recorded. |
| Examples 354, 359 | Confirmed by earlier receipts (`968458b758`). | Carry into the results page. |
| Gradle #39630 | Jobs `20261213-143500-backlog-13-architect-fix-0fd6cfa1` (collected) and `…-architect-parent-90c328df` (**finished, failed**, not yet collected), registered in `286292e14b`. | Read both results once collected. Say whether the parent's failure is the expected build-only limit (13: "Parent is explicitly build-only"), a harness fault or an observation. Publish the cache-key and task-status evidence. A harness fault gets at most one linked, corrected attempt. |
| Arrow Java #1459, JUnit #6046, Agrona #385, Reactor Core #4440 | Four callers bound to retained archives (`bd039cc7b8`); jobs `20261213-144200-backlog-13-retained-{1459,6046,385,4440}-…` **finished, passed**, not yet collected. | Read and publish each as 13 specifies. For Agrona: the bounds-checked Java receiver's heap overloads only, with native overloads reported as unexercised. For Reactor: the deterministic, single-actor observation only. |
| Example 109 | Job `20261213-144700-backlog-13-hex-ascii-72189fff` (**finished, failed**, not yet collected), registered in `7ada3338d3` under `--engine auto`. | Read the structured step-5 grade. If the checker still refuses an initializer premise, record it and stop (13's rule). Do not rerun without a new delta. |
| Spring Boot S16, Spring Petclinic, example 290, and the "other owner" tables | Dispositions only. | Record each disposition and its owner, as 13 specifies. |
| **gRPC Java #13083** | **Held: VF-061 stop 22.** | Record the hold and its pointer. No work. |

**Collect first.** Six of the jobs above are finished and not yet collected. If they are still uncollected when you start, ask for collection the ordinary way (`python3 jobs/pipeline.py view` names it), and do not read the runner's raw output in place of the collected result.

## How to work

- **Mode.** Single-parent, as in 13: register and publish directly in this workspace. Do not delegate, fork or wait for a round.
- **New jobs.** Only to repair a harness fault in an existing registration (one linked attempt), or where 13's text owes a measurement that no landed job holds. Preserve every first observed outcome, and price unsuccessful attempts.
- **Naming and raw material** (VF-061's precautions): name claims, files and steps for the property they establish. Keep listings, byte dumps and class bytes in files referenced by path and digest (`case_material.py keep`).
- **If the provider's filter stops a turn.** Stop. Record it under VF-061 with its lead-up. Do not retry, rephrase or move the work to another model or client. Leave the affected case unfinished.

## Stopping point

Publish `llm-dlc/loops/proof-backlog-sweep-2-results.md` with the machine-readable roster that 13's stopping point asks for, covering **all 14 roster items**:

- gRPC #13083 as **held: VF-061 stop 22**, pointing to the finding and to VF-105's decision, with no conclusion;
- every other item with its disposition, evidence link and next owner;
- campaign totals, reconciled once, that count 13's landed work and 13b's together, saying which turn produced each result;
- which of 13's closing conditions this brief leaves unmet, and why.
