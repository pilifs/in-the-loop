# Event-driven commits on Pulsar and JUnit

**Both real PRs landed once. Pulsar released at A while develop pointed to JUnit at B. B’s own request served its trace and stopped at the covering-test gate.** Main stayed at A and B has no release tag. Briefs 04 and 07 can rely on the measured staging behavior for independent landing, receipt recovery and the qualified A release. The two-release dependency remains open. [Case and receipt table](../../verification/experiments/event-driven-commits-hardening/case-receipts.json) · [Sealed round 1](rounds/event-driven-commits-hardening/1/results/b4db47557f513549de24a6ad54fc9bfc85cc572da24b1ce842518213e9a8455b.md)

| Acceptance check | Pulsar #25988 | JUnit Framework #6261 |
| --- | --- | --- |
| Real input and ordinary execution | Passed. One new job executed eight registered histories on each original pin. The parent admitted two eviction jobs with distinct pending futures. The fix admitted one with a shared future. T2.5 admitted zero at 98 bytes and one at 99 on both. | Staged review passed independent readback of the first job, all 39 outputs and 26 matched finite grades. T6.8 and T6.15 stayed open on both pins. The separate queue checkpoint blocked when it could not associate the historical job with the successor. |
| Independent landing | Passed. A lost its first response after acceptance. Resending after B returned the original receipt `c3e52226edf0`. | Passed. B’s watcher merged the baseline-parent producer with A in 3.034 seconds. Four reader samples bracket B’s checkpoint with only A’s order outstanding. |
| Recovery and custody | Passed. Two empty caches restored the same 1,342,140 bytes before and after removal of the disposable Pulsar producer. | Passed. Three samples saw an unpublished review around the interruption. After retry the reader saw all 42 prepared files and verified 23 historical references. Recovery started zero proof jobs. |
| Publication and replay | Initially blocked by fixture isolation. A clean covering replay passed all 190 groups. The annotated tag targets A. The reader verified A’s served gzip and content digest, and could not retrieve B under A’s authorization. | B’s own order delivered 1,419,496 verified bytes. Its three originals entered verified private custody. Its tree failed the default suite and received no tag. Replay preserved the failed finalization and the prior main. |

## What the receipts establish

The start gate was landed writer `04b284e64518`, exercised by `python3 verification/experiments/event-driven-commits/rehearse.py` in passed job `20261209-162014-rehearse-two-watcher-landings-during-a-p-498a5365cdc2`. The configured setup ran as `event-driven-commits-hardening-setup` on Claude Opus 5.5 at high effort. It reused the signed upstream pairs and original Temurin 25.0.5+8 builds, and started zero new jobs. A reconstructed start preflight denied the sibling-only binding, opened its eligible peer and subsequently admitted the owning binding. The first real producer lookup failed on linked worktrees. Change `vvyorlkvtpky` repaired the rehearsal ownership check. Both producer lookups passed and both rejected the wrong rehearsal. [Setup and entry commands](03-event-driven-commits-hardening-setup.md) · [Pinned inputs and first observations](../../verification/experiments/event-driven-commits-hardening/entry-evidence.json) · [Reconstructed preflight](../../verification/experiments/event-driven-commits-hardening/preflight.json)

Pulsar job `20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9` waited 29 minutes 47 seconds and finished 192 seconds after its single start. A’s public delivery was paused for 79 minutes 14 seconds. B checkpointed 52 minutes 56 seconds into that interval. At 22:28 UTC on December 9 the reader observed annotated tag `9961be89bf54` targeting A (`9c8a67a403b4`), develop at B (`f48f2e0caab9`), and B’s distinct cut absent. The tag’s archived inventory contained exactly the baseline-to-A commit, its public cut and three verified originals. [Pulsar result and preservation control](../../verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/assessments/writer03-eviction-receipt/evidence-notes.md) · [JUnit recovery and interval](../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/writer03-original-review/results.md)

B’s request `99b639eea411` authorized its own transfer at 22:47 UTC. The first covering run passed 176 of 190 groups. An independent checkout passed 188 of 190 and reproduced two missing script inventory entries, `recovery/readback.py` and `recovery/recover.py`. The other failing guard read a session UUID from its enclosing checkout path. The corrected guard passed five tests. Regenerating just the index in a disposable B checkout passed all eight inventory tests. The original frozen B tree still lacks those entries. [Test receipts, inventories and cutoff times](../../verification/experiments/event-driven-commits-hardening/case-receipts.json)

Restarted consumers and redelivery of both accepted submissions produced zero additional landings, jobs, paid starts, ref advances or publications. Each cut had one private and one public transfer attempt. The empty reader rebuilt five identical views from 30 events with external actions disabled. The source queue stayed watcher-only. These observations use a private local bare Git remote, directory archive and served-object directory. The two producers had fresh sessions. The parent evaluator shared its configured session with the 02 implementation. Live service deployment and live polling are outside the measurement.

## Reproduce the readback

Run from the repository root on the proof host. The sealed replay reads the recorded journal prefix even if the rehearsal line has since continued. The live replay targets the two-case state before an inventory repair advances it.

```bash
experiment=verification/experiments/event-driven-commits-hardening
python3 "$experiment/settlement.py" readback
python3 "$experiment/settlement.py" replay
python3 "$experiment/settlement.py" replay-sealed
python3 "$experiment/staging.py" --name writer03-two-pr-02 restore-pulsar
python3 "$experiment/inputs.py" junit-checkpoint
```

The publisher repair requalifies original JUnit job `20261208-181053-pr-junit-framework-6-review-e8fa692f` at its numbered registration. Both publication paths recovered all 39 outputs. Changed claims, a substituted receipt and stale collector evidence were refused. Round 2 asks a fresh evaluator to take that receipt through its actual queue checkpoint and prepare an inventory-corrected descendant of B with its own covering test. The original blocked assessment and B’s failed release keep their receipts. [Repair assessment instructions](../../verification/experiments/event-driven-commits-hardening/junit-checkpoint.md)
