---
name: run-status
description: Explain current progress on a factory brief, phase, waiting jobs, elapsed time, costs, blockers and next decision. Read only.
argument-hint: "[brief name]"
---

Start with `python3 llm-dlc/tools/sync.py writer upcoming --brief NAME` for orientation. Inspect a row with `--item KEY` or follow its job with `--job ID`. Report its age. A forecast reserves nothing. Verify changed, stale, missing or partial information with the queue commands below, `python3 jobs/pipeline.py status ID` or `python3 llm-dlc/tools/sync.py writer status --event EVENT`. Never initiate a refresh.

Use `python3 llm-dlc/tools/brief_queue.py intake list` to find active briefs, then `intake show NAME`. Use the returned lifecycle, current queue state, recorded phases and outstanding waits. Include `preparation` for queued or historical early setup and `priorPreparations` for superseded attempts. Give its run, state, reason and recorded times where available. A prepared brief may still be waiting for its domain turn. For current jobs consult `python3 jobs/pipeline.py view` in the watcher checkout. State when the evidence was recorded. Distinguish waiting on active jobs, review pending, a held queue and a genuine blocker. Count only observed run legs and their own known costs. A time gap alone has no known cause. Give the next decision and who owns it. Never start, collect or advance work.
