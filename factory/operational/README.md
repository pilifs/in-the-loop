# Recorded job actions, specifications and receipts

The watcher and keeper record observations and clears in the [writer ledger](../briefs/writer_attention.py).
A job can have several outstanding problems. A clear resolves a particular observation. A recurrence gets a new
observation ID. A clear says nothing about whether the job passed, and silence says nothing about unrecorded work.

## Read and follow

Run from the top of a checkout. Start with `python3 factory store status --json`.
A missing database gives `missing` and exit 3. The command creates no directory, database or call log.

```sh
python3 factory store init                  # once, explicitly
python3 factory store ingest                # catch up to one verified ledger head
python3 factory store actions --open
python3 factory store actions --job JOB --json
python3 factory store result JOB --history --json
python3 factory store result JOB --follow --json
python3 factory store status --json
python3 factory store changes --after CURSOR --follow --json
```

Use the status field `changes_after` as CURSOR for future events. Without `--after`, changes start at the beginning.
A follow command prints one JSON object per page, including an initial page even when empty. Persist the page's
`after` only after processing it. A stalled consumer holds no database transaction. Without `--follow`, repeat
the same options with `--after` while `more` is true. Each page scans up to `--limit` rows (default 25, maximum 100).
An empty page can include withheld rows. Changes and individual job histories can grow while you read.
An actions cursor expires on a new observation or clear. If a cursor expires, read again from the beginning or take
a fresh status for future events. Cursors are specific to this database instance, repository, question, filter and policy.

Python callers use `factory.operational.query.read(root, "actions", open_only=True)` or
`factory.operational.follow.changes(root, after=cursor, follow=True)`. Both use the same disclosure checks as the CLI.
Handle `state` before using a page. Keep results private and read again before showing them elsewhere.

## Read a canonical job and receipt

`python3 factory store result JOB` reads the job specification and its own `result.json` at the saved position.
With `--json`, `record.specification` and `record.receipt` give their latest recorded versions, or null when absent.
Each version names its writer sequence, canonical line, layouts, Git blob, digest of the original bytes and the specification
digest used to match job and receipt. The latter is [the pipeline's digest](../../jobs/records.py).
The stored fields exclude titles, commands, case labels, logs and result output. A missing receipt cannot say
whether work is in progress. Use `python3 factory job show JOB` for the live answer.

Add `--history` to see one entry per admission affecting this job, including moves and removals.
An entry includes only the records changed at that admission. A job update can also change the match of an
existing receipt. The receipt keeps its original blob identity. `--follow` includes history and streams new pages.
Persist `record.after` and pass it to `--after` with the same job and either option. Python callers can use
`query.read(root, "result", job=job, history=True)` and `follow.changes(root, job=job, follow=True)`.

The baseline gives the first retained inventory. Its sequence cannot tell when an older job was first submitted.
The [admission reader](admissions.py) checks each later descriptor and compares the named before and after trees,
including merges. It reads only changed specifications and receipt blobs in bounded windows. The
[layout resolver](../../verification/layout.py) identifies both layouts and excludes indexes and nested result files.
The [catalog](catalog.py) retains both copies' identities and stores each dependency once. A second observation
of the same Git line cannot create another receipt.

| Record state | Meaning |
|---|---|
| `valid` | The projected fields and identities check out. A valid receipt matches the canonical job. Check its status and fulfillment separately. |
| `missing-job` | A recorded receipt has no specification at this cut. Its embedded job does not create a canonical job. |
| `mismatch` | A job exists, but it cannot be matched to the receipt's specification digest. |
| `conflict` | Flat and sharded copies differ. Neither is presented as a verified answer. Identical copies count once. |
| `invalid` | An identity, schema or projected field failed validation, or the job has more prerequisites than a document holds (about 70). No status is inferred. |
| `removed` | This history entry records a deletion of the last copy. |

While holds apply, the command checks the job's current association, the saved cut and every returned version.
A held or uncertain association withholds the answer. Catalog totals are unavailable during holds.

## Read the coverage

- `current` means the saved position passed a fresh check against both the ledger and the writer's Git journal.
  The producer can be stopped and the position still be current. A fresh unchanged head requires no write.
- `catching-up` shows the last safe position. If `reconciling` is true, the journal is ahead of the indexed descriptor.
  The store waits for the writer. It never reconciles the writer itself.
- `unread`, `unverified` and `gap` give exit 3. Missing coverage cannot support an answer of zero.
  A stored gap retains the last safe position and, where available, the affected endpoint. Restore the source
  evidence before retrying ingestion. A shorter history that omits a known bad interval cannot clear the gap.
- `position.seq` and `head.seq` are ledger positions. Numbers can skip. Their difference is not an event count.
  `line` belongs to the indexed descriptor, `tip_line` to the latest journal. `observed_at` comes from the source.
  `applied` records the start of the reading that produced the position. `age_seconds` measures time since the
  latest verified cut. `stale` uses the requesting checkout's age limit. A following producer marked `behind`
  warrants checking its progress. A PID alone cannot establish ownership.
- `counts` covers all visible actions in this repository at the cut, independent of the page filter.
  With active holds only status computes these totals, bounded to 512 observations. Otherwise the field is null
  when visibility or coverage cannot be established. `withheld` counts omitted rows in this answer.
- `catalog_counts` counts current jobs, receipts, dependency links and unresolved identities at the same cut.
  These are totals of canonical files, including records with a problem. The action and catalog counts
  answer different questions. Both use the writer source.

## Operate the follower

Run `python3 factory store ingest --follow` in the integrated checkout with the landed files. It stays in the
foreground. Start a separate `store changes --follow` to subscribe. The two commands can stop independently.
One lock serializes ingestion and checkpointing. Another ingester gets `busy`. While stopped, continue to read the
last verified cut and use `store ingest` for explicit catch-up. Every writer, scheduler, comparison and live
Factory briefing works independently of this store.

The optional [systemd user unit](../services/itl-operational-store.service) assumes `~/code/in-the-loop`.
Only the operator installs it after initialization. It caps memory at 256 MiB, disables swap and retries failures
after ten seconds. The follower checks the store code and declaration against the integrated line.
Relevant changes cause `restart-required` and release ownership. Let the checkout catch up before restarting.
The `follower_start` field in status checks whether the requesting checkout can start a follower here.
Unrelated edits and landings can continue. No periodic job scans or automatic installation are involved.

The [declaration](../../.itl/operational-store.toml) names a single SQLite file under
`$XDG_STATE_HOME/in-the-loop/operational.sqlite`, normally `~/.local/state/in-the-loop/operational.sqlite`.
Use the same state home as the held results. Use a local Linux filesystem and an owned 0700 final directory,
with 0600 files. Redirects, checkout paths, shared writable ancestors and linked files are refused. Different
checkouts can request different ages and sources. This version consumes only `writer`. Unsupported sources are
listed separately. An incompatible writer cannot change the store. Initialization never overwrites a database.
An interrupted one can be repeated. At worst it leaves a small `.new-` folder beside the store.

## Recover and verify

`python3 factory store compare` pins the saved position, releases the read transaction and replays the
retained ledger to that cut. It compares keys and documents across the action and catalog tables, including
the version histories. A separate full Git tree listing checks the current jobs, receipts and dependencies
at the same line. Exit 0 means agreement. A difference returns 1. A missing anchor or a failed check returns 3.
An older cut can still agree. Check `store status` for lag. Comparison never advances ingestion.

For an action-only store, old action reads remain available. Stop the follower and run
`python3 factory store rebuild` from the new checkout. This is also the repair path for a damaged projection
with intact source evidence and anchors. The command takes the writer lock, streams a fresh replay into
bounded temporary memory, checks the full Git inventory and catches up once if new events arrived.
One SQLite transaction replaces this repository's views, upgrades the schema when necessary and renews
the instance ID. All cursors for the database expire. An old reader can finish its previous snapshot.
A failed verification or interrupted transaction leaves the earlier instance intact. An older writer
cannot advance an upgraded position. Check status and resume ingestion for any later events.

The durable database uses 8 KiB pages on new installations. Upgrades preserve the existing page size.
Temporary replay is limited to 128 MiB of SQLite pages. Beyond that `compare` and `rebuild` answer `replay-too-large`. A single input blob can be at most 4 MiB,
including historical receipts that exceed today's warning threshold. Oversized input stops projection.
Do not bypass a gap by discarding the saved position.

Each document type has a table of keys and versioned JSON. The [reader](../landing/writer_window.py) captures
the anchor, endpoint, descriptor cursor and bounded input in a short read transaction. The [source adapter](source.py)
checks the original bytes, repository, journal lineage and current line. The [reducer](project.py) rechecks the
predecessor under a write lock. One action or admission commits with all changed rows, version links,
counts and the position in WAL mode with full synchronization. Verified unrelated events can advance the position. Restart
after interruption with `store ingest`. Compare the exact occurrence IDs, clears and open set at the same cut.
A different event at an old anchor requires investigation. Never infer missing observations from the current queue.

Notifications watch only the database, WAL and relevant policy paths. An overflow, lost watch or liveness
deadline causes a fresh check of retained positions. Ordinary read traffic touching shared memory has no work
for a follower. Read-only SQLite can maintain sidecars on an existing database.

[Live disclosure](disclosure.py) checks holds before reading and again before returning a page. While holds exist,
it checks job and receipt associations at the observation and current commits. Held or uncertain associations
are withheld, including jobs with no attributable case. A policy change invalidates the page and its cursor.
Unreadable policy gives a safe refusal.

For an accidentally retained value, stop the follower and all readers and fence access to the derived file set.
Correct the field allowlist or exclusion rule and check that replay cannot retain the value. With all handles
closed, the operator can retire the derived database and its matching WAL, shared memory, rollback journal and
lock together. Leave the source ledger, holds and other state alone. Initialize a clean instance, replay permitted
evidence and verify the new contents and coverage before resuming readers. Old cursors expire. This does not
remove copies in prior logs, backups or physical media.
