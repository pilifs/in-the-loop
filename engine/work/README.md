# Share work between checkouts

`itl work` keeps events, work and commands in one journal that every checkout of a repository uses.
What a session did still goes to its [worktree's own journal](../local/README.md). Put something here when another checkout has to act on it.

Nothing uses it yet. The Python writer remains authoritative for the factory.

## Use it

```sh
itl work init
itl work --help
```

The help lists every command, change and exit code. From Python, export the [client](../python/itl_work.py) with `itl python --work DIRECTORY`.

```python
from itl_work import Work, claim, record, settle

work = Work(by="review-worker")
work.apply(record("report-7", "ReportReady", "report/7", {"path": "r7.json"}, consumers=["review"]))
held = work.one(claim("review", seconds=300))
for item in held["work"]:
    review(item["event"]["data"], previous=item["previous"])
    work.apply(settle("review", item["event"]["id"], held["claim"], "done"))
```

- An **event** is saved once and handed to **consumers**. Each consumer's copy is separate work.
- A **command** is an event that expects an answer. The latest one issued for an **item** is selected, and its generation counts up. Pass the generation you saw as `expect`, and only one of two competing callers succeeds.
- **Keys** such as `run` or `commit` are how an event is found later. Declare them when recording it.
  The journal also indexes `kind` and `item`. A grouped claim takes all due work for that consumer that shares the first due event's value for the chosen key.
  List filters accept one value per key. For example, `--kind Note` and `--key kind=Run` conflict.

How long to wait before a retry, which errors are temporary and who may activate work are decisions for the caller.

## What a caller can rely on

- All changes of a request happen together, or none do.
- After exit 7 or a timeout, repeat the request with the same ID. It takes effect once. The Python client repeats it by itself.
  The client also retries incomplete replies and replies for a different request. If the outcome remains unknown, send `Unrecorded.request` again with `work.send`.
- A repeat returns the head, event numbers and generations of the first time. A caller who passes one on as `expect` is refused if anything came in between.
  Three things are told as they are now instead: the work a claim still holds, a command's state and whether work is paused.
- A request that changed nothing leaves no entry, so a repeat is decided anew. A claim can then find work.
- A refused request records nothing.
- A worker whose time ran out cannot finish the work without a new claim. The CLI checks the time after waiting for the lock and loading the journal.
- Work claimed before a pause can be given back or retried, but not finished as done.
- A clock that steps back by up to five minutes is held. One further behind is believed.

## On disk

The Git folder that all worktrees share holds a random ID in `itl/repository`.
The journal is in `$XDG_STATE_HOME/itl/repositories/ID`, or the same path under `~/.local/state`.

| Path | Content |
|---|---|
| `journal/` | The only truth. One synced write per request, in [segments](../README.md#bound-writable-restart-by-rotating-segments) that are sealed and never removed |
| `tip`, `rows/` | Tables and a log for fast lookups. Made again from the journal if they are damaged or missing |
| `home` | The Git folder this journal belongs to. It lets a moved repository in and keeps a copied one out |

Damage to `journal/` is never repaired. Restore a backup, which starts paused.
The ID is not secret. Events can be, so keep the journal and its backups private.

## Change it

[The rules](src/rules.rs) decide what a request changes, without files or a clock.
[The store](../local/src/work.rs) saves the result, and [the command](../cli/src/work.rs) reads and prints JSON.
Recorded entries in [the model](src/model.rs) are a stable format. The rows are not. Raise `FORMAT` in the store when they change, and they are made again.

```sh
cargo test --manifest-path engine/Cargo.toml --locked -p itl-work -p itl-local
cargo test --manifest-path engine/Cargo.toml --locked -p itl --test work
```

The first compares random requests with the [writer's ledger](ledger_oracle.py) and stops the store at every write.
Set `LEDGER_CASES` for more of them. Three longer checks run on their own with a release build.

```sh
cargo build --release --locked --manifest-path engine/Cargo.toml -p itl
cargo build --release --locked --manifest-path engine/Cargo.toml -p itl-local --example work_load
python3 engine/tools/work_probe.py race engine/target/release/itl
python3 engine/tools/work_probe.py time engine/target/release/itl engine/target/release/examples/work_load
python3 engine/work/ledger_load.py engine/target/release/itl .git/itl-writer-v1/events.sqlite
```

Run the last in the main checkout. It loads a copy of the real ledger and compares the events, commands, deliveries, selections and consumer progress.
For lookups by run, commit or command it checks the first 60 distinct values and the 60 most frequent, counting each value once. It reports counts without printing event content.

## Not covered

- Nothing is ever deleted.
- One machine and one user. The folder must support file locks, atomic renames and syncs.
- Killed processes are tested. A power cut is not. The design relies on the disk keeping what it has synced.
- A request holds at most 8 MiB and 4,096 changes.
- Moving the canonical line and recording that move are still two steps.
