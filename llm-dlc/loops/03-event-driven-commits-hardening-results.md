# Event-driven commits on Pulsar and JUnit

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

The next decision is whether a registered producer can use its owning rehearsal while the same producer is refused outside that rehearsal. Repeat the first failed read on the repaired implementation before giving each queue member its workspace.
