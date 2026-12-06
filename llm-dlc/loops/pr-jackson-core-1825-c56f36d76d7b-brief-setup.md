# Setup: pr-jackson-core-1825-c56f36d76d7b

The setup phase of [the brief](../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-3/pr-jackson-core-1825-c56f36d76d7b-brief.md)
(jackson-core #1825, assessment `pool-link-coverage-3`), done through `/run-setup`.

## What was asked

Nothing new. The brief and its comparison (`setup.created: false`) name an existing project setup request:
[`verification/setups/pr-jackson-core-1825-c5af6af50249/request.json`](../../verification/setups/pr-jackson-core-1825-c5af6af50249/request.json),
case `pr-1825`, with the pair unchanged (parent `a32eb36d3241d012afadad84e6dc083d2a92549f`, fix
`c89e614a44f956ca870b391eadf5072185860074`). This setup uses that request and reuses its offline task receipts as
they stand. It submitted no job and wrote no request.

The registered plan of this assessment (`plan.json`) names two tasks:

- `caller-runtime` for the roles `route`, `compile`, `observation` and `checker`. The route is a
  `public-comparison` on module `.`, so it needs the runtime closure.
- `landed-tests` for the role `upstream-test`.

The request holds both tasks under those names. Its input lock is pinned and its three receipts are ready:

| Task | Level | Receipt | Job |
|---|---|---|---|
| `landed-tests` | `tests-run` (24 tests executed) | `90334fd130f2` | `20261205-143930-pr-jackson-core-1825-pr-1825-landed-tests-84505c10`, passed |
| `caller-runtime` | `builds`, runtime closure kept on both sides | `df090069cb9c` | `20261205-143930-pr-jackson-core-1825-pr-1825-caller-runti-6a222a66`, passed |
| `rebuilt-inputs` | `builds` (jackson-bom 3.3.1-SNAPSHOT parent, a reconstruction) | `13771c05f14b` | `20261205-143930-pr-jackson-core-1825-pr-1825-rebuilt-inpu-d9bebbf4`, passed |

The plan's `environments` are identical to those of `pool-link-coverage-2`: the same JDK tree
(`254e8d04…`) and the same jar digests on each side (parent `81dd264f…`, fix `f24ef139…`). That assessment's
handoff accepted these same receipts.

## What was decided

- **Reuse the request whole.** No task is added, re-run or mapped. Both plan names are tasks of the request under
  those names, at the levels the roles need. Nothing in the brief asks for an input those receipts lack. Q1, Q5 and
  Q8 schedule between original instructions, and that work is the domain run's. The EW-1 caller fixtures are
  source files already in this repository.
- **Routing index.** The request's `routingIndex` names the first brief's routing file. It has the same SHA-256
  (`476bf4a1…`) as this brief's `llm-dlc/loops/pr-jackson-core-1825-c56f36d76d7b-brief.routing.json`, so the
  routing it records is byte for byte this brief's. The decision is `build-proof` and needs no `routingSubject`.
- **Checked in memory, recorded nowhere.** I ran `setup.py`'s own `record` function in memory, with the case's
  `comparison` pointed at this assessment's comparison and `routingIndex` at this brief's routing file. It found
  no problems, 3 tasks ready, nothing withheld and the plan complete: `caller-runtime` is ready for all four of its
  roles and `landed-tests` for `upstream-test`. Nothing from that run was written.
- **Stopped before the record.** The `## Setup record` section is missing for the reason below. I did not write
  it by hand, and I did not change the shared request, which this phase may not land.

## Why the setup record is not here yet

This checkout is a narrowed `assisted-assets` view (`jackson-permission`). The view keeps two files off this
checkout's disk, and the shared request names both:

- its case's `comparison`: the first assessment's `comparison.json`;
- its `routingIndex`: the first brief's routing file.

Because of that, `python3 jobs/setup.py check` refuses the request here ("missing or invalid immutable comparison").
`record` and `judge` load the request the same way, so neither can run, and `judge` would also write into the
shared setup folder. Because the comparison reuses the request (`setup.created: false`), that folder is outside
what this phase may land.

This affects only how the record is produced. The setup itself is in place: lock pinned, receipts ready, plan
accounted for.

**Ways through, for the watcher or the user:**

1. In a checkout that is not narrowed, run
   `python3 jobs/setup.py record verification/setups/pr-jackson-core-1825-c5af6af50249/request.json --into llm-dlc/loops/pr-jackson-core-1825-c56f36d76d7b-brief-setup.md`.
   It accounts for the plan beside the comparison the request names. That plan uses the same two task names as
   this assessment's.
2. Or list the request's comparison and routing file as assets of this member's view, and continue this setup
   run. It then runs the same command here.
3. A product fix for the integration writer: a reused request whose case names an earlier assessment's comparison
   cannot be loaded in a later assessment's narrowed view. Possible fixes are to let the comparison's own
   `setup.case` override it, or to have `worker_view` keep a reused setup's comparison visible.

## Exposure note

While finding out why `check` failed, I ran `jj file list -r @` over the project folder. Its output began lines
with paths that the view hides: file names under the first assessment's folder, including its brief, `plan.json`
and `questions.json`. I read none of their contents. The two failed loads (`check`, and the in-memory `record`
before the substitution) opened no hidden file, because none is on this disk.
