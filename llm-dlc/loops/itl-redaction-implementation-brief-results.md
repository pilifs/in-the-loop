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

This slice explains holds only. The existing masked review remains available through
`python3 llm-dlc/tools/sync.py review`. Marker indexing and changes to past decisions are separate work.
