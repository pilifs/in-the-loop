---
name: publish
description: Commit finished work and publish it with its session traces, leaving the repo clean.
disable-model-invocation: true
---

Promote this repo's line to `main`. The user asked for it by running this skill, so pushing `main` is authorized
for this run only. (A checkpoint to `develop`, `sync.py checkpoint --rev REV`, is a different job: it publishes
code for planning, with no test run and no log upload, and needs no skill.)

In a [protected rehearsal](../../../llm-dlc/publication-guard.md), check the separate `public` selection in
`sync.py writer status`. Stop if it is absent or unavailable. The only promotion selection for that
local rehearsal is `--rev public-develop`. Never fall back to the legacy push or a private commit.

When the line is already on `develop` and other sessions are at work, promote without touching this working
copy instead of steps 1 and 2: `python3 llm-dlc/tools/sync.py release --rev REV --dry-run` prints the review
view. [Stop and relay any blockers](../../../llm-dlc/specification.md#reading-the-promotion-preview),
even if the preview exits zero. A refusal never authorizes a different push path.
With a clear preview the same command without `--dry-run` promotes. Report as in step 3.

1. Run `jj status`. If `@` has unfinished work, stop and say what is unfinished.
   Otherwise, if it has finished work, commit it:
   `python3 llm-dlc/tools/sync.py commit -m "Summary" -m "What changed, why, and how it was verified."`
2. Run `python3 llm-dlc/tools/sync.py push --bookmark main`.
   It records all outstanding traces in one last commit, runs `check`, uploads the logs, runs `check` again, pushes, and leaves `@` empty.
3. Report the pushed commit, every `warn` line the command printed, each log it sealed again before the upload (`note … sealed again as …`: an approved value put back, or a value of a review kind redacted), and any failure, as shown in the command's output.
   This turn's closing reply cannot be in the log it just published. The next push carries it.
   To publish it now, the user can exit and run the same command from a terminal.
