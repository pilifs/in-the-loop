---
name: update-brief
description: Interactively amend a queued brief's settings, instructions or position. Show the precise effects before applying a revision. Never commission work within a run.
argument-hint: "NAME [requested changes]"
---

# Update a brief

From the default watcher checkout, read [the guide](../../../briefs/README.md). Use `python3 llm-dlc/tools/brief_queue.py intake show NAME` and `intake list`. Establish what is already running or frozen. Explain settings origins, changes since admission and whether an active family or hold affects order.

For an unstarted authored brief preview `python3 llm-dlc/tools/brief_queue.py intake update NAME --reason "public reason"` with repeated `--set KEY=VALUE`, optional `--before NAME`, `--after NAME` or `--first`, `--artifacts yes|no` or `--artifact-note TEXT` for supporting files, and optional `--body FILE` for replacement Markdown. Preserve original files. Mention conversion if revising an old flat brief. Never change global defaults to satisfy one request. Preserve explicit prompt choices and attachment pins.

Show the user the old and proposed settings and neighbors, any new warnings, and the effect on automatic review or session selection. Offer to inspect the content or files, revise again, apply, or leave unchanged. Only on explicit approval repeat the exact command with `--confirm PREVIEW`. Refresh a stale proposal and ask again. For a lost receipt inspect and resume the approved operation with `intake resume NAME`.

Past launches keep their original evidence. For already started work, roster or project entries, explain the actual constraints and supported phase controls from the watcher guide. Never bypass a reservation, hold or review by removing and requeueing a brief. Do not start a run.
