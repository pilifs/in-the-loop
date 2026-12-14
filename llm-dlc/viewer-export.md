# Continuous Factory Export (`viewer_export`)

Read-only, independently restartable factory exporter for the `in-the-loop` viewer pipeline (`stream="in-the-loop"`, `schema="in-the-loop@2"`, envelope `v=1`).

The exporter owns the durable transfer from local factory facts (commit-writer journal/ledger, confirmed `develop` checkpoints, watcher queue/landings, public trace resolution, withdrawal fences, and nonblocking agent-loop events) into atomic local **ready batches** under `<outbox>/<epoch>/ready/<lane>/<batchId>/`. It never writes repository commits, never modifies the commit-writer ledger, never touches Cloudflare credentials, and never blocks a proof, commit, queue handoff, or checkpoint.

## Ownership boundaries

- **Exporter (`llm-dlc/tools/viewer_export/`)**: pinned `in-the-loop@2` wire schemas, current-format normalization, event selection, both lane sequencers (`records` and `live`), local privacy/redaction checks, atomic outbox publication, destination receipt reconciliation, and garbage collection.
- **Initial import (`llm-dlc/tools/viewer_snapshot/`, Agent C)**: historical layout decoding, full historical inventory, and the two-file private seed (`seed.json` + `rows.ndjson`). C may import this package's shared current-format reader interface (`SourceInputs`, `read_pinned_rows`, `read_pinned_bundle`).
- **Viewer (`in-the-loop-viewer`, Agent B)**: authoritative schema publication, collector transport, destination receipts (`receipts/<destination>/<lane>/<batchId>.json`), ingest, compiler, and site.

## Storage layout (outside both repositories)

Keep both the private state root and the outbox root outside the checkout and outside `<git-common-dir>/itl-writer-v1/` (the writer backup tree). Separate directories per environment (`--env`).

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
  --destination dev-r2 \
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
  --destination dev-r2 \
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
  --destination dev-r2 \
  --json

# 5. Ingest B's destination receipts and run retention-aware garbage collection
python3 llm-dlc/tools/viewer_export.py reconcile \
  --root /path/to/in-the-loop \
  --outbox ~/.local/share/in-the-loop/viewer-outbox \
  --state-root ~/.local/state/in-the-loop/viewer-export \
  --env dev \
  --epoch <32-hex-epoch> \
  --destination dev-r2 \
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

### Shutdown and recovery

- `serve` traps `SIGINT` and `SIGTERM`, finishes the current short step, closes the optional Unix datagram socket, releases both lane locks, and exits cleanly.
- If killed mid-batch between SQLite commit and atomic rename, the next `once`, `serve`, or `reconcile` automatically materializes the exact persisted bytes into `R/ready/<lane>/<batchId>/` (or verifies an already-renamed directory by SHA-256 digest).
- If the writer authority was restored, reinitialized, or diverged from the stored baseline/journal/ledger anchor, the records lane pauses automatically (`status` reports `pausedReason` and `conflictingIdentities`). After verifying the authority, resume with `reconcile --reanchor --full-scan`.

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
