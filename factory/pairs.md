# Interactive pairs

The [pairs skill](../.claude/skills/pairs/SKILL.md) lets existing interactive sessions share feedback through [ITL work](../engine/work/README.md). The owner decides when to read it and whether it applies. The skill never types into another pane, wakes a client or gives operational authority. Managed runs keep their [review and landing procedure](../.claude/skills/orchestrate-run/review.md).

## Enable the shared journal

Use the same local user, Git common directory and ITL state home across checkouts. The operator checks `itl version` and `itl work status` from the integration checkout. For a new repository initialize the shared journal once with `itl work init`. If an existing journal cannot be found, check the repository identity and state home before doing anything else. Never initialize a substitute or use the dark run's journal.

After the [event declarations](../.itl/events/pairs.toml) land, run `itl work kinds check`. Review the differences and run `itl work kinds update` there to install reviewed kinds. Check again. For an older workspace without this command, first check that it is idle, clean and integrated. Follow the [existing workspace procedure](../llm-dlc/operating-notes.md#a-fresh-jj-workspace) for status and recovery, then start an empty change on the exact landed line in that folder. Use the same landed client code in each workspace. Neither checking the roster nor joining installs kinds or hooks.

The user chooses the participants. Give each editor an existing private jj workspace to keep. Follow the [workspace procedure](../llm-dlc/operating-notes.md#a-fresh-jj-workspace) once if none exists. Keep all prior workspaces intact. Inspect the roster with `python3 factory pairs`.

## Start a round

Load `/pairs worker WORKER` in Claude or `$pairs reviewer REVIEWER` in Codex, or read the skill directly. Use the team name and round to identify the current piece of work. Example commands for three different sessions follow. Each runs from its own assigned checkout.

```sh
python3 factory pairs join WORKER worker TOOLS cleanup-1
python3 factory pairs join REVIEWER reviewer TOOLS cleanup-1
python3 factory pairs join ADVICE actions DESK shift-1
```

Use short, non-sensitive names. The role can also be `advisor`, `log` or `watcher`. The client session identifies the caller. Window numbers, pane titles and inferred idle state have no authority. To replace a stopped session with the user's authorization, read `python3 factory pairs NAME --json` and repeat that assignment's join from its original checkout with `--replace ASSIGNMENT`. The old session loses access. Never retry a content-filter stop or switch clients on your own.

## Reuse the same workspace

From each editor's assigned workspace run `python3 factory pairs sync` before starting a fresh slice, after integration and before switching domains. Work in small slices and use the normal `sync.py commit` procedure. The helper selects the [canonical writer line](../llm-dlc/specification.md#local-commit-writer). A repository without a writer uses the default workspace's sole parent. Nothing moves the publication branch.

- A clean, integrated working copy advances with a new empty change in the same folder. Busy managed workspaces, other owners, merge parents, conflicts, unlanded work and uncommitted edits stop ordinary catch-up. Even when the parent is current, check for edits before switching domains.
- Only after all processes using the files have stopped, use `pairs sync --draft` to rebase just the unnamed, unpublished working change over unrelated trunk edits. Check the new parent, `jj diff` and the affected tests. For overlap, preserve the work and reconcile separately. Follow [stale workspace recovery](../llm-dlc/operating-notes.md#a-workspace-that-goes-stale) on a stale checkout.
- To review or adopt a partner's latest reported revision, use `pairs sync --partner NAME --rev FULL_SHA`. Read the diff first. A private parent must be an ancestor of the proposed revision. A clean reviewer may also leave a worker revision when the journal confirms it followed that exact parent and the reviewer added no commit. This covers a worker replacing or splitting a proposal. If the two lines diverged, agree on one integrator and follow the [merge rules](../llm-dlc/operating-notes.md#merging-lines-that-both-committed). Do not rewrite a prepared candidate.
- After an interrupted move, use `pairs sync` again. It checks the saved intent against the actual working copy before allowing more changes. Inspect any mismatch. Never repeat the underlying jj operation blindly.
- After integration, finish outstanding checks, deal with the inbox, then `pairs close`. Start the next round with the same logical name and same workspace. There is no automatic pruning, reassignment or bypass for a stranded candidate.

ITL records both directions of the ownership claim together. The enrolled session and folder opt in to checks on writer-backed `sync.py commit`, including `factory change commit`. Private markers beside the local ITL repository identity select which callers to check. A person at their own terminal retains control. An unrelated checkout and caller need no journal access to commit. This is a guard on participating tools. It cannot stop arbitrary shell edits or an older client. The caller must check for active jobs and background tools before a move.

## Exchange advice

Write a short note in a private file outside the checkout. Use plain UTF-8 up to 32 KiB. Keep secrets, raw panes and restricted case material out. The permanent journal holds typed facts, references and digests. Private text lives under `$XDG_STATE_HOME/in-the-loop/pairs` (default `~/.local/state/in-the-loop/pairs`). Local processes under the same account can read this state.

```sh
python3 factory pairs leave WORKER timing NOTE_FILE --at stop
python3 factory pairs check checkpoint --id first-commit
python3 factory pairs check stop --id end-of-slice
python3 factory pairs inbox --full
python3 factory pairs decide ADVICE_ID already-handled --rev FULL_SHA
```

The first command runs in the sender's session. The rest run in the recipient's. All answers also support `--json`. Use `pairs NAME --wait 300` to wait up to five minutes for a reported change without declaring a break. The wait also ends when a note is held for your own next checkpoint, and `pairs inbox` counts such notes. Choose a shorter wait if the client’s command timeout would interrupt it. A partner defaults to checkpoint delivery. A related pair may request `handoff` for a dependency. Other input waits for `stop`, including advisors' notes. A completed stop includes earlier classes. Use `check start` only at the next authorized return after a stop. A pause, compaction, timer or client failure releases nothing. No agent is launched to drain advice.

A boundary freezes a journal sequence. Newer items wait. A stable `--id` reuses the cutoff on retry. Repeating an identical note is idempotent. Reusing a topic with different content replaces your open suggestion. Use another topic for independent work. `pairs withdraw ADVICE_ID` retires your outstanding suggestion. Matching copies in a digest retain their own IDs. Decide each ID. A missing or changed note is reported as unavailable.

Use discretion. Choose `adopt`, `adapt`, `already-handled`, `stale`, `duplicate` or `decline`. A short reason can go in `--reason FILE`. Use `defer --until stop --reason FILE` for a later check and name the condition in the reason. Check conditions again before acting, especially when a setup had to be idle. A decision never runs the suggestion. `pairs NAME` shows recent dispositions and the participant's latest progress report.

## Review and handoff

Use `pairs status working PHASE --rev FULL_SHA` at a checkpoint. Record testing, waiting, blocked or incomplete work using the corresponding state. The reviewer uses `pairs status reviewed PHASE --base BASE --rev FULL_SHA --report FILE`. The worker uses the same form with `handoff`. Keep reports short with links to evidence. Include dispositions, limits and the final series check. Review the uncovered delta after a later change.

Use the [advisor's readiness checks](../.claude/skills/pairs/desk.md#overview-on-demand). See `python3 factory change preview REV` and `python3 factory change show REV` for the current integration evidence. An ITL handoff alone cannot prove readiness. Only the existing authorized watcher handles the landing.

## What survives a retry

The [queue](services/pairs.py) hands an item to a holding consumer. At a qualifying boundary, one ITL transaction checks assignment and topic versions, records an offer, takes the exact item and settles the held copy. Only the recipient's inbox gets that offer. Decisions settle the offered copy in the same request that records the decision. Deferrals create a new held item. No lease runs while somebody thinks. If the journal is unavailable, inspect the roster and inbox before retrying. Use the same IDs and content.

The [workspace helper](services/pair_moves.py) locks the assigned checkout across a move and records the intended snapshot and destination before touching jj. A move receipt follows inspection. The same local lock protects a participant's commit. A changed session or assignment cannot take over another session's pending note by choosing its name.
