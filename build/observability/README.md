# Recorded job actions, specifications and receipts

The watcher and keeper record observations and clears in the [writer ledger](../orchestration/queue/writer_attention.py).
A job can have several outstanding problems. A clear resolves a particular observation. A recurrence gets a new
observation ID. A clear says nothing about whether the job passed, and silence says nothing about unrecorded work.

## Interface and dependencies

`build/observability/` owns the local SQLite operational projection (`python3 factory store ...`). Python callers use
`build.observability.query.read` and `build.observability.follow.changes` for read-only, disclosure-checked queries.
The ingester updates the store. It reads verified writer ledgers, Git objects and optional local job state
using Python 3.11+ and `sqlite3`, with no role in commit admission or job scheduling. See
[test_store.py](test_store.py) for offline controls.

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

Python callers use `build.observability.query.read(root, "actions", open_only=True)` or
`build.observability.follow.changes(root, after=cursor, follow=True)`. Both use the same disclosure checks as the CLI.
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

## Open jobs in this checkout

Opt into local observations in a checkout with an initialized store. Only the ingester reads the live queue
to populate these tables. The existing `factory now`, job runner, keeper, admission and dark comparisons
continue to use their own inputs and decisions.

```sh
python3 factory store ingest --local
python3 factory store open
python3 factory store open --state waiting --json
python3 factory store open JOB --json
python3 factory store compare --local
```

For continuous observation run `python3 factory store ingest --local --follow` in the integrated checkout.
Another option is to include `"local"` alongside `"writer"` in the declaration used by the ingester.
The default remains writer-only. One process owns writes to this database at a time.

Each machine and checkout sees its own dated observation. Other workspaces can supply queue heads and
receipts. Read `origin` for the head that supplied a job, `source` for the commit it would run at and
`result_head` for a receipt seen elsewhere. A side receipt cannot add a canonical result.
A job file without a usable name appears as `unnamed-` with a digest. Its `origin` says where it is.
The open list follows Factory order and excludes collected and superseded jobs. A named job can also show
what superseded it and its newest retained attempts. Continue a list with `--after` and the same filter.
A new observation expires the cursor. `--limit` accepts 1 to 100 and bounds the attempts shown on the first
page. `attempts_truncated` reports older attempts outside that limit. `--json` gives at most 100 dependencies
per job, with `needs` as the total. The text shows three of them, failed ones first, then unknown, waiting and
satisfied, and says how many it leaves out. Use `factory job show JOB` for live details.

There are two kinds of evidence.

- **Retained attempts** come from the runner's individual records. Their start, specification, finish,
  recorded interruption and most recent capture can be rebuilt while the files exist. A running record
  alone cannot establish current liveness. An unknown record supplies no invented transition.
  The first scan includes closed jobs. Following updates check jobs entering, leaving or still in the
  local view. For older jobs `attempts_at` gives the last full scan. Start another one-shot ingestion to
  reconcile later archive or removal changes to those records.
- **Observations** include claims, runner health, permit lanes, dependency outcomes, side heads, drain
  and collection windows. They are a replaceable reading of [Factory's lifecycle](../../jobs/pipeline.py).
  The observer uses the existing state decisions. It keeps a reason code and a digest for comparison,
  excluding original messages, paths and commands. A timeout is a step budget. Only the runner can decide
  a stall. A finished job's collection window uses [the existing rule](../../jobs/batch.py).

`observed` identifies when the reading began. The read command never starts a refresh or verifies current
runner state. An expired collection window gives `deadline-reached`. A reading older than the requesting
checkout's age limit gives `stale`. Both return 3. Changes to the bound writer line or catalog require a
new observation. A canonical rebuild clears local observations for the repository. Run `store ingest --local`
to read the retained records and observe the queue again. A transient transition during downtime may be lost.

The follower watches relevant checkout files, runner state, Git and jj changes. It checks live process identity
and rechecks inputs on a liveness deadline. An unchanged check skips the lifecycle calculation and database writes.
After a full local reading the follower pauses local work for three times its duration, at least one second
and at most 15 seconds. This also applies to discarded readings. A new writer line, catalog position or
due collection window can trigger an earlier reading. Ledger ingestion and explicit one-shot reads stay independent.
Three consecutive readings discarded because inputs moved produce a warning on the follower, `store status`
and `store open`, even before the first usable observation. The next successful reading clears the warning.
Relevant changes recompute the lifecycle across jobs, including dependents and superseding jobs, and commit
changed documents together. This can take seconds on a busy checkout. When watches are unavailable, file
metadata checks take more work. Readiness invalidation tracks receipts and storage metadata. After manually
changing bundle contents, use explicit ingestion. A check requiring archive access refuses the observation.

`store compare --local` reruns the lifecycle at the saved clock, checking state, order, source, reasons,
claim and dependency details, runner state and retained attempt records. It reads the inputs around the
comparison. `inputs-changed` or `inputs-moved` means there was no equal cut to compare. Refresh and retry.
An interrupted or unstable observation leaves the previous cut intact. The guarded Python API is
`build.observability.open_jobs.read(root, job=job)`. Live holds hide totals, uncertain local associations,
staged outcomes and dependency identities. Held attempts require a matching, permitted specification.

## Compare the Factory briefing

The ordinary `python3 factory now` stays live. The preview uses the [same formatter](../../factory/commands/now.py)
and checks current inputs before and after rendering. Run these commands in the checkout whose jobs
you want to see, after initializing the database.

```sh
python3 factory store ingest --briefing
python3 factory store status --json
python3 factory store compare --briefing --json
python3 factory store now
```

`--briefing` includes `--local`. For continuous observations use `store ingest --briefing --follow`
in the integrated checkout or include `"briefing"` in the ingester's declared sources alongside `"writer"`.
Omit the option and the declaration entry to stop collecting new observations. No service is required.

Two kinds of evidence support this preview.

- [Retained events](activity_events.py) have their own verified writer position. Brief approvals, run
  commands, agent leg transitions and observed finishes retain their exact IDs and verified links where
  the writer supplied them. A requested finish alone cannot establish a completed run. Historical names
  join by digest. `store compare` includes these tables at their saved cut. `store rebuild` reconstructs
  the retained history. It clears the current observations. Run `store ingest --briefing` again afterwards.
- The [current observation](activity.py) combines queue order, set-aside briefs, steps, run links,
  costs, run state, attention flags and [local job decisions](#open-jobs-in-this-checkout) in one transaction.
  The queue comes from this checkout when present and otherwise from the watcher. Runs come from the watcher.
  A missing queue cannot count as an empty one. The status counts include set-aside briefs.

The database keeps immutable job-file origins and the results of comparisons between exact Git trees.
The [job order table](job_order.py) stores only the ID, submission time, priority, supersession and
typed prerequisite and resolver links for eligible collected jobs. The current receipt set and index
must still include the job, and the path ID and Git blob must match. Setup jobs, unusual documents,
large lists, replacement refs and missing facts take the full path. Older stores gain the table at the
next explicit briefing ingestion. `store status --json` reports its row count as `briefing.job_order`.

The preview resolves the current ordered heads afresh, reuses the lookups only where their identities match,
and asks the lifecycle code for job details, attempt state and waiting times. Live fields supply names,
session references, free text and other details that the database does not retain. Line health, backup,
decision gaps, upstream results, disclosure and the dark run are checked live. The store never saves a
rendered briefing. Treat its answer like the live report and keep it private.
Both commands overlap independent checks with job evaluation. Ordinary `factory now` checks waiting
holds when jobs finish and repeats the upstream check if hold identities or decisions changed.

`store compare --briefing` compares the preview to an independent job reading without stored lookup hints.
Both use one clock and the same live checks. It compares the actual short and full renderings, JSON,
warning order and exit behavior. The timing fields separate the preview path and both job readings.
Agreement gives exit 0, a difference gives 1 and an unverifiable comparison gives 3.

The preview refuses stale, incomplete or changed inputs, an expired collection window, an outstanding
discard or a disclosure hold. For a quiet follower a successful input check can renew `verified_at`
after half the age budget, without changing the original observation time. A bounded read of up to
32 subsequent sequence positions can confirm unrelated ledger traffic without advancing a cursor.
New landings, relevant events or reconciliation lag require catch-up.

A commit in a secondary workspace or a rewritten runner scheduling notice can precede the
follower's next reading. If only those inputs changed, the preview evaluates the new heads and
notices, checks job identity, order, state, source, receipt owner and explanations against the
observation, then checks the exact inputs again. A newly created or removed notice, a changed
primary head, receipt ownership, process identity, claim, permit or attempt still requires a
refresh. Collection deadlines still apply. The ingester continues to check every notice rewrite.
This check never advances the store. A prior watcher rewrite is usable only when all projected
facts agree with a stable live reading. During rendering another rewrite requires identical live JSON.
On failure the previous complete observation remains available for diagnosis. Never use a partial preview.

A fault in the brief or run records, or in their events, withholds the preview alone. The follower names it once and
keeps observing jobs, and a one-shot `store ingest --briefing` saves the jobs and ends with that state. When only
those records change, as with each heartbeat of a run, the follower reads them without reading the jobs again.

## Observe pairs

Use the [operator runbook](pairs.md) for the approval boundary, scope, startup and recovery.

`python3 factory store ingest --pairs` requests one observation of the desk alongside the writer.
It requires a separate installation permit. An unavailable pair source cannot publish an empty success.
With `--follow`, one isolated reader checks the work journal and writer receipts about every 15 seconds.
It reads new pair events after its last sequence while rechecking mutable evidence each time.
It retains the checked immutable facts in memory and adds new ones to a private
[restart checkpoint](pairs.md#restart-with-the-same-store) in this database. No new grant or
manual migration is needed. A missing or invalid checkpoint requires a full journal read.
The follower can [continue a long read across attempts](pairs.md#while-reading-a-long-history).
An unfinished reading cannot supply a board.
The ingester alone replaces the manifest and fragments in a short transaction. The independent publication
digest prevents an old database from silently serving a retired version. A failed verification invalidates
the previous publication. The next success goes on in the same epoch. A rebuild, a changed permit or a lost
witness starts a new one. Neither reading nor rebuilding runs the desk.

Access starts disabled. Use `python3 factory store pairs-access deny` to refuse the next request.
`python3 factory store pairs` shows the two pins and validity only if permitted. Add `--json` for the
complete observation. Both reads check the installation, permit and holds before and after SQLite.
After an explicit permit change, a fresh observation is required. A snapshot with less than 20 seconds
left is unavailable. Permanent holds block access by default. The operator can separately approve
`--kept independent` for a board limited to approved labels and typed pair metadata.
Pending or unclear holds still withhold the whole board. See `store pairs-access --help` for the settings.

`python3 factory store serve-pairs --socket PATH` serves only `GET /v2/pairs` on Linux.
Supply an absolute socket path of at most 107 bytes in a dedicated 0700 directory, outside any checkout
and separate from the store. The 0600 socket accepts same-user peers. Leave the reserved
`.pairs-provider.sock` link in that directory for crash recovery. Stop with Ctrl-C or SIGTERM.
No listener is installed. The service never refreshes the board or takes the ingestion lock.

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

The optional [systemd user unit](../../factory/services/itl-operational-store.service) assumes `~/code/in-the-loop`.
Only the operator installs it after initialization. It caps memory at 256 MiB, disables swap and retries failures
after ten seconds. The follower checks the store code and declaration against the integrated line, and once more
right before it saves a local reading. Relevant changes cause `restart-required`, release ownership and leave the
last good reading in place. Let the checkout catch up before restarting.
When status can read the writer head, `follower_start` compares this checkout against the reported
`head.tip_line`, even while ingestion lags. It checks the declaration and the code a supervised start
would use for the declared sources. With `local` or `briefing`, that includes the rules for lost
claims and unreadable staging, project and result inputs, last admission refusals, runner
identity, delivered briefs, early setup batches and storage mounts. The pipeline loads anew,
but a helper it calls can stay
in memory across readings. When moving a decision, check the [restart paths](revision.py)
and [exercise the decision twice](test_observe.py). A writer-only checkout stays ready for
changes to those local helpers. Declaring
`pairs` adds the Pairs inputs. A flag such as `--local` adds inputs only for that invocation.
`ready` covers code alone. It makes no claim about ownership, tools or permits.
Unrelated edits and landings can continue. No periodic job scans or automatic installation are involved.

The [declaration](../../.itl/operational-store.toml) names a single SQLite file under
`$XDG_STATE_HOME/in-the-loop/operational.sqlite`, normally `~/.local/state/in-the-loop/operational.sqlite`.
Use the same state home as the held results. Use a local Linux filesystem and an owned 0700 final directory,
with 0600 files. Redirects, checkout paths, shared writable ancestors and linked files are refused. Different
checkouts can request different ages and sources. This version supports `writer`, `local`, `briefing` and `pairs`. Unsupported sources are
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

Each document type has a table of keys and versioned JSON. The [reader](../../factory/landing/writer_window.py) captures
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
