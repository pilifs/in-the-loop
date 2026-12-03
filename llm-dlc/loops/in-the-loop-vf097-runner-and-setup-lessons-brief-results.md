# Make setup and resolution learn what three Java PR runs taught by hand: results

The brief is [`in-the-loop-vf097-runner-and-setup-lessons-brief.md`](in-the-loop-vf097-runner-and-setup-lessons-brief.md). One agent worked on it on 2026-12-03 in the workspace `in-the-loop-foundation-domain-streams`, from `develop` at `8ad95a68` (after entry 43, `in-the-loop-pr-intake-routing`, had landed). The code is in four commits, one a section of the brief: `yvwksmpw` (generation and landing), `oknmuvnm` (resolution and binding), `vnpxttmz` (setup defaults) and `skmupmzr` (the runner, and the pages all four share). The replays are jobs, submitted in the commit that first held this page. Nothing was pushed, checkpointed or promoted, and no source was added to the allowed list.

## Stopping point

The work is done when all of this holds, and each line can be checked from this page:

- every item of VF-097 that the brief names (1 to 6 and 8 to 14) is decided by the product and recorded where a later stage reads it, with the cheapest test that fails on the code before (*What was built* names them), tagged in `lib/tests/costs.json`;
- each replay of the brief's *Acceptance* ran as a job through the changed path with the hand settings removed, and this page has its receipt before and after, or the first blocker of a replay that failed for a reason the brief does not cover (*The replays*);
- VF-097 says, item by item, what was fixed with its commit and replay receipt, what moved to a finding of its own and what stays open, and `ARCHITECTURE.md`, `jobs/README.md`, the `/run-setup` skill and `llm-dlc/operating-notes.md` say the same as the code.

**It is not reached.** The first line holds. The replays are submitted and none has run: the pin jobs of the two replay setups wait for a runner (*The replays*, under *Where they stand*). VF-097 is updated when their receipts are in.

Not part of this work, and so no reason to continue it: VF-097 item 7 (JUnit #6281, settled), VF-099's restore-by-key archive and its switch from report to enforcement (a person's), VF-098's scratch review, and any case of the three setups beyond the twelve the brief's table names.

## What was built

### 1. The runner and disk (`skmupmzr`)

| Item | Before | Now | Test |
|---|---|---|---|
| 1 | Jobs were admitted whatever the free disk | Before it admits a job the runner measures the free space where jobs write (the smaller of the state's and the readiness store's filesystems), subtracts what the running jobs reserved and have not yet used (`resources.disk`, 2 GiB by default) and compares with `disk_floor` (64 GiB); once one job was held, admission stays held until `disk_recover` (96 GiB) is free again. `disk_mode = "report"` here: the job starts all the same and the admission is one line in `verification/.state/disk-admissions.jsonl`; `enforce` is a person's switch in `verification/pipeline.toml`. Each result records the most its attempt held on disk (`disk`), and collection keeps it | `jobs/test_disk_admission.py`: `TheFloorsDecision`, `AJobsReservation`, `WhatIsMeasuredOfAJob`, `TheFloorReportsFirst` |
| 1 | No pause, hold or drain | `python3 jobs/pipeline.py drain [--reason TEXT]` stops the admission of new jobs for the whole repository; the running ones finish and are collected. `admit` is its inverse. The mark is in the store every workspace shares, with who asked, when and why, and `view` and `status` show it with each waiting job's reason. The keeper of a run's queue starts no runner while it holds | `jobs/test_disk_admission.py`: `TheDrainMark`, `ADrainStopsAdmissionAndNothingElse`; `llm-dlc/tools/test_queue_keeping.py`, *no runner is started while admission is stopped…* |
| 2 | `prune` kept a failed attempt whose outputs original was `missing_input` for good | It releases one when its result is committed and a later job of the same work superseded it and settled, and only then. `prune --dry-run` lists each with its bytes and the rule that releases it, as text and as data | `verification/test_pipeline.py`: *a failure whose outputs were never captured goes once…*, *prune's dry run names each such attempt…*, *committed is what the latest commit holds…* |

### 2. Resolution and binding (`oknmuvnm`)

| Item | Before | Now | Test |
|---|---|---|---|
| 3 | Five rounds, then `round-limit`, whatever the progress | A resolution goes on while a round asks its door for something new and ends when one asks for nothing new; 50 is the backstop, and an operation's `rounds` only lowers it. When two rounds in a row each brought something, the door is opened again before the next, so a round finds more than one layer; the door's init script gives Gradle's requests 30 minutes (the first fetch runs had failed on Gradle's 30 s read timeout while the door's own request waited in the machine's fetch queue); the template's Gradle command carries `--continue`. The receipt's `resolution` says the rounds and fetch runs, the ceiling and whose it was, what each round asked for that was new, and why it stopped | `jobs/test_door.py`: *a resolution goes on while its rounds ask for something new…*, *after a second round that still brought something the door is opened again…* |
| 4 | A kept Gradle home remembered its first misses; the workaround was an empty home a run | Between rounds the resolver clears what each Gradle home in the task's scratch folder recorded of its lookups (`caches/modules-2/metadata-*`) and nothing else, and the receipt says what was cleared | `jobs/test_door.py`: *a home the tool keeps between rounds is made to forget…*, *only a Gradle home's records of lookups are cleared…* |
| 14 | An archive was its bytes' digest alone | `jobs/archives.py`: an archive's identity is its bytes' digest and its entries digest (the names and contents, whatever their times and order). A receipt records both for each archive of the bundle, each output that is one and each archive an inventory output lists. A binding check says at which level two records are bound (`archive` or `entries`), and names the entries that differ when they are not. The project worker binds a fresh build to setup's archive at the level of its entries; the task template binds the job's own build to the build its resolution proved, and each step runs the control on an archive it kept (`bindingControl`): packed again it must be bound by its entries, with one class changed it must not be | `jobs/test_archives.py` (5); `jobs/test_readiness.py`, *an archive of the bundle is recorded with its entries…*; `llm-dlc/tools/test_project_pr.py`; `jobs/test_case_task.py`, the control in the fix step; `jobs/test_template.py`, the record's `binding` |
| 12, part 3 | A SNAPSHOT a resolution fetched was gone once its repository expired it | A file a repository may change that was fetched from outside is kept by the runner as it was, and stands in only when its repository later answers that it no longer has it; the receipt then says so. `readiness.py keep-snapshots` keeps those of the bundles a machine already published | `jobs/test_door.py`, *a snapshot its repository has dropped is served from what this runner kept of it* |

### 3. Setup defaults (`vnpxttmz`)

A case says `"template": "landed-tests"`, and `python3 jobs/setup.py expand REQUEST` writes its tools, its task and its spec (`FOLDER/cases/CASE.json`) from the mirror at the pins, the repository's build profile and this machine's JDKs. The task's step is `jobs/case_task.py`, and what it decides it writes into `tests-STEP.json` under `decisions`, which the setup record repeats.

| Item | Before | Now | Test |
|---|---|---|---|
| 5 | `git clone --shared` from the bare mirror: 45 of 47 tasks withheld | The step fetches the pin by its id at depth 1 into a repository of its own; `/run-setup` and `jobs/README.md` say that it is the one checkout that works in the sandbox, and why. The pin job says how many objects of a pin's tree a mirror lacks (a partial or a shallow clone), before a task is asked for | `jobs/test_case_task.py`, the fix step on a mirror whose pins no branch reaches; `jobs/test_template.py`, *a mirror that cannot serve a pin says so at the pin…* |
| 9 | `-DargLine=-javaagent:…` by hand | Byte Buddy's agent is loaded at the start of every test JVM whose class path holds it, and `agentPreload` records how many JVMs loaded which jar. The build's `argLine` is not touched: Maven's JVMs get a small agent of the step's own through `JDK_JAVA_OPTIONS`, which finds the resolved agent on the JVM's class path (through Surefire's manifest-only jar too); a Gradle test task gets `-javaagent:` from an init script | `jobs/test_case_task.py`, *the preload agent hands a made-up byte-buddy-agent the instrumentation…* |
| 10 | `CASE_PARENT_TESTS=none` by hand | The landed classes are the changed test files that exist at the fix. The parent side is build-only by itself where the parent has none of them or its copies run no test (`parentSide`: `absent` or `ran-nothing`). A landing that changed no test class is a task at the level `builds` | `jobs/test_case_task.py`, *the parent runs its own copies and is build-only by itself…*; `jobs/test_template.py`, the Gradle case |
| 11 | Settings in one setup's `make_request.py` | `jobs/profiles/OWNER/REPO.json` (`itl-build-profile/v1`): each setting with its reason, the revisions it was seen at, the judgment that introduced it, and a condition where it holds for some pins only. Ten profiles carry what the three setups learned. The step says which settings it applied and why one was not, and the record repeats it | `jobs/test_template.py`, *the profiles on file…*, *a profile's problems…*; `jobs/test_case_task.py`, `settled` and the fix step |
| 12 | Released inputs by a judgment made again each run | `python3 jobs/setup.py fallback REQUEST CASE` takes one step of a ladder a call: first the task `exact-sources` (the changed module compiled from its exact pinned sources, resources and version template with `javac` against the dependencies its own POM states), and only where that is withheld too, the released inputs beside the pin's own version, under the user's standing decision of 2026-11-26. Each step records its judgment call with the condition the claims then carry | `jobs/test_template.py`, *the ladder…*; `jobs/test_case_task.py`, *the exact-sources build…* |
| 13 | A JDK aliased, withheld for, or swapped | A JDK a build's toolchain or a claim names is this machine's when the machine holds that release, and is otherwise a tool of the kind `jdk-distribution`, pinned by its publisher's checksum like a Gradle distribution and fetched by a resolution. `python3 jobs/setup.py hold-jdks REQUEST` holds a fetched one as a folder, which the next `expand` finds and the role gate of entry 43 (`llm-dlc/tools/project_environment.py`) reads as it reads any JDK: one mechanism, not two. The step checks each JDK to be the release the spec names before anything is built on it. A JDK is offered as another version only where the case names the alias with a judgment call on record that a domain agent may not rely on the build's toolchain | `jobs/test_template.py`, *a JDK distribution is pinned by its publisher's checksum and a fetched one is held as a folder*, *a JDK is offered as another version only by a judgment on record…*; `jobs/test_case_task.py`, *a JDK that is not the release the spec names is not used in its place* |

### 4. Generation and landing (`yvwksmpw`)

| Item | Before | Now | Test |
|---|---|---|---|
| 6 | A generated brief wrote each case alone | `python3 llm-dlc/tools/earlier_work.py LIST` reads no network and runs no model. For each repository of a list of pull requests it finds the catalog examples, the records under `verification/projects/`, the setup records and results pages, and a small registry (`verification/projects/earlier-evidence.json`) for evidence that names no repository; from the pins in this machine's mirrors it says which cases touch the same file, the same test class or the same package, and proposes a shared fixture for those. The generation prompt calls it before the brief is written, keeps its document beside the brief (`NAME.earlier-work.json`) and asks the run to record what it reused and at which revision | `llm-dlc/tools/test_earlier_work.py` (19) |
| 8 | The inventory was rendered by hand after a landing | `landing.py` renders `verification/scripts.md` and `scripts.json` after a landing, in a follow-up commit of its own, and only when the landed line has a script the inventory lacks or lacks one it lists (the comparison takes about 0.1 s, the render about 65 s). A render that fails is reported and the landing stands | `llm-dlc/tools/test_landing.py`, class `TheScriptInventory` (3) |

## The replays

Two setups hold them, both written by `setup.py expand` from a request whose cases say `"template": "landed-tests"` and nothing else, except Guava #8921, whose case names what only it can know (the exact JDK its claims are about, and the class to run, since its landing changed no test):

- [`verification/setups/vf097-replays`](../../verification/setups/vf097-replays/request.json): ten cases, on JDKs this machine holds;
- [`verification/setups/vf097-replays-jdks`](../../verification/setups/vf097-replays-jdks/request.json): Caffeine #1982 and Guava #8921, whose JDKs (Temurin 26, 27 and 17.0.10+7) are asked for by checksum. They are a batch of their own because a tool nothing can pin blocks a whole pin, and the publisher's index is asked for the first time here.

No request names `rounds`, a Gradle home, an `argLine`, a parent mode, a build flag, a released input or an alias.

| Item | Replay | Before (the three setups, 2026-12-01 and 02) | After | Shows |
|---|---|---|---|---|
| 3 | Spring #37593 | withheld `4941d17f20b1` (`round-limit` in round 7, under the 6 rounds the batch set over the default 5; its fetch run had failed after 1,045 s); ready `1e4bcb726765` once the setup gave the task 16 rounds by hand (in round 1: that time the fetch run went through) | pending | |
| 3 | Spring #37718 | withheld `3fa20eafbf95` (`round-limit` in round 7, the same way); ready `81cfa42f` with 16 rounds by hand | pending | |
| 4 | JUnit #5852 | withheld `237d9ad439cf` (`no-progress` in round 6, with a kept home); ready `5ef3f3779945` with an empty Gradle home a run. Its receipt measured no disk; VF-097 records about 20 GB for five such resolutions at once, about 4 GB each | pending | |
| 9 | jackson-databind #6241 | withheld `6ece5977139d` (seven Mockito tests); ready `b6b1bc90` with `-DargLine=-javaagent:…` by hand | pending | |
| 10 | jackson-core #1636 | ready `757c7311` with `CASE_PARENT_TESTS=none` by hand | pending | |
| 10 | Avro #3822 | ready `c5fd8072` with `CASE_PARENT_TESTS=none` by hand | pending | |
| 11 | Lucene #16382 | ready `c4b2af67` with J12's `.gradle/tmp` in the setup's `make_request.py` | pending | |
| 11 | Log4j 2 #4245 | ready `4066c5c8` with J13's `-Dxml.skip=true` and J18's `java9` modules by hand | pending | |
| 12 | jackson-core #1619 | withheld `b4f90595` (`fetch`, `absent`: `tools.jackson:jackson-base:3.1.5-SNAPSHOT`); released inputs by J16; exact sources by the domain agent's own script | pending | |
| 13 | Caffeine #1982 | withheld by J11 for want of a JDK 26 | pending | |
| 13 | Guava #8921 | ready `f5bd5525` on Temurin 25 offered as 27 (J8) and 17.0.21+9 for the claims' 17.0.10+7 (J9); the exact JDK fetched later by the domain agent (`e8f19222`) | pending | |
| 14 | Kafka #24440 | landed `c55f0ef1`, caller `c0d0a119`: 9 archives a side differed by bytes; bound by a retained-runtime operation `c1dae5bd` made by hand | pending | |
| 1, 2 | the wave these make; a fixture | | pending | |
| 6 | the lookup on the list of `java-pr-project-depth` | each case alone | done, read-only: every pin was in the mirrors (50 of 50 cases). It puts Spring #37394 and #37401 together (the same test class, `CompositeMapTests`) and Commons IO #874 and #905 in one package, points #905 at example 338 and at the Proof Workflow's control on `BOMInputStream`, Lucene #16582 at example 403, and lists the Log4j 2 registry entry | the proposals are in the lookup's document, by id |
| 8 | a stand-in landing | rendered by hand five times | done: `test_landing.py`'s three inventory tests land a line with a new script on a throwaway repository with the real `script_inventory.py`, and the row is there in a commit after the landing | |

### Where they stand

Submitted on 2026-12-03, in the commit that first held this page, and waiting for a runner (a run's agent starts none):

| Job | What it is |
|---|---|
| `20261203-000000-vf097-replays-pin-pin-2fa7f020` | the pin job of `vf097-replays` (batch `vf097-replays-pin`) |
| `20261203-000000-vf097-replays-jdks-p-pin-ea4b9035` | the pin job of `vf097-replays-jdks` (batch `vf097-replays-jdks-pin`): **blocked**. It pinned Temurin 17.0.10+7 by the checksum beside its file, and the publisher's API answered HTTP 403 when asked for the latest 26 and 27. Fixed in the commit after (the publisher's repository of releases is asked instead) and asked for again as `20261203-072954-pin-the-inputs-of-the-setup-vf097-replay` |
| `20261203-072159-vf-097-items-1-and-2-replayed-the-free-d-2072b24e639f` | items 1 and 2: `jobs/test_disk_admission.py` (19 tests) and the three prune tests of `verification/test_pipeline.py`, each on a throwaway repository with a stand-in for the machine's free disk. This machine has 821 GiB free, so its real queue cannot reach the 64 GiB floor; the wave of the replays' own resolutions gives the real figures (free space, reservations, each job's peak) |

What follows, each step a command of `/run-setup` and nothing by hand: when a pin has settled, `setup.py lock`, `expand` again (it should change nothing), `tasks`, the tasks' manifest submitted, and `record` once the tasks have settled; `setup.py fallback` for jackson-core #1619 when its `landed-tests` is withheld for the SNAPSHOT that has gone; `setup.py hold-jdks` for the JDK batch. Then this table's *After* column, and VF-097.

## Found on the way

- **An independent reading before anything ran.** A second agent, read-only, compared the template with the three setups' `case_task.sh` and `make_request.py` and ran its selection on the twelve pins. It confirmed nine cases as equivalent and found what the port had lost for three, each fixed before the template's commit with a test: Kafka's `-PmaxParallelForks=1 -PmaxScalacThreads=2` (now a setting of its profile), the JDK 25 Caffeine's build logic is compiled on (the template now reads the toolchain of `buildSrc` and of a build the settings include) and the 11 its tests start on (its profile), a build-only case that still promised tests, test resources laid on the parent as text and not byte for byte, a job's Gradle home and distribution left among its outputs, an expansion run again that kept the repositories of the one before, and a JDK `hold-jdks` refused left unpacked.
- **Item 8's premise.** The finding says `landing.py` re-projects `lib/tests/costs.json` in the landing's own commit. It does so in a follow-up commit, for proof-line workspaces only; the inventory follows that form.
- **Item 10, jackson-core #1636.** The landing has two test classes. One is absent at the parent and one is there, so the parent is build-only only if its copy runs nothing; otherwise it runs that class and the record names the absent one (`notAtThisPin`). The setup's `CASE_PARENT_TESTS=none` had hidden the difference.
- **Item 3's cause.** The Spring receipts show why they needed so many rounds: the fetch run behind the open door failed on a read timeout, and each closed-door round then found one layer. Progress as the stopping rule would have been enough to make them ready; the longer timeout and the reopened door are what make them need fewer rounds.
- **Item 2, today.** `prune --dry-run` on this machine's real state lists nothing under the new rule: the ten folders of 2026-12-01 were deleted by hand then. The rule is shown on the fixture.

## For the user

- **No source waits for you.** The first pin of the JDK batch asked `https://api.adoptium.net/` (not on the allowed list, so under the warn rule) for the latest Temurin 26 and 27, and was answered HTTP 403. Setup now asks the publisher's repository of releases under `https://github.com/adoptium/`, which you allowed on 2026-12-02, so no new source is needed; `python3 jobs/pipeline.py sources` may still show the one request of that first pin as a proposal, which you can leave or decline.
- **Enforcing the floor is yours.** `disk_mode = "report"` in `verification/pipeline.toml`; `enforce` makes the runner defer. The log to calibrate from is `verification/.state/disk-admissions.jsonl`.
- **`drain` and `admit` are public commands** for a person or a watcher. No real drain was made here: the replay is on throwaway repositories.
- **Two warnings of `sync.py check`**, as before this run: the allow-list proposal `ebd90916` (a long token of letters and digits in a session log, proposed in an earlier run) waits for `sync.py allow approve`, and this session's log has the same kind of finding, which the proposal covers.

## Left

- **The step's Gradle command line has no stand-in test.** `jobs/test_case_task.py` runs whole steps with a stand-in for Maven; the Gradle branch (the distribution unpacked from the view, the kept home, the init scripts, `--continue`, failures allowed at a parent) is read against the three setups' scripts by the independent reader and first runs in the replays.
- **A tool nothing can pin blocks the whole pin of a request**, the cases that do not use it included. That is why the JDK cases are a batch of their own. A block for the cases that name the tool alone would be a change to the lock, and is not built.
- **A feature-only JDK is the publisher's latest release of that version on the day of the pin.** The lock records which (`version`, `sha256`, `resolvedBy`), so a later setup can name it exactly; nothing keeps two setups on the same one unless they do.
- **`exact-sources` covers a module whose POM states its dependencies' versions.** A dependency whose version only the gone parent managed is named in the step's record as not on the class path, and the compile then says what it lacks.

## Reproduce

```
python3 lib/tools/test_costs.py run --from 8ad95a68          # the tests of everything the brief changed
python3 llm-dlc/tools/earlier_work.py --help                  # the lookup; it reads no network
python3 jobs/setup.py expand verification/setups/vf097-replays/request.json    # writes nothing when nothing changed
python3 jobs/pipeline.py batch vf097-replays-tasks            # the replays' jobs, one state each
python3 jobs/pipeline.py prune --dry-run                      # what prune would release, and its bytes
python3 jobs/pipeline.py status                               # the floor's figures, and a drain if one holds
```
