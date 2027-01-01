# Read or extend the private history

`itl-local` implements the local recording convention on top of [standard observations](../standard/README.md) and the [engine journal](../src/journal.rs).
It has no CLI or provider dependency. Use it from a separate Rust program with the same local permissions.

- `Store::read(root)` verifies a worktree's history and exposes `view()` without creating files.
- `Store::offline(directory)` opens an existing recording using the directory name as stream ID.
- `Store::save_simulation(directory, recording)` saves a synthetic in-memory journal under a trusted parent. The new directory name must match its stream. A partial export can remain on interruption. The [demo](../cli/README.md#try-a-review-in-your-browser) reads the saved archive back through the ordinary offline reader.
- `upkeep::{upgrade, pack, free, check, state}` and the way back take the folder of a history, see `Store::location(root)`.
- `Store::snapshot(root, destination, expected)` returns the private copy's directory and journal head. Pass `Some(head)` to require that exact current head, or `None` to take the latest one.
- `Store::read_history(root)` and `Store::offline_history(directory)` release the shared lock after capture, then verify the archive in one pass without building the default view. Start here for a custom projection.
- `Store::read_with_history(root)` and `Store::offline_with_history(directory)` preserve the verified groups alongside the pinned view. Use `store.attachments_in(topic, start..end)` to read one interval from the ordered extension index.
- Drop the store or use `let reader = store.detach()?;` before sending results to a slow reader. A detached reader keeps the verified index and checks each payload on access. It closes the captured journal file and cannot recheck the journal or append. Detaching again is harmless. Keep the store directory in place throughout the read. A writer cannot detach.
- `Store::read_at(root, Some(revision))` and `Store::offline_at(directory, Some(revision))` return a read-only view and history at one exact group boundary. The full journal must verify through the current tip. Only the selected prefix enters the view and its attachment index. Pass `None` for the current head.
- `store.history()` verifies the same open file again through its captured physical end, then returns the same selected history. Reopen the store to check the latest journal and tip.
- `Lookup::writer(root)` opens the history to add to it and reads only what the new records name, so it takes the same time at any age. `Lookup::reader(root)` answers questions about single records and lists the groups after a known head. [What it checks](#what-a-write-checks) is less than a full read. Both follow the `Known` trait, as `Store` does.
- `Store::writer(root)` does the same after a full check of the history. Use it for what decides whether something may run.
  Both serialize local appends. Pass a canonical Git worktree root. Create record IDs with `fresh()`. Use `append` once per group and release the handle before executing external work.
- `Together::at(root)` adds together with other programs that [write at the same time](#many-programs-that-write-at-once).
- `store.append_with_head(rows)` also returns the committed head. Before recording a completion the CLI finds that exact boundary in the verified history. Other commands can append while the child runs. Repeating the start row on a different prefix or omitting its dependency declarations cannot substitute for the original group.
- `Store::writer_with_history(root)` also returns the checked archive used to build the writer's view, or `None` before the first recording. A writer can inspect the original groups without another scan. Its append still rechecks the on-disk history.

The [failure counter](examples/failures.rs) consumes the same recording as the CLI.
From the observed project, with `ENGINE` set to the absolute path of this workspace, run

```sh
cargo run --locked --manifest-path "$ENGINE/Cargo.toml" -p itl-local --example failures -- "$(itl path)"
```

## Commit provenance

One directory under `itl/provenance-v2` belongs to the common Git directory, keyed by its canonical path,
device, inode and creation time where available. The first local write registers the worktree stream there.
The [v2 reader](../cli/README.md#pin-and-replay-a-commit-report) also discovers older recordings in verified
Git worktrees on first use. A registration contains only the stream handle. It stays useful after the
worktree goes away while the original private journal remains. A separate clone gets its own registry.
An unregistered history of a removed worktree can only be read as an explicit offline copy.

An internal jj Git store has its own repository identity and private report receipts.
It registers no worktree through a query. Git recording in ordinary checkouts uses a private
hook manifest and a temporary slot per Git process to join the two notifications. Its journal
entries carry a dedicated Git cause. A public application event with the same name cannot
supply that cause. The Git index keeps just event positions and IDs for verified lookups.

The writer, Git, session and assertion indexes are disposable. Session rows pin positions and attachment references.
The reader can seek past a long interval of unrelated work without opening its payloads. The interval and
assertion indexes advance independently. A missing label can hide a withdrawal, so assertions from that
journal are withheld until the missing detail returns. Its recorded tool calls remain available. One sealed tip names immutable tables and the exact
source position they cover. A concurrent reader can apply a suffix in memory. A damaged checkpoint or
another chain requires rebuilding from the source. The writer rebuild reads at most 131,072 records
or 128 MiB and can fall back to a bounded recent suffix. Each local pass stops at 16,384 groups or the first group that brings the pass to 262,144
records per source. A larger backlog shows a gap until another read catches up. A warm read checks the
unchanged head and uses indexed rows. Tool lookups open only the needed event payloads.
The reader considers up to 4,096 registered sources, 10,000 queued names and 800 matching small files.
Keep the registry and private report receipts. Each receipt is an empty file named by the digest of the
canonical report before its digest field was added. Deleting it prevents replay of that report.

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
or 30 for a `Store::patient_writer`, which records what cannot be recorded later, and for snapshots and `itl history`.
They look again after a quarter of a millisecond at first and later every four, so there is no arrival order. Among 48
programs that write without a pause, a reader waited 0.3 seconds in the middle and up to two. Release views promptly.

Readers release the directory lock before verification. Each read has
its own offset and stops at the captured length. Later appends cannot
enter that view. A short read, extra bytes present at capture or a
corrupt frame after a requested revision still fail verification.
If the last append was interrupted, a reader of a live history first [finishes it](#an-interrupted-append).

A report can close its journal file after indexing and still check
private attachments against their committed digests. Keep the directory
and its attachments in place until the command finishes.

Only writers create `writer.lock`. Never remove it while the store is in use.
Closing the handle or exiting releases the lock. Snapshots omit the file and
readers can still open an older history without creating anything. The
directory lock protects the journal across versions. Older readers ignore
the waiting writer and may still delay an append.

A group is limited to 4,096 records and 8 MiB of encoded events. The writer validates it against the history before
it touches a file. Then it

1. syncs each new payload and gives it its name
2. syncs the tip with the prior head and the whole group as an intent, and then the folder with all these names
3. writes the group's frame at the end of `events` and syncs it
4. syncs a tip with the new head and gives it its name.

The last name is not synced. If a power cut takes it back, the intent is there again together with the whole group.
Before the first group, the folder's own name and those above it are synced too.

### What a write checks

A view of the whole history replays all of it. A write, `itl events changes` and `itl events lookup` don't. They keep
**rows** beside the journal, in `rows-2`: for each record the group that brought it and what became of it, and for each
group where it ends. A command reads a few of them in [sorted tables](src/rows.rs) and a short log. Most questions are
about something new, so each table also has a [filter](src/rows/table.rs) that says what it does not have.

- Every block that is read has to have the digest that leads to it. So a missing row is noticed and never taken for
  "not recorded". Then the command replays the journal and makes the rows again.
- The last group that the rows know is read back in full, and so is everything after it, also what an older `itl` wrote.
- A record is read from its group in the journal, and a payload is checked against its digest.
- A group further back is only checked if something reads it. Every full read checks all of them, and so do
  `itl replay`, `itl history check`, a snapshot and the daily backup.
- Once the log has 512 groups or 128 KB, whoever has just written makes a new table, after its answer is out. This takes no
  lock of the journal. The next one who writes goes on from the new table, so nobody ever waits for one. A program that
  stays open leaves this to another thread, for about a tenth of the time.

The rows are never part of a snapshot. You can delete the folder at any time. The next command makes it again. An older
`itl` keeps its own in `rows-1`. If no program uses it any more, that folder can go too.
`itl run` with `--once`, `--request`, `--context-from`, `--uses` or `--input` replays the history first, and so do
`itl pick` and `itl link`.

### An interrupted append

Whoever opens the history next finishes the append from its intent: it checks the history up to there, writes the group
again and syncs it. It does so even if all of the group is there, because Linux reports a failed sync only once.
Nobody was told of an append that didn't get this far, so repeating it is always right. A committed observation cannot
launch a child on recovery.

- In a snapshot or where the command may not write, readers refuse. Run `echo '[]' | itl events append` in the
  original worktree. That also works on an unborn branch.
- If a power cut took a payload before the group was written, the append is dropped, since nobody has heard of it. Its
  intent stays as `unfinished-*` beside the journal.
- Anything after the journal's end that the append cannot have left stops all recording, and so does a missing tip or
  journal. Preserve both files for inspection.

A tip beside the journal detects mismatches between them. Rolling back both together requires an independently retained
head to detect. [`power_cut.py`](../tools/power_cut.py) cuts the power at every moment of some appends:

```sh
python3 core/engine/tools/power_cut.py core/engine/target/release/itl checkout/first checkout/append one-file/append one-file/upgrade --kills --fails
```

### The second format

`itl history upgrade` changes a checkout's history to it, `itl history downgrade` changes it back, and neither happens
by itself. `events` stays as it is, with the same bytes and heads. What changes is how a write gets there:

| File | First format | Second format |
|---|---|---|
| payloads | a file `data-*` for each | one file `payloads`, where each has its length in front and its digest behind |
| what is confirmed | `tip`, a new file each time | [`ends`](src/ends.rs), two slots of 4 KB that take turns |
| waits for the disk per write | five | one, for all three files at the same time |

A write puts its content behind the ends and syncs all three files. Then it fills one of the two slots and doesn't wait
for that. The next write syncs the slot together with its own content, before it fills the other one. It writes the slot
again before that. If an earlier sync failed, Linux has told only the command that waited for it, and takes the slot for saved.

- **A slot never counts anything that is not on the disk,** since its content was synced before.
- **One of the two is always on the disk.** A power cut can take the newest slot or tear it. The one before it leads to the
  same content, which is still there. So the next command finds it and fills a slot again.
- **Zeros are written ahead** behind small writes. Then the next ones change no file size, and the file system has nothing
  else to save. A group begins with its length, so zeros never pass for one. A disk that is nearly full gets none.

What can follow the ends is therefore either confirmed or was never told to anybody:

- The next command, also a question, keeps every whole group there whose payloads are there too, writes and syncs it
  again, and cuts the rest.
- A power cut can leave both slots intact and one write behind. If more events follow the visible end, a live reader
  that cannot finish recovery reports an unfinished append. Otherwise it could quietly omit a confirmed group.
- In a private copy nobody can finish anything. If a slot is torn and something follows the ends, the copy is refused.
- If something is missing that the slots or the rows have seen as confirmed, no command writes or cuts anything.
- The tip only says that a newer `itl` is needed, in a way that all older versions refuse. It gets its name after
  everything else is ready. Until the first write in the new format, each writer syncs that name before anything else,
  since whoever switched can have been stopped before that.
- Payload files from before stay where they are until they get [packed](#compressed-parts).

### Compressed parts

[`itl history pack`](../cli/README.md#compress-what-is-old) compresses `events` in blocks of 64 KB and `payloads` in blocks
of 4 MB, with Zstandard. Payloads repeat each other a lot, and with small blocks they would take more than twice the space.
[`pack.rs`](src/pack.rs) has the format.

- **A pack** holds a run of blocks from both files, and a table with the place and digest of each. Its name is the digest of
  that table. So it never changes, and a copy of a damaged one can come from any backup.
- `ends` lists the packs. The part that isn't in one goes on in a file like `events-65536`, whose name says where it begins.
  All offsets stay the same, so heads, rows and readers don't notice.
- **Packing needs the lock only at the end,** for new files with the few bytes that no whole block has. What is confirmed
  never changes, so it is read, compressed and compared before that. Both slots of `ends` name the new files before
  anything goes away.
- Only one command at a time switches, packs, frees or checks a history, with the lock `upkeep.lock`. Two that pack at once
  could otherwise remove what the other has just made.
- A reader that comes late looks up the new list if a pack is gone, since another one has the same blocks. A new pack takes
  in those before it that are not much larger. So there are only a few at any size.
- A payload from the first format moves to `payloads` first, in the order in which the history names it. When `--free`
  removes its separate file, an open reader can find the bytes by the original digest in the new file. Its head stays the same.
- **A full check** (`itl history check`) verifies the captured journal a group at a time. It keeps first-delivery
  IDs and the facts needed to judge later causes, then checks each distinct accepted payload and every pack.
  Both the head and the byte count must match. The live check also compares the lookup rows with new ones.
  The daily backup uses `itl history check DIRECTORY` on each private copy, independently of those rows.
  [Measurements on synthetic journals](../../../llm-dlc/loops/sha-7-results.md) cover both checks.

### Many programs that write at once

In the second format, whoever gets the lock also writes for those who wait for it ([`Together`](src/waiting.rs)). So 32
programs wait for about as many syncs as two of them would alone, and everybody has a turn soon.

- **A request** is a file in the folder `waiting`, which its owner keeps locked. If the owner is gone, nobody records it.
- **A helper** judges each request by itself, as a group of its own, and writes all groups with the same sync. It takes
  up to 256 requests of at most 256 KB each. A refusal concerns only the request that it is about.
- **The answer** is there before the write, with the head that it builds on, and a mark follows after the write. If the
  helper is killed in between, the owner looks whether that head was confirmed. So `added` is right in every case.
- If two helpers stop before an answer counts, the request is left to its owner, since it can be the reason.
- `itl events append` waits up to 30 seconds for its turn in this format, and two in the first one, where nobody can help.
  If a helper takes a request and then doesn't finish in time, the error says that it may be recorded or not.

`Together` also keeps what a program knows about the history between two writes, as long as nobody else writes.
If a program brings a lot at once, other threads read ahead, decode the requests, and check that every group reads back the
same. Judging and writing stay in order, so that is what [limits the speed](../python/events.md#add-many-events-in-one-go).
[`crowd.py`](../tools/crowd.py) lets many programs write at once, kills some of them at random and checks every answer:

```sh
python3 core/engine/tools/crowd.py core/engine/target/release/itl 8 32 --kill 30
```

The [journal that all checkouts share](../work/README.md#on-disk) is always in the second format, and the same code keeps it.
A `Subject` in [`past.rs`](src/past.rs) says what is different about each of the two: what a group holds, which rows follow
from it and whether an earlier copy may come back in its place. Only a checkout's history has payloads.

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

There is no mark if the hook never starts, for example because `itl` is missing or broken, if it ends before it has read
the project and the session, if not even an empty file can be created, or if a power loss takes the file as well. Then
only the time of the last event in `itl agents` tells. A file that `itl` cannot read stays, and `itl agents` counts it.

This write takes a few milliseconds at any age of the history, and waits for the disk five times in the first format and
once in the [second](#the-second-format). On a slow disk that is what an agent waits for at the end of a turn.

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
An unfinished append is finished first. A committed start without a completion stays incomplete.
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
