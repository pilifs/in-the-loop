# Continuous Factory Export (`viewer_export`)

For the opt-in, offline session comparison, see the
[pinned history readers](../factory/session-readers.md#reader-compatibility).
That exercise keeps the records and audit in memory.

Independently restartable factory exporter for the `in-the-loop` viewer pipeline (`stream="in-the-loop"`, `schema="in-the-loop@2"`, envelope `v=1`).

The exporter owns the durable transfer from local factory facts (commit-writer journal/ledger, confirmed `develop` checkpoints, watcher queue/landings, public trace resolution, withdrawal fences, and nonblocking agent-loop events) into atomic local **ready batches** under `<outbox>/<epoch>/ready/<lane>/<batchId>/`. It reads the operational writer ledger without modifying it. In the isolated guarded rehearsal, the trusted release component records delivery receipts in that ledger. The exporter never writes repository commits, never touches Cloudflare credentials, and never blocks a proof, commit, queue handoff, or checkpoint.

## Disclosure rehearsal

The production switch is off. Rehearse only against an isolated writer and local destinations with ephemeral custody. Use a fresh epoch, state directory and outbox. Keep the private staging directory next to the outbox on the same filesystem and give the collector access only to ready batches for that epoch.

- In a protected repository `viewer_export/disclosure.py` uses the authorized projection for all record types. The source SHA is the last verified public checkpoint. The release generation and projected commit stay in the private index. A newly eligible case can appear before its Git links. Another update enables them once the public checkpoint contains the evidence. A withdrawal triggers a new inventory diff, including deletions. Previously delivered bytes cannot be recalled.
- Public coverage describes the authorized scope alone. Private writer records, raw runtime observations and unprojected watcher files supply no public rows. The private snapshot inventory records input coverage and diagnostics. A separate release obligation in the writer tracks the excluded work. Rebuild an old seed under the current selection before reusing it.
- In `serve`, the records worker checks the ledger for a new projection, checkpoint or trace decision during its ordinary wait. A projection triggers a fresh diff at the same public pin. Only the trusted renderer can authorize new records. The final rename checks the exact signed bytes and destination while the decision is fenced. Restart compares a completed rename with the stored bytes. An interrupted private reservation that never reached the outbox is undone before rendering again.
- Live output consists of neutral minute-level activity and idle heartbeats. Protection takes precedence over enrolled text. It applies before the local datagram and fallback spool as well as before public sequencing. An inactive release component leaves this independent lane available.
- `viewer_export.disclosure.rehearsal(root, repo, phase=...)` exercises both lanes and checks a clean private seed against the incremental state. Use one private `root` across calls inside the publication guard's local rehearsal. Supply `domain`, `review` and `None` for running, checking and idle. No production signing capability is installed.

## Ownership boundaries

The commands below keep their original paths. The old schema directory is a relative link to the bundle beside the exporter.
An exporter already running can still load its first schema after an update. The operator controls when it restarts.
The snapshot reader checks implementation bytes. A change to the layout table or snapshot launcher invalidates a saved resume key.

- **Exporter (`build/publication/viewer/viewer_export/`)**: pinned `in-the-loop@2` wire schemas, current-format normalization, event selection, both lane sequencers (`records` and `live`), local privacy/redaction checks, atomic outbox publication, destination receipt reconciliation, and garbage collection.
- **Initial import (`build/publication/viewer/viewer_snapshot/`, Agent C)**: historical layout decoding, full historical inventory, and the two-file private seed (`seed.json` + `rows.ndjson`). C may import this package's shared current-format reader interface (`SourceInputs`, `read_pinned_rows`, `read_pinned_bundle`).
- **Viewer (`in-the-loop-viewer`, Agent B)**: authoritative schema publication, collector transport, destination receipts (`receipts/<destination>/<lane>/<batchId>.json`), ingest, compiler, and site.

## Storage layout (outside both repositories)

Keep both the private state root and the outbox root outside the checkout and outside `<git-common-dir>/itl-writer-v1/` (the writer backup tree). Choose a dedicated outbox and state directory for each environment. The first sequencer binds the
outbox epoch to its environment and state directory in a private `.state-owner` marker. Pointing another
environment at that epoch is an error. Keep the marker when moving or backing up data. Use a new epoch
for a new history.

- **State store** (`--state-root`, default `$XDG_STATE_HOME/in-the-loop/viewer-export`):
  - `<state-root>/<env>/<epoch>/records.sqlite` + `records.lock`
  - `<state-root>/<env>/<epoch>/live.sqlite` + `live.lock`
  - Each lane has its own SQLite database and exclusive nonblocking `flock`, ensuring at most one active sequencer per lane and making it impossible for a live write to overwrite the records cursor.
- **Atomic outbox** (`--outbox`, default `$XDG_DATA_HOME/in-the-loop/viewer-outbox`):
  - `R = <outbox>/<epoch>`
  - `R/ready/<lane>/<batchId>/manifest.json` + `segments/<lane>/<type>/<from:09d>-<to:09d>.ndjson`
  - `R/.staging/<lane>/...` (sibling staging directory on the same filesystem for atomic `rename`)
  - `R/receipts/<destination>/<lane>/<batchId>.json` (written by B, read-only for A)

## Commands

All commands accept `--root DIR`, `--outbox DIR`, `--state-root DIR`, `--env SLUG`, `--epoch HEX32`, `--destination SLUG` (repeatable), `--watcher-root DIR`, `--dry-run`, and `--json`. A `--dry-run` produces zero externally visible work and mutates no persistent state.

```bash
# 1. Verify and adopt C's private seed (idempotent on same seed+epoch; conflict on different seed)
python3 llm-dlc/tools/viewer_export.py init \
  --seed /path/to/private-seed \
  --root /path/to/in-the-loop \
  --outbox ~/.local/share/in-the-loop/viewer-outbox \
  --state-root ~/.local/state/in-the-loop/viewer-export \
  --env dev \
  --destination dev \
  --json

# 2. Run one bounded incremental cycle (records, live, or both)
python3 llm-dlc/tools/viewer_export.py once \
  --root /path/to/in-the-loop \
  --outbox ~/.local/share/in-the-loop/viewer-outbox \
  --state-root ~/.local/state/in-the-loop/viewer-export \
  --env dev \
  --epoch <32-hex-epoch> \
  --lane both \
  --json

# 3. Run continuously with independent records and live loops (SIGINT/SIGTERM shuts down cleanly)
python3 llm-dlc/tools/viewer_export.py serve \
  --root /path/to/in-the-loop \
  --outbox ~/.local/share/in-the-loop/viewer-outbox \
  --state-root ~/.local/state/in-the-loop/viewer-export \
  --env dev \
  --epoch <32-hex-epoch> \
  --destination dev \
  --records-interval 5 \
  --live-interval 2 \
  --live-socket ~/.local/state/in-the-loop/viewer-export/dev/live.sock

# 4. Inspect redacted status (cursor lag, pending ages, spool bytes, drops, conflicts)
python3 llm-dlc/tools/viewer_export.py status \
  --root /path/to/in-the-loop \
  --outbox ~/.local/share/in-the-loop/viewer-outbox \
  --state-root ~/.local/state/in-the-loop/viewer-export \
  --env dev \
  --epoch <32-hex-epoch> \
  --destination dev \
  --json

# 5. Ingest B's destination receipts and run retention-aware garbage collection
python3 llm-dlc/tools/viewer_export.py reconcile \
  --root /path/to/in-the-loop \
  --outbox ~/.local/share/in-the-loop/viewer-outbox \
  --state-root ~/.local/state/in-the-loop/viewer-export \
  --env dev \
  --epoch <32-hex-epoch> \
  --destination dev \
  --retention-seconds 3600 \
  --json

# 6. Audit local stores, ready batches, digests, schemas, and privacy invariants
python3 llm-dlc/tools/viewer_export.py check \
  --root /path/to/in-the-loop \
  --outbox ~/.local/share/in-the-loop/viewer-outbox \
  --state-root ~/.local/state/in-the-loop/viewer-export \
  --env dev \
  --epoch <32-hex-epoch> \
  --json
```

### Publication and recovery

- An incomplete seed stays private. Verify the missing coverage before repeating the same init with
  `--coverage-decision FILE`. An offline seed (`resume=null`) still needs a verified anchor.
  Neither startup nor recovery moves blocked snapshots into `ready`.
- The exporter only sends selected queue configuration labels. Prompt overrides, arbitrary settings and
  operator comments stay private. An unreadable queue or one without an explicit inventory leaves the
  last good rows in place. The archive URL requires a verified public representation, including any reseal.
- The optional `case.lifecycle` v1 projection uses the same `brief_lifecycle.py` reader as local
  intake detail. Upgrade the viewer's v2 schema bundle before switching the producer. Older
  cases without lifecycle evidence remain readable. Pending admissions leave the last valid case
  and brief rows intact. Only accepted documents and legacy public brief paths can supply prose.
  The reader strips generated attachment sections and durable metadata. Inbox files, attachment
  contents, private guidance, prompt text and session bindings stay out of this projection.
- A stage carries its journal or queue source. Each phase attempt retains its run and observed legs.
  The execution labels distinguish recorded settings from configured fallbacks. A missing leg has
  no invented start, end or cost. A journal timestamp, where present, marks a queue step. Only
  attributable `turnUsd` values contribute cost, and only measured `jobWaitSeconds` contribute
  waiting time. Shared session totals and gaps between legs never contribute. Partial cost,
  history and unknown values remain explicit. The manual count covers recorded watcher actions.
- The private cut freezes selected fields from `watch.json` and complete `turns.jsonl` lines for
  referenced runs, with source watermarks. A running exporter compares file identities and reopens
  changed evidence only. A fresh process or full audit rebuilds its private index. No commit or
  dispatch path has to scan watcher evidence.
- Each worker has a separate thread, connection, lock and retry timer. You can still run either with
  `--lane records` or `--lane live`. A records failure leaves live progress independent.
- `once --json` reports the records work counts, including session reads, changed fences and full scans.
  Unchanged inputs skip extraction. The first records cycle builds the usage and withdrawal indexes.
  `serve` audits the pinned inventory hourly. Set `--full-scan-interval 0` for manual audits only.
- On conflicting receipts preserve the batch and both sets of evidence. Resolve the collector's discrepancy
  before resuming. Collection requires matching receipts for every destination and elapsed retention.
  Repeating init after collection never recreates the reclaimed bytes.
- After a ledger restore, verify the selected branch and receipts. Run
  `reconcile --reanchor --full-scan` with the same root, environment, state directory, outbox and epoch.
  Recovery requires an active reconciled writer and a confirmed checkpoint covering the old source.
  A successful rebuild commits the new cursor and source pin together. A failed rebuild leaves the old
  cursor in place. A divergent history requires investigation before choosing a new seed and epoch.

### Finding assessments

The records lane reads the checkpoint's published comparisons, VF-065 citations and immutable
[review decisions](../verification/review-candidates.json). A register citation records history.
Legacy classifications remain pending evidence review. Each side's receipt resolves from the
owning assessment unless it already names a repository path. The reader checks the resulting
path against regular files at the pin and omits a missing link.

The optional `issue.assessment` v1 field is **off by default**. Upgrade the viewer validator,
compiler, server and client and verify identical v2 digest inventories before enabling it.
Use `--finding-assessments` consistently on snapshot inventory, build, comparison, migration
and verification, then on exporter init, once, serve and full reconciliation. The Python
interface accepts `finding_assessments=True` on `SourceInputs` and `RecordsEngine`.
A seed containing assessments requires the flag on adoption. Changing this option refreshes the
issue inventory on the next records cycle even when the public pin stays the same. For rollback,
disable emission first, finish any retained batches on compatible readers, then select a compatible
dataset with current withdrawals applied.

The exporter retains each RC as a witness. Count distinct primary IDs of eligible external
assessments. Internal mismatches and questions have their own sections. Explicit private and
withdrawn decisions suppress the row and its aliases. Public coverage describes visible rows.
The local worklist also includes withheld decisions. Legacy pending rows retain public Git evidence
references but omit the proposed diagnosis and observed values. No private draft, investigation
notes or raw archive links enter an assessment. Only explicitly identified discovery or
confirmation sessions with verified public representations may be linked through the viewer's
withdrawal-aware resolver. The records cursor stores the dependent evidence paths and session IDs
alongside the batch. A checkpoint affecting only a bound control, upstream report or register
citation refreshes the issue. A publication or withdrawal of a linked session refreshes it even
without a new checkpoint.

### Shutdown and recovery

- `serve` traps `SIGINT` and `SIGTERM`, finishes the current short step, closes the optional Unix datagram socket, releases both lane locks, and exits cleanly.
- If killed mid-batch between SQLite commit and atomic rename, the next `once`, `serve`, or `reconcile` automatically materializes the exact persisted bytes into `R/ready/<lane>/<batchId>/` (or verifies an already-renamed directory by SHA-256 digest).

## Shared reader interface (for Agent C)

```python
from pathlib import Path
from viewer_export.readers import SourceInputs, read_pinned_rows, read_pinned_bundle

inputs = SourceInputs(
    repo_root=Path("/path/to/in-the-loop"),
    git_sha="<40-hex-confirmed-public-sha>",
    watcher_root=Path("/path/to/in-the-loop"),
    state_root=Path("~/.local/state/llm-traces").expanduser(),
    originals_home=Path("~/.local/share/in-the-loop/originals").expanduser(),
)
for row in read_pinned_rows(inputs):
    # row == {"type": str, "key": str, "data": dict}
    # Sorted by (type, key) in UTF-8 byte order; v2 validated and redacted; dev-only fields omitted.
    ...
```

## Nonblocking live channel and enrolled text mode

`llm-dlc/tools/loop-common.sh` mirrors normalized `stream-json` events before console formatting when either `ITL_VIEWER_LIVE_SOCKET` (Unix `SOCK_DGRAM`) or `ITL_VIEWER_LIVE_SPOOL` (bounded NDJSON file) is set in the loop environment. `llm-dlc/tools/feature-loop.sh` strips `ITL_VIEWER_LIVE_*` from the agent subprocess environment. A missing, slow, or full relay drops events immediately without stalling the loop.

- **Default (`text_mode=disabled`)**: emits only allowlisted tool categories (`read`, `search`, `edit`, `shell`, `test`, `proof`, `git`, `web`, `agent`, `task`, `other`), lifecycle markers, and `arg: null`. No free-form agent or user text, no commands, no tool parameters, no stdout, no private reasoning, and no host paths leave the factory.
- **Enrolled (`--allow-live-text` / `ITL_VIEWER_LIVE_TEXT=enrolled`)**: keep disabled until B's pause-and-purge test passes. Applies factory redaction to complete replies and explicitly approved task text before clipping, and suppresses uncertain text.

The controller supplies the launch identity for each leg, even when sessions are reused. If both
transports are configured, a successful socket send completes delivery to the relay. Only a failed
send uses the fallback. Use a dedicated spool file and one live reader per environment. The publisher
records consumption in the live transaction, then rotates a fully consumed mirror file. A full queue
or unreachable relay can lose live events. It cannot hold up the producer waiting for disk I/O.
The mirror filters complete enrolled text with factory rules before clipping and before either
transport. Keep enrollment off until the viewer's pause and purge exercise passes.

## Coverage and rehearsal

The inaugural release requires complete coverage. Serve only the records lane until the
separate live acceptance and purge checks pass. Leave text disabled. Use a distinct state
root, outbox and epoch per destination. Check the stored destinations before starting.
Pass `--destination dev --retention-seconds 86400` to both serve and reconcile during a
rehearsal. Freeze a private copy of the chain before collection. The collector latches a
.recovery-required marker in the affected receipt directory on destination regression. Both
receipt reconciliation and GC check the marker. Stop both lane processes and independently
verify the restored receipt and sequence before moving it aside and re-anchoring. A destination behind a
receipt needs explicit recovery and a fresh audit before reclaiming anything.

| Feature and owner | Key and evidence from the first v2 cut | Retry and recovery |
|---|---|---|
| Queue operator | Entry name, validated watcher sample and its compatible journal | On changed queue or journal, replay ordered transitions and separate assembly records. Hide disputed history and hold public promotion on disagreement. |
| Brief author | Case name and matching path in the public tree | Keep a pending case without text until its document arrives at a checkpoint. Check renames and unexpected omissions. |
| Metrics renderer | Session ID, log digest and redaction policy | Revisit affected IDs on confirmed projections and full audits. Keep the previous coherent pair while pending. Withhold new numbers. Withdrawals override previous URLs. |
| Editorial owner | Page and slot, required text and references from the versioned policy | Recheck copy and referenced changes at checkpoints. Keep the prior generation on failure. Optional slot removal needs its key in the copy file's retired array. |

The job reader accepts a v2 collector receipt that arrives before its standalone job file
only when the pinned index names that receipt and source, and the embedded spec matches the
job identity, path and digest. The private inventory lists these under embeddedSpecs. A later
disagreement with a standalone file quarantines the job. An index alone supplies no status.

Earlier history can be backfilled only from pinned evidence. The initial copy is demonstration
text for the private rehearsal. The mirrored policy in `llm-dlc/site/policy.json` comes from
the viewer compiler. The producer and consumer must agree before publication.

The private store reports new, still open, resolved and regressed exceptions. A coverage-only
change waits for the next real records batch and all destination receipts. No empty or dummy
batch is emitted. Immediate standalone status delivery and public partial activation remain
disabled. The viewer expires stale observations. For a dev-only incomplete rehearsal a
`--coverage-decision FILE` must specify policy `viewer-dev/1`, seedId, owner, UTC expires,
limitations mapping every omitted scope to its exact coverage and behavior mapping each to
`hide`. Only brief, session and usage-day may be omitted. The confirmed checkpoint, writer
and epoch must agree. No decision turns incomplete coverage into complete coverage.
