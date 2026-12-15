---
name: briefs
description: List submissions needing user review or watcher assessment, queue order, current work, blocked work and historical briefs. Read only.
argument-hint: "[waiting | queued | active | blocked | completed | all]"
---

Run `python3 llm-dlc/tools/brief_queue.py intake list` with `--all` for history. Show the requested subset. Group submissions awaiting user review separately from automatic submissions and pending receipts. Exclude archived blockers from active alarms. Give order, active family, hold and next eligible work where known. For an entry use `intake show NAME`. Do not run inbox import or next.
