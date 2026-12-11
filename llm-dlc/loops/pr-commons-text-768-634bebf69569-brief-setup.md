# Setup of pr-commons-text-768-634bebf69569 (recording-matcher)

Brief: `verification/projects/apache/commons-text/768/a6cbba814422a06a0366468b2346f52aaacf8f3d-81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81/assessments/recording-matcher/pr-commons-text-768-634bebf69569-brief.md`.

## What was asked and decided

- This assessment's comparison record names the existing setup request
  `verification/setups/pr-commons-text-768-6142adec02c9/request.json`, case `pr-768`, with `setup.created: false`.
  As the brief's technical notes say, that request and its immutable pair (parent `a6cbba814422`, fix
  `81de4f7a7c7d`) are used as they are: no new request, pin or task job was written.
- The plan beside this assessment names two tasks: `attached-test-jar` (the route's `setupTask` and the `compile`
  role) and `caller-runtime` (the `observation` and `checker` roles), each pinned to a compatible JDK 21. The
  reused request already has both tasks under those names, ready at `builds` on Temurin 21.0.13, plus
  `landed-tests` at `tests-run`. `expand` reports no plan task the request lacks.
- `expand` printed this plan's pins as `leftAsFiled`, which is expected for a reused request. It also rewrote one
  `templateSha256` in the reused request because `jobs/case_task.py` has changed since. That edit was
  restored and not committed: this phase may not land the reused request's folder. Whether the existing receipts
  still count is read by `record` below.
- Routing: this brief's sibling `llm-dlc/loops/pr-commons-text-768-634bebf69569-brief.routing.json` has SHA-256
  `b4234f3af85754b1fec89a768fb4d1a428cd470af77e868b8e06f6778a1162e3`, with frozen decision digest `be1c8efa2fb9...`.
  It covers subject `subject-35d5acf78d59` (shipped runtime, served by `caller-runtime`) and `subject-a01f163e392e`
  (published test tooling, served by `attached-test-jar`). The reused request's `routingIndex` names the first
  brief's routing file. It cannot be edited from this phase, so the sibling's path and digest are recorded here
  and in a judgment call.

## Decisions (not on the request's judgment list)

`setup.py judge` writes into the reused request's folder, which this phase may not land (its scope names no setup
folder), so the call below is kept here and its files were restored, not landed:

- pr-768: reuse the setup request as filed for this assessment. No new pin, task or job. The plan's tasks are
  `attached-test-jar` (route and `compile` role) and `caller-runtime` (`observation` and `checker`). They are
  served under the plan's own names by the receipts the reused setup's record lists:
  `bc39f23399165bbbfa2ddc052fb35bcd6e50bd10148643dc0ae7f535ab631aaf` and
  `46e359015d6289ca1d039ebbb3798bcf0a297068a5b0e78ec723baf8531fc01c`, both `ready` at `builds` on Temurin 21.0.13.
  That meets the plan's compatible-21 pins. `landed-tests` is ready at `tests-run`
  (`5d25dcc988e8dfe4d49c2d510bb5005938fe3df18ca91fbf8a11f079199710fa`, 4 tests executed at the fix). Why: the
  comparison record names the request with `setup.created: false`, the brief says to use it, and `expand` finds no
  plan task it lacks. Nothing for this brief (claims 768.1-768.11) needs a task beyond those three.

## Setup record not written from this checkout

`python3 jobs/setup.py record ... --into` cannot give a true record from this worker's narrowed checkout. It
needs two things the view hides:

1. The reused setup's batch maps, `verification/batches/pr-commons-text-768-6142adec02c9.json` and `-pin.json`.
   The tool composes the input lock from them. Without them it writes "Nothing ready" and withholds "the pin", while
   the three receipts above are present and `ready` here.
2. The request's routing index, `llm-dlc/loops/pr-commons-text-768-6142adec02c9-brief.routing.json`
   (SHA-256 `315ba220ea5c...`). This run's watch state was given no routing index, and this brief's own sibling has
   other bytes (`b4234f3af857...`, the same decision digest `be1c8efa2fb9...`).

`llm-dlc/tools/worker_view.py` names this as a known failure of narrowed views ("a reused setup's record could not
be written from the narrowed checkout"). So the misleading section and the `member-setup.json`/`.md` it wrote
were not committed. The record should be written from the whole line, where both files are present. This is what
`brief_queue.write_setup_record` runs:

    ITL_SETUP_COMPARISON=verification/projects/apache/commons-text/768/a6cbba814422a06a0366468b2346f52aaacf8f3d-81de4f7a7c7d3b13d89edd72d4c4b92aa33e6c81/assessments/recording-matcher/comparison.json \
      python3 jobs/setup.py record verification/setups/pr-commons-text-768-6142adec02c9/request.json \
      --into llm-dlc/loops/pr-commons-text-768-634bebf69569-brief-setup.md

### Second cycle (2026-12-11)

The run was continued with the checkout unchanged. No setup job of this assessment was pending, and none had come
back: none was submitted, because the reused receipts serve the plan. `setup.py check` on the request passes.
`setup.py record ... --into` is refused again before it writes anything (exit 2): the request's routing index is not
in this checkout, and this brief's sibling holds other bytes. The run's watch state still gives no routing index.
The three batch maps (`pr-commons-text-768-6142adec02c9{,-pin,-proof}.json`) and the first brief's files are in this
line's tree but outside the workspace's sparse patterns.

Decision: this setup does not widen its own sparse checkout or copy the hidden files out of the tree to satisfy
`record`. The narrowing is the `assisted-assets` view's boundary (`worker_view.py`, "WHAT ITS CHECKOUT HIDES"), so
moving it is for the watcher or a person to decide. The record is owed from the whole line, with the command above,
or from this workspace once its view is widened. Until then setup is not complete.
