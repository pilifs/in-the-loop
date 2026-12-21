# Measure ITL evidence coverage

An independently confirmed write and a later reuse can leave one job and one result.
If only the reuse reached ITL, the collector can identify the work but cannot identify who created it.
The [reader](tools/evidence_coverage.py) checks these questions separately.

## Try a missing write

Use a trusted local ITL executable with snapshot support from the [factory walkthrough](factory-events.md).
Choose an empty private directory outside Git, jj and ITL state.

```sh
umask 077
export TMPDIR="$HOME/.cache/in-the-loop"
mkdir -p "$TMPDIR"
lab=$(mktemp -d)
itl="$PWD/engine/target/debug/itl"
python3 -IB llm-dlc/tools/evidence_demo.py --itl "$itl" --out "$lab/capture" --omit write
python3 -IB llm-dlc/tools/evidence_coverage.py report --itl "$itl" \
  --manifest "$lab/capture/manifest.json" --out "$lab/report"
```

The [fixture](tools/evidence_demo.py) submits a local two-line count twice, collects once,
and imports the receipt twice in another disposable checkout. Reimport must add zero events.
The worker and independent receiver are gone before the report runs. No provider, proof,
network access or live queue is needed. Use `--omit none` or `--omit both` with fresh destinations
to check the other cases. Expect respectively zero, one or two missing calls for
`none`, `write` and `both`. All three have one verified result. This fixture supplies no submitting turn.

The terminal shows counts. Keep the entire output directory private. It holds `summary.txt`,
a versioned `report.json` and, when a stream was readable, `tags.json`. Only the new
output directory changes. An invalid required input fails the command. A successful
report may still be partial. Read its findings, completeness fields and cutoffs.

## Use independent sources

The fixture's manifest and native JSON are working examples. Use a fresh owner-only folder
per capture. Acquire [snapshots](../engine/cli/README.md#replay-privacy-and-removal)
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
either write. Do not loosen permissions to close a gap.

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
