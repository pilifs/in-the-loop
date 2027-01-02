# Observe the local writer

The [observer](tools/writer_observe.py) copies the canonical writer index and its
write-ahead log into private scratch space. It reads that copy, appends to the selected
worktree's ITL journal, then verifies progress from the saved observations. It never
reconciles Git into the writer, claims a lease, runs a consumer or publishes a result.

## Record or follow

Choose a trusted absolute executable and the root of a worktree with an initialized
writer. The selected repository's writer is shared. ITL records in the named worktree
only. The first scan includes historical records. Keep its journal and snapshots private.

```sh
itl="$PWD/core/engine/target/release/itl"
python3 -IB llm-dlc/tools/writer_observe.py record --itl "$itl" --worktree "$PWD"
python3 -IB llm-dlc/tools/writer_observe.py status --itl "$itl"
```

For continuous observation use `follow` in place of `record`. The default interval
is 30 seconds. Use `--polls 3` for a bounded trial or Ctrl+C to stop. Changes to the
database, WAL or canonical Git cursor trigger a scan. Each scan uses the original
writer ordering, including gaps in sequence numbers. Never transfer a cursor between
repositories. A changed source during the copy can stop a scan. Preserve its diagnostics
and repeat the observation at a stable boundary. Never repeat the writer operation.

An operator who owns the [maintenance service](../build/landing/service/writer_service.py) can set
`ITL_EVENT_WRITER` to the absolute ITL executable in the service environment on
its next normal launch. This opts in only that service's worktree. A separate
worker samples after a delivery pass, at most one sample in flight. A one-pass
service waits for its sample. The health record's `itl` section holds a completed
scan ID, counts and the pending flag, or why the sample failed. Observation failure does
not change the delivery result. Choose either this sampler or the standalone
follower per destination. Leave the variable unset for ordinary operation.

A failed sample leaves `gap` (the type of the error), `where` (the functions it came
through) and `reason`. The reason is as much of the message as the code itself spells
out, so it never holds a path, a value or another program's words. The next sample
replaces it half a minute later. `itlLastGap` keeps the last failure with its time and
the `part` that failed, `history` or `queue history`. The service's log has a line for
it, on stderr with `--once`.

| `gap` | `reason` | What it means |
|---|---|---|
| `WriterError` | the command ledger changed while taking the preview | The ledger changed during all three copies, each in a fresh folder with a 20 ms pause between attempts. The next sample tries again. |
| `TimeoutError` | ITL page timed out, or ITL command timed out | An ITL call took longer than the service's limit of 15 seconds. |

To include accepted queue history on that maintenance launch, also set
`ITL_EVENT_WRITER_QUEUE=1` in the service environment. A wrapper that clears
`ITL_EVENT_*` must set both variables after clearing inherited values.
This flag alone never starts recording or changes the verification grant.
Leave it unset to continue recording just the core scan.

On the first pass the service replays accepted queue shards. Later passes
compare the complete admitted path inventory and the queue events at the
verified journal head. A match reuses the previous check without a Git
read of any queue shard. Any change, previous gap or service restart
requires a fresh replay. The service keeps only fingerprints and counts in
memory between passes. Inspect `health.itl.queue` for checked, added and
skipped counts, the gap count and whether the check was reused. A sample
failure reports the same three fields. A completed core writer scan can
have incomplete queue evidence.

## What a complete scan means

| Evidence | What ITL can establish |
|---|---|
| Immutable writer events | One stable occurrence per writer source ID. Existing live request inputs survive catch-up. An imported request cannot establish the original caller. |
| WriterDetail | Additional checked pins, enumerated choices, predecessor links and counts. No raw answers, backup locations or authentication material. |
| CommandStateObserved | Current command state, generation and selection. A subsumed checkpoint can be complete with its individual remote transition unconfirmed. |
| SubmissionStateObserved | Current attempt state, including stale and blocked. An accepted receipt remains separate from delivery. |
| DeliveryStateObserved | Consumer, current state and try count for each task. A lease is a reservation. A completed task does not prove a remote publication. |
| WriterScanCompleted | One exact delivery cut and its verified state pages. Repeating unchanged observations adds nothing. A return to a previous transient state can produce a new cut. |

The writer still owns its decisions. The observer checks recorded consumer progress
and state against the native cut. If `journalPending` is true, Git has a different
descriptor head from the writer's indexed cursor. A cut covers the index only.
State changes that begin and end between samples can go unseen. An incomplete append
may leave an immutable prefix. An unchanged scan rechecks state and delivery
progress from the first verified journal read when it already contains the
completion record. A concurrent import can add zero rows and still require
a fresh read. A newer reader can supply additional immutable writer details
without changing the existing scan ID or filling in missing state pages.
The new complete marker is committed with the delivery
cut only after all its pages. Do not use a partial prefix as a complete answer.

State pages group references by the sequence of the originating writer event,
then by state kind and consumer. A new command whose ID sorts before earlier
commands can now reuse their full pages. Status still lists commands by ID,
submissions by attempt ID, then deliveries by writer sequence and consumer.
Readers verify delivery order before presenting the states.

An unchanged scan from an older sampler keeps its pages and scan ID on upgrade.
The first changed scan can write a new set of pages. Earlier cuts remain
readable by ID. Older readers can open the new pages but list states in page
order. Switching back to an older sampler can add one scan in the old order.

Use the printed scan ID with `status --scan ID`. Its separate delivery cut ID works
with `sync.py writer status --history COPY --itl "$itl" --cut ID`. For an offline check,
take an [ITL snapshot](../core/engine/cli/README.md#replay-privacy-and-removal) and run
`writer_observe.py status --itl "$itl" --offline COPY --scan ID`. Use `--json`
for individual state references and consumer progress. Keep private output out of Git.
A scan can refer to unrelated projects, changed paths, receipt identities and sessions.

## Reopen additional evidence

The standalone recorder and follower accept three independent flags. Run the basic
scan first to assess volume. These options read local Git objects at their recorded
revisions. They never fall back to current working files. A nonzero exit for a gap
in supplemental evidence leaves an already verified writer scan intact.

- **`--queue`** checks accepted changed-path inventories for committed queue shards,
  validates regular-file modes and content hashes, and replays durable transition
  rules on private copies. It reports verified transitions and recognized observations,
  with hashed subjects, bounded operation names and state categories. The
  three historical review transitions require their exact preceding notes.
  A `preparation` observation shows the setup state and hashed generation
  separately from the brief phase. A ready preparation can still be queued.
  Other informational records can be skipped. A missing shard or unsupported Git object-mode query leaves
  a gap. No working queue, handler or watcher is needed.
- **`--execution-job JOB`** selects one exact job. Repeat the flag for up to
  64 jobs. For each matching `JobReceiptObserved`, the reader checks the earlier
  accepted landing, its changed paths and the committed collector bytes.
  `CollectedReceiptChecked` links that receipt to both writer records. A
  collected Java execution can predate review. The reader opens the execution
  at collection and the plan, comparison and handoff at the job's own source
  commit. It verifies their digests and reuses the Java registration and
  worker output checks. `CollectedExecutionChecked` connects them. This supports
  finite and qualified-formal rows on public comparisons. A job without that
  execution file, a reused measurement or an unsupported route stays at the
  receipt boundary. The reader rechecks the source and collector pins on
  repeat imports. A changed handoff or plan is a gap. The counts report these skips separately from unavailable
  or conflicting evidence. A worker output cannot establish a review verdict.
- **`--reviews`** checks each published review against the exact earlier preparation
  command, accepted submission or batch member, generation, committed files, manifest
  and collector pins. `AcceptedReviewChecked` reports checked pins and the number of
  recorded judgments. Eligible public comparisons use the existing Java adapter.
  For qualified Boolean selectors this includes rechecking the direct replay,
  independent control and native batch with the source and setup lock pinned.
  A mismatch rejects the edition before the append. No checker is rerun.
  A legacy publisher could leave a bare `qualified-formal` worker row open.
  That exact shape stays open. The local conclusion is a separate
  `SelectorRechecked` observation. The scan reports these as `openSelectors`.
  If publication preceded the landing notification, the checked marker
  links both after the matching receipt appears. Earlier history stays intact.
  Retained or historical assessments, unsupported routes including Lean, and reports
  that have not reached qualification can remain at `pins-only`. Gaps, skipped
  projections and verified judgments have separate counts. A signed destination
  acknowledgment requires its own verification.

All three options can revisit historical objects. The automatic maintenance sampler
includes queue records only with the additional opt-in. Use explicit `import-job`, `import-java` or the
[retained evidence workflow](factory-events.md#import-other-sources) for
additional independently authorized inputs. Reviewing evidence never authorizes
a publication or a change in queue policy.
