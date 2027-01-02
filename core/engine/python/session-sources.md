# Find root streams in a disposable project

[Source discovery](itl_session_sources.py) rehearses [S1.3](../../../session-restructure.md#parallel-handoff)
on the [invented producer layout](../../../build/publication/sessions/session_sources.py).
Run the [tests](test_session_sources.py) through the quick test procedure. The trial uses no client,
commit history, installed settings, home lookup or live comparison. The [offline package](sessions.md#use-the-exported-names) exports the same trial.

```python
from itl_sessions import discover

scope = dict(repository="example", worktrees=[project / "checkout", project / "other"],
             policy="trial-v1", retention_days={"claude": 30, "codex": None},
             excluded={"quiet"})
first = discover(project, **scope)
again = discover(project, previous=first, hint="quiet", **scope)
assert first == again  # unchanged fixture
```

Supply an absolute, frozen project with a `producer` directory and the complete list of sibling
worktree directories. The caller owns this scope, the setting values and the policy version.
Use made-up inputs only. The hint argument is ignored, even when it names an excluded file.
Each scan starts at the selected stores and checks complete JSONL records, including late
contradictions. It skips an unfinished last line. A file without a complete line is a gap.

- **Claude** uses the encoded project folder and direct JSONL files. Require a recorded
  directory. Even an unlisted worktree can have the same encoded folder name.
- **Codex** uses dated rollout files and the first session metadata. Check the UUID, worktree
  and helper markers. A conflicting later directory or a missing subdirectory leaves a gap. Keep helpers and the worktree's `.scratch` area outside this selection.
- **Antigravity** uses a frozen conversation summary and both parent relations. Select the full
  transcript when available, otherwise the short one. The summary identifies companions only.
  The [S3 reader](antigravity.md) needs separate step evidence.

## Interpret the selection

`retention_days` names the approved stores. Use a positive day count, `"cleanup-off"`, or
`"logging-off"`. Logging off omits the whole store and appears in `logging_off`. An unknown value
leaves cleanup unknown and adds a gap. Cleanup never decides access or proves expiry. Supply an
explicit exclusion collection on every call. An excluded native ID wins across worktrees and
clients before the transcript is opened. UUID comparisons for exclusions ignore case. Other
fixture names are exact. The count covers encountered excluded candidates.

`roots` contains opaque metadata for each allowed source, including the whole file digest.
Match it against the same frozen input before reading. For [JSONL](sessions.md) use `root.source`
as the reader's stream argument, `root.generation` and the original policy version. Check that
the resulting stream and policy handles agree with `root.stream` and `root.policy`. Do not
reopen a mutable file on the strength of this result.

A stream belongs to one repository, worktree, client, session and source location. A first
scan starts at generation zero. It cannot establish earlier rotations from stray backup files.
Pass the preceding selection on every subsequent scan. Appends keep the generation. Replacement,
truncation or a changed prefix advances it. A stream returning after absence gets a fresh
generation above those seen so far. Keep the counter across policy changes. Discarding this
state starts an independent trial and loses continuity.

Use `complete` before replacing a [projection](session-index.md). Unknown cleanup alone leaves
the enumeration usable. Any other gap makes it incomplete. Keep the gap visible, withhold
the projection and retry. Pass even an incomplete selection for rotation tracking. The
`missing` handles persist until a source returns or is deliberately left out. Never treat a
failed scan as a withdrawal, or a prior selection as continuing permission.
