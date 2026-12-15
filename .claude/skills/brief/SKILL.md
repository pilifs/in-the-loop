---
name: brief
description: Inspect a brief's objective, settings and their origins, attached files, revisions, execution history and result. Read only.
argument-hint: "NAME"
---

Run `python3 llm-dlc/tools/brief_queue.py intake show NAME` or `intake preview NAME` for a new submission. Use `--content` to inspect instructions on request. Describe the objective, stopping point, placement, phase choices, settings sources, router and decision history. Report the `earlySetup` decision, its origin and any preparation state, run and reason separately from the foreground phase. Compare the admitted plan with recorded launches. Share only relevant details. Avoid private notes, prompts and fixed session identifiers in public explanations. Mark gaps as unknown. Never change the queue.
