# Setup as a tool: results

The record of the run on [`in-the-loop-setup-as-a-tool-brief.md`](in-the-loop-setup-as-a-tool-brief.md) (queue
entry `setup-as-a-tool`, 2026-11-28; Claude Fable 5.2, session `43b290ac`, in the workspace
`foundation-domain-streams`). It follows the brief's five gates. Each row says what is in the repository, with the
commit, and what is still open. The operator's page is [`jobs/README.md`](../../jobs/README.md#setup-as-a-tool), and
the skill is [`/run-setup`](../../.claude/skills/run-setup/SKILL.md).

## Where the work stands

| Gate | State | What is in the repository |
|---|---|---|
| 1. The door and the fetch run, on fixtures | done | [`jobs/door.py`](../../jobs/door.py) and the fetch run in [`jobs/readiness.py`](../../jobs/readiness.py) (`xklmpowmnkrp`): the made-up nested build is ready after **two starts** where rounds take three, and a tool that names one artifact a failure, with a closure of twenty, after two where rounds take twenty-one. Four controls with nothing published (a source that is not allowed, a checksum that does not match, no connection but the door, a fetch run that brings nothing). With it C9, C14, B13 and the door's own redirect test (`yrvulqtzmqkt`). On a real build: Spring Boot's core module behind the door, **24 of 24** checks (`lotvtryuxoll`, job `20261128-174738-a-real-gradle-build-resolves-behind-a-re`) |
| 2. S48 without the copy in its `reads` | done; **the closure is resolved through the door from Maven Central** since the door-online run (2026-11-29, below). Until then it was served from a local copy that stood for Central | The gate `door-maven-war` (`lotvtryuxoll`, `pkstkvysqykm`): **28 of 28** checks (job `20261128-180048-s48-with-no-copy-in-its-reads-a-maven-pl`). The Maven plugin's closure came through the door in one fetch run, which rounds cannot do; no declared folder, no copy step. Run again on the door as reviewed (job `20261128-192124-s48-with-no-copy-in-its-reads-a-maven-pl`): 28 of 28. Removing the qualification is the follow-up run's first case |
| 3. `/run-setup` and its tools | done | [`jobs/setup.py`](../../jobs/setup.py), the skill, the input lock and its schema, the setup record read by `single_run.py notes`, the setup template and the `/orchestrate-run` setup page rewritten around the skill, C6's last part, the stand-in command for a repository that is gone, and Codex parity (`kqpsoykvnwsl`, `tmnmorysnumz`). Its test takes one request through the pipeline in a throwaway repository, with a mid-proof ask for the same case |
| Before gate 4: the cheaper checks | done | Every control of gates 1 to 3 rerun with its guard taken out: 25 mutations, each control fails without what it guards. One fresh reader on the door's verification and the offline proof: ten findings and five controls that guarded nothing, each fixed with a test, and those 35 controls rerun without their guards. See *Before gate 4* |
| 4. The acceptance test: the S batch's 47 offline cases | **run: 46 of 47 ready, S19 withheld** | The user said during the run (2026-11-28) that this gate is the batch's 47 offline cases and that the 14-case job is a sample, "never as the acceptance result"; the brief as committed had sized the gate as that sample. **The whole batch** (job `20261128-213300-the-s-batch-set-up-as-a-tool-its-47-offl`, one request, 2 h 41 min at three builds at a time): **43 of 47 ready after one fetch run and one offline run each,** and each of their jobs ended as its last job of 2026-11-27 did (40 passed, 3 failed on the transplant alone); nothing asked outside the machine. Of the four withheld, three were faults of the gate's own stand-ins, repaired and run again (job `20261128-233800-three-s-cases-the-whole-batch-run-left-w`: S20, S23 and S26 ready, their jobs as then), and one is the case's own: **S19's test asks a server on the internet,** so it is no offline case, and it passed on 2026-11-27 because that job had the network. **The sample** (job `20261128-193627-the-acceptance-sample-of-setup-as-a-tool`, 22 of 22 checks): fourteen case setups, thirteen ready, S16 withheld; the eight cases measured by rounds took 16 runs of their task where rounds took 60. See *Gate 4* |
| 5. Adopt | done | `jobs/README.md`, `ARCHITECTURE.md`, `CLAUDE.md`, the skills and the operating notes moved with each change; VF-070, VF-072 and VF-076 updated; the review at the end by two fresh readers, the second in two passes, each finding fixed or listed (see *The review at the end*); the [brief for the follow-up run](in-the-loop-door-online-follow-up-brief.md), for the user to review and queue |

**Tests.** Each commit ran the tests its change selects (37 of 37 files and 35 of 35 for the two larger ones; 16
of 16 for the first end-of-run reader's fixes; 21 of 21 when `CLAUDE.md` changed; 17 of 17 with the whole batch's
record). The gates' own scripts under
`verification/merged-pr-links/s01-s50/` are read by no test: their jobs are what exercises them, and the two
repairs to the mirror and the task script were each tried without a build before the job that shows them. The
whole default run is owed at a promotion and was not run on this line. The flaky test of
`verification/test_pipeline.py` did not show: twenty runs of the file on a snapshot of this line, 53 tests each, all
passed, while two gate jobs and other tests ran on the machine.

**The runner at work was the landed code** throughout. What a job's own step runs (the resolver, the door, the
fetch run, `setup.py`) is this line's, from the job's commit; the changes to the runner itself (C9, C14, B13, the
keeper) are shown in throwaway repositories and take effect in the default checkout when the line lands.

## Decisions taken in the run, with their reasons

| Decision | Why |
|---|---|
| **The proof runs behind the same door, closed,** and not on files laid into the task's home (the brief's `layout.home`) | Three tools refuse files laid in place. Spring Boot's build starts an embedded Maven 3.6.3 with HTTP transport only and no file transport; a Maven local repository names its metadata by repository id, so files fetched under one id are not found under another; an offline Gradle reads a remote repository's modules only from its own cache, keyed by the repository that supplied them. A closed door replays the fetch run's requests against the base and what was staged, with no upstream, inside the task's network namespace. Readiness is still decided only by a run with no network. A consumer job's steps run behind a closed door of their own, from the published bundle |
| **The door lives in the resolver's process, and its listening socket is made inside the sandbox** | The task's namespace has loopback alone, so nothing outside it can be connected to. `door.py enter` binds inside the namespace and hands the socket out over an inherited socket pair; the resolver answers on it with the host's network. No bridge, no second namespace, no privilege |
| **What the base already holds is served as it is** (`door.held`) | A fetch run over a populated cache would otherwise fetch everything again. The Gradle gate asked the door for 577 paths and fetched 5 files; S48 asked for 2,008 and fetched 241 |
| **A fetch slot is a fetch run that may ask outside** (B13) | The scheduler counted slots for a whole job, and no test named them. The thing worth limiting is how many build tools ask outside at once; the resolver takes one of the machine's slots for as long as the fetch run lasts, and a run whose repositories are all on the machine takes none |
| **Setup is two submissions, pin then tasks** | An operation carries the lock's digests (a JDK's tree under `reads`, a distribution under `pinned`), so it cannot be written before the pin job has run. The lock is composed by a command from what the jobs wrote, wherever their result is recorded, so that an agent in another workspace than the runner's has it without a merge |
| **Signatures are checked with `gpgv` and `ssh-keygen`, on a keyring made of the batch's own keys** | No agent, no `dirmngr`, no key server and nothing left running: the earlier setups had to stop a `gpg-agent` that kept a loop's scope alive. A key that is not held is a recorded state, not a lookup |
| **A released input is a release that holds every changed main source file byte for byte.** One that holds some is withheld, with how near it came | The rule the O and P setups applied by hand. S16 shows why it must not be loosened silently: its landing's files changed again before the next release, and the nearest release holds 3 of 11. Using it all the same is a judgment call the agent records, and is then evidence of another kind |
| **The sample's gate plays the watcher's one part and reuses the task table of 2026-11-27** | The gate measures the recipe: which jar projects and test classes a case needs was the setup agent's judgment then, and is recorded as that in each request. A real setup phase has an agent making those calls |
| **S49's pins are pinned with the sample** | Of the batch's 100 pins one is signed. Without it the sample would have checked no real signature |
| **Gate 4 is the whole batch, and the 14-case job is a sample of it** (the user, 2026-11-28, in the run's continue message after the sample ran) | The brief as committed says the acceptance test is a representative sample and that the 47 cases are a later run's, which the user had chosen that morning. After the sample they wrote: "Gate 4 of the brief asks for the S batch's 47 offline cases, set up through `/run-setup` from the retained mirror and compared with 2026-11-27, with each case's report (tool starts, wall time, files, readiness level, job outcome). The 14-case job (20261128-193627) is a sample: record it as such, with gate 4 partial, never as the acceptance result. Then run the 47, or say plainly why you can't and what that leaves unproven." This page follows the later words. The brief's own text is unchanged, with a dated note at its gate 4 |
| **The whole batch is one request, from the pins** | A setup phase calls the skill once for a batch, so the 47 are one request, one pin job, one lock, one admission of 47 resolutions and one record. Each case starts with empty dependency caches and resolves from the folder of everything the retained S cache holds, as the sample's five did. The eight from the first pass's state are not run again: that like-for-like with rounds is the sample's, and stays one |

## Gate 1: the door and the fetch run

**The design.** A resolution of an operation with a `door` first runs the task's own steps once in the clean
sandbox it has today (an empty home and `/tmp`, the base and the declared `reads` read-only), where a repository
door on `http://127.0.0.1:18480/` is the one thing that answers. `door.tools` says how the tool is pointed at it:
for Maven, a `settings.xml` in the run's home with a mirror of everything; for Gradle, the view's init script,
which sends every Maven repository of the build, its settings, its plugin management and its build scripts there.
The door answers from what is staged, from what the base holds (`door.held`), and otherwise from the operation's
repositories in their order (each through its stand-in, where the machine has one), under the fetcher's own rule
(`authorise`, every redirect checked, one queue for requests outside the machine, the pool). It verifies each
file by the repository's checksum and stages it; a file with no checksum reaches the tool and is never staged; a
request to a source that is not allowed is refused and named. Then the rounds, behind the same door closed. What
a closed door could not serve is known by its path, and is asked of the repositories before the next round.

| On fixtures ([`jobs/test_door.py`](../../jobs/test_door.py), 15 tests then, 23 since the review before gate 4) | Seen |
|---|---|
| The made-up nested build | ready after one fetch run and one offline run; by rounds, three |
| A tool that names one artifact a failure, closure of twenty | two starts; by rounds, twenty-one |
| A source the machine may not ask | refused at the door, named in the receipt (`asked`), withheld at `fetch` as `unauthorized-source`, nothing published, no offline run started |
| A file that is not what its repository's checksum says | not served, withheld as `digest-mismatch`, nothing published |
| A direct connection from inside the fetch run | the probe inside the sandbox sees loopback alone and no connection to a public address; a door that cannot be shown to be the one thing that answers ends the resolution (`door-unenforceable`) |
| A fetch run that brings nothing the task needs | decides nothing: the rounds go on and make it ready |
| A file nothing vouches for | reaches the tool in the fetch run, is never in staging, and the resolution is withheld as `unverifiable` |
| A mirror that redirects to a host that is not allowed (R7, for the door) | not followed, with the address named |
| What the door asks outside | takes its turn in the machine's queue, is counted and listed (`fetchRun.upstream.outside`), and warns above the ceiling without stopping |
| Fetch slots (B13) | a fetch run that may ask outside takes one of the machine's; the eleventh waits; one whose repositories are on the machine takes none |
| A repository that is gone | asked for at its stand-in, never at its own address, and the receipt says which stood in |

**On a real build** (the gate [`door-gradle-module`](../../verification/merged-pr-links/s01-s50/door-gradle-module/gate.py)):
Spring Boot's core module at S48's parent pin, with `org.jspecify:jspecify` taken out of every cache, and no
`--offline`. One request, one resolution, two starts: the fetch run took 93.4 s and the offline run 91.1 s. Gradle
sent 1,710 requests to the door for 577 paths; 566 were answered from the base's own Gradle cache, 5 files
(12,608 bytes) were fetched from a folder of this machine against their checksums, and 6 were answered "not
there" (the JAR Gradle probes for beside a plugin's marker). The consumer's job compiled the module behind a
closed door of its own, and its output is byte for byte the resolution's. Two controls were withheld with nothing
published: Maven Central as the only repository on a machine that allows no outside source (refused by name, no
offline run started), and a repository that has nothing (`absent`). By rounds the same build took one failed
round of 21.1 s and one of 69.1 s: here the saving is small, because one library was missing. What the gate
shows is the adapter, on a build with settings plugin management and a `buildSrc`.

**The runner's findings fixed with it** (`yrvulqtzmqkt`), each with a test that fails before its fix: a job with
a step that was not started because the runner was stopped is `cancelled` and runs again (C9); a collect does not
prune where the runner is told to keep every work directory (C14); a fetch slot is a fetch run (B13).

## Gate 2: S48 without the copy in its `reads`

S48's delayed setup passed only with a copy of the home's Maven repository declared under the operation's `reads`
(maven-plugin-plugin 3.6.1 and what it needs), which each step copied into its empty home. The gate
[`door-maven-war`](../../verification/merged-pr-links/s01-s50/door-maven-war/gate.py) is the same task with no such
read and no copy step. The operation has a door for both tools: the Gradle build resolves there, and the Maven
that the build starts for its plugin's descriptor reads the door's settings in its home and asks there too.

**How the copy was served.** `~/.cache/in-the-loop/readiness-gates/s48-home-m2/repository` is a Maven *local*
repository, not a remote one: it has `_remote.repositories` markers and no `maven-metadata.xml`. The gate reads it
in full against the digest the earlier gate recorded (`6780dd401eda…`), then serves it on the machine's loopback
as a repository that stands for Maven Central: the 282 artifacts with the `.sha1` beside each, the markers hidden,
and the pinned Maven distribution at its path in Central's layout. The door's second repository is a folder with
every module version the retained S cache holds, which has the BOM the base is laid without.

| | Seen (job `20261128-180048-s48-with-no-copy-in-its-reads-a-maven-pl`, 28 of 28 checks) |
|---|---|
| Starts | one fetch run (364.5 s) and one offline run (328.0 s). By rounds with the declared copy: 61 s and 262 s; by rounds without it: not possible, since Maven names one artifact a failure. **The seconds are not a measure of speed:** the job had 4 CPUs and its step was held back 13 m 03 s of its 21 m 47 s by that quota (the job's own `attention`), so only the count of starts compares |
| What the door was asked | 10,932 requests for 2,008 paths: 1,725 from the base's own cache, 241 fetched, 42 "not there" |
| What came through the door | 240 files (10,772,864 bytes) of the plugin's closure from the stand-in, each against the `.sha1` beside it; 1 BOM from the folder; and the pinned Maven distribution by the operation's digest. **Everything of the stand-in's 240 is what the door would have asked Central for**; the gate's record lists the paths (`throughTheDoor.fromTheStandIn`) |
| Outside the machine | nothing asked, nothing unverified, nothing refused |
| The proof | the offline run passed behind the closed door, and the consumer's job, in an empty home behind a closed door of its own, read the four WARs: its readbacks are the committed ones. This job's record counts 3,763 at the closed door (3,437 from the base, 242 staged, 84 not there): each of the task's two steps runs behind a closed door of its own, and the resolver of that commit counted a path once for each step that asked for it. Since the first review's fixes (`wkmtyptxlqrv`) it counts a path once, and the rerun (job `20261128-192124-…`) has the same 2,008 paths in both runs: 1,725, 241 and 42 |
| Controls, each withheld with nothing published | a wrong digest for the pinned distribution (`digest-mismatch`); a plugin POM that is not what its checksum says (`digest-mismatch`); the closure in no source (`absent`) |

**What it shows:** a Maven plugin's closure resolved by one fetch run through the door, with no copy step and no
declared read. **What it does not:** the bytes are still the copy made on 2026-11-28, verified by the checksums
inside that copy. The qualification of the earlier gate changes from "a declared folder" to "resolved through the
door from a local copy", and is removed when Maven Central serves the same closure.

**Update 2026-11-29, the door-online run** ([results](in-the-loop-door-online-follow-up-results.md)): **Maven
Central has served the same closure, so the qualification is removed.** The operation's repositories became this machine's
S mirror, then `https://repo.maven.apache.org/maven2/`, and the pinned distribution moved to Central's own address
(resolution `20261129-014547-resolve-48822672963f-build-and-read-the`). It was ready after one fetch run and one
offline run, as forecast to the request: 523 requests to `repo.maven.apache.org` alone and 240 files of 10,772,864
bytes. Each was verified by its `.sha1`, and each is the same by SHA-1 as the copy's file of that path. 42 paths
were absent, by name, and there was no warning. The consumer passed on the bundle with the committed readbacks
(`20261129-021203-read-s48-s-upstream-maven-plugin-wars-on`). The copy is an input of nothing of S48's now.

The gate's first run failed after 1.8 s: it and the Gradle gate started together and both built the folder of the
S cache's modules. The helper now tolerates another builder (`pkstkvysqykm`), and the rule is in the operating
notes.

## Gate 3: `/run-setup` and its tools

| Part of the brief | What was built | Where it is tested |
|---|---|---|
| A1, the skill | [`.claude/skills/run-setup/SKILL.md`](../../.claude/skills/run-setup/SKILL.md): seven steps, what it never does, and the commands. A working agent may use it in Claude Code and in Codex (`agents/openai.yaml`, a link under `.agents/skills/`); `agent_client.py instructions --client codex` reports no problem and lists it for work turns | the parity check itself |
| A1, the command | [`jobs/setup.py`](../../jobs/setup.py): `check`, `pin`, `lock`, `tasks`, `add`, `judge`, `record`, and the two job steps (`pin --run`, `released --run`). It writes manifests and records; a session's use of it fetches, clones and builds nothing | [`jobs/test_setup.py`](../../jobs/test_setup.py), 15 tests then, 25 since the review at the end |
| A2, the input lock | `itl-input-lock/v1`, [`jobs/schema/input-lock.schema.json`](../../jobs/schema/input-lock.schema.json): revisions by commit id, checked to be in the mirror, with the state of each signature; tool distributions by digest with who says it; JDKs by their tree; released inputs with their evidence. An operation names the entries it uses and its receipt repeats them | the lock against its schema; an operation written from a lock; the receipt's `lock` after a real resolution |
| A2, signatures | `gpgv` and `ssh-keygen -Y verify` against the batch's keys: `verified`, `failed` (blocks the pin), `not-checked` (key not held, with its id), `missing` | a made-up repository with an SSH-signed and an OpenPGP-signed commit, each also changed after signing |
| A2, the online path | `git clone --mirror` from the source's `url` under the fetcher's rule | a repository on loopback that counts as outside: cloned when allowed, refused by name when not, with nothing asked |
| A2, a wrapper's distribution (B7) | pinned from the revision's own wrapper properties, by the build's digest or the publisher's checksum, and carried to the task as a pinned input | the end-to-end test: the build pins none, the publisher's checksum does, and the task finds the file |
| A3, released inputs | a job that matches changed main source files against a release's sources artifacts by git blob id, across the release's modules | a release that matches, one that differs in one file, one that cannot be read, and two modules |
| A4, replacements | `python3 jobs/pipeline.py sources replace DEAD STAND-IN`, a person's command kept with the grants; the runner hands the stand-ins to a resolution; a request proposes one with its evidence | a request for a gone repository waits, an agent's attempt is refused, and after the person's entry it resolves through the stand-in |
| A5, the setup phase | [`setup-agent-template.md`](setup-agent-template.md) and the [`/orchestrate-run` setup page](../../.claude/skills/orchestrate-run/setup.md) rewritten: one request for the batch, no inline fetch or build, judgment calls recorded. `single_run.py notes` reads the record's section and refuses one that lacks any of its five | `llm-dlc/tools/test_single_run.py` |
| The setup record | five sections, always, written whole from the request, the lock, the queue's view and the receipts | the record with nothing pinned, with a ready task, with a withheld one, with a released input and with none |
| C6, its last part | the keeper says a request only the user can answer once, starts the runner for the other jobs, and starts none for the jobs that wait on that answer | `llm-dlc/tools/test_queue_keeping.py` |
| The gate's own test | one request through the pipeline in a throwaway repository: pin job, lock, one task made ready behind the resolver, its job, the record; then a domain agent's mid-proof ask for the same case, which adds one operation and one job, asks nothing again of the task that was ready, and appears in the record with who asked and for want of what. No command but the jobs' steps fetched anything | `ASetupThroughThePipeline` |

**Mid-proof, "for one S case, on fixtures".** The test's case is named S48 and stands for it: the task is the
made-up nested build with its stand-in tool, not Spring Boot's. The real S cases go through the same commands in
gate 4.

## Before gate 4: the cheaper checks

**Every control, with its guard taken out.** On a scratch copy of the tree, one guard at a time was replaced by
a no-op and the control's test run again: each passes as it is and fails without its guard. Gate 2's controls
are a job of real builds, so their guards were checked at the level of the same code on fixtures.

In this table and the two like it further down, *In* is the file the guard is in. The control is a test of that
file's own test file (`jobs/test_readiness.py`, `jobs/test_door.py`, `jobs/test_sandbox.py`,
`jobs/test_setup.py`, `jobs/test_delayed_setup.py`, `llm-dlc/tools/test_single_run.py`), with two exceptions: the
control for C14 is in `verification/test_capture.py`, and the one for a job's file that names a runner's
variable is in `jobs/test_formats.py`. **These runs are the run's agent's own, made inline; no job recorded
them.** What is committed is each control and each guard, so any row can be run again; the runs themselves are
in the session's published log (`43b290ac`). The same holds for the counts of tests under *Where the work
stands* and for the twenty runs of `verification/test_pipeline.py`.

| The guard | In | The control | Without the guard |
|---|---|---|---|
| a source the machine may not ask is refused (authorise) | `jobs/readiness.py` | `test_a_source_the_machine_may_not_ask_is_refused_at_the_door_named_and_n` | passed, then failed |
| a file is checked against its repository's checksum | `jobs/readiness.py` | `test_a_file_that_is_not_what_its_repository_says_is_not_served_and_nothi` | passed, then failed |
| the fetch run has no network but the door (the namespace) | `jobs/readiness.py` | `test_the_nested_build_is_ready_after_one_fetch_run_and_one_offline_run_w` | passed, then failed |
| with the namespace gone and the door's own check silenced, the task itself still sees the network | `jobs/readiness.py` | `test_the_nested_build_is_ready_after_one_fetch_run_and_one_offline_run_w` | passed, then failed |
| a fetch run decides nothing: after one that failed, the rounds go on | `jobs/readiness.py` | `test_a_fetch_run_that_brings_nothing_the_task_needs_decides_nothing_and_` | passed, then failed |
| a redirect is followed only to an allowed address (R7) | `jobs/readiness.py` | `test_a_mirror_that_sends_the_door_on_to_a_host_that_is_not_allowed_is_no` | passed, then failed |
| a file nothing vouches for is never in staging | `jobs/readiness.py` | `test_a_file_nothing_vouches_for_reaches_the_tool_in_the_fetch_run_and_is` | passed, then failed |
| a fetch run that may ask outside takes a slot (B13) | `jobs/readiness.py` | `test_fetch_slots_are_how_many_fetch_runs_that_may_ask_outside_go_on_at_o` | passed, then failed |
| a stopped runner's job is cancelled (C9) | `jobs/pipeline.py` | `test_a_job_a_stopped_runner_did_not_finish_is_cancelled_wherever_it_was` | passed, then failed |
| work folders a runner is told to keep outlive a collect (C14) | `jobs/pipeline.py` | `test_work_directories_a_runner_is_told_to_keep_outlive_a_collect` | passed, then failed |
| a pinned input with another digest is refused (S48: wrong-maven-digest) | `jobs/readiness.py` | `test_a_tool_distribution_with_another_digest_is_refused_and_nothing_of_i` | passed, then failed |
| the level tests-run needs evidence of tests (VF-070) | `jobs/readiness.py` | `test_at_the_level_tests_run_a_task_that_ran_through_and_shows_no_test_is` | passed, then failed |
| a signature that fails to verify blocks the pin | `jobs/setup.py` | `test_a_signature_verifies_by_the_batchs_keys_is_not_checked_without_its_` | passed, then failed |
| an SSH signature on other content is a failure, not an unknown key | `jobs/setup.py` | `test_a_signature_verifies_by_the_batchs_keys_is_not_checked_without_its_` | passed, then failed |
| an OpenPGP signature on other content is a failure | `jobs/setup.py` | `test_an_openpgp_signature_is_checked_by_gpgv_with_the_batchs_keys_and_no` | passed, then failed |
| a revision the mirror lacks blocks the pin | `jobs/setup.py` | `test_what_blocks_a_pin_a_revision_the_mirror_lacks_a_file_that_is_not_it` | passed, then failed |
| digests that disagree block the pin | `jobs/setup.py` | `test_revisions_in_the_mirror_a_tree_by_its_digest_and_a_wrappers_distrib` | passed, then failed |
| a mirror is cloned only from a source the machine allows | `jobs/setup.py` | `test_a_mirror_is_cloned_from_a_repository_on_loopback_under_the_fetchers` | passed, then failed |
| an operation is written only from a lock that holds what it names | `jobs/setup.py` | `test_an_operation_reads_and_pins_by_the_locks_digests_and_names_the_entr` | passed, then failed |
| no task is written from a blocked lock | `jobs/setup.py` | `test_a_pin_that_is_blocked_fails_its_job_and_the_lock_and_the_record_say` | passed, then failed |
| what a session runs fetches nothing: only the pin job's step does | `jobs/setup.py` | `test_one_request_is_a_pin_job_a_lock_a_task_made_ready_and_a_record_and_` | passed, then failed |
| a release that differs in one changed file is not a released input | `jobs/setup.py` | `test_a_release_whose_sources_hold_the_changed_files_byte_for_byte_is_a_r` | passed, then failed |
| a record that lacks a section is refused by the notes step | `llm-dlc/tools/single_run.py` | `test_a_setup_phase_runs_the_templates_texts_on_opus_and_puts_its_notes_i` | passed, then failed |
| a request only the user can answer holds nothing else back (C6) | `llm-dlc/tools/queue_keeping.py` | `test_a_request_that_waits_for_the_user_is_said_once_and_the_other_jobs_g` | passed, then failed |
| only a person approves a stand-in for a repository (A4) | `jobs/pipeline.py` | `test_a_repository_that_is_gone_is_asked_for_at_the_stand_in_a_person_app` | passed, then failed |

Two of the 25 at first seemed to survive. The mutation had been aimed at the host's own ability to make a network
namespace, and the tests that need one skip where the host cannot: a harness that read the exit code counted the
skip as a pass. Aimed at the resolver's own runs, both fail. The rule is in the operating notes.

**One fresh reader, on the door's verification and the offline proof.** A reader with no part in the work was
given the brief, the code of the door, the fetcher and the sandbox, and a scratch copy to experiment on, and
none of this page's conclusions. It came back with ten findings, eight of them shown by an experiment it ran, and
five controls that guarded nothing. Each was fixed before the sample's numbers were taken, and what a
fix leaves open is said in the last column and in [`jobs/README.md`](../../jobs/README.md#setup-a-running-case-asks-for)
("What it does not do").

| # | What the reader found | Shown | What was done | Left as a limit |
|---|---|---|---|---|
| 1 | An operation with `rounds: -1` ran its fetch run, no offline run at all, and was published `ready`. | by experiment | `rounds` is a count from 1 to 50, or the operation is not one. A resolution runs one round at least whatever it is given. Nothing is published unless the last round's own record says it passed (`no-offline-run`). | none |
| 2 | The open door outlived the fetch run: a process the tool had started still held a connection, was answered, and the door asked upstream for it. A download was moved into staging before its checksum was checked, and the door serves from staging. | by experiment | The door ends with the run (`Door.end`: it asks nobody from then on and closes what it held). Every sandbox has a process namespace, so what a step starts ends with it. A file arrives beside the staging folder and is moved in once verified. | none |
| 3 | What the fetch run wrote in its work tree, and in the attempt's folder, was there for the offline run to read. | by experiment | In a fetch run the work tree is read as it is and written to a folder that is thrown away (an overlay). A task writes in its work tree, its output folder and its scratch folder, and no other folder of the attempt. `/var/tmp` and `/dev/shm` are the task's own. | a host whose bubblewrap can't lay one folder over another writes the tree in place, and the receipt says so |
| 4 | The closed door's list of what it could not serve, and the file that tells it what to serve, were in a folder the task could write. A path in the list reached the repositories as written: with a repository that is a folder, a path with `..` in it read a file outside the folder and staged it. | with a task written to do it | The file the door is told by is read-only where the task runs. A row of the list counts only as a path of a repository; the fetcher refuses an address whose path leads out, on this machine too. | a task can still write the list: a row that is a path of a repository is then asked for there, verified, and no more |
| 5 | Whether a redirect was followed was decided by the first address. A mirror on the machine could send the fetcher outside, and from there back into the machine; the hop outside took no turn in the queue and was in no count. | by experiment | A redirect is never followed across the machine's edge, in either direction. A source outside is asked by its own address. | none |
| 6 | In the sandbox with "no network", socket files of the host's own services answered: a container engine, the user's bus, the resolver. Older than the door. | by experiment | Every sandbox has an empty `/run`. The probe that decides whether the network is off looks for a socket that answers, and one that does means it isn't. | a socket file a machine keeps outside `/run` and outside the home |
| 7 | A path encoded twice (`%252e%252e`) passed the door's and the fetcher's checks. | likely: it needs a server that decodes twice | A `%` left after one decoding is no path of a repository. The address the door asks upstream is written as a URL writes it. | none |
| 8 | The receipt was off in four places: what the rounds asked upstream was in no count; every failing round asked again for each path the repositories had said they don't have; a file nothing vouches for was counted as served from upstream; a staged file was reported as held when the view lays both in one folder. | by experiment | Each round records what its misses were asked (`rounds[].upstream`) and the receipt counts every question (`fetch.doorAsked`). A path no repository has is asked for once in a resolution. `served.unverified` is its own count. The door looks in what is staged first. | none |
| 9 | An answer the client has no name for (cut short, no status line, an address with a space in it) ended a thread of the door or the resolver itself, and a `.part` file could stay where files are published from. | by experiment | Each is `repository-unavailable`, and no part of a file is left. Writing the test found one more: read in pieces, a body cut short is taken by the client for its end. The fetcher now says so by the length the answer declared. | none |
| 10 | A job's own variables were applied after the runner's, so a job that named `ITL_FETCH_ALLOW` chose its own sources. | likely: no job did | A job whose file names a variable that is the runner's is not valid, and none would reach its steps. | a step's own command line can set a variable for the command it starts, as it could run any command |

The five controls that guarded nothing, each now a test that fails without its guard:
- (a) an outside source that redirects into the machine: every hop was allowed back in and no test noticed;
- (b) `door-unenforceable` was never raised in any test;
- (c) no path of the kind a repository may change (`maven-metadata.xml`, a snapshot) went through a door;
- (d) the queue's test saw that the queue's file existed, and not that a request waited its turn;
- (e) a consumer step's `network.door` was written, not probed. It is now what a probe in the step's sandbox saw, and a step whose door can't be shown is not run.

What the reader tried and found sound: a request's path is confined to its repository; a checksum request is
answered from the bytes served; an unverifiable file is kept aside and never staged; the pool; one fetch for a
path in a door's life; no header that names the user; stand-ins; a closed door has no upstream; with rounds as
they usually are the fetch run's exit decides nothing; a failed offline run publishes nothing; a consumer reads
its bundle in full against the receipt.

**The new controls, with their guards taken out,** as the 25 above: 35 of 35 fail without their guard. Where two
guards each stop the same thing (the process namespace and the door's end; the two checks of a logged path),
each has a test of its own and the pair is taken out together for the end-to-end one. Four controls of gates 1
and 2 whose code these fixes rewrote are in the list again, at their new text.

| The guard | In | The control | Without the guard |
|---|---|---|---|
| a count of rounds is never fewer than one (finding 1) | `jobs/readiness.py` | `test_a_count_of_rounds_that_is_none_does_not_publish_what_no_offline_run` | passed, then failed |
| nothing is published that the last round did not show passed (finding 1) | `jobs/readiness.py` | `test_a_count_of_rounds_that_is_none_does_not_publish_what_no_offline_run` | passed, then failed |
| an operation whose rounds is no count is said not to be one (finding 1) | `jobs/readiness.py` | `test_a_count_of_rounds_that_is_none_does_not_publish_what_no_offline_run` | passed, then failed |
| a door that has ended asks nobody and closes what it held (finding 2) | `jobs/door.py` | `test_an_open_door_whose_run_is_over_asks_nobody_and_answers_no_one_it_st` | passed, then failed |
| what a command started ends with it (the process namespace) (finding 2) | `jobs/sandbox.py` | `test_what_a_command_started_ends_with_it_and_no_socket_of_the_hosts_answ` | passed, then failed |
| with the process namespace and the door's end both gone, the process a fetch run left is answered (finding 2) | `jobs/sandbox.py` | `test_what_a_fetch_run_wrote_and_whom_it_left_behind_are_not_there_for_th` | passed, then failed |
| a file arrives beside staging, never in it (finding 2) | `jobs/readiness.py` | `test_a_file_is_in_staging_only_once_its_repository_has_vouched_for_it` | passed, then failed |
| what a fetch run writes in its work tree is thrown away (finding 3) | `jobs/readiness.py` | `test_what_a_fetch_run_wrote_and_whom_it_left_behind_are_not_there_for_th` | passed, then failed |
| /var/tmp and /dev/shm are the task's own (finding 3) | `jobs/sandbox.py` | `test_a_task_alone_finds_no_folder_the_machine_shares_and_a_tree_it_may_w` | passed, then failed |
| what a closed door is told is not the task's to write (finding 4) | `jobs/readiness.py` | `test_what_a_fetch_run_wrote_and_whom_it_left_behind_are_not_there_for_th` | passed, then failed |
| a row of the closed door's list counts only as a path of a repository (both checks out) (finding 4) | `jobs/readiness.py` | `test_a_path_a_task_wrote_into_its_closed_doors_list_is_asked_for_only_as` | passed, then failed |
| a local mirror's redirect to outside is not followed (finding 5) | `jobs/readiness.py` | `test_a_mirror_that_sends_the_door_on_to_a_host_that_is_not_allowed_is_no` | passed, then failed |
| a local mirror's redirect to outside is not followed (finding 5) | `jobs/readiness.py` | `test_a_mirror_on_this_machine_needs_no_permission_and_does_not_lead_outs` | passed, then failed |
| an outside source's redirect into the machine is not followed (vacuous control a) (finding 5) | `jobs/readiness.py` | `test_a_source_outside_that_sends_the_door_back_into_this_machine_is_not_` | passed, then failed |
| no socket file of the host's is in the sandbox (/run) (finding 6) | `jobs/sandbox.py` | `test_what_a_command_started_ends_with_it_and_no_socket_of_the_hosts_answ` | passed, then failed |
| a sandbox where a host's socket answers is not called enforced (finding 6) | `jobs/sandbox.py` | `test_what_a_command_started_ends_with_it_and_no_socket_of_the_hosts_answ` | passed, then failed |
| a path encoded twice is no path of a repository (the door) (finding 7) | `jobs/door.py` | `test_a_request_is_a_path_of_a_repository_or_it_is_refused` | passed, then failed |
| an address whose path leads out is refused, however it is written and wherever it leads (finding 7) | `jobs/readiness.py` | `test_a_source_is_allowed_by_its_parts_and_a_line_that_names_no_module_is` | passed, then failed |
| a path no repository has is asked for once in a resolution (finding 8) | `jobs/readiness.py` | `test_a_path_no_repository_has_is_asked_for_once_in_a_resolution_and_ever` | passed, then failed |
| a file nothing vouches for is counted apart (finding 8) | `jobs/door.py` | `test_an_open_door_whose_run_is_over_asks_nobody_and_answers_no_one_it_st` | passed, then failed |
| what is staged is said to be staged, before what the base holds (finding 8) | `jobs/door.py` | `test_what_prepared_inputs_hold_is_found_in_mavens_layout_and_in_a_gradle` | passed, then failed |
| an answer the client has no name for is a repository that could not be asked (finding 9) | `jobs/readiness.py` | `test_an_answer_the_client_has_no_name_for_is_a_repository_that_could_not` | passed, then failed |
| an answer cut short is said (finding 9) | `jobs/readiness.py` | `test_an_answer_the_client_has_no_name_for_is_a_repository_that_could_not` | passed, then failed |
| whatever the fetcher could not name is a refusal the door records (finding 9) | `jobs/door.py` | `test_an_open_door_whose_run_is_over_asks_nobody_and_answers_no_one_it_st` | passed, then failed |
| a job's file may not name a variable that is the runner's (said) (finding 10) | `jobs/pipeline.py` | `test_what_the_machine_may_fetch_from_is_the_runners_to_say_and_never_a_j` | passed, then failed |
| a job's file may not name a variable that is the runner's (never applied) (finding 10) | `jobs/pipeline.py` | `test_what_the_machine_may_fetch_from_is_the_runners_to_say_and_never_a_j` | passed, then failed |
| a door that cannot be shown to be the one thing that answers withholds (control b) | `jobs/readiness.py` | `test_a_door_that_cannot_be_shown_to_be_the_one_thing_that_answers_withho` | passed, then failed |
| what counts as a door shown (control b) | `jobs/readiness.py` | `test_a_door_that_cannot_be_shown_to_be_the_one_thing_that_answers_withho` | passed, then failed |
| a file its repository may change is asked for each time, never pooled (control c) | `jobs/readiness.py` | `test_a_file_its_repository_may_answer_differently_tomorrow_is_asked_for_` | passed, then failed |
| every request to outside takes its turn (control d) | `jobs/readiness.py` | `test_every_request_to_outside_takes_its_turn_whichever_file_it_is_for` | passed, then failed |
| a job's step behind a closed door is shown its door by a probe (control e) | `jobs/pipeline.py` | `test_a_job_on_an_operation_with_a_door_runs_behind_the_same_door_closed` | passed, then failed |
| the fetch run has no network but the door (the namespace) (gate 1) | `jobs/readiness.py` | `test_the_nested_build_is_ready_after_one_fetch_run_and_one_offline_run_w` | passed, then failed |
| a file is checked against its repository's checksum (gate 1) | `jobs/readiness.py` | `test_a_file_that_is_not_what_its_repository_says_is_not_served_and_nothi` | passed, then failed |
| a file nothing vouches for is never in staging (gate 1) | `jobs/readiness.py` | `test_a_file_nothing_vouches_for_reaches_the_tool_in_the_fetch_run_and_is` | passed, then failed |
| a pinned input with another digest is refused (gate 2) | `jobs/readiness.py` | `test_a_tool_distribution_with_another_digest_is_refused_and_nothing_of_i` | passed, then failed |

Two things the harness itself taught. The first run hung: with the process namespace taken out, the new test
left a day-long `sleep` holding the test's own pipes, which is the fault it is there to catch, and the test now
fails in two seconds and ends what it left. And two rows named a test class that does not exist, which reads as
"failed, as it must" when only the mutated run is looked at: the harness runs each control unmutated first, and
that is what caught it.

**The pilot of the sample** (one case from its pins, one from the first pass's state, one from released
inputs; job `20261128-184011-pilot-of-the-setup-sample-one-s-case-fro`, failed with 18 of 20 checks). Both
failures were one fault of this run's own tools: at the level `tests-run` the setup record read the count of
executed tests from a field the receipt does not have, and the unit test's made-up receipt had the same wrong
shape, so it passed. The record now reads `offline.evidence`, as the receipt writes it. The cases themselves
went as intended: S03 from its pins was ready after one fetch run (157.7 s) and one offline run (151.6 s), with
917 files (303,795,897 bytes) through the door from the machine's own mirror and nothing asked outside; S46
from the first pass's state was ready as it was by rounds; S16 was withheld, with the files that differ.

## Gate 4: the acceptance test

**State: run.** The gate is the S batch's 47 offline cases, set up through `/run-setup` from the retained
mirror and compared with 2026-11-27, with each case's report: so the user said on 2026-11-28, after the first
job below had run (their words are under *Decisions*). The brief as committed had sized the gate as a
representative sample and left the 47 to a later run. What follows is therefore in two parts, and only the
second is the acceptance result:

- **The sample** (job `20261128-193627-…`): fourteen case setups. It shows the recipe on five cases from their
  pins, on the eight measured by rounds, and on S16. It says nothing of the other 42 offline cases.
- **The whole batch** (jobs `20261128-213300-…` and `20261128-233800-…`): every case the batch's table marks
  offline (47), each from its pins, in one request, with S16 from released inputs beside them. **46 ready, each
  job ending as on 2026-11-27; S19 withheld, because its test needs the network.** See *The whole batch*.

### The sample: fourteen case setups

**Fourteen case setups through `jobs/setup.py`, from what this machine holds: thirteen ready after one fetch run
and one offline run each, one withheld with what it lacks, and nothing asked of a repository outside the
machine.** Job `20261128-193627-the-acceptance-sample-of-setup-as-a-tool` passed, with 22 of 22 checks, in
3,483 s of the runner (58 minutes; the brief sized the gate at an hour and a half). Its record is
[`setup-sample/sample.json`](../../verification/merged-pr-links/s01-s50/setup-sample/sample.json), collected on
the watcher's line (`python3 jobs/pipeline.py view` names the commit that holds each job's result: `44f8b948a6b1`
when this was written, later `0004024b7e20`; the commit first cited here, `fbd7436e570b`, was rewritten by a
later collect).

The gate ([`setup-sample/gate.py`](../../verification/merged-pr-links/s01-s50/setup-sample/gate.py)) takes two
setup requests through the skill's steps in a throwaway repository with a runner of its own: `check`, `pin`,
the pin job, `lock`, `tasks`, one admission, the resolution jobs, each case's own job, `record`. It plays the
watcher's one part (the admission) and the agent's (the commands). What it reuses from 2026-11-27 is the task
table and the batch's init scripts, which were that setup agent's judgment calls: the gate replays the recipe,
not the judgment.

- **From the pins** (S11, S01, S46, S03, S15; S16 from released inputs; S49's pins for its signature): empty
  dependency caches, and as the door's upstream a mirror in Maven's layout of everything the retained S cache
  holds (4,157 module versions, 8,120 files, 3,081,687,696 bytes), each file under the SHA-1 Gradle had filed
  it by.
- **From the first pass's state** (S01, S02, S08, S11, S15, S25, S42, S46): the cache as the setup's first pass
  left it on 2026-11-27, and the second pass's modules as the door's upstream. These are the eight cases
  measured by rounds on 2026-11-28, so this is the like-for-like.

| Case | From | Ready at | Runs of its task: fetch + offline | Fetch run, offline run | Resolution job | The door was asked for (paths): from the base, fetched, not there | Fetched: files, bytes, of them from the pool | Tests in the offline run | Its job on the prepared inputs | Its jobs on 2026-11-27 | By rounds on 2026-11-28 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S11 | its pins | `tests-run` | 1 + 1 | 148 s, 142 s | 292 s | 946: 0, 940, 6 | 940, 325,511,835, 593 | 41 | failed on the transplant alone, 194 s | first: failed (step 1, 2, 3 of 4), 234 s; rerun: failed (step 3 of 4), 379 s | not measured from its pins |
| S01 | its pins | `tests-run` | 1 + 1 | 157 s, 153 s | 312 s | 979: 0, 939, 40 | 939, 318,777,235, 699 | 41 | passed, 189 s | first: failed (step 1, 2, 3 of 4), 332 s; rerun: passed, 358 s | not measured from its pins |
| S46 | its pins | `tests-run` | 1 + 1 | 122 s, 125 s | 249 s | 540: 0, 534, 6 | 534, 165,441,906, 181 | 17 | failed on the transplant alone, 155 s | first: failed (step 3 of 4), 333 s | not measured from its pins |
| S03 | its pins | `tests-run` | 1 + 1 | 160 s, 154 s | 316 s | 923: 0, 917, 6 | 917, 303,795,897, 587 | 92 | passed, 217 s | first: failed (step 1, 2, 3 of 4), 333 s; rerun: passed, 392 s | not measured from its pins |
| S15 | its pins | `tests-run` | 1 + 1 | 187 s, 178 s | 367 s | 1,309: 0, 1,303, 6 | 1,303, 489,856,357, 83 | 59 | passed, 216 s | first: failed (step 1, 2, 3 of 4), 216 s; rerun: passed, 413 s | not measured from its pins |
| S01 | the first pass | `tests-run` | 1 + 1 | 162 s, 160 s | 325 s | 979: 893, 46, 40 | 46, 9,759,388, 46 | 41 | passed, 206 s | first: failed (step 1, 2, 3 of 4), 332 s; rerun: passed, 358 s | 6 rounds, 715 s offline; ready, and its job passed |
| S02 | the first pass | `tests-run` | 1 + 1 | 177 s, 178 s | 358 s | 933: 871, 56, 6 | 56, 12,693,155, 46 | 320 | passed, 234 s | first: failed (step 1, 2, 3 of 4), 332 s; rerun: passed, 401 s | 6 rounds, 714 s offline; ready, and its job passed |
| S08 | the first pass | `tests-run` | 1 + 1 | 155 s, 153 s | 310 s | 930: 874, 50, 6 | 50, 11,078,791, 46 | 43 | passed, 199 s | first: failed (step 1, 2, 3 of 4), 337 s; rerun: passed, 375 s | 6 rounds, 704 s offline; ready, and its job passed |
| S11 | the first pass | `tests-run` | 1 + 1 | 156 s, 155 s | 313 s | 946: 810, 130, 6 | 130, 44,231,711, 46 | 41 | failed on the transplant alone, 207 s | first: failed (step 1, 2, 3 of 4), 234 s; rerun: failed (step 3 of 4), 379 s | 11 rounds, 1165 s offline; ready, and its job failed on the transplant alone |
| S15 | the first pass | `tests-run` | 1 + 1 | 193 s, 187 s | 382 s | 1,309: 1,113, 190, 6 | 190, 38,344,134, 39 | 59 | passed, 237 s | first: failed (step 1, 2, 3 of 4), 216 s; rerun: passed, 413 s | 11 rounds, 1275 s offline; ready, and its job passed |
| S25 | the first pass | `tests-run` | 1 + 1 | 201 s, 195 s | 398 s | 1,487: 1,206, 206, 75 | 206, 34,712,817, 119 | 114 | passed, 257 s | first: failed (step 1, 2, 3 of 4), 324 s; rerun: passed, 454 s | 13 rounds, 1599 s offline; ready, and its job passed |
| S42 | the first pass | `tests-run` | 1 + 1 | 144 s, 138 s | 284 s | 770: 676, 56, 38 | 56, 12,846,013, 0 | 70 | passed, 171 s | first: failed (step 1 of 4), 361 s; rerun: passed, 317 s | 6 rounds, 565 s offline; ready, and its job passed |
| S46 | the first pass | `tests-run` | 1 + 1 | 126 s, 122 s | 249 s | 540: 534, 0, 6 | 0, 0, 0 | 17 | failed on the transplant alone, 161 s | first: failed (step 3 of 4), 333 s | 1 rounds, 123 s offline; ready, and its job failed on the transplant alone |

**What a run is, and what it starts.** A case's task has two steps, its fix and its parent, and each starts
Gradle once. So "1 + 1" is one fetch run and one offline run of the task, and **four starts of Gradle a case,
two for each pin**, which is the brief's aim ("two tool starts per pin"). By rounds the task was the same two
independent steps, so a round was two starts of Gradle as well: the counts on this page compare runs with
rounds, and in starts of Gradle each is doubled.

**S16, from released inputs: withheld.** Of the 11 main source files its landing changed, the release after it
(`2.0.0.M3`, four modules) holds 3 byte for byte and the one before (`2.0.0.M2`) none. The record names the 8
that differ, and says that using M3 all the same is a judgment call and then not a released input. The first
pilot counted 2 of 11 for M3: its request named two of the four modules the landing changed, and the request
was corrected to all four before the sample; the matcher is the same. The released-input job itself ends
`failed` when no candidate matches, which is how the pipeline carries "withheld" for it: the "13 jobs" below are
the cases' own jobs, and it is not one of them. The next milestone is not on this machine: it is the follow-up
run's second case.

**What the pin jobs found.** Both locks are `pinned` (24 and 26 entries; the pin jobs were settled in 8.1 s).
The two locks have 30 revision entries between them (14 and 16), which are 22 distinct revisions of 11 cases,
since four cases are in both parts. One is signed: S49's fix, whose SSH signature verifies against the batch's
allowed signers and says by whom. The others are `missing`, which the record says under what may not be relied
on. No signature fails. Each of the five Gradle distributions the pins' wrappers name (9.5.0 to 9.9.2) is one
the build does not pin, and is pinned in the lock by the publisher's checksum the machine kept (B7's open part).
**What that does not show:** the Gradle each build ran is the tree the setup of 2026-11-27 unpacked, which the
lock pins by its own digest. The machine kept the publisher's checksums and not the archives, so no tree was
compared with the archive it came from, and the sample ran before the lock said so (it does since
`usqmtylyolmq`: `unpacked.comparedWithArchive`).

**The comparison, on the sample's eight.**

| | By rounds, 2026-11-28 | Through the door, this sample |
|---|---|---|
| The eight from the first pass's state: runs of the task | 60 rounds (6 at the median) | 16: one fetch run and one offline run each |
| The same in starts of Gradle (two a run) | 120 | 32 |
| Offline runs that failed | 5,858.7 s | none |
| Time in the build tool | 6,860.6 s (1,001.9 s of it in the rounds that passed) | 2,602.1 s (1,314.3 s in fetch runs, 1,287.8 s in offline runs) |
| Ready | 8 of 8 | 8 of 8 |
| Their jobs on the prepared inputs | 6 passed, 2 failed on the transplant alone | the same 6 and the same 2 |

**The counts compare; the seconds only roughly.** The two jobs did not run under the same conditions: the
control ran three builds at a time under a 16-CPU quota, which held it back for 48 m 30 s of its 51 m 32 s,
and the sample ran two at a time under a 12-CPU quota, with five more resolutions and thirteen case jobs in
the same queue (how many ran at a time is under *How many builds ran at a time*). A passing offline run cost more in the sample (1,287.8 s for the eight) than in the control (1,001.9 s).
So the 60 against 16 holds as it stands, and the 6,861 s against 2,602 s says "a good deal less" and not a
ratio.

The five built from their pins have no measurement by rounds from empty caches. Beside 2026-11-27: every one
of the five failed its first job then, four of them in the steps that build (41 of the batch's 49 first jobs
failed for setup reasons that day, 38 on offline misses) and S46 on its transplant alone; four were run again,
of which S01, S03 and S15 passed and S11 failed on its transplant. Here each
case's first job on the prepared inputs is already that end state: S01, S03 and S15 passed, and S11 and S46
failed on the transplant alone, which is a finding about the transplant and stays one. What the setup agent
itself spent on these cases on 2026-11-27 is not recorded case by case, so the jobs' seconds in the table are
the comparison its record allows.

**The aims, as far as a sample shows them.** Thirteen builds are not the batch: each line below is true of
these and is not yet a statement about the 47.
- **No consumer job fails for a setup reason it could have been given offline:** of 13 jobs, 9 passed and 4
  failed on the transplant alone (S11 and S46, in both parts). On 2026-11-27, 41 of 49 first jobs failed for
  setup reasons.
- **Two starts of the build tool for each pin, where rounds took six at the median:** one fetch run and one
  offline run of the task for every one of the 13, with no further round, so two starts of Gradle for each
  pin; a round by rounds was one start for each pin, six rounds at the median.
- **No inline build by the setup agent:** every clone, fetch, build and test was a job's step, and before the
  admission every case's job waited and nothing had been fetched. No agent ran, though: the gate ran the
  commands. A setup phase with an agent on the skill is not shown (see *What of setup is not built*).

**What else the record says.**
- **Nothing left the machine:** 0 files from outside, and of the 5,614 questions a door's upstream put to a
  repository, 0 outside. The doors were asked 27,140 times for 12,591 paths in all.
- **Reuse.** From the pins, 4,633 files (1,603,383,230 bytes) came through the door, 2,143 of them from the
  pool: fetched and verified by an earlier resolution of the same run, and not asked for again. From the
  first pass's state the base served most of what was asked (S01: 893 of 979 paths) and 734 files were
  fetched, 342 from the pool. S46 from the first pass's state fetched nothing at all.
- **Tests.** 955 tests executed in the thirteen offline runs, each counted from the reports the run wrote; a
  task at `tests-run` that showed none would have been withheld.
- **Each run was alone:** the fetch run's work tree was read as it is and what the run wrote went to a folder
  that was thrown away; both doors were shown by a probe from inside the sandbox; two processes and no socket
  of the host's were in sight.
- **Wall time.** A resolution job took 249 to 398 s (312 s at the median from the pins, 319 s from the first
  pass's state), and a case's own job 155 to 257 s. Two ran at a time, so a resolution waited up to 1,904 s
  for its turn: the 58 minutes are the queue's, under a 12-CPU quota.
- **How many builds ran at a time: two, and this page said three until the whole batch was watched.** The
  gate was given three workers, not the four the brief planned (it budgets 7 GiB a job and 2 GiB for itself,
  which for four is more than the 24 GiB this runner allows one job). But its inner runner sets aside each
  job's memory *limit*, which is one and a half times its estimate up to the runner's ceiling (9 GiB here), and
  two of those are what fit in the 23 GiB it was given. Its log shows at most two jobs at work at any time, and
  the record agrees: 6,797 s of job time in 3,463 s. The same holds for the three pilots, and for the
  eight-case control by rounds, which was given four workers and ran three at a time (8 GiB set aside for
  each, of 26; 8,653 s of job time in 3,089 s). So "four at a time" in the brief and on the earlier line's page
  is that control's setting, and what ran was three.
- **Memory.** The gate's own group reached its 24 GiB limit (it counts the
  file cache of every build under it) and nothing was stopped; the job's result also has 447 events of memory
  pressure (`memoryHighEvents`), 477 s of CPU held back by its 12-CPU quota, and a peak of 1.5 times its 16 GiB
  estimate. **No build's
  own memory was measured in the sample,** though the brief asked for an estimate from measurement: the gate's
  inner runner has no isolation, so the per-job figures it wrote (56 to 69 MiB for a case's job, which builds and
  tests at both pins) measure nothing. The whole-batch gate samples it instead (see *The whole batch*).
- **Outside the machine, and what the check covers.** The check that nothing was asked outside reads the
  thirteen resolutions' receipts. The pin jobs and the released-input job have no such receipt: they asked
  nothing outside because the gate's runner allows no outside source (`fetch_allow: []`) and every address in
  the requests is a folder of this machine, which is a setting and a reading, not a check.

**What ran before it, and after.** Before the sample, three jobs ran again what the first review's fixes reach on real builds, at the
commit that holds them (`wkmtyptxlqrv`). **Where their records are:** the output of each of these three reruns,
and of the last pilot below, was not applied to the tree, because the file had changed since the job's commit
(each result's `attention` says so). So the tree's `door-gradle-module/gate.json`, `door-maven-war/gate.json` and
`setup-sample/pilot.json` are the earlier jobs' records, and the numbers of the reruns are read from
`verification/results/2026/11/28/JOB/outputs/…` on the watcher's line:

| Job | Seen |
|---|---|
| `20261128-192124-a-real-gradle-build-resolves-behind-a-re` (gate 1 on a real Gradle build) | passed, 24 of 24 checks |
| `20261128-192125-pilot-of-the-setup-sample-one-s-case-fro` (the pilot again) | passed, 22 of 22 checks. S03 from its pins: ready after one fetch run (186.0 s) and one offline run (177.5 s), 92 tests executed in the offline run, its job passed. S46 from the first pass's state: ready after one of each (140.1 s and 138.1 s), its job failed on the transplant alone, as on 2026-11-27. S16 withheld. Each run's work tree thrown away, both doors shown by a probe, two processes and no socket of the host's in sight; 923 questions put upstream for S03 and 6 for S46, none outside the machine |
| `20261128-192124-s48-with-no-copy-in-its-reads-a-maven-pl` (gate 2, S48) | passed, 28 of 28 checks: the door was asked 10,932 times for 2,008 paths, served 1,725 from the base and 241 from the stand-in, none unverified, and 42 no repository had; upstream was asked 326 questions, each absent path once |

The sample itself ran on `znqlznvkzrnr`. The door, the resolver and the sandbox have not changed since. The
setup tool has: the first reader of the review at the end found thirteen things in it, fixed in `usqmtylyolmq`
(see *The review at the end*). None of them changes a number above: they change what the lock and the record
say (a wrapper's distribution, a tree that was not compared with its archive, how a released input's files
were chosen) and what the tool refuses. The pilot was queued again on the fixed tool, to see it on real
builds: job `20261128-203458-pilot-of-the-setup-sample-one-s-case-fro` passed, with 22 of 22 checks, in 540 s.
S03 from its pins was ready after one fetch run (158.1 s) and one offline run (149.8 s), 917 files through the
door, 92 tests, and its job passed; S46 from the first pass's state was ready after one of each (120.5 s and
119.8 s) and its job failed on the transplant alone; S16 was withheld with the same 3 of 11 and 0 of 11. Its
pin jobs have other ids than the earlier pilot's, as the first finding's fix intends: the request's inputs are
part of the job's work.

### The whole batch: the 47 offline cases

**Of the 47 offline cases, 46 came ready from what this machine holds, each after one fetch run and one
offline run, and each one's job ended as its last job of 2026-11-27 did. One, S19, cannot be made ready
offline: its test asks a server on the internet. Nothing was asked of a repository outside the machine.** It
took two jobs to see that, and the first is the acceptance run:

- **One request for the whole batch** (job `20261128-213300-the-s-batch-set-up-as-a-tool-its-47-offl`): **43 of
  47 ready**, 4 withheld. The job ended `failed`, by the one check of its 18 that says every case must come
  ready, in 9,679 s of the runner (2 h 41 min). Its record is `setup-sample/batch.json` (sha256 `27b971664d51…`),
  kept under the job's `outputs/` on the watcher's line, since a failed job's output is not applied
  (commit `611435e963f5` when this was written; `python3 jobs/pipeline.py view` names it).
- **The three of those four that the gate itself had failed, again** (job
  `20261128-233800-three-s-cases-the-whole-batch-run-left-w`, passed, 16 of 16 checks, 868 s; record
  [`setup-sample/batch-rerun.json`](../../verification/merged-pr-links/s01-s50/setup-sample/batch-rerun.json),
  applied on the watcher's line): **S20, S23 and S26 ready**, after two repairs to the gate's own stand-ins.
  The whole batch was not run again on the repaired gate.

**What was asked.** The gate that ran the sample, for every case the batch's table (`scripts/cases.tsv`) marks
offline: 47 of its 49 rows (S10 and S48 need the network at test time, and S48 is gate 2's), each from its pins
with empty dependency caches, and S16, which has no row because it has no build, from released inputs. One
request, taken through the skill's steps: one pin job (93 revisions, which are the 47 cases' 94 pins and
S16's two, three of them shared; the six Gradle distributions the wrappers name; five JDKs; the git mirror),
one released-input job, the input lock (105 entries, `pinned`), one readiness operation a case with a door for
Gradle, one admission of 47 resolutions, one job a case, and the setup record (43 ready, 5 withheld with S16,
one judgment call, 45 lines a domain agent may rely on and 103 it may not). The door's upstream is the folder
of every module version the retained S cache holds (4,157 module versions, 8,120 files). What is reused from
2026-11-27 is the task table and the init scripts, as in the sample.

**Each case, as the one request left it.** "1 + 1" is one fetch run and one offline run of the case's task,
which is two starts of Gradle for each of its two pins. The job's seconds are its three steps (the fix, the
parent, and the landed tests transplanted onto the parent).

| Case | Ready at | Runs of its task: fetch + offline | Fetch run, offline run | Resolution job | The door was asked for (paths): fetched, not there | Fetched: files, bytes, of them from the pool | Tests in the offline run | Its job on the prepared inputs | The transplant, then and now | Its jobs on 2026-11-27 |
|---|---|---|---|---|---|---|---|---|---|---|
| S01 | `tests-run` | 1 + 1 | 167 s, 173 s | 343 s | 979: 939, 40 | 939, 318,777,235, 852 | 41 | passed, 226 s | fails, as intended | first: failed (fix, parent, transplant), 332 s; rerun: passed, 358 s |
| S02 | `tests-run` | 1 + 1 | 192 s, 188 s | 383 s | 933: 927, 6 | 927, 309,522,142, 916 | 320 | passed, 261 s | fails, as intended | first: failed (fix, parent, transplant), 332 s; rerun: passed, 401 s |
| S03 | `tests-run` | 1 + 1 | 197 s, 186 s | 386 s | 923: 917, 6 | 917, 303,795,897, 835 | 92 | passed, 254 s | fails, as intended | first: failed (fix, parent, transplant), 333 s; rerun: passed, 392 s |
| S04 | `tests-run` | 1 + 1 | 181 s, 182 s | 365 s | 908: 902, 6 | 902, 299,084,564, 764 | 33 | passed, 255 s | fails, as intended | first: failed (fix, parent, transplant), 318 s; rerun: passed, 387 s |
| S05 | `tests-run` | 1 + 1 | 191 s, 196 s | 390 s | 974: 929, 45 | 929, 312,076,929, 845 | 79 | passed, 265 s | fails, as intended | first: failed (fix, parent, transplant), 320 s; rerun: passed, 398 s |
| S06 | `tests-run` | 1 + 1 | 196 s, 198 s | 396 s | 989: 942, 47 | 942, 316,971,186, 848 | 85 | passed, 264 s | fails, as intended | first: failed (fix, parent, transplant), 334 s; rerun: passed, 406 s |
| S07 | `tests-run` | 1 + 1 | 199 s, 194 s | 396 s | 979: 935, 44 | 935, 312,392,221, 814 | 51 | passed, 259 s | fails, as intended | first: failed (fix, parent, transplant), 318 s; rerun: passed, 399 s |
| S08 | `tests-run` | 1 + 1 | 170 s, 171 s | 343 s | 930: 924, 6 | 924, 307,077,644, 924 | 43 | passed, 221 s | fails, as intended | first: failed (fix, parent, transplant), 337 s; rerun: passed, 375 s |
| S09 | `tests-run` | 1 + 1 | 186 s, 183 s | 372 s | 792: 786, 6 | 786, 301,360,989, 786 | 8 | passed, 236 s | fails, as intended | first: failed (fix, parent, transplant), 244 s; rerun: passed, 367 s |
| S11 | `tests-run` | 1 + 1 | 169 s, 171 s | 343 s | 946: 940, 6 | 940, 325,511,835, 870 | 41 | failed on the transplant alone, 231 s | **passes on the parent** | first: failed (fix, parent, transplant), 234 s; rerun: failed (transplant), 379 s |
| S12 | `tests-run` | 1 + 1 | 206 s, 190 s | 398 s | 935: 929, 6 | 929, 311,843,926, 740 | 207 | failed on the transplant alone, 269 s | **passes on the parent** | first: failed (fix, parent, transplant), 328 s; rerun: failed (transplant), 418 s |
| S13 | `tests-run` | 1 + 1 | 203 s, 202 s | 408 s | 974: 929, 45 | 929, 312,085,395, 845 | 203 | passed, 275 s | fails, as intended | first: failed (fix, parent, transplant), 328 s; rerun: passed, 421 s |
| S14 | `tests-run` | 1 + 1 | 160 s, 166 s | 328 s | 930: 924, 6 | 924, 307,077,644, 924 | 39 | passed, 216 s | fails, as intended | first: failed (fix, parent, transplant), 338 s; rerun: passed, 368 s |
| S15 | `tests-run` | 1 + 1 | 197 s, 191 s | 390 s | 1,309: 1,303, 6 | 1,303, 489,856,357, 1,074 | 59 | passed, 261 s | does not compile, as intended | first: failed (fix, parent, transplant), 216 s; rerun: passed, 413 s |
| S17 | `tests-run` | 1 + 1 | 173 s, 178 s | 353 s | 1,022: 977, 45 | 977, 308,995,662, 868 | 78 | passed, 242 s | fails, as intended | first: failed (fix, parent, transplant), 288 s; rerun: passed, 391 s |
| S18 | `tests-run` | 1 + 1 | 170 s, 173 s | 346 s | 983: 977, 6 | 977, 308,773,007, 970 | 83 | passed, 239 s | fails, as intended | first: failed (fix, parent, transplant), 300 s; rerun: passed, 387 s |
| S19 | **withheld** (`consumer`, `undiagnosed`) | 1 + 1 | 204 s, 207 s | 413 s | 1,524: 1,518, 6 | 1,518, 542,137,089, 1,443 | none counted | did not run | not run | first: failed (fix, parent, transplant), 296 s; rerun: passed, 639 s; third: passed, 647 s |
| S20 | **withheld** (`consumer`, `undiagnosed`) | 1 + 1 | 196 s, 186 s | 385 s | 1,438: 1,432, 6 | 1,432, 529,015,402, 1,274 | none counted | did not run | not run | first: failed (fix, parent, transplant), 296 s; rerun: passed, 559 s |
| S21 | `tests-run` | 1 + 1 | 201 s, 209 s | 414 s | 1,455: 1,449, 6 | 1,449, 538,148,309, 1,178 | 32 | passed, 277 s | fails, as intended | first: failed (fix, parent, transplant), 279 s; rerun: passed, 444 s |
| S22 | `tests-run` | 1 + 1 | 212 s, 204 s | 420 s | 1,466: 1,460, 6 | 1,460, 541,721,633, 895 | 189 | passed, 287 s | fails, as intended | first: failed (fix, parent, transplant), 232 s; rerun: passed, 598 s |
| S23 | **withheld** (`consumer`, `undiagnosed`) | 1 + 1 | 194 s, 191 s | 387 s | 1,391: 1,384, 7 | 1,384, 516,354,611, 1,345 | none counted | did not run | not run | first: failed (fix, parent, transplant), 313 s; rerun: passed, 471 s |
| S24 | `tests-run` | 1 + 1 | 248 s, 222 s | 474 s | 1,427: 1,359, 68 | 1,359, 507,443,606, 1,134 | 26 | passed, 289 s | fails, as intended | first: failed (fix, parent, transplant), 233 s; rerun: failed (fix, parent, transplant), 379 s; third: passed, 471 s |
| S25 | `tests-run` | 1 + 1 | 211 s, 213 s | 427 s | 1,487: 1,412, 75 | 1,412, 491,535,072, 1,260 | 114 | passed, 290 s | fails, as intended | first: failed (fix, parent, transplant), 324 s; rerun: passed, 454 s |
| S26 | **withheld** (`consumer`, `undiagnosed`) | 1 + 1 | 209 s, 210 s | 421 s | 1,639: 1,632, 7 | 1,632, 629,461,646, 1,394 | none counted | did not run | not run | first: failed (fix, parent, transplant), 235 s; rerun: passed, 604 s |
| S27 | `tests-run` | 1 + 1 | 200 s, 195 s | 398 s | 1,478: 1,472, 6 | 1,472, 501,728,349, 1,151 | 36 | passed, 252 s | does not compile, as intended | first: failed (fix, parent, transplant), 376 s; rerun: passed, 533 s |
| S28 | `tests-run` | 1 + 1 | 218 s, 207 s | 428 s | 1,543: 1,473, 70 | 1,473, 547,868,515, 601 | 19 | passed, 279 s | fails, as intended | first: failed (fix, parent, transplant), 321 s; rerun: passed, 433 s |
| S29 | `tests-run` | 1 + 1 | 213 s, 204 s | 421 s | 1,519: 1,443, 76 | 1,443, 533,132,771, 1,142 | 44 | passed, 262 s | does not compile, as intended | first: failed (fix, parent, transplant), 239 s; rerun: passed, 716 s; third: passed, 717 s |
| S30 | `tests-run` | 1 + 1 | 228 s, 220 s | 452 s | 1,497: 1,433, 64 | 1,433, 528,211,147, 1,177 | 116 | passed, 286 s | fails, as intended | first: failed (fix, parent, transplant), 218 s; rerun: failed (fix, parent, transplant), 355 s; third: passed, 427 s |
| S31 | `tests-run` | 1 + 1 | 190 s, 192 s | 385 s | 1,114: 1,074, 40 | 1,074, 332,466,048, 995 | 46 | passed, 254 s | does not compile, as intended | first: failed (fix, parent, transplant), 250 s; rerun: passed, 397 s; third: passed, 406 s |
| S32 | `tests-run` | 1 + 1 | 178 s, 178 s | 360 s | 1,062: 1,056, 6 | 1,056, 325,061,968, 1,056 | 161 | passed, 248 s | fails, as intended | first: failed (fix, parent, transplant), 304 s; rerun: failed (transplant), 382 s; third: passed, 372 s |
| S33 | `tests-run` | 1 + 1 | 277 s, 314 s | 595 s | 1,525: 1,481, 44 | 1,481, 527,975,900, 651 | 245 | passed, 366 s | fails, as intended | first: failed (fix, parent, transplant), 251 s; rerun: passed, 961 s; third: passed, 934 s |
| S34 | `tests-run` | 1 + 1 | 196 s, 200 s | 400 s | 1,487: 1,448, 39 | 1,448, 499,112,501, 1,318 | 9 | passed, 271 s | fails, as intended | first: failed (fix, parent, transplant), 325 s; rerun: passed, 452 s |
| S35 | `tests-run` | 1 + 1 | 195 s, 189 s | 388 s | 1,269: 1,263, 6 | 1,263, 464,486,493, 1,257 | 10 | passed, 254 s | fails, as intended | first: passed, 428 s |
| S36 | `tests-run` | 1 + 1 | 277 s, 309 s | 589 s | 1,424: 1,418, 6 | 1,418, 518,412,509, 309 | 274 | passed, 356 s | fails, as intended | first: failed (fix, parent, transplant), 320 s; rerun: passed, 789 s; third: passed, 791 s |
| S37 | `tests-run` | 1 + 1 | 151 s, 154 s | 307 s | 979: 946, 33 | 946, 318,883,185, 871 | 3 | passed, 209 s | fails, as intended | first: passed, 500 s |
| S38 | `tests-run` | 1 + 1 | 191 s, 176 s | 369 s | 965: 921, 44 | 921, 304,132,093, 712 | 9 | passed, 231 s | does not compile, as intended | first: failed (fix, parent, transplant), 353 s; rerun: passed, 382 s |
| S39 | `tests-run` | 1 + 1 | 190 s, 192 s | 386 s | 935: 929, 6 | 929, 311,843,926, 929 | 67 | passed, 240 s | fails, as intended | first: passed, 440 s |
| S40 | `tests-run` | 1 + 1 | 192 s, 187 s | 382 s | 935: 929, 6 | 929, 311,843,926, 929 | 173 | passed, 244 s | fails, as intended | first: passed, 438 s |
| S41 | `tests-run` | 1 + 1 | 133 s, 133 s | 268 s | 797: 762, 35 | 762, 207,964,070, 700 | 18 | passed, 176 s | fails, as intended | first: failed (fix, parent, transplant), 311 s; rerun: passed, 275 s |
| S42 | `tests-run` | 1 + 1 | 139 s, 134 s | 275 s | 770: 732, 38 | 732, 214,758,329, 581 | 70 | passed, 171 s | fails, as intended | first: failed (fix), 361 s; rerun: passed, 317 s |
| S43 | `tests-run` | 1 + 1 | 135 s, 135 s | 274 s | 770: 732, 38 | 732, 214,758,329, 664 | 37 | passed, 168 s | fails, as intended | first: failed (fix), 351 s; rerun: passed, 311 s |
| S44 | `tests-run` | 1 + 1 | 138 s, 140 s | 280 s | 766: 729, 37 | 729, 209,275,001, 663 | 15 | passed, 161 s | fails, as intended | first: passed, 338 s |
| S45 | `tests-run` | 1 + 1 | 137 s, 129 s | 268 s | 737: 731, 6 | 731, 214,523,871, 665 | 30 | passed, 165 s | fails, as intended | first: failed (fix, parent), 346 s; rerun: passed, 313 s |
| S46 | `tests-run` | 1 + 1 | 146 s, 129 s | 276 s | 540: 534, 6 | 534, 165,441,906, 243 | 17 | failed on the transplant alone, 165 s | **passes on the parent** | first: failed (transplant), 333 s |
| S47 | `tests-run` | 1 + 1 | 137 s, 136 s | 275 s | 869: 863, 6 | 863, 289,905,188, 852 | 4 | passed, 173 s | fails, as intended | first: failed (fix, parent), 316 s; rerun: passed, 324 s |
| S49 | `tests-run` | 1 + 1 | 180 s, 175 s | 357 s | 908: 874, 34 | 874, 298,420,516, 653 | 241 | passed, 210 s | fails, as intended | first: failed (fix, parent), 411 s; rerun: passed, 582 s |
| S50 | `tests-run` | 1 + 1 | 208 s, 192 s | 404 s | 1,374: 1,368, 6 | 1,368, 503,842,137, 1,285 | 1 | passed, 220 s | fails, as intended | first: passed, 453 s |

**S16, from released inputs: withheld,** as in the sample: `2.0.0.M3` holds 3 of its 11 changed main source
files byte for byte and `2.0.0.M2` none.

**Update 2026-11-29** (the door-online run, [results](in-the-loop-door-online-follow-up-results.md)): `2.0.0.M4` was
asked of `repo.spring.io/milestone/` and could not be read. The repository answered its first request with a redirect
to a storage host that no source allows, and the fetcher would not follow it (1 request). S16 stays withheld.
Allowing that host is the user's decision.

**The four that did not come ready.** Each ran one fetch run and one offline run, failed alike in both, and
was withheld at `consumer` as `undiagnosed`: the task exited 1 and named no module it lacks. The reasons are
read from the runs' own logs in the gate's work folder.

| Case | What its log says | Whose it is | What was done |
|---|---|---|---|
| **S19** | Its smoke test (`SampleOAuth2ClientApplicationTests`, 2 tests, both failing at the fix and at the parent) cannot start its application: "Unable to resolve Configuration with the provided Issuer of `https://api.login.yahoo.com`" | **The case's.** It needs the network at test time, and the task table of 2026-11-27 marks it offline. It passed that day because that job had the host's network | **Nothing, and it stays withheld.** It is the brief's "a case that needs the network at test time", found by the sandbox and not by the table. Marking it `online`, beside S10 and S48, is for a person; what its verdict of 2026-11-27 rests on is theirs to look at |
| **S23, S26** | "Could not find any matches for `org.glassfish.jaxb:jaxb-runtime:[2.2,3)` as no versions … are available", searched at `…/jaxb-runtime/maven-metadata.xml` | **The gate's stand-in.** A dependency named by a range is first a question for the repository's index of versions. The folder was made from Gradle's cache, which keeps the answer in a form only Gradle reads, and had no index, though it holds `2.4.0-b180830.0438` | The folder now has, for each artifact, an index of the versions laid in it (1,160 of them), with its checksum. In the rerun the door served the index from the folder, verified and staged it, and both cases came ready |
| **S20** | At the parent, Gradle ran no test and said the build succeeded; the task's own rule (every landed class present at a pin runs a test) then failed it | **The gate's task script.** S20's landed tests are four methods (`givenARestartedServer*`) that the fix added to two abstract test classes, so no source of the parent has them. On 2026-11-27 this step passed with no test run and nothing said so (VF-070, item 11) | The task counts a class asked for by a method that no source of the pin has as not present there, as it does a class the pin lacks. In the rerun S20's parent step builds and runs no landed test, its fix runs 4, and its transplant runs the 4 and all fail, as intended |

| Case, in the rerun | Runs of its task | Fetch run, offline run | Fetched: files, bytes, of them from the pool | Tests in the offline run | Its job | The transplant: tests, failing | As its last job of 2026-11-27 |
|---|---|---|---|---|---|---|---|
| S20 | 1 + 1 | 201 s, 193 s | 1,432, 529,015,402, 455 | 4 | passed, 269 s | 4, 4: fails, as intended | yes, and its transplant says the same |
| S23 | 1 + 1 | 232 s, 217 s | 1,408, 519,939,350, 472 | 130 | passed, 292 s | 69, 2: fails, as intended | yes, and its transplant says the same |
| S26 | 1 + 1 | 274 s, 253 s | 1,658, 644,661,214, 563 | 120 | passed, 313 s | 61, 1: fails, as intended | yes, and its transplant says the same |

**Beside 2026-11-27.**

| | 2026-11-27 | Through `/run-setup`'s jobs |
|---|---|---|
| The first job of each of the 47 | 41 failed: 40 in a step that builds or tests, and S46 on its transplant alone | No job ran before its inputs were shown ready. Of the 46 that ran, none failed in a step that builds or tests |
| Jobs run for the 47 | 95 runs of the case's job (7 cases once, 32 twice, 8 three times), 37,788 s | One resolution a case (17,816 s for the 47) and one job a ready case (10,478 s for 43); in the rerun three of each (1,379 s and 873 s) |
| How each case's job ended at last | 44 passed, 3 failed on the transplant alone (S11, S12, S46) | 43 passed and the same 3 failed on the transplant alone; S19's did not run |
| What each transplant showed | 39 fail as intended, 5 do not compile as intended, 3 pass on the parent | The same verdict for each of the 46. The three that pass on the parent ran their tests and none failed (S11: 23, S12: 107, S46: 9), with Gradle's exit 0 |
| Starts of the build tool to make a case ready | Not recorded case by case: 98 dry runs configured by the setup agent for the batch | Four a case, two for each pin: 188 in the one request (94 runs of a task), 12 in the rerun |
| The setup as a whole | A session of about five hours | One job of 2 h 41 min at three builds at a time, held back for 2 h 04 min of it by its 16-CPU quota |

The last row sets side by side two things that are not the same work. The five hours were an agent's: it
chose each case's projects and test classes, configured the dry runs and downloaded what the batch needed. The
gate replays that table, with every file already on the machine, and no agent ran. What the row does say is
what the recipe costs once the judgment is made: about 6 minutes of resolution and 4 of the case's own job, a
case.

**What else the records say.**
- **Nothing left the machine.** No file came from outside, and of the 52,596 questions the doors' upstreams
  put to a repository in the one request (55,635 requests for 52,596 paths), none went outside; nor did any in
  the rerun. As in the sample, that is a check for the resolutions and a setting for the pin and
  released-input jobs.
- **Reuse.** 51,437 files (17,785,068,679 bytes) came through the doors, 43,202 of them from the pool: fetched
  and verified by an earlier resolution of the same run. 8,235 were read from the folder.
- **Tests.** 3,468 tests executed in the 43 offline runs, from 1 (S50) to 320 (S02) a case, each counted from
  the reports the run wrote; 254 in the rerun's three.
- **Each run was alone,** by the same probes as in the sample: the fetch run's work tree thrown away, both
  doors shown from inside the sandbox, two processes and no socket of the host's in sight, for every ready
  case.
- **Seconds.** A fetch run took 133 to 277 s (191 s at the median) and an offline run 129 to 314 s (188 s); a
  resolution job 268 to 595 s (385 s), and a case's job 161 to 366 s (252 s). The pin job and the lock took
  7.3 s. These are longer than the sample's, which ran two builds at a time: the quota held this job back for
  most of its time, and a resolution waited up to 5,744 s for its turn.
- **How many ran at a time: three.** The job was given four workers; its inner runner set aside 7 GiB for each
  build of the 22 GiB it had (at most three at work in its log; 28,294 s of job time in 9,661 s). The rerun
  names each build's limit, and its three ran at once.
- **Memory, measured this time.** Sampled every five seconds, the job's processes held **18.9 GB at the peak
  with three builds at a time, about 6.3 GB a build**, and 17.2 GB in the rerun. What steps wrote to folders
  kept in memory added nothing that showed at the peak. With cached files the job sat at its 24 GiB limit
  (22,363 events of memory pressure, nothing stopped). So three at a time is what a 24 GiB job holds, and four,
  which the job asked for, would not have fit: a resolution job of this batch wants about 7 GiB as its
  estimate, not the 5 the gate gave or the 6 of the control.
- **Signatures and tools.** Of the 93 revisions one is signed (S49's fix, verified with the batch's keys) and
  92 have no signature, which the record says. None fails. The six Gradle distributions (9.5.0, 9.6.1, 9.7.0,
  9.8.1, 9.9.1, 9.9.2) are each one the build does not pin, pinned by the publisher's checksum the machine
  kept; the record says of each that the tree a task reads was not compared with its archive, which this
  machine does not hold.

**The aims.**
- **No consumer job fails for a setup reason it could have been given offline:** of the 46 jobs, 43 passed and
  3 failed on the transplant alone, where the landed tests ran and passed on the parent. On 2026-11-27, 40 of
  these 47 cases' first jobs failed in a step that builds or tests.
- **Two starts of the build tool for each pin:** one fetch run and one offline run for each of the 46, and no
  further round for any.
- **No inline build by the setup agent:** every clone, fetch, build and test was a job's step. No agent ran:
  the gate ran the skill's commands.

**What this does not show.**
- **S19 ready.** It is not an offline case. Nothing here sets up a case whose tests need the network.
- **All 46 from one request in one run.** The one request gave 43. The other three came from a second request,
  after the gate's stand-ins were repaired, and the whole batch was not run again on the repaired gate.
- **A real repository.** Three times in this gate the folder that stands for one lacked something a repository
  has (a variant's file at its published address, in the pilot; an index of versions, here). Those are
  properties of a folder made from Gradle's cache. That the door does as well against Maven Central or
  `repo.spring.io` is the follow-up run's to show.
- **What the resolver says of a range with no index.** S23 and S26 ended `undiagnosed`, though Gradle's own
  message names the module: the resolver reads what a build lacks as group, artifact and version, and a range
  has no version. The receipt's `why` carries the end of the log, and no more. Listed in
  [`jobs/README.md`](../../jobs/README.md#setup-a-running-case-asks-for), *What it does not do*.
- **The transplant's inputs.** The transplant is a step of the case's job and not of the readiness task, so no
  fetch run or offline proof covers what it alone would need. In all 46 it ended as it did on 2026-11-27.
- **A parent with no landed test.** S20's parent step builds and runs none, since none exists there: the
  readiness level `tests-run` is shown by its fix.
- **A setup phase with an agent on the skill,** and the judgment calls it would make: the table of 2026-11-27
  is replayed.

#### Before it: the pilot, and what it changed in the gate

What the gate holds each case to, beyond the sample's checks: **its job ends as its last job of 2026-11-27
did.** By that day's results, 44 of the 47 passed at last (after one, two or three runs of the job) and three
failed on the transplant alone (S11, S12, S46); 41 of the 47 failed their first job.

**The pilot** (job `20261128-211058-pilot-of-the-whole-s-batch-through-setup`, three cases the sample did not
have, two builds at a time, 844 s; record `setup-sample/batch-pilot.json` on the watcher's line, commit
`0004024b7e20`). It passed its 15 checks, **and it should not have: S36 was withheld.**

| Case | Runs of its task | Fetch run, offline runs | Fetched: files, bytes, of them from the pool | Tests in the offline run | Its job | Its last job of 2026-11-27 |
|---|---|---|---|---|---|---|
| S36 | 1 fetch run, then 2 offline runs that failed (the receipt counts 3 rounds: the third ended at its fetch, with no offline run) | 146 s; 136 s, 90 s | 962, 330,695,274, 138 | none: **withheld** at `fetch`, `absent` | did not run (blocked) | passed, at its third run |
| S07 | 1 + 1 | 168 s; 153 s | 935, 312,392,221, 517 | 51 | passed, 194 s | passed, at its second run |
| S49 | 1 + 1 | 155 s; 149 s | 874, 298,420,516, 245 | 241 | passed, 199 s | passed, at its second run |

- **What S36 lacked, and whose fault it was.** `com.google.guava:guava:33.6.0-jre`'s JAR, which this machine
  holds. Guava's `-android` module names its JVM variant's file as `../33.6.0-jre/guava-33.6.0-jre.jar`;
  Gradle's cache keeps that file under the module that named it (`33.6.0-android`), and the gate's mirror was
  laid by the cache's folders, so the door asked the folder at the address a repository has the file at and it
  was not there. That is a fault of how the gate built its stand-in for a repository, not of the door or of the
  setup tool: the door asked the right address, the resolver named the module, and the case ended withheld
  with it. The mirror now lays a file at the address its module's metadata publishes as well
  (`setup-control/gate.py`, `mirror`): of the cache's 1,020 module files, two name a file the cache holds
  elsewhere (Guava 33.3.1 and 33.6.0), checked without a build.
- **What the gate lacked.** Nothing in it failed when a case was withheld: it asked for one ready case, and for
  a stage and an outcome on the others. The fresh reader of the review at the end had said so from the code the
  same hour. A check now fails unless **every case asked to be built comes ready**.
- **A transplant that fails.** The reader's second point: the step that transplants the landed tests onto the
  parent says the same words whether those tests passed there (its Gradle exits 0) or its build never got that
  far (any other exit), and on 2026-11-27 the first jobs of S11 and S12 were of the second kind. The gate now
  reads the step's own line: a job counts as *failed on the transplant alone* only when the transplant's Gradle
  ran through. Read back over the sample's four such jobs, from the results its work folder still holds: each
  says `gradle-exit=0`, and each job's own count of the transplant's tests says they ran and none failed (S11:
  23 tests, S46: 9, in both parts), which the gate reads too from now on. The same is read from each case's last job of 2026-11-27 (S11, S12 and S46: exit 0).
- **Memory.** The gate now samples what its processes hold apart from cached files. Two builds at a time held
  9.4 GB at the sampled peak, about 4.7 GB a build, and 13.2 GB with cached files. The pilot's sampler read the
  processes' own memory alone, every five seconds: it left out what a step writes to its `/tmp`, which is kept
  in memory, and a shorter peak; the batch's sampler counts the first. **This figure was first read as three
  builds' (3.1 GB each), and the batch was sized on that reading:** it was given four workers and 5 GiB a
  build. What saved it is the same rule that misled the reading: the inner runner sets aside each job's 7 GiB
  limit of the 22 GiB it was given, so the batch runs **three at a time**, which is about 14 GB by the pilot's
  measure and what the control ran under the same 24 GiB.

## The review at the end

One review by fresh readers, once, at the end, as the brief asks and as the user chose ("once, at the end").
Two readers, each with no part in the work and none of this page's conclusions: the first on the setup tool,
while the sample of gate 4 ran; the second on the whole line, after the sample's numbers were written.

### The first reader: the setup tool

It was given the brief, [`jobs/setup.py`](../../jobs/setup.py), the skill, the lock's schema and the tests, and a
scratch copy to experiment on. It came back with thirteen findings, most of them shown by an experiment it ran
(three scripts on the scratch copy, one of them through the pipeline in a throwaway repository), a list of
tests that guarded nothing, found by a mutation pass of its own, and the places where a page said something
the code did not do. The sample's own job ran on the code as it was before these fixes (commit
`znqlznvkzrnr`): what of its numbers they could change is said under *Gate 4*.

| # | What the reader found | What was done | Left as a limit |
|---|---|---|---|
| 1 | **"Pin again" did nothing.** The pin job's id came from the request's path and date, so a request put right was "already there with the same work", and the lock went on being composed from the first job's output. | The job's step names the digest of what the request asks to have pinned. A request whose inputs changed is other work and gets another job, which supersedes the first; `lock`, `tasks` and `record` refuse the pins of a request as it was, and say to pin again. One more task is the same pin. A job whose request was edited after it was written pins nothing. | none |
| 2 | **A released input could say more than was matched.** The request's own list of files replaced the revision's diff with no mark in the evidence, so one file of eleven read as "the revision's changed files". A file the revision deleted was not looked at. A release with no JAR on the machine was a released input all the same. A file was found by its bare name, which another package's file may have. | The evidence says how the files were chosen, how many main source files the revision changed and which a list leaves out, and the record repeats it under what may not be relied on. A deleted file matches only where the release no longer has it. No JAR here is `no-jar`, and a request names one for each candidate. A file is matched at its own path in the artifact. A revision that changed no main source file has no released input. | a request may still name the files; it is then said, each time |
| 3 | **The record took any file at a receipt's place that said `ready`,** another operation's receipt included, and read it from the working copy before anything else. | A receipt shows its operation ready or the task is withheld as `not-a-receipt`: its key, its level, an offline run that passed, the bundle. It is read from the resolution job's own output first, held to the digest the job's result recorded. | a store on the machine is still read where the queue knows no resolution job for the request |
| 4 | **The lock, and the pin job's output, were trusted as the working copy had them.** Either could be edited between the job and the next command, and a lock edited to say `pinned` gave tasks. | An output is read against the digest its job's result recorded for it, wherever it lies. `tasks` and `record` compose the lock again and refuse one on file that differs. | none |
| 5 | **An OpenPGP signature that could not be read did not block.** A `.asc` that is no signature, or one cut short, gave no verdict and was recorded as not checked. | A signature that is there and gets no verdict has failed, and blocks. Only a key that is not held is `not-checked`. | none |
| 6 | **An operation named lock entries it was not held to.** A request that pinned the same path itself by another digest ran on that; a distribution with neither a place in the view nor a tree was named as used and reached no task; a tree read unpacked was held to its own digest and called the distribution. | The clash is refused, and so is a file given in no form. Where the machine holds the archive the pin job unpacks it and compares the trees, and a difference blocks; where it holds none, the lock and the record say the tree was not compared. | a task is tied to its revisions by their commit ids: the mirror is declared and not held to a digest, since it gains refs |
| 7 | **A pull request link of another repository** gave that number's ref in this mirror, which is something else. | A link that is not of the case's source is refused before anything is written. | a source with no `url` cannot be compared |
| 8 | **The pin job's online clone followed a redirect** to a host nobody had authorised. | Git asks the authorised address alone (`http.followRedirects=false`). | none |
| 9 | **What only a job does, and what only a person does, held by convention.** `setup.py pin --run` from a session's shell did the pin's work inline, with sources named by a variable the caller set. The check for a person had no test of either half. | A `--run` form refuses where the runner names no job. What the machine may fetch from is read from its settings. The person's check has a test of each half, and the person's own commands are tested as they run. | both are checks against a slip and not locks: a process that names a job, or gives itself a terminal and drops the session's marks, passes. Said in [`jobs/README.md`](../../jobs/README.md#setup-as-a-tool) |
| 10 | **A request could name what the tool then mishandled:** a folder outside the setup's own (the pipeline's results among them), an address git takes for a command, a digest of the wrong length, a checksum file that is some other file, a step with nothing to run, a test count of zero, an output that climbs out of the task's folder. | Each is said by `check` before anything is written, and a checksum that is no digest pins nothing. | none |
| 11 | **B7 was fixed only for a request that asked.** A revision whose wrapper the build does not pin went unremarked unless the request named the distribution as a tool. | Every revision says what its wrapper would download and which tool of the lock pins it; where none does, the record says that a task which lets the wrapper run takes whatever it is given. | it is said, and not refused: a task need not use the wrapper |
| 12 | **Free text could rewrite the record.** A judgment or a mid-proof ask with a heading in it became a section of the page, and `add` with a name the case had put the new task over the old one silently. | Free text is one line of its section. A second task of a name is refused unless `--replace` says so. | none |
| 13 | **`single_run.py notes` still handed over the free-form notes of earlier setups,** so a setup that wrote no record passed. | It takes the record alone, and says what writes it. | none |

**The tests it found guarding nothing,** each now a control that fails without its guard: a task with no receipt
is not ready; `lock`, `record`, `add` and `judge` fetch nothing (the test looked only before the pin job); a JAR
whose signature fails; a tag whose signature fails; a release with no file to match; each half of the person's
check; the person's own path through `sources replace` (the test called the function under it); and "the gone
repository is never asked", which named a host that could not have been seen being asked, and now names one
that can.

**Where a page disagreed with the code:** `single_run.py` said the setup agent "fetches, pins, verifies and
builds"; the README did not say a candidate needs its JAR; the request's keys were in no one place (they are
now listed at the top of `jobs/setup.py`); the schema's states of a signature did not say which block. Each
is put right.

**The controls, with their guards taken out,** as before: 56 guards, each control passing as it is and failing
without its guard (59 of 59 runs).

| The guard | In | The control | Without the guard |
|---|---|---|---|
| the pin job's work names the digest of the request's inputs (finding 1) | `jobs/setup.py` | `test_a_request_whose_inputs_changed_is_pinned_by_another_job_and_one_tha` | passed, then failed |
| the pin job's work names the digest of the request's inputs (finding 1) | `jobs/setup.py` | `test_a_pin_that_is_blocked_fails_its_job_and_the_lock_and_the_record_say` | passed, then failed |
| a lock is not composed from the pins of a request as it was (finding 1) | `jobs/setup.py` | `test_a_pin_that_is_blocked_fails_its_job_and_the_lock_and_the_record_say` | passed, then failed |
| a job pins the inputs it was written for, and no others (finding 1) | `jobs/setup.py` | `test_a_run_form_is_a_jobs_step_for_the_inputs_it_was_written_for_and_a_s` | passed, then failed |
| a release with no JAR here is no released input (finding 2) | `jobs/setup.py` | `test_a_release_whose_sources_hold_the_changed_files_byte_for_byte_is_a_r` | passed, then failed |
| a request names a JAR for each candidate (finding 2) | `jobs/setup.py` | `test_what_a_request_names_is_held_to_its_shape_a_folder_a_digest_a_path_` | passed, then failed |
| a request names a JAR for each candidate (finding 2) | `jobs/setup.py` | `test_a_release_whose_sources_hold_the_changed_files_byte_for_byte_is_a_r` | passed, then failed |
| a file the revision deleted matches only where the release no longer has it (finding 2) | `jobs/setup.py` | `test_a_release_whose_sources_hold_the_changed_files_byte_for_byte_is_a_r` | passed, then failed |
| a file the revision deleted is one of the files matched (finding 2) | `jobs/setup.py` | `test_a_release_whose_sources_hold_the_changed_files_byte_for_byte_is_a_r` | passed, then failed |
| every file must match, not one (finding 2) | `jobs/setup.py` | `test_a_release_whose_sources_hold_the_changed_files_byte_for_byte_is_a_r` | passed, then failed |
| a revision that changed no main source file has no released input (finding 2) | `jobs/setup.py` | `test_a_release_whose_sources_hold_the_changed_files_byte_for_byte_is_a_r` | passed, then failed |
| the evidence says which changed files a request's own list leaves out (finding 2) | `jobs/setup.py` | `test_a_release_whose_sources_hold_the_changed_files_byte_for_byte_is_a_r` | passed, then failed |
| the record says when the files were the request's choice (finding 2) | `jobs/setup.py` | `test_a_release_whose_sources_hold_the_changed_files_byte_for_byte_is_a_r` | passed, then failed |
| the record says when no signature of a JAR was verified (finding 2) | `jobs/setup.py` | `test_a_release_whose_sources_hold_the_changed_files_byte_for_byte_is_a_r` | passed, then failed |
| a file is looked for at its own path, never by its bare name (finding 2) | `jobs/setup.py` | `test_a_file_of_a_release_is_looked_for_at_its_own_path_and_never_by_its_` | passed, then failed |
| a JAR whose signature fails is not a released input (finding 2) | `jobs/setup.py` | `test_a_signature_that_is_there_and_cannot_be_read_blocks_as_one_that_fai` | passed, then failed |
| a job that found a signature failing hands over no entry (finding 2) | `jobs/setup.py` | `test_a_signature_that_is_there_and_cannot_be_read_blocks_as_one_that_fai` | passed, then failed |
| a released candidate whose signature fails blocks the lock (finding 2) | `jobs/setup.py` | `test_a_signature_that_is_there_and_cannot_be_read_blocks_as_one_that_fai` | passed, then failed |
| a receipt is this operation's (finding 3) | `jobs/setup.py` | `test_the_record_has_its_five_sections_whatever_happened_and_a_page_takes` | passed, then failed |
| a receipt is at the level asked (finding 3) | `jobs/setup.py` | `test_the_record_has_its_five_sections_whatever_happened_and_a_page_takes` | passed, then failed |
| a receipt records an offline run that passed (finding 3) | `jobs/setup.py` | `test_the_record_has_its_five_sections_whatever_happened_and_a_page_takes` | passed, then failed |
| a receipt names its bundle (finding 3) | `jobs/setup.py` | `test_the_record_has_its_five_sections_whatever_happened_and_a_page_takes` | passed, then failed |
| a file that says ready is held to what a receipt shows (finding 3) | `jobs/setup.py` | `test_the_record_has_its_five_sections_whatever_happened_and_a_page_takes` | passed, then failed |
| a job's output is held to the digest its result recorded (finding 4) | `jobs/setup.py` | `test_one_request_is_a_pin_job_a_lock_a_task_made_ready_and_a_record_and_` | passed, then failed |
| a lock on file is the one the outputs compose now (finding 4) | `jobs/setup.py` | `test_one_request_is_a_pin_job_a_lock_a_task_made_ready_and_a_record_and_` | passed, then failed |
| a signature gpgv gives no verdict on fails (finding 5) | `jobs/setup.py` | `test_a_signature_that_is_there_and_cannot_be_read_blocks_as_one_that_fai` | passed, then failed |
| a tag whose signature fails blocks the pin (finding 5) | `jobs/setup.py` | `test_a_signature_that_is_there_and_cannot_be_read_blocks_as_one_that_fai` | passed, then failed |
| a file a task is given in no form is not an input (finding 6) | `jobs/setup.py` | `test_an_operation_is_held_to_the_lock_entries_it_names` | passed, then failed |
| the request does not pin the lock's path by another digest (finding 6) | `jobs/setup.py` | `test_an_operation_is_held_to_the_lock_entries_it_names` | passed, then failed |
| a tree that is not what the pinned archive unpacks to blocks the pin (finding 6) | `jobs/setup.py` | `test_an_unpacked_tree_is_the_distribution_only_when_the_pinned_archive_u` | passed, then failed |
| a tree nobody compared is said not to have been (finding 6) | `jobs/setup.py` | `test_an_unpacked_tree_is_the_distribution_only_when_the_pinned_archive_u` | passed, then failed |
| an archive that holds links is not unpacked (finding 6) | `jobs/setup.py` | `test_an_unpacked_tree_is_the_distribution_only_when_the_pinned_archive_u` | passed, then failed |
| a pull request is of its source's own repository (finding 7) | `jobs/setup.py` | `test_what_a_request_names_is_held_to_its_shape_a_folder_a_digest_a_path_` | passed, then failed |
| a git host's redirect is not followed (finding 8) | `jobs/setup.py` | `test_a_git_host_that_answers_with_a_redirect_is_not_followed_to_an_addre` | passed, then failed |
| the folder is the setup's own (finding 10) | `jobs/setup.py` | `test_what_a_request_names_is_held_to_its_shape_a_folder_a_digest_a_path_` | passed, then failed |
| the folder is none of the pipeline's (finding 10) | `jobs/setup.py` | `test_what_a_request_names_is_held_to_its_shape_a_folder_a_digest_a_path_` | passed, then failed |
| a source's url is an address git takes for one (finding 10) | `jobs/setup.py` | `test_what_a_request_names_is_held_to_its_shape_a_folder_a_digest_a_path_` | passed, then failed |
| a digest has its length (finding 10) | `jobs/setup.py` | `test_what_a_request_names_is_held_to_its_shape_a_folder_a_digest_a_path_` | passed, then failed |
| a tool's paths are whole paths (finding 10) | `jobs/setup.py` | `test_what_a_request_names_is_held_to_its_shape_a_folder_a_digest_a_path_` | passed, then failed |
| wrapperOf names a source and a commit (finding 10) | `jobs/setup.py` | `test_what_a_request_names_is_held_to_its_shape_a_folder_a_digest_a_path_` | passed, then failed |
| a step says what it runs (finding 10) | `jobs/setup.py` | `test_what_a_request_names_is_held_to_its_shape_a_folder_a_digest_a_path_` | passed, then failed |
| tests-run counts at least one test (finding 10) | `jobs/setup.py` | `test_what_a_request_names_is_held_to_its_shape_a_folder_a_digest_a_path_` | passed, then failed |
| a task's outputs stay inside its folder (finding 10) | `jobs/setup.py` | `test_what_a_request_names_is_held_to_its_shape_a_folder_a_digest_a_path_` | passed, then failed |
| released.files are paths of the repository (finding 10) | `jobs/setup.py` | `test_what_a_request_names_is_held_to_its_shape_a_folder_a_digest_a_path_` | passed, then failed |
| a kept checksum is a digest (finding 10) | `jobs/setup.py` | `test_what_blocks_a_pin_a_revision_the_mirror_lacks_a_file_that_is_not_it` | passed, then failed |
| an answer at a checksum's address is a digest (finding 10) | `jobs/setup.py` | `test_what_blocks_a_pin_a_revision_the_mirror_lacks_a_file_that_is_not_it` | passed, then failed |
| a --run form is a job's step (finding 9) | `jobs/setup.py` | `test_a_run_form_is_a_jobs_step_for_the_inputs_it_was_written_for_and_a_s` | passed, then failed |
| a --run form is a job's step (finding 9) | `jobs/setup.py` | `test_one_request_is_a_pin_job_a_lock_a_task_made_ready_and_a_record_and_` | passed, then failed |
| what the machine may fetch from is its settings' to say (finding 9) | `jobs/setup.py` | `test_what_the_machine_may_fetch_from_is_read_from_the_runners_settings_a` | passed, then failed |
| a person is at a terminal (finding 9) | `jobs/pipeline.py` | `test_a_person_is_at_a_terminal_and_an_agents_shell_is_told_from_one_by_e` | passed, then failed |
| a session's marks are not a person's (finding 9) | `jobs/pipeline.py` | `test_a_person_is_at_a_terminal_and_an_agents_shell_is_told_from_one_by_e` | passed, then failed |
| a repository does not stand in for itself (the person's command) (finding 9) | `jobs/pipeline.py` | `test_a_repository_that_is_gone_is_asked_for_at_the_stand_in_a_person_app` | passed, then failed |
| a stand-in is a URL that can be a source (the person's command) (finding 9) | `jobs/pipeline.py` | `test_a_repository_that_is_gone_is_asked_for_at_the_stand_in_a_person_app` | passed, then failed |
| what cannot be a source is refused to a person too (finding 9) | `jobs/pipeline.py` | `test_a_request_for_a_source_the_machine_has_not_allowed_waits_for_a_pers` | passed, then failed |
| a wrapper nothing pins is said in the record (finding 11) | `jobs/setup.py` | `test_revisions_in_the_mirror_a_tree_by_its_digest_and_a_wrappers_distrib` | passed, then failed |
| free text is one line of its section (finding 12) | `jobs/setup.py` | `test_free_text_stays_one_line_of_its_section_and_a_task_nobody_resolved_` | passed, then failed |
| a task of a name the case has is not put over the other unasked (finding 12) | `jobs/setup.py` | `test_one_request_is_a_pin_job_a_lock_a_task_made_ready_and_a_record_and_` | passed, then failed |
| a task is one object (finding 12) | `jobs/setup.py` | `test_one_request_is_a_pin_job_a_lock_a_task_made_ready_and_a_record_and_` | passed, then failed |
| the free-form notes of earlier setups are not handed over (finding 13) | `llm-dlc/tools/single_run.py` | `test_a_setup_phase_runs_the_templates_texts_on_opus_and_puts_its_notes_i` | passed, then failed |

**What the fixes did to the lock.** `request.sha256` (the whole request's digest, which changed with every task
added) is now `request.inputs`; a released input's evidence has `chosen`; a revision has `wrapper`; an unpacked
tree says whether it was compared. The schema follows. A lock composed before this commit is refused by `tasks`
with what to do: compose it again.

### The second reader: the line's records, its gate and its pages

It was given the brief, this page, the follow-up brief and how to read a job's record on the watcher's line,
and nothing of how the page was arrived at. It read and ran no build. A restart of this session cut it off
after it had only read; resumed, it checked everything below against the job records and the code in one
sitting, the hour the whole-batch gate was being written, and was asked to read that gate too.

**What it traced and found to hold:** all thirteen rows of the sample's table on every column against
`sample.json`; the totals (files, bytes, pool, questions, tests, seconds, rounds); the run facts (22 of 22,
3,483 s, the two locks, S49's signature, the mirror's size); gate 1 on a real build and gate 2 but for one
row; the three pilots; the four allowed sources and the arithmetic of the follow-up brief's first forecast;
every `setup.py` command and option the skill page names; 23 sampled rows of the tables of controls (each
named test exists, and for seven the fix is where the row says).

**What it found, and what was done.**

| What it found | What was done |
|---|---|
| **The gate passes with cases withheld.** One ready case of 47 satisfies every check: "a case came ready" needs one, and the others need only a stage and an outcome | Shown the same hour by the pilot, which passed with S36 withheld. A check now fails unless every case asked to be built comes ready (`kyunmntwrpnz`) |
| **"Failed on the transplant alone" does not look at why.** The transplant step says the same words when the landed tests pass on the parent and when its build never got that far, which is what a missing input looks like; and no fetch run or offline proof covers the transplant, which is not a step of the readiness task | The gate reads the step's own exit: only a transplant whose Gradle ran through counts, then and now. The sample's four such jobs, read back from the results its work folder holds, all say `gradle-exit=0`. That the transplant is outside the readiness task stays true and is said under *The whole batch* |
| The check against rounds passes when the by-rounds record cannot be read (it was read) | A check requires it for each case compared |
| "Nothing asked outside" covers the resolutions; the pin and released-input jobs are held by a setting | Said under *What else the record says* |
| The new totals count starts of Gradle where the page counted runs | The totals name both |
| The memory sampler misses what a step writes to folders kept in memory, misses a peak shorter than five seconds, and is lost if the gate stops early | The first and the last fixed; five-second samples stay a limit, said with the figure |
| The gate's default wait (three hours) is short for 47 cases at three at a time | The batch job names its own (five hours); it was given four workers and runs three builds at a time |
| VF-070 and VF-072 said the 47 "are queued" when no such job existed | True an hour later (`20261128-213300-…`); both entries now carry its result |
| Gate 2's table gave the rerun's count of paths at the closed door under the first job's heading | Both records' numbers, and where each is |
| The comparison with rounds reads as like-for-like, and the two jobs ran under different quotas | A paragraph: the counts compare, the seconds only roughly |
| "Starts of the build tool" counted runs of the task; each run starts Gradle once for each pin | Relabelled here, in VF-070 and on the earlier line's page, with the starts of Gradle beside (32 against 120). Checked: the control's task was the same two independent steps |
| "Of the 30 revisions": a sum over two locks | 22 distinct revisions of 11 cases |
| S16: the first pilot said 2 of 11 for M3, the later runs 3, and the page did not say why | Its request named two of the four modules; said |
| The earlier line's page: "fourteen S cases came ready" | Thirteen of fourteen setups, of ten distinct cases |
| The commit cited for the sample's record is no longer on any line | The page names `pipeline.py view` as the way to find it |
| The counts of the guard-removal passes and of the test runs have no committed record | Said where the tables begin: they are the agent's own runs, in the session's published log |
| `jobs/test_setup.py` has 25 tests, the page said 15 | Both, with when |
| VF-072: "29 jobs written by the tool"; thirteen of them were written by the admission | Corrected |
| Three reruns' outputs were not applied to the tree, and the page cited their numbers without saying where they are | Said under *What ran before it, and after* |
| Gate 2's seconds were taken under a 4-CPU quota that held the step back for 13 of its 22 minutes | Said in its table |
| The sample's memory pressure, and that no build's own memory was measured | Said; the pilot of the whole batch measured it |
| S16's released-input job is a failed job | Said |
| The Gradle that ran is an unpacked tree nobody compared with its archive | Said under *What the pin jobs found*, as a limit: the machine holds the publisher's checksums and not the archives |
| `CLAUDE.md` gave a Gradle step's command for an operation without a door only (`--offline`), which behind a door makes the fetch run bring nothing | `CLAUDE.md` now gives both forms and how a step tells which |
| The follow-up brief: its first forecast is not a bound (Maven Central may have what the local copy lacked); stopping the runner does not keep a job stopped (a cancelled job runs again); its second forecast had no basis; its first step left the first outside request to the agent's reading | Each corrected in the brief: a forecast and a stop rule, what keeps a job from asking again, 12 requests for S16 (eight files and four signatures, no checksum file), and no outside request in the first cycle |
| Two controls are in other test files than the tables lead to | Said where the tables begin |

**Its second pass.** Sent back for what it had not reached and for the gate as changed, while the whole batch
ran on it:

- **The gate as it runs.** No check of it is one that cannot fail. `said_of`, `outcome_of` and the mirror's
  second address read real data rightly: it replayed them on the results of both days and on the cache (two
  files in 1,020 module files, no clash). It found four counts the gate's *summary* gets wrong: a built case
  with no job counted nowhere; `cases` and `ready` taken over every row, S16's among them; a round that ended
  at its fetch counted as a run; the cases set against 2026-11-27 leaving out those with no job. And two
  limits of the comparison: the same end is not the same transplant (one that failed by its tests then and
  does not compile now passes both days), and a transplant whose Gradle exits 0 is not yet shown to have run
  its tests. The summary is now a function of a record's rows (`gate.py --summary RECORD`), so the batch's
  record is summed by the corrected code; what each transplant said on both days is in every row, and is set
  side by side under *The whole batch*.
- **This page's corrections.** The guess at why gate 2's first record counts more paths did not fit two of its
  three numbers; the cause is traced since (a path counted once for each step). The pilot's memory figure
  left out folders kept in memory; said. One row here said VF-070 and VF-072 carried a result that was not in
  yet.
- **The follow-up brief.** "The run's next cycle is their go-ahead" would have let an agent take the watcher's
  continuation for the user's consent: the go-ahead is now a line of the continue message, which is the
  user's alone. A stop rule about files with no checksum contradicted case 2, whose job asks for none.
- **The pages against the code.** `CLAUDE.md`'s new sentences, the setup template, the watcher's setup page,
  the operating notes' entries on fetching and the door, the README's two lists of limits and
  `ARCHITECTURE.md`'s lines on setup: nothing found that the code does not do, read at those passages by
  search and not line by line.

**What neither pass did, so this review does not cover it:** the bodies of the tests, and the rows of the
tables of controls beyond the 23 sampled; gates 1 and 3's tables of fixtures; how a person at a terminal is
told from an agent's shell; a line-by-line reading of `jobs/README.md`, `ARCHITECTURE.md` and the operating
notes.

## What of setup is not built

- **A setup phase in which an agent uses the skill.** The template and the watcher's page are rewritten around
  `/run-setup`, and their tests pass, but no setup agent has run on them. In the sample the gate played the
  agent's part, with the task table the setup agent of 2026-11-27 had chosen. The first generated brief that
  names outside sources is the first real use.
- **A case whose tests need the network.** S19 is withheld: its smoke test asks `api.login.yahoo.com` for an
  OAuth2 issuer at test time. S10 and S48 were marked so on 2026-11-27 and S19 was not. Setting such a case up
  (a declared address a test may reach, or a stand-in for it) is not built and not briefed.
- **The whole batch from one request in one run.** The one request gave 43 of 47; three more came ready from
  a second request after the gate's stand-ins were repaired. The 47 were not run again on the repaired gate.
- **The door asking a real repository on purpose.** Every gate here resolved from this machine's own mirrors.
  The online paths are built and tested against loopback: the door's upstream, the pin job's
  `git clone --mirror`, a released input fetched by its address. Their first deliberate use is the run briefed in
  [`in-the-loop-door-online-follow-up-brief.md`](in-the-loop-door-online-follow-up-brief.md).
- **What the door does not serve.** It has adapters for Maven and Gradle and serves Maven's layout: an Ivy
  repository, a tool's own download of a distribution it was not pinned, and a repository that needs
  credentials are not served, and a build that needs one fails in both runs alike. A plugin of a Gradle
  settings script is resolved before the init script runs (R8).
- **A stand-in for a repository that is gone, in use.** The person's command exists and is tested; none has
  been approved on this machine, and no case of the sample needed one.
- **A switch that forbids every outside fetch.** Not built, by the user's decision (VF-083): whether anything
  is asked outside is decided by the repositories a request names and the sources the machine allows.
- **A key that is looked up.** A signature is checked with the keys the batch retained and no other. Of the S
  batch's 100 pins one is signed, so `missing` is the usual state.
- **A boundary against a task that sets out to cross it.** The sandbox is made for a build that is not trying
  to get round it; what such a task could still do is listed with the review's findings above and in
  [`jobs/README.md`](../../jobs/README.md#setup-a-running-case-asks-for).

## Left for a later cleanup brief

From the review of 2026-11-28 of the line this continues
([its table](in-the-loop-generic-jobs-pipeline-brief-results.md#the-review-of-2026-11-28-what-three-fresh-readers-found)),
as the brief says: **B2, B3, B4, B5, B9, B10, B11, B12, B14, R10 and R11** (the reporting and schema
findings), and the open parts of **B6, B16, R5 and R9**. None of them was touched here.

Of the findings the brief did name for this run: C6's last part, C9, C14, B13, B7's open part and C8's open
part are fixed, each with a test that fails before its fix. R7 has the door's own test, and its other
direction (an outside source that redirects into the machine) is now tested end to end, which the fresh
reader found it was not. R8's limits are written down and not removed. The flaky test of
`verification/test_pipeline.py` did not show in twenty runs.
