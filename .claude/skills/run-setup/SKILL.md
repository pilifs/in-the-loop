---
name: run-setup
description: Set up a case or a batch for proof work, through jobs. Pin its inputs into an input lock, make each task ready at the level it needs (one readiness receipt a task), and write the setup record in its five sections. Use it for a brief's setup phase, and mid-proof when a case needs more prepared than its setup made (a task nobody ran, a BOM, a plugin, a tool distribution). It writes manifests, submits jobs and reads their results; it never fetches, clones or builds inline, and it starts no session, run or model call.
---

You set up inputs for proof work with [`jobs/setup.py`](../../../jobs/setup.py), whose jobs run in the pipeline
described in [`jobs/README.md`](../../../jobs/README.md#setup-as-a-tool). Two callers use this page the same way:
the setup agent of a brief, once for its batch, and a domain agent whose case reaches something its setup never
prepared. Read the linked setup overview and the sections for this task.
For [a gap mid-proof](../../../jobs/README.md#add-a-task-mid-proof), check the request and phase owner at step 6.

Use the [proof storage router](../../../jobs/storage.md) for an allocation, a previous input receipt or a project lookup.

**What you never do.** You don't fetch, clone, download, build or run a test inline, not even to see: every one of
those is a job's step (VF-072). You don't start a session, a run or a model call: this skill submits jobs and
nothing else, so a run's agent may use it. You don't allow a source or approve a stand-in for a repository that is
gone: those are a person's (`python3 jobs/pipeline.py sources`), and you propose. You don't look a signing key up
anywhere: the keys are the ones a batch's setup retained. You don't edit the input lock, the pin job's output or
the setup record by hand: each is written by a command or a job, and a lock that is not what the jobs' outputs
give is refused by whatever reads it. You don't run a job's own step yourself (`setup.py pin --run`, `released
--run`): it refuses outside a job. You don't call a released-input setup a build of the revision.

**What the product decides, and you don't set by hand** (VF-097, 2026-12-03). Each of these was a workaround some
setup made, and each is now a default that is recorded where a domain agent reads it:
- how many rounds a resolution takes: it goes on while a round asks the door for something new. Give an operation
  `rounds` only to stop it sooner;
- a Gradle home: the template's step keeps one between rounds, and the resolver clears what it remembers of failed
  lookups. Don't empty it, and don't give each run a new one;
- Byte Buddy's agent in a test JVM, a parent side with no test to run, the flags a project's offline build needs,
  and the JDK a build's toolchain names: the task template decides them (step 1a);
- a JDK offered to a build as another version: only with a judgment call on record (`--rely may-not`) that the
  case names. Without one, the JDK is asked for by its release and fetched by its publisher's checksum;
- a project's own verification, and its build files: you don't turn the first off or edit the second to get past
  a door (2026-12-03). A signature (`.asc`) and a file with a `.sha256` or `.sha512` beside it are staged; a file
  its repository serves with no checksum at all is proposed for the profile by the digest the withheld receipt
  states (`unvouched`), with your judgment; propose the build's Ivy repositories under `ivy`. If a
  setting does turn verification off or change a file of the pin, the step records it and the review that uses
  the setup says so.

1. **Write the request.** One file, committed beside the batch (`verification/setups/BATCH/request.json` unless
   its `folder` says otherwise), in the form the top of `jobs/setup.py` describes:
   - **the case:** its `source` (a repository, and the bare mirror of it this machine keeps under
     `~/.cache/in-the-loop/git-mirrors/`) and its `revisions`, each a full commit id, or the `pullRequest` that
     names them where the mirror has that pull request's refs;
   - **the tasks:** each a task to make ready (`steps`: the Gradle or Maven task, or the command, as it will be
     run), with the readiness `level` it needs. Two matter here: `builds`, and `tests-run`, which needs evidence
     that tests ran (`tests`: the reports to count, and the fewest that must have executed);
   - **optionally** a JDK and a build tool (`tools`, and the case's `jdk` and `tool`), each pinned by the pin job.
     A distribution says how a task gets it: `as`, a place in the task's view, or `tree`, the folder it was
     unpacked to (with `path`, the archive, where the machine holds it, so that the two are compared). Name the
     distribution of a revision's Gradle wrapper as a tool (`wrapperOf`), or the record says nothing pins it;
   - **the tasks a plan names:** a Proof Workflow case has a plan (`plan.json` beside the `comparison` its case
     names), and the proof stage looks its tasks up by name: `route.setupTask`, and `environments.ROLE.task` for
     each role. `expand` writes an immutable `serves` mapping when the pinned template can supply the same
     steps for several names. A distinct routing subject or a role needing a different level keeps its own
     task. The setup record and the handoff check each mapped role against the original receipt.
     A plan may also pin the JDK a role runs on (`environments.ROLE`: `match`, `version`, and optionally `vendor`,
     `treeSha256` or `jdkId`). `expand` reads the pins into the case (`planPins`) each time it runs, and gives the
     template a release that is pinned exactly, so that JDK becomes one of the case's tools: pin again when
     `expand` says the request's tools changed. Don't copy a plan's release into the case's own `jdkExact`: that
     entry is for a release the case names itself, and a plan revised to another release is then refused against
     it. Use a distinct `jdkId` for each patch build of the same feature version.
     When `expand` lists a case under `refused` (conflicting unnamed pins), its other cases are
     written; revise the plan or the case's template and run it again. A case with tasks of its own names the
     pinned JDK among its task's `tools` itself;
   - **a request you reuse:** a later assessment of a comparison names the first assessment's request (its
     comparison record has `setup.created: false`). Use it as it is: `check`, `record` and `judge` read it for
     your assessment, from your own checkout, and you may not land changes to its folder. The queue
     writes the setup page without a setup leg when the existing handoff qualifies. New judgments stay
     in `setup-judgments.json` beside your comparison. `expand` writes nothing
     of your plan into it and prints what your plan pins and names beyond it (`leftAsFiled`); `record --into`
     then says which of those the request's tasks do not meet.
     Three setups of one wave served `caller-runtime` as the template's `landed-tests`, said so in a judgment
     call, landed as complete and were refused by the proof stage (VF-108, 2026-12-04): a name is served by
     another task only through a record the tools read (step 5);
   - **for a batch,** put all participating cases in one request. In [whole-brief setup](../../../jobs/README.md#one-setup-across-a-whole-brief),
     a shared pin counts once against each participating allowance. Queue time is excluded.
   - **for a prior verified deployment,** declare [`reuseReceipts`](../../../jobs/README.md#reusing-a-pinned-build)
     in the request. Keep the original specs available. The lock checks the digest, both pins, execution level,
     tool inputs and source job. If all tasks are reused, go straight to the record.
   - **for a dated branch or release tag,** a plain case may use `refs` with a `tag` or `branch` and zoned `at`
     for each side. The lock holds the selected commits and signature checks.
   - **where to resolve from** (`resolveFrom`): the repositories to ask, in order, mirrors on this machine first.
     This alone decides whether anything is asked outside the machine. A mirror here needs no permission. An
     outside source is best one the machine allows; an https one outside the list may be named when it is the
     right one (your judgment: the project's own repository, or a mirror a past setup used), and its fetches are
     warned and the source proposed. Be as careful with a listed source as an unlisted one;
   - **what every operation of the batch shares** (`operation`): the base its inputs are laid over, the view, and
     the door its build tools resolve at (`{"tools": ["gradle"]}`, `["maven"]` or both).

   Every key a request may carry is in the table at the top of `jobs/setup.py`. `python3 jobs/setup.py check
   REQUEST` says what is wrong with it, or what it will write. A task's `outputs` are paths inside its own output
   folder (`$ITL_READINESS_OUT`), and a task writes nowhere else that lasts: what a step leaves in the work tree
   of a fetch run is thrown away.

   **1a. A merged pull request's two pins use the task template; don't write its task.** Give the case its
   `source`, its `revisions` (`fix` and `parent`) and `"template": "landed-tests"`, with no `tasks`, `jdk` or
   `tools`, and run `python3 jobs/setup.py expand REQUEST` once the mirror holds the pins (before that it says
   which cases wait for the pin job; run it again after). It writes into the request what
   [`jobs/template.py`](../../../jobs/template.py) works out, and the case's spec beside it
   (`FOLDER/cases/CASE.json`):
   - the build tool, the Gradle distribution each pin's wrapper names, and the JDKs the build's toolchain names,
     read from the mirror at the pins;
   - the repository's **build profile**, [`jobs/profiles/OWNER/REPO.json`](../../../jobs/profiles/README.md): the
     settings earlier setups found, each with its reason, the revisions it was seen at and the judgment that
     introduced it. Start from it. Keep `jobs/` unchanged during setup. Try a setting in the case's
     `template` as `set` with `why`. Propose reusable changes in `profile-proposal.json`, a list of complete
     profiles beside the request or, for a reused request, beside the assessment's comparison. Include the
     reason, revisions and judgment. Run `setup.py check` to validate. A product change promotes accepted
     profiles. Until then, `setup.py record` flags each case-level setting no profile holds, and a resolution you had to give
     more memory than its task states (a profile's `resources`), until the profile has it. A profile also states
     the files a task of the build fetches by itself (`prepared`: Caffeine's `downloadCaffeine`), which the pin
     job pins and the step answers for on loopback, so that the task runs; don't leave such a task out with a
     flag unless the case must go without the file (`"withoutPrepared": [ID]`, which takes the profile's
     recorded alternative and says so in the record);
   - **the runtime closure**, when the brief names a runtime observation: say `"runtime": true` in the case's
     template options. The step then keeps each changed module's sibling jars at the same pin and records its
     resolved runtime scope, and a caller's class path is taken from the receipt (`python3 jobs/classpath.py
     write RECEIPT --module MODULE`), never listed by hand; a jar beside that scope is a declared exception
     with its reason. A sibling the module takes as `provided` or `compileOnly` is no entry of its scope: name it
     as a module too (`--module` again), which the same receipt holds when the landing changed it or the case
     lists it under `runtime`. A kept bundle (a shaded jar, a jar with its dependencies) no longer makes the
     receipt too large to commit: a list of more than 2,000 entries is a record of its own in the readiness
     store, named in the receipt by its digest, and `python3 jobs/readiness.py entries RECEIPT` reads and checks
     every list (exit 1 and the way to take it back, when one is not on this machine);
   - each JDK: this machine's when it holds that release, else a tool of the kind `jdk-distribution`
     (`{"vendor": "temurin", "version": "17.0.10+7"}` or `{"feature": 27}`), which the pin job pins by its
     publisher's checksum. The pin job installs new template distributions by digest and verifies their
     release and tree. A claim that names an exact release says so in the case
     (`"template": {"task": "landed-tests", "jdkExact": {"17": "17.0.10+7"}}`). `hold-jdks` remains available for historical requests;
   - additional evidence uses the [template options](../../../jobs/README.md#template-options-and-runtime-selection).
     For a Commons test JAR use `"attachedClassifiers":["tests"], "classpathScopes":["runtime","test"]`.
     For integration tests use Maven `failsafe` or Gradle `testTasks`. Use `keepMavenPlugins` with
     `pluginReports` for compatibility checks, `consumerCheck` for isolated Maven consumers and
     `inspectConfigurations` for Gradle closures;
   - the task itself, `landed-tests`, whose step is [`jobs/case_task.py`](../../../jobs/case_task.py). It checks
     each pin out the one way that works in the sandbox (fetched by its id from the bare mirror into a repository
     of the step's own, at depth 1: `git clone --shared` fails there), builds, and runs the landed test classes:
     the changed test files that exist at the fix. The parent side is build-only by itself where the parent has
     none of them or its copies run no test. A landing that changed no test class is a task at the level `builds`,
     unless the case names the class to run (`"tests": ["MODULE:CLASS"]`). Byte Buddy's agent is loaded at the
     start of a test JVM whose class path holds it. Each of these is in `tests-STEP.json` under `decisions`, and the setup record repeats them.

   `expand` changes the request's tools, so pin (again) after it. A case the template does not fit (no Maven or
   Gradle build, more than one build) keeps a task you write, as before.

2. **Pin.** `python3 jobs/setup.py pin REQUEST` writes the pin job’s manifest. For both pin and task manifests,
   use `python3 llm-dlc/tools/brief_queue.py batch submit ENTRY setup all FILE` in a whole-brief setup.
   This registers each position’s limits and wait set. For ordinary setup use `python3 jobs/pipeline.py submit --manifest FILE`.
   Commit the request, the manifest, the jobs and the batch’s map
   with `(verification pending)`, as [`CLAUDE.md`](../../../CLAUDE.md#verification-jobs) says. For pins and other short jobs, run
   `python3 jobs/setup.py wait REQUEST --phase pin` in this cycle. It waits up to three minutes for this
   batch and checks the pin output wherever the runner staged or collected it. When it settles, run
   `python3 jobs/setup.py lock REQUEST` and continue. A failed pin returns its problems for you to act on
   here. At a timeout (exit 3), finish independent work, then name the batch for the watcher. A held batch
   (exit 5) needs the action it names. An unreadable queue (exit 4) has unknown status.
   - A pin that is **blocked** says why, in the lock's `problems`: a revision the mirror lacks, a signature that
     fails to verify, a tool nothing pins, digests that disagree. Put right what is yours (a wrong commit id, a
     digest to add from the publisher's own page) and **pin again**: `setup.py pin REQUEST` writes the manifest
     again, and submitting it writes another job, because the request's inputs are part of the job's work. Until
     that job has run, `lock`, `tasks` and `record` say that the inputs have changed. A signature that fails is
     never put right by leaving it out: report it.
   - The same holds whenever you change what is pinned (a revision, a tool, a tag, the keys, a released
     candidate): pin again, then compose the lock again. Adding a task changes nothing that is pinned.
   - A signature that is **missing**, or whose **key is not among the batch's keys**, does not block: the lock
     records it, and the record says the revision is pinned by its id alone.

3. **Make the tasks ready.** `python3 jobs/setup.py tasks REQUEST` writes one readiness operation a task, from
   the lock. If every task is reused and no new manifest is emitted, go to step 5. Otherwise submit the
   returned manifest through the [same owner](../../../jobs/README.md#setup-as-a-tool) as the pin, commit as in step 2, and use
   `python3 jobs/setup.py wait REQUEST --phase tasks` for a short batch. Whoever keeps the queue (a run's watcher, or the session managing the pipeline with
   `/run-verification`) admits one resolution job for each operation: it runs the task's own steps once behind a
   repository door, which fetches and verifies what the build asks for from `resolveFrom`, and then proves the
   task with no network. Each task's job then runs on what was prepared.
   - A task that fetched from a source outside the list is **warned** (its receipt's `warnings`), and `python3
     jobs/pipeline.py sources` proposes the source. Say so in the record, with why you named it; adding it to the
     list is the user's. Under strict mode, or for a source that is not https, the task **waits** instead: tell
     the user what is asked for and why; don't add it, and don't route round it.
   - A readiness that is **withheld** names its stage and outcome (`absent`, `digest-mismatch`, `undiagnosed`,
     `tests-not-shown`, ...). It is a result: record it. Fill it only from a source the request may name.
   - **Stuck-case budget cap:** Spend at most **two** retry iterations (rebuilds, resolution adjustments, or fallback
     re-submissions) on any single case after its initial attempt. If a case is still withheld after two failed
     retries, record a judgment call (`--rely may-not`) stating the root blocker and what was tried, keep that case
     withheld in the setup record, and let the batch proceed with its ready cases rather than burning further turns
     chasing one outlier.

4. **Where a pin takes an input from its project's own unreleased builds** (a parent POM or a sibling
   repository's jar at a `-SNAPSHOT` version that no repository serves any more), rebuild it before any other
   fallback. Name the input's repository as a source of the request, and give the case
   `"rebuild": [{"source", "branch", "version", "provides": ["group:artifact"], "why"}]`, in the order they
   build. Then `expand` (it writes the task `rebuilt-inputs`), pin (the pin job brings the branch up to date,
   chooses each revision by the one rule and records it: the last commit on the branch at or before the case's
   fix that states the version), `lock`, and `tasks`, which asks for the rebuild alone and says which tasks
   `wait` for it. When its receipt is ready, run `tasks` again: it writes the case's other tasks, which read the
   kept tree at their door. You choose no revision and copy no jar by hand. The record, the handoff and the
   review say the input is a reconstruction; say so in your report too. A nightly or timestamped snapshot its
   publisher still serves needs none of this: it is fetched and pinned like any file.

   **Where a pin's build cannot be configured** otherwise, the ladder comes next for a template case whose task was
   withheld because a SNAPSHOT its build needs has gone (`fetch`, `absent`): write the record (step 5), then
   `python3 jobs/setup.py fallback REQUEST`. Its first call adds the task `exact-sources`, which builds the
   changed module from its exact pinned sources, resources and version template with javac alone; run step 3
   again. Only where that task is withheld too does a second call add the released inputs, under the user's
   standing decision of 2026-11-26, and you pin again. Each step records its own judgment call with the condition
   the claims then carry. For any other case, you may decide to set it up from released inputs yourself. Give
   the case a `released` with the candidate releases (each with its sources artifact and its JAR: the JAR is the
   input, and a release with none on this machine is no released input), run step 2 again (it adds one job, which
   matches the case's changed files against each candidate by git blob id), and compose the lock again. A release
   that matches is a released input, with that evidence; the record then says which claims it can support and
   that it is not a build of the revision.
   - The files matched are the revision's own diff. Name them yourself (`released.files`) only where the diff is
     not what should be matched, and expect the record to say so: how many files the revision changed, and which
     your list left out.
   - A JAR whose signature (`.asc` beside it) fails to verify blocks the lock, as a revision's does. Such a
     release is not used on your judgment: take the candidate out, or report it.
   - Where no release matches, the case is withheld with how near each candidate came. Using the nearest one all
     the same is a judgment call to record (step 5), and it is then not a released input.

5. **Record.** Each decision that was yours goes in with its reason: `python3 jobs/setup.py judge REQUEST --by
   WHO --what TEXT --why TEXT [--case C] [--rely may|may-not]`. A call that turns out wrong is replaced, not
   deleted: `--supersedes N` names the earlier call (the record numbers them J1, J2, ...), which stays in the record
   marked withdrawn and is no longer under what a domain agent may rely on. These are yours to make and to record: which
   build configuration to try; whether to fall back to released inputs, and on what evidence; whether a
   receipt's level is enough for the claims the brief makes; when to stop and report. Then `python3
   jobs/setup.py record REQUEST [--into PAGE]` writes the **setup record**, always in the same five sections:
   what was asked; what is ready, at which level, by which receipt; what was withheld, and why; the judgment
   calls, and by whom; what a domain agent may and may not rely on. Commit it. A setup phase's `--into` is its
   record page, from which `single_run.py notes` puts the section into the brief (it takes the record alone: the
   free-form notes of earlier setups are no longer handed over). A task is in the record as ready only by a
   receipt that shows it: for its operation, at its level, with an offline run that passed.

   For a case with a plan, the record also says how the setup accounts for each task the plan names (`plan`:
   `ready` under the plan's name, `mapped`, `withheld`, `missing` or `insufficient`), and **`record` exits 1 while
   one is missing or insufficient, or is withheld and every claim needs it** (the route's task, a role every
   claim requires: the proof stage could admit nothing), naming the plan's task and the tasks that are ready: the
   setup is not complete, and its landing writes a stop in place of the handoff, so the entry waits where the
   reason is said. The same holds for a runtime the plan pins (`plan.runtime`): while the JDK a role would run
   on is not the pinned one, `record` says so in the proof stage's own words (`needs 21.0.13+9-LTS (exact),
   prepared 1.8.0_512 from Eclipse Adoptium`) and exits 1. For a request you reuse from an earlier assessment,
   `record --into PAGE` writes your page alone and leaves the request's own record as it is. A task under the plan's own name is held to its role too: one that `expand` wrote at `builds`
   because the template found no test is ready and does not serve a role that runs tests, and the record says so.
   The ways through, in the order to prefer them:
   - prepare the task under the plan's name (`expand`, or `add` for a task of your own);
   - map the name to a ready task: `python3 jobs/setup.py map REQUEST --case C --plan-task NAME --task TASK --by
     WHO --why TEXT`. The mapping is your word for *which* task; whether it serves is read from that task's
     receipt against what the plan's role needs (its level; for a role that runs tests, tests that executed; an
     inventory of what each side built; for a public caller whose route names a module, each side's runtime
     closure, the template's `runtime` option). A mapping whose receipt falls short is refused, saying what is
     lacking. The command keeps the mapping as a record of its own beside the request (`task-mappings/`), and
     only a mapping with that record counts: don't type `serves` into the request;
   - revise the plan to name the task you prepared: `python3 llm-dlc/tools/project_plan.py revise URL --phase
     setup --run RUN --rename-task NAME=TASK --what TEXT --why TEXT`. The frozen plan stays beside the revision,
     the same check of the receipt applies, and the review names the revision. Don't look for revisions to make:
     the command is there for when you see a reason.

   Where a task's steps keep the archives they build anywhere but the side's own folder (`$CASE_JARS_TO/SIDE/`,
   where the template puts them), record the place: `python3 jobs/setup.py staged REQUEST --case C --task TASK
   --at main`, or give each row of the task's `artifacts-SIDE.json` its own `staged` path. The proof job finds
   each archive through that record (VF-110: two review jobs stopped at their first digest check because their
   setups staged under `main/`).

6. **Mid-proof.** Keep [an earlier assessment’s request](../../../jobs/README.md#reuse-an-earlier-assessments-request)
   unchanged. In a [whole-brief domain phase](../../../llm-dlc/whole-brief.md#set-up-and-prove), use the sealed
   setup handoff. Report missing prerequisites. Submit a consumer only for a ready position, with
   `python3 llm-dlc/tools/brief_queue.py batch submit ENTRY domain POSITION FILE`.
   For a [readiness dependency](../../../jobs/README.md#setup-a-running-case-asks-for), use the task’s `receiptKey` from the handoff.

   For a request your phase can change, run
   `python3 jobs/setup.py add REQUEST --case C --task TASK.json --missing TEXT --by WHO`, then steps 3 and 5.
   A ready task keeps its receipt. Reusing a task name requires `--replace`.
   For an ordinary consuming job, give `--needs-readiness` the task’s `operation` file from `tasks`.
   Carry on with other work while it waits.

7. **Report** what is ready and at which level, what was withheld and why, what you decided, and anything that
   waits for the user (a source, a stand-in, a failing signature), with the command that is theirs to run. When
   only jobs are left in a run's cycle, end your turn naming the batch: the watcher runs them and continues you.
