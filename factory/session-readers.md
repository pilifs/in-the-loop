# Read a pinned session history offline

For a copy larger than the v1 limits, see the separate
[paged verification and historical lookup exercise](session-pages.md).

The [reader](../build/publication/sessions/session_history.py) and [derived views](../build/publication/sessions/session_views.py) are an opt-in rehearsal.
A clean checkout has the code. It has no implicit snapshot. Keep today's writer, publication checks and readers in service.

## Find a session or revision

For an approved offline read, obtain the **private** snapshot and the independently selected `Pin` from
the owner of the export. Give the repository alias, full Git commit and requested history boundary.
Ask for the approved page checks and a way to confirm that this exact selection remains current.
There is no production supplier or default endpoint in this rehearsal. If the copy or the current
decision is missing, report the gap. Do not search a sibling checkout, local log cache or provider.
Use the [historical reference procedure](../llm-dlc/history.md#reading-the-projects-history) for an older Git page.

The operator supplies `snapshot_bytes`, `pin`, `current` and `permit` below. Use a trusted, fixed,
offline selection for an authorized, quiescent rebuild. A stored copy of its own pin cannot tell you
whether the owner has changed the selection. For any subsequent delivery, ask the owner again.

```python
from factory.services.session_history import restore
from factory.services.session_views import Views

source = restore(snapshot_bytes, pin, current)
pages = Views(source, permit)
coverage = pages.verify()
index = pages.read()["aggregate"]["sessions"]
links = pages.trace(commit)
session = pages.sessions({public_session_id})[public_session_id]
summary = session["summary"]
```

`pages.sessions()` includes approved zero-call sessions too. Navigate by approved ID or the immutable
commit IDs in `manifest.commits`. `trace` resolves the original binding and its authorized representation.
A later conversation cannot supply a missing earlier binding. With no summary, inspect `page` for an
omission. Keep the input and all results in protected storage. The in-memory pages are disposable.
Discard them on failure or loss of authority. Never commit the snapshot or the rendered output.

## How to supply the inputs

Use [the independent inventory](session-parity.md#pin-an-export) and [session events v1](session-events.md).
Freeze the complete source range including the three historical layouts, even for an empty new tree.
An authorized operator must reconcile the range, unresolved references, helper ownership, release decisions,
receipts, holds, withdrawals and corrections independently of this renderer. Stop for any difference or gap.
Retain protected originals, alias mappings and origin evidence with their owners. Supply only opaque handles,
approved release bytes and approved display fields here. No raw logs, private names, physical locators or
maker records belong in a page. The portable **input** includes the private event prefix and must stay private.

1. Retain `Pin(repo, revision, head, seq, prefix, census, edition)` outside the input.
   Pin the repository alias, full 40-hex revision, actual ITL head and sequence, SHA-256 of
   `Prefix.export()` and the two document digests. The logical export omits recording metadata.
   Its independent head is essential. Use `pin.boundary()` for both documents and
   `session_history.encode` for canonical JSON. Keep the prefix, census and edition together at one cutoff.
2. Build the census from the audited baseline, separately from the candidate pages. Supply
   `boundary`, the complete `revisions` list in scope, `occurrences` and `grants`.
   Each occurrence retains the [identity fields](../build/landing/session_inventory.py), custody `state`,
   `origin` (one of the three layout labels, `providers`, `raw` or `itl`), the v1 `cut` handle
   or null, `commits` as exact revisions, and the independent `visibility` and `current` decisions.
   A Q99 cut digest and an ITL cut handle have different roles. Use one current root per session.
   Include all sealed and revised occurrences. Supply the original binding, never a later head.
   Group historical copies of one occurrence once. Keep equal bytes with different identities separate.
3. Only an independently public, verified ordinary occurrence gets a grant keyed by occurrence.
   Bind its public `id`, exact released `sha256`, `bytes`, verified `url` or null, `receipt` and the
   digest `metadata` of its approved page inputs. Require a verified ITL public **read** for that exact
   target. A candidate copy is insufficient. A legacy grant requires `legacy-verified` for those
   exact approved bytes. This label attests to an upstream check. It cannot prove a physical read.
   A provider-only positive control needs explicit eligibility as an uncommitted session.
   Helpers count only as independently approved streams under a selected parent, once per stream.
   Keep a different-session child private until its parent mapping can be established.
4. Supply the edition with `boundary`, `census` digest, `pricing` and `pages` keyed by granted occurrence.
   Each page binds `title`, `status`, `note`, integer redaction `policy`, `gzipBytes`, approved loop
   `brief` or null and `approval`, the digest of the effective page checks. Change that digest whenever
   a decision changes, including a clearance. Take notes from the authored session notes. Keep them
   separate from generated output. The optional `prior` holds a previously approved `summary` and its
   original `source` stamp. Never relabel a prior page with a new stamp.
5. Construct `History(pin, current, prefix, census, edition, read)` with those three byte strings.
   `read(released_sha256)` returns only decoded, approved JSONL bytes. `History.export()` produces
   a private rebuild copy containing the selected release objects. The owner must control access to
   the export itself. `restore` takes no service arguments. See the [invented producer](test_session_history.py).
6. `current()` must independently return the entire current pin or fail. `permit(sid, kind, bytes)`
   must return a Boolean from the approved checks for a `part`, `summary`, `prior`, `session`
   or private `analysis` input. It receives the original title and rendered summary separately.
   It must fail closed on unavailable decisions. Use the existing review and publication controls
   for any future integration. The test-only permissive callback has no authority outside the fixture.

## Refresh and failure behavior

Build `Views(new_source, permit, previous=pages)` at every new authoritative selection, even if Git did
not move. Replace the old instance only on success. The reader compares the complete inventory and
replays the prefix each time. It reuses per-session work by release, helper and commit inputs, approvals,
notes and applicable rates. It recomputes aggregate tables from the retained and new rows. Never apply
an event delta as authority. Late selections fail the current-pin check. A repeated selection adds nothing.

`Incomplete.state` distinguishes missing input, unavailable evidence, unknown or malformed data,
a stale selection, a hold and a withdrawal. A missing historical commit pin is unknown outside the
supplied range. In range, pending, unbound and withdrawn are separate answers. A positive and a
denied name for the same session and bytes fail the entire read closed. This includes earlier public
targets with bytes different from the initial rendering. An explicit exclusion, unrelated session,
private helper or recorded absence contributes nothing. Inspect the separate state counts, prior
selections and the counts of withheld and pending helpers in `coverage`. A pending selection or
helper gives partial Viewer coverage.

Review of `886199bb84c7` found that a [pending helper](../llm-dlc/regressions/esc-46000c8692ce49f29ef15b6d7d815b05.json) was left out of the
totals while the coverage said complete. The same guard failed its partial coverage assertion there
and passed on `0ad97457a09a`. The records and audit reported partial coverage with zero session rows
reread by the incremental adapter. The control used invented objects in a disposable tree.

An explicitly selected earlier public cut can remain while a **pending** extension awaits its read
receipt. A hold or correction cannot be treated as that pending extension. Recheck the earlier receipt.
For refused text use [whole-part omission](../llm-dlc/loops/zip-q38-results.md). A refused page may
reuse an independently permitted prior only with matching release, links, policy and helper inputs.
Otherwise omit it. A refused combined session fails the read. Never reuse an old URL to fill a gap.

## Reader compatibility

| Reader | Opt-in path and limits |
|---|---|
| Session index, notes and summary | `Views.sessions` and `history_summary` use approved metadata, the existing turn formatter, release links and full Git IDs. Private run copies, commit bodies and editor labels are outside this projection. |
| Session metrics, events and aggregate | `metrics.session`, `bounded` and `rollup` operate in memory. Prompt and command excerpts are blank in metrics. Exact prefixes supply line boundaries. Historical links survive even when a correction prevents line attribution. A representative Git ID groups an accepted ITL change. Older links without a group count by revision. |
| Scheduler and checks | `viewer_invalidations.session_changes` compares input stamps. `Views.verify` independently rebuilds and compares the pages, usage and totals. No landing rule or watched replay component changes. |
| Day, model, effort, price | `Views.read()["usage"]` groups actual calls, including unpriced calls. The Git Viewer estimates mixed sessions by multiplying shares. **Mixed-session buckets can change** while totals stay fixed. A missing required token count stops v2 export. Review this difference before switching. |
| Loop cost and time | `tool_time.history_report(views)`, `discover`, `load_entries` and `cost_inventory.session_evidence(root, history=views)` use approved brief assignments and checked main logs. No fetch. The tool-time report excludes helper time as before. |
| Revision lookup | `writer_trace.lookup(None, revision, history=views)` returns no maker names. `check_historical_links(older_git, repo, views)` checks known public references under all three roots at an old pin. It never trusts a historical URL. Qualified attribution stays with the private writer. |
| Archive state | The current verified release supplies an available URL or the public row says unknown. Denied rows have no public location. Only the private reader distinguishes the reasons. |
| [Viewer records](../llm-dlc/viewer-export.md) | `readers.read_sessions_bundle(git, repository=repo, history=views)` and `records_engine.HistoryRecords(git, repo, views, previous)` reuse v2 validation and aggregation. The latter replaces changed contributions and removes vanished sessions. `read()` returns a complete replacement set under the reported coverage. Issue dependencies are invalidated only. No queue injection, service cycle or outbox. |
| Snapshot | `viewer_snapshot.traces.collect_history(git, repo, views)` builds a fresh private session, usage-day and trace-archive audit in memory. Commit-day remains Git history. No live snapshot or publication. |
| Historical replay and documentation | For the original view, use the pinned Git revision and its original page links. Preserve `traces/`, `changes/traces/` and `llm-dlc/traces/` in the historical inventory. For current approval use the pinned lookup above. No old locator confers permission. |

### Remaining Git callers

These callers retain their present defaults. Check them again before activation.

| Callers | Why Git remains |
|---|---|
| `older/sync.py`, its `sync`, `check`, `adopt_logs` and `upload` commands, `trace_store`, `trace_publisher`, `trace_uploader`, `repo_context` and `sync_interfaces` | Current capture, validation, file rendering, storage and compatibility with existing checkouts. |
| `writer_commit`, `writer_workspace`, `writer_checks`, `writer_shadow`, `merge_resolution`, `held_line`, `writer_trace`, `checkpoint` | The live writer, held paths, trailer evidence, historical manifests, merge checks and checkpoint obligations remain authoritative until the separate commit integration. |
| `rules/landings`, `writer_projections`, `projection_history`, `session_table` | Path-based live scheduling, comparison of earlier generated commits and the old overview. Switching the trigger or retiring old pages is separate work. |
| `trace_publication`, `promotion`, `promotion_records`, `publication_guard`, `delegation` | Existing release eligibility, custody, tags and review checks, including old layouts. No change to a release decision. |
| `viewer_export.readers.read_pinned_bundle`, `disclosure`, `RecordsEngine`, `viewer_invalidations.classify_changed_paths`, `viewer_snapshot.traces.metadata/publications/collect/commits` | Production seeds, queue and issue joins, fences, durable cursor, commit inventory, full snapshot and delivery need the future release integration. |
| `tool_time` CLI, `cost_inventory` historical estimation, `vm_inventory`, `raw_logs_until_itl`, `profile_rules` | Existing local reports, frozen benchmark evidence, physical files and retention inventory. The new API does not replace storage accounting. |
| `doc_links`, `change_log`, `finding_numbers`, `final_review`, `preparation_upgrade`, `script_inventory`, `job_copies_until_itl`, `default_run` and `tests_leave_nothing` | Old document destinations, file classification, exclusions and test write guards still need the historical paths. |
| `replays/conflicts`, `replays/manifests` and archived verification experiments | Reproduce their original Git inputs and recorded decisions. Do not reinterpret them with today's approvals. |

## Reproduce and judge readiness

From the checkout root use an empty environment and invented inputs only.

```bash
umask 077
D=$(mktemp -d "$HOME/.cache/in-the-loop/session-readers-XXXXXXXX")
mkdir -p "$D"/{home,tmp,state,archive,store,lists,cache,config,data,transfers}
env -i PATH=/usr/bin:/bin LANG=C.UTF-8 HOME="$D/home" TMPDIR="$D/tmp" \
  XDG_STATE_HOME="$D/state" XDG_CACHE_HOME="$D/cache" XDG_CONFIG_HOME="$D/config" XDG_DATA_HOME="$D/data" \
  ITL_ORIGINALS_HOME="$D/archive" ITL_ORIGINALS_CACHE="$D/lists" ITL_ORIGINALS_STORE="dir:$D/store" \
  ITL_TRANSFERS_HOME="$D/transfers" ITL_ORIGINALS_UPLOAD=manual ITL_HOOKS=off ITL_UNDER_TEST=1 \
  PYTHONPATH=.:llm-dlc/tools:lib/tools PYTHONDONTWRITEBYTECODE=1 python3 lib/tools/test_costs.py run \
  factory/test_session_history.py factory/test_session_views.py factory/test_session_readers.py
```

The [adapter comparison](test_session_readers.py) starts with six generated files, removes all six
and retains an independent old-range check. Three of six session identities contribute. One approved
uncommitted session counts. A private helper, excluded scratch and unrelated uncommitted session do not.
A [separate control](test_session_views.py) adds five input tokens from a public helper exactly once.

| Same Git pin | Release objects read | Decoded bytes read | Sessions reused | Viewer sessions read | Input / output | Unpriced calls |
|---|---:|---:|---:|---:|---:|---:|
| Initial | 3 | 998 | 0 | 3 | 27 / 4 | 0 |
| Append | 1 | 666 | 2 | 1 | 34 / 7 | 1 |
| Duplicate | 0 | 0 | 3 | 0 | 34 / 7 | 1 |
| Correct | 1 | 666 | 2 | 1 | 32 / 8 | 1 |
| Reprice | 1 | 666 | 2 | 1 | 32 / 8 | 0 |
| Edit note | 1 | 666 | 2 | 1 | 32 / 8 | 0 |
| Withdraw | 0 | 0 | 2 | 0 | 16 / 2 | 0 |

These are source reads during refresh. They exclude export, validation of the complete prefix,
in-memory prefix hashing, aggregation and the independent rebuild. A separate process reproduced the
full append view from the pinned copy. The fixture gives no production throughput estimate.

**This v1 rehearsal cannot cover the whole repository in one copy.** The logical journal is bounded at
1,024 events (about 110 individually released bindings in this example). Each decoded object and the
whole portable copy are limited to 64 MiB. Base64 leaves less than 48 MiB for log bytes. The reader
holds projections in memory. Before a switch, agree a checkpointed, paged and streaming representation,
verify the declaration and cutover versions, inventory the full historical range independently and
measure real resource limits under separate authorization. Join the commit and release readers, check
the current approval fence at delivery and obtain the user's decision on mixed usage days. No live
export, migration, cleanup or change of authority follows from this exercise.
