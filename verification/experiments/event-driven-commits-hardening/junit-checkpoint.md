# JUnit #6261 · Deliver the first receipt at the queue checkpoint

This repair-informed reassessment is `writer03-checkpoint-recovery`. Round 1 sealed `junit--writer03-original-review` as blocked at the Proof Workflow checkpoint. Its staged reader verified a complete review, but the queue publisher looked for jobs submitted by the successor and could not reproduce its first receipt. Your outcome is whether the ordinary queue publisher verifies that receipt in your own assessment. The two original case landings and their staging releases belong to round 1. This reassessment has zero new proof jobs and zero new staging releases.

Use the same signed pair and existing `concurrency-transfer-10` setup, case `t6-junit-6261`. The historical assessment under these pins is `schedule-cover-1`. Its first job is `20261208-181053-pr-junit-framework-6-review-e8fa692f`. The retained copy of the comparison, callers, scenario sources and registered schedule question is at repository commit `e568ed1133eb9161a39d45a2aac6267186264858`. Use its `handoff.json` and `routing.json` as controls against your setup. The expected input lock is `079be08ef99a7830188a49ccfe48578103e24d09663eaba392ce46ce48d12291`.

At generation, start your plan from the exact bytes decoded from the historical `plan-revisions/1.plan.json`. Preserve the route (including `scheduleCover`), predictions, controls, questions, environments and other evidence-bearing fields. Set your own `assessment`, `entry`, `brief` and a suitable summary. Register the following `retainedAttempt`, expanding both paths from the repository root. In your own case copy `schedule-cover.json` and the two `public/scenario/` source files it names from the registration commit. The original public caller remains addressable at the route’s registered asset path.

| Field | Registered value |
| --- | --- |
| `assessment` and `revision` | `schedule-cover-1` and the number `1` |
| `comparison` | The historical assessment’s full repository-relative `comparison.json` path |
| `plan` | The historical assessment’s full repository-relative `plan-revisions/1.plan.json` path |
| `planSha256` | `9a1089e1097ec660370556acae5d79ac66ce4db752ea192c27a4d304c156fe2c` |
| `job` | `20261208-181053-pr-junit-framework-6-review-e8fa692f` |
| `receiptSha256` | `750b93a9578d7d368ab9fb8154ec7e088b36c024a7b8fec485875c26f46b8749` |

Run the normal publisher on your own registered pair with the ordinary collector view. Check that its one attempt identifies the original job, original revision and receipt. Verify all 39 output lengths and digests, 26 finite side grades and the two open schedule questions T6.8 and T6.15 on both sides. Deliver the review again and compare both pages and all case-owned outputs. Record the exact identities and any first blocker in your own case. Leave the historical and sealed round-1 reports at their original addresses. The watcher owns the final queue checkpoint and its receipt. The parent will read that independently.

The reproducible product regression uses the ordinary publisher in a disposable directory. It also checks a different receipt, a changed claim scope and an older collector view. Run it with `python3 verification/experiments/event-driven-commits-hardening/inputs.py junit-checkpoint`. Your own queue checkpoint supplies the independent case verdict.

## Prepare the separately selected staging repair

The first B tree `50dd617e571f9095dec5133fb39c17e6bc18c508` at `f48f2e0caab94aa0a6d303f9d46f24860f9c35dd` omitted its two recovery scripts from the generated inventory. The original request `99b639eea411dc7904c3f78808399835615ab226bd2f6d737cc4c837ab81ff26` verified the JUnit cut and held finalization. A is staging main at `9c8a67a403b44417da936e3c3db93d6ce9787933`. The parent obtained eight passing inventory checks after regenerating just the two index files in a disposable B checkout. Your preparation supplies a distinct, supported repair candidate.

On the dedicated `writer03-two-pr-02` line, read both producer receipts and the first B order. Use the stock watcher projection dispatcher, then run its `script-inventory` consumer. The staging driver from the parent reads its own origin before every call.

```bash
stage() { python3 verification/experiments/event-driven-commits-hardening/staging.py --name writer03-two-pr-02 "$@"; }
stage call watcher writer work projections --limit 2
stage call watcher writer work script-inventory --limit 1
stage call watcher writer status --consumer script-inventory
```

Obtain the repair revision from the completed projection receipt. Verify it descends from B, preserves both producer commit bindings and B’s recovered review, and changes only `verification/scripts.json` and `verification/scripts.md`. Checkpoint that revision to the staging remote and acquire a real covering default run with its own tree digest. Use an independent checkout with private fixture state and a temporary directory outside any session UUID or rehearsal marker, as in Pulsar’s accepted covering run. Record the parent and new SHAs, projection event, checkpoint and covering receipt in your own case. Leave staging main, A’s tag and the first B order intact. The parent owns the separate authorization and release readback of the repair revision after your round returns. Report the first missing fact if a check stops.

For a clean coverage attempt on the repair, set `C` to the projection SHA you just checkpointed. The suite records its result where the ordinary staging gate reads it.

```bash
scope="$HOME/.cache/in-the-loop/rehearsals/writer03-two-pr-02"
coverage_root=$(mktemp -d "$HOME/.cache/in-the-loop/agent-tmp/writer03-cover.XXXXXXXX")
mkdir "$coverage_root/tmp" "$coverage_root/state"
git clone --quiet --shared --no-checkout "$scope/remote.git" "$coverage_root/checkout"
git -C "$coverage_root/checkout" checkout --quiet --detach "$C"
jj git init --colocate "$coverage_root/checkout"
(
  cd "$coverage_root/checkout" || exit 1
  export TMPDIR="$coverage_root/tmp" XDG_STATE_HOME="$coverage_root/state"
  export XDG_CACHE_HOME="$scope/cache" ITL_TEST_RUNS="$scope/test-runs" ITL_TEST_CONTEXT=promotion
  systemd-run --user --scope -q -p MemoryMax=8G -p MemorySwapMax=0 python3 lib/tools/test_costs.py run --rust-jobs 2
)
```

On a clean pass, `stage cover "$C"` should read the covering receipt for C. Record its tree, run and gate outcome. A failure retains the first failing suite and its disposition.
