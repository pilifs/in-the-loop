# Event-driven commits on Pulsar and JUnit

**Both PRs landed once. The staging writer released Pulsar at A and JUnit at C, the inventory-corrected child of B.** B landed and checkpointed while A’s delivery was pending. B’s own release served its cut, then failed its covering test. The independently assessed repair passed on its own tree. Staging main and develop now point to C, A’s original tag still points to A, and B has no tag. [Case and receipt table][table] · [Sealed first attempts][round1] · [Sealed reassessment][round2]

| Acceptance check | Apache Pulsar #25988 | JUnit Framework #6261 |
| --- | --- | --- |
| Real input and ordinary execution | **Passed.** One fresh job ran eight histories on each signed pin. The parent admitted two eviction jobs with distinct pending futures. The fix admitted one with a shared future. The preservation control admitted zero at 98 bytes and one at 99 on both. | **First queue checkpoint blocked. Reassessment passed.** The ordinary publisher delivered the original revision-1 receipt twice. Both deliveries contained all 39 original outputs. All 26 finite grades matched, and T6.8 and T6.15 stayed open on both pins. |
| Independent landing | **Passed.** The writer lost its first reply after accepting A. Resending after B returned A’s original receipt `c3e52226edf0`. | **Passed.** Four reader samples bracketed B’s checkpoint during A’s pending delivery. The watcher merged the JUnit producer with A in 3.034 seconds. |
| Recovery and custody | **Passed.** Empty archive caches restored the same 1,342,140 bytes before and after removal of the disposable producer workspace. | **Passed.** Three samples saw an unpublished review around the interruption. Retry exposed all 42 prepared files. After settlement the reader checked 63 public files and 23 historical references. Recovery used zero replacement proof jobs. |
| Publication and replay | **First gate blocked. A passed on the same tree in an isolated checkout.** Its annotated tag and archived inventory cover only A’s cut. The independent reader found B’s cut absent while only A had authority. | **Original B failed. Repaired C passed.** B’s order delivered 1,419,496 verified bytes. C had a separate order, a passing full-suite receipt and four verified originals. Replay preserved the two release tags, both original case receipts and B’s held finalizer. |

## Releases and evidence

| Staging selection | Request | What the independent reader found |
| --- | --- | --- |
| A · `9c8a67a403b4` | `322fb998080e` | Tag `9961be89bf54` targeted A while develop was at B. The baseline-to-A inventory contained one commit, one eligible cut and three verified originals. |
| B · `f48f2e0caab9` | `99b639eea411` | The cut was served under B’s own authority. Its first covering run passed 176 of 190 groups. An isolated checkout passed 188 and identified the missing recovery-script inventory entries and a test guard reading a UUID from the checkout path. Main stayed at A. |
| C · `69c20ef2511f` | `b26876ee3b2d` | Tag `7c68e2f02553` targeted C. The A-to-C inventory covered the JUnit producer, its integration at B and the inventory projection. The reader fetched inventory `sha256:ff2fb402efc7…` from an empty cache. It verified JUnit’s cut, its transcript in restricted custody and both checkpoints. C reused the bytes B had already served. |

The watcher generated C by adding the two missing recovery scripts to the JSON and Markdown inventories. The recovered case tree was byte-identical at B and C. The UUID-path guard repair passed five tests separately. The full suite for C ran in a fresh checkout with a neutral temporary directory. Covering run `acdd7d5e48234ee88291f638a165d03b` passed all 190 default groups on C’s exact tree. Its 248 suite targets executed 3,895 tests and skipped 25. The gate applied no skip override. A fresh assisted queue evaluator supplied the reassessment. The parent verified the original collector, the sealed report at `3684229d6866`, the registered grades and the covering receipt before selecting C. [JUnit review and both deliveries][junit2] · [Projection, covering test and gate][repair]

The landed writer’s start gate was `04b284e64518`, exercised by `python3 verification/experiments/event-driven-commits/rehearse.py` in passed job `20261209-162014-rehearse-two-watcher-landings-during-a-p-498a5365cdc2`. The two-case staging line used the repaired writer at `75e9b60ade37`. The configured Claude Opus 5.5 setup reused both original deployments on Temurin 25.0.5+8. The reconstructed start preflight rejected the sibling-only Pulsar binding, opened its eligible peer and later admitted the owning binding. The real Pulsar proof job waited 29 minutes 47 seconds and finished 192 seconds after its single start. A’s delivery stayed pending for 79 minutes 14 seconds. B checkpointed 52 minutes 56 seconds into that interval. [Setup and exact entry commands][setup] · [Start preflight][preflight] · [Pulsar results][pulsar] · [Interrupted JUnit delivery][junit1]

## Reproduce the readback

Run these commands from the repository root on the proof host. The live reader checks both served representations from their original commit trailers and opens the annotated tags’ inventories from empty caches. The sealed replays each build a fresh database from the corresponding journal prefix with external actions disabled.

```bash
experiment=verification/experiments/event-driven-commits-hardening
python3 "$experiment/settlement.py" reassessment
python3 "$experiment/settlement.py" readback
python3 "$experiment/settlement.py" replay
python3 "$experiment/settlement.py" replay-sealed
python3 "$experiment/settlement.py" replay-repair-sealed
python3 "$experiment/staging.py" --name writer03-two-pr-02 restore-pulsar
```

## Stopping point

**Reached for the local staging writer.** Redelivering both submissions and restarting the transfer consumers produced zero new jobs, paid starts, case landings, ref advances or logical publications. The first interval rebuilt five views from 30 events. The repaired interval rebuilt six from 45. Each cut had one physical private transfer and one public transfer. The inventory projection received a private-transfer delivery with zero payloads.

Brief 04 can use the recovered-receipt review path. Brief 07 can use the two qualified staging releases and their recorded first failures as commissioning evidence. The Git remote, private archive and served-object destination were local stand-ins running the production commands. Production network services and live polling remain unverified. The parent shared the 02 implementation session. The two producers and the repair evaluator each ran in fresh sessions. [First-attempt evidence][04] · [Continuous merged-PR verification][07] · [Receipt IDs, policy and replay measurements][table]

[table]: ../../verification/experiments/event-driven-commits-hardening/case-receipts.json
[round1]: rounds/event-driven-commits-hardening/1/results/b4db47557f513549de24a6ad54fc9bfc85cc572da24b1ce842518213e9a8455b.md
[round2]: rounds/event-driven-commits-hardening/2/results/0692bcde6264098f768934b311f6c54c6ffffc8ffb08714c0e867e20170c90cd.md
[setup]: 03-event-driven-commits-hardening-setup.md
[preflight]: ../../verification/experiments/event-driven-commits-hardening/preflight.json
[pulsar]: ../../verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/assessments/writer03-eviction-receipt/evidence-notes.md
[junit1]: ../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/writer03-original-review/results.md
[junit2]: ../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/writer03-checkpoint-recovery/results.md
[repair]: ../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/writer03-checkpoint-recovery/staging-inventory-repair.json
[04]: pr-first-attempt-evidence-brief.md
[07]: in-the-loop-continuous-merged-pr-verification-brief.md
