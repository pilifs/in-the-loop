> **Retired (2026-12-23, change `rkwrwmqo`):** this page names `test_coexistence.py`, which is no longer in the repository. See [`llm-dlc/retired.md#one-off-measurements`](../retired.md#one-off-measurements) for what replaced it and the last commit that has it.

# One jobs pipeline: results

The record of the run on [`in-the-loop-generic-jobs-pipeline-brief.md`](in-the-loop-generic-jobs-pipeline-brief.md)
(queue entry `generic-jobs-pipeline`, 2026-11-27; Claude Fable 5.2, session `43b290ac`, in the workspace
`foundation-domain-streams`). It follows the brief's five release gates. Each row says what is in the repository,
with the commit, and what is still open. The operator's page is [`jobs/README.md`](../../jobs/README.md).

## Where the work stands

| Gate | State | What is in the repository |
|---|---|---|
| 1. Protect and measure: the census | done | `jobs/audit.py`, `jobs/records.py`, the frozen census and manifest of `b52a084f5d11` |
| 1. Protect and measure: retention on retry and prune | done | `jobs/attempts.py`; `prune`, `recover` and a collect that can be run again, in `verification/pipeline.py`; the brief queue's cleanup is that `prune` |
| 2. Switch one queue | done | The pipeline is `jobs/pipeline.py`, with `verification/pipeline.py` as its entry point of before; the verification, generic and resolution workloads (`jobs/workloads/`); the second job format, written by `submit --purpose`, run and collected, with a result that keeps execution, fulfillment, each declared output, a step's test evidence and network, the workload's conclusion and scoped timing apart (`jobs/lifecycle.py`, `jobs/evidence.py`); one state with its reason for every job, in a view the keepers read as data (`jobs/scheduling.py`, `view`); a batch from one manifest with its map (`jobs/batch.py`, the 49-row fixture); the pipeline of `b52a084f5d11` tested beside this one, with a rollback while a job is in flight. Not done here: a full watcher cycle on the real queue with the new code, which waits for the line to land (the default checkout's runner is the old pipeline until then) |
| 3. Qualify delayed setup (S48) | done, **with one declared input that is verified by its digest and that no resolution fetched** | Readiness operations, resolution in rounds, bundles and receipts (`jobs/readiness.py`), the scheduler's wait and wake, the watcher's admission, the fetch authorisation and slots, and the synthetic nested fixture with its controls. **S48 passes on prepared inputs alone, 17 of 17 checks**, in job `20261128-024257-replay-s48-s-delayed-setup-as-one-reques` (17m13s): one request, one resolution job, two offline rounds, four WARs read by a fresh offline consumer in an empty home and equal to the committed readbacks, three controls withheld at the fetch stage, an unrelated job finished during the wait. The pass of the third cycle (job `20261128-003144-...`) had read a Maven plugin from `~/.m2/repository` in the runner's home, which a review and a clean sandbox brought out; that repository (770 files the S setup's online job left there) is now a declared read of the operation, copied with the digest of its tree, and it is the one input of the pass that no resolution fetched (see *Gate 3: S48, read again*). Since 2026-11-28, after the landing, the operation names that digest and the folder is read in full against it before the resolution's first round and before a job is handed the bundle: **21 of 21 checks**, job `20261128-134250-replay-s48-s-delayed-setup-as-one-reques` (12m44s), with a fourth control (another digest for that folder) withheld at the base stage. An ordinary Gradle build passes under the same rule, 14 of 14, job `20261128-023123-a-gradle-build-reads-offline-a-library-t` |
| 4. Tune from measurements | measured twice, nothing tuned | Admission is built (`fetch_allow`, `fetch_slots` with ten as the documented starting ceiling, a receipt's fetched and reused bytes and seconds, `timing.byPhase`). Two real measurements (see *Gate 4*): in S48's resolution fetching was 0.2 % of the time, and in S11's, a real Gradle graph of 53 missing modules, 0.1 %; ten failed rounds took 867 s of its 1,028 s. So the ceiling of ten is untested and is not what limits a resolution: the number of rounds is. Nothing is tuned |
| 5. Adopt and verify | done but for what needs a batch, and reviewed | `ARCHITECTURE.md` and the READMEs with each commit, the skills' commands, `CLAUDE.md`'s section on jobs, the inventory of the scripts under `verification/` (100 scripts, nothing removed), a dated update on each finding the brief names. In the fourth cycle three reviewers that had not written the line read it against the brief: 42 findings, 21 fixed in whole or in part by the end of that cycle, the rest listed with their state in *The review of 2026-11-28*. Open: those, and the comparison on the next natural large batch, which needs this line landed (the default checkout's runner is the old pipeline until then) and a batch to run |

**The whole default test run last passed on this line** at `oxqyxotxzysr` (2026-11-28: 101 of 101, cargo's 59 test
binaries and the Python files, in a memory cap of 8G; recorded for tree `9562bc586b6b`), before the fourth
cycle's changes, which ran the tests each change selects (47 of 47 for its first two commits). It was run once, by the
run's agent, because the commits before it had each run only the tests their own change selects, and the
pipeline is shared code whose reach those cannot show. A commit after it changes the tree, so a promotion
still runs its own.

**The line landed on 2026-11-28** (the watcher's landing merge, `develop` at `8fccc17a`), and the pipeline of the
default checkout is this one since. What was done after it, in the default checkout, by the session that had
been the run's agent, with the user:

| What | State |
|---|---|
| The whole default run on the landed line | It failed in one place, 100 of 101: three unit tests of the fourth cycle were not in the cost inventory (`lib/tools/test_tier_lint.py`). Entered, and nothing else of the inventory changed (`uwtnszwqxsry`); the run then passed, **101 of 101** (recorded for tree `08814bbf7975`; one cargo test was flaky and passed on its second run). Later commits change the tree, so a promotion runs its own |
| The sources this machine's runner may fetch from | The user's decision: Maven Central, the Gradle plugin portal, Gradle's distributions and `repo.spring.io`, in the machine's `pipeline.local.toml`. A job that needs another source now asks: no resolution is admitted for it, it waits with the source named, `python3 jobs/pipeline.py sources` lists what is asked for, and `sources allow URL` is a person's command (`rowlvrkvpkys`) |
| VF-080's kept outputs | Sealed: `recover --kept-outputs` found 17 things nothing had sealed and sealed all 17; the archive reports every sealed original verified off the machine |
| Gate 3's unverified input | Verified by its digest, at the user's choice: 21 of 21 (`nxwupnxuttrz`, job `20261128-134250-…`, recorded in `sovkqtzyyxmz`; see *Gate 3: S48, read again*) |
| The review's findings an unattended run could hit | C3, C5, C7 and the rest of R2 fixed, each with a test (`lrwumqxwmvny`), and C6's first fix found not to have worked and put right (`rowlvrkvpkys`); the rows of *The review of 2026-11-28* say how |
| The control on all 47 offline S cases | The user's decision: after the fetch phase the build tool drives, so that it also measures what that phase saves. Then, the same day: the next brief runs a representative sample (six cases from their pins, and the eight measured cases again), and the whole batch is a later run's. Changed again by the user during that run, after its sample: the 47 are that run's gate 4, and the sample is a sample |
| How a build's fetches are paced | The user's decision: a rule of its own, beside the one for an agent's web requests. Every request to a repository outside the machine waits its turn in one queue for the machine, 0.2 s after the last one to that host; a 429 or 503 is asked once more; a resolution that asks outside for more than 1,000 files or 1 GiB warns and is not stopped (`xmqnsyunxpxv`, and [`operating-notes.md`](../operating-notes.md#fetches-of-a-builds-inputs-go-through-one-queue)) |
| A mirror on the machine itself | The user's decision: it needs no permission and no setting, since the allow list is about what the machine asks of others. A folder or a repository on loopback is read by any operation that names it, and a redirect is followed neither from outside into the machine nor from a local mirror to a host that is not allowed (`qlsvxyusmpkr`) |
| A switch that turns outside fetching off | Not built, at the user's decision; the question is kept as [VF-083](../../verification/findings.md) |
| What is left | Taken up by a brief of its own, [`in-the-loop-setup-as-a-tool-brief.md`](in-the-loop-setup-as-a-tool-brief.md), which ran on 2026-11-28: [its results](in-the-loop-setup-as-a-tool-brief-results.md). The fetch phase the build tool drives is built (a repository door), S48 no longer needs the declared folder, setup is a tool (`/run-setup`), and of a sample of fourteen case setups of the S batch (ten distinct cases) thirteen came ready after one fetch run and one offline run each, the fourteenth being withheld (a sample). The batch's 47 offline cases, that run's acceptance test, then ran as one request: 46 came ready after one fetch run and one offline run each, their jobs ending as on 2026-11-27, and S19 is withheld because its test needs the network. What that run left is in its own page. The brief superseded the first draft, [`in-the-loop-build-driven-fetch-brief.md`](in-the-loop-build-driven-fetch-brief.md) |

Read *The review of 2026-11-28* below before relying on a part of this line: it lists what is known to be wrong
in it.

## Decisions taken in the run, with their reasons

1. **Records stay where they are.** Specifications and receipts stay under `verification/jobs` and
   `verification/results`, and `verification/layout.py` stays the one resolver of their paths. Seven tools outside
   the pipeline load that module by its path (the trace sync, the promotion, the machine's inventory, example
   acceptance, the cost inventory, the queue keeper, three benchmark readers). A second root for new records would
   have to be taught to each, and the brief asks that nothing recorded moves. What becomes neutral is the code and
   the entry point (`jobs/`), not the address of a record.
2. **The audit joins by id and reads a revision from git objects alone.** So the audit of a pinned revision says
   the same whatever is checked out, and its fixtures can be held by a test.
3. **The indexes have one implementation.** `collect` writes them with the function the audit recomputes them
   with (`records.index_documents`).

4. **An attempt gets folders of its own, and nothing is reused.** The brief allows a retry "its own directory" or
   a move of the previous bytes to a recovery location. Folders of their own need no move and no second rule: the
   attempt's folder *is* the identifiable place, `recover` seals whatever is unsealed there, and `prune` releases
   it. The record is written before the first output, whether or not the archive answers.
5. **The attempt's number is the archive's when it can be asked.** So `originals.attempt` in a receipt, the
   archive's coordinates and the folder agree. The id carries a token besides, because two checkouts of one
   machine number apart while the archive cannot be asked.
6. **One rule releases a work directory, and one command applies it.** The brief queue's cleanup had a rule of
   its own (every original of the *job* verified), with the fault the brief names. It now calls `prune`.
7. **A stopped collect is finished, not repeated.** The collected receipt records the digest of the staged
   result it came from. A collect that finds it for the staged result it holds writes nothing and only releases.

8. **The second job format is refused by a runner of before the move, by construction.** A job of `itl-job/v2`
   has no top-level `capabilities` (they are `labels.capability`), which the old runner's own check requires, and
   its `schema` is not the one the old schema allows. A runner still at work from the old code therefore says
   "invalid, not run" and leaves the job pending, instead of running a job whose prerequisites or network policy
   it does not know. A test is to run the pinned old command against such a job.
9. **A job's workload is chosen by its format.** Every job of the first format is the verification workload's and
   runs exactly as before. A job of the second names its workload, `generic` when it names none.
10. **Network policy is explicit and enforced where it is declared.** A step declared `network: none` runs in a
    network namespace with a loopback interface alone (bubblewrap), and its result keeps the probe that showed
    it. `unshare -rn` is refused on this machine (AppArmor restricts unprivileged user namespaces) and bubblewrap
    is not; a systemd user scope's `IPAddressDeny` does nothing here. A job of the first format gets the host's
    network, as it always did.
11. **The originating run is read from the loop's scope.** A loop's agent is given nothing of its run by design,
    but everything it starts is in the systemd scope `feature-loop-single-NAME`. `submit` is to read the run's
    name from there, so a job carries its run without a variable an agent could set or lose.

## What is left, in the order planned

Since the landing, what was left became the subject of a brief of its own,
[`in-the-loop-setup-as-a-tool-brief.md`](in-the-loop-setup-as-a-tool-brief.md), which ran on 2026-11-28
([its results](in-the-loop-setup-as-a-tool-brief-results.md) say what of the list below is done; it supersedes the first draft,
[`in-the-loop-build-driven-fetch-brief.md`](in-the-loop-build-driven-fetch-brief.md)). In short, and in order:

1. **A fetch phase the build tool drives**, for graphs that rounds discover too slowly (S11: ten failed rounds
   of thirteen minutes in all) or cannot discover (Maven names one artifact a failure, so S48's plugin closure
   of 282 artifacts is out of reach of rounds, and is a verified copy today): the task run once with the network
   reachable only through a proxy that admits the sources the machine allows, into a staging cache that is then
   verified and published as the bundle, and proved by the same offline run as now. It also closes the open half
   of the fetch restriction (a firewall, and not only the fetcher's own rule).
   **Built on 2026-11-28** as a repository door on loopback, the one thing that answers a task with no other
   network: S48's closure came through it in one fetch run (28 of 28 checks), from a local copy that stands for
   Maven Central.
2. **Setup as a tool**: a `/run-setup` skill backed by jobs, which writes a verified input lock, a readiness
   receipt for each pin and task, and a setup record in fixed sections, for the queue's setup phase and for an
   agent in the middle of its proof work. **Built on 2026-11-28** (`jobs/setup.py`); no setup phase with an
   agent has run on it yet.
3. **A representative sample of the S batch** set up that way from mirrors on this machine (six cases from
   their pins, and the eight measured cases again from the first pass's state). The control on all 47 offline
   cases was to be a later run's (the user's decisions, 2026-11-28): by rounds it is about five hours at four
   jobs at a time, and its memory estimate has to rise (four jobs peaked at 21 GiB). The user then made the 47
   that run's own acceptance test, through the door
   ([its results](in-the-loop-setup-as-a-tool-brief-results.md#gate-4-the-acceptance-test)). **The sample ran on
   2026-11-28:** thirteen of
   the fourteen case setups ready after one fetch run and one offline run each, the fourteenth (released
   inputs) withheld with what it lacks, nothing asked outside the machine; the eight measured cases took 16
   runs of their task where rounds took 60. **The whole batch ran the same day:** 46 of the 47 offline cases ready
   that way, each job ending as its last job of 2026-11-27 did; S19 withheld (its test asks a server on the
   internet); three builds at a time under one job's 24 GiB, 2 h 41 min.
4. **The review's findings on that path**: closed in the setup-as-a-tool run (2026-11-28), each with a test that
   fails before its fix: C6's last part, C9, C14, B13, the open parts of B7, C8 and R7 (the door has its own
   redirect test), and R8 as far as a door changes it. The flaky test of `verification/test_pipeline.py` did not
   show in twenty runs of the file. **Left for a later cleanup brief:** B2, B3, B4, B5, B9, B10, B11, B12, B14,
   R10 and R11 (the reporting and schema findings), and the open parts of B6 (`readable` requires no compared
   output), B16, R5 (a nested `view.walk`) and R9 (batches). C3, C5, C7 and R2 were fixed after the landing.
5. **What only use can show**: a watcher's whole cycle on this code with a real queue, the door against a real
   repository (a small follow-up run the user queues and observes), and the comparison on the next natural
   large batch (gate 5).

## The review of 2026-11-28: what three fresh readers found

At the start of the run's fourth cycle the line was read by three reviewers that had not written it (subagents of
the run's agent, each given the brief and the code, not this page's conclusions): one held every sentence of the
brief against the code and its tests, one read the pipeline's core for defects, one read readiness, batches and
the audit. Between them, 42 findings. Each is listed here with what became of it; **fixed** names the commit, and
**open** is work for whoever continues, in the order given. None was dismissed.

**Conformance with the brief** (the brief's line in brackets).

| # | Finding | State |
|---|---|---|
| B1 | [65] The offline proof was not a clean worker: the runner's whole home (`~/.m2`, `~/.gradle`) was readable and writable in a resolution's rounds and in the consumer's steps, and a job with a readiness need could have a step with the host's network. This page had said no mutable cache was inherited | **fixed** `typnwnxwvrnt`: `sandbox.alone` (empty home and `/tmp`, declared `reads`), the fixtures fail when a non-input is readable, such a job has no network in any step |
| B2 | [51, 79] Cost: nothing names model spend or links it to `submitted.run`; no aggregate gives elapsed beside per-attempt work; `timing.queueWait` lumps the wait for a prerequisite with the wait for room; `cpuSeconds` and peak memory are bare nulls with no state | open |
| B3 | [43, 93] `report` is still built from receipts: it shows no `execution`, `fulfillment`, `conclusion` or `purpose`, and omits a job that never ran (a blocked row is in `batch` and `view`, not in `report`) | open |
| B4 | [50, 79] `collected` means "in the working copy": nothing says whether a receipt is committed, or published to a remote | open |
| B5 | [50, 54] Archive metadata: the audit hard-codes the archive as unavailable, manifest rows carry no occurrence, `verify` is git-only, and the view says `sealed` for any receipt with `originals` without a verified state | open |
| B6 | [62] `level` was validated, keyed and copied, and never used: `tests-run` was granted to a task that ran no test, which is VF-070's own fault | **fixed** `typnwnxwvrnt` for `tests-run` (evidence of executed tests, or `tests-not-shown`). Open: `readable` does not require a compared output, and `describes` is free-form |
| B7 | [60, 64] Discovery: a Gradle plugin missing by its id and a wrapper's own download name nothing (`undiagnosed`); a classifier's or non-JAR artifact ended `no-progress`; a file with no `.sha1` was reported `absent` and a JAR in that case silently dropped | **fixed** `typnwnxwvrnt`: a plugin by its marker module, a file by its name, Maven's four- and five-part coordinates, `unverifiable` as its own outcome. The open part is **fixed** in the setup-as-a-tool run (`tmnmorysnumz`): the pin job of `jobs/setup.py` reads a revision's wrapper properties, pins the distribution they name by a digest (the build's own, the publisher's checksum, the request's or the held file's, with who says it), and with `as` the operation carries it as a pinned input. Spring Boot's wrapper pins none at the S pins, which the acceptance sample exercises |
| B8 | [93, 63] Operator guidance: `fetch_allow` is set nowhere, so after landing the first resolution job is `unschedulable`; neither skill mentions readiness, `resolve`, `fetch_allow` or `wait --batch`; `/run-verification` still says "leave it deferred" for what is now `unschedulable` | **fixed**: the README (`typnwnxwvrnt`, *For the runner's operator*), the `/run-verification` skill and the landing note above (the commit after `kmuwxnmxmysk`). `fetch_allow` itself stays empty: which sources a machine fetches from is its owner's to say |
| B9 | [43, 77] A withdrawn job (its file deleted) with a cancelled attempt gets no row; one that finished is collected like any other; no test asserts the `cancelled` block. `findings.md` says VF-029's control holds, and no test shows it | open |
| B10 | [49] `declared[]` has no digest (an `unchanged` output has none anywhere); `consumer` is a free string no flag sets and nothing derives from `needs`; `producer` is stamped on unchanged and missing outputs too | open |
| B11 | [66] View totals and `report` counts mix resolve jobs with the rest: preparation attempts are not reported apart from the questions answered | view **fixed** (the commit after `mpkpzsmworwq`): `totals.byPurpose`. `report` is open, with B3 |
| B12 | [78] VF-025: applied outputs are explicitly unchecked by the audit, nothing checks remote publication, no test uses the JARs' blob ids. `findings.md` claims more than is shown | open |
| B13 | [92] Fetch slots are one more condition inside the same `fits`; with two workers ten is unreachable; no test names `fetch_slots`; the schema says slots are held while a fetch step runs, and the code holds them for the whole job | **fixed** in the setup-as-a-tool run (2026-11-28): a slot is a fetch run that may ask a repository outside the machine, taken by the resolver for as long as the run lasts and counted for the whole machine (`readiness.fetch_slot`); the scheduler no longer counts a resolution job, which spends most of its life offline; the schema says so, and `jobs/test_door.py` and `jobs/test_delayed_setup.py` name `fetch_slots` |
| B14 | [93] Two schema files cover about twenty versioned documents (view, batch manifest, map and view, operation, receipt, attempt, wait, collect); the result schema lacks `evidence[].suites/erroring/unreadable/why`, `conclusion.readiness` and the verdicts `ready` and `withheld` | open |
| B15 | [93] `ARCHITECTURE.md`'s row on the job pipeline still says it "is to be designed", and this run's known gaps are here, not in its table | **fixed** (the commit after `kmuwxnmxmysk`): the row says what is built, what has not run, and points at this table |
| B16 | Smaller: test evidence is read only when the exit was as expected, so a failing test step records no suite; `no-attempt-identity` keys on `originals`, not `attempt`; `views.collected` is a constant; the watcher's resolution jobs carry no `submitted.run`; no test runs two resolutions at once on one store; no test compares old and new `status` or `report`; no sealed-producer profile; 40 of 98 inventory rows have no last working revision and no replay check | open, but for two resolutions at once (a lock a key, `typnwnxwvrnt`, with no test yet) |

**The pipeline's core** (`jobs/pipeline.py` unless said).

| # | Finding | State |
|---|---|---|
| C1 | `verification/capture.py` raised on an output declared as an object (every resolution job's, any `--optional-output`): the run was reported "not sealed", and `recover` hit the same error at every start | **fixed** `typnwnxwvrnt` (no test of its own yet) |
| C2 | Anything raised after the `try` in `Runner.execute` strands the job: its claim, worker, CPUs and memory stay held, and after a restart it dies again. Triggers: a duration of `0s`, a `submitted.at` with no offset, a full disk | **fixed** `kmuwxnmxmysk`: the job is released and the runner says so; the two triggers no longer raise (tests of the triggers, none of the release) |
| C3 | A collect stopped after writing results and before the keeper's commit: the next collect lists them as already collected, so the keeper commits nothing, triages nothing, and `after_collect` hooks never run for them | **fixed** after the landing (2026-11-28, `lrwumqxwmvny`), with tests: a collect notes each result it writes until the latest commit holds it; the view (`collectedNotCommitted`), `status` and the next `collect` (`uncommitted`, with the message, hooks run again) name what no commit followed, and the keeper commits and triages it |
| C4 | A runner killed mid-job, with nothing else queued, leaves the job `running` for ever: the claim is dead, `idle` is false, and the keeper starts no runner because nothing can start | **fixed** `kmuwxnmxmysk`: such a job reads `queued`, with the reason (no test of its own yet) |
| C5 | One job file takes the queue down: a `revision` git cannot resolve makes `committed_jobs` raise (the runner dies, `view` gives no rows and `idle: null`, the keepers do and say nothing); a job file that is `[]` makes `view` exit 1. Inherited from the old runner | **fixed** after the landing (`lrwumqxwmvny`), with a test: a file that is not a JSON object, or a job whose revision git does not know, is one `invalid` row with its reason; the view and the runner go on with the others |
| C6 | A readiness request committed in another workspace (the normal case for a run's agent) could not be admitted: the watcher's `resolve` read the operation from its own working copy and skipped, at every look | **fixed** `typnwnxwvrnt` and, after the landing, `rowlvrkvpkys`: the first fix read the asking job's commit through a field that is a string, inside a handler that swallowed the error, so it never worked. `resolve` now reads the operation at the job's commit or the queue's head, and a test removes the file from the working copy first. The last part is **fixed** in the setup-as-a-tool run (`tmnmorysnumz`): it did not. A request only the user can answer (a source to allow) came back as the same relay at every look and the keeper never reached the runner's start, so every other job waited with it. It is now said once, the runner is started for the other jobs, and none is started for the jobs that wait on that answer alone (`llm-dlc/tools/test_queue_keeping.py`) |
| C7 | A job staged and uncollected in one workspace runs again when a runner starts in another: `done_ids` ignores the other workspace's staged results, and taking the repository lock overwrites the only pointer to it | **fixed** after the landing (`lrwumqxwmvny`), with a test: a runner that takes the lock keeps the way to a workspace that still holds staged results (`verification-staged.json` beside the lock), counts those jobs as done and says so; the view goes on reading them as `finished` there |
| C8 | Test evidence counts reports the step did not write (an earlier step's, or committed XML): the promise is kept by tests that did not run. And the reverse: a passing Gradle run and `pytest -q` print no line the log reader knows, so a promise with no `reports` fails | first half **fixed** (the commit after `mpkpzsmworwq`): only reports written since the step began count, with a test. The open part is **fixed** in the setup-as-a-tool run (`kqpsoykvnwsl`): `jobs/README.md` says that a Gradle step needs `--test-reports`, since Gradle prints its summary line only when a test failed, and `jobs/test_evidence.py` pins that reading of a passing run's log |
| C9 | A runner stopped during preparation or between steps records `error` or `failed`, not `cancelled`: the job is never run again and its dependents are blocked | **fixed** in the setup-as-a-tool run (2026-11-28): a job with a step that was not started because the runner was stopped is `cancelled`, whatever its other steps did, and so is one the pipeline was preparing when the stop came; `verification/test_pipeline.py` has the cases |
| C10 | `idle: true` while a job runs whose file is in no commit of the queue (deleted mid-run, `run --rev`): it has no row | **fixed** `kmuwxnmxmysk` (no test of its own yet) |
| C11 | An empty directory satisfies a required output | **fixed** (the commit after `mpkpzsmworwq`; no test of its own yet) |
| C12 | The bundle was read in full at every scheduling decision and once a waiting job in every `view` | **fixed** `typnwnxwvrnt` (`verify_once`: read again only when a file's size or time changed; the handover reads it in full) |
| C13 | `queue_keeping.start_runner` ignores `runner.elsewhere`: with a runner at work in another workspace every look launches one that exits on the lock, and reports "started the runner" | **fixed** `kmuwxnmxmysk` (no test of its own yet) |
| C14 | `keep_workdirs = "always"` is undone by the next collect's own prune | **fixed** in the setup-as-a-tool run (2026-11-28): a collect does not prune where the runner is told to keep every work directory; a person's own `prune` still does. `verification/test_capture.py`, with a sealed and verified original |
| C15 | A prerequisite cycle (reachable with hand-set ids only) is never detected: all stay `waiting`, `idle` stays false | **fixed** `kmuwxnmxmysk`, with a test: they are `blocked` and name the ring |
| C16 | The clean environment was applied after the job's own variables, dropping a job's own `MAVEN_OPTS` | **fixed** `typnwnxwvrnt`, before it was committed |

**Readiness, batches, the audit.**

| # | Finding | State |
|---|---|---|
| R1 | A parent POM whose `.sha1` could not be fetched stayed in staging and was published and laid, unverified, over the base's good copy | **fixed** `typnwnxwvrnt`, before it was committed: a file is in staging verified or not at all, with a test |
| R2 | Two resolutions of one key were not serialised: a late failure wrote its receipt over a ready one, and a late success renamed the other's bundle away. `unanswered` counts committed resolver jobs only, so a second `resolve` before the commit writes a second job; `resolve KEY --again` never checks for one on its way | lock a key **fixed** `typnwnxwvrnt`; the rest **fixed** after the landing (`lrwumqxwmvny`), with tests: `resolve` writes no job for a key while a resolution job for it is written and not committed, or, with `--again`, on its way; and two resolutions of one key started at once end as one, the second reading the first's receipt |
| R3 | `base.asOf` went by mtime, which Maven sets to the repository's last-modified time (1,102 of the S cache's 4,295 `m2` files are dated before the cache was made); the consumer recomputed what is left out and never compared it with the receipt | **fixed** `typnwnxwvrnt`: the later of a file's two times, and a view laid later is refused when what it leaves out differs (`drift`) |
| R4 | One unfetchable coordinate ended the resolution, and the patterns made such coordinates: `g:a:.` gave an empty version, Maven's `g:a:jar:tests:1.0` the version `tests`. Two wordings were not read at all | **fixed** `typnwnxwvrnt`, with a test |
| R5 | `overlay`: a symlinked folder on the way to a laid or left-out path was linked whole, and the files were then laid inside the base itself; a nested `view.walk` is ignored unless something special lies under it; `./m2/x` and `m2//y` passed and were silently not left out; `layout.maven: "m2/"` made `equip` write under `/` | **fixed** `typnwnxwvrnt` but for the nested `view.walk`, which is open |
| R6 | Pinned inputs: one under a left-out folder was not fetched though the view lacks it; one already in the base was never checked against its digest; a pooled copy with another digest raised `digest-mismatch` without asking the source | **fixed** `typnwnxwvrnt` (no test of its own yet) |
| R7 | Authorisation was a string prefix (`https://repo.example.org` admitted `repo.example.org.evil.example`), and a redirect was followed to any host | **fixed** `typnwnxwvrnt`, with a test of the parts. The redirect rule has its first test since `qlsvxyusmpkr`: a mirror on loopback that sends the fetcher on to a host that is not allowed is refused, with the address named. Open: an outside source that redirects into the machine is tested at `authorise` alone, not end to end. The door has the same test of its own (`jobs/test_door.py`, 2026-11-28) |
| R8 | The Gradle init script: (a) a build with settings repositories under the default `PREFER_PROJECT` and a project with its own `repositories {}` is not served; (b) `exclusiveContent` may exclude the readiness repository; (c) being first, the readiness repository answers for a module whose classifier artifact Gradle's own cache had (now recovered in another round by its file name) | **changed by the door** (the setup-as-a-tool run): an operation with a `door` is not served by a repository added in front. The init script sends every Maven repository the build, its settings, its plugin management and its build scripts declare to the door, keeping each one's name and content filters, so (a) and (b) no longer arise there, and (c) cannot: nothing is put first. Shown on Spring Boot's build (settings plugin management, `buildSrc`, 577 paths) and on S48 (Gradle and the Maven it starts, 2,008 paths). Still limits, restated in `jobs/README.md`: an Ivy repository and a repository with credentials are not redirected, a dynamic version needs a `maven-metadata.xml` the upstream has, and an operation with no door keeps the file repository and (a) to (c) as they were |
| R9 | Batches: (a) work A, then B, then A returns the row to the old job, nothing reruns, and B's pass fulfils needs on A; (b) job files are written before the map, so a submission killed between leaves jobs in no history, which run; (c) two batch names that agree in 20 characters collide; (d) the lock file was created where jj commits it; (e) a non-string `row` raises `TypeError`, not `Problem`; (f) one manifest in two workspaces with different earlier maps writes same-named files with different bytes | (d) **fixed** `typnwnxwvrnt`; the rest open |
| R10 | The audit crashes instead of reporting on a receipt without `finishedAt` or `sourceCommit`, on a `job` or `steps` of the wrong type, on an index row without `id` (all latent: the 1,906 receipts have every key); the embedded `job.spec` is never hashed, so a changed `case` there with the index following shows nothing; `check_batches` never reads a row's `work`; `--rev` at a conflicted commit would read an empty corpus and exit 0 | open |
| R11 | Smaller: `key()` covered the prose of `base.why` and the budget of `rounds` (**fixed**), and does not bind the base's content, the task's scripts or the source commit (open); with two readiness needs the last one's `ITL_READINESS_*` wins; an exception other than `Withheld` leaves staging and no receipt; the consumer's view is read-only and the resolver's was writable (**fixed**); `script_inventory.py` takes the last of sorted job paths, which is an old flat one where a script has both | open but for the two marked |

## Gate 2: the second format, and a result that keeps its questions apart

**What is built.** `submit --purpose` writes a job of `itl-job/v2`; the runner runs it beside jobs of the first
format in one queue; `collect`, `report`, `validate` and `resubmit` take it as any other. A result of either
format now has `execution`, `fulfillment`, `declared`, `timing` and, where the workload concludes something,
`conclusion`; a step of a second-format job has `phase`, `network` and, when it promised tests, `evidence`.

**The three jobs the brief's second gate names**, each a test in `jobs/test_formats.py`, in a throwaway
repository through `jobs/pipeline.py`:

| The brief asks for | What the test shows |
|---|---|
| A non-Java job that produces an artifact, on a host with no checker | On a PATH of a shell, git and coreutils alone (no `java`, `jbmc`, `cargo`, `bwrap`), the job is submitted, runs beside a first-format job, passes, and its artifact comes back with its digest, `declared` as `added` by the attempt that made it. Its record of the machine lists `coreutils`, `git`, `systemd` and no checker. It is collected, reported by its label, validated against the second result schema, and resubmitted as a job that supersedes it |
| A real build and test job | A step that runs two real unit tests has `evidence` of 2 executed, read from its log. A step that promised tests and compiled only exited 0 and is `failed`, with `execution.stopped.reason` `unmet-promise` and no line saying "exited 0, expected 0". A compile that promised nothing passes and is asked for nothing. A regression test expected to fail by assertion (exit 1, a JUnit report naming it) is a fulfilled, passed job; the same job where the build broke before any test is not |
| A verification job whose checker refutes its claim | With a stand-in for JBMC's refutation (its last line and its exit code 10, which the job expects): `status` `passed`, `fulfillment` `fulfilled`, `conclusion.verdict` `refuted`, as a job of the second format and of the first |

Beside them: a required output that is missing fails a job whose only step exited 0 (`execution.status` stays
`passed`), an optional one does not, and an output behind a failed step is `never-reached`; a step with no
network sees `lo` alone and its record keeps the probe; where bubblewrap is absent the job is not started and
`status` gives the reason; a job naming an adapter this checkout lacks is not started either; `--tests` on a job
with no `--purpose` is refused; a job submitted inside a loop's scope carries `submitted.run`, and a resubmission
by hand does not inherit it.

**The timing fixture of the brief** (`jobs/test_lifecycle.py`): the committed receipt of
`20261127-054106-trace-individually-approved-ordinary-ups` gives `elapsed` 41.0 s `measured`, `preparation`
41.0 s `derived`, `requestedSteps` 0 s `not-run` (0 of its planned steps), and `execution.stopped` at step 0,
`preparation`.

**Decisions.**

12. **`status` means fulfilled, for the second format only.** A second-format job whose processes all exited as
    expected and which did not deliver what it declared is `failed`; `execution.status` keeps `passed`. A
    first-format job's outputs were never required and its steps promise nothing, so no first-format result
    changes its status. This is the brief's "a missing required output precludes fulfillment even if the process
    exited zero" without rereading 1,906 receipts by a rule they were not written under.
13. **The blocks are in results of both formats, and derived for the ones before.** One function computes each
    (`jobs/lifecycle.py`), for the runner and for a reader of an old receipt, which marks them `derived`. The
    first result schema names the blocks and stays open, so a reader of before ignores them; the second schema
    describes them, and a test holds the two schemas to the same definition of everything they share.
14. **A machine that cannot do what a job declares does not start it.** A missing adapter and a network that
    cannot be taken away are reasons in the job's plan, beside the ones for memory and CPUs. Nothing of the job
    runs, no attempt is consumed, and `status` gives the reason. (The runner's word for all of them is still
    `deferred`; telling `unschedulable` from `deferred` is the lifecycle view's, below.)
15. **The run's phase is said, not inferred.** `submitted.run` is read from the scope. The phase is not there to
    read (one loop name serves every phase of a run), so `submitted.phase` is set by `--run-phase` when the
    submitter knows it, and is otherwise absent. Unknown is reported as unknown.
16. **Subprocess tests that go through the shared helper are listed as the estimator lists them.** The 11 tests
    of `jobs/test_formats.py` spawn the pipeline through `test_pipeline.Repo`, which the cost estimator's scan of
    a file's own calls does not see, so the inventory has them as `unit`, as it has `verification/test_pipeline.py`'s.
    They take about 1.3 s each. Changing the estimator is outside this brief.

## Gate 2: states and the view

**What is built.** One decision says whether a committed job may start and why not (`jobs/scheduling.py`), and the
runner and the view both ask it. One view (`jobs/pipeline.py view`, `itl-job-lifecycle/v1`) has every job with one
state and its reason; `status` is that view as lines, `status --json` its lines by heading as before, and the
keepers read the view as data.

| The brief asks | What a test shows (`jobs/test_formats.py` `Prerequisites`, `jobs/test_view.py`, `jobs/test_scheduling.py`) |
|---|---|
| Prerequisite ids; blocked, unschedulable and deferred reasons | A dependent waits for its prerequisite and starts after it finished. One whose prerequisite failed is blocked, with no result and no attempt folder, and runs once the prerequisite is resubmitted at a commit where it passes, its own file unchanged. One whose prerequisite cannot run here is left waiting by the runner, which ends, and is `blocked` in the view with the first cause. With one worker, the second job is `deferred`, "all workers busy", as a job's own step read it from the view during the run |
| Uncommitted versus committed work; a corrupt spec with path and revision | A job file not committed is `uncommitted`. A committed file that is not JSON is `invalid`, with its path and the commit it was read at |
| An unknown queue read cannot mean idle | With a repository git cannot read, `view` exits 4 with `idle` null and no jobs, `status` begins with NOT READ, and the keepers return unknown, not zero (`llm-dlc/tools/test_queue_keeping.py`, `test_run_common.py`) |
| Aggregates with a denominator and a drill-down | `totals` has its unit, what it is out of and the states adding up to it; `view --state` lists the rows and says how many of how many |
| Keepers need no regex over English | `queue_keeping.py` and `run_common.py` read the view, `collect --json` and the runner's flag in the view; the three regular expressions over the pipeline's lines and the `"; cannot run here:"` test are gone. The `/run-verification` skill names `jobs/pipeline.py` and the states |
| A successful process with a failed hook still needs attention | A collect whose hook exits 3 collects and applies the result, reports the hook with its output, and `status` and `view` go on naming it; the watcher's keeper puts it in `attention` |
| Results derived for a receipt of before | A receipt with the blocks removed comes back from `view ID` with them, `derived` |

**Decisions.**

17. **The runner's word for a job it will never start is `unschedulable`.** It was `deferred`, which now means
    what it says: held back for now, by a runner at work. Nothing read the runner's log for that word.
18. **`status --json` keeps its shape.** It is the view projected onto the headings of before. A row of a job that
    is invalid, unschedulable or blocked carries "; cannot run here:", as an unrunnable job's always did, so a
    reader of before does not take it for runnable. New readers use `view`.
19. **The view gives a collected job from the result index, and opens the receipt when the job is asked for.**
    1,906 receipts are otherwise 1,906 files to open on every look of a keeper.
20. **A waiting job whose prerequisite cannot start is blocked, in the view.** The runner leaves it waiting and
    ends (it cannot tell that another machine will not run the prerequisite); the view, which sees every job's
    state, names the first cause. `idle` does not wait for it.
21. **A readiness prerequisite blocks until receipts are read** (gate 3): a job that asks for one is not run
    unprepared in the meantime.
32. **The view names the runner of another workspace.** A repository has one runner, and an agent that submits
    from its own workspace is not where it is. Until this run's second S48 job, such an agent's view said
    `queued`, no runner at work, for the whole time its job ran under the watcher's runner. The view now reads
    the lock all workspaces share (never takes it) and the claims of the workspace it names: a claimed job is
    `running` with that workspace in its reason, and one that has ended there and waits for its collect is
    `finished`, not `queued` again (the second S48 job read as queued for the seconds between its end and the
    collect). A result on another head carries its jj change beside the commit, since the collector's
    working-copy commit gets another id when it is described: this page had cited one such id that was then
    rewritten. It reads another workspace's state and writes nothing there;
    `nudge` still reaches only this workspace's runner, so a runner elsewhere finds a new commit at its next
    look at the queue.

## Gate 2: fan-out

**What is built.** `submit --manifest FILE` checks a whole batch and writes one ordinary job for each row, with
the rows' map in `verification/batches/NAME.json`; `resubmit` moves a row to the job that replaces it;
`wait --batch NAME` blocks until every row is settled; `batch NAME` is the batch row by row; the audit joins
every map with the specifications both ways.

**The 49-row fixture** (`jobs/fixtures/batch-49.json`; `jobs/test_fanout.py` runs it through `jobs/pipeline.py`
in a throwaway repository, about 7 s; `jobs/test_batch.py` tests the map's rules in process):

| The brief asks | What the tests show |
|---|---|
| A 49-row manifest interrupted and submitted twice gives exactly 49 ordinary job ids | After the first submission 29 of the jobs' files and the map are removed, as a submission killed after 20 leaves it. The second writes 29 and leaves 20, the third writes nothing, and the 49 ids are the first's. In process, a submission killed at its 21st write and run twice more ends with the same 49 files to the byte |
| Concurrent submission converges | Four submissions at once end with the bytes one submission writes |
| One blocked case | R14 needs R13, which fails: R14 is `blocked`, with no result and no attempt, and is in the batch's view with the reason |
| One expected failure | R20's test fails by assertion and exits 1, as the row says it will: `passed`, `fulfilled`, with the report's evidence |
| A resubmission | R13 is resubmitted with more memory and passes. The row's history has two jobs with one work identity, the first `failed` and the second `passed`, each with one attempt. R14 then runs, its own file unchanged. 50 job files in all, and submitting the manifest again changes none |
| Independent rows finish and appear in the report | 47 rows pass in the first run beside the failed and the blocked one, and all 48 that ran are in `report`. The batch's wait says `settled` with 48 finished and 1 blocked |
| A typed way to watch the batch, and the queue-wide wait still works | `wait --batch --json` gives the outcome and every row; `wait --json` beside it says `finished` |
| Changed revisions or inputs get distinct work identities | Another input and another source revision each give a new job id that supersedes the old one; a changed title or estimate gives none |
| A retry and a supersession stay distinguishable | A rerun is an attempt of one job; a resubmission is a second job with the same work; changed work is a second job with other work. The map's history has the work identity and the reason of each |

**Decisions.**

22. **A submission of a manifest writes no clock and no session.** The ids begin with the manifest's `created`
    time, which a manifest must have, and a job's `submitted` block is the manifest's. Two workspaces that submit
    the same manifest write the same bytes, so their lines merge without a conflict. Who ran a submission is in
    that session's own record.
23. **The estimate is not work.** A row's work identity leaves out the title, the resources and the priority: a
    manifest whose estimate was corrected gives no new jobs. A row that needs other resources is resubmitted.
24. **The audit's census does not count batches.** It is the corpus as frozen before there were any; the
    batches' join is a block of its own in the report.

## Gate 2: the pipeline of before beside this one

`jobs/test_coexistence.py` takes `verification/pipeline.py`, `layout.py` and `capture.py` as they are at
`b52a084f5d11` out of git, and runs them beside this checkout's code on one throwaway repository.

| The brief asks | What the test shows |
|---|---|
| A still-running legacy runner and a new command share one exclusion | With the old runner at work on a state directory, this code's `run` is refused ("another runner is using"), and its `wait --json` and `view` name the old runner's pid as at work. The other way round, the old `run` is refused and the old `wait` names this runner. Across two workspaces of one repository the lock of VF-051 turns the second away whichever code holds it, both ways |
| The v1 formats and commands are preserved | The old runner runs a first-format job written by this code's `submit`, and the old `collect` collects it. `verification/test_pipeline.py`'s 52 tests go on running every command through the old entry point |
| A second-format job is safe on an old runner | The old runner says "invalid, not run" for it and runs nothing of it; this runner then runs it, and does not run again the job the old collector collected |
| Rollback with a job in flight | This runner is killed (SIGKILL, its whole process group) while a job runs. The old runner takes the queue as it finds it, runs the job again, and the old `collect` collects it and applies its output. The killed attempt's log is byte for byte where it was; this code's `view` shows the job `collected` with one `interrupted` attempt, the audit reports no discrepancy and lists the attempt under what is only on this machine; a later run of this runner starts nothing and removes nothing |

What is not shown by a test: the compatibility path through the *watcher's* own cycle on the real pipeline (its
keeper is tested against a stand-in for the pipeline, and the pipeline against throwaway repositories, not the
two together), and the default checkout's runner, which is the old code until this line lands.

## Gate 3: delayed setup, on the synthetic fixture

**The fixture.** A stand-in for a nested build (`jobs/test_readiness.py`, `BUILD`): its first stage needs a tool
distribution and a BOM, and its second stage, a nested tool, asks for its own module only once the first is
satisfied. It refuses to pass if it can reach the repository or write into the prepared inputs. The repository is
an HTTP server on 127.0.0.1, which a process in the offline sandbox cannot reach.

| The brief asks | What a test shows |
|---|---|
| One logical request; a second stage that discovers a previously unknown prerequisite | One resolution, three rounds: the declared tool is fetched and the BOM found missing; the nested tool's module, which nobody named, is found missing; the third runs through. Four files, each verified, each with its source |
| Only the affected consumer waits; an unrelated runnable job finishes during the wait | With a runner at work (`--watch`): the unrelated job finishes while both consumers are `waiting`, the view lists the request `unanswered` with who asks, and nothing has been fetched by anyone |
| The watcher admits the resolution job through the same scheduler | `resolve` writes one job for the one request, the commit admits it, and a second `resolve` writes none while it is on its way. The watcher's keeper does the same at a look (`test_queue_keeping.py`) |
| Only an authorised fetch phase gets network access | A runner whose `fetch_allow` is empty does not start a job that fetches. A source outside it is not asked. Only a resolution job's steps are given the list |
| Prove the handoff offline, with no inherited mutable cache | The resolver's last round and each consumer run with a probe that saw `lo` alone; the consumer itself fails if it can connect to the repository, or if it can append to a file of the base (bound read-only) |
| Wake the consumer on a matching receipt; account once | Both consumers start after the resolution finished, each ran once (no earlier attempt), and each result names the bundle digest the resolution's conclusion names |
| Share only identical verified requests | A second case with another title and consumer has the same key: one request file, one resolution, each file asked of the repository once. Another toolchain, or another task, is another key |
| Reject stale bundles | A bundle file changed after its receipt: `blocked`, "its bundle is not what the receipt names", and a resolution run again replaces it and keeps the earlier attempt on record |
| Withheld BOM, wrong digest, unavailable repository: each reports the failing stage and withholds readiness | `absent`, `digest-mismatch` and `repository-unavailable`, each at the `fetch` stage, with nothing published. Through the pipeline, the withheld BOM blocks the consumer by that name, it runs nothing and fails nothing, and after the BOM is back `resolve KEY --again` makes it ready and the consumer runs |
| A failing consumer must not poison the shared cache | A failed resolution's staging goes to `failed/`, never to `bundles/`; the published bundle is read-only and bound read-only where it is used |
| Partial discovery is a legitimate outcome; cycles and no-progress are detected | `undiagnosed` when the task fails and names nothing; `no-progress` when it asks again for what it was given; `round-limit` |

**Decisions.**

25. **Resolution is discovery by running the task offline.** The task itself, in the sandbox, is the oracle for
    what is missing and for when it is enough. The resolver adds verified inputs and nothing else. It does not
    resolve a dependency graph of its own, so it cannot disagree with the build tool about what the task needs.
26. **Admission is a commit.** The pipeline writes the resolution job; the watcher commits it. Fetching is then
    a job like any other, in the queue, with a result, on a runner that says where it may fetch from.
27. **The estimate and who asks are not the operation's identity.** A second case reuses the first one's
    receipt; a corrected estimate does not make a new request.
28. **The runner's readiness store is the machine's**, beside the caches it prepares over
    (`~/.cache/in-the-loop/readiness`), so every checkout and workspace shares a resolution. Tests use a store
    of their own.
29. **Fetch slots are held for a job's whole run**, not only while its fetch step runs: simpler, and never more
    than the ceiling. Finer accounting waits for a measurement that shows it matters.

## Gate 3: S48, read again

**The pass recorded below did not show what it was taken to show.** The fourth cycle's review (finding B1) said
the offline proof was not a clean worker: no network, a read-only base, and the runner's whole home directory
there to read. So the sandbox was made what the brief asks for (`jobs/sandbox.py`, `alone`: an empty home and
`/tmp`, the base, the bundle and the operation's declared `reads` read-only), and both gates were run again.

| Run | Job | Result |
|---|---|---|
| Gradle gate, clean worker | `20261128-021235-a-gradle-build-...` | failed in 9 s: the task could not read `~/.cache/in-the-loop/git-mirrors/spring-boot.git`, where the base's worktrees keep their objects. No operation had declared it |
| Gradle gate, the mirror declared | `20261128-023123-a-gradle-build-...` | **passed, 14 of 14**, 4m14s (collector's jj change `zvzrpyxwvwrz`): two rounds, the library fetched with its module metadata, the consumer's compile equal to the resolution's |
| S48, clean worker, the mirror declared | `20261128-023123-replay-s48-...` | **failed, 10 of 13**, 6m28s (jj change `spvyotykrmmk`). Round 1 named the ActiveMQ BOM and, new, `org.apache.maven.plugins:maven-plugin-plugin:3.6.1`: the Spring Boot build runs Maven for its plugin's descriptor, with Maven's default local repository. Both were fetched (the plugin with its JAR and three parent POMs), and round 2 failed the same way, because that Maven run reads `~/.m2/repository`, not the view; the replay prints only the end of Maven's output, the line naming the plugin was cut, and the round ended `undiagnosed`. The three controls held |

`~/.m2/repository` on the runner holds 770 files, all written on 2026-11-27 between 10:00 and 11:00 UTC: the S
setup's job for S48 ran online (its Maven integration tests fetch plugins from Maven Central) and left them in
the home. The S setup's record does not mention them, the S cache does not hold them, and every earlier run of
this gate read them there. So the 17 of 17 below shows one request, the wait, the admission, the rounds, the
controls and the readbacks, **on a machine that happened to hold an undeclared input**; it does not show the task
ready on the prepared inputs and the bundle alone, which is the brief's condition ("with no inherited mutable
cache").

What was done about it (`qupyszptnvvk`): the input is declared. The gate copies that repository once to a folder
the operation names under `reads`, records the digest of its tree, and each step lays the copy into the empty
home it is given. Nothing verified those files when Maven fetched them, and the operation's `base.why` says so.

**With it declared, S48 passes: 17 of 17 checks**, job `20261128-024257-replay-s48-s-delayed-setup-as-one-reques`
(17m13s, 5.4 GiB at its peak, collector's jj change `ymxzxrnxzttn`; the record is the job's output
`readiness-gate.json`). The resolution took two offline rounds, as before: the Maven distribution by its pinned
digest, then the ActiveMQ BOM's POM once Gradle named it (9,628,319 bytes, 1.2 s of fetching, the second round
373 s). The consumer read the four WARs in an empty home, with no network, equal to `parent.json` and `fix.json`,
and the three controls were withheld at the fetch stage (`absent`, `digest-mismatch`, `repository-unavailable`).
The record names the copied repository: 770 files, tree digest `6780dd401eda…`. So S48 is shown ready on the
base, the bundle and one declared folder that nothing verified. Getting that folder by a resolution instead
(Maven names one artifact a failure, so discovery by rounds would take a round an artifact for some hundred
artifacts) is the case for a fetch phase the build tool drives itself, under *What is left*.

**With its digest named, 21 of 21 (2026-11-28, after the landing; the user's decision).** Asked how gate 3
should stand with that folder unverified, the user chose to have it verified by its digest. An entry of `reads`
may now be `{"path", "sha256"}` (`jobs/readiness.py`, `read_digest` and `check_reads`): the digest of a folder
is that of its files by path, each with its own, as a bundle's is. The folder is read in full against it before
a resolution's first round, and again before a job is handed the bundle; one that differs withholds readiness at
the stage `base` as `digest-mismatch`, with no round run. The receipt and the job's result list every read with
whether it was verified. S48's operation names the copy's digest, which is the one the gate had recorded
independently (`6780dd401eda…`, 770 files, 13,147,789 bytes); its key is now `d5c1aecac463…`. Job
`20261128-134250-replay-s48-s-delayed-setup-as-one-reques` passed every check in 12m44s (5.2 GiB at its peak):
the 17 of before, the operation's digest equal to the copy's, the resolution's receipt and the consumer's result
each saying the folder was verified against it, and a fourth control, an operation naming another digest for
the folder, withheld at the base stage before any round. The two JDK and git-mirror paths stay bare: declared,
and recorded as not verified. What the digest vouches for is that the folder is the copy made on 2026-11-28. It
does not make those 770 files something a resolution fetched from a source, which is still the fetch phase's to
do.

## Gate 3: S48 (the runs of the third cycle, as recorded then)

**The request.** `verification/merged-pr-links/s01-s50/maven-war/readiness-operation.json` describes the task
(`:build-plugin:spring-boot-maven-plugin:intTest --tests ...MavenWarObservation` on both pins, by `replay.py`),
asks for the level `readable`, pins the Maven 3.9.13 distribution by its SHA-512, names Maven Central, and
expects readbacks equal to the committed `parent.json` and `fix.json`. Its base is the S cache
(`~/.cache/in-the-loop/spring-boot-pr-links-s01-s50`) **made insufficient**: without the ActiveMQ BOM 6.1.8
wherever it is recorded (Maven's local repository, Gradle's file store, Gradle's descriptor of the module),
and without the Maven distribution. Laid as a view (0.2 s, about 4,700 links), `replay.py parent
--check-inputs` fails on it ("missing original Maven 3.9.13 distribution"), and the BOM is in none of the three
places.

**That state is stricter than the one VF-076's rounds began in, and the operation says so** (`base.why`,
repeated in the receipt). The files' dates show it: the Maven distribution reached the cache at 14:42 UTC on
2026-11-27, during the rounds, so it was absent when they began; the BOM had been in both caches since 07:47
and 07:53, from the setup phase. What failed then was Gradle asking, offline, a repository that had not been
the one to supply the file, and the passing replay got round it with a file mirror of the retained caches and
a patched BOM resolver, not with a fetch. A gate that started from that state would have one pinned file to
fetch and nothing to discover. The brief's pass condition names the BOM as something a source can withhold,
so here it has to be asked for and fetched.

**The replay.** `readiness_gate.py` builds a throwaway repository with this checkout's pipeline, submits the
consumer (it needs the operation, runs `replay.py` on both pins with no network, brings back the two readbacks)
and an unrelated job, starts a runner, waits for the unrelated job to finish with the consumer waiting, admits
the one resolution job as the watcher would, and checks the receipt, the consumer's result and the readbacks.
Then three controls, each a resolution that must be withheld at the fetch stage with nothing published: the BOM
withheld (a source that answers and does not have it), a wrong SHA-512 for the Maven distribution, and a
repository that does not answer. It writes `readiness-gate.json`, one row a check.

**Why it is one first-format job.** The default checkout's runner is the pipeline of before this line until
the line lands, and it does not run a job of the second format (`jobs/test_coexistence.py`). So the scheduler
under test runs inside the job, in the throwaway repository, without isolation of its own, within the job's limits.

**What was checked before submitting**, without running the task: the gate's own logic passes 16 of 16 checks on
the made-up nested build (a scratch dry run, with the same class and a repository on 127.0.0.1); loopback works
inside the offline sandbox, which Gradle's workers need; Gradle's wording for the BOM in the original failed job
(`Could not download activemq-bom-6.1.8.pom (org.apache.activemq:activemq-bom:6.1.8): No cached version
available for offline mode`, in 20261127-142145's log) is one the resolver reads.

**First run: failed, 10 of 13 checks** (job `20261128-000950-replay-s48-s-delayed-setup-as-one-reques`, 5m58s,
5.3 GiB at its peak; its `readiness-gate.json` is in the result, collected on the watcher's line in change `vwpuvpmxysoq`).

| Check | Result |
|---|---|
| the request is one file, the operation under its key | passed |
| the unrelated job finished during the wait | passed |
| only the consumer waits, and the view says for what | passed |
| nothing was fetched or published before the admission | passed |
| one resolution job is written for the one request | passed |
| the resolution's offline run saw no network | passed: `bwrap --unshare-net`, loopback alone, a connection and a name lookup both refused |
| the base was laid without what the task asks for, and the receipt says so | passed |
| control: the BOM withheld from the source | passed: withheld at `fetch`, `absent`, nothing published |
| control: a wrong SHA-512 for the Maven distribution | passed: withheld at `fetch`, `digest-mismatch` |
| control: a repository that does not answer | passed: withheld at `fetch`, `repository-unavailable` |
| readiness is established by one resolution job | **failed**: withheld at `consumer`, `no-progress` |
| what was fetched is what the task asked for, each verified | failed with it: nothing was published |
| the consumer ran | failed with it: readiness was withheld, so it was never started |

What happened in the resolution. Round 1 fetched the Maven distribution (9.6 MB, its pinned SHA-512) and ran
the task offline for 73 s, until `createResolvedBom` said it could not get
`org.apache.activemq:activemq-bom:6.1.8`. Round 2 fetched the BOM's POM from Maven Central (7,881 bytes, the
repository's SHA-1), laid it in Maven's layout and ran the task for 129 s. It went past `createResolvedBom`
and through more than a hundred compile tasks, and then `populateResolvedDependenciesMavenRepository` asked
for the same POM. The resolver stopped there, as it is meant to when a task asks again for what it was given,
and published nothing.

The cause was the view, not the task or the resolver. It had left out the BOM's file in Gradle's store and
kept Gradle's descriptor of the module, so Gradle held that Maven Central had supplied a file that was gone.
Central comes before the replay's file mirror in each subproject's list of repositories (the root build
script adds it before the replay's init script can add the mirror), and Gradle takes the first repository
that has a record of a module: it went to Central for the POM, offline, and never looked at the mirror, where
the POM now was. No state of the cache had ever been like that. With no descriptor, Central has no record,
and the mirror is the first repository that has the module. The operation now leaves the descriptor out as well (`base.without`), and
says what its state is and is not (`base.why`).

Two things came of it for the mechanism. The `no-progress` reason now quotes the line that asked and says
where the files were laid, since the usual cause is a second tool that reads another place. And the limit is
recorded: the resolver lays a module in Maven's layout only. A task whose Gradle build can read a module from
nowhere but Gradle's own module cache needs Gradle itself to fetch it, with the network restricted to the
authorised sources, which is not built.

**Second run: passed, 17 of 17 checks** (job `20261128-003144-replay-s48-s-delayed-setup-as-one-reques`,
which supersedes the first, on the corrected operation: 13m21s, 5.5 GiB at its peak; collected on the watcher's
line in change `tosuzksqrzkx`, which also has the gate's record at
`verification/merged-pr-links/s01-s50/maven-war/readiness-gate.json`, 28,635 bytes, SHA-256 `6ed92b62…71daec`).

| The brief's pass condition | What the run showed |
|---|---|
| Replay S48 from an initially insufficient cache | The base was laid without the BOM in any of its three records and without the Maven distribution, and the receipt says so and repeats why (a made state, stricter than the historical one) |
| One logical request gets the task ready on both revisions | One request file under the operation's key; one resolution job, admitted by a commit 4 s after the runner started; its receipt is `ready` at the level `readable`, 6m03s after the admission |
| Bounded discovery rounds, with progress and diagnostics | Two rounds. Round 1 fetched the pinned Maven distribution (9,620,438 bytes, the operation's SHA-512) and ran the task offline for 72.5 s, until Gradle said it had no cached `org.apache.activemq:activemq-bom:6.1.8`. Round 2 fetched the BOM's POM (7,881 bytes, the repository's SHA-1) and ran the task through on both pins in 289.2 s (156 s and 133 s) |
| Verified digests, published atomically | The bundle is three files (the distribution, the POM and its `.sha1`), digest `104d9842…`, published by one rename after the offline run passed and its outputs equalled `parent.json` and `fix.json` |
| The handoff is proved offline | Every offline round and both of the consumer's steps ran in a network namespace with a loopback interface alone (`bwrap --unshare-net`); the probe kept in each result shows a connection refused as unreachable and a name lookup failing |
| A fresh offline consumer independently reads four WARs | The consumer job ran `replay.py` itself on both pins, on a view of the base and the bundle the receipt names, with no network: two Maven builds a pin, 4m59s. It passed once, with no earlier attempt |
| Parent: both readbacks show the absent pointers and payload | Its `parent.json` equals the committed one: `format` null, `location` null, `payload` absent, for `intent` and for `challenge` |
| Fix: both identify CycloneDX at the path and read the original bytes, with a decoy first | Its `fix.json` equals the committed one: CycloneDX at `WEB-INF/classes/META-INF/sbom/application.cdx.json`, payload `{"fixture":"original"}`, for `intent` and for `challenge`, whose decoy entry comes before the SBOM in input and output |
| The BOM withheld from all authorised sources | Withheld at `fetch`, `absent` (the source answered 404), nothing published |
| A wrong Maven digest | Withheld at `fetch`, `digest-mismatch`, nothing kept for use |
| An unavailable repository on a cold cache | Withheld at `fetch`, `repository-unavailable` (connection refused), nothing published |
| An unrelated runnable job finishes during the wait | It finished while the consumer was `waiting`, and the view named the readiness the consumer waited for |
| No failed consumer process per missing artifact | None: the consumer was started once, after the receipt. The failed offline run of round 1 is inside the one resolution job, which is what the brief calls a setup-only probe beneath the request |

What this does not show. The request was made by the gate's script, not by a domain agent in a run, so VF-076
stays open until one is. The base was constructed (above). The nested scheduler ran without isolation of its
own inside the job's limits, so the consumer's recorded peak (136 MiB) is not a measurement of the build. And
the three controls each resolve in a store of their own, so they say nothing about a shared store under
concurrent requests, which only the synthetic fixture's tests cover.

**Decision.**

31. **A withheld input is withheld wherever a tool records it.** S48's first run left Gradle's descriptor of the
    BOM in the base and took out only the file: a state no cache was ever in, on which Gradle asked a repository
    for a file it believed cached. An operation's `base.without` names every record of what it leaves out, and
    `base.why` says whether the state is historical. The receipt repeats both and claims neither.

## Gate 3, beyond S48: an ordinary Gradle build

S48 passed with a replay that brings its own file mirror of the retained caches. An ordinary Gradle build has
none. Offline it reads a remote repository's modules from Gradle's own cache and nowhere else, and only Gradle
writes that cache with its records, so a module the resolver lays in Maven's layout is invisible to it: the
resolution would stop at `no-progress`, as S48's first run did. That is the commonest miss of a domain run
(38 of the S batch's first 49 builds were offline misses), and the limit the first version of this page recorded.

**What was built for it.** Every readiness view now carries a Gradle init script and names it
(`ITL_READINESS_GRADLE_INIT`, with `ITL_READINESS_M2` for the view's Maven-layout folder): a build run with `-I`
gets a file repository over that folder, ahead of its own repositories, for projects, build scripts and
plugins. A file repository is read whatever `--offline` says. And a module whose POM says it was published
with Gradle's module metadata is fetched with its `.module` file, which Gradle requires beside such a POM
(`jobs/test_readiness.py` shows both on the made-up build).

**The gate.** `verification/merged-pr-links/s01-s50/gradle-module/gate.py`, with the same class as S48's gate,
on Spring Boot's core module at S48's parent pin: the S cache is laid without `org.jspecify:jspecify` in
Gradle's file store, in Gradle's descriptors and in Maven's local repository (a made state, said in the
operation); the task is `gradle --offline -I ... :core:spring-boot:compileJava` with a read-only dependency
cache and a fresh Gradle home (`compile.sh`); one resolution job has to name the library from Gradle's own
words, fetch its POM, `.module` and JAR, and prove the compile offline; and the consumer has to compile the
module itself, with no network, to a `compiled.json` byte for byte the resolution's. `compile.sh` fails if
either Gradle cache holds the library after the build, so the file repository is the only place it can have
been read from. Checked without running Gradle: the view is laid in 0.13 s with the library absent in all
three places and the pin's worktree readable.

**First run: failed** (job `20261128-011602-a-gradle-build-reads-offline-a-library-t`), and usefully. Round 1
stopped in 20 s where it should: Gradle said it had no cached `org.jspecify:jspecify:1.0.1`, for the class path
of `buildSrc`. The resolver fetched the POM, the `.module` file and the JAR, and in round 2 Gradle read the
library from the file repository: the init script works in a real build, `buildSrc` included. Then the same
compile failed on `plexus-utils-3.6.0.jar`, which nobody had withheld. The file repository was over the view's
whole Maven-layout folder, and that folder is mostly the base's Maven local repository, where `plexus-utils`
is a POM with no JAR (Maven had needed only its POM). Being first, the file repository answered for the
module; Gradle then looked for the JAR there and nowhere else, though its own cache had the module whole. The
resolution ended `undiagnosed`, because Gradle's wording for one missing file of a known module
(`Could not find a-v.jar (g:a:v)`) was not one the resolver read.

Both are corrected. The file repository is now over the **fetched modules alone**, laid apart in the view
(`ITL_READINESS_FETCHED_M2`), each whole by the way it is fetched; `ITL_READINESS_M2` stays the whole folder,
for a Maven build. And the resolver reads that wording, so a module that is a bare POM in a repository Gradle
does consult is fetched whole in the next round.

**Second run: passed, 14 of 14 checks** (job `20261128-012905-a-gradle-build-reads-offline-a-library-t`, which
supersedes the first: 2m49s, 3.2 GiB at its peak; collected on the watcher's line in jj change `mzxmopoovqlu`,
with the gate's record at `verification/merged-pr-links/s01-s50/gradle-module/readiness-gate.json`, SHA-256
`24421c2e…2be2c54`).

| What the gate asks | What the run showed |
|---|---|
| One request, the consumer alone waiting, an unrelated job finishing meanwhile | As in S48's gate: one request file, the consumer `waiting` with the readiness named, the unrelated job finished, nothing fetched before the admission, one resolution job |
| The library is named by Gradle's own words | Round 1 ran the task offline for 21.1 s and read `org.jspecify:jspecify:1.0.1` from "No cached version of ... available for offline mode", for `buildSrc`'s class path |
| It is fetched whole, verified | Its POM (1,937 bytes), its `.module` file (2,657) and its JAR (3,064), each by the repository's SHA-1, in Maven's layout: 7,658 bytes in 0.56 s |
| Gradle reads it offline from the file repository | Round 2 ran the same command through in 69.1 s: `BUILD SUCCESSFUL`, 831 classes. `compile.sh` found the library in neither Gradle cache afterwards, so the file repository over the fetched modules is where it was read |
| The handoff is proved offline, and the consumer does the work itself | The consumer compiled the module in 1m09s, each step in a network namespace with loopback alone, on the bundle the receipt names, and passed once |
| The same result both times | The consumer's `compiled.json` is byte for byte the resolution's: 831 classes, and `SpringApplication.class` with SHA-256 `320476c4…647efbc` |

What it does not show. The build declares its repositories in its projects, so the init script's branch for
repositories kept in settings did not run, and no plugin was among what was fetched. One library was withheld,
in a made state. And the request again came from a gate's script. What it does show is that the route from
Gradle's own error to a build that passes offline works on a real multi-project build with a `buildSrc`,
without Gradle's cache being written by anything but Gradle.

## The S batch's first setup, as a control

The brief names a second control beside S48: the S batch's initial setup, where all 98 task-graph dry runs
configured and 41 of 49 first build jobs then failed for setup reasons, 38 on modules a dry run does not resolve
(VF-070). Until the fourth cycle it had been shown on made-up fixtures only. It is now replayed on the real
cases ([`verification/merged-pr-links/s01-s50/setup-control/`](../../verification/merged-pr-links/s01-s50/setup-control/)).

**How.** The setup resolved in two passes: the first ended at 08:42 UTC on 2026-11-27, the jobs were submitted at
09:11, and the second pass (09:40 to 10:39) added 1,398 module versions, 2,879 files, 903 MB. The gate lays the S
cache as the first pass left it (`base.asOf`: every file Gradle's cache wrote after 09:00 UTC is left out, and
the descriptor of each module version all of whose files are of the second pass), and makes of what the second
pass fetched a folder in Maven's layout, each file with its SHA-1, checked against the name Gradle filed it under:
that folder is the one authorised source, so nothing is asked of a repository and the modules are the builds the
setup itself used. Each case is a row of one manifest: a job of three steps (`case_task.sh CASE fix`, `parent`,
`transplant`: the cache's own table of projects and landed test classes, its Gradle and its options) that needs
one readiness operation, the case's builds and landed tests at both pins, at the level `tests-run`. The gate
submits the manifest, starts a runner, admits the requests as the watcher does, and waits. Everything runs on
prepared inputs alone (an empty home).

**The first full run**: job `20261128-023123-replay-five-of-the-s-batch-s-first-setup`, five cases, four jobs at
a time, 18m32s, 7.9 GiB at its peak, 11 of 11 checks (collector's jj change `xrrtuuqtppms`; the record is the
job's output `control.json`).

| Case | On 2026-11-27 | In the control |
|---|---|---|
| S11 (`:core:spring-boot-autoconfigure`) | first job failed, three steps, on an offline miss; the rerun failed on its transplant alone, which stands as a result | **Ready by one request, after 11 offline rounds**: ten rounds each named between 2 and 11 modules it lacked (53 in all: Cassandra's driver and what it needs, Selenium and HtmlUnit, Kotlin's scripting compiler, a Reactor BOM), 120 files and 44 MB were fetched, and the eleventh round ran 41 tests at the two pins. Its job then ran once, offline: 23 tests at the fix, 18 at the parent, the same counts as the resolution's own run, and the transplant did not fail (23 tests, none failing), so the job failed **on the transplant alone**, as on 2026-11-27 |
| S46 (`:loader:spring-boot-jarmode-tools`) | first job passed all but the transplant (it had not failed on a module) | **Ready in one round, nothing fetched**, 17 tests at the two pins; its job failed on the transplant alone, as on 2026-11-27 |
| S01, S25, S42 | first jobs failed on offline misses; reruns passed | **Withheld at the fetch stage, `absent`**, after one round, on `org.springframework:spring-framework-bom` at a snapshot version: a fault of the gate's own reconstruction, not of the cases. The run left out every descriptor Gradle's cache wrote after 09:00, and the second pass had written the descriptors of the first pass's snapshot modules again. Each job was `blocked` with that reason and ran nothing |

What the run shows of the brief's sentence ("Verify task-specific readiness and suite evidence. Preserve
legitimate transplant failures, absent historical inputs…"): readiness was decided by running each case's own
task offline, not its task graph (S11's dry run had configured, and its task lacked 53 modules); a ready
receipt carries the count of tests that executed, and the consumer's counts equalled it; no job failed for
want of an input (the first run of 2026-11-27 had five failed jobs for these five cases); and S11's and S46's
transplants, which did not separate the pins then, failed the same way now and nothing else did. What it does
not show: the three cases the gate's own state withheld; any case beyond five; a batch admitted by a watcher.

**The second run**, with the first pass's snapshots kept: job `20261128-023835-replay-eight-of-the-s-batch-s-first-setu`,
eight cases, four jobs at a time (**three, in fact:** corrected on 2026-11-28 by the setup-as-a-tool run. "Four at a time", wherever this page says it of the control's runs, is the gate's `workers` setting; its inner runner sets aside each job's 8 GiB limit of the 26 GiB it was given, and its log shows at most three at work, as do 8,653 s of job time in 3,088.8 s), 51m32s, 21.0 GiB at its peak (estimated 16), **11 of 11 checks** (collector's
jj change `ytqxsqxkstwl`; the record is the job's output `control.json`). **All eight came ready, each by its one
request. Six jobs then passed every step offline, two failed on the transplant alone, as they did on 2026-11-27,
and none failed for want of an input.**

| Case | Its jobs on 2026-11-27 | Rounds | Modules named, a round | Fetched (of them from the pool) | Tests in the resolution's last round | Its job, offline |
|---|---|---|---|---|---|---|
| S01 | first failed, rerun passed | 6 | 1, 3, 6, 2, 8 | 38 files, 9.6 MB (38) | 41 | passed, 21 tests at the fix |
| S02 | first failed, rerun passed | 6 | 2, 6, 6, 2, 8 | 48 files, 12.5 MB (38) | 320 | passed, 163 |
| S08 | first failed, rerun passed | 6 | 2, 4, 6, 2, 8 | 42 files, 10.9 MB (38) | 43 | passed, 22 |
| S11 | first failed, rerun failed on the transplant alone | 11 | 3, 5, 7, 3, 11, 2, 2, 8, 11, 3 | 120 files, 44.0 MB (38) | 41 | failed on the transplant alone, 23 |
| S15 | first failed, rerun passed | 11 | 3, 15, 13, 8, 20, 12, 9, 5, 3, 1 | 182 files, 38.2 MB (33) | 59 | passed, 33 |
| S25 | first failed, rerun passed | 13 | 15, 15, 15, 9, 13, 5, 1, 1, 16, 2, 3, 1 | 198 files, 34.5 MB (111) | 114 | passed, 58 |
| S42 | first failed, rerun passed | 6 | 2, 6, 6, 2, 8 | 48 files, 12.7 MB (0: it was first) | 70 | passed, 36 |
| S46 | first failed on the transplant alone | 1 | none | nothing | 17 | failed on the transplant alone, 9 |

Every job's counts at both pins equalled its resolution's own, every step ran with no network in an empty home,
and each job ran once. On 2026-11-27 these eight cases took eight failed jobs, a second resolution pass over all
98 worktrees that an agent had to work out and write, and seven reruns; here they took one batch and nobody's
diagnosis. What that cost in time is under *Gate 4*: it is not faster than the setup's own second pass, which
let Gradle resolve online in one run a worktree. The gate takes `--cases all` for the 47 offline cases; at four
jobs at a time that is about five hours, and its memory estimate has to rise (21 GiB for four).

## Gate 4: what has been measured

One real request, S48's second run, on a machine with nothing else queued. It is one data point and tunes nothing.

| What | Measured | Where it is recorded |
|---|---|---|
| Queue wait of the gate's jobs | 42 s for the first run and 19 s for the second, from the commit that queued each to its start under the watcher's runner in the default workspace | each job's result (`startedAt`), the commits' times |
| Wait of the consumer for its prerequisite | 6m07s from the runner's start to the receipt, all of it the resolution's own work | the gate's timeline; the receipt's `startedAt` and `at` |
| Fetch | 2 files, 9,628,319 bytes, 0.76 s in all (the distribution at about 19 MB/s) | the receipt's `fetch` and each round's `fetched` |
| Local work of the resolution | 361.7 s offline in two rounds (72.5 s to the first missing input, 289.2 s through) | the receipt's `rounds[].offlineSeconds` and `offline.steps` |
| Local work of the consumer | 4m59s, the task again on both pins | the consumer's result |
| Cache reuse | the consumer used the one published bundle; no second request for the same operation was made | the consumer's `readiness` block |

Fetching was 0.2 % of the resolution's time. For a request like this one, admission by fetch slots decides
nothing, and CPU and memory do: each offline round is a Gradle build with three workers. The ceiling of ten
fetch-bound tasks has therefore not been approached, let alone tested, and stays as the brief suggested. What
would test it is a setup batch with many cold resolutions at once, which is also what would say whether remote
execution is worth adding: on this evidence the cost of delayed setup is local build time, run twice (the
resolution proves the task offline, and then the consumer runs it), and a runner elsewhere would move that cost,
not remove it. Whether the second run can be spared, by handing the resolution's own verified outputs to a
consumer that asks for nothing more, is a design question this run leaves open.


**From the control's first run** (S11, the one case that needed modules; all times of the runner's clock):

| What | Measured |
|---|---|
| Rounds until ready | 11 (10 that failed, 1 that ran through) |
| Offline time in rounds that failed | 867 s of the resolution's 1,028 s; a round is one Gradle start at each pin, 62 to 149 s |
| Fetching | 120 files, 44 MB, 1.2 s from a folder: 0.1 % of the resolution |
| The consumer's own job | 163 s for three builds (the resolution's last round had compiled the same things) |
| Batch of five, four at a time | 1,110.6 s from the runner's start to every case settled; the first case's result after 348.9 s |
| Reuse between cases | none to measure: S11 was the only case that fetched |

**From the control's second run** (eight cases, four jobs at a time, 3,088.8 s from the runner's start to the
last case settled; the first case's result after 1,645.6 s):

| What | Measured |
|---|---|
| Rounds until ready | 1, 6, 6, 6, 6, 11, 11, 13: the median 6, 60 in all |
| Offline time in rounds that failed | 5,858.7 s: two thirds of everything the batch ran (rounds that ran through 1,001.9 s, the eight jobs themselves 1,772.0 s) |
| Fetching | 676 files, 162.4 MB, 4.8 s in all |
| Reuse between cases | 296 of the 676 files (57.5 MB) were taken from the runner's pool, fetched and verified by an earlier case's resolution: the first rounds of five cases named the same modules (a shared test-support project's class path) |
| A case, on average | 6.4 minutes of the batch's clock at four at a time; about 18 minutes of a worker's time |

So, three times now (S48: 0.2 %), fetching is not where a resolution's time goes: it goes into running the task once
for every level of the graph the cache lacks. The ceiling of ten fetch slots stays untested and is not the
thing to tune. What the measurements point at instead is the number of rounds: a fetch phase in which the build
tool resolves its own graph in one run, through a proxy that admits the authorised sources and nothing else,
would replace ten Gradle starts by one, and is the only way to get what Maven needs (it names one artifact a
failure). That is the first item of *What is left*, and it is a design decision the brief leaves open ("Use
those measurements to decide whether remote execution is worth adding").

## The scripts under `verification/`

`python3 jobs/script_inventory.py --write` lists every script under `verification/` outside the records
([`verification/scripts.md`](../../verification/scripts.md), and `scripts.json` for a program), with its callers
of every kind: the command lines of committed jobs (by the script's path, or from the folder the step runs in
or changes to), tests (by path, or by an import after the test put the script's folder on the import path),
other code, live pages, skills and settings, and, apart from those, the records of past runs (a brief, a
results page, a finding), which show that a script was used and keep nothing usable. Session logs are not
callers. Each row also has its owner (the campaign's folder), the last job that passed with it and the commit
that job ran at, and what would re-check it.

| Class | Scripts | What it means for a cleanup |
|---|---|---|
| shared runner code | 2 | `layout.py`, `capture.py`: loaded by path from `jobs/` and other tools. They stay |
| compatibility entry point | 1 | `pipeline.py`: every committed job's and note's command |
| test | 4 | |
| supported campaign replay | 42 | a test, a live page or code that is itself supported keeps it usable (this run's two gates and the Gradle gate's task among them) |
| historical-only tool | 38 | committed jobs ran it (28), or a run's record names it (7), or only such tools call it (3), and nothing live does. It stays where those jobs' commands find it: moving it breaks their replay |
| orphan candidate | 11 | no caller of any kind was found (10), or only orphan candidates call it (1) |

The first version of the inventory counted any page as a live caller, and said 77 supported and none
orphaned: this page's own list of candidates had made each of them "named by a page", and a mention of an
`audit.py` anywhere in a page that also named a campaign's folder made that campaign's `audit.py` supported.
Three rules came of it. A run's record is not a live caller. A page names a script on one line (its path, or
its file name with its folder's name), while code may build the path from parts. And a class is no stronger
than the callers that give it, followed from what is supported, so that two scripts that only call each
other support neither.

**What re-checks a script.** Of the 98, 9 rows have a test (the four test files are their own), 49 have a job
that passed with them (to run again at the commit it ran at, which the row gives), and 40 have neither: 19 of
the supported, 10 of the historical and the 11 candidates. "Supported" therefore says that something live names
the script, not that anything shows it still works.

**The two controls hold.** Each of the five scripts in `verification/triage/` is run by a committed job
(`jobs/test_script_inventory.py` reads that from the repository), and
`verification/test_merged_pr_qualification.py` is found as the caller of the campaign's `audit.py` and
`qualify.py`, which it imports after putting their folder on the import path.

**Nothing was removed or moved.** The orphan candidates are a list to look at, not a decision, and they are
listed in [`verification/scripts.md`](../../verification/scripts.md) and not here on purpose: this page is a run's
record, and a record that named them by path would be read by the next inventory as one of their callers. No
job, test, code, page or record names them by a path or a name the inventory recognises; a caller that builds a
path at run time from parts kept in data would not be seen. Removing any is a separate, reversible change through
the retirement register (`llm-dlc/retired.md`), by someone who has read the campaign.
The retirement check's live paths have covered `jobs/` since the first commit of this run.

**Decision.**

30. **A script's class is no stronger than its callers, and a run's record is not a caller.** The inventory of
    the scripts under `verification/` first counted every page as a live caller and found none orphaned, since
    this page listed the candidates. Records of runs (briefs, results pages, findings) now show use and support
    nothing, and support is followed from tests, live pages and code outside the inventory.

## Gate 1: the census

Measured at `b52a084f5d11` and again at this run's first commit (`c09de656`), with the same result:

- 1,906 job ids, each with a specification, a receipt and one index row; no duplicate, none unmatched; every index
  row's path is its receipt's.
- 1,469 passed, 420 failed, 17 error. On 2026-11-27: 172 rows, 105 passed, 62 failed, 5 error.
- Three jobs of 2026-11-22 have a flat specification and a result under its day.
- The seven index files are, to the byte, what the receipts give.
- No discrepancy.

**Found by the audit, not known before:** 947 kept outputs that receipts name are not in the commit. They belong to
19 jobs of 2026-11-06 to 2026-11-20. 945 have a path the repository's ignore rules leave out (655 compiled classes, 288 under a `target/` folder, 2 in
a `__pycache__/`), and 2 are over the 1 MiB a commit takes. None was sealed as an original: the
jobs predate the capture of originals. 944 of the files, 10 MB, are still on disk in the default checkout, as
ignored files of that one working copy; three are in no checkout of this machine. They are recorded as VF-080.

## Gate 1: retention

**The two risks, as they stood.** `execute` asked the archive to keep an unsealed earlier attempt, and cleared the
job's run directory whatever the answer. `prune_workdirs` asked whether the job's latest *captured* work directory
was verified, which is an earlier attempt's when a later one's capture failed. A third place had the second fault:
the brief queue's cleanup between two briefs removed a work directory when every original *of the job* was
verified.

**Whether history lost bytes this way.** The default checkout's `capture.log` holds one failure since capture
began: a `PermissionError` on 2026-11-22, sealing the work directory of job
`20261122-162529-spring-security-reachable-roles-and-publ`, a job the pipeline could not run (`error`). Its
receipt names a kept work directory that is no longer on disk and no original of it. The log has no line of the
rescue-before-reuse failing. What cannot be shown either way is whether a prune ever removed a later attempt's
unsealed folder: until now nothing recorded which attempt a folder on disk belonged to.

**What is built.**

- Every execution is an attempt with a record and folders of its own (`.state/attempts/ID/NNN-TOKEN/`), on disk
  before its first output. A rerun clears nothing. The result names its attempt and the ones before it.
- `recover` seals what nothing sealed, where it is: an attempt whose runner died, one whose capture failed, a
  staged result set aside, a run directory of the old layout. A runner does it when it starts.
  `recover --kept-outputs` seals VF-080's files from a working copy that still has them.
- `prune` removes a work directory only when the job's result is collected, the collected receipt is of that
  attempt or a later one, the original sealed from that very attempt is verified in the store, and the folder is
  still what was sealed. `prune --why` gives the reason for each that stays.
- A collect stopped after it wrote a result, or after that result was committed, is finished by the next one
  without writing the receipt again.
- The audit lists an interrupted or unsealed attempt, a result set aside and an unsealed old run directory as
  gaps until they are sealed.

**The simulations the brief asked for** (`verification/test_capture.py`, `AttemptsTest`, each on a real spool and
a store on disk):

| Simulation | What the test shows |
|---|---|
| A runner killed mid-step, then a rerun with a full spool | The killed attempt's log and work files are byte for byte on disk after the rerun, which ran in a folder of its own as attempt 2. The audit lists both attempts as only on this machine |
| Successful recovery | With room in the spool, `recover` seals both. The store gives back the killed attempt's log and its work file with the same bytes, under attempt 1 and the attempt's id |
| An older verified occurrence | Attempt 1 is stopped, sealed and verified. Attempt 2 fails with a full spool and is collected. The prune removes attempt 1's folder and keeps attempt 2's, "its originals are not sealed". After `recover` and an upload it removes that one too, and the store gives its file back |
| A work directory changed after it was sealed | Kept: "it changed since" |
| A collect killed after it wrote and sealed, then a commit | The next collect leaves the receipt byte for byte, releases the staged result and offers nothing to commit but the indexes the stopped one never wrote |
