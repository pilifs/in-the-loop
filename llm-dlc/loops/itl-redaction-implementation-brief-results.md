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

## Revisit a decision

In the [attention tests](../tools/test_review_actions.py), a person selects R1 and R2 together.
Use a future UTC date when trying the commands in a private terminal.

```sh
python3 llm-dlc/tools/sync.py review snooze R1 R2 --until 2027-01-08
python3 factory redaction show R1
python3 llm-dlc/tools/sync.py review undo A1
python3 llm-dlc/tools/sync.py review undo A2
```

Use the actual receipt numbers. Cancelled previews can leave gaps. In the example A2 reverses A1 and
undoing A2 restores both reminders. Repeating `review retry A1` returns the existing outcome. A new
arrival stays untouched. A changed member refuses the group. `seen` records attention only and
`reopen` returns an item to the due list. A new warning or evidence of publication deserves another look.

## Recover private settings

For a made-up H1, keep a named exception, add a participant and later change the exception. In the
person's private terminal use `python3 llm-dlc/tools/held_results.py history H1`, then
`python3 llm-dlc/tools/held_results.py restore H1 C2`. Check the preview. Confirming restores the
earlier exception and keeps the added participant. Restoring the settings before C1 can return to waiting.
The independent [hold tests](../tools/test_held_results.py) check landing, checkpoint and upload effects.

Back up each private hold folder as a unit while writers are stopped. Keep the original case copy private.
If interrupted, inspect history first. Applied and aborted entries follow the current document. An unknown
entry or gap requires a new preview. A damaged `policy-history.json` needs a private backup or must be
preserved separately before starting new history. A strictly protective keep can preserve it automatically
after confirmation. Keep the authoritative `hold.json` intact. The optional review inventory is independent.

## Evidence for the six checks

| Exercise | Reproducible evidence |
|---|---|
| Held range and claim gate | [Factory merge and transfer checks](../../factory/test_redaction.py) and the local bare destination in [Push](../tools/test_held_results.py) |
| Ten lookups among 1,000 targets | [Inventory](../tools/test_review_inventory.py) checks one refresh walk, no lookup walks and ten targeted context opens |
| Cumulative copies, collisions and publication | [Inventory](../tools/test_review_inventory.py) checks policy, withdrawal, resealing and explicit missing evidence |
| Shared workspace and restart | [Attention](../tools/test_review_actions.py) checks concurrency, atomic rollback, retry, later arrivals, stale edits, undo and redo |
| Hold replacement and restore | [Settings](../tools/test_held_results.py) injects interruptions on both sides and checks registrations, exceptions, gaps and terminal denial |
| Interrupted refresh and backup | [Inventory](../tools/test_review_inventory.py) checks rollback and absent, damaged and newer stores. [Attention](../tools/test_review_actions.py) opens a SQLite backup and reverses a group there |
