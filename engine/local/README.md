# Read or extend the private history

`itl-local` implements the local recording convention on top of [standard observations](../standard/README.md) and the [engine journal](../src/journal.rs).
It has no CLI or provider dependency. Use it from a separate Rust program with the same local permissions.

- `Store::read(root)` verifies a worktree's history and exposes `view()` without creating files.
- `Store::offline(directory)` opens an existing recording using the directory name as stream ID.
- `Store::save_simulation(directory, recording)` saves a synthetic in-memory journal under a trusted parent. The new directory name must match its stream. A partial export can remain on interruption. The [demo](../cli/README.md#try-a-review-in-your-browser) reads the saved archive back through the ordinary offline reader.
- `Store::snapshot(root, destination, expected)` returns the private copy's directory and journal head. Pass `Some(head)` to require that exact current head, or `None` to take the latest one.
- `Store::read_history(root)` and `Store::offline_history(directory)` release the shared lock after capture, then verify the archive in one pass without building the default view. Start here for a custom projection.
- `Store::read_with_history(root)` and `Store::offline_with_history(directory)` preserve the verified groups alongside the pinned view. Use `store.attachments_in(topic, start..end)` to read one interval from the ordered extension index.
- Drop the store or use `let reader = store.detach()?;` before sending results to a slow reader. A detached reader keeps the verified index and checks each payload on access. It closes the captured journal file and cannot recheck the journal or append. Detaching again is harmless. Keep the store directory in place throughout the read. A writer cannot detach.
- `Store::read_at(root, Some(revision))` and `Store::offline_at(directory, Some(revision))` return a read-only view and history at one exact group boundary. The full journal must verify through the current tip. Only the selected prefix enters the view and its attachment index. Pass `None` for the current head.
- `store.history()` verifies the same open file again through its captured physical end, then returns the same selected history. Reopen the store to check the latest journal and tip.
- `Store::writer(root)` serializes local appends. Pass a canonical Git worktree root. Create record IDs with `fresh()`. Use `append` once per group and release the handle before executing external work.
- `store.append_with_head(rows)` also returns the committed head. Before recording a completion the CLI finds that exact boundary in the verified history. Other commands can append while the child runs. Repeating the start row on a different prefix or omitting its dependency declarations cannot substitute for the original group.
- `Store::writer_with_history(root)` also returns the checked archive used to build the writer's view, or `None` before the first recording. A writer can inspect the original groups without another scan. Its append still rechecks the on-disk history.

The [failure counter](examples/failures.rs) consumes the same recording as the CLI.
From the observed project, with `ENGINE` set to the absolute path of this workspace, run

```sh
cargo run --locked --manifest-path "$ENGINE/Cargo.toml" -p itl-local --example failures -- "$(itl path)"
```

## Storage contract

Local files live under `$XDG_STATE_HOME/itl` or `$HOME/.local/state/itl`.
The directory name hashes the canonical worktree path and the device and inode of its `.git` entry.
Moving the worktree, recreating it or using a linked worktree can give it a different history. Retain the original directory for offline replay.
The path check rejects relative paths, symlinks and placement in the observed project.
Use a trusted local state home. The product folders and files must belong to the caller with owner-only permissions.

Live readers, offline readers and snapshot exports take the directory lock
shared while they capture the clean tip, open file and physical byte length
together. Appends and recovery need exclusive access. Each writer first locks a private empty
`writer.lock` file exclusively while waiting for the directory. This lets
current readers finish and pauses incoming readers. A reader takes the file
lock shared and keeps it while waiting for an active writer to finish.
That lets waiting readers enter together before another writer acquires
the file lock. Both kinds of caller release the file lock as soon as they
get the directory lock. The two locks share one wait budget: two seconds,
or 30 for a `Store::patient_writer`, which records what cannot be recorded later.
Polling does not guarantee arrival order. Release views promptly.

Readers release the directory lock before verification. Each read has
its own offset and stops at the captured length. Later appends cannot
enter that view. A short read, extra bytes present at capture or a
corrupt frame after a requested revision still fail verification.
An unfinished append requires writer recovery before a reader can open.

A report can close its journal file after indexing and still check
private attachments against their committed digests. Keep the directory
and its attachments in place until the command finishes.

Only writers create `writer.lock`. Never remove it while the store is in use.
Closing the handle or exiting releases the lock. Snapshots omit the file and
readers can still open an older history without creating anything. The
directory lock protects the journal across versions. Older readers ignore
the waiting writer and may still delay an append.

Each new opener replays the archive. For an existing clean journal, the writer uses
[`LocalResume`](../src/journal.rs) to keep the verified owner and one digest per group
while checking the proposed observations. Before saving an intent it locks the journal
file, recomputes the header and frame checksums in order, checks them against the
original scan and requires the exact end of file. This second read needs no JSON
decoding or rule execution. The saved state lasts for this one append.
The local CLI optimizes for independent short commands. Keep a long-lived owner per partition for high rates.
A group is limited to 4,096 records and 8 MiB of encoded events.
The writer validates it against the view, syncs an intent with the prior head, appends a complete journal frame and atomically replaces the tip.
Only the next writer resolves a pending intent. It checks the exact prior head and batch, accepting the matching frame once or writing it if absent.
A committed observation cannot launch a child on recovery.
Run `echo '[]' | itl events append` in the original worktree to open that
writer without proposing any new observations. This works on an unborn branch.
Readers refuse pending intents. A torn frame, missing head (including an interrupted first initialization) or divergent tail stops automatic recording. Preserve both files for inspection.
A tip beside the journal detects mismatches between them. Rolling back both together requires an independently retained head to detect.

## The queue for agents

An agent waits while a [hook](../cli/README.md#record-the-agents-in-a-project) runs, so a hook only puts its event into the
`queue` folder of the worktree's history: one small file without a sync, about 1.5 ms with the shell that starts it.
The events enter the journal when a session starts, after each turn, after 200 of them and before a live view.
A view with `--at` or `--offline` leaves them alone.
Each file has a format number, so an older `itl` leaves alone what it would misread.
Each file is removed once its event is committed. A repeated event adds nothing, so a write can break off at any point.
If the history cannot be written, up to 10,000 events wait in the queue, and `itl agents` says why.

**A lost event leaves a mark.** The hook first creates its file empty, with the time, the client and the session in the name.
Until the event is in there, later events of that session wait. So no result passes its call, and no resume passes a
loss before it. Other sessions go on.

If there is no whole event after ten seconds, the next write records an `EventLost` and a gap in that invocation. The
disk or the queue can have been full, the message can break off or have more than 64 MiB, or the client ended the hook.
In a full queue the name gets the ending `.lost`, and the losses of a session in a row share one file.

There is no mark if the hook ends before it has read the project and the session, if not even an empty file can be
created, or if a power loss takes the file as well. A file that `itl` cannot read stays, and `itl agents` counts it.

**Before any serious release this write must get much cheaper.** It replays the whole history first,
about 6 ms per MB or 2 ms per 1,000 events, and each turn adds a payload file. The queue only moves that wait
from every tool call to the end of a turn, where it keeps growing.

The `agents` folder beside the histories has one file for each repository that is switched on. Its name hashes the
shared Git folder's path, device and inode, so a clone or a moved repository starts switched off.

For storage development, the [Linux shadow pilot](../tools/inbox_lab/README.md) exercises project-only capture,
a private Rust recorder and disposable SQLite lookups. Its reduced observations stay separate from this queue.
The installed hook, normal writer and shared work journal keep their existing contracts.

## Private copies

[Saving a snapshot](../cli/README.md#replay-privacy-and-removal) opens the journal
and captures its byte length and clean head together under the source lock.
The lock is released before writing any destination files. A writer can append
while the copy runs. The copy includes exactly the captured bytes, so a later
append stays out and any extra bytes already present fail verification.
An unfinished append blocks copying. A committed start without a completion stays incomplete.
The copy includes the event file, a clean tip and the verified private payloads referenced by local extension topics.
`Store::attachment` stages up to 1 MiB per payload as an owner-only file named by SHA-256.
A writer syncs the file before publishing the journal intent. Readers check the digest on access.
Writers leave committed payloads in place. Use `let record = store.stage_attachment(topic, bytes)?;`
to stage one payload and `record(id, cause)` for each record that shares it.
Application packs share the bytes across events. A set of invocation links
shares the same commit detail with a separate cause per step.
The verified copy's index selects the payloads to read.
Each referenced digest is checked and copied once. Keep the live store in
place until the command returns.
Unreferenced files from interrupted appends stay private and are skipped when copying. The destination must be an existing, trusted owner-only directory outside the project and the local product folders.
Keep the path stable while copying. Symlink components are refused.
Linux `RENAME_NOREPLACE` publishes the verified directory under its stream ID without overwriting a prior copy.
An interruption can leave a private staging directory. A failure syncing the destination after publication can leave a visible copy.
In either case use the stream ID and the separately retained head to check a published copy before relying on it.

The [product tests](../cli/tests/adoption.rs) exercise recovery, overlapping sessions, private state, removal and replay with no executable search path.
