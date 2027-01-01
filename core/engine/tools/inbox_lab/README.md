# Recording observations through a project inbox

**Use disposable Linux worktrees only.** The `inbox-lab` feature is off by default.
It exercises the write path in a separate shadow stream. It never installs hooks, grants permissions,
publishes evidence, dispatches effects or appends to the normal checkout and shared histories.
The [engine API](../../README.md#share-a-sync-across-independent-groups) is available with the journal feature alone.

## Run the fixture

Use an unprivileged account with Linux `openat2`, procfs, Rust 1.89+, Git, Python 3.11+, SQLite and a C compiler.
The harness creates temporary Git repositories, test-only consent and isolated XDG state.
Never run the fixture enrollment procedure against real user state. From the repository root with cached dependencies, run

```sh
export TMPDIR="$HOME/.cache/in-the-loop/inbox-lab"
mkdir -p "$TMPDIR"
cargo test --locked --offline --manifest-path core/engine/Cargo.toml --workspace
cargo test --locked --offline --manifest-path core/engine/Cargo.toml --workspace --features itl/inbox-lab
cargo build --locked --offline --manifest-path core/engine/Cargo.toml -p itl --features inbox-lab
export ITL_LAB_BIN="$PWD/core/engine/target/debug/itl"
python3 -B -m unittest discover -s core/engine/tools/inbox_lab -v
```

Without `ITL_LAB_BIN`, only the standalone projection tests run. The [two-worktree exercise](test_worktrees.py)
starts a tool, stops recording, resumes the session, captures a finish and kills the new recorder immediately after
witness sync. It checks a prior detached view, a cache rebuild, a second worktree and loss of a buffered lane suffix.
This shows delivery and session order. The reduced rows cannot prove which launch a late finish belongs to.

## Commands and trust

Run `itl inbox-lab --help` with the feature-enabled executable. The host supplies a trusted binary, environment
and private state. Each worktree needs explicit enrollment and an existing repository consent switch.
Capture needs read access to consent, registration and their ancestors, and write access only to the project lanes.

| Command under `itl inbox-lab` | Result |
|---|---|
| `init` | Require Git to ignore the untracked inbox and each lane. Create a fresh private registration and 32 owner-only files in `.itl/runtime/inbox-v1/`. Refuse existing files. |
| `capture CLIENT [--strict]` | Parse one hook through the existing adapter. Report Ignored, Queued or Staged. Consent, environment opt-out and managed capture suppression apply. A nonzero exit leaves the outcome unknown. |
| `hook CLIENT` | Use the same default policy, drain stdin and return silently even on capture failure. A successful exit only tells the client it can continue. |
| `record` | Poll with a 2–32 ms backoff. After five idle seconds withdraw health and drain once more. Allow a busy lane up to one second to clear before reporting an error. |
| `drain` | Drain once. Report a busy or damaged lane and exit nonzero after letting the other lanes progress. |
| `bulk` | Hold the owner and read one LF-terminated JSON array per request on trusted stdin, up to 1 MiB and 1,024 rows. Emit the current head after each successful batch. Retry with the same IDs. |
| `export` | Verify, detach and emit the covered head and one observation per logical offset. Cold opens can reconcile private writes and refresh the witness. Exports never drain lanes. |
| `export --after NEXT SHA256` | Require the exact preceding offset and digest in this stream. Emit up to 4,096 successor rows with their covering head. At the tip return an empty page at the same head. |

`CLIENT` is `claude`, `codex` or `agy`. The five wire keys are `id` (64 lowercase hex digits),
`session` (32 lowercase hex digits), `client`, `kind` and `at_ms` (nonnegative signed 64-bit range).
[Observation](../../local/src/inbox.rs) fixes the allowed client and event pairs.
A repeated ID must match the session, client and kind. The first arrival time wins.
Unkeyed calls get fresh IDs, so two identical independent deliveries cannot always be reconciled.
No raw hook messages, paths, commands or tool output belong here. Anyone able to write the project can fabricate a row.
Both transports carry untrusted observations in this pilot. Keep privileged requests out of the stream.

## Where a write can stop

1. [Capture](../../cli/src/events/hooks/lab.rs) hashes the occurrence key. [The lane writer](../../local/src/inbox/lanes.rs)
   checks the pinned file and one previous frame under a cooperative lock with a 100 ms contention budget.
   Disk operations can take longer. Each frame binds the epoch, lane, byte offset, previous digest and bounded JSON.
   Queued means a complete buffered write. Staged requires a successful lane data sync. Explicit strict capture,
   turn or session endings and missing, unlocked, stale or future health select staging. A machine failure can lose
   buffered bytes. Health is advisory and the two-second threshold gives no loss bound.
   The producer samples health after writing the frame, while holding the lane lock. A retiring recorder
   either sees the frame, encounters the lock and retries, or has already withdrawn health and the producer stages.
   Strict writes retain the lock through sync. An I/O error leaves that submission uncertain. A later Staged
   receipt covers only its own submission and cannot settle an earlier failed sync.
2. [The recorder](../../local/src/inbox/recorder.rs) verifies each consumed lane prefix on startup, takes a short lock
   for an upper bound and validates private copies of subsequent frames. It processes at most 32 per lane per pass.
   Before refreshing health every half second and on retirement it rechecks the registered names.
   Open descriptors alone would keep pointing at moved files. A shorter, changed or torn lane stops at the gap. A changed Linux boot blocks new captures while allowing inspection
   and drain. Keep every lane for reconciliation. There is no automatic repair or recycling.
3. The owner checks both private boundaries even on a duplicate. One new observation gives one canonical v1 group.
   After validating the whole batch the engine supplies the exact proposed final head and byte end.
   The recorder writes one bounded, checksummed proposal to `proposal-v1`, binding the prior witness and changed lane
   positions. It then syncs the journal body, appends the proposal to [the witness](../../local/src/inbox/witness.rs)
   and syncs that file. Only then can a reply escape. An exact redelivery can move only the cursor, with a witness sync.
4. [Recovery](../../local/src/inbox/recovery.rs) holds the stream lock. It verifies the complete witness chain and journal.
   Cold open republishes the checked witness on a fresh inode and syncs its directory. A failed sync can leave readable
   data in cache. Resyncing the same bytes without rewriting them cannot establish durability.

| Private state on reopen | Action |
|---|---|
| Exact body and witness | Verify all history. Ignore a leftover proposal. A retry checks the original occurrence. |
| Body ahead by exactly one proposed batch | Independently verify the old prefix and complete successor, including decisions and unique identities. Rewrite, sync and read back the exact suffix before publishing its witness. |
| Torn or extra body, lost or stale proposal for an outstanding suffix, damaged witness or confirmed prefix | Stop without truncation or reinitialization. Preserve the private directory and project lanes. A valid subset of a multi-group batch cannot earn a reply. |

The separate proposal is buffered to keep two ordered private syncs on a healthy batch. It may be absent after
a machine crash. It has no authority by itself. Coordinated rollback of the journal and witness needs an independent
head or verified backup to detect. [Fault tests](test_sync.py) exercise process kills, failed file and directory syncs,
disk exhaustion and [simulated disk images](../power_cut.py) after each batch write and sync. They do not qualify
a physical storage stack.

## Update a disposable view

An export starts with `format` equal to `itl-shadow/v1`, `stream`, `next` and `sha256`.
Pages use `itl-shadow-page/v1` and add `after` with the previous `next` and `sha256`.
Use only the complete output of a successful trusted command. Never open a project-supplied database.
Run `python3 core/engine/tools/inbox_lab/projection.py PRIVATE_CACHE_DIRECTORY < verified-export.jsonl`
with an existing owner-only directory outside all worktrees. For incremental updates use
[the Python interface](projection.py) as in [the CLI test](test_cli.py).

```python
from io import BytesIO
import projection

# invoke runs the trusted binary in the enrolled fixture and checks its exit.
path, head = projection.rebuild(cache, BytesIO(invoke("export")))
with projection.open_index(path, head) as db:
    while True:
        page = invoke("export", "--after", str(head.next), head.sha256)
        updated = projection.catch_up(db, head, BytesIO(page))
        if updated == head:
            break
        head = updated
```

The SQLite WAL NORMAL consumer stores two WITHOUT ROWID maps for delivery and session lookups.
Each transaction advances both maps and their coverage together. Schema v3 checks the ordered keys and offsets
on rebuild and reopen. A warm connection watches for changes outside the consumer. Replace stale, older or suspect
generations from a verified full export. No cache entry, missing entry or matching marker authorizes an action.
These pages cover logical rows only. Receipt-only cursor progress belongs to the private witness.

## Measurements and next steps

Use a [measurement job](../../../../jobs/README.md#a-job-of-the-second-format) for release measurements.
Build with the same feature and `--release`, set `ITL_LAB_BIN` to the absolute release binary and use a local disk.
The storage probe also needs the Zstandard CLI.

- [bench.py](bench.py) computes the expected occurrence roster before launch, tests one and 32 parents with fresh
  and 56k histories, and compares receipts and replay. Use `--hot-session` for a single busy lane,
  `--launcher thread` for a single Python parent or `--depth 100000` to change the history size.
  Capture percentiles include process start through exit. Opt-out controls run before recorder startup so they
  cannot consume its idle budget. Cold readiness and verified export are separate. The JSON report distinguishes
  lane lock deadlines (`Busy`) from process timeouts and other errors. Check refusals alongside missing, duplicate,
  unexpected and mismatched receipts. A failed comparison writes the report and exits nonzero.
  Before changing strict lock scope, check 32-parent same-session results and repeat the power-cut tests.
- [pipeline.py](pipeline.py) measures the trusted pipe through the last SQLite transaction with eight batches of
  backpressure. Only this unique-ID fixture can infer new rows from the submitted request and reply count.
  It checks every offset against replay and a fresh rebuild. Whole-file compression checks exact decompression.
  It omits pack directories, manifests, backups and random access. Sampled file sizes can miss transient peaks.
- `python3 -B core/engine/tools/inbox_lab/test_projection.py --benchmark` isolates index rebuild and warm transactions.

The handoff starts from the 23 December 2026 foundation patch for `bd6ca7279024`, adapted to the newer checkout.
Use the following boundaries for independent follow-up work.

| Area | Next evidence needed before live use |
|---|---|
| Restart and retention | Replace the full cold replay, witness copy and in-memory identity map with verified checkpoints and a bounded suffix. The pilot caps one segment at 500,000 rows and each lane at 8 MiB. Test rotation, shorter generations and interrupted cleanup. |
| Checkout semantics | Add safe typed facts and compare every real launch, late finish, gap, caller, outcome and pinned pick with the legacy reducer. Keep reported observations separate from trusted identities. Start with the [Archive control](../../standard/tests/observations.rs). |
| Shared work | Extend the [Entries control](../../work/tests/rules.rs) through request validation and restart. Preserve no-op, generation and lease semantics. Keep factory policy in Python. |
| Service and views | One of record, drain, bulk or export currently holds the owner. Test a supervised owner across worktrees, mixed traffic, idle eviction, bounded lag and rebuild without SQLite. A page bounds transfer and update size. Every export still opens and verifies all history. |
| Custody and rollout | Verify self-contained packs, restore to an empty host, test actual provider permissions, old binaries and rollback. Keep installation, shared initialization, production migration and publication behind explicit owner approval. |
