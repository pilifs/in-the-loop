---
name: briefs
description: List submissions needing user review or watcher assessment, queue order, current work, blocked work and historical briefs. Read only.
argument-hint: "[waiting | queued | active | blocked | completed | all]"
---

Use `python3 llm-dlc/tools/sync.py writer upcoming` for a quick orientation across workspaces. Filter with `--attention` or `--brief NAME`. Report its age. A forecast reserves nothing. Verify changed, stale, missing or partial information with the queue commands below, `python3 jobs/pipeline.py status ID` or `python3 llm-dlc/tools/sync.py writer status --event EVENT`. Never initiate a refresh.

Run `python3 llm-dlc/tools/brief_queue.py intake list` with `--all` for history. Show the requested subset. Group submissions awaiting user review separately from automatic submissions and pending receipts. Exclude archived blockers from active alarms. Give order, the brief at work, hold and next eligible work where known. Include the preparation limits and counts from `preparationQueue`. For each opted-in or previously prepared brief show the separate preparation state alongside queue order, including ready, blocked, stale, consumed and cancelled records. For an entry use `intake show NAME`. Do not run inbox import or next.
