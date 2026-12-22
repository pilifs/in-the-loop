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

The manifest digest, enrollment receipt, stable merge identity, observation receipt and parent and fix comparison identify each row. Nothing takes work from a snapshot by itself. To have a merge verified, write a [brief](../briefs/README.md) that names it with the two revisions from its row. Exports and shared-line records enter version control with the repository's ordinary commit writer. [Proof workflow](project-proof.md)

## Finished campaigns

Two campaigns used this collector in December 2026. Their code was removed with [families, rounds and the assembly line](retired.md#merged-pr-campaign), and their records stay.

- **Continuous verification of merged pull requests.** The registration, the sealed rounds and the project view are in [`verification/experiments/continuous-merged-pr-verification/`](../verification/experiments/continuous-merged-pr-verification/project-view.md) and `llm-dlc/loops/rounds/in-the-loop-continuous-merged-pr-verific/`. `factory_events.py rounds` [shows the rounds](factory-events.md#follow-a-whole-merge-round).
- **Effort for merged pull requests.** The [protocol](../verification/experiments/merged-pr-effort/protocol.md) and the results are in `verification/experiments/merged-pr-effort/`. Its scripts import the removed effort policy, so run them from a checkout of a commit that still has it.

## Change an enrollment's mode

Keep the commissioned Databind enrollment in shadow until a separate operator decision. Once the operator has approved the scope, allocations and reserved evaluation interval, the existing enrollment can change mode. Use the same state directory for every command.

```sh
state="${XDG_STATE_HOME:-$HOME/.local/state}/in-the-loop/jackson-discovery"
python3 llm-dlc/tools/merge_discovery.py --state "$state" pause-admission 3038937 --reason "Prepare the approved rollout"
python3 llm-dlc/tools/merge_discovery.py --state "$state" set-mode 3038937 execution --reason "Record the approved rollout decision"
python3 llm-dlc/tools/merge_discovery.py --state "$state" status 3038937 --format md
python3 llm-dlc/tools/merge_discovery.py --state "$state" resume 3038937 --reason "The approved rollout may begin"
```

Export the new operator receipts and reconcile through the intended frontier. `set-mode 3038937 shadow --reason TEXT` restores shadow disposition. Both directions retain the enrollment receipt, pause, cadence, cursors, past reviews and prospective reservations. The mode change itself starts zero jobs.
