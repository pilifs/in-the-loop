# Collect merged pull requests

Run `python3 llm-dlc/tools/merge_discovery.py` with an operator-owned state directory. The default is `$XDG_STATE_HOME/in-the-loop/merge-discovery`, or the corresponding folder under `~/.local/state`. The configured GitHub CLI needs read access to repository metadata, closed PRs, search, commits and comparisons. The collector uses GET requests and read-only GraphQL queries. It can capture the fields used, the source endpoint, UTC time and response digest with `--record FILE`. Use `--replay FILE` in the same operation to read offline.

| Operation | Command from the repository root |
| --- | --- |
| Enroll Core once, initially paused | `python3 llm-dlc/tools/merge_discovery.py enroll FasterXML/jackson-core --start 2026-11-01T00:00:00Z --mode execution --cadence 900 --overlap 300` |
| Poll from the saved update cursor | `python3 llm-dlc/tools/merge_discovery.py poll 3037907` |
| Inspect the November roster and its clocks | `python3 llm-dlc/tools/merge_discovery.py status 3037907 --start 2026-11-01T00:00:00Z --end 2026-12-01T00:00:00Z --format md` |
| Pause admission | `python3 llm-dlc/tools/merge_discovery.py pause-admission 3037907 --reason "Operator is draining the runner"` |
| Resume admission | `python3 llm-dlc/tools/merge_discovery.py resume 3037907 --reason "Operator reopened the queue"` |
| Reconcile a merge-time interval | `python3 llm-dlc/tools/merge_discovery.py reconcile 3037907 --start 2026-11-01T00:00:00Z --end 2026-12-01T00:00:00Z` |
| Reserve an interval before assessment | `python3 llm-dlc/tools/merge_discovery.py reserve REPO_ID --start START --end END --reason "Prospective assessment"` |

Schedule `python3 llm-dlc/tools/merge_discovery.py poll-due` once a minute. This one command discovers every enrollment, checks its recorded cadence and backoff, and polls those due, including paused and shadow enrollments. Each completed pass saves its **start** as the next update watermark. The next pass begins at that time minus the configured overlap and includes equal timestamps. A manual poll can widen the scan with `--since TIME`. An incomplete pass retains the preceding watermark and any per-PR observations already committed. The journal records throttling deadlines, failed sources and open reads. A later complete pass can cover an interrupted read. A repository rename retains the same numeric enrollment.

Reconciliation independently enumerates a half-open UTC merge interval across **all** base branches. Coverage requires a completed closed-PR scan, a complete search, identical PR numbers and matching merge times. Counts alone cannot close a window. If an identity is missing, poll with `--since` at the interval start and reconcile again. A failed provider read keeps its source and retry time. A confirmed empty interval records zero and an unavailable pin rate. A pin blocker leaves the observed merge in the population. A later observation points at the one it supersedes. The status command defaults to JSON and accepts a UTC `--as-of` for inspection of the retained journal.

The collector reuses the [project resolver](tools/project_pr.py) for first-parent merges, single commits, squash and rebase ranges. For range checks the recording stores file identity and a digest of the resolver's validated, offset-normalized patch and blob. A truncated original patch retains the resolver's blocker. The ordinary resolver still accepts raw GitHub files. The independent search splits time windows above the provider's cap. A one-second window that still exceeds the cap stays open. [GitHub pagination](https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api) · [GitHub API practices](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api) · [Search limits](https://docs.github.com/en/rest/search/search#about-search)

## Hand off a snapshot

Use `export REPO_ID --start START --end END --catalog CATALOG --out NEW_DIRECTORY`. The command captures the actual collector revision and verifies its source bytes. Supply `--revision FULL_GIT_SHA` to reproduce a snapshot whose exact implementation is still running. The output includes a manifest, the human and machine roster, enrollment and operation journal, and one independent file per PR with its observation history. An interrupted export is usable once its manifest is present and every member verifies.

A fresh consumer runs `python3 llm-dlc/tools/merge_discovery.py --state PRIVATE_DIR restore DIRECTORY --digest SNAPSHOT_SHA256`. Repeating restore is idempotent. A divergent journal or changed file refuses restoration. Use the same private directory for subsequent commands. For dated prior-review links pass the snapshot's `catalog.json` to `status` or another export. Compare each review's recorded pair with the current pair on that row.

Brief 07 consumes the manifest digest, enrollment receipt, stable merge identity, observation receipt, parent/fix comparison and consumer disposition. It can pass an eligible URL and the selected comparison to the existing manual submission route. The private ledger enqueues no deliveries. Databind in shadow, a pause or a reservation remains visible in every relevant row. Exports and shared-line records enter version control with the repository's ordinary commit writer. [Proof workflow](project-proof.md)
## Bounded verification waves

The operator can take a registered subset of a reconciled enrollment through the ordinary manual Proof Workflow. The commissioning registration names the original snapshots, source poll tapes, subsequent operator decisions and the exact questions for each selected member. An observation carries its own repository, merge identity, pin revision and evidence cutoff. A separate registration is needed for a different comparison or assessment.

From the checkout root, restore the operator state and inspect the proposed wave.

```sh
wave=verification/experiments/continuous-merged-pr-verification/commissioning.json
intake=llm-dlc/tools/merge_intake.py
state="${XDG_STATE_HOME:-$HOME/.local/state}/in-the-loop/jackson-discovery"
python3 "$intake" restore "$wave"
python3 "$intake" plan "$wave"
python3 llm-dlc/tools/merge_project.py "$wave" --output "$TMPDIR/jackson-project"
```

Restore verifies the original snapshot digests and the subsequent operator actions. A second restore preserves later polls, pauses and reservations in the same journal. Run the staging command from the active family’s domain checkout. The watcher releases the committed declaration after that phase lands.

```sh
python3 "$intake" stage "$wave" --state "$state"
python3 llm-dlc/tools/brief_queue.py rounds --json
```

The same staging command recovers an expired lease after a lost acknowledgment. The queue rereads each selected pair from the recorded poll before release. A manual submission that already owns it keeps the work. The watcher records its publication or the owner it is waiting for. An operator pause, a prospective reservation, a changed observation or an open reconciliation prevents another launch. Phase reservations are charged against the selected catch-up, incoming, evaluation or novel-work share and the existing dispatcher budget. Actual turns settle each phase independently.

The wave yield counts a merge once when its latest published assessment has a qualified fix-side proof of a non-control claim. A matching parent proof contributes to the separate paired count when both establish the registered same property. A qualified target supersedes its finite-only classification.

Before a paid phase starts, its case records the selected invocation, effort policy version (`merged-subject-effort/v2`), config digest, any operator override, and the digest of the evidence available at that boundary. The default complexity-to-effort mapping lives in `llm-dlc/effort-policy.json` (with optional client/model fields falling back to `llm-dlc/loops/brief-kinds.json`), and can be overridden per wave (`effortPolicy` in the registration JSON or `--effort-config` on `merge_project.py`) or per work item (`effortOverride` on a position, `effortOverrides` on a registration, or `--override` on `merge_project.py`). The setup choice is independent. Under `merged-subject-effort/v2`, an automatic effort increase is counted only against the first frozen decision for the same phase and requires a new qualified deployment handoff; two automatic increases exhaust the subject’s allowance (historical `merged-subject-effort/v1` waves keep their original replay semantics). An incomplete handoff returns to setup. The phase’s start receipt links the decision, and the round’s actual execution record supplies the session, turns and usage.

After a round seals, a fresh or resumed checkout of the returned line can reopen the published Git objects and phase usage with the same project-view command. From the checkout root, run

```sh
campaign=verification/experiments/continuous-merged-pr-verification
rounds=llm-dlc/loops/rounds/in-the-loop-continuous-merged-pr-verific
python3 llm-dlc/tools/merge_project.py "$campaign/commissioning.json" \
  --initial-view "$campaign/initial-view.json" \
  --round-result "$rounds/1/results/0ba080beaf95663ab5343bedf10aabbd9c6f1e95b54d33f1b0bb7602ca6b59d5.json" \
  --round-result "$rounds/2/results/553efde6c8bebdec4411366ceab76d7f29899ff7305d6bd27584d6fc62370df3.json" \
  --output "$campaign/project-view"
```

For another round at that census frontier, append its own `--round-result` in seal order. Each PR keeps one row. The history lists the sealed disposition, the evidence available on the pinned project line, and the invocation and charge for each phase. A synchronous source handoff cites its own review and consumes zero paid starts. For a source round whose release commits were rewritten, the reader verifies each original digest, owner and empty run history at the landed seal. It records the sealed and landed revisions and when the queue confirmed publication. Execution rounds require the original collector history. A full Git checkout of the landed line can render these two rounds offline.

For a subsequent wave use an export of the latest complete interval, its SHA-256 digest and its recorded poll tape. When several polls supplied the selected observations the source accepts a `tapes` list of path and SHA-256 pairs. Place each bounded question and its independent control in the new registration. A named reassessment keeps its earlier slot under `of`, the original evidence and cost, and the new receipt or capability that justifies another attempt.

## Inspect an active wave

Use the same frozen first assessment with `--active-wave FILE` while a round is outstanding. Add any earlier sealed receipts with `--round-result`. The default cut is the checkout's Git HEAD. A full revision selects the queue entries, committed transitions and evidence then present. A row with an active phase shows its actual launch receipt when it has landed. Its unsettled cost is unknown. This command replays the real generation cut for the commissioned Core cases.

```sh
campaign=verification/experiments/continuous-merged-pr-verification
python3 llm-dlc/tools/merge_project.py "$campaign/commissioning.json" \
  --initial-view "$campaign/initial-view.json" --active-wave "$campaign/commissioning.json" \
  --watcher-revision f7e528860415fb315ff6896a71e4ed45def12514 --output "$TMPDIR/active-project"
```

The earlier cut `65732d00c2636b3e57651ff40a81e04d7521a685` shows the same cases waiting for capacity. A release refusal appears under that membership. If the ordinary submission already published the exact assessment for that slot, its merge row also links the review. For a currently active run, `brief_queue.py rounds PARENT --json` reports live queue problems and `python3 jobs/pipeline.py status JOB` reports the runner's first stop. After settlement, supply the returned receipt to the project reader. The history, delay distributions and dated backlog share the original merge identities. The machine view lists the observed sample and unpriced routes in every shadow cost projection.

## Compare merged-PR effort

Brief 09 freezes the two policies, tool revisions, eligible interval, spend limits and evidence cut before the first provider read. The evaluator's public exposure index joins the original round identities, campaign aliases, setup inputs, shared fixtures, project registrations and numbered examples. An absent reference still requires an independent check of the worker's session and view. [Study protocol](../verification/experiments/merged-pr-effort/protocol.md)

From the repository root of a checkout with the study's Git history, these commands reproduce the public exposure index and the accounting controls. Supply the identity-only frame to the first command to reproduce the selected positions and exclusion-audit order. The controls exercise the same turn-cost calculation as the session ledger, including the summary and compaction turns.

```sh
python3 verification/experiments/merged-pr-effort/cohort.py
python3 verification/experiments/merged-pr-effort/spend.py
```

The historical calibration takes the 47 disclosed Core assessments as they were before generation in brief 07 and rates each recorded subject against the earlier index at that time. The interval replay starts at 07's enrollment and reads the retained update poll and two independent searches offline. It checks the frozen inputs, original comparisons, exposure index, sampling frame, calibration and accounting controls. Run from a checkout with the study's Git history.

```sh
python3 verification/experiments/merged-pr-effort/calibration.py
python3 verification/experiments/merged-pr-effort/evaluate.py --sample
python3 verification/experiments/merged-pr-effort/evaluate.py
```

## Change an enrollment's mode

Keep the commissioned Databind enrollment in shadow until a separate operator decision. Once the operator has approved the scope, allocations and reserved evaluation interval, the existing enrollment can change mode. Use the same state directory for every command.

```sh
state="${XDG_STATE_HOME:-$HOME/.local/state}/in-the-loop/jackson-discovery"
python3 llm-dlc/tools/merge_discovery.py --state "$state" pause-admission 3038937 --reason "Prepare the approved rollout"
python3 llm-dlc/tools/merge_discovery.py --state "$state" set-mode 3038937 execution --reason "Record the approved rollout decision"
python3 llm-dlc/tools/merge_discovery.py --state "$state" status 3038937 --format md
python3 llm-dlc/tools/merge_discovery.py --state "$state" resume 3038937 --reason "Release the approved bounded registrations"
```

Export the new operator receipts, reconcile through the intended frontier and stage the funded registrations. `set-mode 3038937 shadow --reason TEXT` restores shadow disposition. Both directions retain the enrollment receipt, pause, cadence, cursors, past reviews and prospective reservations. The mode change itself starts zero jobs.
