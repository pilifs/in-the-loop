# Event-driven commits on Pulsar and JUnit

**Both real case submissions landed once. Staging released Pulsar at A with develop at B.** The sealed queue round recorded Pulsar as reported and JUnit as blocked at the queue checkpoint. An independent reader recovered JUnit’s full first-receipt review from B. [Case and receipt table](../../verification/experiments/event-driven-commits-hardening/case-receipts.json) · [Sealed first attempts](rounds/event-driven-commits-hardening/1/results/b4db47557f513549de24a6ad54fc9bfc85cc572da24b1ce842518213e9a8455b.md)

## Two real landings and Pulsar’s release

Pulsar job `20261209-193857-pr-pulsar-25988-a5e9-review-e0ea77e9` started once. On the original parent the two callers submitted two eviction jobs and held distinct pending futures. On the fix they shared one job and one future. T2.5 admitted zero jobs at 98 bytes and one at 99 on both pins. All eight registered histories matched per side. [Pulsar receipt and controls](../../verification/projects/apache/pulsar/25988/94de2b6806bbc39bddf9c32bde6755ee3a206716-fbcfacf324ef02c7c6fe639056fc7aa779262767/assessments/writer03-eviction-receipt/evidence-notes.md)

JUnit recovered original job `20261208-181053-pr-junit-framework-6-review-e8fa692f` with zero new proof starts. Three independent samples saw the unpublished generation around the interrupted installation. The next saw all 42 members. At B the parent independently verified all 39 receipt outputs, 23 historical references, 26 matched finite grades and four open side grades for T6.8 and T6.15. The queue’s checkpoint subsequently searched for a job under the successor’s entry and refused the historical receipt. That first attempt remains blocked. [JUnit review recovery and before-and-after samples](../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/writer03-original-review/results.md)

The watcher accepted A at `9c8a67a403b4`. Its first response was lost. Between 22:00 and 22:03 UTC on December 9, four samples showed A’s authorized delivery waiting while JUnit landed and checkpointed B at `f48f2e0caab9`. Resending Pulsar’s original request after B returned the original receipt `c3e52226edf0`. The ordinary archive restored the same 1,342,140 bytes from two empty caches, once before and once after deletion of the Pulsar rehearsal worktree. The annotated A tag `9961be89bf54` targets A. All three originals in A’s frozen inventory reached verified custody, including the restricted transcript. B’s distinct cut was still inaccessible at its own content address. [Contemporaneous interval](../../verification/projects/junit-team/junit-framework/6261/12f007f531867169baefe4483b7d7e5dd15acc77-2805ce8946de27fb24add53fd842efcd9efd2940/assessments/writer03-original-review/staging/interval.json) · [Independent gzip and uncompressed digests](../../verification/experiments/event-driven-commits-hardening/case-receipts.json)

## Entry and first observations

The two-case qualification starts at landed writer `04b284e645186328c8f360ff8fee2d3ad39099b1`. Its outage ran as `python3 verification/experiments/event-driven-commits/rehearse.py` in passed job `20261209-162014-rehearse-two-watcher-landings-during-a-p-498a5365cdc2`. The setup run `event-driven-commits-hardening-setup` ran on the requested Claude Opus 5.5 at high effort in session `18ba414a-c841-4dad-9476-68f4cec1cede`. Its record landed at `2c4d4bf16da0` and the queue added it to the brief at `4aed974184f7`. Both signed pairs reuse their original builds on Temurin 25.0.5+8. Setup started zero new jobs. [Five-section setup record](03-event-driven-commits-hardening-setup.md) · [Case pins, budgets, artifact digests and initial refs](../../verification/experiments/event-driven-commits-hardening/entry-evidence.json)

| Check | First observation | Evidence |
| --- | --- | --- |
| Pulsar start preflight, reconstructed | With the payload present, the ordinary selector refused the sibling-only binding. The denied member opened zero workspaces. The valid peer opened its selected SHA, the owning submission landed, and the affected member then opened its admitted parent. | [Refusal, retained digest, both parents and independent trees](../../verification/experiments/event-driven-commits-hardening/preflight.json) |
| JUnit original input | An independent archive reader with an empty cache restored the original 49,503-byte receipt and all 39 declared files, totalling 1,629,931 bytes. Every file matched its size and digest. The original registration has 26 observed rows. | [Archive occurrences and readback digests](../../verification/experiments/event-driven-commits-hardening/entry-evidence.json) |
| Production entry points on two staged producers | **Blocked on the landed writer.** The watcher read its staging ledger. Each genuine jj producer returned exit 2 reading the same receipt. The guard looked for a marker under the workspace's `.git` file. The shared clone, its private state and the bare remote agreed on the rehearsal. No branch moved. | [First observation in scope writer03-two-pr-01](../../verification/experiments/event-driven-commits-hardening/entry-evidence.json) |

Both PRs are in the denominator. Pulsar has one authorized fresh job. JUnit uses the restored revision-1 receipt and has zero authorized replacement proof starts. Fresh case output, staging release and post-settlement replay require their own observations.

## Reproduce the entry checks

The first two commands restore ordinary artifacts using the archive's shared transfer budget. The input checker reads every output. The two `staging.py` commands inspect or provision local stand-ins. The initial main and develop are both the selected baseline. The private archive, CDN, job store and Git remote belong to that named scope. Independent polling is watcher-only.

```bash
python3 llm-dlc/tools/artifacts.py fetch 20261208T235052Z-12444178b45da77f --to "$TMPDIR/03-junit-result"
python3 llm-dlc/tools/artifacts.py fetch 20261208T234951Z-86741079316a5d97 --to "$TMPDIR/03-junit-outputs"
python3 verification/experiments/event-driven-commits-hardening/inputs.py restore "$TMPDIR/03-junit-result" "$TMPDIR/03-junit-outputs"
python3 verification/experiments/event-driven-commits-hardening/inputs.py preflight
python3 verification/experiments/event-driven-commits-hardening/staging.py init
python3 verification/experiments/event-driven-commits-hardening/staging.py refs
python3 verification/experiments/event-driven-commits-hardening/staging.py call pulsar writer receipt writer03-initial-readback
```

## Repair and producer round

Change `vvyorlkvtpky` repairs the rehearsal identity check for linked Git and non-colocated jj workspaces. The regression exercises a correctly registered producer, a mismatched environment and an unregistered workspace. Changed-path run `8c08162522ab449d9d5eb73ddee59a27` passed all 1,529 tests in 79 suites with zero skips. The preceding run recorded a process-exit timing race in the fork-record test. Its isolated retry and the complete repeat passed.

The scoped driver binds each producer to the released queue member's actual case, generation and domain run. A lost response is injected in the staging transport after the ordinary watcher landing returns and before a receipt reaches the caller. A separate Git checkout reads staging refs, annotated tags, the original trailer and manifest. Its served-object read streams gzip bytes from the scoped CDN, checks the uncompressed length and digest, and emits only measurements.

The two case members use fresh sessions. The parent queue retained the same configured evaluator session as brief 02. Independent checkout observations and the two producer receipts will support the verdict; the parent session history is shared with the implementation. [Pulsar producer instructions](../../verification/experiments/event-driven-commits-hardening/pulsar.md) · [JUnit producer instructions](../../verification/experiments/event-driven-commits-hardening/junit.md)

The repaired staging scope is `writer03-two-pr-02`, with both producer parents, main and develop at `75e9b60ade37470ae308a766cc6bcf273fc92a42`. It had 192.5 GiB of free space after provisioning. The private queue runs in watcher-only mode. Each new capture uses the selected revision's redaction policy 11. An authorized range needs its verified public disposition and original custody. Its raw source stays private.

```bash
stage() { python3 verification/experiments/event-driven-commits-hardening/staging.py --name writer03-two-pr-02 "$@"; }
stage init --revision 75e9b60ade37470ae308a766cc6bcf273fc92a42
stage call pulsar writer receipt writer03-initial-readback
stage call junit writer receipt writer03-initial-readback
stage refs
python3 llm-dlc/tools/brief_queue.py rounds
```

Round 1 has two declared members. `pulsar--writer03-eviction-receipt` owns the single fresh job, A's checkpoint and the paused delivery. `junit--writer03-original-review` owns the recovery, B's checkpoint and the observations inside that pause. The original JUnit input is available to both setup and the evaluator. The registered plan is `fe0c572f4a7f006a2fdb8a5fb2ceef4af046d6d85baa6b9acda18bf770c1ec0c`. Zero new proof jobs had started at this handoff. The watcher releases the committed round with `await-round` and returns its sealed receipt to this evaluator. [Round declaration](rounds/event-driven-commits-hardening/1/declaration.json)

The parent’s next decision is B’s separate release after its covering suite, followed by a replay of both settlements. The JUnit queue checkpoint needs a recovery assessment that can bind its original collector receipt. The two-PR scope uses a local bare Git remote, directory archive and directory CDN. External publication and live polling remain operator-owned.
