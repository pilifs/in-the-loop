# The jobs pipeline

For registered allocations, operator lookup and reversible release, see [proof storage](storage.md).

Work that should not run in an agent's session is described as a **job**, committed, and run later by a runner
under limits: a proof, a build, a test run, a dependency resolution. The pipeline's code is in [`build/jobs/`](../build/jobs/pipeline.py).
Every command and import keeps its name in this folder, which also holds the schemas, the guides and the tests.
The records it reads and writes are where they have always been, under [`verification/`](../verification/README.md):
`verification/jobs` (specifications) and `verification/results` (receipts), found by job id through
[`verification/layout.py`](../verification/layout.py). Nothing recorded there is moved.

For a missing dependency, start with [readiness](#setup-a-running-case-asks-for).

## Interface and dependencies

The [pipeline](../build/jobs/pipeline.py) owns [scheduling](../build/jobs/scheduling.py), [sandboxed execution](../build/jobs/sandbox.py),
[receipt collection](../build/jobs/records.py) and [job status](../build/jobs/lifecycle.py). Job files and receipts stay under
`verification/jobs/` and `verification/results/`. [Workload services](../build/jobs/workload_services.py) expose
`Services` and `JobServices` to [generic jobs](../build/jobs/workloads/generic.py) and the
[Java workflow](../projects/java-proof-workflow/workloads/verification.py).
The runner retains resource limits, fetch permissions and receipt approval.
Generic jobs use Python 3.11 or later, Git and the configured isolation tools.
See [format tests](test_formats.py) and [workload checks](test_workloads.py).

## Pipeline files

| File | What it is |
|---|---|
| [`pipeline.py`](pipeline.py) | the one implementation of admission, claiming, execution, collection and reporting, and every command. It was `verification/pipeline.py` until 2026-11-27, and that path is still an entry point that runs this file, so every command a job, a hook or a note names keeps working |
| [`workloads/`](../build/jobs/workloads/generic.py) | what a kind of work means: [`generic.py`](../build/jobs/workloads/generic.py) (nothing: commands, exit codes, outputs) and [`verification.py`](../projects/java-proof-workflow/workloads/verification.py) (the checkers, the build of `jvmcontract`, the verdict lines, numbered examples). [`workload_services.py`](workload_services.py) names the few functions of the runner that one gets |
| [`schema/job.schema.json`](schema/job.schema.json), [`schema/result.schema.json`](schema/result.schema.json) | the second job format, `itl-job/v2` (a purpose, a workload, labels, prerequisites, a permitted environment, required outputs, what a step promises), and its result, `itl-job-result/v2` |
| [`schema/job-format.json`](schema/job-format.json) | the levels of the job format (`itl-job-format/v1`): the level this checkout's code reads, and the level each word added since the first came with ([below](#the-job-format-has-levels-and-the-runner-records-its-code)); [`test_view.py`](test_view.py) holds every word of both job schemas to it |
| [`lifecycle.py`](lifecycle.py) | what became of a job, each question apart: what its processes did (`execution`), what it delivered (`fulfillment`), what it cost by scope (`timing`). One function each, for the runner that writes a result and for a reader of a result written before the blocks were kept; [`test_lifecycle.py`](test_lifecycle.py) |
| [`evidence.py`](evidence.py) | what a step did besides exiting: which tests executed, read from JUnit XML reports or the log's summary lines; [`test_evidence.py`](test_evidence.py) |
| [`scheduling.py`](scheduling.py) | whether a committed job may start, and why not: its prerequisites and its state, one decision for the runner and for every view; [`test_scheduling.py`](test_scheduling.py) |
| [`archives.py`](archives.py) | an archive's identity at two levels, its bytes and its entries, and the level two records are bound at: what a receipt records for each JAR, and what a binding check compares when two builds of one revision differ in their bytes; and a long list of entries as a record of its own, named by its digest, with the receipt that names it ([`readiness.py`](readiness.py) `entries`, `slim`); [`test_archives.py`](test_archives.py), [`test_entry_lists.py`](test_entry_lists.py) |
| [`readiness.py`](readiness.py) | setup a running case asks for: an operation, its resolution in rounds by running the task offline, the bundle and the receipt; [`workloads/resolution.py`](../build/jobs/workloads/resolution.py) is the resolution job's adapter. [`test_readiness.py`](test_readiness.py) resolves a made-up nested build against a repository served on this machine, and [`test_delayed_setup.py`](test_delayed_setup.py) takes it through the pipeline with a runner at work |
| [`batch.py`](batch.py) | a batch of jobs from one manifest: one ordinary job a row, ids the manifest alone decides, and the map from rows to jobs; [`test_batch.py`](test_batch.py) tests the map's rules in process, and [`test_fanout.py`](test_fanout.py) runs the 49 rows of [`fixtures/batch-49.json`](fixtures/batch-49.json) end to end |
| [`script_inventory.py`](script_inventory.py) | Lists scripts under `verification/` and their classification in [the inventory](../verification/scripts.md). The [writer](../llm-dlc/tools/writer_projections.py) renders it after admission. [Recover both files](#recover-both-script-inventory-files-at-one-commit) or [look up all detected callers](#find-a-scripts-callers-at-one-commit) at a local commit. [Tests](test_script_inventory.py) check both routes. |
| [`test_view.py`](test_view.py) | the lifecycle view, the typed `wait` and `collect`, and a queue that could not be read, in throwaway repositories |
| [`test_formats.py`](test_formats.py) | the second format end to end, through `jobs/pipeline.py`, in throwaway repositories: a non-Java job on a PATH with no checker, real tests counted, a missing required output, a refuted claim, a step with no network |
| [`sandbox.py`](sandbox.py) | runs a command where the network is demonstrably off, and records how that was shown |
| [`door.py`](door.py) | a repository door: the one address a build tool is given in place of its repositories, open in a resolution's fetch run and closed in the offline run and in a job's steps; [`test_door.py`](test_door.py) tests it and the fetch run on stand-in tools, and [`test_door_vouching.py`](test_door_vouching.py) what vouches for a staged file, an Ivy repository's paths and a prepared tree that answers alone |
| [`setup.py`](../projects/java-proof-workflow/workloads/setup.py), [`schema/input-lock.schema.json`](schema/input-lock.schema.json) | setup as a tool, behind the `/run-setup` skill: a request, the manifests of its pin job and of its tasks' jobs, the input lock composed from what the pin job wrote, and the setup record in five fixed sections; [`test_setup.py`](test_setup.py) tests the request, the pins and signatures on a made-up git repository, released inputs by blob id, and one request through the pipeline with a mid-proof ask |
| [`template.py`](../projects/java-proof-workflow/workloads/template.py), [`case_task.py`](../projects/java-proof-workflow/workloads/case_task.py), [`profiles/`](profiles/README.md) | the task template of a merged pull request's two pins: what `setup.py expand` writes for a case from the mirror, the repository's build profile and this machine's JDKs, and the step that checks a pin out, builds it and runs the landed test classes, deciding the parent side, the agent preload and the profile's settings itself; the ladder for a SNAPSHOT parent that has gone. [`test_template.py`](test_template.py), [`test_case_task.py`](test_case_task.py) |
| [`rebuild.py`](../projects/java-proof-workflow/workloads/rebuild.py) | the step of the task `rebuilt-inputs`: an input a pin takes from its project's own unreleased builds, built from its own repository at the revision the pin job chose by one rule, and left as a tree in Maven's layout that the case's other tasks read at their door. [`test_rebuild.py`](test_rebuild.py) |
| [`classpath.py`](../projects/java-proof-workflow/workloads/classpath.py) | a caller's runtime class path taken from a readiness receipt's resolved runtime scope, with every jar beside that scope a declared exception, and each entry laid and held to the receipt; [`test_classpath.py`](test_classpath.py) |
| [`records.py`](records.py) | reads the committed records by id, from a git revision or from a working copy; computes the result indexes from the receipts, for `collect` to write and for the audit to compare |
| [`audit.py`](audit.py) | the reconciliation: a read-only join of specifications, receipts, indexes and the runner's state |
| [`test_audit.py`](test_audit.py) | tests both, on a made-up corpus with one fault at a time and on the corpus of the pinned revision |
| [`attempts.py`](attempts.py) | the record and the folders every execution of a job gets before its first byte; [`test_attempts.py`](test_attempts.py) tests it, and [`verification/test_capture.py`](../verification/test_capture.py) what the runner, `prune` and `recover` do with it |
| [`disk.py`](disk.py) | disk, measured: what is free where a runner writes, what a folder holds, and the most it held while a job ran. The runner's free-disk floor and each result's `disk` are computed from it; [`test_disk_admission.py`](test_disk_admission.py) tests it, the floor in report and enforced mode, and `drain` with `admit` |
| [`fixtures/`](fixtures) | the census and the manifest of the corpus at `b52a084f5d11`, the revision the migration started from |

A registered Lean algebraic claim uses a generic offline job and the normal project publisher. Search by algorithm and behavior, inspect its axioms and control, and reopen each original Java application separately. [Lean proof step](lean.md)

## Find a script's callers at one commit

The published JSON samples up to six page paths and six historical records per script.
A caller can change without triggering a new inventory. To check a move, run this from
the checkout root with a repository-relative path and an explicit local revision.

```sh
python3 jobs/script_inventory.py --callers verification/boxes/box_reader.py --at REV --json
```

Replace the example path and `REV`. Omit `--json` for a list to read. The command resolves
the commit once and names the SHA-256 of the current classifier. It reads Git objects offline,
ignoring the index, working files and untracked jobs. It never runs code from that commit.
Use the reported commit and the same classifier to repeat a lookup.

The counts cover direct matches. Job references identify step commands and their recorded outcomes.
Tests and other code can call the script. Pages name it and records cite past use. The class also
follows indirect support through other scripts. The replay check identifies a test or the latest
passing job when available. The lookup runs neither.

Exit 0 (`complete`) includes a query with no detected callers. Static matching can miss dynamic
or external callers. Exit 1 (`missing`) means the tree has no regular verification script at that path.
Exit 2 (`incomplete`) gives the reason a commit or required input could not be read. The lookup
omits symlinks, submodules, binary pages, session traces and the generated inventory itself.
It cannot be combined with `--write`.

## Recover both script inventory files at one commit

For the same v1 files the writer renders, use a local revision and the running tool.
The commit need not contain either generated file. From the repository root run

```sh
python3 jobs/script_inventory.py --at REV --pair
```

This writes one JSON object to standard output. Its `outputs` maps
`verification/scripts.md` and `verification/scripts.json` to UTF-8 text, including
the final newline. Its separate `provenance` gives the commit, root tree, input
digest, schema, classifier and renderer identities, and each output's length and
SHA-256. To display just the page omit `--pair`. For just the v1 JSON use
`--json` in its place. All pinned modes refuse `--write`. The unpinned commands
continue to use the checkout. This does not schedule or publish an inventory.

A private consumer can use the same render directly. With `jobs` on the Python
import path and `revision` supplied by the caller, use

```python
from pathlib import Path
import script_inventory

pair = script_inventory.inventory_at(Path("."), revision)
evidence = pair.provenance()
markdown = pair.outputs["verification/scripts.md"]
catalog = pair.outputs["verification/scripts.json"]
```

Both values are exact bytes from one verified input. `pair.commit`, `pair.tree`,
`pair.input_sha256`, `pair.classifier_sha256`, `pair.renderer_sha256` and the
path-keyed `pair.digests` are available separately. Both routines live in
`jobs/script_inventory.py` and use its SHA-256 at import. For `inputSha256` hash
one compact ASCII JSON array `[path, mode, blobId]` and newline per selected regular
input in Git tree order. The mode is the six-digit Git string. This includes
candidate pages without matches and excludes ordinary generated output edits.
Keep the code identities with that digest when comparing different renders.

The reader resolves the commit once, checks the complete directory listing against
its Git tree IDs, and verifies blob batches for results, job specifications and
the remaining inputs. It never executes files from the selected tree. An
unreadable input, a malformed job or result, a failed batch or a nonregular script
which the writer would list raises `InventoryError`. The CLI exits 2 without either
file. In particular, a symlink ending in `.py` under the script directory can
appear in the writer's path listing. The pair reader reports that parity gap and
never follows it. The [disposable comparison](test_script_inventory_commit.py)
uses a read-only writer stand-in. Use the [full caller lookup](#find-a-scripts-callers-at-one-commit)
for evidence beyond the six-item samples.

Both pinned commands read result indexes only at three locations under
`verification/results/` following the [collector's layout](../verification/layout.py).
These are `index.json`, `YYYY/MM/DD/index.json` and `undated/index.json`. Each
index must contain a `results` list with valid rows. Job outputs never contribute
statuses or enter the input digest, even when an output named `index.json`
contains a `results` field or malformed JSON. An unreadable or malformed index
or job specification still stops the read.

## What the pipeline owns, and what a workload owns

| The pipeline, for every job | A workload, for its kind of work |
|---|---|
| The job's and each attempt's identity, who submitted it and from which run, its case or batch, the source revision, its prerequisites, its resource estimate, its permitted environment, its declared steps and outputs | What a Gradle task, a Maven goal, a test selector or a checker's command means |
| Claiming a job once, scheduling it when it is ready, saying why when it is blocked, deferred or cannot run here, enforcing its budget, capturing its outputs, retrying and superseding | Looking for the tools the work needs and building the ones it builds (`missing`, `prepare`), what a step's environment needs (`step_env`), and what the work may write beside its declared outputs (`also_wrote`: kept as an output when it is there, never missing when it is not; a resolution's long lists of entries) |
| The lifecycle, the measured use, the outputs' digests and the links to the evidence | Reading what a log says (`scan`), and what that means for the question asked (`verdicts`, `conclusion`): "the named tests executed", "the claim is refuted" |

**An adapter reaches the runner through [two small contracts](workload_services.py) and nothing else.** `services` is set
when it is loaded: scanning a log, finding a command, reading Git. `host` comes with a call for one job: where to keep a
built tool, and running a command before the steps under the runner's limits. A resolution job's `host` also carries the
permission to fetch. What an adapter needs beyond that is a new field there, with its reason. The checks that decide over
the machine stay in the runner, among them who may start a release rehearsal.

**The runner works without the Java project.** The [table of folders](../build/libs/layout.py) names the modules that belong to
it (`JAVA_JOBS`). The runner imports one of them, the reader of registered project inputs, and a job that needs it waits where it is missing. The
project's adapter may lie with the runner's or at its planned place in `projects/`. [One test](test_runner_alone.py) runs the real commands with all
of this left out.

A checkout can lack an adapter, or hold one that can't be loaded. Its jobs then wait, and `status` says why. Everything else goes on, up to the commit of
the results. Each adapter names the commands to run after a collect, unless a list under `after_collect` in the settings replaces them.
`commit-paths` names what these commands wrote for the results that wait for a commit, as the
adapters state it (`COLLECT_HOOKS`). Where no adapter knows a command, it and `collect` say so on stderr. A runner loads all adapters when it starts, so a landing never puts
a newer one beside its older code.

A job of the first format (`verification-job/v1`) is the verification workload's, as every job was until
2026-11-27, and runs exactly as it did. A job of the second format names its workload, `generic` when it names
none. A job's **purpose** (`resolve`, `build`, `test`, `verify`, `maintenance`) is kept apart from its labels
(`project`, `tool`, `capability`): a purpose says how to read the result, and a label only groups.

A result's record of its machine lists the pipeline's own tools and those of the job's workload, so a build job's
result does not list checkers and a machine with none installed is not asked for them.

**A job that ran and a claim that held are two things.** The verification workload's `conclusion` reads the
checkers' verdict lines apart from the job's status: `established`, `refuted`, `open`, `mixed`, or `none` when no
checker's line was found, which is never read as established. A job whose every step exits as its specification
expects has passed, and may have refuted its claim.

A direct test-count promise on `lib/tools/test_costs.py run` or `lib/tools/tests_leave_nothing.py` requires the repository reader introduced at format level 4. A wrapper may explicitly select `--tests MIN --test-reader repository-test-runner`, which requires level 5 and the file-count record. A held job names the required reader or readiness feature and the runner handover it needs. The evidence gives the number of distinct test files, executed cases and skipped cases separately, including evidence available after an unexpected process exit.

For a current runner the receipt counts cases executed in the qualifying attempt and lists skipped cases separately. A recovered case retains its first failure and references to both diagnostics. The job archive keeps them under `logs/STEP-test-evidence/RUN/`. An incomplete target leaves the promise unmet. Older summary-only retries retain their recorded outcome, with the qualifying counts marked unknown.

Use `python3 jobs/pipeline.py status JOB` for the attempt's source and the runner code which prepared the inputs and interpreted the steps. `report JOB` links a pipeline failure's stage and structural traceback. The same fields are available as JSON. The traceback contains frame locations and exception type. Argument values, exception payloads, source lines and local variables are omitted.

## A job of the second format

A job that names a **purpose** is written in the second format. Everything else about submitting, committing,
running, collecting and resubmitting it is as for any job ([`verification/README.md`](../verification/README.md)).

```sh
python3 jobs/pipeline.py submit --purpose test --title "Run the parser's tests" \
    --description "What it checks, why, and what a reader of the result should know." \
    --label project:parser --case P07 --requires cargo \
    --phase test --tests 40 --run "cargo test -p parser" \
    --output target/parser-report.json --optional-output target/coverage.txt \
    --cpus 2 --memory 2G --duration 5m
```

| It says | With | What the pipeline does with it |
|---|---|---|
| what kind of work it is | `--purpose resolve\|build\|test\|verify\|maintenance` | Says how to read the result. Kept apart from `--label KEY:VALUE` (`project`, `tool`, `capability`, any other), which only group. `--capability X` is the label `capability:X` |
| which adapter knows what its steps mean | `--workload NAME` | `generic` when it names none: commands, exit codes, outputs, and requirements looked for on PATH. A job whose adapter this checkout does not have is not started, and `status` says why |
| the case it belongs to, and what must come first | `--case`, `--needs JOB` | The job starts once that job, or one that supersedes it, has passed. Until then it waits. If the prerequisite ended without passing, the job is blocked: nothing of it runs, no attempt is consumed, and resubmitting the prerequisite releases it with its own file unchanged |
| what its steps may reach | `--network host\|none\|fetch` | `host` is the machine's network, as every job of the first format has it. `none` is enforced: the step runs in a network namespace with a loopback interface alone ([`sandbox.py`](sandbox.py)), and its record keeps what a probe saw there. A machine that cannot enforce it does not start the job. `fetch` is for a step of a `resolve` job alone |
| that a step runs tests | `--tests MIN`, `--test-reports GLOB`, `--expect-failing TEST` | The step is held to evidence: at least MIN tests executed, read from the reports or else from the log's summary lines (this repository's own test runner, cargo, unittest, pytest, Maven, Gradle). A step that exited as expected and shows none has not kept its promise (VF-070). With `--expect-failing` and `--expect-exit`, a regression test that fails by assertion on the revision before its fix is a fulfilled job, and a build that broke before any test ran is not. A step with no promise (a compile) is asked for nothing. **A Gradle step needs `--test-reports`** (`**/build/test-results/**/*.xml`, say): Gradle prints its one summary line, `N tests completed, M failed`, only when a test failed, so a run in which every test passed leaves nothing in the log to count, and so does `pytest -q` without its last line. Only reports written since the step began count, so an earlier step's or a committed report keeps no promise |
| which outputs it must leave | `--output PATH` (required), `--optional-output PATH` | A required output that is not there leaves the job unfulfilled, whatever its steps exited with |
| what its steps' time counts as | `--phase resolve\|fetch\|prepare\|build\|test\|proof\|other` | `timing.byPhase` in the result |

A step searches the runner's `PATH` and `$XDG_DATA_HOME/in-the-loop/runner-tools`
(default `~/.local/share/in-the-loop/runner-tools`). Install ripgrep with the host package manager or place its
executable there as `rg`. The runner exposes that single binary read-only at `/run/itl-tools/rg` in an empty-home
step. Declare `--requires rg` when a search is essential. Submission warns about commands absent from the runner
environment and preparation records a missing declared prerequisite by name.

An ordinary job on routed storage starts each step with an empty home. Declare the tools even if a
Python script launches them. Preparation stops before the first step if it cannot provide the requested
Java or Rust tools.

- Use `--requires java` to run Java and `--requires javac` to compile it. Declare both when needed.
  The runner finds one installation on its search path or through its own `JAVA_HOME`, mounts it read-only
  and sets the step's `JAVA_HOME` and search path. In the verification workload, `--requires tlc` supplies
  the TLC jar as `TLA2TOOLS_JAR` and its Java runtime. Use `--needs-readiness` to declare additional
  JDK releases or other build inputs.
- Use `--requires cargo` for Cargo or `--requires rustc` for the compiler alone. The runner checks for system
  tools or selects the installed rustup toolchain. The step gets that toolchain read-only and calls the binaries
  directly.

Cargo unpacks sources and keeps its locks in private step scratch. It can read the runner's public crates.io
sparse index and downloaded archives read-only. The runner keeps its own `~/.cargo/config.toml`, other registries
and unpacked sources private. Use `--locked --offline` with a populated cache. Declaring Cargo does not fetch missing crates.
A job that sets its own `CARGO_HOME` supplies that cache itself. A job with a readiness keeps its declared
input view and must include the tools and dependencies it needs there.

`--phase`, `--tests`, `--test-reports` and `--expect-failing` describe the steps given on the same command line.
A job with steps that differ is written as a file ([`schema/job.schema.json`](schema/job.schema.json)) and
submitted with `--from-file`.

A single `submit` checks both the flat folder and the job's day folder for the
ID under one checkout's submission lock, before writing any readiness requests.
When two commands generate the same ID, an equivalent retry reuses the original
file. Different specifications under that ID are refused, even with `--force`.
With an explicit ID from `--from-file`, `--force` can replace one readable job
in its existing location. Two copies, even identical ones, or an unreadable
file stop submission. A dry run checks the current files without reserving the
name. Separate checkouts still need an integration check.

A job records the run its submitter works in (`submitted.run`, as `single-NAME`), read from the systemd scope the
loop runs its agent in, so that nobody has to infer it later from times (VF-077). It is not the source revision,
and not who collects. A job of the first format records it too. `submitted.phase` is there when the submitter
says it (`--run-phase`). A loop's agent cannot read its run's phase from where it runs.

### Wait for the checker built by several briefs

Use `submit --after-brief NAME` once per brief, or put their names in the job's `links.afterBriefs` list in a
manifest template. Omit `--revision`. This schedule applies to both job formats. The job waits for a
completed domain landing for every named brief in the same committed history. A setup, an open run, a failure
or an uncommitted edit cannot release it. A completed result with caveats counts when its domain landing is
recorded. The runner verifies that the landing commits belong to the selected history.

`view ID` shows a waiting job with an empty source until the condition is met. The runner then uses the
first commit on the queue head's first-parent history containing the job and all those completed results.
Later edits to the checker leave that source unchanged. Each commit is read at the place where it keeps the brief,
`briefs/accepted/` or `planning/accepted/`. A commit with a copy in both supplies nothing, so the job waits while the
head has two. It also waits when one of these commits can't be read. The verification workload builds or reuses
`jvmcontract` from the selected commit's `lib` tree. Ordinary priorities and the runner's minimum still apply.
Job format 13 keeps an earlier runner from admitting the job. A batch retry keeps the condition.
The [offline checker build comparison](../verification/experiments/checker-builds/README.md) examines
which rebuilds a narrower rule could identify in advance and why the full tree still matters.

### Rehearsing a release

Use `python3 jobs/pipeline.py run --release-rehearsal JOB` in the operator's terminal in the refreshed
integration checkout. The runner selects one
committed [release rehearsal](../build/jobs/workloads/release_rehearsal.py), a `release_rehearsal` job with an exact base and target. It requires systemd resource limits.
An unattended runner leaves these jobs held. The original generic attempts that referenced the hidden
host checkout also stay held while unstarted. Select the replacement by ID.

The tool checks the installed writer against the job's source. It runs from the installation with an
empty output tree and uses disposable Git, archive and CDN destinations. No submitted script or
environment runs on the host. The job's CPU allocation sets the number of redaction workers. A routed
attempt keeps its temporary clone, archive and CDN under its own data volume allocation. The normal
collector receives the summary and timing record. A nonzero exit means this invocation has no passing
rehearsal. Inspect `python3 jobs/pipeline.py status JOB` before requesting a live release.

### Which turn submitted a job?

A work cycle can record `submitted.turn` with one-based `leg` and `cycle` numbers.
The collector retains the whole submission in `job.spec.submitted` on the result.
Single-job `submit --from-file` and `resubmit` discard the previous `by`, `session`, `run`, `phase` and `turn`, even when the current session is unknown.
Use `submit --by` to name the submitter and `--session` to override the client session.
[Batches](#a-batch-from-a-manifest) use the manifest’s declared submitter so replay writes identical bytes.
Reassigning a manifest to another run removes any earlier turn.

For a [registered domain comparison](../llm-dlc/project-proof.md), `project-job`
takes the owner from the frozen registration. Preserve the manifest's `submitted`
header and each row's `projectParent` when combining those cases. A missing
or conflicting owner in such a batch stops the submission before any job is
written. A later session replaying it supplies no new owner. These fields
grant no setup permit and add no scheduling labels.

The [launcher](../llm-dlc/tools/feature-loop.sh) clears any inherited `ITL_JOB_TURN` and sets it for work cycles alone.
It contains the SHA-256 of the scope name after `feature-loop-` and before `.scope`, a NUL byte and the absolute checkout path, followed by a colon and each decimal number separated by a colon.
Submission checks the digest against the actual scope and repository before copying the numbers.
If the client drops the marker, the scope is unavailable or the checkout differs, the turn stays unknown.
The marker is a local attribution claim. It grants no authority and supplies no proof of execution.
The field requires [job format level 10](schema/job-format.json). Earlier runners hold such jobs until handover.

Generated schedule jobs now name the `schedule-cover/v1` input reader in `projectWork.reader`.
Submission stamps level 11. A runner below that level holds the job until compatible code lands.
Older registrations retain their original level and input checks. When extending the input inventory,
land the reader first and check the runner's level with `pipeline.py view` before submitting an
expensive batch. Preparing a manifest alone queues nothing. A lower priority changes order only.
Never remove a registration to make a job pass admission.

### Step timeout evidence

[The time rules](timeout_policy.py) give an explicit job timeout precedence over the default of four times
the estimate with a five-minute floor. The machine ceiling caps both. A step can lower its own timeout.
At a poll strictly past that timeout the runner starts sampling for a stall. Output growth or CPU use above
1% resets the window, as does a missing CPU measurement. A poll strictly past the ceiling stops the step
regardless of progress. The duration warning uses the ratio of total requested step time to the estimate,
rounded to two decimals, strictly above two.

The [runner decisions](runner_time.py) receive the job purpose, or `legacy` when absent.
The current functions use the same defaults for every purpose.
The runner passes only the job limit and the parsed override to the step rule.
An omitted or empty duration leaves the override absent.
An explicit `0s` fixes the threshold at zero before the rule runs.

Each new executed step carries a `step-timeout/v1` object in `timeoutJournal`.
It records the ordered samples requested by the rule, the final poll in seconds since step start
(null if there was no poll), and a truncation flag. Each sample holds elapsed seconds, CPU seconds
(or null) and the output byte count. Polls that changed no decision between samples are omitted.
Only the first 512 samples are kept per step. A truncated journal or an older receipt without one
leaves the progress decision open. The journal covers the timeout rule alone.
The runner can still cancel a step independently.

### What its result says

One status word used to answer several questions. A result now keeps them apart, in a job of either format
([`schema/result.schema.json`](schema/result.schema.json)):

| Block | The question | Its values |
|---|---|---|
| `execution` | What did the processes do? | The steps planned, run, as expected and skipped; `stopped` names the first step that did not go as expected and why: `exit`, `signal`, `timeout`, `stalled`, `ceiling`, `memory-limit`, `machine-memory`, `cancelled`, `preparation`, `unmet-promise`, or `not-run` |
| `fulfillment` | Did the job deliver what it declared? | `fulfilled`; `unfulfilled`, with every reason (`step`, `promise`, `output`, `skipped`, `preparation`, `not-run`); `undetermined` for a job stopped before it ended, which runs again |
| `declared` | What became of each declared output? | `added`, `modified`, `deleted`, `changed`, `unchanged`, `missing` (every step ran to its exit and it is not there), `never-reached` (the job was stopped, or skipped a step, before it); with `required`, the consumer the job named and the attempt that produced it. The files' digests are under `outputs` |
| a step's `evidence`, `network`, `phase` | What did the step do besides exiting, and with what network? | The tests executed, failed and skipped, the names of the ones that failed, and the source read (`junit-xml`, `log: cargo test`, ..., or `none`: nothing shows any ran); the probe of a step that had no network |
| `conclusion` | What does it mean for the question asked? | The workload's: `established`, `refuted`, `open`, `mixed`, `none` for the verification workload. Absent where the workload concludes nothing |
| `timing` | What did it cost, and of what is each number a measure? | `queueWait`, `elapsed`, `preparation`, `requestedSteps`, each with seconds and a state: `measured` (a measured zero is one), `derived`, `partial`, `not-run`, `unknown`; and `queue`, the job's moments before the attempt began and the spans between them (below) |

`status` stays the one word the indexes and the reports use. For a job of the second format it is `passed` only
when the job is fulfilled: a job whose every process exited as expected and which did not deliver what it
declared is `failed`, and `execution.status` goes on saying `passed`. For a job of the first format nothing
changes: its outputs were never required and its steps promise nothing.

A result written before the blocks were kept (every one collected until 2026-11-27) has none of them. `lifecycle.facets(job, result, derived=True)` computes
them from what it does hold and marks them `derived`: the receipt of `20261127-054106` then says 41 seconds
elapsed, measured, 41 seconds of preparation, derived, and requested steps that were `not-run`, where its index
entry said 0 seconds and its receipt 41.

**From the moment a job was written to its start.** `queueWait` is counted from the job file's `submitted.at`,
and for a batch's job that is its manifest's `created`, not the moment the job was written (the same manifest must
give the same ids). The first review job of jsoup #2615 read as having waited 12 hours 13 minutes; from the
command that wrote it to its start it waited 40 minutes. Since 2026-12-04 [`job_times.py`](job_times.py)
records each observation on its own line using the clock of the command that made it.

| Moment | Recorded by |
|---|---|
| `written` | the command that wrote the job's file: `submit`, a manifest's row, `resubmit`, `resolve` |
| `announced` | the first `nudge` that recorded this job, including whether it found a runner at work here or in another workspace |
| `seen` | a runner's first look at the queue that found the job |
| `decided` | the first time a runner said each state of it that is not a start (`waiting`, `deferred`, `held`, `blocked`), with the reason |
| `admitted` | a runner's claim of the job, once for each attempt |

**A job can be committed, seen and admitted without a recorded announcement.**
On the [direct commit path](../factory/older/sync_commands/commit.py), `sync.py commit` calls
[`nudge_queue`](../factory/older/sync.py), which compares the committed change to its first parent.
If job files or priorities changed, it passes that same Git commit to `pipeline.py nudge --rev COMMIT`.
With a writer configured, the command returns through [`writer_commit.commit`](../factory/landing/writer_commit.py)
before that step. For new waiting work, the keeper's [`ensure_runner`](../build/orchestration/queue/queue_keeping.py)
can nudge an active runner or start one separately. A nudge alone starts nothing.

The keeper's [`nudge`](../llm-dlc/tools/run_common.py) passes no revision or job IDs. In [`pipeline.py`](pipeline.py),
`cmd_nudge` updates the nudge file in the state directory. A runner watching that directory
rescans the queue when it notices the change. A runner using a different state directory can
still find the job at startup or on a periodic poll (`cmd_run`).

For the per-job record, `announced_jobs` counts added and modified job files in an ordinary commit.
The initial commit is compared with an empty tree. A revision range selects no jobs.
For a merge it counts job IDs new to the first parent's line, once each across flat and dated paths.
The revision selects only the announcements. The runner still rescans its queue.
Without `--rev`, the nudge uses the checkout's latest commit (`default_rev`, normally jj's `@-`,
otherwise Git's `HEAD`). Suppose the writer admits
a commit adding a job. If the latest commit when the keeper nudges changes only documentation,
the nudge records no announcement for that job. The rescan can still find it.

A result's `timing.queue` holds `writtenAt`, `announcedAt`, `seenAt`, `admittedAt`,
`startedAt`, any runner `decisions` and the spans `writtenToAnnounced`, `announcedToSeen`, `seenToAdmitted`,
`admittedToStart` and `writtenToStart`. A span is `measured` when both ends were recorded.
If either is missing, the span is `unknown`. A measured zero requires both times.
If nothing was recorded for the job, the result has no `queue` block.
See `block`, `span` and `shown` in [`job_times.py`](job_times.py).

* With an announcement, `runnerAtWorkWhenAnnounced: false` means the nudge found no active runner.
  A value of `true` alone cannot tell you whether the runner saw the job.
* Without a recorded announcement, `announcedAt` is null in the block and absent from
  the job's `times` in `view`. Both omit `runnerAtWorkWhenAnnounced`.
  The spans `writtenToAnnounced` and `announcedToSeen` are `unknown`. The other spans can still be measured.

`view` shows the recorded queue events in `times` and can include `waitingSeconds` before admission.
After a minute, `status` can say "written 24m00s ago, announced with no runner at work, not seen by a runner yet".
`report` can say "started 39m54s after it was written" and show where that time went.
In `report --format json`, look under `queue`.

Different workspaces can write the job, announce it and run it. With the workspace's own state folder,
jj workspaces share the record in `verification-job-times.jsonl` beside the runner's
lock in jj's store. In a plain Git checkout or with a separate state folder, the record is `job-times.jsonl`
in that folder. The file stays uncommitted. A failed write changes no job.
See `times_file` and `job_moment` in [`pipeline.py`](pipeline.py).

### Local capacity at admission

The runner records `runner.assignment` on a result and `assignment` on its claim.
In `itl-worker-slots/v1`, each runner start has a fresh `instance`, including after a handover in the same process.
Successful claims have increasing `sequence` numbers from one.
`active` lists the earlier claims occupying slots when the runner applied the worker limit.
`early` marks work which must also leave a slot for the foreground.
The runner saves this observation with the exclusive claim under the runner and budget locks, before launching the thread.
The sequence is local and can have gaps in a later export.
It cannot establish the order of decisions by different runners.

The result also carries `runner.capacity` in `itl-runner-capacity/v1`.
Under the same lock the runner records each active claim’s number, CPU charge and reserved memory.
The first probe records this job’s request, including any extra reservation for a cold tool build.
Early setup makes a second probe with the foreground reservation added.
Each probe carries its own physical memory sample in bytes.
A null sample means the runner could not read it and skipped the comparison to `floorBytes`.
The [local rule](runner_capacity.py) checks CPUs with a tolerance of 1e-9, then reserved bytes and then available memory above the floor.
Only successful admissions have this record.
The shared controller ledger, disk checks and events between admissions stay separate.

## Setup a running case asks for

Describe the task once, so a build can discover all its missing inputs together (VF-076).
For [a new task in an existing setup](#add-a-task-mid-proof), use the operation file that
`setup.py tasks` emits. Check [source permissions](#readiness-sources) and the
[Gradle command](#gradle-readiness-with-and-without-a-door) before submitting a consumer.

For an ordinary job, `--needs-readiness` takes the task’s `operation` path.
Adapt the following test command, outputs, test minimum and estimates to your case.

```sh
python3 jobs/pipeline.py submit --purpose test --case S48 --title "Read the generated WARs" \
    --description "Exercise the WAR reader using the prepared dependencies." --capability tests:war \
    --needs-readiness operation.json --network none --output out/readback.json \
    --phase test --tests 1 --run "tools/read_wars.sh" --cpus 2 --memory 2G --duration 5m
```

If a job of a manifest requires a prepared view, set `"needs": [{"readiness": "KEY"}]` and
`"environment": {"network": "none"}`. Use the [operation key](#what-the-operation-binds) for the task.
The [Java handoff](../llm-dlc/tools/project_evidence.py) calls it `receiptKey`.

A job can name the commit that it runs at, with `--revision` or with `source` in a manifest. That commit must have the job's
requests already, because they are read there. Otherwise nothing is submitted, even if the requests are answered by now.
A name such as `HEAD~1` or a branch is looked up once, at submission. The job states the full ID and stays at that commit when
the branch moves on. Its format level comes from the requests there. A preview shows the ID too.

### Gradle readiness with and without a door

Inspect the operation's `door` field. Use the same command shape for resolution and the consuming job.

| Operation | Command | How it gets modules |
|---|---|---|
| Without a door | `gradle --offline -I "$ITL_READINESS_GRADLE_INIT" …` | The init script adds the prepared file repository. A Gradle cache alone can miss plugins. |
| With a door | `gradle -I "$ITL_READINESS_GRADLE_INIT" …` | Offline mode would prevent the initial request to the loopback door. The runner repeats the task behind the closed door. |

Maven uses `$ITL_READINESS_M2` without a door and the supplied home’s `settings.xml` with one.
The runner supplies `ITL_READINESS_DOOR` to steps with a door. Declare extra inputs in `reads`.
Each step starts with an empty home and temporary space. A build daemon cannot prepare a later step.
Check [source permissions](#readiness-sources) before [submitting the consumer](#setup-a-running-case-asks-for).

For a withheld receipt, run `python3 jobs/pipeline.py view ID` on the waiting job. Under `jobs[0].needs`, find
the entry with the `readiness` key. Read `why` for the stage and outcome before asking for another resolution.
For a job in that entry's `resolvers` list, run `python3 jobs/pipeline.py report RESOLUTION_ID --format json`.
Once collected, `results[0].result` gives the path to `result.json`. Beside it, open
`outputs/verification/readiness/receipts/KEY.json` with that readiness key.

In the receipt, `fetchRun.steps` and `offline.steps` show each command (`run`) and its exit code (`exitCode`) for
the phases that ran. Their log paths refer to the runner. At level `tests-run`, look for
`offline.evidence.executed`. An early failure can leave the test count unknown. In a case task's test record,
`tests - skipped` counts the tests that ran and `buildExit` is the build's exit code.

### Reusing a Gradle build

Only verified Gradle distributions and isolated build-logic cache entries can carry over
from the fetch run as build state. Project outputs must come from a closed-door run.
The setup task still performs its own offline check.

When the runner mounts the retained artifacts read-only as `ITL_RETAINED_JARS`, the
[project worker](../llm-dlc/tools/project_worker.py) checks the supplied tree digest and each
requested JAR against setup’s byte or permitted entry-level binding. An absent tree or mismatch
falls back to rebuilding from pinned source. A cache hit alone cannot qualify the deployment.

### What the operation binds

`operation.json` is a **readiness operation** (`itl-readiness-operation/v1`, [`readiness.py`](readiness.py)): what
"ready" means for this task.

| It binds | With |
|---|---|
| which task this is | `describes`: the project, revisions, module, task or goal, profiles, wrapper, toolchain, platform, configuration. Anything that would make it another operation |
| how far "ready" goes | `level`: `configures`, `resolves`, `builds`, `tests-run` or `readable`. A task graph that configures is not dependencies that resolve, and neither is a packaged result that was read. `tests-run` is shown, not said: the offline run must leave evidence of tests that executed (`task.tests`: `reports`, JUnit XML under `$ITL_READINESS_OUT`, and `min`; with no reports the log's summary lines are read), and a task that ran through with none is withheld as `tests-not-shown` |
| the prepared inputs it starts from | `base.path`, on the runner. `base.without` leaves paths out, and `base.asOf` (`time`, and the folders `under` which it holds) leaves out every file written after a time, by the files' own times: an earlier state of a cache in one line. The receipt then says `reconstructed` (not the base as it stands), how many paths `asOf` left out, and repeats `base.why`, where the operation says whether that state is one the base was ever in |
| what else on the runner the task reads | `reads`: whole paths beside the base, bound read-only. A bare path is declared and no more (a JDK under `~/.sdkman`, which the machine provides). `{"path", "sha256"}` is an input: the file or folder is read in full against that digest before the first round and again before a job is handed the bundle, and the receipt and the job's result say `verified` with the files and bytes (`python3 jobs/readiness.py digest PATH` prints the digest: of a folder, that of its files by path, as a bundle's). Nothing else under the runner's home is there (below) |
| how the view is laid | `view.env`, the variable the task finds it by; `view.walk`, the folders a tool walks |
| the task itself | `task.steps`: the commands the consumer will run, run here the same way; `task.env` for variables they need. `task.independent` says the steps do not depend on each other (one a pin): then each runs though another failed, and one round learns what all of them lack |
| what it must leave | `outputs`: files under `$ITL_READINESS_OUT`, optionally equal to a committed JSON file or a digest |
| where a discovered input may come from | `repositories` (Maven layout) and `pinned` inputs with their digests (a tool distribution) |
| how the consumer finds the result | `view.env`: the variable that names the prepared view |

Its **key** is the digest of all of that but the title, who asks and the estimate. Two cases that need the same
operation share one request (`verification/readiness/KEY.json`, committed with the first job that asks) and one
resolution; another toolchain or profile is another key.

**What happens.** The job that asks is `waiting`, alone: every other job goes on. The view lists the request
under `readiness`, `unanswered` while no receipt is ready or withheld and no job is on its way. The watcher
admits a **resolution job** for it by committing what `python3 jobs/pipeline.py resolve` writes
([`queue_keeping.py`](../build/orchestration/queue/queue_keeping.py) does it at each look), and that job runs through the same
scheduler as any other. The [source policy](#readiness-sources) applies to the resolver.
Only a resolution job's steps are told those sources.

Use `resolve --dry-run` to preview which jobs would be written. With `--json`, `dryRun` is true and
`written` lists the proposed jobs. A preview creates no files to commit.

### Prepared inputs and resolution

**What a step on a view is given.** The view by the variable the operation names (and `ITL_READINESS_VIEW`),
and three things for the build tools. `ITL_READINESS_M2` is the view's Maven-layout folder: the base's modules
and the fetched ones, one tree, which a Maven build takes as its local repository or a mirror.
`ITL_READINESS_FETCHED_M2` is the fetched modules alone, in the same layout, each whole. And
`ITL_READINESS_GRADLE_INIT` is an init script written into the view: a Gradle build run as `gradle --offline -I
"$ITL_READINESS_GRADLE_INIT" ...` gets a file repository over the fetched modules, ahead of its own
repositories, for its projects, its build scripts' class paths and its plugins. Over the fetched ones alone,
because a Maven local repository often holds a module's POM with no JAR, and Gradle, having read a POM in a
repository, looks for the JAR nowhere else. It needs one because Gradle offline reads a remote
repository's modules from its own cache and nowhere else, and nothing but Gradle can write that cache with its
records; a file repository is read whatever `--offline` says. A module whose POM says it was published with
Gradle's module metadata is fetched with its `.module` file, which Gradle then requires. A build that keeps its
repositories in its settings gets the repository there; plugins of the settings script itself are resolved
before the script runs and are not served. The gate for it is
[`verification/merged-pr-links/s01-s50/gradle-module/gate.py`](../verification/merged-pr-links/s01-s50/gradle-module/gate.py),
on a compile of Spring Boot's core module with a library taken out of every cache.

The resolution is **rounds**: lay the base and what is staged so far into a view; run the task with no network
(a network namespace with loopback alone, the base bound read-only) and read its log for what it could not find;
fetch exactly that, verified (a repository's own checksum for a coordinate, the operation's digest for a pinned
input), into staging; go again. A second stage that asks for a prerequisite nobody knew of is one more round.
**A resolution goes on for as long as a round asks for something new**, and stops when one does not: it then ran
through, or it asks again for what it was given (`no-progress`), or names nothing it lacks (`undiagnosed`). The
backstop is 50 rounds (`readiness.CEILING`); an operation may name fewer (`rounds`), and until 2026-12-03 one that
named none got five, which withheld resolutions that were still progressing (VF-097 item 3). The receipt says how
it ended under `resolution`: the rounds and fetch runs that ran, the ceiling and whose it was, for each round how
many things it asked for that no run had asked for before (`askedNew`), and `stopped` with its reason in words
(`ran-through`, `nothing-new`, `ceiling`, or `withheld` for a fault that is not about rounds).
A module is fetched as its POM, its Gradle module metadata when the POM names it, and its main JAR, with the
parent POMs its POM names, as far up as a repository has them (no tool reads a POM without them); a file a tool
names beside those (a classifier's JAR: `Could not find a-1.0-linux.jar (g:a:1.0)`) is fetched by its name.

#### How a door resolves a build

**A fetch run behind a door** ([`door.py`](door.py)) comes before the rounds when the operation has a `door`.
Rounds start the tool once for every level of the graph the base lacks (eleven for one S case), and cannot
finish where the tool names one artifact a failure (a Maven plugin's closure). With a door the tool asks as it
would online, and the machine decides what it reaches:

- **The door is one address**, `http://127.0.0.1:18480/` in the task's own network namespace (`door.port` names
  another), where every path is a repository's in Maven's layout. It answers from what is staged, then from
  what the base already holds (`door.held`: a Maven-layout folder of the base, or the file store of its Gradle
  cache, served as it is and never copied), then from the operation's `repositories` in their order. A path
  that leads out of a repository, however it is written (`..`, `%2e%2e`, a second encoding), is no path: `400`.
- **`door.tools` says how the tool is pointed at it.** `maven`: a `settings.xml` in the run's otherwise empty
  home (`~/.m2/settings.xml`, also `ITL_READINESS_MAVEN_SETTINGS`) with the door as the mirror of everything,
  which a Maven that another build starts reads too. `gradle`: the view's init script, which with a door sends
  every repository of the build, of its settings and of its plugin management there; the task runs `gradle -I
  "$ITL_READINESS_GRADLE_INIT" ...` with **no** `--offline`. A tool of another kind reads `ITL_READINESS_DOOR`.
- **The fetch run** is the task's own steps, once, in the clean sandbox, with `ITL_READINESS_PHASE=fetch`. The
  door is **open**: it is asked inside the namespace and answers from the resolver's process outside it (the
  listening socket is made inside and handed out), so the task reaches the door and nothing else, which a probe
  inside shows (`fetchRun.network.door`). What the door asks upstream goes by the fetcher's rules: a mirror on
  the machine with no permission, outside the allowed sources and (under `fetch_unlisted = "warn"`) any https
  one, warned and proposed, every redirect checked, one request at a time per host. Each file is verified against its repository's own SHA-1, kept in the pool and staged:
  it arrives beside the staging folder and is moved in once verified, so staging holds verified files alone at
  every moment. The run's own writes, its tool's cache and its exit code are thrown away, its work tree
  included: the task reads the tree as it is, and what it writes there goes to a folder that is discarded (an
  overlay; `fetchRun.network.alone.workTree` says so, or says that this host cannot and the tree was written
  in place). When the run ends the door ends with it: it asks nobody from then on, the connections it still
  held are closed, and every process the tool started is gone with the tool's process namespace.
- **Then the rounds, behind the same door, closed** (`ITL_READINESS_PHASE=offline`): it has no upstream and runs
  inside the namespace beside the task, answering from the base and what is staged. The task asks for what it
  asked in the fetch run and is answered from the bundle-to-be, so a build that resolved online resolves here
  by construction, with no second way of reading files to go wrong. Only this run decides readiness. What the
  closed door could not serve is known by its path, and the repositories are asked for exactly that before the
  next round; when that brings nothing, the log is read as without a door. The closed door is told what to
  serve by a file the task cannot write. Its list of what it could not serve is written where the task runs,
  so it is read as no more than a list of paths of a repository: a row that is not one is dropped, and a path
  every repository said it does not have is asked for once in a resolution, however many rounds name it.
- **A door opened again between two rounds.** A closed door shows one layer of a graph a start: a POM it lacked
  hides what that POM names, and Gradle stops at the first configuration it cannot resolve. When a second failed
  round in a row still brought something (or the first after an unsuccessful fetch run), the door opens again.
  If every step ran, only steps whose exit was outside their `expectExit` run again. A partial run repeats the
  original sequence. The next offline round records that fetch in `rounds[].fetchRun` and decides readiness. A task
  that asked the opened door for nothing new is not given a third fetch run. Spring Framework #37593 took seven
  rounds of 2 to 8 paths each on 2026-12-01, after a fetch run that had failed on a request that timed out.
- **A tool's own timeouts.** What an open door asks upstream waits its turn in the machine's queue, behind every
  other resolution's requests. Gradle gives a request 30 seconds and then treats the repository as unreachable for
  the rest of the build, so the view's init script gives a Gradle with a door 30 minutes
  (`org.gradle.internal.http.socketTimeout` and `connectionTimeout`, unless the build's command line sets them).
- **What does not get through.** A source the machine may not ask (under strict mode, or one that is not https) is refused at the door (`403` to the tool),
  and the resolution is withheld as `unauthorized-source` with the address in `asked`, so `pipeline.py sources`
  shows it. A file that is not what its repository's checksum says is not served (`502`), and the resolution is
  withheld as `digest-mismatch`. A file with no checksum beside it reaches the tool in the fetch run, is marked
  `unverifiable`, counted apart from what was fetched and verified (`served.unverified`), and is never staged:
  the offline run then lacks it, and the answer is `unverifiable`. An answer the fetcher has no name for (cut
  short, no status line, an address it cannot write) is `repository-unavailable`, and leaves no part of a file.
- **A file a repository may change** (an index of versions, a snapshot's file: `door.mutable`) is verified and
  staged like any other, asked for each time and never pooled. What came from outside the machine is **kept**,
  though, as it was when last fetched (the store's `snapshots/`, by the address it came from), and stands in only
  when its repository later answers that it no longer has it: the file's record then says `kept`, with when it
  was fetched, and that it was verified then. A snapshot repository expires what it serves (the parent POM of
  three Jackson 3.1 pins was gone when their setup asked: VF-097 item 12). `python3 jobs/readiness.py
  keep-snapshots` keeps the snapshot files of the bundles already published on a machine, without a request.
- **Confirmed misses and snapshot routing.** Confirmed HTTP `404`/`410` responses for immutable outside artifacts
  (and their sidecar checksums, never `door.mutable` paths, local mirrors, pinned files, or `401`/`403`/`429`/`5xx`
  errors) are cached under the store's `absent/` folder for `absentTtl` seconds (default 24 hours) and cleared if
  the URL is later pooled; cached misses are reported in `upstream.cachedAbsent` and `fetch.doorAsked.cachedAbsent`
  and do not leave the machine. `repositories_for_path` also skips known release-only repositories (Maven Central,
  Gradle Plugin Portal, Spring release/milestone, Google Maven, etc.) for `-SNAPSHOT` paths and skips known
  snapshot-only repositories (`repo.spring.io/snapshot/`, Sonatype/Apache snapshots) for immutable release paths.
- **A job that runs on the bundle** gets the same closed door in every step, and the same settings in its home:
  its result says so (`readiness[].door`, and each step's `network.door`, which is what a probe in the step's
  own sandbox saw when it asked the door what it is: a step whose door cannot be shown so is not run).

The receipt has the fetch run (`fetchRun`: its steps, the probe, what the door served from where, every path
asked of an outside repository with its bytes and seconds), each round's door (`rounds[].door`) and what its
misses were then asked of the repositories (`rounds[].upstream`), every question a door's upstream put to a
repository in the whole resolution (`fetch.doorAsked`: the ones answered "not here" are requests too), the
phase that brought each file (`phase`, also in the bundle's manifest), and how often the tool was started
(`starts`). On
the fixtures of [`test_door.py`](test_door.py): the nested build is ready after two starts where rounds take
three, and a tool that names one artifact a failure, with a closure of twenty, after two where rounds take
twenty-one.

A repository that is gone has a **stand-in** where a person approved one for the machine: the stand-in is asked
in its place, never after it, and the receipt says so (`replaced`). A stand-in that is a mirror on the machine
needs no approval: the operation names it, since the door asks the operation's repositories and never the ones
the build file names.

#### Isolation for each step

**The task runs on prepared inputs alone** ([`sandbox.py`](sandbox.py), `alone`), in a resolution's rounds and
in every step of a job that needs a readiness (such a job's steps all have no network; `submit` sets it, and a
job that says otherwise is not valid). Its home directory is an empty folder of that run's own and so are `/tmp`
and `/var/tmp`, and `/dev/shm` is empty; it has a process namespace of its own, so whatever it starts ends
with it (a build daemon does not outlive its step), and an empty `/run`, so that no socket file of a service
of the host's answers it (a container engine, the user's bus, the resolver: the probe looks). It can write in
its work (in a resolution: its work tree, its output folder and its scratch folder, and no other folder of the
attempt), and read the view, the base, the bundle and what the operation `reads`. So no
`~/.m2`, no `~/.gradle`, no settings of the user's: a build that passes read its inputs from the base and the
bundle, or it did not pass. What a build must still read from elsewhere is named under `reads`, with its digest
when it is an input and not a tool: verified so, it is known to be the same bytes each time, which is less than
fetched from a source by a resolution, and the operation's `base.why` is where to say which it is. The variables that point a build tool at a cache or a home of its own
(`GRADLE_USER_HOME`, `MAVEN_OPTS` and the like, `sandbox.CACHE_VARIABLES`) are not handed down, and the task sets
its own. A resolution's task also gets `ITL_READINESS_SCRATCH`, a folder that lasts from round to round, for a
build's compiled scripts and its tool's home. **A Gradle user home kept there is made to forget its failed
lookups between two rounds** (`readiness.forget_misses`: its `caches/modules-2/metadata-*`, where Gradle keeps what
it learned of each module in each repository, a lookup that found nothing included, which it then does not repeat
for a day; `rounds[].forgot` says which home and how much). The files it fetched and every other cache stay, so
a task keeps one home and does not empty it at each run: the setups of 2026-12-01 did, after JUnit #5852's home
remembered a miss and its resolution ended `no-progress`, and that fetched everything again each round for each of
a batch's parallel resolutions (VF-097 item 4). A fetch run's scratch folder is another one, thrown away with it.
The rest of the machine (`/usr`, `/etc`) is as it is.

#### Cached files and receipt storage

**A file fetched once is not asked for again.** What a resolution fetched and verified is kept in the store's
pool by the address it came from. Another resolution that needs it (another case with the same dependencies)
copies it from there, after checking its bytes against what was recorded, and its receipt counts it under
`fetch.reused`. A source the runner does not authorise is not served from the pool either.
It ends `ready` when the task ran through offline and left its outputs, and then the staged files are published
as a read-only **bundle** by one rename, with a **receipt**: the operation, every round with what it lacked and
what was fetched from where, the probe of the offline run, the outputs' digests, the bundle's digest. **An
archive is recorded at two levels** ([`archives.py`](archives.py)): each JAR or zip of the bundle, and each output
that is one, has its entries digest beside its bytes' digest (`entries`: how many entries, and the digest of the
list of their names and contents), since two builds of one revision need not give the same bytes, and a check
that knows the bytes alone reads the second as another build (VF-097 item 14). An output that is an inventory of
the archives a task built (`{"path": "artifacts-fix.json", "archives": true}`: a JSON document with the rows
`archives.py` reads) has each of them in the receipt at both levels too (`archives`), with every entry's own digest
where the inventory lists them (`members`), so a later build of the same revision is bound to this one without the
files themselves, and one that is not bound is told apart by the entries that differ, by name. **A long list is a
record of its own.** An archive of more than 2,000 entries (a shaded bundle, a jar with its dependencies) has its
list kept in the store's `entries/`, gzipped, under the entries digest the receipt already carries, and the receipt
names it (`membersRecord`: that digest, the count, the list's size) in place of the list. XTable #906's bundled jar
has 582,962 entries a side, and listing them made its receipt 196 MB, which no commit took (VF-103). A resolution
job also writes the lists its receipt names out beside the receipts (`verification/readiness/entries/`, which no
commit takes): they are among the job's outputs, so the private archive keeps them, and a collect applies them
there. A reader gets a row's entries the same way in either form (`archives.listed`), looking beside the
checkout's receipts and then in the store, and a list that is on neither is said to be missing, with where to take
it back from, never read as an empty one. What such a receipt proves is what it
proved: which archives, with which bytes and which entries by digest; the names behind a long list's digest are in
the record, which whoever has it holds to that digest.

```
python3 jobs/readiness.py entries RECEIPT             # every archive it records, each list read and held to its digest (exit 1: one is missing or wrong)
python3 jobs/readiness.py entries RECEIPT --from FILE # take a missing list back from any file that lists the archive, by its digest
python3 jobs/readiness.py slim                        # this checkout's receipts over 16 MiB, and the form they would be brought to (exit 1: one waits)
python3 jobs/readiness.py slim --apply                # do it: the lists and the original into the store, read back, then the file replaced
```

`slim` is for a receipt written before 2026-12-04, or by a runner still on such a line: one that lists every entry
and is too large to commit. Its lists go to the store's `entries/`; the original is kept whole in the store's
`originals/` under its digest, with the digest of the form it was brought to; only then is the file replaced. The
form is a function of the original's bytes alone, so it is the same file in the run's workspace and in the
watcher's checkout, and it names its original (`slimmedFrom`). `setup.py` holds a job's output to the digest the
job's result recorded, and takes a slim receipt when this machine's store vouches that it is the form of exactly
those bytes; edited since, or with no original known here, it is refused, and the refusal says where the original
is (the job's outputs in the private archive: `slim FILE --apply` on the fetched file keeps it here again). Do it
**before a line that holds the receipt lands**: landed over the large file, jj skips the update and its next
snapshot records the large file as a change to the tracked receipt, since its limit is for new files (`status`
names such a receipt until it is done; done afterwards, `slim --apply` brings the file to what the line holds, and
the change is gone). The receipt also says what the
resolution took on disk (`disk`: the most its work folder and its staging held at a sample, what they hold at the
end, and the bundle). Otherwise readiness is withheld, with the stage and a named outcome, and no bundle is published. The receipt still says why:

| Outcome | Stage | What it means |
|---|---|---|
| `absent` | fetch | every authorised source answered, and none has it |
| `repository-unavailable` | fetch | a source could not be asked. Not the same as absent |
| `digest-mismatch` | fetch | what came is not what the repository's checksum or the operation's digest says |
| `digest-mismatch` | base | a path under `reads` is not what the operation names by its digest: no round ran on it |
| `unauthorized-source` | fetch | the source is not one this runner may fetch from: outside the list under strict mode, not https, an address that leads out of a folder, or a redirect back into this machine. Nothing was asked of it |
| `undiagnosed` | consumer | the task failed offline and named nothing it lacks |
| `no-progress` | consumer | it asks again for what it was given: a second tool of the task reads another place than the files were laid in. The reason quotes its line |
| `round-limit` | rounds | the ceiling was reached while rounds still asked for something new: the operation's own `rounds`, or the backstop of 50. The reason says which |
| `no-offline-run` | rounds | no offline run of the task passed, whatever else happened: nothing is published (`rounds` is a count from 1 to 50, and one round runs at least) |
| `output-mismatch` | outputs | the task ran, and an output is missing or is not what was declared |
| `tests-not-shown`, `tests-not-as-declared` | level | the task ran through at the level `tests-run`, and nothing shows a test that executed, or tests failed that the operation did not say would |
| `tests-failed` | consumer | tests failed. The reason names up to three, each with the last exception of its trace |
| `needs-network` | consumer | a test that the landing changed, or every test there is, needs a network or a container engine. A person decides: see [tests that need a network](#tests-that-need-a-network) |
| `network-at-the-fix-alone` | consumer | a test lacked a network at the fix and not at the parent |
| `offline-unenforceable` | consumer | this runner cannot take the network away, so nothing was proved |
| `unverifiable` | fetch | a repository has the file with no checksum beside it (`.sha1`, `.sha256`, `.sha512`) and the operation pins no digest for it: nothing vouches for it, and it is never staged. The reason states its digest as it arrived, and `unvouched` lists every such file |
| `unnamed-repository` | fetch | the build asks an Ivy repository the operation does not name (`door.ivy`): nothing was asked of it |
| `door-unenforceable` | consumer | the task's door could not be shown to be the one thing that answers in its sandbox |

#### A ready or withheld receipt

**The handover.** A ready receipt wakes the job that asked. Before its steps, the runner reads the bundle in
full against the receipt (one that changed since is handed to nobody, and the job is `blocked` until it is
resolved again), lays it over the base as a view of that attempt's own, and gives the steps the variable the
operation names. Its steps run on prepared inputs alone, as above: the base and the bundle read-only, an empty
home, and each step's record says so (`network.alone`). The job's result records the bundle it ran on (`readiness`), and the resolution
job's result carries the receipt as its `conclusion`, `ready` or `withheld`, apart from the count of anything
the case itself was asked. A withheld readiness blocks its consumer with the outcome's name; once the cause is
put right, `python3 jobs/pipeline.py resolve KEY --again` resolves the same request again, and the receipt keeps
the earlier attempts.

What it does not do: the resolver itself, the process that owns the door and fetches for the rounds, restricts
fetching to the operation's repositories under the runner's `fetch_allow` by its own rule, not by a firewall
around the resolution job, whose step has the host's network. The task it runs is behind a boundary in every
run: no network in a round, the door alone in a fetch run. That boundary is made for a build that is not
trying to get round it. A task that set out to could still write its closed door's list of misses (each row is
then asked for as a path of the operation's repositories, verified, and no more), end the door beside it, or
leave files in a folder outside its home that the machine lets every user write (`/var/tmp` and `/dev/shm` are
its own; a folder a machine adds is not). On a host whose bubblewrap cannot lay one folder over another, the
fetch run writes its work tree in place and the receipt says so. A step's own command line can set any
variable for the command it starts, the runner's included; a job's file cannot (below). Without a door it discovers Maven coordinates from
the lines Gradle and Maven print for a module they could not find or do not have cached for offline mode
(`readiness.MISSING`, and `MISSING_FILE` for a file of a module), and nothing else: a task that fails offline
for another kind of missing input (a wrapper's distribution that the operation did not pin) ends `undiagnosed`,
which is a legitimate outcome and names the log to read, and a snapshot is fetched by its plain name, which a
repository of releases and a folder have and a snapshot repository does not: there it ends `absent`. Behind a
door the tool asks by path, so a plugin asked for by its id and a snapshot's dated files are asked for as the
tool asks. A dependency named by a range (`[2.2,3)`, `1.+`) is asked for the same way, as the repository's
index of the module's versions (`maven-metadata.xml`), which the door verifies and stages like any file. Where
no repository of the operation has that index, the build fails in both runs and the receipt says `undiagnosed`,
with the end of the log: the resolver reads what a build lacks as group, artifact and version, and a range has
no version to name (two S cases ended so against a folder with no index, on 2026-11-28). The door has adapters
for Maven and Gradle. A tool's own download of a distribution and a repository that needs credentials are not
served, and a build that needs one of them fails in both runs alike.

#### Verify a staged file

**What vouches for a staged file.** A door stages a file only when something vouches for its bytes, and the
bundle's manifest says what did (`verifiedBy`) beside the file's own digest:

- **the repository's checksum beside it:** its `.sha1`, and where a repository serves none, its `.sha256` or
  `.sha512` (a publisher's distributions carry a `.sha256` alone). The sidecar is staged with the file;
- **a pin of the operation** (`door.pins`: `{"path", "sha256"}`, or `{"url", ...}` for an Ivy repository's
  file): a file a repository serves with no checksum at all is taken by the digest the repository's build
  profile states for it (`pins`, each with its reason, where it was seen and the judgment that pinned it), and
  by no other bytes. A prepared file of the profile that the build also asks a repository for is pinned the same
  way, by the digest it already has. A withheld receipt names every such file of its resolution with its size
  and digest (`unvouched`), so one resolution is enough to pin them all. Such a pin says that the file is the
  one this machine first saw at that address; nothing else stands behind it, and the judgment says so;
- **nothing, for a detached signature** (`.asc`) that its repository serves with no checksum: it is the build's
  own check of another file, made against the keys the build trusts, so it is staged as it arrived once it has a
  signature's shape (small, and OpenPGP packets of which the first is a signature packet: armored or not, and
  inside a compressed-data packet where its signer wrapped it so), and anything else under that name is
  `unverifiable`.

Until 2026-12-03 only a `.sha1` vouched. Gradle's own build verifies signatures, so it asks for each `.asc`,
which Maven Central serves with no `.sha1`: a door staged none of them, and its setup ran Gradle with
`--dependency-verification=off` (guided-java-pr-calibration-10 J11); gRPC's settings name a repository that
serves no checksum, and its setup deleted that line of `settings.gradle` (J13). Neither is needed now, and a
setup does not turn a project's own verification off or edit its build to get past a door: a file a door
withholds is pinned, with the judgment, or reported.

#### Ivy repositories and content filters

**An Ivy repository** lays its files by a pattern of its own, so its paths mean nothing in another repository.
Gradle's init script points each Ivy repository of the build at a folder of the door that names it
(`.itl-ivy/SCHEME/HOST/...`, its pattern unchanged), and the door asks that one repository for such a path, when
the operation names it (`door.ivy`, from the profile's `ivy`). An Ivy repository the build asks and nobody
named withholds the resolution as `unnamed-repository`, with the address. Gradle's own build takes its
binary-compatibility baseline, a nightly distribution, from one (J14 had stopped there).

**What a repository holds.** A build asks each of its repositories for what its content filter names (Gradle's
`includeGroup`), and a door stands for all of them at one address, so by itself it asks every repository for every
path. An operation can say what a repository holds (`door.content`, from the profile's `content`: the repository,
its groups, each with the groups under it, or `group:artifact` for one module): the door, and a fetch by
coordinates, then ask it for those paths alone. The same entry lists the statuses that repository answers for a
file it lacks (`"absent": [403]`, as a bucket that may not be listed does), which are then read as *not here* with
the status kept in the reason; any other refusal is still `repository-unavailable`. Gradle #39630 needed both: of
its build's four repositories one answers 403 for anything it lacks, and the door's question to it about a plugin
marker no repository has ended the build.

#### Tests that need a network

A task's tests run where only its door answers. A run with a network is never evidence.

- **A test that asks a repository itself**, from its own JVM and past the build tool, is answered too. The door also
  stands for the repositories of `door.names` under their own names, over TLS, and the JDKs the operation reads trust
  the certificate made for that one run. The runner uses its own `keytool` on a copy of each trust store.
  The template names Maven Central and the case's `https` repositories. A JDK
  that the step unpacks from an archive doesn't trust it. A named address doesn't open anything: the door gives what
  the operation's repositories have, in a fetch run, and what was staged, in every other.
- **Any other test that needs a name, a route or a container engine is set aside** by the template's step
  ([`network_tests.py`](network_tests.py)): when its own report says so at the fix and at the parent, and the landing
  changed neither the test nor what its file holds beside its tests. A parent that ran no tests cannot confirm a failure.
  If a display name hides the method, changes elsewhere in the file can also require review. The runner checks
  the same reports it counts and ignores stale exclusions. Every failure with that name must give the same reason
  within the reports being counted. An excluded test counts neither as run nor as failed. The
  receipt (`offline.evidence.setAside`) and the setup record name each one with what it lacked.
- **A test the landing did change is the case's own evidence.** The resolution is withheld as `needs-network`, and the
  user decides whether the case goes on without it.

### Readiness sources

Prefer a local mirror. Verify pins and checksums. Only a person can allow an external source or
[approve a replacement](#replacement-repositories). Check `python3 jobs/pipeline.py sources` and
tell the user which source the job needs and why.

| If an external source is unlisted | What to expect |
|---|---|
| HTTPS under the [default warning policy](#unlisted-sources) | The queued resolver can fetch it. Report the warning and proposal. |
| The operation sets `fetch.unlisted: "refuse"`, the runner sets `fetch_unlisted = "refuse"`, or the source uses another protocol | [Resolution waits or is withheld](#refused-sources). Keep the refusal in force. |

Never use credentials in a URL, escaping or double-encoded paths, or an external redirect into the machine or its network.

#### Runner settings

On a bound proof volume the watching runner can [trim collected repository copies](storage.md#automatic-cleanup).
The operator's machine setting `repository_copies` defaults to `"off"`. Start with `"report"` to inspect holds
before allowing `"published"`. Use `"protected"` only with clear history and verified daily backup coverage.
Only the separate [local-bundle mode](storage.md#recover-an-unlanded-source-locally) can trim an unlanded source.
Its recovery copy shares the proof drive with the job. The runner schedules cleanup outside job execution and collection.

**For the runner's operator.** `fetch_allow` is empty until the machine's settings name sources
(`[runner] fetch_allow = ["https://repo.maven.apache.org/maven2/"]` in the machine's `pipeline.toml`): which
outside sources a machine fetches from is its owner's to say. With none, a job with a fetch step of its own is
`unschedulable` and says so, and a resolution job still runs: its fetcher authorises each address itself.
What the runner tells a resolution about fetching (`ITL_FETCH_ALLOW`, `ITL_FETCH_RULE`, `ITL_FETCH_REPLACE`,
`ITL_FETCH_QUEUE`) and where its store is (`ITL_READINESS_STORE`) are the runner's to set: a job whose file
names one of them among its variables is not valid, and none would reach its steps.
`fetch_slots` (ten) is how many fetch runs that may ask a repository outside the machine go on at once, on the
whole machine: the resolver takes one for as long as such a run lasts, whichever runner or checkout it works
for, and the receipt says which and how long it waited (`fetchRun.slot`). A fetch run whose every source is on
the machine takes none, and the scheduler does not count them: a resolution job spends most of its life offline.

**A mirror on the machine itself needs no permission** (the user, 2026-11-28): a folder (`file://`) or a
repository on the machine's loopback (`fetch_local`) is read by any operation that names it. The allow list is
about what the machine asks of others, and a local mirror is the lesser risk and the first thing to use. What a
resolution takes from one is verified like anything else (the checksum beside it, or the operation's digest),
takes no turn in the queue and is not counted as asked of outside. A redirect is never followed across the
machine's edge, in either direction: not from an outside source into the machine, and not from a local mirror
to a host outside, allowed or not, since a source outside is asked by its own address, where the request
takes its turn and is counted (name it among the operation's `repositories`). A local mirror may send on to
another address of the machine, and an outside source to another allowed one.

**External repository requests use bounded per-host concurrency** across the machine. The shared
[queue](../llm-dlc/operating-notes.md#fetches-of-a-builds-inputs-go-through-one-queue) bounds concurrent requests
per host with cross-process lock slots: up to `fetch_cdn_per_host` (6) concurrent requests with `fetch_cdn_gap`
(0.0s) for known CDNs (`fetch_cdn_hosts`: Maven Central, Gradle Plugin Portal, `repo.spring.io`, Google Maven,
Gradle distributions, GitHub, etc.), and `fetch_per_host` (1) at a time `fetch_gap` seconds apart (0.2s) for
other outside hosts, with per-host overrides (`fetch_host_limits`, `fetch_host_gaps`). A folder (`file://`) and
the hosts in `fetch_local` (the machine's loopback) take no turn. A repository that answers 429 or 503 dynamically
throttles that host across all processes on the machine (dropping to 1 on 429 or halving on 503 with at least a
0.5s gap during cooldown, ramping back up cleanly after cooldown), is asked once more after its `Retry-After`
(two minutes at most), and a second refusal ends the resolution as
`repository-unavailable`. A receipt says what left the machine (`fetch.outside`: files and bytes, not counting
what the pool gave). A resolution that asks outside for more than `fetch_warn_files` (1,000) or
`fetch_warn_bytes` (1 GiB) is not stopped: its receipt has a line under `warnings`, and its job's result
carries that line in `attention`, where whoever triages results reads it.

#### Unlisted sources

**Outside the list: judgment, a warning, and a person's answer** (the user, 2026-11-29). A source on the list
is a folder: everything under it may be fetched, and nothing beside it is vouched for. Under the runner's
`fetch_unlisted = "warn"`, the default, an operation may also name an https source outside the list. Its
resolution fetches from it, in its turn in the machine's queue, and the receipt says so: `fetch.unlisted` has
each source by the folder that would allow it (`https://github.com/ORG/`, `https://host/FIRST/`), with the first
address asked and how many requests, and `warnings` says it in words. `python3 jobs/pipeline.py sources` lists
every such folder no one has allowed since, with the resolutions that used it; `status` has a line while one
waits, and `sync.py check` warns for each. A person answers with `sources allow FOLDER`, or says why not. A pin
job's mirror cloned from an unlisted source is said the same way (its `pins.json` has `unlisted` and `warnings`).
A redirect from a listed source to another outside https host (repo.spring.io to its storage) is followed and
noted in `fetch.redirects`, not warned. In every mode a source that is not https must be listed, an address may
not carry a user part or a path that leads out of a folder, and an answer from outside is never followed back
into this machine, its loopback, or a private, link-local or reserved address written as a number.

#### Refused sources

**Strict mode, and how a person answers.** Under `fetch_unlisted = "refuse"`, or an operation's own
`fetch.unlisted: "refuse"` (an offline gate, a brief with its upstream off), and for any source that is not
https, a source outside the list is not fetched. When an operation names such a
repository, or a pinned input its view will not have, outside the sources the machine allows, no resolution is
admitted for it (`resolve` skips it and says which source, and the watcher's keeper relays that): the job that
asks stays `waiting`, with the source in its reason, and the view lists it under `sources.asked` with the
operation and the jobs it is for. `python3 jobs/pipeline.py sources` prints what the machine may fetch from and
what is asked for beside it (`--json`: `itl-fetch-sources/v1`). The answer is `python3 jobs/pipeline.py sources
allow URL [--reason WHY]`, which is refused from an agent's session, as approving the allow list is: it records
the grant, with its date and reason, in `fetch-sources.json` beside the machine's settings, where every checkout
and workspace reads it with `fetch_allow`. The request is then admitted at the watcher's next look. A source
that only shows during a resolution (a repository that redirects to another host) withholds it as
`unauthorized-source`; the receipt keeps the URL (`asked`), it is listed the same way, and after the grant
`resolve KEY --again` resolves it. An agent never allows a source and never edits either file: it submits the
job, and tells the user what is asked for.

#### Public history of source decisions

Only a person at a terminal may use `sources allow` or `sources replace`. Both show the proposed public
entries before saving. Check the URLs and `--reason` for names of people or machines and private paths.
Decline and reword if necessary. The preview masks file URLs, local addresses and known identifiers.
It cannot recognise every name in free text. The public record gives the role and the machine-local scope.
**Only the local settings and grants determine what the runner may fetch.** Copying the history to another
machine grants nothing there.

[The recorder](source_grants.py) saves each batch of permissions and its pending record together in
`fetch-sources.json`. A replacement and any permission it adds for the stand-in are one batch. The recorder
rereads the file under a short lock and asks again if the snapshot changed. It releases the lock before
asking the default checkout's commit writer to take just `verification/source-grants/ID.json`. The ID covers
the public data, including the sequence on this machine. The older runner's `sources/lists` observations
still describe the effective lists at resolution time.

The first person command also offers the entries already on this machine. These keep their original dates.
Their earlier reasons stay private. Declining this separate question leaves the entries for another review,
even if a new decision supersedes a stand-in. A person can review earlier entries without making a grant
with `python3 jobs/pipeline.py sources allow --record-only`.

If the commit fails, the local decision stands. A missing writer or an unreadable line leaves the record
pending too. `python3 jobs/pipeline.py sources` lists pending records (`pending` in `--json`) and changes
nothing. From a checkout with the writer, a person can repeat the command or use `--record-only` as above.
The recorder checks the exact file on the committed line before clearing each pending entry. A lost reply
therefore needs no second grant. A refused or damaged entry stays pending and the command reports its ID.
Later batches can still commit. The sequence records the order of decisions if their commits arrive out of
order. An unreadable machine file must be recovered before another decision can be saved.

#### Replacement repositories

**A repository that is gone has a stand-in, which a person approves.** A historical build names repositories
that have moved or closed. An operation names the repository as the build does, and the answer is `python3
jobs/pipeline.py sources replace DEAD STAND-IN [--reason WHY]`, a person's command like `allow` and kept in the
same file (`replaced`). A resolution, and the door of its fetch run, then ask the stand-in in the repository's
place and never after it, since asking the dead one first costs a failed request for every file; the receipt
says which stood in (`replaced`) and each file's `source` is the address that served it. One repository has one
stand-in, and a stand-in outside the machine is allowed as a source with it. An agent proposes one with its
evidence (a setup request's `replacements`) and never adds one. A stand-in that is a mirror on this machine
needs no entry: the operation names it under `repositories`, which are what a resolution asks, not the
repositories the build file names.

A view over a large base is cheap: a folder on the way to something laid over or left out is made, and every
other folder is one link (the S cache of 34 GB is laid in 0.2 s, as 4,700 links). `view.walk` names the folders
a tool walks, which are laid file by file, since a walk does not follow a linked folder; a `without` path that
ends in a slash leaves an empty folder of the view's own in its place.

The first real request is S48's
([`readiness-operation.json`](../verification/merged-pr-links/s01-s50/maven-war/readiness-operation.json)), replayed
by [`readiness_gate.py`](../verification/merged-pr-links/s01-s50/maven-war/readiness_gate.py) beside it.

## Setup as a tool

Use [`/run-setup`](../.claude/skills/run-setup/SKILL.md) for a new batch or a missing task.
The [setup command](../projects/java-proof-workflow/workloads/setup.py) writes manifests and records. Only jobs fetch, clone, build and run tests.
On the S batch, 41 of 49 first jobs failed for setup reasons under the old free-form process (VF-070, VF-072).

- For a new batch, [write one request](#prepare-a-request) and run `python3 jobs/setup.py prepare REQUEST --into PAGE`
  ([`setup_prepare.py`](../projects/java-proof-workflow/workloads/setup_prepare.py)). It takes the request through every step to its record, commits what it
  submits and lists what still needs a decision (`exceptions`). Where a template case is withheld for a JDK that its
  reason names, or for a SNAPSHOT parent that has gone, it asks for the case once more by itself, with a judgment call.
  It also lists what earlier setups proposed for the build profile and nobody took over (`openProfileProposals`). A
  person declines one in `jobs/profiles/declined.json` (`{"PATH OF THE PROPOSAL": "why"}`). Run it again after a timeout (exit 3) or a correction
  (exit 1). If the queue is unreadable (exit 4), restore access and retry. The command checks the queue before
  submitting another pin. It expands a case again when its pins, options or plan changed. Older requests only
  record the pins in their saved specification. Use `setup.py expand` after changing their options or plan.
  For a Maven JDK requirement, automatic repair respects both ends of a single range of feature numbers.
  A union of ranges or a requirement for a particular patch level needs review.
  Automatic commits select the request, its specifications, mappings, judgments, profile proposal and lock, plus
  the submission or record files. Keep unrelated edits out of those files. Other files in the setup folder stay untouched.
- The steps can be run one by one as well: [pin the inputs](#pin-inputs-and-check-signatures), then
  [prepare the tasks](#prepare-tasks). Submit each manifest you receive as shown below.
- For a [missing task mid-proof](#add-a-task-mid-proof), keep the pin unless its inputs changed.
  For a reassessment, leave the first assessment’s request and records as they are.
- Only a [verified receipt](#read-the-setup-record) establishes readiness. Keep withheld cases and their reasons.

Submit each emitted manifest with `python3 jobs/pipeline.py submit --manifest FILE`.
Commit the request, generated files, jobs and batch map with [verification pending](../CLAUDE.md#verification-jobs).
[Wait for the submitted phase](#wait-for-a-setup-batch). The watcher or queue manager runs the jobs.

### Reusing a pinned build

An optional `reuseReceipts` array in the request binds one earlier task per row. Each row has `case`, `task`,
`key`, `sha256` of the original receipt file, `repo` (the source URL), `role` (`parent`, `fix` or
`rebuild:SOURCE`), `commit`, `jdk` and `toolDigest` (`setup.tool_digest(operation)`). The source record must
identify the original job and bundle. Both pins and the task’s executable inputs have to match. A changed
template or scope needs its own resolution. The lock and record carry the original job. A manifest omits
these rows. If every row is reused, run `record` directly. The handoff checks the lock again.

A new pin writes `pin-snapshots/INPUTS/pins-JOB.json`. Historical recovery checks its original collector
digest first. Older outputs fall back to their Git history. Pin estimates use 512 MiB and one to two
minutes for ordinary cases, with larger estimates and limits for cold or large batches. An input rebuild
defaults to two GiB and five minutes. Override these with `pinResources` and `rebuildResources`.

### Template options and runtime selection

A plain pin can replace `revisions` with `"refs":{"release":{"tag":"v1"},"old":{"branch":"main","at":"2026-01-01T00:00:00Z"}}`.
The job records the resolved commits and checks tag and commit signatures. The template uses immutable
`fix` and `parent` commit IDs. An exact runtime can name its own `jdkId` alongside another patch of the same
feature. A missing JDK is installed by the pin job from the checksum-verified archive, with its release and
tree bound to the lock. Historical requests can still use `python3 jobs/setup.py hold-jdks REQUEST`.

Template options include `attachedClassifiers`, `classpathScopes` (runtime, compile, test), `effectivePom`,
`activeProfiles`, `keepMavenPlugins`, `pluginReports` (workspace-relative globs), `failsafe`, `testTasks`,
and `consumerCheck` (true or an object with `coordinates` and optional `exclusions`). Each Maven consumer
has its own installation repository and a generated POM. Gradle `inspectConfigurations` takes configuration
names and detached closures such as `{"name":"probe","dependencies":["g:a:1"]}`. Request `runtime: true`
to also keep the default scope. Use `classpath.py write --scope test --classifier tests` for the test closure.

### Reproduce a resolution

A resolution runs on the newest active asking commit carrying the operation. To reproduce a specific tree use
`resolve KEY --again --source REV`. A resolution resubmission preserves its source unless the submitter uses
`--refresh-source` or supplies another `--revision`. In an isolated step the runner makes its installed
`jj` and `rg` available in `/run/itl-tools`. Its own checkout stays outside the view. A step reading a Git
alternate must list the alternate’s objects directory under `reads` or use an independent mirror. A step that
needs jj metadata must declare the workspace and store it reads explicitly. The exported source alone has no
working-copy metadata. Avoid taking a snapshot in a read-only store by using `jj --ignore-working-copy`.

### Test evidence by step

Unscoped test promises cover all the task’s steps. Only the final step checks the reports written since job
start under its output folder. Use `byStep` for distinct named populations. A task allowing parent failures
still executes the parent. Its fix must supply the required passing tests.

| Setup capability | Evidence and boundary |
| --- | --- |
| Gradle Ivy repositories | The door routes a declared Ivy repository using its own artifact patterns and checks a staged file against its checksum or registered pin. An undeclared repository yields `unnamed-repository`. [Routing and vouching tests](test_door_vouching.py) |
| Maven Central | The S48 resolution made 523 requests and obtained 240 files. The offline consumer passed on that bundle. [S48 resolution and consumer](../llm-dlc/loops/in-the-loop-door-online-follow-up-results.md) |
| Repositories requiring a different host, credentials or an unavailable snapshot | Each case needs its own verified resolution and consumer receipt. S16 stopped at the redirect to an unapproved storage host. [Recorded stop](../llm-dlc/loops/in-the-loop-door-online-follow-up-results.md) |

A multi-step test task can name its evidence-producing steps in `tests.byStep`. Each entry names its report globs under the task output directory, its nonempty `population` of fully qualified test names, and any `changed` members. Preparation can run zero tests. Use `expectExit` and `failing` to retain an expected parent assertion and the fixed side's pass. A task that combines reports can declare `tests.aggregate: true` and the same named population. The review keeps skipped test names and reasons.

When a re-pin reads the mirror locally, the lock keeps the earlier pin job and source proposal. The setup record shows any later human grant and its date separately.

### Wait for a setup batch

After committing, use `python3 jobs/setup.py wait REQUEST --phase pin` for the pin or
`python3 jobs/setup.py wait REQUEST --phase tasks` for task jobs. Exit 1 reports a blocked pin.
On timeout (3), name the batch for the watcher. An unreadable queue (4) leaves the outcome
unknown. A held batch (5) needs the action the rows describe.

The wait follows resubmissions and defaults to 180 seconds. Adjust it with `--timeout`. The pin check reads the output and its receipt where they were staged or committed. Run `lock` after a successful pin or `record` after the tasks settle. The report lists each row and its reason. A timeout passes the batch to the watcher, whose `single_run.py jobs` can finish when these rows are done or blocked.
The watcher resumes the stopped setup by name from the integration checkout. The agent keeps its private
commits and can read a conflicting output through its job receipt and recorded diff before landing.

### Wrapper versions and Gradle modules

For Gradle builds with the default source layout, expansion includes modules with changed production
Java files under versioned folders such as `spring-core/src/main/java24/`. When `runtime` lists modules,
expansion also selects their JARs even if their sources are unchanged. For example, a caller can request
`"runtime": ["spring-web", "spring-test"]` to load servlet mocks from the same pin. The step keeps
the changed modules as well. An explicit `jarModules` list takes precedence. Keeping the archive
does not establish which version of a class the JVM loaded.

A resolution job uses the requesting consumer's immutable source revision when that revision contains
the operation with its verified key. This also brings the consumer's build script into the resolver's
checkout when the watcher admits work from another line. A setup output may be a path or an object
with a path and its expected contents.

For module version indexes the open door tries the declared upstream repositories before filesystem
mirrors, whose indexes may list only versions used on this machine. Fixed coordinates and snapshot
build metadata keep the declared order. For Gradle before 8 the generated init script installs its
identical contents in the isolated Gradle user home's `init.d` so that `buildSrc` also sees the door.

Setup expansion reads each revision’s Maven wrapper, including its distribution checksum when provided. Each side runs its pinned distribution. A case without a wrapper uses the highest numeric Maven version installed. The root Gradle Java or Kotlin toolchain and the root Maven compiler release and active Java enforcer rules inform JDK selection. Build-withhold reasons quote the failing step’s tool diagnostic. Signature coverage distinguishes verified inputs, unsigned inputs, and signed inputs whose key was unavailable.

### Prepare a request

Check the request with `python3 jobs/setup.py check REQUEST`. For cases using a template, run
`python3 jobs/setup.py expand REQUEST` to write the tools, tasks and specs. Review refusals before pinning.

**The request** (`itl-setup-request/v1`) is one committed file, in `verification/setups/BATCH/` unless its
`folder` names the batch's own (a folder under `verification/`, and none of the pipeline's). The table says what
a request is for; every key it may carry is listed at the top of [`setup.py`](../projects/java-proof-workflow/workloads/setup.py), and `setup.py check`
says everything that is wrong with one before anything is written:

| It says | With | |
|---|---|---|
| the repositories | `sources`: each a `name`, the bare `mirror` of it this machine keeps (`~/.cache/in-the-loop/git-mirrors/NAME.git`), the `url` it is cloned from (`https://`, `ssh://`, `file://` or a whole path), and the `tags` to pin | The mirror is taken as it is. A source with no mirror here, or a mirror that lacks a revision, is the online path: `git clone --mirror` once, or a fetch of the commit, from `url`, which is an outside source like any other and must be one the machine allows. Git asks that address alone: a host that answers with a redirect is not followed |
| the cases | `cases`: each a `case`, its `source`, its `revisions` (every side a full commit id) or the `pullRequest` that names them, and its `tasks` | A pull request names its revisions only on its host: without `revisions`, the pin takes `refs/pull/N/head` where the mirror has it, and is blocked where it has not. A link to another repository than the case's source is refused: its number is something else in this mirror |
| what to make ready | a task's `name`, `steps` (as they will be run), `outputs`, and the readiness `level` it needs | The levels are the resolver's. `builds` and `tests-run` matter here; at `tests-run` the task says how its tests are counted (`tests`), and a run that shows none is withheld as `tests-not-shown` |
| the toolchain | `tools`: a `jdk` or another `tree` by its `path`; a `gradle-distribution`, a `maven-distribution` or a `file` by its `url` (or as the distribution `wrapperOf` a revision), with its digest (`sha256`, `sha512`) or the publisher's checksum the machine kept (`checksumFile`), the archive where the machine holds it (`path`), and how a task gets it: `as`, a place in its view, or `tree`, the folder it was unpacked to. A case names the ones it uses (`jdk`, `tool`, `tools`) | Each is pinned by the pin job, and reaches an operation by the lock's digest. A file a task would be given in no form (neither `as` nor `tree`) is refused when its operation is written |
| where to resolve from | `resolveFrom`: the repositories a resolution asks, in order, mirrors on this machine first | The one thing that decides whether anything is asked outside the machine. There is no mode and no setting: a mirror here needs no permission, and an outside source must be one the machine allows |
| what every operation shares | `operation`: the `base`, the `view`, the `door`, `resources`, anything else of an operation; a case and a task may each say more | See [Setup a running case asks for](#setup-a-running-case-asks-for) |
| whose keys | `keys`: the folder of public keys a batch's setup retained (OpenPGP keys, and an `allowed_signers` file for SSH signatures) | No key is looked up anywhere else, and adding one is the user's |
| a release to fall back to | a case's `released`: the candidate releases, each with its `sources` artifact and its `jar`; the side whose files are matched (`revision`, the fix unless said) and the side its diff is taken against (`against`, the parent); and, only where the diff is not what should be matched, the `files` themselves | For a pin whose build cannot be configured: the agent's decision |
| a repository that is gone | `replacements`: each a `dead` URL, a `standIn` and the `evidence` | A proposal, repeated in the record: only a person adds one (`pipeline.py sources replace`) |

### Pin inputs and check signatures

Run `python3 jobs/setup.py pin REQUEST` and [submit the manifest](#setup-as-a-tool).
After the pin settles, run `python3 jobs/setup.py lock REQUEST`. Report a failed signature and keep
the pin blocked. Never edit the lock or job outputs to clear a failure.

**The pin job** checks every input and writes what it found (`FOLDER/pins.json`); `setup.py lock` composes the
**input lock** from that, wherever the job's result is recorded (a run's jobs are collected on the watcher's
line). The job's step (`setup.py pin REQUEST --run`, and `released --run`) is a job's alone: asked for where the
runner names no job, it does nothing, so a session cannot do the pin's work inline by it. What the machine may
fetch from is read from the runner's settings, never from a variable of the step's environment.

When adding a pin value, pass the first emitted entry to `lock_problems` and check that an invalid sibling
is rejected too. Retrying can turn `unshallowed` into `held` and hide a broken reader.
`python3 factory test escapes VF-150` shows the [saved example](../replays/setups/made-up-vf-150.json) and exact tests.

**Pinning again.** The step names the digest of what the request asks to have pinned (its sources, keys and
tools, and each case's revisions and released candidates). A request that changes in one of them is other work:
`setup.py pin` then writes another job, which supersedes the first, and until that job has run, `lock`, `tasks`
and `record` say that the request's inputs have changed and that it is to be pinned again. A request that only
gained a task is the same pin. A job whose request was edited after the job was written pins nothing and says so.

**The lock** (`itl-input-lock/v1`, [`schema/input-lock.schema.json`](schema/input-lock.schema.json)) generalises
the `release-inputs.json` files of the batches O to R. It is what those jobs' outputs give, and nothing else:
each output is held to the digest its job's own result recorded for it, wherever it is read, and `tasks` and
`record` refuse a lock on file that is not the one the outputs compose now. So it is composed again, never
edited. Its entries:
- **a revision,** by its commit id, checked to be in the mirror, with its tree and the state of its signature.
  A signature is checked with `gpgv` (OpenPGP) or `ssh-keygen -Y verify` (SSH) against the batch's keys alone,
  with no agent and no key server. `verified` says by whom. `failed` **blocks the pin**: the signature is not
  this content's, or it is there and the verifier could give no verdict on it (cut short, not a signature, an
  algorithm it lacks). `missing` is recorded and does not block. `not-checked` (its key is not among the batch's
  keys) is recorded with the key's id and does not block. Tags a source lists are checked the same way, and so is
  the `.asc` beside a released JAR. A revision also says what its own Gradle wrapper would download and which
  tool of the lock pins that file (`wrapper`); where none does, the record says that a task which lets the
  wrapper run takes whatever it is given. A mirror that names a revision and lacks objects of its tree (a
  partial or a shallow clone) **blocks the pin** with how many it lacks (`missingObjects`): no offline step could
  check that pin out, and it is said here, before a task is asked for;
- **a tool distribution,** by its digest, with who says it (`pinnedBy`): the build's own wrapper properties
  (`distributionSha256Sum`), the request, the publisher's checksum the machine kept (`checksumFile`) or asked for
  (`URL.sha256`, under the fetcher's rule), or, where nothing else speaks, the file the machine holds, which the
  record then says. Digests that disagree block the pin, and so does a distribution nothing pins. **A wrapper
  whose distribution the build does not pin is pinned here** (`wrapperOf`), and with `as` it reaches the task as
  a pinned input, so it no longer ends `undiagnosed` (review finding B7). A distribution a task reads unpacked
  (`tree`) is that distribution only when the pinned archive unpacks to it: where the machine holds the archive
  (`path`) the pin job unpacks it and compares the two trees, and a tree that differs blocks the pin; where it
  holds none, the entry says the tree was not compared, and so does the record;
- **a JDK or another folder,** by the digest of its tree;
- **a JDK this machine does not hold** (`jdk-distribution`), named by its release (`{"vendor": "temurin",
  "version": "17.0.10+7"}`, or `{"feature": 27}` for the latest release of a version) and pinned like any
  distribution: by the checksum its publisher states beside the file (`FILE.sha256.txt`). The latest release of a
  version is the one the publisher's own repository of that version names: a request for its latest release is
  sent on to the release's page, and the tag in that address is the release (`.../releases/tag/jdk-26.0.1%2B8`), so
  nothing is asked of a source the machine does not already allow. An early-access build, or another version's
  release, is a problem of the pin and never taken. A pin that cannot learn a tool's address writes an entry that
  says why (`unresolved`), and the lock is blocked with that reason. The pin job installs new template JDKs by digest.
  For historical requests a resolution fetches the archive into the task view. `hold-jdks` unpacks a
  fetched one under `~/.cache/in-the-loop/jdks/`, where the next `expand` finds it as one of the machine's JDKs,
  so that a later stage reads it as it reads any JDK: a folder pinned by its tree, with its `release`;
- **a released input,** with its coordinates, its digests and the evidence that matched it.

A lock is `pinned` or `blocked`, with what blocks it under `problems`, and no operation is written from a
blocked one. An operation is held to the entries it names: a request that pins the same path itself by another
digest (`operation.pinned`) is refused. What ties a task to its revisions is their commit ids, which the lock
checked to be in the mirror: the mirror itself is declared and not held to a digest, since it gains refs, and a
task that checks out anything but the ids the operation names is outside what the lock says.

### Prepare tasks

With a pinned lock, run `python3 jobs/setup.py tasks REQUEST`. [Submit](#setup-as-a-tool) the manifest
it returns. If all tasks are reused, go straight to [the record](#read-the-setup-record).
If tasks are waiting for rebuilt inputs, repeat `tasks` when those inputs are ready.

**The tasks.** `setup.py tasks` writes one readiness operation a task, from the request and the lock: the
operation `reads` each JDK and tool tree against the lock's digest, carries each distribution under `pinned` with
the lock's digest, and names the lock's entries it uses (`lock`), which its receipt repeats. Another digest in
the lock is another operation. The manifest has one job a task, which needs that readiness and then runs the
task's own steps with no network on what was prepared; at `tests-run` its steps promise their tests. Whoever
keeps the queue admits one resolution job for each operation, as for any request.

A case of the template is built three times, all in its resolution's offline run: the fix, the parent, and the parent
with the fix's test files. The receipt has the verdict of the third. The case's job builds nothing. It reads back the
archives that the resolution kept, against their inventory, and hands on what each step wrote (`case_task.py verify`).
This includes requested Maven reports such as the effective POM and active profiles. A missing report stops verification.
Requests expanded before 2026-12-24 have a job that builds all three again.

The fetch run before it makes the builds of both pins once more, behind the open door, so a setup makes five builds. If
offline rounds keep finding something missing, the steps that lack it run behind the open door again. Each fetch and
retry uses the full operation's key so the case specification is checked against the same record throughout. A shorter
fetch run that asked for the builds' inputs and built nothing was removed after [a trial on five
cases](../verification/setups/setup-three-builds-trial/trial-results.md). Expanding a template ignores the old
`"fetch": "resolve"` option. The five recorded trial operations keep their original steps, keys and receipts.
To run a fresh setup from an already expanded trial request, use `setup.py expand` on a new batch before
submitting it. To reproduce the historical steps, use [the original source revision](#reproduce-a-resolution).

### Expand a pull request into a task

**The task template.** A case of a merged pull request (its `fix` and its `parent`) does not write its task: it
says `"template": "landed-tests"`, and `setup.py expand` writes the task, the case's tools and its spec
(`FOLDER/cases/CASE.json`) from what is known. Until 2026-12-03 every setup of such cases wrote a `case_task.sh`
and a `make_request.py` of its own and found the same things out from withheld logs (VF-097 items 5 and 9 to
13). [`template.py`](../projects/java-proof-workflow/workloads/template.py) reads three things and fetches nothing:
- **the mirror, at the pins:** the build tool, the Gradle distribution each pin's wrapper names, and the JDKs the
  build's toolchain names (a Maven `jdkToolchain`, Gradle's daemon JVM criteria, and the toolchain of the
  build's own logic: the build script of `buildSrc` or of a build the settings include);
- **the repository's build profile,** [`profiles/OWNER/REPO.json`](profiles/README.md): the settings earlier
  setups found (Lucene's `.gradle/tmp` in the tree, Log4j 2's `-Dxml.skip=true` and the `java9` modules `-am`
  leaves out), each with its reason, the revisions it was seen at and the judgment that introduced it. The next
  setup of the project starts from it and can propose changes;
- **the Java a Gradle runs on,** from Gradle's own table (`GRADLE_RUNS_ON`). Where the profile's or the default JDK is
  too new or too old for the wrapper's Gradle, the build runs on the one the project names, or on the newest long-term
  release that fits (`jdkFrom` in what the task describes says so). A JDK the case names itself is taken as it is;
- **this machine's JDKs,** each by what its `release` file states. A JDK the build or a claim names is the
  machine's when the machine holds that release, and is otherwise asked for as a `jdk-distribution`. No JDK is
  offered to a build as another version, unless the case names the alias with a judgment call on record that says
  a domain agent may not rely on the build's toolchain (`aliases`); the task and the record then carry it.

The task's step is [`case_task.py`](../projects/java-proof-workflow/workloads/case_task.py) (`python3 jobs/case_task.py SPEC STEP OUT`), and what it
decides it writes into `tests-STEP.json` under `decisions`, which the setup record repeats under what was made
ready and what may be relied on:
- **the checkout.** A pin is fetched by its id from the bare mirror into a repository of the step's own, at depth
  1 (`git fetch --depth 1 MIRROR ID` with `uploadpack.allowAnySHA1InWant`), and checked out. It is the one
  checkout that works in the sandbox: `git clone --shared` from the mirror fails there, since the clone's
  `alternates` points at a path the sandbox shows read-only under another owner, and 45 of 47 tasks of one setup
  were withheld for it. A task you write yourself checks out the same way;
- **the landed test classes** are the changed test files that exist at the fix (a class the landing deleted or
  renamed away is not one), and an abstract one is run through its concrete subclasses;
- **the parent side** is build-only by itself where the parent holds none of the landed classes, or where its
  copies run no test (`parentSide`: `absent` or `ran-nothing`). Only the fix promises tests. A landing that
  changed no test class, in a case that names none (`tests`), promises none at all: `expand` then writes the task
  at the level `builds`, and says so in what the task describes;
- **Byte Buddy's agent** is loaded at the start of every test JVM whose class path holds a `byte-buddy-agent`
  jar (`agentPreload`: how many JVMs, which jar, its digest). Mockito's inline mock maker cannot attach to its own
  JVM in the sandbox, so its tests fail there unless the agent is there from the start. The build's own `argLine`
  is not touched: for Maven a small agent of the step's own, given to every JVM through `JDK_JAVA_OPTIONS`, hands
  the resolved agent the instrumentation; for Gradle an init script adds `-javaagent:` to each test task;
- **the profile's settings,** each applied where the checked-out tree meets its condition (`profile`: which
  applied, and why one did not);
- **the JDKs,** each checked to be the release the spec names before anything is built on it;
- **a Gradle home of the step's own, kept** in the operation's scratch folder between a resolution's rounds. The
  job that then runs on the bundle has no scratch folder: its home, its unpacked distribution and its compiled
  agent are the step's own work and go when the step ends, so the folder of its outputs holds outputs alone;
- **the landed test files laid on the parent** (`transplant`), byte for byte as the repository holds them;
- **each kept archive** with its bytes' digest, its entries digest and every entry ([`archives.py`](archives.py)).
  The receipt records them at both levels, so that a later build of the same pin can be bound to this one. Each step also runs the comparison's control on an archive it
  kept (`bindingControl`): packed again in another order with other times it must be bound by its entries, and
  with one changed class altered it must not be bound, by that class alone. A step whose control does not hold
  fails;
- **a Gradle build with `--continue`,** so that a task that fails does not stop the others and a round of a
  resolution asks its door for everything the build can reach, not for the first thing it lacks;
- **a prepared file,** for a task of the build that fetches a file by itself, outside dependency resolution, where
  no door can answer it (`prepared`). Caffeine's `downloadCaffeine` opens Maven Central with
  `URI.toURL().openStream()` from the build's own JVM; behind a door it failed with an unknown host, in the fetch
  run and offline alike, and the setup that met it left the task out by hand (VF-097 item 15). A profile now
  states the file: the address the task opens, where the file is fetched from when that is another address of
  it, and where the pinned tree states the version in the address. `expand` makes it a tool of the request, a
  file the pin job pins by its publisher's checksum (a sha256 beside it, or a sha1 beside it that the bytes the
  pin job fetches must meet) and a resolution fetches into the view. The step then lays it at the paths the
  profile states (`at`), or answers for it on loopback (`serve`): it serves the view's file from a port of its own
  and gives every JVM the `java` launcher starts an agent, through `JDK_JAVA_OPTIONS`, whose https handler opens
  the loopback address where the task opens the one it was written with, and hands every other address to the
  JDK's own handler. The task runs as the build has it, on bytes held to their digest, and `decisions.prepared`
  says how often the build asked. Leaving the task out stays possible as the recorded alternative: a setting of
  the profile with `"when": {"withoutPrepared": [ID]}` applies only to a case that says `"withoutPrepared": [ID]`
  in its template options, and the record then says what was not done;
- **the runtime closure,** for a case whose brief names a runtime observation (`"runtime": true` in the case's
  template options, or the modules). The step asks the build for each kept module's resolved runtime class path
  (Maven's `dependency:build-classpath` with `includeScope=runtime`; for Gradle a task of the step's own over
  `runtimeClasspath`, which the sibling modules' jars are built for), keeps the sibling modules' jars at the same
  pin beside the module's own, and records the scope in `artifacts-STEP.json` (`runtime`): the module's own jar,
  each sibling by its project, each repository dependency by its coordinates with the digest of the bytes the build read.
  A local file dependency such as a Gradle repack may disappear with the build tree. The step keeps its bytes
  under `SIDE/runtime/SHA256`. Both `classpath.py lay` and the project worker verify that digest before use.
  For a timestamped snapshot they read the bundle path recorded for the digest and keep the build's
  classpath name and order when launching the caller.
  The receipt repeats it (`offline.outputs[].runtime`). A case that asks for a closure the build did not give is
  not ready. A module counts as changed, for the jars kept and the scopes recorded, when the landing changed a
  production class of it **or a resource its jar packs** (`src/main/resources/`): Tika #3543 changed tika-core by
  its MIME registry alone, and the first replay of it kept neither that jar nor its scope;
- **the step's own code is part of the operation** (`describes.templateSha256`, the digest of executable syntax reachable in
  the selected mode and of the archive and release helpers). A step that has learned to keep more is another operation and is resolved again; a
  request that is not expanded again keeps its operations and their receipts;
- **a Gradle project's name,** where the build does not name its projects as their folders (`gradleProject` in a
  profile's setting: Micronaut Core's standardized names make the project of the folder `X` `:micronaut-X`), and
  **test classes that are not Java files** named as Surefire takes them (a profile's `layout`, with `names`: a
  Spock specification under `src/test/groovy`);
- **the spec the operation describes.** For the case and rebuild templates, `setup.py check` and `setup.py tasks`
  verify each declared spec before writing any operation. The digest covers the parsed JSON object encoded by
  `json.dumps(spec, sort_keys=True).encode()`. Use a regular file inside the checkout. If a generated spec has
  drifted, check the request and regenerate it with `setup.py expand`.
  A resolution and a job on a bundle name their operation to their steps
  (`ITL_READINESS_KEY`), and the step holds the spec it reads to the digest that operation states. A resolution
  that would run another spec under the operation's name stops; a job on a bundle that exists goes on and its
  record says so (`specNotTheOperations`). (Micronaut Core #14581's first resolution ran a spec of folder names
  under the key of one of project names.)

### Build the caller class path from a receipt

**A caller's class path comes from the receipt.** A run that observes a caller on a JVM does not list its jars
by hand. Six observations of Tika #3543 threw `NoClassDefFoundError` over such a list, which left out a
dependency of the MIME registry reader that the sealed bundle held; Caffeine #2010's kept the changed JCache jar
without its sibling core jar, and setup was asked again mid-run (2026-12-02, 2026-12-03). For a task that kept
its runtime closure:

```sh
python3 jobs/classpath.py write RECEIPT --module MODULE [--side fix] [--out FILE]      # the class path document
python3 jobs/classpath.py lay FILE --jars DIR --m2 "$ITL_READINESS_M2" --to DIR        # in a job: each entry laid, held to the receipt
```

In a job, `lay` runs in the step that built the jars: each step of a job on a bundle has a `/tmp` of its own, so
jars a build step kept there (`CASE_JARS_TO=/tmp/jars`) are gone for a later step
([`observe.sh`](../verification/setups/run-lessons-replays-callers/observe.sh) is a step that builds, lays and runs
a review's caller).

`write` gives, for each side, the module's own jar, its siblings and its dependencies in the build's order, each
with its digest and, for a dependency, its place in the bundle. **A runtime scope leaves out what the build
expects its host to bring**: a sibling a module depends on as `provided` (Maven) or `compileOnly` (Gradle) is no
entry of it. Tika's parser modules take tika-core that way, so a class path of a parser module's scope alone has
no Tika class to call. The caller, which is that host, names the sibling as a module of its own: `--module` is
repeatable (`"modules": [...]` in a deployment), each module's own jar and scope follow the ones before from the
same receipt, and an entry is there once. A `provided` dependency that is no module the task kept is declared
with `--extra`. What is not the receipt's scope is an exception,
declared with its reason and recorded with the document, never slipped in: `--without WHAT --why TEXT`,
`--replace WHAT=BUNDLE-PATH --why TEXT` (a released jar in a sibling's place is another runtime configuration,
and says so), `--extra BUNDLE-PATH --why TEXT`. An exception is a file of the receipt's bundle; a jar from
elsewhere cannot be named. `lay` copies each entry under its name and holds it to the document: a dependency by
its bytes, a jar the job built again by its bytes or by its entries. The Proof Workflow's worker reads the same
thing: a deployment of a caller's `runtime.json` may say `"classpath": {"receipt": {"module": MODULE}}` (with
`without`, `replace` or `extra`, each a list with its reason, and `"scope": NAME` for another scope the task kept,
such as `testRuntimeClasspath`, where the runtime scope lacks what the caller needs) in place of the two lists of
jars, and a route
that names a `module` needs no `runtime.json` for its class path at all
([`project_worker.py`](../llm-dlc/tools/project_worker.py), `scoped`). A receipt whose task kept no closure says
what to ask for.

### Propose a profile change

**A setup proposes profile changes.** Keep a list of complete proposed profiles in
`profile-proposal.json` beside the request.
`setup.py check` validates them. A subsequent product change reviews and promotes them in `jobs/profiles/`. A
case may carry a setting of its own (`set` with `why`), and that is where a setup first tries one. Once it has
made the task ready it is a fact about the repository: `setup.py record` flags every case-level setting that no
profile holds, and a resolution that was given more memory than its task states, in the record (`unprofiled`, and
on the page under *Not yet in a build profile*) and on its own output, until the profile holds it. A profile
carries what a task needs to run as well as how to build it: `resources` with a `memoryLimit` of its own says why
and where it was seen, like a setting (Micronaut Core's test run needed a 16 GiB cap after it was killed at the
9 GiB the default estimate gives).

### Recover a missing snapshot

For an unreleased project input, try the pinned source rebuild described below first.
For a missing SNAPSHOT parent, read the withheld receipt and write the record before running
`python3 jobs/setup.py fallback REQUEST`. Review the conditions each step adds to the claim.

**A SNAPSHOT parent that has gone.** A template case whose task was withheld at `fetch` as `absent` for a
`-SNAPSHOT` (Jackson 3.1's build parent, which its snapshot repository had expired) has a ladder, and `setup.py
fallback` takes one step of it a call, each recorded as a judgment call with the condition the claims then
carry. First the task `exact-sources`: the changed module compiled by javac from its exact pinned sources, its
resources and its version template (a profile's `sourceTemplate`), against the dependencies its own POM states a
version for; its `artifacts-SIDE.json` says what that is not (`exactSources.conditions`: no plugin of the build
ran, and which dependencies only the gone parent could have stated). Only where that task is withheld as well
does the next call add released inputs, the releases beside the pin's own version, under the user's standing
decision of 2026-11-26. And a SNAPSHOT a resolution did fetch is kept by the runner (above, at *A file a
repository may change*), so the next resolution on this machine still has it when its repository no longer does.

**An input the pin takes from its project's own unreleased builds** has a route before that ladder, since an
active project's main line routinely names one (a parent POM or a sibling repository's jar at a `-SNAPSHOT`
version, a nightly distribution) and no repository serves it for long:

- **rebuilt from its own repository.** The case lists what to rebuild, in order (`"rebuild": [{"source",
  "branch", "version", "provides", "why"}]`, each a Maven project that is a source of the request). The pin job
  brings the branch up to date in the mirror and chooses the revision by one rule, the same for every case: the
  last commit on that branch at or before the commit time of the case's fix whose root POM states that version.
  The lock records the choice as a revision of the case (`as`: `rebuild:SOURCE`, with `chosen`: the rule, the
  branch and where it stood, the time, and how many commits that state another version were passed over), with
  its tree and its signature like any pin. `expand` writes the task `rebuilt-inputs`
  ([`rebuild.py`](../projects/java-proof-workflow/workloads/rebuild.py)): each input built with `mvn install` or Gradle `publishToMavenLocal` behind its door, and what the builds
  installed, and nothing they downloaded, left as one tree in Maven's layout with an inventory of it
  (`rebuilt.json`). A resolution that ends ready keeps the tree by its digest in the runner's store
  (`produced/DIGEST`, an output declared `{"path", "tree": true}`), and its receipt says where. `setup.py tasks`
  then writes the case's other tasks, which wait until that receipt is there (`waiting` in its output, and
  withheld with that reason in the record): each reads the tree as one of its `reads`, by its digest, and its
  door serves it ahead of every repository and alone for the folders it has (`door.held` with `read` and `owns`;
  a rebuilt snapshot has no index of builds, and a repository that still served some build of that version would
  hand the tool another input). Both sides of the case are built against the one tree, chosen at the fix, so
  what differs between them is the change;
- **pinned from its publisher's snapshot repository,** where one still serves it under a name that does not
  change (a timestamped snapshot, a nightly): the door fetches it like any file, by the publisher's checksum
  beside it or by a pin of the profile, and the bundle records its digest. Gradle's nightly baseline is taken so,
  from the Ivy repository its build names.

Either way the input is a **reconstruction** or a pinned unreleased build, not a release, and it is said where
the evidence is used: the operation's `describes.rebuilt`, the setup record's row (`conditions`, and under what
may not be relied on), the handoff, and the review itself (below). A single case still shares one reconstructed tree between its two pins.

**What a review says of its setup.** A setup that turned a project's own verification off, changed files of the
pin before the build, or built against a reconstruction says so in the review that uses it, not in its record
alone. The step records the facts where they happen (`decisions.verificationOff`: the flags of the applied
settings that turn Gradle's dependency verification or Maven's checksum policy off; `decisions.preparation`: the
files of the pin a profile's `prepare` modified, told from files it only created, by `git status` before and
after); the record carries them on the task's row as `conditions`, each with its kind (`verification-off`,
`build-edited`, `reconstructed-input`), its side and the setting or receipt behind it; the Proof Workflow's
handoff repeats them, and the review lists them under *Setup conditions* with the receipt.

### Qualify a released input

**Released inputs** are for a pin whose build cannot be configured from any source the machine may use. A
released-input job compares the git blob id of each changed main source file at the case's revision with the same
file in each candidate release's sources artifact, at its own path in the artifact and never by its bare name. A
release that holds them all, no longer holds a file the revision deleted, and has a JAR on this machine to pin by
its digest is a released input: the JAR is the input, so a release whose sources match and whose JAR is not here
is none (`no-jar`). It is recorded as that, and never as a build of the revision: the record says it supports
claims about the released classes whose sources are the revision's changed files, and nothing about the
revision's build, its other modules or its tests. The evidence says how the files were chosen (`chosen`): by the
revision's own diff, or by the request's own list, and then how many main source files the revision changed and
which of them the list leaves out, which the record repeats under what may not be relied on. A candidate may be a
release's several modules (`sources` as a list), and each file is then matched in whichever holds it. A file a
candidate names by its address in a repository is fetched under the fetcher's rule (one queue, the allowed
sources) and held to the `.sha1` beside it, as a door holds what it stages: one with none is `unverifiable` and
never read, and one that is not what it says is `digest-mismatch`, which blocks the lock. A file on this machine
is held to the `.sha1` beside it where there is one; each file's `verifiedBy` says which. A JAR's
signature (`.asc` beside it) is checked as a revision's is: one that fails blocks the lock
(`signature-failed`), and such a release is not used on anyone's judgment. Where no release holds the files, the
job fails, the case is withheld, and the record says
how near each candidate came (S16 of the Spring Boot batch: 3 of 11 files in the release after its landing).
Using the nearest release all the same, with the pin's own changed files compiled against it, is the agent's
judgment call, recorded as that: it is then evidence about those files beside that release's other classes, and
not a released input.

### Read the setup record

Record a decision using `python3 jobs/setup.py judge REQUEST --by WHO --what TEXT --why TEXT`.
Use `--supersedes N` to correct an earlier decision. Run `python3 jobs/setup.py record REQUEST [--into PAGE]`
after the tasks settle. Recheck the [plan’s task names](#match-a-plans-task-names) and
[runtime pins](#check-runtime-pins) if the command reports an incomplete setup.

**The setup record** (`itl-setup-record/v1`, and the section `## Setup record` of a page) replaces the free-form
notes. It has five sections, always, so that the proof work starts from the same place: what was asked; what is
ready, at which level, by which receipt; what was withheld, and why; the judgment calls, and by whom; what a
domain agent may and may not rely on. `setup.py record` writes it whole from the request, the lock, the queue's
view and the receipts, so it is written again rather than edited, and `single_run.py notes` refuses one that
lacks a section (and a page that has only the free-form notes of earlier setups). A task is ready by a receipt
that shows it: its resolution job's own output where the queue has one, for this operation, at the level asked,
with an offline run that passed and the bundle it ran on. A file that only says `ready` is withheld as
`not-a-receipt`. Free text (a judgment, who asked, for want of what) is kept as one line, so that none of it
reads as a heading of the page. What stays the agent's is in its fourth section, each call with its reason (`setup.py judge`):
which build configuration to try, whether to fall back to released inputs and on what evidence, whether a
receipt's level is enough for the claims, and when to stop and report. Handwritten briefs and setup notes may use the machine's home path as written.
The generated setup record uses `~` for paths under the home, including local mirror addresses such as `file://~/...`.
The request and the receipts keep the full address that the resolver and later tasks read.

### Match a plan’s task names

To record that another ready task serves a plan’s name, run
`python3 jobs/setup.py map REQUEST --case C --plan-task NAME --task TASK --by WHO --why TEXT`.
The mapping is kept under its digest in `task-mappings/` beside the request. The record, handoff and
gate reject a handwritten `serves` entry without that evidence. The review lists each mapping it uses.

**The tasks a plan names.** A case of the Proof Workflow has a plan (`plan.json` beside the `comparison` its
case names), and the plan looks its tasks up by name: `route.setupTask`, the task the proof job runs on, and
`environments.ROLE.task` for each role. A setup accounts for every such name, by one rule (`setup.plan_coverage`)
that `setup.py record` and the handoff (`project_evidence.handoff`) both call; the proof
stage's gate (`project_environment.served`) reads the same states from the handoff's task rows, as they were
written, and holds each row's receipt to the role. A name is:

| State | What it means | What follows |
|---|---|---|
| `ready` | a task of that name is ready, and its receipt meets every role that names it | nothing |
| `mapped` | the setup recorded which other task serves the name (`setup.py map`), and that task's receipt meets every role that names it | the gate takes the mapped task and says so in its answer (`servedBy`, and `routeServedBy` for the route's) |
| `withheld` | the request asks for a task of that name and it is not ready, or it is ready and its receipt falls short of a role | the record says why. Where the proof stage could admit no claim without the task (`blocksEveryClaim`: the route's task, a role every claim requires itself or through its control) the setup is not complete; otherwise the gate withholds the claims that need it |
| `missing` | no task of that name and no mapping | the setup is not complete |
| `insufficient` | mapped to a task that is not ready or whose receipt falls short; a name a revision gave the plan whose receipt falls short; or ready with no record of what it built | the setup is not complete |

The planner records an immutable `serves` mapping for roles that can use the same template operation.
It preserves separate routing subjects and explicit tasks. Earlier copies carry `describes.fromPlan`.
An unserved name is listed in `planTasks.notWritten`. What a role needs of the task that serves it is read from the receipt, never
from the setup's word (`setup.falls_short`): the role's level at least; for `upstream-test`, tests that
executed; for `observation`, `checker` and the route of an executable plan, an inventory of what each side built
(`artifacts-SIDE.json`). That much is asked of every task, under the plan's own name too: `expand` writes a
name at the template's level when the template found no test, and such a task is ready and still short of a
role that runs tests. A task that serves a public caller's observation or route under another name, a name a
revision gave the plan and `expand`'s copy are also asked for each side's runtime closure where the route names
a module (the proof job then takes the caller's class path from the receipt); a task written for the plan under
its own name is not, since its caller may list its class path itself.
While a name is `missing` or `insufficient`, or `withheld` where every claim needs it, `record` still writes the
record, with the name under what was withheld at the stage `plan`, and exits 1, and `brief_queue.py project-setup`
refuses to write the handoff, with the names and the reason. Until 2026-12-04 the gate matched
exact names and nothing a setup read said so: three of twelve setups of one wave served `caller-runtime` as
`landed-tests`, in prose, and landed as complete (VF-108). A plan revised to name the task a setup prepared
(`llm-dlc/tools/project_plan.py revise`) is the third way through, and a name a revision gave the plan is held
to the same check of the receipt; which names are a revision's is read from the frozen plan and the plan in
force, not from what a revision's record says.

### Check runtime pins

**The runtimes a plan pins.** A plan may pin the JDK a role runs on: `environments.ROLE` with a `match` (`exact`:
one release, as its `release` file states it; `compatible`: a feature version), a `version`, and optionally a
`vendor`, a `treeSha256` or a `jdkId`. These are inputs of the setup. `expand` reads them into the request's case
(`planPins`) every time it runs, so a revised plan replaces them and a pin the plan dropped is gone. For a case
that uses the task template, the template is given each release that is pinned exactly as one of its own, beside
any the case names itself (`jdkExact`, which stays as the case wrote it): the JDK is then a tool of the case, the
lock pins its tree and every task of the case holds it. A release this machine does not hold is asked for as its
publisher names it, without the `-LTS` a `release` file ends in; the plan's own words stay in `planPins`. Give different patch releases of one feature distinct `jdkId` values. Conflicting unnamed
pins stop only that case. Compatible pins contribute the required feature to the tool list.

`record` then holds each pin against the JDK the role will run on, read as the handoff and the gate read it
(`setup.runtime_stops`):

- **the observation and the checker** run on the launcher's JDK: the one the launcher's `jdkId` names, else the
  one its exact pin selects among those its task holds (the build's own first), else the build's;
- **the compiler and the upstream tests** run on the JDK the role's own `jdkId` names, else on the build's;
- **a role that names a `jdkId`** is met only where its task holds that JDK;
- **several held trees of the pinned release**, none of them the build's, stop the handoff as a whole, and are said
  once, as the gate says them ("multiple pinned JDKs match").

A pin that is not met is withheld at the stage `plan` (`runtime-pin`), in the gate's own words, and `record` exits
1, as it does for a task the plan names that nothing serves. A role that another setup serves
(`environments.ROLE.setup`) is that setup's, and a `compatible` pin on the launcher is met only by the build's own
JDK: build on that feature version, or have the plan pin the release exactly. A test reads every setup on the line
that has pins and a handoff both ways, the record's and the gate's, and fails where they differ
(`jobs/test_plan_tasks.py`). Until 2026-12-06 nothing a setup read said these pins: Reactor Core #3707's plan
pinned its caller and its checker to 21.0.13+9-LTS, and the proof stage's gate was the first to compare that with
the JDK 8 the handoff named.

### Find staged archives

For a nonstandard location, use `python3 jobs/setup.py staged REQUEST --case C --task TASK --at FOLDER`.

**Where a task keeps its archives.** A job that builds a case's pins again (`CASE_JARS_TO`) finds each archive
through the setup's record: the place the inventory's own row gives (`jars[].staged`), then the place the
request gives for the task (`tasks[].staged`, a folder or each archive's path by its name; `setup.py staged`
writes it, and the record and the handoff repeat it), then the side's own folder, where the template puts every
archive. An archive that no record places is looked for by its name below the side's folder, and two files of
one name are not chosen between (`project_evidence.staged_path`). The shared worker read the top of the folder
alone until 2026-12-04, and two review jobs whose setups staged under `main/` stopped at their first digest
check (VF-110).

### Add a task mid-proof

For a request your phase can change, use [`/run-setup`](../.claude/skills/run-setup/SKILL.md).
If the comparison reuses another setup (`setup.created: false`), leave that request’s folder unchanged. Ask for the task
in a request of its own, and name it in the plan’s `sourceSetup`.
The following steps change a setup request and require ownership of it.

```sh
python3 jobs/setup.py add REQUEST --case C --task TASK.json --missing TEXT --by WHO
python3 jobs/setup.py tasks REQUEST
```

A new task alone keeps the pin. A duplicate name is refused unless you explicitly choose `--replace`.
[Submit the emitted manifest and commit it](#setup-as-a-tool), [wait for tasks](#wait-for-a-setup-batch)
and regenerate [the record](#read-the-setup-record). Already ready tasks keep their receipts.
An ordinary [consumer](#setup-a-running-case-asks-for) uses `--needs-readiness` with the new task’s
`operation` path from the output of `tasks`. The task spec and manifest serve different commands.

### Limits of the setup tool

**What it does not do.** It starts no session, run or model call, so a run's agent may use it. It decides no
readiness: a receipt does. It allows no source and approves no stand-in. It does not resolve a pull request on
its host. It verifies no signature of a Maven artifact fetched through the door: the door verifies by the
repository's checksum, as a released-input job does each file it fetches, and a `.asc` is checked only for a
released input that names its JAR. A tool tree the
machine holds unpacked is pinned by its tree's digest, which is the distribution's only where the archive is held
too and was compared.

**What holds by a check, and not by a lock.** `sources allow` and `sources replace` ask whether a person is at a
terminal (`person_at_terminal`: a terminal on both ends, and none of the marks a session puts on the commands it
runs). That stops an agent's slip and not an agent that means to pass: a process that gives itself a terminal and
drops the marks is taken for a person. The same is true of a job's step run by hand with a job's name set. What
makes either visible is that grants are kept in a file with who and when, and that a lock is composed only from
outputs a job's result recorded.

## A batch from a manifest

A batch of cases is said once, in a manifest: a template of a job and the rows that fill it in
([`fixtures/batch-49.json`](fixtures/batch-49.json) is one).

```sh
python3 jobs/pipeline.py submit --manifest batch.json --dry-run   # the whole batch is checked, and nothing written
python3 jobs/pipeline.py submit --manifest batch.json             # one job a row, and verification/batches/NAME.json
python3 jobs/pipeline.py wait --batch NAME                        # until every row has a result or will not start
python3 jobs/pipeline.py wait --collected ID [ID ...] --timeout 540 --json
python3 jobs/pipeline.py batch NAME                               # row by row: job, state, reason, result, earlier jobs
```

For `submit --manifest FILE --dry-run --json`, `dryRun` is true. Each row's `did` describes the
proposed action. A row marked `written` in this preview would create a job on submission.

```json
{"schema": "itl-job-batch/v1", "batch": "boot-s-setup", "title": "...", "created": "2026-11-28T09:00:00+00:00",
 "submitted": {"by": "the watcher", "run": "single-boot-s"},
 "template": {"title": "Build {row}", "description": "...", "purpose": "build", "resources": {"memory": "4G"},
              "steps": [{"name": "build", "run": "tools/build_case.sh {row} {module}"}], "outputs": ["out/{row}"]},
 "rows": [{"row": "S01", "vars": {"module": "core"}},
          {"row": "S02", "vars": {"module": "web"}, "override": {"needs": [{"row": "S01"}], "priority": 5}}]}
```

`{name}` in any string of the template is the row's variable (`{row}` its own name, `{batch}` the batch's), a
row's `override` replaces top-level keys of the job, and a prerequisite may name another row. Each row becomes an
ordinary job of the second format: committed, scheduled, retried and collected like any other.

| The rule | Why |
|---|---|
| The whole batch is checked before any of it is written: every row's job against the schema, duplicate rows, a variable no row gives, a prerequisite on a row that is not there, prerequisites in a circle | A batch half submitted because row 31 was wrong is two batches to reason about |
| A job's id is the manifest's `created` time, the batch, the row and the first characters of the row's **work identity**: the digest of its steps, environment, outputs, requirements, prerequisites, source revision, purpose, workload and case | Submitting the same manifest again, from another session or workspace or after a submission was killed, writes the same files with the same bytes. There is no clock and no session in what a submission writes; who the batch is submitted for is said in the manifest |
| A row whose work changed (another revision, another task, other inputs) gets a new job that `supersedes` the old one. A changed title, estimate or priority changes no id | Other work is another identity. The old job stays as it was committed |
| A `resubmit` of a row's job (the same work, other resources, or with a word taken out: `resubmit ID --drop resources.disk`) makes the row that job, and the map says so; a rerun of the same job is another attempt of it | The three stay apart in the row's history: one entry a job, with its work identity and why it came |
| A row the manifest no longer has keeps its jobs and is listed as withdrawn | Nothing goes silently |

A batch retry keeps the source pin, if any. An explicit `--revision` must name the same commit.
To add, change or remove a pin, edit the row in the manifest and use `submit --manifest FILE`.
This also applies when an older resubmission already differs from the work recorded in the map.
`resubmit` checks both the existing job and its replacement against the registered work before writing either a job or a map.

The same manifest keeps the commits of its first submission, also if that was cut off. They are in `verification/batches/history/BATCH/commits/`.
In a changed manifest, a name such as a branch is looked up again, and a row whose name means another commit by then gets a new job.
Write the full ID if you will add rows later or submit from another workspace.

Jobs from before 27 December 2026 can still name a branch or a short ID. A short ID stays, because the text is part of the row's work.
`resubmit` refuses a row or a resolution whose name can move, since nobody can tell which commit it meant, and says what to do instead.

Use `wait --collected ID [ID ...]` when the next action needs **admitted
receipts**. It waits for the exact job IDs, including a failed job whose result
needs triage. It never follows a replacement silently. Exit 0 means every
receipt matched the admitted tree. Exit 3 means timeout, 4 means unknown
and 5 means a named job cannot start without intervention. `--json` returns
`itl-job-collection-wait/v1`. Check each result status before using outputs.
An exact-ID wait for a `superseded` job returns 5 immediately. The replacement
has its own receipt. Name the replacement to wait for that receipt.

Both this wait and a cross-workspace batch wait can request an early flush.
Only the keeper collects. `status ID` and the exact-ID wait show a batching
deadline when known. The normal window is at most 30 minutes from the
oldest eligible finish. A sibling can report only an upper bound. This
is a scheduling estimate, with no guarantee that admission will succeed.
An overdue receipt warrants checking the watcher's current collection
error and `sync.py writer upcoming --attention`. Leave pending operations
intact until the keeper reconciles their exact effects.

`wait --batch NAME` blocks until every row is **settled**: it has a result this working copy can read, or it will
not start as things are (blocked, unschedulable, invalid), and each of those is then printed with its reason. It
exits 0 then, 3 when `--timeout` came first, 4 when the queue could not be read, and **5, `held`, as soon as every
row that is left is held**: one that needs a newer job format than the runner at work reads, one that waits for
such a job, or any row at all while admission is drained. A held row starts only when someone acts outside the
queue (the run's line lands and the runner hands over, a drain is lifted, the job is asked for again without the
word), so the wait says what each waits for and returns: on 2026-12-02 two such waits, with `--timeout 7000`, kept
a finished run's cycle open until the watcher ended them by hand. A row whose job has finished in another
workspace and is not collected there yet is **not** settled (its outputs are in no commit, so the command after
the wait would find none: VF-097 item 19, where `settled: 1 finished` was followed by a lock that read an old
failure); at the timeout the wait names it and the workspace that holds it. A map that an earlier `resubmit` did
not follow is read through the job's `supersededBy`. `--json` gives `itl-job-batch-wait/v1` with every row. The
queue-wide `wait` works as before beside it.
`batch NAME --json` is `itl-job-batch-view/v1`: totals in rows with what they are out of, and each row's current
job with its state, reason, result and attempts, and the jobs it had before with theirs. A row whose job nobody
can find is `missing`, and counted as that. The audit joins every map with the specifications both ways.

### Observing one batch in memory

A library caller can pass a fresh [Observation](batch_observation.py) as the keyword `observation` to [batch.submit](batch.py).
[Tests](test_batch_observation.py) exercise the real file decisions in disposable repositories.
Expansion and dry runs leave it untouched. The CLI can opt in to [local history](#local-job-history).

- The caller supplies an `Invocation` with a logical request and a distinct physical attempt.
  Raw manifest digest, launcher and binding references are optional caller claims.
  The observation records the effective manifest digest and declared run after an early setup’s permit is attached.
  A declared run can differ from the calling process.
- `requested` contains the expanded job and work by row before any write.
  The locked `outcomes` record the job and work returned, supersession and the local file action.
  A delayed duplicate can return newer work. Resubmission can change an ID while keeping the same work.
  A `written` report can repair a missing file. A `superseded` report can reuse a file left by an interrupted writer.
  `map-only` means no file was inspected. A missing readback digest proves nothing about file contents.
- `before` and `after` are content pins of the map, separate from the manifest hash.
  `saved` means the map write returned, even if the head stayed the same. `unchanged` records a delayed return without a write.
  No final action leaves the result unknown. A partial list is evidence only for the recorded prefix.

These records stay in the caller’s process and are lost on process death.
They confer no admission, attribution or permission to run work.
Keep them private and outside job and map bytes.

### Local job history

A [recorded agent](../llm-dlc/factory-events.md#connect-another-program) submits as usual, and its session keeps the submission.
Otherwise use `itl run --events -- python3 jobs/pipeline.py submit ...` to record an actual submission
in the worktree journal. With the same trusted `ITL_EVENT_CLI` absolute path in the collector's
environment, ordinary `collect` records the receipt after the collector releases its locks.
Both observers are optional. The [walkthrough](../llm-dlc/factory-events.md) shows how to
inspect one job, import an existing receipt and rebuild the request and result view offline.

## The state of every job, and its reason

A runner keeps a refused job visible between scans. A worker can see a different input inventory
from the checkout whose runner decides admission. When a one-shot runner exits, the worker can still
report a hold from the last project input refusal (`lastAdmission`) for the same job, source,
specification and runner code. A new runner or changed code invalidates it. A claim or receipt
takes precedence. A recorded refusal consumes no attempt. `wait --collected` reports a hold
with exit 5. A batch wait still accounts for all its rows.

With the keeper's ITL opt-in, `JobAdmissionRefused` records a bounded reason, job, source,
specification digest and runner digest. Repeated decisions with identical pins share one event.
A later successful admission has its own evidence. The result's historical timing decisions
remain distinct from live observations.

`python3 jobs/pipeline.py view` prints one document, `itl-job-lifecycle/v1` (the rows are under `jobs`), with every job the queue's commits
hold, every job file not yet committed, and every result this machine has: each with **one state and the reason
for it**, its prerequisites, its claim, its attempts and its result. The reason is the row's `reason` (and `why`,
its earlier name: the two are always the same): the words `status` prints on the job's line, for a blocked job the
withheld readiness or the prerequisite that cannot start, and for a job that is running here, or finished and not
collected, where that is. Only a collected result has none. `batch NAME --json` carries it for each row too. A job's `submittedAt` stands beside its `id`:
an id is stable, so a job made again from a request written earlier keeps the id that request gives it, and the
time an id begins with is when the request was first written, not when the job was submitted. `status` adds
`(submitted DATE TIME, under an id of DATE)` to the line of such a job, and `report` says when each job was
submitted. `status` is that view as lines, the keepers
([`queue_keeping.py`](../build/orchestration/queue/queue_keeping.py), [`run_common.py`](../llm-dlc/tools/run_common.py)) read it
as data, and nothing else decides what state a job is in.

| State | What it means | What changes it |
|---|---|---|
| `uncommitted` | Its file is in the working copy and in no commit of the queue | Commit it |
| `invalid` | Its file is not a job: not JSON, not a JSON object, not as its schema says, or naming a revision that is not a commit of this repository. The reason carries the path and the revision it was read at. One such file is one row: the runner and the view go on with the others | Fix the file |
| `unschedulable` | This machine cannot run it as written: more memory or CPUs than the runner allows a job, an adapter this checkout lacks, a step with no network where none can be enforced | Resubmit it, or run it elsewhere. Waiting does not help |
| `blocked` | A prerequisite ended without passing, is a job nobody submitted, or cannot itself start here. No attempt is consumed. A readiness whose receipt was withheld blocks the job that needs it, wherever the resolution's result was recorded: on this line or on another head | Resubmit the prerequisite: the job that supersedes it releases this one |
| `held` | Held explicitly in `verification/priorities.json` (`prioritize ID --hold --reason TEXT`, `heldFor.kind: "priority-hold"` — no runner starts it and no readiness is resolved for it alone), needs a newer job format than the code that runs this repository's jobs reads (`heldFor`: the level it needs, the words that make it so, the level the runner reads), requires operator rehearsal selection, or waits for a job that is held. Nothing in the queue changes that, so it is nobody's to wait for | `prioritize ID --clear` (or setting `--priority` without `--hold`), the runner's checkout landing the line that has the format (after which the runner hands over by itself), `resubmit ID --drop FIELD`, or operator selection |
| `waiting` | A prerequisite has not finished | The prerequisite passing |
| `deferred` | It could run, and a runner at work is holding it back: no room, a job ahead of it waiting for room, a priority under the runner's minimum, a drain (`admission is stopped: draining since ...`), or, where the runner enforces it, the free-disk floor (`disk: ... under the 64.0 GiB floor`). Only a runner at work says this (`.state/scheduling.json`) | Room, `admit` after a drain, or a runner started without that limit |
| `queued` | Nothing stands in its way | A runner |
| `running` | A runner holds the claim here or in another workspace. If the owner cannot be verified, `claim.alive` is null and the reason explains why the runner keeps the claim | [Check the owner](#when-a-runner-disappears) |
| `finished` | Its result is on this machine and not collected: in this workspace's state, or staged in the workspace whose runner ran it (`result.where` is then `staged-elsewhere`, with its root) | `collect`, in the workspace that holds it |
| `collected` | Its result is in `verification/results/` | |
| `superseded` | A later job requested the work again and passed. The row names it in `closedBy`. The runner skips the original job and its prerequisites. `status` counts these jobs | Nothing. `run ID` still runs one a person names |
| `recorded-elsewhere` | Its result is in a commit this working copy is not on (`result.commit`, and `result.change` in jj, where a working-copy commit gets another id when it is described and the change stays). It is not run again | On the writer line, use `submit --use-result JOB` once the collector is admitted. The watcher owns landing. |

A job stopped before it ended (cancelled) is none of the last four: it runs again, so it is `queued` or whatever
stands in its way, and the stopped attempt is in its `attempts`, with a `cancelled` block.

**Stopping admission, and the disk.** `python3 jobs/pipeline.py drain` stops the admission of new jobs for the
whole repository and lets the running ones finish, and `python3 jobs/pipeline.py admit` resumes it.
Both commands take the same lock beside the stop mark across workspaces. Repeating a drain preserves
the first reason. If the mark changes while `admit` reads it, inspect the current stop before asking again. While the
drain holds, a job that would start is `deferred` with that reason, the view has a top-level `drain` (since when,
why, who asked), and with no runner at work a `queued` job's reason says the same. The runner also keeps a
free-disk floor at admission, report-only unless its `disk_mode` says `enforce`. In report mode the floor
does not delay foreground jobs. The view's `disk` gives the free space, the floor, the recovery target and how many
admissions the runner reported. A job's result records what it took (`disk`, and `collected.disk` once collected).
Both are described in [`verification/README.md`](../verification/README.md#for-the-agent-managing-the-pipeline)
and under [its settings](../verification/README.md#running-resources-isolation-configuration).

**Early setup.** Format 9 binds a preparation's pin, task and retry jobs to its run and generation, in the labels
`proof-producer` and `early-setup`. The runner checks a [matching permit](#early-setup-permits)
at claim time. The queue can promote that generation on its foreground turn. Pausing or revoking
preparation stops new early admissions and lets running attempts finish.

The runner preserves priority order within each group and offers capacity to foreground work first.
A readiness resolution shared with an eligible foreground job takes foreground priority for that
digest and storage access class, even if the original preparation has paused. Other early jobs
leave one worker, the proof CPU and memory reserve, spool, download and disk headroom. The disk
forecast applies even in report mode and cannot set the normal disk hold. The queue limits
concurrent briefs. Multiple jobs of one brief can fit at once.

When the runner reports early jobs, `view` includes `earlySetup` by run with current running and
deferred counts and the deferral reasons. `foregroundWaiting` counts concurrent foreground
resource waits. Other workloads may also be using the machine, so this count alone cannot
establish which job caused a delay. Individual job timings retain the first decision in each state.

The view says what it could read and what it could not: the snapshot's revision, the queue's commits, and for the
queue, this machine's state, the collected results, the other heads and the private archive whether each was
`available`. **A queue that could not be read is not an empty queue**: `idle` is then `null`, `view` exits 4,
`status` begins with what was NOT READ, and the keepers take it as unknown and start or stop nothing on it.
`idle` is `true` only when nothing is queued, deferred, waiting, running or waiting to be collected; a job that
is blocked, held, unschedulable or invalid is nobody's to wait for. Every count in `totals` has its unit and what it is
out of, and `view --state STATE`, `--case` and `--batch` list the rows behind one (the totals stay the whole queue's).

**The runner may be in another workspace.** A repository has one runner at a time, whichever workspace it was
started in (the lock all workspaces share, VF-051), and an agent that submits from a workspace of its own is not
where it is: the watcher's runner, in the default workspace, runs its jobs. The view reads that lock, without
taking it, and says so in `runner.elsewhere` (the runner's pid, its workspace and the jobs it has claimed
there). A job it has claimed is `running` here too, with the workspace in its reason; one it has not yet claimed
is `queued`, and the reason names the runner that will find it. When the job has ended there it is `finished`
here, whether or not that runner is still at work, until that workspace's collect commits its result; from
then it is `recorded-elsewhere` until the result is on the checkout’s line. A downstream export can read an admitted receipt before that happens. So a job submitted from a workspace is never
`queued` again between its start and its merge. The attempt and the logs stay in that workspace's state. `wait` in a workspace with no runner still answers `no-runner` at
once, and names the one elsewhere: it has nothing here to wait for.

A passing replacement staged in another workspace also closes the original job, even when the runner changes
workspaces before collection. Jobs that need its outputs still wait for the result to become available here.

### When a runner disappears

A process number can be reused. The [owner check](claim_owner.py) compares the local host,
boot ID and process start tick saved with a new claim. Attempts and the watcher's saved runner
use the same check. If the owner exited, ended as a zombie, or belongs to another boot or start
tick, the next runner releases that local claim under the capacity lock. A finished result still
prevents another start.

An older claim has only a host, a process number and a wall-clock time. A process born more than
one second after that claim could not have made it, assuming the clock stayed accurate. A clock
adjustment can invalidate that inference. A close timestamp, an unreadable process record, an
invalid claim or another host leaves ownership uncertain. The view gives the reason in `why`
with code `claim-uncertain`
and the runner checks again. Restore access or let the owner finish. Never clear a claim from
the process number alone. If a claim outlives its host or is irreparably damaged, a person
must first stop admission and establish independently that the owner and all its work have
ended. With all runners and other claim writers stopped, preserve that one claim from
`STATE/claims/JOB` outside the claims directory, check for a pending result and review the
job before resuming admission. If ownership is still in doubt, leave it in place.

### When a staging workspace cannot be read

The [staging index](staged_workspaces.py) keeps the state directory and possible job IDs next to
the repository lock. Each runner saves its inventory before taking over the workspace name,
then records each job before claiming it. If those writes fail, no new work starts on that
admission. A runner that predates the index can invalidate all saved lists. They become usable
again after a successful scan.

The view names the workspace in `stagingUnreadable` and on affected rows in `stagingWorkspace`
with code `staging-unreadable`.
Those jobs stay held, including earlier jobs that a passing replacement could close.
If the complete list is unknown, the runner holds all eligible jobs. A known empty list holds
none. An unreadable receipt holds its own job. An existing watcher checks again on the next
scan. Restore access first. A readable result still belongs to its original collector.
When staging is unresolved, `idle` is null and `view` exits 4. A plain `wait` still waits
for a local runner and reports a local result ready for collection first. If no runner
is at work here, it returns `unknown` with exit 4 instead of reporting an empty queue.
A wait for specific IDs or a batch continues while those rows remain observable.

Only a person at their terminal may give up an inaccessible workspace. After checking that
its work has stopped, that no result can still be collected and that repeating the work is
acceptable, use the exact absolute path from the view and explain the decision.

```sh
python3 jobs/pipeline.py forget-staged ABSOLUTE_PATH --reason "why the work may run again"
```

This retires one pointer. It refuses the active runner's workspace, a readable result or an
unknown path and deletes no results. The repository store keeps the decision in
`verification-staged-retired.jsonl`. A damaged `verification-runner.lock`,
`verification-staged.json` or `verification-staged-index.json` requires restoration of the
metadata. Before repairing it, a person must stop all runners, preserve the files and verify
the staging locations against the workspaces. A missing pointer can otherwise allow a duplicate.

### The job format has levels, and the runner records its code

The runner at work is the watcher's, in the default workspace, and it runs the line that workspace is on: the one
before a run's own. Until 2026-12-03 nothing said which code that was. A job of a run's line that named a word the
runner's line did not know (`resources.disk`, VF-097 item 17) was no job of its format: `view` on the run's line
said `queued` with no reason, and the runner went on running the old code after the run had landed (item 20).

- **A job needs a level of the format, and from level 3 on it states it.**
  [`schema/job-format.json`](schema/job-format.json) gives the level this checkout's code reads and the level each
  later word came with (level 2: `resources.disk`; level 3: the word `format` itself). The level a job needs is
  the highest of its words'. `submit`, `submit --manifest` and `resubmit` write `format: N` into a job that needs
  level 3 or more; a job that needs less is known by its words alone and carries no `format`, so that a runner of
  the line that added `resources.disk` still reads it. A manifest or a job file may state a higher level than its
  words explain (what it needs of the runner's own behaviour), and that stays. A job on a readiness is also of
  the level its operation's words need (`operation` in the same table; level 4: `door.pins`, `door.ivy`,
  `door.content`, a prepared tree beside the base; `door.names` has a later one): the runner itself makes the view and the door a job's steps
  run behind, so a runner of an earlier line would run such a job wrongly and record a failure that says nothing
  of the case. It holds the job instead, and the runner of the landed code runs it. (On 2026-12-04 three task
  jobs of this kind failed on a runner of the line before: gRPC #13083's for a settings class path its init
  script did not send to the door, Jackson Dataformats Binary #905's on a tree beside the base it could not read,
  and a test replay whose promise was read from lines its reader did not know.) A new word in either job schema
  without a level here fails a test. A checkout that states no levels (a line of before 2026-12-03) is read from
  its schema: level 2 when it knows `resources.disk`, else 1.
- **The runner records its code.** `run` writes `STATE/runner.json` (`itl-job-runner/v1`: its pid, when it
  started, and `code`: the digest of the pipeline's files, the commit of its checkout, and the format level it
  reads), prints the same as its first line, and writes `runner.code` into every result. `python3 jobs/pipeline.py
  format` prints it for a checkout (`--json` for the keepers).
- **`view` and `status` name a mismatch.** A job that needs a higher level than the code that runs the
  repository's jobs reads is `held`, with both levels, the words and whose code it is: the runner at work here,
  the runner at work in another workspace (one that records no code is read from its checkout's schema, and never
  above level 2), or, with no runner at work, the checkout one would be started from. When the runner's checkout
  has the line by now and the runner hands over, the job is `deferred` instead, with that reason: it waits for
  nobody. A runner that published a decision about the job (no room, a priority) has read it, and its word stands
  whatever is on record of its level. The view's `runner` block has `code`, `reads` (the level, whose,
  `landedLevel` and `handsOver`), `thisCheckout`, and `stale` once the files on disk are no longer the ones the
  runner started with. `status` prints a `job format:` line when the levels differ or the runner is stale. A
  runner elsewhere that refused a job (`invalid`, `unschedulable`) is quoted in the row's reason, with its
  workspace: its own scheduling decisions are read from its state.
- **The runner hands over to the landed code between admissions**, as the uploader does. At each look at the
  queue it compares the digest of its checkout's files with the one it started with. It hands over when they
  differ, have been the same for a whole poll interval (a landing writes many files), no job is running and no
  worker is still releasing one, the code is the checkout's last commit's (an edit under way in the working copy
  is no landing), and it starts (`pipeline.py format --json` of it answers). It then writes a line to
  `STATE/runner-handovers.jsonl` and replaces itself with the new code: the same pid, the same arguments, and the
  lock goes on naming it. A handover that cannot be made never ends the runner: it goes on as it is, says why
  once, and logs the refusal in the same file (`refused`). When a job in the queue needs a level the landed code
  reads, the runner admits nothing new until it has handed over (`deferred`, with the reason), so the running
  jobs finish and the next admission is the new code's; with no such job it goes on admitting and hands over when
  it is next idle. What the old image counted (the jobs it finished, for its closing line) does not pass to the
  new one. `[runner] handover = "off"` turns it off. A runner started before 2026-12-03 has no handover in it:
  it is restarted once, by whoever keeps the queue, after the line with this lands.

The shared lock names the last runner's workspace. Beside it, `verification-staged.json`
keeps earlier roots and `verification-staged-index.json` records their inventories.
The next runner drops an earlier pointer only after a successful scan finds no staged results
or a person [gives up that workspace](#when-a-staging-workspace-cannot-be-read).

`view ID...` opens those jobs' collected receipts and gives each result with its questions apart (`execution`,
`fulfillment`, `timing`, `conclusion`, `declared`, the attempt, the ids of the occurrences sealed in the private
archive and what was collected), derived for a receipt that did not keep them. Without ids a collected job is
given from the result index, since a queue of 1,900 receipts is otherwise 1,900 files to open.

`wait --json` (`itl-job-wait/v1`, with `finished`, `no-runner`, `timeout` or `unknown`) and `collect --json` (`itl-job-collect/v1`:
each result collected with what was applied, each hook's exit code, and the commit message) say as data what
their lines say. A collect writes results into the working copy and ends there: the commit is its caller's. So
it notes each result it wrote (`.state/collected-not-committed.json`) until the latest commit holds it. When
the caller was stopped before its commit, the view lists those results (`collectedNotCommitted`), `status` has a
line for them, and the next `collect` names them again under `uncommitted`, with the commit message and with the
hooks run again, though nothing is staged any more; the watcher's keeper then commits and triages them as it
would have. A hook after a collect has an outcome of its own: the results are collected whatever it exits
with, and a hook that failed is kept (`.state/last-collect.json`) and named by `status` and `view` until a later
collect runs it again.

### Collection and recovery

The run watcher and queue watcher combine ordinary successful results in one commit at the first
poll 30 minutes after the oldest finish. A restart keeps that clock. Failed jobs, attention, resolution
jobs, dependencies, a drain, invalid finish times and interrupted collection trigger an immediate pass
for everything available. The last results of a stopped phase also trigger collection, so its watcher
can decide at the same poll whether to land or continue it. An explicit `single_run.py collect RUN`,
`single_run.py jobs RUN` with verification enabled, or `pipeline.py collect` acts immediately. Until collection, a finished job still has its staged result. A step requiring an admitted
receipt must wait for collection.

When a `pipeline.py wait --batch NAME` can finish or report held work once another workspace
collects, it touches `verification-collect-through` in the shared jj store. The keeper sees its time as
`collectionRequestedAt` in the job view. A pending result finished by that time wakes the collector
on its next poll. This hint grants no access to the other workspace’s files.

Both `single_run.py wait` and `brief_queue.py watch` ask the same keeper. Under the default workspace lock it checks the current pipeline again. The internal collection form `collect --json --keep-staged --keeper JOB...` requires a nonempty selection and rejects conflicting pending receipts or a dirty shared index. The report freezes individual files by digest. The matching internal resolver form `resolve --json --keeper DIGEST KEY...` binds the sorted requesters for the exact unanswered keys, honors source decisions and returns individual job and operation paths. A skipped source still needs the operator. The runner keeps its ordinary repository lock and resource gates.

When a reply is lost, inspect `python3 jobs/pipeline.py status JOB`, `python3 jobs/pipeline.py report JOB` and the specific admission with `python3 llm-dlc/tools/sync.py writer receipt SUBMISSION`. A failed post-commit check can coexist with a verified admission. The keeper compares the immutable inventory before releasing. An uncertain submission or launch stays visible until matching evidence exists. A missing observation cannot resolve a decision. Check the setup marker's generation, leg and batch before continuing a stopped setup. Follow its resubmissions and distinguish held, missing, withheld and staged results from admission. Other active jobs can continue.

A [held result](../llm-dlc/finding-confirmation.md#first-ask-whether-it-could-be-a-security-problem) doesn't stop the others ([`held_back.py`](held_back.py)).
The keeper doesn't choose a job that would bring a held file, and each collect leaves it out. Agents often see a result only once it
is in the checkout, so a hold can come at any time up to the commit:

- **It is in the checkout already.** The next collect takes it out, with its outputs, its row in the index and what was generated from
  them. Every other result that no commit has yet comes out too and is collected anew, because it can rest on what the held one
  wrote. The collector compares the checkout with the staged copy, and receipts and result indexes also with the digests it saved
  in `last-collect.json`. Collection stops before removal if there is an edit, if a file to be written has become a link, or if the
  previous contents of an output are unknown, as when the receipt has disappeared and the job had matched an existing local edit.
  Preserve the local edits before asking the keeper to try again. What the hooks generate may differ, because they make it again
  from the checkout, as after each collect. If the removal is cut off, `taking-out.json` in the state folder says how far it got, and
  the keeper’s next look finishes it. What has landed since then stays. If one of the outputs was changed or written again since then,
  the collection stops and leaves it alone.
- **The keeper has its files together.** It asks the writer's question once more before the commit, and starts over without the job.
- **The writer has refused.** If each attempt of a submission was refused for a held result, nothing of it has landed, and the
  keeper starts over as well. The writer's own refusal stays the last barrier.

The staged copy is never released while its job is held. After `clear` the job is collected like any other. After `keep` it rests, and
neither the keeper nor a run waits for it. `pipeline.py view` still calls it finished: which job is held is never printed, because
agents read it.

If somebody else lands while the keeper commits, the writer calls the commit stale. Nothing of it has landed, so the keeper asks
again on the new tip, up to three times in one look and again at the next:

- **The line changed other files.** It asks for the same files again.
- **The line changed one of these files too,** often a shared index. The old bytes would undo the other commit. So the results come out
  of the checkout (`collect --take-out`) and are collected anew.
- **The workspace could not refresh for another reason.** Its results stay in place. A change of tip alone cannot settle a lost reply.
- **Another commit has brought exactly these files.** There is nothing left to ask for.
- **A written resolution was edited since.** It stays uncertain, as does any other refusal and an answer that was lost, until somebody
  has looked at it.

The watcher uses `collect --json --keep-staged`. The report lists `stagedKept` and the view lists
`stagedForRelease`, even after a stop just after admission. A later plain collect respects the hold.
After committing, the keeper runs `collect --json --release-staged JOB...`. It compares the collected
receipt byte for byte with one snapshot of the local writer line, or the committed parent before a
writer is installed. A missing or different receipt keeps the staged copy and the release command exits
with an error. Once the matching bytes are admitted, retrying the release is safe.

### Early-setup permits

An early setup can be withdrawn at any time, because its brief is amended, moved or taken off, or because the queue is
held. The runner admits jobs by itself, so the queue writes down which early setups are allowed now, and the runner reads
that at admission ([`setup_permits.py`](setup_permits.py)).

- **The file** is `verification-permits.json` beside the drain mark in the shared store (`.state/setup-permits.json` in a
  checkout with no store), in the form `itl-setup-permits/v1`. Its `early` and `foreground` lists hold pairs of a run and
  a generation. The queue rewrites it whenever it looks at its preparations.
- **Admission.** A job of an early setup starts only while its own pair is in one of the lists. Jobs under `early` use what
  the other jobs leave free. A pair under `foreground` belongs to a brief that has the turn, and its jobs are as urgent
  as any other. A job that is running is never touched.
- **No file, or one that cannot be read, permits none.** The jobs wait with the reason `early setup requires a current
  permit for this run and generation`. Any other job starts under the ordinary limits.

The view shows the lists under `setupPermits`. A permit changes no limit on CPUs, memory or disk.

## Agent sessions and jobs share the machine

The watcher's agent sessions and the runner's jobs are charged to one budget of CPUs, memory, downloads and spool.
`brief_queue.py machine` shows the limits, and [the operating notes](../llm-dlc/operating-notes.md#the-machines-budget-that-sessions-and-jobs-share)
say what each one means. A job that does not fit waits with the reason `waiting for shared memory capacity`, or the same
for CPUs, downloads or spool. The runner's own worker and memory limits still apply.

## Attempts

Every execution of a job is an attempt: a record and folders of its own under `.state/attempts/ID/NNN-TOKEN/`,
made before the attempt writes anything, whether or not the private archive answers. A rerun clears nothing, a
work directory is removed only by a rule its record then names, and what a capture missed is sealed later, where
it is. [`verification/README.md`](../verification/README.md#attempts-what-a-rerun-keeps-and-what-may-be-removed)
has the rules of `prune` and `recover`.

A Proof Workflow review job is a new job at every repair, and each job's `execution.json` under the comparison's
`runs/JOB/` is that attempt's record. Since 2026-12-04 it holds a `measurement` block: the key of everything the
JVM observations rest on, the digest of each field of it, and the digests of `observations.json` and
`runtime.json`. A later job whose key is the same takes those two records from the earlier job, verified against
the digests in that job's collected receipt, and says so (`measurement.reused`: the job taken from, the job that
measured, the receipt's digest). One that measures although earlier attempts are there says why for each
(`measurement.measuredAnew`, with the fields that differ). The earlier job's receipt has to be in the checkout the
new job runs from: a result collected on another line is not taken.
[`project_reuse.py`](../llm-dlc/tools/project_reuse.py)

## Reconciling the records

```bash
python3 jobs/audit.py                        # the working copy, and what the runner holds here
python3 jobs/audit.py --rev REV              # a revision, from git objects alone
python3 jobs/audit.py --rev REV --json       # every finding, for a program
python3 jobs/audit.py --rev REV --census     # only the counts
python3 jobs/audit.py --rev REV --expect jobs/fixtures/census-b52a084f5d11.json   # exit 1 if the counts moved
python3 jobs/audit.py manifest FILE --rev REV    # one row a job: paths, git blob ids, the result folder's tree id
python3 jobs/audit.py verify FILE [--rev REV]    # the manifest against git, at its own revision or a later one
```

The audit changes nothing. It joins by job id, never by a path made from another path: 2,897 files of the corpus
are called `result.json` and 1,906 of them are receipts, and three jobs of 2026-11-22 have a flat specification
and a result under its day. It reports at three levels:

| Level | What it is | Examples | Exit |
|---|---|---|---|
| **discrepancy** | two records of one job that cannot both be right | one id with two specifications that differ; a receipt with no job; a job edited after it ran; an index row that is not what its receipt gives, is missing, or has no receipt; a specification, receipt or index that is not JSON, named with its path and revision; a claim for a job that is not here | 1 |
| **gap** | something a record names that the revision does not hold, and that nothing here can restore | a kept output the commit left out, with the reason when it can be told (its path is ignored, or it is over the 1 MiB a commit takes) and the sealed original when there is one; receipts that name no attempt, no submitting session or no originating run; a staged result set aside unsealed | 0 |
| **note** | a fact of the layout | a flat job with its result under a day; one id with two identical specifications | 0 |

An unknown is kept unknown. A receipt that names no attempt is counted as one that names none, not given
attempt 1, and a revision is audited without the runner's state, which the report says in `snapshot.views`.

**The indexes are derived.** `results/index.json` and each day's `index.json` are computed from the receipts by
`records.index_documents`. `collect` writes them with it and the audit compares the committed files with it, so a
stale, missing or extra row is told from the receipts alone. At the pinned revision the function gives all seven
index files back to the byte. See [rebuild the result indexes at a landing](result-inventory.md)
for an offline exercise that needs no saved index files.

**A row's time has a scope.** An index row's `wallSeconds` is the requested steps' time. A job that failed while
it was being prepared has 0 there and its elapsed time in the receipt's own `wallSeconds`: job
`20261127-054106-trace-individually-approved-ordinary-ups` took 41 s, all of it building the checker.

### The baseline

The corpus at `b52a084f5d11` (2026-11-27), frozen in [`fixtures/census-b52a084f5d11.json`](fixtures/census-b52a084f5d11.json)
and [`fixtures/manifest-b52a084f5d11.jsonl.gz`](fixtures/manifest-b52a084f5d11.jsonl.gz) (1,906 rows, 32,071
files by their git ids):

| Measure | Value |
|---|---|
| Job ids with a specification, a receipt and an index row | 1,906 of 1,906, no duplicate and none unmatched |
| Outcomes | 1,469 passed, 420 failed, 17 error |
| 2026-11-27 | 172 rows: 105 passed, 62 failed, 5 error |
| Flat specification, result under its day | 3, all of 2026-11-22 |
| Discrepancies | 0 |
| Kept outputs a receipt names that the commit does not hold | 947, of 19 jobs: 945 under an ignored path (655 `*.class` files, 288 under a `target/` folder, 2 in a `__pycache__/`), 2 over the commit limit. None was sealed as an original |
| Receipts that name no attempt | 987 (they predate the capture of originals) |
| Receipts that name no submitting session | 213 |
| Receipts that name an originating run | 0: no job recorded one |

`test_audit.py` holds the pipeline to it: the census of the pinned revision is recomputed and compared, and every
row of the manifest must be at the checked-out commit with the same git ids, so a change that moves a pending
specification or rewrites a receipt fails there.

## What is not settled yet

What the pipeline intends and has not yet shown in use. The open review findings of 2026-11-28 are listed, one by
one, in [the jobs campaign's results](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md#the-review-of-2026-11-28-what-three-fresh-readers-found).
These conditions were moved here from the old [`ARCHITECTURE.md`](https://github.com/pilifs/in-the-loop/blob/3556fdc29e72/ARCHITECTURE.md#what-is-not-built-yet) when the user replaced that page.

- **Adoption.** The pipeline is settled as the one way to queue work when a watcher has run a whole cycle and a
  real batch on it. Add no second way to queue work meanwhile (the user's direction, 2026-11-27: `/run-verification`
  and the idea of a verification job grow into this pipeline).
- **Network and remote capacity.** The ceiling on fetch-bound jobs (`fetch_slots`, 10) and the pace of the
  machine's one fetch queue are first guesses. They change only by measurement, from the receipts of a real batch:
  queue wait, fetch throughput, cache reuse and local work. Image pulls are not counted. Remote workers go through
  the same job and result contract ([Backends](../verification/README.md#backends-other-machines-and-the-cloud)).

## Collector evidence on a writer-managed line

The result view corroborates a receipt from another head by its job ID and digest on the canonical ancestry.
An unadmitted result stays pending collection. The original job retains its identity while the watcher admits
the collector's work. A landed result can still have a pending review delivery. [Writer contract](../llm-dlc/specification.md#review-and-run-receipts)


## Collected inputs in a private workspace

Watch `python3 jobs/pipeline.py view` for the first job. When the writer has admitted its result,
add `--use-result JOB` to the second `python3 jobs/pipeline.py submit`. Repeat the option for each input.
If the second job also asks for a readiness, the resolver uses the inputs of the requester it selects.
When requesters share the same source revision, the first eligible one supplies those inputs, even if it has none.
The producer stays in its private workspace. The watcher handles collection, review and landing,
including incomplete setups. A receipt on another private head alone cannot supply an input.

The level 8 job field `resultInputs` is an array. A batch can supply the same pins in its job definition.
Each entry has a `job`, the full `canonicalCommit` and the SHA-256 of its exact `result.json` bytes
in `receiptSha256`. The runner checks those identities against the writer, including after later
collections. The export contains the receipt in its usual directory under `verification/results/`.
Read its output at `outputs/<original path>` below that directory, including when collection had to
retain the bytes separately or record a patch. `verification/.state/result-inputs/<job>.json` names
the directory and each output's origin. Conflicting bytes in the export stop preparation.

The runner records `runnerRoles.preparation.resultInputsExported: true` once it has exported
all the selected results, even when ITL event recording is disabled. The acknowledgment
survives a subsequent preparation or step failure and says nothing about which files a step used.
An older receipt or an interrupted preparation can lack it. In that case export remains unknown.
With ITL recording enabled, the [job history](../llm-dlc/factory-events.md#follow-a-job)
shows the selection, export and matching upstream receipt separately.

For a private project comparison, commit the case and wait for its collector receipts. Run
`python3 llm-dlc/tools/brief_queue.py project-publish URL --assessment NAME --stage` from the
owning workspace. The response points at a verified review under `verification/.state/staged-reviews/`.
If the kernel validated a reusable model, copy the returned `reuseModel` object into the next case's
`route.lean.reuseModel`. Commit that case on the same producer line. Export and publication reopen the
pinned proof, collector, model digest and producer generation without another kernel invocation.
The private directory is a cache. Maintenance prepares the canonical reviews after the cases land.

Collection coalesces successful jobs while their batch still runs. It proceeds after 45 seconds without
a finish, when the oldest finish reaches 120 seconds or when the batch settles. Readiness resolutions,
failures and interrupted admissions proceed on the next look. Staged receipts remain until the matching
bytes are admitted, even when a newer attempt already owns the current result.

An admitted result pin uses the canonical history. Writer retention preserves the accepted and checked
refs and the ledger's producer evidence. It does not remove collected output trees or the inputs a live
delivery needs. [Retention and recovery](../llm-dlc/specification.md#retaining-private-writer-refs)
