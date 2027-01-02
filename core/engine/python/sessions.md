# Read a supplied session without hooks

Run `itl python --sessions .` in a fresh script directory. This writes an `itl_sessions/` package
from the binary. Python 3.11 and its standard library suffice after export. In this checkout use
`PYTHONPATH=core/engine/python` instead. No harness, project, journal or hook is needed.

Use a directory you control. Both `itl_sessions` and `itl_sessions.py` must be absent,
including dangling links. ITL stages the files beside the destination and publishes the
complete package with a single rename that refuses to replace an existing entry. A killed
writer can leave a hidden `.itl-sessions-*` directory. You can retry without touching it.

## Use the exported names

Import from `itl_sessions` in a fresh Python process. The package contains the readers
and their shared types, with no Factory, launcher process or provider dependency.
Use Python 3.11 or later with the standard library's SQLite module. The invented
Antigravity database also requires SQLite serialization support.

| Task | Public names |
| --- | --- |
| Read supplied Claude or Codex records | `claude`, `codex`, `read_jsonl`, `Reading`, `ReadGap`, `Observation`, `Snapshot` |
| Interpret outcomes and compare a pinned report | `command_outcome`, `NATIVE_GAPS`, `compare` |
| Select roots in a [frozen invented project](session-sources.md) | `discover`, `Selection`, `Root` |
| Read an [invented SQLite image and companion](antigravity.md) | `antigravity`, `AntigravityReading` |
| Reconcile a supplied family | `read_thread`, `Thread`, `reconcile`, `claude_helper_events` |
| Check [responses and token counts](responses.md) | `responses` |
| Compare [attempts](attempts.md) with [turn records](turns.md) | `row`, `identity`, `explain`, `AttemptLink`, `compare_attempts` |
| Update a [disposable index](session-index.md) | `family`, `pin`, `Commit`, `refresh`, `refresh_selection` |

The [same consumer](test_session_package.py) exercises the source module and the
package produced by the CLI in an empty directory. Exporting performs no discovery.
Only call `discover` with an explicitly supplied, frozen, invented project. The
[trial index](session-index.md) writes to the supplied disposable connection.
No helper, attempt or commit binding follows from an import.

## Try an interrupted write

This example uses an invented Codex rollout. The first read stops just before the final newline.
The second read sees the finished command. Repeating it gives exactly the same answer.

```python
import json
from itl_sessions import read_jsonl, compare

meta = {"type": "session_meta", "payload": {"id": "trial"}}
command = {"type": "CommandExecution", "id": "one", "exit_code": 7}
end = {"type": "event_msg", "payload": {"type": "item_completed", "item": command}}
data = b"".join(json.dumps(row).encode() + b"\n" for row in (meta, end))
source = dict(stream="trial/worktree-a/root", generation=1, policy="example/v1")

first = read_jsonl("codex", "trial", data[:-1], **source)
assert first.snapshot.rows == 1 and first.pending_bytes > 0
now = read_jsonl("codex", "trial", data, previous=first, **source)
assert now == read_jsonl("codex", "trial", data, previous=now, **source)
tool, = compare(now.snapshot)["tools"]
print(tool["state"], tool["native"][0]["status"], tool["native"][0]["exit"])
```

Expect `native-only failed 7`. The native log tells us about the failure. With no report,
`compare` includes a `no-hook-report` gap. To compare the same operation against hooks, pass an
already selected [tool report](../cli/README.md#read-recorded-tools-in-a-program) as the second
argument. Its session must match, and it must carry a full head. Keep both inputs pinned.
A hook match cannot establish who made a commit.

Use the same immutable input to index this cut in a disposable database.

```python
from contextlib import closing
import sqlite3
from itl_sessions import family, pin, read_thread, refresh

root = read_thread("codex", "trial", data, **source)
member, = family((root, data))
with closing(sqlite3.connect(":memory:")) as db:
    view = refresh(db, [member])
assert view["sources"][root.stream]["pin"] == pin(member)
```

## Refresh an approved source

The host authorizes and obtains one immutable snapshot. Respect current scope, exclusions,
corrections and withdrawals before each read and before showing a result. Pass the complete
UTF-8 JSONL as `bytes`. Use a distinct `stream` for each repository, worktree and physical
source, increment `generation` on rotation and change `policy` when the rules change.
Those labels let the reader detect mixed inputs. Only the host can decide if access is allowed.

- A [Reading](itl_jsonl.py) keeps the decoder version, stream and policy handles, generation,
  SHA-256 of the complete prefix, byte offset just past its final LF and count of pending bytes.
  Its [Snapshot](itl_session_types.py) keeps one-based physical row and block positions. Blank,
  malformed or duplicate-key records and numbers that overflow to infinity occupy a row and
  leave a gap. An unterminated tail awaits
  the next read, even if it parses.
- Pass the prior, unmodified `Reading` from the same process as `previous`. The reader checks
  the entire old prefix and decodes only new complete rows. Replace the previous view as a unit.
  A later Claude start can clear a hint. A late Codex fork marker can invalidate earlier effects.
  Keep the old reading separate for any permitted historical comparison.
- Catch `ReadGap` on a rewrite, truncation, different source, generation, policy or decoder, or
  a size limit. Mark the current view unavailable. Never carry the old result forward as current.
  Both JSONL readers now use version 2. Start with a fresh read after upgrading from version 1.
  A fresh read without `previous` begins an independent observation. The bounds are 64 MiB,
  100,000 complete lines and 4 MiB per line excluding LF, including an unfinished last line.
  Prefix verification costs time proportional to the covered bytes.
- Keep all results private. The in-memory state contains linkable handles. It is unsuitable
  as a receipt or an input from an untrusted caller. The JSONL reader performs no discovery,
  permission checks, durable storage, callback delivery or publication.

## Use already decoded rows

[`claude(session_id, rows)`](itl_claude.py) reads root tool blocks.
[`codex(session_id, rows)`](itl_codex.py) reads root command and file-change effects.
These functions return a `Snapshot` directly. The caller handles framing and bounds.
Pass a placeholder for a damaged row. A nested or uncertain source can leave gaps or
withhold the effects. A named result may arrive after other calls.

[`compare(snapshot, report=None)`](itl_sessions.py) retains both sources. Inspect `gaps` alongside
`counts`. An `agree` pair has consistent known outcomes. A `partial` pair lacks evidence.
A `conflict` preserves contradictory claims. `native-only` and `hook-only` identify unmatched
operations within the inputs. Neither timing nor row order pairs a call. The [turn reader](turns.md)
handles launcher evidence separately.

## Check one family of supplied threads

The [lineage reader](itl_lineage.py) is a trial on [invented inputs](test_lineage.py).
It uses a separate versioned cursor. The existing root readers and their version 2 cursors
keep their interpretation. The caller supplies the authorized family, distinct streams,
a common policy and the exact parent cut. A matching ID grants no access.

Call `read_thread` with the arguments of `read_jsonl` for the root. For each child also
pass that root as `parent` and select one of the following cases.

- With `kind="fork"`, supply the complete parent bytes through that cut, then the new
  session's marker and rows. The trial uses a Codex `session_meta` naming `forked_from_id`
  or a Claude `derived-from` naming `sessionId` and `parentSessionId`. The prefix must
  match byte for byte. The reader does not interpret provider ordinals.
- With `kind="helper"`, supply a separate stream of new work. Codex needs its own
  `session_meta` with `source="subagent"` and `parent_thread_id`. Claude keeps the root
  session. Pass `agent_id` and mark each row with the same `agentId` and `isSidechain=true`.
  To check hook ownership call `claude_helper_events(thread, report, events)` with an
  authorized event reader. It checks both ends with `lookup` at the report's pinned head.
  Missing or conflicting evidence leaves the association unknown.

Resume with `previous` for that thread and the same parent cut. On `ReadGap`, keep the last
reading separate and report the gap. Replace each view as a whole. A late conflicting marker
can withdraw earlier attribution. Pass the latest views to `reconcile(root, helper, fork)`.
Each key in `actions` identifies one thread and one call. Its observations retain their
one-based physical rows and block positions. Check `gaps` for conflicting phases and uncertain
history. A copied prefix adds no actions. An identical cut can be supplied twice. Conflicting
cuts for one thread require resolution by the caller.

### Recheck the lineage boundaries

At `04ba570c9f81` three invented controls in [the lineage tests](test_lineage.py)
failed in run `d0eb82272dea4fdfb2bca50905e1069b`. All nine methods passed after the
corrections in run `35aa497d8ad646cfbfb9aae55919a789`. Start a fresh thread reading
after upgrading the trial cursor to version 2.

- One source could be counted under a parent and a child, or under two siblings.
  Compare `Thread.stream` within the root family. Keep the session-specific cursor too.
- An identical root cut supplied by a second read was rejected. Compare cuts across
  distinct objects and refuse a conflicting root.
- A Claude fork marker with explicit `isSidechain=false` lost its new actions.
  The absent flag and false now agree. Numeric zero still leaves an ownership gap.
