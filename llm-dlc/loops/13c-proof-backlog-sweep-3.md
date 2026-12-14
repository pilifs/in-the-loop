---
queue.kind: product
queue.client: claude
queue.model: claude-fable-5-2
queue.effort: xhigh
queue.session: new
queue.proofMode: single-parent
queue.prompt: aspirational-product
queue.setup: none
queue.generate: none
---

# 13c · gRPC Java #13083: one bounded channel-shutdown history

**Successor to [13 · proof-backlog-sweep](13-proof-backlog-sweep.md) and [13b](13b-proof-backlog-sweep-2.md), at the user's word (2026-12-13, about 23:10 UTC): "assign Fable 5.2 xhigh to 12 and 13".**
- Brief 13's domain run was stopped by the provider's filter at 14:57 UTC on 2026-12-13 (VF-061, stop 22), just as it took up gRPC #13083, and its entry stays held.
- 13b then finished the other 13 items.
- This brief does **gRPC Java #13083 only**, in a **new** Claude Fable 5.2 session. Sending it to another client after a filter stop is the user's own decision, recorded in VF-061.

## What to do

Do 13's row for gRPC Java #13083, as written there:
- Register **one bounded public channel-shutdown history**.
- Observe actual channel termination separately from stream membership and listener close, after the chosen trigger on each side.
- Include a working ordinary shutdown control, callback order, outcome/deadline and any earlier parent exception. Empty fixture membership alone cannot establish production termination.
- Preserve the original partial result, and report the precise blocker if a required observation is unavailable.

**VF-105 is decided.** The user accepted the r8 8.1.44 pins as trust-on-first-use on 2026-12-13 (`jobs/profiles/grpc/grpc-java.json`). The ready receipt `82e04fb3505e` (landed-tests, 117 tests) already holds both the fix and parent runtime closures.

## What already landed, and is cited, not redone

13b's results page, `llm-dlc/loops/proof-backlog-sweep-2-results.md`, its roster `proof-backlog-sweep-2-roster.json`, and its job ledger account for the other 13 items. Cite them; do not reopen them.

## How to work (VF-061)

- **Name the property.** Name files, claims and assessments for what they establish (channel termination after shutdown, callback order), not for the defect.
- **Keep raw listings in files.** Keep disassembly, class bytes, hex dumps and whole diffs in files, named by path and SHA-256 (`python3 llm-dlc/tools/case_material.py keep --to FILE -- COMMAND`). Don't print them into the session.
- **Leave the stopped sessions alone.** Do not open, resume, fork or read the transcripts, handovers or run summaries of `2ab7c9c1`, `d338b519-2940-401f-ae58-7a6af38bc9dc` or `abaf5e8b-2258-41fb-b177-52fb6a14dcb7`. What carries over is what landed on the line.
- **If the filter stops this run**, it is recorded and the case is left: it is neither retried nor rerouted.

## Inputs

**No setup phase.** Use 13's setup record and receipts as they stand. A case that reaches something setup never prepared asks for it through `/run-setup`.

## Stopping point

Stop when the history is observed and published in the ordinary review path, with its exact revisions and a replay command. Also stop when a blocker needs the user: say which.

Publish the results page at `llm-dlc/loops/proof-backlog-sweep-3-results.md`.

Land nothing yourself: commit with `sync.py commit` and leave admission and landing to the watcher. Filing anything upstream is the user's call.

## Review & Fixer Notes

Pre-landing review of `b58f7058b1ed..b9ff2beb5950` (`ozqxvqnr`, `pvxyyqkq`).

- **Fixes applied:**
  - `rkxooolq` (`bddee63b1f12`) — *Include gRPC #13083 channel-termination-1 in VF-132 closing condition*:
    - **`verification/findings.md` (VF-132, line 40):** `pvxyyqkq` added gRPC Java #13083 assessment `channel-termination-1` as a third waiting review under VF-132 *Needs*; updated *Closes when* so it requires `brief_queue.py report` to print a covered review for gRPC #13083 `channel-termination-1` alongside Brief 12c's two cases.
    - **Verification:** `python3 llm-dlc/tools/retired.py check` (0 problems), `python3 llm-dlc/tools/finding_numbers.py check`, `(cd llm-dlc/tools && python3 -m unittest test_finding_numbers)` (9/9 OK), `python3 llm-dlc/tools/test_architecture.py` (6/6 OK), and `python3 lib/tools/test_costs.py lint`. Also verified all 9 SHA-256 digests, all 6 observation strings, all 10 loaded class digests, cost/campaign totals, and `findings.md` anchors against `3bd1f7b59b10`; ran `brief_queue.py status`, `project_plan.py check`, `jobs/pipeline.py view`, and a read-only `project_review.collect` + `project_review.render` dry-run (`state=reported`, 6 finite original-JVM `matched` conclusions, 0 maintainer questions, prior first assessment untouched).
- **Notes / follow-ups:**
  - **Post-landing publication & cross-head links (`verification/findings.md` VF-132, `llm-dlc/loops/proof-backlog-sweep-3-results.md`, `verification/projects/grpc/grpc-java/13083/a74c3982e3d547ce6dc481d9f9e6489c1ce61810-b73115867acdc501984e037440702a01498cffaa/assessments/channel-termination-1/evidence-notes.md`):** Because `proof-backlog-sweep-3` did not merge the canonical-line result commit `3bd1f7b59b10` into its workspace, relative links to `runs/20261214-025623-pr-grpc-java-13083-f-review-36330a8f/{observations,execution,fresh-builds}.json` do not resolve inside this unlanded workspace; all three files exist in `3bd1f7b59b10` and will resolve once the watcher lands this line and runs `brief_queue.py project-publish`.
  - **Queue-wait metric clarification (`llm-dlc/loops/proof-backlog-sweep-3-results.md`, `llm-dlc/loops/proof-backlog-sweep-3-roster.json`):** `895 s` (`895.3 s`) matches `timing.queueWait.seconds` in `result.json` (measured from `submitted.at` `02:56:23`, when `project-job` wrote `job.manifest.json`, to `startedAt` `03:11:19`); actual wait from `pipeline.py submit` writing the job (`writtenAt` `03:09:02`) to `startedAt` was `137.0 s` (`timing.queue.writtenToStart`).
  - **Hash-pinned caller note (`verification/projects/grpc/grpc-java/13083/a74c3982e3d547ce6dc481d9f9e6489c1ce61810-b73115867acdc501984e037440702a01498cffaa/assessments/channel-termination-1/public/caller/PublicCaller.java`):** Static `EVENTS` is not cleared at entry to `observe()`; harmless under `UpgradeObservation` (which runs each scenario in a fresh JVM) and left untouched because `PublicCaller.java` is hash-pinned in `job.manifest.json`, `plan.json`, and `observations.json`.
  - **Pre-existing script inventory check (`jobs/test_script_inventory.py`):** Brief 13c added no scripts under `verification/`; the 10 unlisted scripts reported by `jobs/test_script_inventory.py` in this workspace are from Brief 12c (`verification/experiments/proof-follow-ups/*.py`) awaiting the script-inventory projection.
