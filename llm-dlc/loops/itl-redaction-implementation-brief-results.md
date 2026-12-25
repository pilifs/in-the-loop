# Explain a blocked checkpoint

## Walkthrough with made-up holds

In [the four-commit test](../../factory/test_redaction.py), the writer line has two steps.
`python3 factory redaction list` starts with “not checked”. After `python3 factory redaction impact` it shows
the following result, with dates and next commands omitted here.

```text
Checkpoint    blocked by H1, H2
Distinct      1 path, 2 path versions, 1 job record, 1 affected session
First hit     step 2 on the line. Step 1 is a candidate for a full check.
```

The merge brings in both versions. Neither remains at the tip. One job record affects both numbers.
`python3 factory redaction show H3` shows a cleared decision with a session still covered.
H4 stays on the list with unknown participants and no effect on this range.

The [checkpoint test](../tools/test_held_results.py) uses a local bare destination. After a hold clears,
the full check can still require a claim answer. The person can wait, decide privately or check an earlier
candidate with `python3 llm-dlc/tools/sync.py checkpoint --dry-run --rev REV`. In a
[protected rehearsal](../publication-guard.md) only the authorized public selection is available.
Leave the writer line intact. Independent publication needs its own authorization.

## Recovery

The default comparison saves counts, a fingerprint of the inputs and the time under
`$XDG_STATE_HOME/in-the-loop/hold-impact/` (normally `~/.local/state/in-the-loop/hold-impact/`).
Changed refs or hold scope make it stale. Rebuild it with `python3 factory redaction impact`.
No backup of this cache is needed. No gate reads it. Keep the separate hold records in private backups.
If those records cannot be read, stop and have the person recover them before retrying.

## Find a marker in either direction

The person runs `python3 llm-dlc/tools/sync.py review refresh` in a workspace. Add `--full` to bypass
caches. The ordinary eligibility rules still omit older, published or unavailable material. The list reports
the latest workspace and its refresh time. Previously observed items remain searchable. Repeat the refresh
after a decision, a new receipt or a change of workspace.

1. Run `python3 factory redaction list --all --state masked`, then `python3 factory redaction show R12`.
   The counts distinguish sessions and log snapshots. Two cumulative snapshots can repeat one line.
2. In a private terminal, `python3 llm-dlc/tools/sync.py review inspect --session` asks for the full session ID.
   Use `--digest SHA` to narrow it. `python3 llm-dlc/tools/sync.py review inspect R12 R31 --contexts 3`
   checks only selected references and shows at most three masked examples per item. Changed bytes or missing
   evidence can mean “context unavailable”. A collision leaves a marker unresolved.
3. An approval may allow a pending marker to be restored on upload. A prior served copy stays as served.
   A withdrawal tells us the current disposition. A bare manifest address cannot prove delivery.

With no refresh running, keep a private SQLite backup of the repository file in
`$XDG_STATE_HOME/llm-traces/review/` (normally `~/.local/state/llm-traces/review/`). Use SQLite's backup
API. To recover, stop access to the view, verify the backup with SQLite's integrity check and restore it
under the same name with mode 0600. Refresh in each workspace. A new empty file cannot recover old numbers.
The original `sync.py review` and hold checks work without the inventory.
