# Applications built with itl

A loop owns a question, a way to do the work and a way to check the answer.
Choose one from the repository root. Both first steps are local and read-only.

| Loop | First question | Try it |
|---|---|---|
| [Java formal verification](java-formal-verification/README.md) | Which refutations lose support when we switch reviews? | `python3 loops/java-formal-verification/protection.py` |
| [Pelican Swarm Benchmark](pelican-swarm-benchmark/README.md) | What needs another pass if we use the runner-up cover? | With [itl installed](../engine/cli/README.md), `PYTHONPATH=engine/python python3 loops/pelican-swarm-benchmark/studio.py` |

For the live Pelican demo, [plan a publishing house](pelican-swarm-benchmark/README.md#produce-a-book) with `python3 loops/pelican-swarm-benchmark/press.py plan --size 1000`.
Only explicit production and judging commands use model quota.

[Trace a decision and challenge a reviewer](discovery/README.md) across a real Java session and a Pelican rehearsal.

## Review a run

For a product brief or retained input, [open the named report](../briefs/README.md#explore-the-result).
For a Java report, [find its commissions](java-formal-verification/runs/README.md#follow-a-result).
For Pelican, [open the live report](pelican-swarm-benchmark/runs/README.md) or
[compare scripted covers](pelican-swarm-benchmark/runs/README.md#compare-the-rehearsals).

A run is one commissioned effort within a loop. It can span several agents and attempts.
A report can describe more than one run. An agent may also stop before producing a report.

From the repository root, try these local examples with Python 3.11+ on Linux.

```sh
python3 loops/java-formal-verification/runs/review.py list --source llm-dlc/loops/proof-backlog-sweep-2-results.md
python3 loops/java-formal-verification/runs/review.py compare proof-backlog-sweep-2 proof-backlog-sweep-3
python3 loops/pelican-swarm-benchmark/runs/review.py show report:bicycle
python3 loops/pelican-swarm-benchmark/runs/review.py compare cover-only cover-and-title
```

Both support `list [QUERY] [--kind KIND]`, `show ID` and `compare LEFT RIGHT`. Append `--json` for agent use.
Use `list --source PATH_OR_SHA256` for an exact source on the entry or one of its phases.
Supply the recorded path including any `:line`, or the full SHA-256 from JSON. A plain query
also matches text. Check the source’s role with `show` before drawing a conclusion.
An unfiltered text list starts with twelve records. Use `list --all` or `list --json` for all of them.

### Browse privately

Use `browse "$HOME/my-review.html"` to write a new owner-only HTML page outside the project.
This is a private local snapshot with excerpts and paths. Keep it out of published records and separate from other workers' views.
The commands read visible files without starting work or contacting a service.

### Add a review adapter

Declare the adapter in a `component.toml` beside it and bind it to its project in the [catalog](../.itl/plugins.toml).
`itl plugins explain --interface loop-review/v1 --project java` shows the [contract](../projects/loop-review.toml) and settings.
[`plugin_review.py`](../projects/plugin_review.py) asks through the catalog and gives the same answers as a loop's own launcher.
Use `python3 projects/plugin_review.py` or the original command below. Both use the same shared types.
The contracts now live beside the host in `projects/`. Their bytes and those of the shared reader
remain pinned. When exporting the reader and cases, copy them from there together.

```sh
python3 loops/plugin_review.py --project pelican compare cover-only cover-and-title
python3 loops/plugin_review.py --project java --set page_size=4 list
python3 loops/plugin_review.py --project java --selection                 # which adapter, with which settings and why
```

Save a review to repeat it later. The file holds the request, the choice, digests of the code and of every file the
adapter looked at, and a digest of the answer.

```sh
python3 loops/plugin_review.py --project java --record compare proof-backlog-sweep-2 proof-backlog-sweep-3 > saved.json
python3 loops/plugin_review.py --inspect saved.json    # what differs by now, without loading the adapter
python3 loops/plugin_review.py --replay saved.json     # the same answer, or exit code 2 with the reasons
python3 loops/plugin_review.py --compare saved.json    # today's adapter and settings on the same inputs
```

Pelican's [launcher](../projects/pelican-swarm-benchmark/runs/review.py) and the original command above
use the same [reader](../projects/pelican-swarm-benchmark/runs/pelican_runs.py). The records remain in
[`loops/`](pelican-swarm-benchmark/runs/README.md). For older calls the host translates just the reader
and manifest paths. Exact replay still checks their bytes and the original input identities before loading.
See the [offline move rehearsal](../restructure.md#projects) to check a saved pair of covers.

A Java `list` also runs the queue's own readers, about fifty files. A change to any of them ends the exact replay of a
saved list. `compare` reads three files and uses none of the queue's code.

Add the code of a new adapter to its `ADAPTERS`. The launchers stay, and don't read the catalog.

Run the [shared cases](../projects/review_cases.py) on a small folder of made-up records. They need only `run_review.py` beside them, so a
reader in another project can use them too. [The contract test](test_review_contract.py) has a complete one outside this checkout.

```python
from review_cases import Reader, problems
assert not problems(Reader("notes", root, catalog, compare, pair=("a", "b"), partial=("a", "gone")))
```

An input that only this repository has comes from the application as an argument. The Java adapter takes the
[queue's history](../projects/queue-history.toml) this way, as `catalog(root, queue=…)`, and shows its documents without it.

Use the [shared reader](../projects/run_review.py) and [optional HTML renderer](../projects/run_html.py) from a loop's own `runs/review.py`.
Supply an explicit catalog and comparison function. They own eligibility, public source selection and domain interpretation.
A `Card` holds a local key, work category, summary, sources and optional phases.
A `Comparison` names the supported observations and marks partial coverage when inputs are missing.
The `loop-review/v1` JSON envelope includes the loop ID. Qualify local keys by loop.
A source pins bytes at a relative path or line. These readers accept regular files up to 8 MiB and skip symlinks.
A digest identifies bytes. Original authorship, publication and authority to execute are separate questions.

## Add or remove a loop

Use one folder per application. Put the first runnable example, its inputs or pins, domain rules, checks and their limits together.
Use the [public client or Rust crates](../engine/guide.md) for replay.
Keep the dependency one-way. The product builds without this folder and installing it launches no application.
There is no discovery step that executes code in a newly added folder.

Keep stable identities separate from where records happen to be stored.
Start with a checked projection over existing evidence. Show what disappears when a required input goes missing.
Treat a proposal, a launch, an observed outcome and a decision to publish as separate events.
Keep large, sensitive or organizer-only inputs outside the checkout.

The Java folder is a first entry point over an existing installation.
The watcher, queue, jobs and publication remain in their current locations.
[llm-dlc/loops](../llm-dlc/README.md) holds existing run material and records with their historical paths.

## Check a change

On Linux with Python 3.11+, the repository test dependencies and cached Cargo inputs, run `bash loops/check.sh`.
Add `--history` for the [historical run control](java-formal-verification/runs/README.md#check-a-historical-import).
It checks the scopes, disposable submission and clean receiver, scheduling, readiness writes, canonical inputs,
experiment recovery, equal-cost plans, both scripted covers and the recorder's request boundary and recovery.
It runs no proof queue, real agent or network request.
Repeat before and after each move. Compare actual identities and execution counts before comparing timings.

### Baseline before moving code

The [cohort and controls](java-formal-verification/README.md) refer to the historical revision `ebf94a96`.
The refactor checks started on `bf6f76676ed52f6f97551e6741ab7f7791531287` with these changes applied.
The corrected selection is repo2 after a prefix change and repo3 after held polls.
Invalid and preview submissions leave zero new readiness operations and jobs.
The equal-cost plan starts A and C. A and B would require a changed input through D.
One failed comparison plus its explicit successor run summary once, comparison twice and audit once.
Restoring the original request still shows the failure.

The [recorder probe](../core/engine/tools/recorder_probe.py) uses one edit, one protected outcome, one attempt and no handoffs.
With 26,878 unit offers the v1 request occupied 1,048,553 bytes.
Adding one would take 1,048,592 bytes, which preparation refused.
In one local release build run eight writers made 64 attempts, all with checked completions and zero missing.
A separate zero exit with a forced missing completion earned no credit.
Fresh-process replay took 5.0 ms. A separate pending intent reconciled in 16.9 ms without another launch.
An independent contender on the journal lock saw a 607 ms p95 wait over 16 samples.
Twenty cold processes reviewing the same outcome saw 618 ms p95 with OS caches intact.
These are observations on a busy host. Compare sample counts and workload before drawing a performance conclusion.
