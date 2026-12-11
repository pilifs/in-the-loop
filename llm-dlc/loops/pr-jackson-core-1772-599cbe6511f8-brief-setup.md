# Setup of pr-jackson-core-1772-599cbe6511f8 (Jackson Core #1772, empty-builder assessment)

The brief is `verification/projects/fasterxml/jackson-core/1772/8059e7453b3bb578ac48d3ea7e20d786fce2294e-7dafcba852a8d331cb9dc51dd644a05189fb06da/assessments/empty-builder/pr-jackson-core-1772-599cbe6511f8-brief.md`.

## What was asked

This is a later assessment of a comparison already set up. Its comparison record names the existing request
`verification/setups/pr-jackson-core-1772-bce355eb3961/request.json`, case `pr-1772`, with `setup.created: false`,
and the brief's technical notes say to reuse its `caller-runtime` receipt. So no new request was written. The
request is read for this assessment as it is filed, on the same immutable pair: parent
`8059e7453b3bb578ac48d3ea7e20d786fce2294e`, fix `7dafcba852a8d331cb9dc51dd644a05189fb06da`.

The plan (`plan.json` beside this assessment's comparison) names one task, `caller-runtime`. It is the route's
`setupTask` and the task of all three roles (`compile`, `observation`, `checker`). Each role asks for a JDK 21,
`compatible`. `expand` lists that task among what the request has (`planTasksItLacks: []`). Beyond the request as
filed, its only addition is the `checker` role's pin, which is the same task and JDK as the other two roles.

## What was decided

- No new request, pin or task job. The reused request's three receipts (`landed-tests` at `tests-run`,
  `rebuilt-inputs` and `caller-runtime` at `builds`) are ready, and the record below holds them to this plan.
- `expand` updated the request's `templateSha256` for `jobs/case_task.py`, which has changed since the first setup.
  That edit was reverted: a later assessment may not land changes to the reused request's folder, and the receipts
  are bound to the step that actually ran.
- Routing index: this brief's own copy, `llm-dlc/loops/pr-jackson-core-1772-599cbe6511f8-brief.routing.json`
  (SHA-256 `430c6d664b00a6cfd82fde596a7e274464a75eb56670335474627f96b1db3111`), is an aggregate with one position.
  It covers this pair, with the decision `build-proof`, so it is not focused and needs no `routingSubject`. Its bytes
  differ from the index the reused request pins (`llm-dlc/loops/pr-jackson-core-1772-bce355eb3961-brief.routing.json`,
  `73f2be9f…`), but the decision and the executable row are the same: `subject-717b9bb83eab` (shipped runtime,
  `ByteArrayBuilder.java`), which `caller-runtime` serves. The reused request cannot be edited from this phase, so
  its `routingIndex` stays as its own setup recorded it. This run was given no routing index (its `watch.json` has
  no `setup.routingIndex`).
- The reused receipts meet the plan. `caller-runtime` is `ready` at `builds` by receipt `42a687ba234e…`. It holds each
  side's original root jackson-core JAR and its kept runtime closure, both built on JDK 21.0.13+9 (Temurin), which
  is "compatible 21" for all three roles. `landed-tests` is `ready` at `tests-run` by `a610eaca6311…`, with 13 tests
  executed. Both rest on the rebuilt jackson-base/jackson-bom 3.3.0-SNAPSHOT (jackson-bom `204a5f43…`), which is a
  reconstruction. The `checker` role is the same task and JDK as the other two roles, so nothing new is asked.
- Judgment calls are recorded here in prose, not with `setup.py judge`: that command writes into the reused
  request's folder (`judgments.json`), which this phase may not land. The record's judgment section therefore
  shows the first setup's J1–J5, all of which still apply to this pair.

## Why this page has no `## Setup record` section yet

`python3 jobs/setup.py record verification/setups/pr-jackson-core-1772-bce355eb3961/request.json --into` this page
fails in this worker's narrowed checkout (exit 2). The first time it said: "the setup request's routing index
llm-dlc/loops/pr-jackson-core-1772-bce355eb3961-brief.routing.json is not in this checkout, and the copy beside this
assessment's brief (...599cbe6511f8-brief.routing.json) holds other bytes than the request pins".

A diagnostic run wrote to a scratch page outside the checkout and was not kept. It was handed this brief's own
index, and it found the next gap: "the batch pr-jackson-core-1772-bce355eb3961-pin has no map here". The reused
batch's maps (`verification/batches/pr-jackson-core-1772-bce355eb3961*.json`) are in the commit but outside this
worker's sparse view.

This worker's checkout is narrowed by its view (`empty-builder`, mode `assisted-assets`). The narrowing hides every
record added after the view's snapshot. That includes the reused setup's own batch maps, its jobs, its results and
the first brief's routing index, all written on 2026-12-11 from 07:45 onwards. `llm-dlc/tools/worker_view.py` names
this failure in its docstring ("a reused setup's record could not be written from the narrowed checkout").

The queue's full checkout holds all of those files, and the routing index there has the pinned digest `73f2be9f…`.
The section is the tool's to write, never by hand, and the worker view and the routing index the run is given are
the watcher's. So neither was changed here.

For the watcher, either of these writes the section:

- From the full checkout:
  `ITL_SETUP_COMPARISON=verification/projects/fasterxml/jackson-core/1772/8059e7453b3bb578ac48d3ea7e20d786fce2294e-7dafcba852a8d331cb9dc51dd644a05189fb06da/assessments/empty-builder/comparison.json python3 jobs/setup.py record verification/setups/pr-jackson-core-1772-bce355eb3961/request.json --into llm-dlc/loops/pr-jackson-core-1772-599cbe6511f8-brief-setup.md`.
  This is what `write_setup_record` in `llm-dlc/tools/brief_queue.py` runs at the notes step. It also writes
  `member-setup.json` and `member-setup.md` in the assessment folder.
- Land this phase as it is (`brief_queue.py next --finish`). The notes step then has the tool write the record from
  the full checkout. Without that, `phase_rules.setup_owes` reads the missing section from this checkout and
  continues this run up to `OWED_LIMIT` (2) times, and a continuation cannot write it either.

Expected content: the diagnostic run above saw only what this view hides. On the receipts and the first setup's
record, all three tasks are ready and nothing is withheld. The plan's one task, `caller-runtime`, is ready under
its own name for the route and for the `compile`, `observation` and `checker` roles, on JDK 21.0.13+9 (needed: 21,
compatible).

Product signals, for the integration writer, not acted on here:

- On a reused request, `setup.py expand` rewrote the request's `templateSha256`, because `jobs/case_task.py` has
  changed since the receipts were made. The reused request's folder is one this phase may not land.
- `setup.py judge` writes into the reused request's folder too, so a later assessment's setup cannot record a
  judgment call the tools read.

## Continuation after the missing record

The queue continued this run once because the page had no `## Setup record` section. I checked the brief again
(unchanged) and the assessment's folder, which holds no `setup-stop.json` and no `handoff.json`. No job came
back for this phase, which submitted none. `python3 jobs/setup.py record
verification/setups/pr-jackson-core-1772-bce355eb3961/request.json --into
llm-dlc/loops/pr-jackson-core-1772-599cbe6511f8-brief-setup.md` was refused again with exit 2, in the same words
quoted above. The run's environment gives no routing index (only `ITL_PROOF_SCOPE`), and the view still hides the
first brief's index. Nothing about the inputs has changed. One more continuation would run into the same refusal.
The section can be written only from the full checkout, by the queue's notes step when this phase lands or by the
command above.
