# Read or extend the private history

`itl-local` implements the local recording convention on top of [standard observations](../standard/README.md) and the [engine journal](../src/journal.rs).
It has no CLI or provider dependency. Use it from a separate Rust program with the same local permissions.

- `Store::read(root)` verifies a worktree's history and exposes `view()` without creating files.
- `Store::offline(directory)` opens an existing recording using the directory name as stream ID.
- `Store::read_history(root)` and `Store::offline_history(directory)` verify the archive in one pass and release the lock before returning. Start here for a custom projection.
- `store.history()` reads the file again and verifies it at the same head. Use it for an explicit recheck.
- `Store::writer(root)` serializes local appends. Pass a canonical Git worktree root. Create record IDs with `fresh()`. Use `append` once per group and release the handle before executing external work.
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

One directory lock covers the view and append. Acquisition waits up to two seconds. Each new opener replays the archive and a writer rechecks it before appending.
The local CLI optimizes for independent short commands. Keep a long-lived owner per partition for high rates.
A group is limited to 4,096 records and 8 MiB of encoded events.
The writer validates it against the view, syncs an intent with the prior head, appends a complete journal frame and atomically replaces the tip.
Only the next writer resolves a pending intent. It checks the exact prior head and batch, accepting the matching frame once or writing it if absent.
A committed observation cannot launch a child on recovery.
Readers refuse pending intents. A torn frame, missing head (including an interrupted first initialization) or divergent tail stops automatic recording. Preserve both files for inspection.
A tip beside the journal detects mismatches between them. Rolling back both together requires an independently retained head to detect.

The [product tests](../cli/tests/adoption.rs) exercise recovery, overlapping sessions, private state, removal and replay with no executable search path.
