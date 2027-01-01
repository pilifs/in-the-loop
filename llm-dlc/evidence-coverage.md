# Measure ITL evidence coverage

An independently confirmed write and a later reuse can leave one job and one result.
If only the reuse reached ITL, the collector can identify the work but cannot identify who created it.
The report lists runner completions in `runnerFinishes`. Its receipt links
can cross journal boundaries only when the job, attempt, source, outcome,
available specification and staged result digest agree. A finish without
a matching collector receipt does not count as a result. Each link identifies
the stream and occurrence included in this interval.

When an independent roster names the exact writer publication already mirrored
in the journal, the accepted judgment keeps both the native reference and the
ITL event ID. Equal review bytes at different revisions remain distinct.

The [reader](tools/evidence_coverage.py) checks these questions separately.

## Try a missing write

Use a trusted local ITL executable with snapshot support from the [factory walkthrough](factory-events.md).
Choose an empty private directory outside Git, jj and ITL state.

```sh
umask 077
export TMPDIR="$HOME/.cache/in-the-loop"
mkdir -p "$TMPDIR"
lab=$(mktemp -d)
itl="$PWD/core/engine/target/debug/itl"
python3 -IB llm-dlc/tools/evidence_demo.py --itl "$itl" --out "$lab/capture" --omit write
python3 -IB llm-dlc/tools/evidence_coverage.py report --itl "$itl" \
  --manifest "$lab/capture/manifest.json" --out "$lab/report"
```

The [fixture](../factory/older/evidence_demo.py) submits a local two-line count twice, collects once,
and imports the receipt twice in another disposable checkout. Reimport must add zero events.
The worker and independent receiver are gone before the report runs. No provider, proof,
network access or live queue is needed. Use `--omit none` or `--omit both` with fresh destinations
to check the other cases. Expect respectively zero, one or two missing calls for
`none`, `write` and `both`. All three have one verified result. This fixture supplies no submitting turn.

The terminal shows counts. Keep the entire output directory private. It holds `summary.txt`,
a versioned `report.json` and, when a stream was readable, `tags.json`. Only the new
output directory changes. An invalid required input fails the command. A successful
report may still be partial. Read its findings, completeness fields and cutoffs.

## Follow a managed brief through collection

From the integration checkout, supply the absolute path to the trusted recorder and
a new private output location outside any checkout. The following reads the worker's
sealed copies and takes a private integration snapshot. It never starts the runner,
collects a job, writes a contribution assertion or changes an original observation.

```sh
umask 077
export TMPDIR="$HOME/.cache/in-the-loop"
mkdir -p "$TMPDIR"
trial=$(mktemp -d)
python3 -IB llm-dlc/tools/recording_archive.py export --brief "$brief" --itl "$itl" \
  --integration --out "$trial/capture"
python3 -IB llm-dlc/tools/evidence_coverage.py report --itl "$itl" \
  --manifest "$trial/capture/manifest.json" --out "$trial/report"
```

[The exporter](tools/brief_evidence.py) takes job IDs from the scoped requests
and independent roster. It checks available job specifications and collector receipts
at one pinned writer revision. A receipt can precede landing of the worker's job file.
A missing file stays unknown. Only exact receipt bytes and matching work identities
can yield a verified result. This selection cannot find a call missing from both sources.
The output contains whole journals, which may include other work. Keep the directory private.

Use `python3 llm-dlc/tools/managed_recording.py status --worker FOLDER` from
integration to inspect a proposed worker, including the original domain checkout
for a review. `workerMissing` covers the required protocol. The controller checks
the client launcher the loop calls and, on split checkouts, its implementation
in `build/orchestration/clients`. Earlier workers keep the implementation in the launcher.
All other tools must be at their declared paths. `workerFeatures`
reports whether the controller found optional source markers for both the
caller and adapter. A false value includes unreadable or indirect files.
The launch freezes these hints in the leg policy and recording declaration.
A missing field in a historical leg means unknown. These checks neither
execute worker code nor authorize new paths.

When attempt recording is enabled for a managed worker, a separate private
activity directory stores one dispatch receipt per client attempt and one
receipt per plan check with questions or applied revision. The roster retains
the digest of the prompt, never its text. A repeated check can cite the same
plan fact. Dispatch receipts carry the selection, invocation and leg IDs so
a second attempt with the same prompt cannot repair an earlier gap.
In mixed exports the reader applies those additional keys to managed records
only. If the same selection also matches a legacy prompt receipt, that
legacy match is ambiguous. An incomplete managed identity stays unknown.
A denied roster write reports a gap and leaves the command running. Missing
or rejected plan requests without an action remain in the operation counts
where observed. Neither roster guarantees completeness.

The adapter records a failed dispatch receipt on `ContextSelected`, a plan
receipt failure on the physical `PlanOperationFinished`, and a job receipt
failure on the direct or batch attempt. `rosterError` is `denied` on a permission
or read-only filesystem error and `unconfirmed` for other write failures.
No paths or exception text are recorded. A repeated plan check can share
a plan fact while only one receipt write fails. The report counts these
write failures separately from observations with no independent match.
An absent match by itself cannot diagnose a permission error.

In a workspace-write sandbox the worker can have access to its journal
while the private receipt directory remains read-only. The controller's
dispatch observer runs outside that sandbox. Check the two sources separately.
Do not repeat a plan revision or job submission to fill a recording gap.

A `commits[].suggestedLink` is an argument list for a person to review in the
original worktree. It requires a unique submission on a bound, completed turn,
a full commit on the admitted line and no known assertion history for that
commit. Check the contributor's actual work before linking. Reporting never
executes a suggestion or reverses a withdrawal.

For project work add `--java` to the `export --integration` command. The private
`javaReadback` list gives the review digest, execution and registration pins,
and the reconstructed judgments by claim and side. The source is one admitted
tree. Older jobs without `projectWork` need one declared case runs directory
and matching inputs in the job's exact source commit. A different job for
that same case cannot borrow the review. An unavailable readback has no judgments.
Use a fresh export after the missing edition lands. The report keeps these
exhibits separate from journal coverage, publication and delivery.
No JVM runs during export or replay.

Read `summary.txt` by phase and turn. Each candidate line gives the submitting
phase from the matching worktree and selection, presence on the admitted line,
individual writer outcome and invocation link status. A merge can include a
candidate while its individual outcome remains unconfirmed. Multiple trace
trailers can reflect other sessions active in the same checkout.
The summary separates unmatched observations, receipt write errors and the
first missing review evidence in ITL. A missing independent match does not
establish that the journal dropped an event.

The following fields in `report.json` distinguish
what each source can establish.

| Field | Evidence |
| --- | --- |
| `controllers[].results` | Top-level provider results and compact turns, with steps, duration and cost when measured. A priced subtotal excludes missing results. |
| `controllers[].cycleDecisions`, `compactionPolicy` | Decisions consumed by the loop, references to conductor questions, and what happened to requested compactions. |
| `clients.observations[].work` | Matched receipts attributed to a single write or resubmission on this turn. Reuse and ambiguous requests remain visible in `results[].requesters`. |
| `results[].status`, `results[].readinessVerdict` | Every matched receipt contributes once to the execution status counts. Missing or unrecognized statuses count as unknown. A resolution job can fail and also withhold readiness. The separate readiness count refers to those same receipts. |
| `admissionRefusals`, `results[].decisions` | Opt-in live records and historical decisions pinned by the receipt. These may overlap. Older missing-input messages can mean the runner did not recognize a file. |
| `commits` | Candidate and selection, exact writer attempt outcome when observed, Git ancestry at the admitted line, and active invocation assertion IDs in the worker snapshot. An empty assertion list means checked and unlinked. Null means unchecked. A merge can include the candidate without an individual writer landing. |
| `queue` | Entry history by the hashed brief name, preparation generations and separately marked global holds or resumes. Name history may span multiple revisions. These records never establish who launched a leg. |

A writer sample can lag a completed collection. Missing observations remain missing
at that cut. Use a later export and compare the two manifests. The independent
receipt references use content digests, so an unrelated landing alone cannot add
a receipt. Receipt scratch uses the export's parent directory. Export checks the
enriched metadata before publishing the directory and reuses the verified journal reads.

For Claude, `clients.observations[].streamStatus` distinguishes an open stream,
a capture failure and a verified stream with zero calls. The latest `progress`
holds provisional top-level counts and the comparison with confirmed stdout.
A disagreement stays visible and contributes no extra tools. Permission mode
comes from the managed command. The effective sandbox and grant remain unknown.

Built-in policy v6 recognizes `tool-failed`, `tool-cancelled` and `capture-failed`
on `opencode-stream` and `pi-stream`. A cancelled tool keeps its cancellation tag
even with a nonzero exit. The policy retains `claude-progress`, `claude-permission-auto`,
`claude-stream-observed`, `admission-refused` and the loop rules marker (`loop=v1`).
Cycle tags preserve the decision and its basis, such as `cycle-watcher-continue`,
`cycle-timeout-stop` and `cycle-not-asked`. Compaction tags distinguish outcomes
such as `compaction-skipped-auto` and `compaction-failed`. A top-level result
produces `loop-turn-completed`, `loop-turn-failed` or `loop-turn-unknown`.
Tags carry no verdict prose and confer no evidence of a controller binding.

For an earlier tag policy, rerun the
report on the pinned copies in a new directory without `--previous-tags`.
The new file then supports incremental updates. Earlier files stay untouched.

## Use independent sources

The fixture's manifest and native JSON are working examples. Use a fresh owner-only folder
per capture. Acquire [snapshots](../core/engine/cli/README.md#replay-privacy-and-removal)
with the trusted binary in each confirmed worktree. Save each returned path, replay it,
record its offline head, and retain it unchanged. Check the brief, revision and digest
against native controller receipts before including a run. A time window or reused
session alone cannot establish that binding.

An `itl-evidence/v1` manifest contains a nonempty `scope` object, UTC capture time `utc`,
SHA-256 of the trusted executable in `binary`, and a `streams` array.
`native` is a private, relative JSON path. `nativeSha256` pins its exact bytes.
Keep file permissions at 0600 and directory permissions at 0700.
Supply the trusted absolute executable yourself. The manifest cannot select a program.
The reader checks pins and structure. The operator supplies the independently verified
exports and establishes their origin and completeness.

Each stream has a stable `stream` equal to the snapshot directory name, its own `utc`,
and `priorImports` of `known`, `excluded` or `indeterminate`. A verified stream has
`status: verified`, relative `copy` and `head`. Optional `after` excludes earlier activity
while allowing earlier registrations as context. Otherwise record `busy`, `pending`,
`denied`, `missing` or `unavailable`. Never recover a live writer to fill in a report.

The native export requires `calls` and boolean `exhaustive`. Use an empty array and
false when the call roster is unknown. Each independent record needs a stable `ref`.
Store its provenance and cutoff in `sources`. Set `due` to true only when independent
evidence establishes that an observation was expected by this particular stream cut.

| Native array | Accepted evidence |
|---|---|
| `legs` | Scopes a brief to verified controller commands. Supply stream, repository, command, run, phase, session, parent, memberGeneration and brief with briefId, revision and definitionSha256. Omit for unscoped fixtures. |
| `turns` | Attempt receipts keyed by stream, session, client, number and promptSha256. A confirmed session binding is a separate question. |
| `plans` | Physical checks keyed by stream, case, kind, planSha256 and selection. Two identical checks can share a fact. A blocked check has its own kind. |
| `calls` | One entry per physical attempt with stream, attempt, route and job for direct or batch for batch. Optional rows carry actual returned work and action. |
| `jobs`, `history` | Job and normalized spec digest, optional registered batch object, or individual history entries naming job, batch, row and work. A map cannot count calls. Lean manifest rows follow the batch rules. |
| `results` | Checked collector export with job, receipt digest, sourceCommit and normalized spec digest. Include attempt, status, batch, stream and admission or collection times when known. Set assessment to inapplicable for known non-assessment work. |
| `registrations`, `editions`, `deliveries` | Case and planSha256, accepted case, reviewSha256, revision and exact receipt triples, or a separate acknowledgment naming those same pins and edition reference. Scope an ITL edition event to its stream. |

The reader uses the factory validators on each stream. It keeps source observations,
projection gaps and independent references separate. A selected receipt without a
matching qualified judgment cannot complete a review chain. No report grades proof correctness.

For a managed brief, the reader uses the specific controller leg associated with
each turn. An unfinished turn on a closed leg remains unknown while an open leg
can still produce a result. Unrelated native hook gaps stay outside the brief.
A submission can cite the selection, supplied context or thread binding of the
same verified turn. An earlier observation can supply this context or the
admission time for a new receipt across a lower boundary. It does not count
as a new call. Disputed start and return contexts cannot establish a writer.

## Compare two cuts

Use a later capture with the same scope and lower boundaries. This can also be the same
snapshots with an independently recovered native export. Use a fresh output each time.

```sh
python3 -IB llm-dlc/tools/evidence_coverage.py compare --itl "$itl" \
  --baseline "$lab/capture/manifest.json" --later "$lab/later/manifest.json" \
  --previous-tags "$lab/report/tags.json" --out "$lab/comparison"
```

The answer retains both readings, identifies newly visible and no-longer-visible
references by stream and occurrence, and separates additional independent records.
Later collection can be normal progress. A new association never changes the earlier answer.
If the stream roster or tagging policy has changed, omit `--previous-tags` to rebuild.
The comparison always verifies and reconciles both cuts. Only tag classification is incremental.

## Enrich events as the reader receives them

An application that owns its event schema can include `"itlTags": ["requires-review"]` in
its data when creating a new occurrence. Never change the contents of an already committed
occurrence. The [tagger](tools/evidence_tags.py) also recognizes failed tools, interrupted
turns, blocked plans, reuse and other common observations from their source and kind.
Use `--rules FILE` on either command to add exact, typed matches. For example, save this JSON.

```json
{"schema":"itl-tag-rules/v1","rules":[
  {"tag":"inspect-change","kind":"ToolFinished","data":{"tool":"file_change"}},
  {"tag":"first-write","kind":"JobResolved","source":"jobs/direct","data":{"file_action":"write"}}
]}
```

For arbitrary criteria, import `evidence_tags` from the tools directory and supply trusted
Python functions explicitly. Use the same checked snapshot tuples as the report.
The optional agent interface below uses a local stand-in.

```python
def classify(stream, event):
    data = event["data"]
    if event["kind"] == "ToolFinished" and data.get("exit") in (124, 137):
        return ["check-resource-limit"]
    return []

def standin(metadata):
    return ["triage"] if metadata["category"] == "tool-failed" else []

state = evidence_tags.update(
    private_folder / "tags.json", [(stream_id, history, copy, head)],
    callback=classify, callback_version="limits-v1",
    agent=standin, agent_version="triage-v1")
```

The callback receives a private copy of the event. The classifier receives only fixed
categories and recognized kind, tool and status values. Neither function is loaded from
an input file. Use side-effect-free functions and bump their versions when logic changes.
A failed pass keeps the old file intact. Updating an unchanged cursor invokes neither function.
This is a local extension point. No provider request, background service or transcript access
is part of the report.

Tags cover the **whole verified snapshots**, including any unrelated sessions and older history.
Every tag names its stream, event and origin. The file pins the rules, callback versions
and inclusive per-stream cursors. Its checksum detects damage. Tags support filtering and
triage only. They cannot supply a missing event, confirm a requester or alter coverage counts.

## Observe submission attempts before publication

For a cooperating command, set `ITL_EVENT_ATTEMPTS=1` in addition to
`ITL_EVENT_CLI` or a guarded `itl run --events` launch. For a managed run, the
controller sets `ITL_EVENT_ATTEMPTS=1` alongside `ITL_EVENT_LEGS` before
starting a fresh leg. The handoff strips inherited context. Only successfully
bound, wrapped turns receive the new settings. Unwrapped turns, compaction,
dry runs, failed validation and ordinary submissions keep their previous behavior.

An optional `ITL_EVENT_ATTEMPT_ROSTER` names an existing, dedicated 0700 directory
outside repositories and ITL state. Each validated attempt can leave a private
receipt there before writing an ITL observation or publishing work. A caller
who has write access could alter or withhold records. The roster is independent
of ITL append success, shares the submitting process and establishes a lower
bound. It cannot demonstrate that every call was seen. A sandbox may deny
either write. Do not loosen permissions to close a gap. A conflicting receipt
file stops roster loading. Preserve both copies and verify their identities
before using the roster. A malformed recorded start with the expected key is
invalid and does not count as a missing call. If a submission cites a
rejected start, the report lists the rejected references in `invalidStarts`.
The returned rows stay visible as disputed. A separately verified collector
receipt still establishes the result, but this submission cannot establish
who wrote the job.

The [observer](../jobs/job_attempt_events.py) records `JobSubmissionAttempted`
and `BatchSubmissionAttempted` with a physical attempt ID. The later
`JobSubmitted` or `BatchSubmitted` links to that start when confirmed.
A request for reuse can differ from the stored specification. The resolution
still identifies the actual work returned. Multiple batch rows share one start.
An interrupted call can have durable job files without a published map.
The reader leaves that outcome unconfirmed. If an append loses its reply, the
observer performs a single bounded lookup of the whole group. It never repeats
the original command or retries an ambiguous append.

To include this evidence in a new private capture, use the
[roster reader](../jobs/attempt_roster.py) with the verified snapshot stream ID
and a directory dedicated to this trial. Copy its returned records into the
native export before computing `nativeSha256`. Verify scope and the source
cutoff independently. The evidence reader never searches the host for receipts.

```python
from attempt_roster import calls  # from jobs/
native["calls"] = list(calls(roster_folder, stream_id))
native["exhaustive"] = False
```

An absent event stays unknown unless an independent cutoff establishes that
it was due. A recorded start and a confirmed return count as one physical call.
The report separates `recordedStarts`, `unconfirmedSubmissions`, resolutions,
result pins and requesting turns.

## Follow live activity

Start with an initialized ITL worktree. Choose a fresh, private directory
outside the worktree and journal. No agent runs unless a Python caller supplies
a classifier explicitly. The terminal prints only counts.

```sh
umask 077
output=$(mktemp -d "$HOME/.cache/in-the-loop/tags.XXXXXXXX")
python3 -IB llm-dlc/tools/evidence_follow.py --itl "$itl" \
    --worktree "$PWD" --out "$output/tags.json" --interval 5
```

Repeat `--worktree` to include another journal. Use `--once` for one poll or
`--polls 3` to stop after three polls. Ctrl+C stops the reader. Resume with the
same arguments. An idle poll uses file metadata to avoid replaying a journal.
A moving stream is processed through one verified head at a time, with later
appends deferred to the next poll. A failed read never promotes a partial file.

The [Python generator](tools/evidence_follow.py) accepts the same rules and
versioned callback or agent arguments as the offline projection.
Callbacks run synchronously. Keep them bounded and side-effect free.
After a failure they can see the same events again. Timing, network access and
the privacy of external integrations are the caller's responsibility.

The built-in policy also recognizes native session boundaries, tool categories,
reported failures and pre-publication job attempts. It also marks writer
scans, blocked deliveries, queue transitions, accepted review checks, runner
outcomes, plan operations and test results. Earlier tags stay reproducible
with the corresponding reader. Start a fresh file for v6. When the rules and versions match,
pass a saved file as `--previous-tags` for a report on snapshots containing
those cursors. Live identity checks cover the local directory and events file.
The offline reader checks the copied journal history and removes those
machine-specific identities from the new file. All tags are advisory.

## Count plan operations and test runs

When both `ITL_EVENT_CLI` and `ITL_EVENT_ATTEMPTS=1` are set, a plan check
or revision gets a fresh `PlanOperationAttempted` occurrence. A matching
`PlanOperationFinished` records the outcome. A blocked check can exit zero.
Rejections, failures and applications are distinct. If the command cannot
write its output after a check or revision, the operation reports `failed`.
The original plan fact and any receipt denial remain visible. Check the
plan in force before retrying a revision. The observer pins the case and
stable plan where available. An interrupted command or changing plan
can leave the result unconfirmed. Reading a plan and previewing an edit
produce no operation pair.

In a report, `plans.observedCalls` counts starts within the selected interval.
`plans.operations` can also contain the completion of an earlier start, marked
`prior`. A result must cite the exact attempt and the same input references.
Two calls can share one fact in `plans.observations`. Only the independent
roster can increase `plans.knownCalls`. No complete denominator is inferred.

The same opt-in records `TestRunRequested` before the outer
`test_costs.py run` waits for the lock, and `TestRunFinished` after it releases
the lock. The result includes the run ID, scope, outcome, counts, retry count,
tree check when available and a digest of the private run document. To verify
the digest, parse the JSON, serialize with Python's `json.dumps` using
`sort_keys=True, separators=(",", ":"), allow_nan=False` and hash its UTF-8
bytes with SHA-256. Logs, arguments, case names and host paths stay out of
the observation. A missing result does not establish failure. A successful
empty selection reports zero targets.

`test_costs.py python FILE` isolates the file before import and never sends
test fixture activity to the enclosing launch. Add `--out FILE.jsonl` to keep
the per-test measurements. The regular tier runner also isolates test children.

## Read runner attempts

On the runner host, select an authorized state directory and exact job IDs.
Run in the worktree whose ITL journal should receive these observations.
Use the state directory containing `attempts/`. Keep the journal private.

```bash
python3 -IB jobs/attempt_observer.py --state "$runner_state" --itl "$itl" --job "$job"
```

The [reader](../jobs/attempt_observer.py) accepts up to 64 distinct job IDs
and 256 attempt records in total. It reads local `attempt.json` files only.
It never probes a PID, follows a linked directory, opens a job log, contacts
the runner or requests work. Repeat the import to record later changes.
A gap returns exit 1. Invalid selection or an unconfirmed import returns 2.

`RunnerAttemptOpened` identifies the runner's own attempt and predecessor.
`RunnerAttemptSpecified` adds the selected specification digest when available.
`RunnerAttemptFinished` and `RunnerAttemptInterrupted` require an explicit
native record. `RunnerAttemptObserved` pins the record and reports capture
and available preparation and interpretation states. An open attempt alone
cannot establish that a step ran. Execution evidence, result collection and
archive verification have separate authorities.
