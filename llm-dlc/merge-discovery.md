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
