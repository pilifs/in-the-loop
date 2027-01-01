# Verification pipeline

To investigate an old open claim or choose an observation to strengthen, run
`python3 llm-dlc/tools/proof_backlog.py`. The [proof backlog](../llm-dlc/proof-backlog.md)
links the original records and subsequent evidence without starting a job.

Proofs and model checks are slow and heavy: a JBMC proof can take half an hour and 3 GB, and a TLC run over a few
hundred thousand states takes minutes. A development agent that runs them inline waits on them, and two agents doing
it at once can exhaust the machine. So they go through a queue instead.

1. The agent that makes a change **submits a job** describing the verification it needs, and commits the job with the
   change, marked *verification pending*. It does not run the proof.
2. A **runner** picks committed jobs up as resources permit. It runs each in a clean export of the job's commit, each
   step in a systemd scope with a hard memory cap and a CPU quota, several jobs at once within a budget.
3. The agent managing the pipeline **collects** the results into `verification/results/`, which applies the files the
   jobs produced (an example's `result.json` and `README.md`) to the working copy, and commits them.
4. Anyone reads the results in a batch with **`report`**.

Everything goes through one command. Since 2026-11-27 it is [`jobs/pipeline.py`](../jobs/pipeline.py), the
pipeline for every kind of job ([`jobs/README.md`](../jobs/README.md)); verification is one workload of it
([`projects/java-proof-workflow/workloads/verification.py`](../projects/java-proof-workflow/workloads/verification.py)). The commands below use it.
[`pipeline.py`](pipeline.py) here is the same command under the name it always had: committed jobs and older pages
use that name, and it keeps working.

Where to read what: an operator reads every job's state and the reason for it with `view`, and the collected
results with `report` (which leaves out a job with no receipt). An investigator reads a verdict in the job's
result and, for an example, in the per-claim receipt it names ([`jobs/README.md`, *The state of every job*](../jobs/README.md#the-state-of-every-job-and-its-reason);
[reading results](#reading-results)). What is still open in the pipeline's reporting is listed in [the jobs
campaign's results](../llm-dlc/loops/in-the-loop-generic-jobs-pipeline-brief-results.md#where-the-work-stands).

```bash
python3 jobs/pipeline.py submit ...      # write verification/jobs/ID.json
python3 jobs/pipeline.py submit --manifest FILE   # a batch: one job a row, and the rows' map in verification/batches/
python3 jobs/pipeline.py batch NAME      # a batch row by row; wait --batch NAME blocks until every row is settled, or returns `held` (exit 5)
python3 jobs/pipeline.py resolve         # write a resolution job for each readiness request nothing answers (the watcher's)
python3 jobs/pipeline.py status          # the queue
python3 jobs/pipeline.py view            # every job's state and its reason, as data (itl-job-lifecycle/v1)
python3 jobs/pipeline.py run             # run what is pending and what is committed meanwhile, then stop
python3 jobs/pipeline.py nudge           # ask an active runner to rescan the queue
python3 jobs/pipeline.py drain --reason "..."   # stop admitting new jobs for the repository; running ones finish
python3 jobs/pipeline.py admit           # the inverse: admit jobs again
python3 jobs/pipeline.py wait            # block until a job has finished, or no runner is at work (--json: as data)
python3 jobs/pipeline.py prioritize ID --priority 10 --reason "..."   # move jobs up the queue
python3 jobs/pipeline.py run --min-priority 10   # run only the jobs at that priority or above
python3 jobs/pipeline.py collect         # bring finished results into the repo (--json: as data)
python3 jobs/pipeline.py report          # Markdown digest; --format json for agents
python3 jobs/pipeline.py resubmit ID --memory 8G
python3 jobs/pipeline.py resubmit ID --drop resources.disk   # the same work without a word the runner at work cannot read
python3 jobs/pipeline.py format          # the job format level this checkout's code reads, and the digest of that code
python3 jobs/pipeline.py validate        # check job and result files against their schemas
python3 jobs/pipeline.py prune --why     # remove kept work directories whose originals are verified, and say why the rest stay
python3 jobs/pipeline.py prune --dry-run # name what a prune would remove, with its size and the rule, and remove nothing
python3 jobs/pipeline.py recover         # seal what a killed runner or a failed capture left unsealed
python3 jobs/audit.py                            # reconcile specifications, receipts, indexes and the runner's state (read-only)
```

Tests: `python3 verification/test_pipeline.py` (about 30 s; the systemd tests run where `systemd-run --user` works).

## Layout

| Path | What it is | Written by |
|---|---|---|
| [`README.md`](README.md) | this page: the lifecycle, [submitting a job](#for-agents-making-changes-submitting-a-job), [managing the pipeline](#for-the-agent-managing-the-pipeline), [reading results](#reading-results), [the runner's resources](#running-resources-isolation-configuration), [other backends](#backends-other-machines-and-the-cloud) | |
| [`pipeline.py`](pipeline.py) | the entry point of before 2026-11-27: it runs [`jobs/pipeline.py`](../jobs/pipeline.py), which has every command (`submit`, `status`, `run`, `prioritize`, `collect`, `report`, `resubmit`, `validate`, `prune`, `recover`); [`test_pipeline.py`](test_pipeline.py) tests it through this path | |
| [`/run-verification`](../.claude/skills/run-verification/SKILL.md) | the procedure of the agent that manages the pipeline, as a skill, for a session with no run's watcher keeping the queue | |
| [`capture.py`](capture.py) | hands each run's originals to the private archive before they are cut or removed (see [Originals](#originals-the-whole-logs-and-outputs)); [`test_capture.py`](test_capture.py) tests it | |
| [`layout.py`](layout.py) | where a job and its result are kept, by id: flat, or under the day the job was submitted (see [Two layouts](#two-layouts-flat-and-by-day)); every reader goes through it; [`test_layout.py`](test_layout.py) tests it | |
| [`schema/job.schema.json`](schema/job.schema.json) | the job format | |
| [`schema/result.schema.json`](schema/result.schema.json) | the result format | |
| `jobs/ID.json` | one job, committed with the change it verifies | the submitting agent, with `submit` |
| `results/ID/result.json` | what happened: status, summary, attention, every step's exit, time, memory and verdict lines, the environment | `collect` |
| `results/ID/logs/` | each step's console output, whole if under 2 MB, else its head and tail | `collect` |
| `results/ID/changes.diff` | the job's outputs against its commit; over 1 MiB, the most a commit takes, it is kept gzipped as `changes.diff.gz`, or as `changes.stat`, the files it changes, when that is still over (`collected.changesDiff` says which) | `collect` |
| `results/ID/outputs/` | outputs that were not applied: the job did not pass, or the file changed since | `collect` |
| `results/index.json` | one line per result kept flat, newest first, and under `shards` the days that have an index of their own (`results/YYYY/MM/DD/index.json`, the same lines for that day's results) | `collect` |
| [`findings.md`](findings.md) | what the runs found that needs a person, and the decisions taken, open first, each with what closes it | the managing agent, by hand |
| [`review-candidates.md`](review-candidates.md), `review-candidates.json` | what the Proof Workflow's reviews found beyond each pull request's own question (a claim registered as a remaining defect, a fix side that did not bear out its prediction, a question for the maintainers), regression candidates on a merged revision first; and what was decided about each. The page is generated and never edited; `python3 factory upstream` says what is worth telling. The older investigations are in VF-065 of `findings.md` | a landing, from the reviews and from each case's `judgments.json` |
| [`noticed/`](noticed/README.md) | what somebody noticed in a project beside every claim, where no case has the JARs that show it: one folder for each project, with its answers, programs and release checks | the session that noticed it |
| `priorities.json` | the queue's priorities by job id, each with its reason, over the jobs' own | `prioritize`, committed |
| [`pipeline.toml`](pipeline.toml) | the runner's defaults; `~/.config/in-the-loop/pipeline.local.toml` overrides them for the machine, and `pipeline.local.toml` (not committed) for one checkout | |
| `.state/` (not committed) | the runner's claims, each attempt's record and folders (`attempts/ID/NNN-TOKEN/`: the whole logs, the outputs, the work directory), results not yet collected, the jvmcontract cache, what a runner at work decided about each job it has not started (`scheduling.json`), and what the last collect did (`last-collect.json`) | `run`, `collect` |
| `readiness/KEY.json`, `readiness/receipts/KEY.json` | a readiness request's operation, committed with the job that asks for it, and the receipt its resolution job brings back ([`jobs/README.md`](../jobs/README.md#setup-a-running-case-asks-for)). A [withheld receipt](../jobs/README.md#gradle-readiness-with-and-without-a-door) stays under `outputs/` beside the resolution job's `result.json` | `submit --needs-readiness`, a resolution job |
| `batches/NAME.json` | a batch's map: each row of its manifest with the job it is now and the jobs it was ([`jobs/README.md`](../jobs/README.md#a-batch-from-a-manifest)), committed with the batch's jobs | `submit --manifest`, `resubmit` |
| [`scripts.md`](scripts.md), `scripts.json` | scripts under this folder, their classes and a sample of their callers. [Check one script at a local commit](../jobs/README.md#find-a-scripts-callers-at-one-commit) before moving it. | `python3 jobs/script_inventory.py --write` |
| `example-targets-runtime/` | historical outputs of the 2026-11-14 example-targets runtime jobs (`calibration/`, `mutant/`, `upstream/`), moved here from the repository root (`runtime-calibration/`, `runtime-mutant/`, `runtime-upstream/`; VF-125) | moved from root |
| [`../jobs/`](../jobs/README.md) | the pipeline's shared code: the attempt records ([`attempts.py`](../jobs/attempts.py)), the record readers and the reconciliation ([`audit.py`](../jobs/audit.py)) | |

A job is *pending* while it is committed and has no result, *running* while a runner holds its claim, *finished* when
its result is in `.state/results/`, and *collected* once its result is in `results/`. A pending job that will not
start as things are says why, in `status` and in `view`: [`jobs/README.md`](../jobs/README.md#the-state-of-every-job-and-its-reason)
has the states. A job file that is not
committed yet is not run: the runner reads jobs from the latest commit (jj's `@-`), never from the working copy. It
also reads them from `@-` in every other jj workspace of the repository, so a job committed on a branch that another
workspace works on (a stream of a feature loop run in parallel) runs at its own commit without being merged first. Its
result is collected here, in the runner's workspace, and reaches that branch when the branches are merged.
If [claim ownership is uncertain](../jobs/README.md#when-a-runner-disappears), the claim stays.
If [a staging workspace cannot be read](../jobs/README.md#when-a-staging-workspace-cannot-be-read),
the view names it and the runner holds possible duplicate work.

For the checker produced by several briefs, [wait for their domain landings](../jobs/README.md#wait-for-the-checker-built-by-several-briefs).
Priority alone controls scheduling. Delaying an ordinary job leaves it on its original source commit.

### Two layouts: flat, and by day

Every job until 2026-11-22 is kept flat, `jobs/ID.json` and `results/ID/`: about a thousand entries in each folder by
2026-11-21, a few hundred more a day, against the 3,000 a forge recommends as a folder's width. A job can instead be
kept under the UTC day it was submitted, which its id begins with: `jobs/YYYY/MM/DD/ID.json` and
`results/YYYY/MM/DD/ID/`, with one overflow folder, `undated/`, for an id that begins with no date.

- **Nothing moves.** A job is written once. The runner tests the commit that last touched a job's file when the job
  names no revision, so moving a pending job would change the code it tests; and the flat paths are linked from
  commits, findings and notes. A result goes beside its job: flat for a flat job, in the shard for a sharded one.
- **Readers take both**, through [`layout.py`](layout.py) and nothing else: `pipeline.py` (the queue, `status`,
  `collect`, `commit-paths`, `report`, `resubmit`, `prioritize`, `validate`, results recorded on other heads), the
  loops' statistics in `sync.py`, the test cost inventory, the conductor and the brief's watcher, example acceptance
  and claim history, the capture of originals, and a promotion's inventory. `results/index.json` lists the results kept flat and names, under `shards`, each day
  that has results; a day's own `index.json` lists those, so the first file stops growing once new jobs go by day
  and is then the complete index of everything collected before the switch. Every line gives its result's path
  under `results/`.
- **A receipt is held to a size.** `result.json` lists every output file with its digest, and the readers that
  verify kept outputs against it need every row, so the list is not cut. Six results of November 2026 listed 3,000
  to 5,900 files each (1.5 to 2.9 MB a receipt), from jobs that wrote two files a case; such a producer packs its
  cases now ([`examples/approaches.md`](../examples/approaches.md)). `sync.py check` warns about a result submitted
  since 2026-11-22 whose `result.json` is over 256 KiB (`layout.heavy_receipts`), naming the job. The complete
  inventory of what a job wrote is in the private archive whatever the receipt holds
  (`python3 llm-dlc/tools/artifacts.py list --job ID`).
- **One id, two records.** Identical copies resolve to the flat one, always. Copies that differ are a problem
  `pipeline.py validate` names, and readers still get the flat one.
- **Where new jobs go** is `WRITE` in `layout.py`: `"shards"` since 2026-11-22, when the user switched it on (the
  folders had passed GitHub's 1,000-entry listing); jobs written before then stay flat. `VERIFY_LAYOUT=flat` gives
  the old layout for one command. The pipeline's own tests hold in either layout. A sharded job's `$schema` and its result's are written
  relative to their own depth.
- **Not through the resolver:** the scripts under `lib/benchmark/external-upgrades/` name particular results of
  November 2026 by their flat paths, which stay where they are.

## For agents making changes: submitting a job

Queue proof and model-checking work, and other work exceeding one minute or 1 GB.
This includes `build.py` on B9, B11 and D1 examples, an app’s `verify.sh` and
`jvmcontract prove`, `equivalence` or `tlc`. Compile, run changed unit and tool tests
and perform the [default run when due](../CLAUDE.md#tests) inline.
`jvmcontract tla` only generates a model. A TLC run on that model needs a job or a capped probe.

A probe investigates one claim to see where the checker stops or whether a change helps.
Run at most one at a time. Enforce the time, memory and kill-order limits with
`systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 choom -n 500 -- timeout 300 COMMAND`.
Do not tune a larger run to fit the cap. The tool tier retains its own 1 GB limit.

For a changed proof test, check [the tier and single-test exception](../CLAUDE.md#tests).
Choose a [numbered example](#queue-a-numbered-example) or
[a command that must run tests](#queue-a-test-command). [Describe the job](#describe-the-job) and [estimate resources](#estimate-resources)
so the person reading its result knows what counts as a pass.

Preview with `submit --dry-run`. Omit `--dry-run` to write a job. Commit the written job with the change.
End the summary with `(verification pending)` within 72 characters. In the body give the actual job ID,
the checks completed and what remains open. Carry on while the watcher or pipeline manager runs it.
Check `python3 jobs/pipeline.py status ID` before waiting or resubmitting.
Read the collected [result](#reading-results) with `python3 jobs/pipeline.py report ID`.

### Queue a numbered example

Inspect `python3 examples/tools/build.py --plan ID` first. The ordinary job takes its step, outputs,
requirements and approach from that plan, including optional tools. For a target with several tasks,
[select the task](../examples/README.md#reopen-a-target-task) and pass `--task T` to both commands.
For [example 146](../examples/146-a-timeout-rule-folded-as-dead-code-in-a-refactor-is-checked-as-built/example.json)
the change affects an election timeout.

```sh
python3 jobs/pipeline.py submit --dry-run --example 146 \
  --title "Check the election timeout refactor in example 146" \
  --description "Derive the role machine contract from the patched classes. Check the unexpected contract change and the Raft election model violation of LeadersNeverCampaign." \
  --capability jvmcontract:tlc --cpus 2 --memory 2G --duration 10m
```

An unintended contract change can itself produce a violation. Check the
[derived operators and the TLC result](../examples/README.md#model-checks-and-coverage)
separately before reporting both. [Commit the job with the change](#for-agents-making-changes-submitting-a-job).

### Queue a test command

For builds, tests, setup and measurements use [`--purpose`](../jobs/README.md#a-job-of-the-second-format).
Declare the outputs you need and the minimum tests that must execute.
Use [the verification workload](../projects/java-proof-workflow/workloads/verification.py) for TLC. It recognizes the
configured tools JAR even when there is no `tlc` executable on the runner’s path.
Both [Rust integration tests for TLC](../lib/tests/integration.rs) are ignored by default.
Without `--ignored`, a filter can select zero runnable tests and Cargo can still exit successfully.
Keep `--requires cargo` even if a script launches the test. The [runner](../jobs/README.md) checks the Rust
toolchain and gives an ordinary isolated step a private Cargo home with read-only public downloads.
The offline test below needs the locked crates on the runner, a JDK and the configured TLC jar.

```sh
python3 jobs/pipeline.py submit --dry-run --purpose test --workload verification \
  --title "Run both TLC integration tests" \
  --description "Check the Box Office model and the TwoPhaseCommit temporal properties. The timeout mutation should violate EveryParticipantDecides." \
  --capability jvmcontract:tlc --capability tlc:liveness --requires tlc --requires java --requires cargo \
  --cwd lib --phase test --tests 2 --step "TLC integration tests" \
  "env -u JVMCONTRACT_SKIP_MISSING_TOOLS cargo test --locked --offline --release --test integration -- --ignored tlc_checks_" \
  --cpus 2 --memory 2G --duration 6m
```

Inspect the step and its test count in the preview. [Commit the job with the change](#for-agents-making-changes-submitting-a-job).

### Describe the job

A job records the session that submitted it (the one Claude Code runs `submit` in, unless `--session` names another),
and the run that session works in (`submitted.run`, read from the loop's systemd scope; absent outside a run).

Write for someone who will read the result without your session.

- `--title` says what is verified, in one line. `--description` says what the change was, what the job checks, and
  anything a reader would otherwise have to rediscover: the configuration that is known to be slow, the verdict that
  would be surprising.
- `--expected` says what a pass looks like, if `--example` doesn't already: "verified; about 600,000 states under
  the delayed configuration", "exits 0; 71 tests pass". A step that is meant to find a violation can expect its
  tool's failure code with `--expect-exit`.
- `--capability` names what the job exercises, so that results can be read and estimates calibrated per capability:
  the approach (B8, B9, B10, B11, D1; `--example` adds it), the `jvmcontract` command (`jvmcontract:prove`,
  `jvmcontract:equivalence`, `jvmcontract:tlc`, ...), and a feature if there is one (`tlc:liveness`,
  `tlc:coverage`, `jbmc:arrays`, `jbmc:strings`).
- `--link` adds what the job is about: `example:104`, `path:lib/src/tla.rs`, `job:ID`.
- For an example-specific proof driver that uses the ordinary planner's default input length, add
  `--link claim:KEY` with the source claim key from `build.py --plan NNN --task T`. This binds the
  default before the job runs. The acceptance check verifies the job hash and recomputes the key.
  A driver with a different semantic bound needs that bound in the frozen claim.
- `--task T`, with one `--example` of a real-world example with a target sidecar, queues one of its tasks: the job
  runs `build.py NNN --task T`, from the same plan `build.py --plan NNN --task T` prints, and a task whose plan is not
  executable is refused rather than queued.
- One job per thing a reader would want to know separately. Two examples that can fail independently are two jobs;
  four configurations of one example are one.

### Estimate resources

The runner shares its budget according to the estimates, caps each job at its
memory limit (1.5 times the estimate unless you give `--memory-limit`), and the result reports what was used next to
what was estimated. A job's timeout (4 times the duration, at least 5 minutes, unless you give `--timeout`) is where the
runner starts looking for a hang, not a deadline: past it, a step is stopped only once it has stalled, using under 1%
of a CPU and writing no output for the runner's `stall_window` (10 minutes by default). A step still working is left
to finish, and its result says it overran, since a long run is information about the change and about the machine.
Only the runner's `max_timeout` stops a step that is still working. Start from these, then from `report`'s calibration table. Anything that runs a JVM (TLC, the Box Office
Gradle build) wants 2 CPUs: with 1, its garbage collector and compiler threads are held back by the quota, and the
result says so. Measured here: examples 052 (B11) and 076 (D1) each peaked at about 125 MB, in 36 s and 12 s.

| Work | CPUs | Memory | Duration |
|---|---|---|---|
| B8 or B10 example (`jvmcontract verify`) | 1 | 1G | 1m |
| B9 or B11 example, a small proof (JBMC) | 1 | 1G | 1m |
| a JBMC proof over arrays or strings | 1 | 3G | 10m to 30m; it may run out at the 3 GB a proof gets by default |
| D1 example, up to about 100,000 states | 2 | 1G | 1m |
| D1 example, about a million states, or liveness | 2 | 2G to 3G | 10m to 30m |
| the proof tier, `test_costs.py run --tier proof` (see `lib/README.md`) | 4 | 8G | 1h30m |
| one proof-tier test, by its row in `lib/tests/costs.json` | 1 | 2G | its recorded time: heap's up to about an hour |
| a jvmcontract build, when `lib/` changed | counted by the runner, not by you | | |

A job that asks for more memory than a runner allows (its `job_memory_max`, from the machine's settings below; the
committed default, 4 GB, is a laptop's) is deferred, not run: it waits for a bigger machine. Say so in the description
if you know. `submit` names the settings it judged by, and says so when they were the committed defaults alone.

**The default test run is not a job.** It runs inline, in the session that needs its answer (CLAUDE.md, Tests;
[`lib/README.md`](../lib/README.md#tests)), and a passed run is recorded for the push's gate
(`lib/tools/default_run.py`). From 2026-11-16 to 2026-11-17 it was queued here as a job nobody waited for; the jobs
and results of that time stay as records.

## For the agent managing the pipeline

The procedure is in the [`/run-verification` skill](../.claude/skills/run-verification/SKILL.md). In short: `status`,
then `run` (in the background, or `--watch`), then `collect`, `report`, triage what needs attention, and commit the
results with `sync.py commit --only $(pipeline.py commit-paths)`, which takes its own files and leaves another session's uncommitted (`commit-paths --findings` when you wrote in `findings.md` yourself: no collect writes that page, so it is named only when asked). Whatever needs a person (a verdict against a change,
a submitter's error, a decision that changes what the results mean) goes into [`findings.md`](findings.md), which
keeps it after the session ends; an entry is closed only by the check it names.

While a run is under way its watcher keeps the queue itself: at each look `single_run.py wait` collects and commits what is back and starts the runner when jobs wait (see [`llm-dlc/README.md`](../llm-dlc/README.md#unattended-loops)). Until 2026-11-27 a loop of its own, `verification-loop.sh`, started a fresh session on Sonnet running the skill whenever there was work; it is retired ([`llm-dlc/retired.md`](../llm-dlc/retired.md#verification-loop)).

**Who learns of a new job, and when.** A runner can find a job even if nobody announced it.

- The [direct commit path](../factory/older/sync_commands/commit.py) tries `pipeline.py nudge --rev COMMIT`
  when `verification/jobs/` or `verification/priorities.json` changed. A merge announces each job new
  to its first parent's line once. With a [configured writer](../factory/landing/writer_commit.py),
  `sync.py commit` returns before the direct nudge.
- The [queue keeper](../factory/briefs/queue_keeping.py) can nudge an active runner for waiting work.
  Without a revision, the nudge records announcements for the latest commit here. That commit can
  have changed since the job arrived. The [timing record](../jobs/README.md#what-its-result-says)
  then may have no announcement for that job.
- A nudge touches a file in the state directory. **It starts no runner.** When none is at work,
  the watcher can start one on its next look at the queue, or a person can run `pipeline.py run`.
- A scoped commit temporarily sets other files aside in jj. The queue waits for a job in those files to receive
  its own commit. This also applies to a job that names a source revision explicitly.
- **A runner at work takes the job into its run.** `run` reads the queue at its start, at once after a nudge, and
  every `poll_seconds` (30) besides, and starts each new job beside the ones running, as the budget allows. It ends
  when nothing runs and nothing is queued, after one last look (`--watch` keeps it going).
- **Each result is collected as it comes.** The agent managing a run waits with `pipeline.py wait`, which returns
  when a job has finished, and collects, triages and commits that result while the others run. A short job's
  result is not held back behind a long one.

The intervals cover changes that reached the line without a nudge and nudges in another state directory.

**Stopping admission: `drain`, and `admit`.** `python3 jobs/pipeline.py drain --reason "..."` stops the admission
of new jobs for the whole repository and lets the running ones finish: nothing is cancelled, and results are
collected as always. `python3 jobs/pipeline.py admit` is its inverse. It is the lever for committed jobs: stopping
an agent leaves the jobs it committed in the queue, and until 2026-12-03 the only way to keep a wave from
starting was to keep any runner from starting (VF-097 item 1).

- `drain` writes one mark (`itl-job-drain/v1`: since when, the reason, and who asked: the process, the user, and
  an agent's session and run) in the store that every workspace of the repository shares, beside the runner's
  lock (`verification-drain.json`); in a plain git checkout, in `.state/drain.json`. The repository's runner
  reads it at each pass, whichever workspace it runs in or the command was given in.
- While the mark is there a job that would start is `deferred`, with the reason `admission is stopped: draining
  since T (REASON)`; a job that is invalid, blocked or waiting keeps its own state. A plain `run` ends once what
  was running has finished, naming each job it left; `run --watch` stays and admits again after `admit`.
- `status` and `view` say so (`view`: a top-level `drain`, null when admission is open). Asked twice, `drain`
  leaves the first mark as it is; `admit` with no mark says that nothing was stopped. `--json` gives either as data.
- Any agent may run both. Neither stops a job, changes the queue or touches a result.

## Originals: the whole logs and outputs

The files in `results/` are cut to fit a commit: a log over 2 MB is its head and tail, a diff over 1 MiB a summary,
a passed job's work directory is deleted, and a rerun of a job replaces what the last run left. Before any of that
happens, [`capture.py`](capture.py) seals the originals into the private archive
([`llm-dlc/tools/artifacts.py`](../llm-dlc/tools/artifacts.py); the contract is in
[the specification](../llm-dlc/specification.md#original-outputs)):

| When | What is sealed | Kind |
|---|---|---|
| the steps have ended, before the logs are cut | every step's whole log | `job-logs` |
| | the outputs the job produced or changed, with the declared ones that never materialized and the ones it deleted | `job-outputs` |
| | the whole `changes.diff` | `job-diff` |
| | for a job that did not pass: what its work directory holds beyond its commit (files identical to the commit are left out) | `job-workdir` |
| the runner has written `result.json` | that file, before `collect` rewrites it | `job-result` |
| `collect` is about to replace a result collected earlier | the earlier one | `job-result` |
| `collect` meets a result staged by a runner that sealed nothing | the staged files, and the whole logs if its run directory is still there | `job-result` and the above |
| `collect` has written the collected `result.json` | that file, with its conflicts | `job-result` |
| a runner starts, or `recover` is run, and an attempt is on record that never finished (its runner was killed) or whose capture failed | that attempt's logs, outputs, diff and work directory, where they are; `partial` for one that never finished | as above |
| the same, and a staged result was set aside unsealed, or a run directory of before 2026-11-27 holds an attempt nobody sealed | the folder as it is, as `partial` | `job-result`, and the above |

Each run of a job is an *attempt*, numbered from 1 on this machine, and `result.json` names the attempt and the
occurrences under `originals`. To read them: `python3 llm-dlc/tools/artifacts.py list --job ID --include-attempts`,
then `fetch OCCURRENCE --to DIR`, which lays the files out under `DIR/verification/results/ID/` and verifies every
byte. An occurrence is `pending` until the uploader (`artifacts.py upload`) has verified it in the store.

This is a shadow of the pipeline, not a step of it: `results/` holds what it held before, and a capture that fails
(a full disk, a damaged journal) fails no job and no collect. It is said on stderr and in `.state/capture.log`, the
result then has no `originals`, and `collect` moves a staged result that nothing sealed to `.state/uncaptured/`
instead of deleting it. `ITL_ORIGINALS_OFF=1` switches capture off; the test runner sets it for every test.

### Attempts: what a rerun keeps, and what may be removed

Every execution of a job is an attempt with a record and folders of its own, made before its first byte is
written, whether or not the archive answers ([`jobs/attempts.py`](../jobs/attempts.py)):

```
.state/attempts/ID/NNN-TOKEN/
    attempt.json    who ran it, when, at which commit; how it ended; where its originals stand; what was released
    result.json     the result as the runner wrote it
    run/            the whole logs, the outputs it produced, the diff
    work/           the export of the commit that its steps ran in
```

- **A rerun clears nothing.** Until 2026-11-27 every run of a job wrote into `.state/runs/ID` and `.state/work/ID`,
  and a rerun cleared them after asking the archive to keep what was there. When the archive could not (a full
  spool), the earlier attempt's bytes went with the folder. The result names its attempt (`attempt.id`,
  `attempt.number`, and the attempts before it under `attempt.previous`).
- **`capture` in the record** says where the attempt's originals stand: `sealed`, `off` (nothing captures here),
  `failed` with the reason, or `recovered`. An attempt whose runner died is `interrupted`.
- **`recover`** seals what nothing sealed: an interrupted attempt, one whose capture failed, a staged result set
  aside, a run directory of before attempts had folders. It seals each where it is and removes nothing. A runner
  does it when it starts. `recover --kept-outputs` also seals the outputs that receipts say were kept and that
  this working copy holds while no commit does (VF-080). Until it succeeds, `python3 jobs/audit.py` lists each
  such attempt as a gap.
- **`prune`** removes a work directory only when all of this holds, and `prune --why` says which did not:
  1. the job's result is collected, and the collected receipt is of this attempt or of a later one;
  2. the original sealed from *this* attempt's work directory, and the attempt's other originals, are
     `remote_verified` in the store, recorded for this job and this attempt;
  3. the folder is still what was sealed: its entries' names, sizes and times are the ones recorded then.

  One original is excused from rule 2 (VF-097 item 2, since 2026-12-03): the outputs of a job that never wrote
  them. The archive records such an original as `missing_input`, and no transfer ever changes that, so the attempt
  used to stay for ever (seven failures of about 2.1 GB each were deleted by hand on 2026-12-01). Such an attempt
  now goes when the job's result is committed (its `result.json` is in the tree of the latest commit, not only in
  the working copy) and a committed job supersedes the job, directly or through another. Every other rule still
  holds for it: the work directory's own original and the attempt's other originals must be `remote_verified`,
  and the folder must be what was sealed. When one of the two conditions is missing, `prune --why` says which.
  `prune --dry-run` lists each attempt it would remove with its size and, for one released this way, the rule
  (`outputs-never-captured: result committed at REV, superseded by JOB`); `--json` gives the same as `why` on
  each `removed` row, null for the ordinary case.

  A passed job's work directory is not an original (the logs, the outputs and the diff are what is kept of it) and
  goes when the job ends, unless `keep_workdirs = "always"`. An attempt that ran while nothing captured originals
  is in no archive, and goes only with `prune --unarchived`. `collect` prunes when it is done, and the brief
  queue's cleanup between two briefs is this same command. Before 2026-11-27 the question was whether the job's
  *latest captured* work directory was verified, which is an earlier attempt's when a later one's capture failed.
- **A work directory of before attempts had folders** (`.state/work/ID`) goes by the same rule, tied to the
  receipt's attempt by the seal its run directory carries (`.state/runs/ID/.captured`): without that seal, or with
  another attempt's, it stays.
- **A collect that was stopped** is finished by the next one. A result whose collected form is already in the
  tree, from the same staged bytes (`collected.staged`), is not written again: the tree keeps what it has, so a
  result that was committed meanwhile is published once.

## Reading results

Read `status`, `summary` and `operationalReasons` first. The report lists actionable receipts first, including a
passed job whose collection hook still needs attention. It retains resource notes with passes and identifies the
passing successor of a cleared incident. The JSON projection gives each observation its job, source, reason,
last observation time and level. A named job awaiting collection appears under `withoutLocalReceipt`.
`status JOB` shows the same operational reasons for a live job.
Filters: `--status failed`, `--capability D1`, `--since 2026-11-02T00:00`, or job ids.

| Status | Meaning | What to do |
|---|---|---|
| `passed` | every step exited as expected | check `attention`; if empty, nothing |
| `failed` | a step's exit was not the expected one: usually the verifier found a problem (a refuted property, an example whose verdict differs from its expectation), sometimes a wrong command | read the step's `tail` and log; tell whoever owns the change |
| `timeout` | a step hit its timeout and gave no verdict | `resubmit` with a longer `--duration` or `--timeout`, or smaller bounds |
| `out-of-memory` | the kernel killed a step at its memory limit, so no verdict; or the machine ran short and the runner stopped the job a second time (`memoryStop`), or the kernel killed it under its own limit when the machine ran out (`limitOoms` 0): `attention` says which | at its own limit: `resubmit` with more `--memory`; if more than a runner allows, it waits for a bigger machine. For the machine's memory: regroup (fewer workers, a higher `--memory` estimate so fewer run beside it, or a smaller job), not a plain rerun |
| `error` | the pipeline could not run the job: a missing tool, a failed jvmcontract build, an export that failed | fix the cause; this is never a verdict |
| `cancelled` | the runner was stopped while the job ran, or stopped the job once because the machine fell under its memory floor (`memoryStop`) | nothing: the next `run` runs it again when there is room, and `collect` leaves it out unless named |

`attention` explains, in words, whatever a reader should look at, including in a pass: JBMC printing `VERIFICATION
ERROR` (no verdict), a log that mentions running out of memory, a process killed at the limit, an estimate off by
more than half, outputs not applied. A pass with nothing in `attention` is clean.

Each step also carries `signals`: the verdict lines lifted out of its log with their line numbers (JBMC's
`VERIFICATION SUCCESSFUL`, `FAILED` and `ERROR`; TLC's "No error has been found", violated invariants and
properties, deadlocks and state counts; jvmcontract's ✓, ✗ and ⚠ lines; build.py's "as expected", "EXPECTED" and `not-executed`, and a target task's "as expected" and "NOT AS EXPECTED";
`cargo test` totals; out-of-memory lines), counted in `signalCounts`. Only `VERIFICATION SUCCESSFUL` from JBMC is a
proof, as everywhere in this repo: an exit of 0 with `jbmc:no-verdict` is not one.

The environment (host, CPU, memory, Java, JBMC, TLC, cargo and rustc versions), the commit, the limits, and the
jvmcontract build (by the tree id of `lib/`) are recorded, so a result can be compared with one from another machine.
A result records its machine under the runner's `machine_name` (the machine's settings; the hostname when it is
empty). `report` names the machine of every result (that name, architecture, WSL, CPUs) and gives its calibration
table per machine, since a duration measured on one says little about another. Every result collected before
2026-11-06 ran on `FilSurface`, an 8-core aarch64 WSL2 laptop, recorded by its hostname; later ones on `vm-1`, a
28-vCPU x86_64 VM, unless they say otherwise.

## Running: resources, isolation, configuration

The runner reads [`pipeline.toml`](pipeline.toml), then the machine's settings, `~/.config/in-the-loop/pipeline.local.toml`
(`$XDG_CONFIG_HOME` moves it; `$VERIFY_MACHINE_CONFIG` names another file, or none when empty, as every test run
sets it), then this checkout's `pipeline.local.toml` (not committed), then `$VERIFY_CONFIG`, then flags. The
machine's file is the one to keep: a jj workspace beside the default one has no gitignored file of its own, and
before 2026-11-17, when it was only the default workspace's, `submit` in a side workspace judged jobs by the
laptop's defaults (4 GB a job on a machine that allows 24 GB):

```bash
python3 jobs/pipeline.py run --workers 3 --cpus 6 --memory 6G --job-memory-max 4G
```

- `workers`, `cpus`, `memory`: how many jobs at once, and the CPUs and memory shared out among them. A job starts
  when its CPUs and its memory limit fit in what is left, and when the machine has that much memory available. Jobs
  start in order of priority, then submission time; a job waiting for room is not overtaken.
- **Priorities.** A job's own `priority` (`submit --priority`) is fixed when it is committed. To move a job later,
  when work turns out to wait on its result or it was superseded, use `prioritize ID... --priority N --reason TEXT`
  (`--clear` drops the entry, no ids lists them). To hold a job so no runner starts it (even without `--min-priority`
  or when named directly) and no readiness request is resolved for it alone, use `prioritize ID... --hold --reason TEXT`
  (`--clear` or a later `--priority` without `--hold` releases it). It writes `priorities.json`, which overrides the
  job's own priority and is read at the same commit as the jobs, so commit it before running; `status` says when it is
  not committed, and lists the pending jobs in the order they would start, with their priorities. `run --min-priority N`
  runs only the jobs at N or above and leaves the rest pending.
- `max_timeout`, `stall_window`: the hard ceiling on any step, working or not, and how long a step past its timeout
  must be idle and silent to count as hung (see Estimates).
- `job_memory_max`: no job's limit is above it. A bigger job is unschedulable here, and stays pending for a bigger runner.
- `fetch_allow` (default none), `fetch_slots` (default 10), `readiness_dir` (default `~/.cache/in-the-loop/readiness`):
  the URL prefixes a resolution job may fetch from on this runner (with none, a job with a `fetch` step is
  unschedulable here), how many downloads' worth of such jobs run at once, and where prepared bundles and their
  receipts are kept for every checkout of the machine ([`jobs/README.md`](../jobs/README.md#setup-a-running-case-asks-for)).
- `memory_floor` (default 8G, `--memory-floor`, 0 for none): what the machine keeps free for everything that is not
  a job: the watcher, the agents, terminals. No job starts that would take available memory under it. When the machine
  falls under it anyway (an agent's build, a session that grows), the runner stops its newest job at once, then the next
  only if that was not enough. A job stopped this way is `cancelled` and runs again when there is room; stopped a second
  time it is `out-of-memory`, with `memoryStop` saying so, for its submitter to regroup.
- `disk_floor` (default 64G, `--disk-floor`), `disk_recover` (default 96G, `--disk-recover`) and `disk_mode`
  (default `report`, `--disk-mode`; one of `off`, `report`, `enforce`): the free disk the machine keeps, at
  admission only (VF-097 item 1, VF-099; since 2026-12-03). Before a job starts, the runner measures the free
  space of the filesystem its state directory is on and of the one its readiness store is on (the smaller figure
  decides when they are two), and the **outstanding reservations**: for each running job, its reservation less
  what its folders already hold. A job's reservation is its `resources.disk` (`submit --disk 4G`), else `disk`
  under `[defaults]` (2G). The job would be held when free, less outstanding, less its own reservation is under
  `disk_floor`. Once one was held, every job is until free less outstanding is back at `disk_recover`, so that a
  wave does not sit at the floor. What is done about it is the mode's:
  - `report` starts the job all the same and logs the admission it would have deferred, once a job: a line on the
    runner's output (`ID: disk: would have been deferred (report only): ...`) and one JSON line in
    `.state/disk-admissions.jsonl` (`itl-disk-admission/v1`: the free space, the outstanding reservations, the
    job's own, the floor, the target, how many jobs ran, and the decision `would-defer`). This is the trial
    VF-099 asks for before anything is enforced; 64G and 96G are its calibration points for the proof VM.
  - `enforce` defers the job as it does one with no room in memory: its reason in `view` names the figures and
    the recovery target, later jobs wait behind it, and the log's decisions are `deferred` and, when it starts,
    `admitted-after-recovery`. Set it in the machine's settings file once the report-only lines show the floor
    holds what it should.
  - `off` measures nothing.

  No running job is ever stopped for disk, unlike memory. While a job runs, its folders are measured every
  `disk_sample_seconds` (default 15) on a thread of its own: its attempt's folder, and for a resolution job what
  its resolver writes in the readiness store for its keys. The result records it as `disk`: `reservationBytes`,
  `freeAtStartBytes`, `peakBytes` (the highest sample), `endBytes`, `retainedBytes` (the attempt's folder once
  the work directory was released or kept), `samples`, `wouldDefer`. `collect` adds `collected.disk`:
  `resultBytes` (the collected result in the checkout) and `retainedBytes` (the attempt's folder once the
  collect's prune is done). `status` gives one line: free, floor, target, mode, and how many admissions the
  runner at work reported or deferred.
- `job_oom_score_adj` (default 1000): every process of a job starts with it, so should the machine run out all the
  same, the kernel's OOM killer takes a job's process first. An agent's test runs and probes take 500 and everything
  else keeps 0 (the order: [llm-dlc/operating-notes.md](../llm-dlc/operating-notes.md#the-kill-order-when-memory-runs-out)).
- `isolation`: `systemd` runs each step in a transient user scope with `MemoryMax` (no swap, so the cap is exact),
  `OOMPolicy=continue` (so one killed process does not stop the rest) and `CPUQuota`, and reads its peak memory and
  CPU time from the cgroup. Anything a step leaves running, such as a Gradle daemon, is stopped with its scope.
  `none` enforces timeouts only, and measures the largest process's peak among those the step waited for (a step with no network has a process namespace of its own since 2026-11-28, and a process still running when the step ends, a single-use build daemon say, is ended with it and not in that figure); use it inside a container that is capped
  already. `auto` picks systemd when it works.
- Inside the cap, the runner sets `JVMCONTRACT_JBMC_MEMORY_MB` to the limit less 512 MB, so that JBMC stops with
  "out of memory" instead of being killed, and `JVMCONTRACT_JAVA_OPTS` to a TLC heap of 60% of the limit (Java's
  default is a quarter of the machine, not of the cap). A job's `env` overrides both.
- The runner points `BUILD_CHECKPOINTS` at `.state/checkpoints`, where `examples/tools/build.py` keeps each TLC
  configuration's completed result under the fingerprint of its inputs. A job run again after a timeout or a failure
  then reruns only the configurations that had not completed; a result is reused only on identical inputs, and the
  example's result says which were. `BUILD_CHECKPOINTS=off` in the runner's environment or a job's `env` keeps none.
- A job that requires `jvmcontract` gets one built from `lib/` at the job's commit, cached by the tree id of `lib/`,
  on `PATH` and in `$JVMCONTRACT`, with that tree id in `$JVMCONTRACT_LIB_TREE` (an external target's verifier record
  names the binary's commit and tree from it). The build is recorded as step 0 when it happens.
- The export is a plain tree inside this repository's own (under `.state/work`), so the runner sets
  `GIT_CEILING_DIRECTORIES` to keep git in a job from taking this repository for the job's. Without it, `git apply`
  skipped every file of a git-format patch and exited 0, and an example ran on its unpatched code.
- `link`: paths outside git that jobs need, linked into every export (none by default; the JDK models that once
  lived in a fork under `libs/` now ship with `jvmcontract`).

The committed defaults suit the WSL laptop (8 cores, 9 GB): they leave room for one development session in the
feature loop's scope (3.5 GB by default). Without it, `--memory 7G` is safe there. A bigger machine sets its own budget
in the machine's settings file, with a comment on what it leaves for the loop (`FEATURE_LOOP_MEMORY_MAX`) and the OS.

## Backends: other machines and the cloud

A job is self-contained by design: a commit, a list of bash steps, resources, and the files to bring back. The
runner only needs `git archive` of the commit, the tools the job requires, and somewhere to write the result
directory. To run jobs elsewhere:

- **Another local machine** with this repo: run `pipeline.py run` there with its own budget, then copy its
  `.state/results/ID/` directories into this checkout's `.state/results/` and `collect` here. Claims are per state
  directory, so give each runner a disjoint set of job ids (`run ID ...`) until claims are shared.
- **A cloud backend** would implement the same contract: claim a job, ship the commit's archive and the job's spec,
  run the steps under the job's limits (a container's memory and CPU limits play the systemd scope's part, with
  `isolation = "none"` inside it), and return the result directory, `result.json` in the format of
  [`result.schema.json`](schema/result.schema.json), logs and outputs. Its place in `pipeline.py` is the `backend`
  setting, which accepts only `local` so far, and the `Runner` class, whose `prepare`, `run_steps` and
  `collect_outputs` are the parts a remote runner replaces. Collection, reporting and the job format stay as they are.

## Limits

- A job runs at the commit that committed it, not at the tip. If its outputs changed in the working copy since,
  `collect` does not overwrite them: it keeps them under `outputs/` and says to rerun the job on the newer commit.
- The whole logs stay on the runner, in each attempt's `run/` folder, which nothing cleans up yet. The result says where.
- Claims are local files. Two runners on different machines need disjoint jobs until there is a shared claim store.

### Priority holds and superseded requesters

`prioritize ID --hold --reason TEXT` sets `held: true` (alongside `priority: -1` for older runners) in
`verification/priorities.json`. Held jobs are excluded from `scheduling.selected()` regardless of `--min-priority` or
explicit job IDs, and `lifecycle_view` marks their readiness requests as answered (`unanswered: false`) and suppresses
`sources.asked` even when a held job is `unschedulable` on the current host.

Review on `82f5c8b06949516346ae2e2064ebcecc615a0004` found that `cmd_resolve` dropped `supersededBy` jobs before
checking priority holds: when a sole priority-held requester had a queued replacement that did not need the key,
`resolve KEY --again --source REV` treated the key as an ordinary non-held superseded request and proposed a resolver
wanted only by the held job. `cmd_resolve` now checks whether every original requester in `wantedBy` is priority-held
before filtering superseded entries: a held-only key is skipped even under `--again --source REV`, while a shared
active unheld requester or an ordinary non-held superseded-only key continues to resolve.
