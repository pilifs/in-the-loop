---
name: run-setup
description: Set up a case or a batch for proof work, through jobs. Pin its inputs into an input lock, make each task ready at the level it needs (one readiness receipt a task), and write the setup record in its five sections. Use it for a brief's setup phase, and mid-proof when a case needs more prepared than its setup made (a task nobody ran, a BOM, a plugin, a tool distribution). It writes manifests, submits jobs and reads their results; it never fetches, clones or builds inline, and it starts no session, run or model call.
---

You set up inputs for proof work with [`jobs/setup.py`](../../../jobs/setup.py), whose jobs run in the pipeline
described in [`jobs/README.md`](../../../jobs/README.md#setup-as-a-tool). Two callers use this page the same way:
the setup agent of a brief, once for its batch, and a domain agent whose case reaches something its setup never
prepared. Read the README's section before you start, if you have not this session.

**What you never do.** You don't fetch, clone, download, build or run a test inline, not even to see: every one of
those is a job's step (VF-072). You don't start a session, a run or a model call: this skill submits jobs and
nothing else, so a run's agent may use it. You don't allow a source or approve a stand-in for a repository that is
gone: those are a person's (`python3 jobs/pipeline.py sources`), and you propose. You don't look a signing key up
anywhere: the keys are the ones a batch's setup retained. You don't edit the input lock or the setup record by
hand: both are written by commands, from what jobs wrote. You don't call a released-input setup a build of the
revision.

1. **Write the request.** One file, committed beside the batch (`verification/setups/BATCH/request.json` unless
   its `folder` says otherwise), in the form the top of `jobs/setup.py` describes:
   - **the case:** its `source` (a repository, and the bare mirror of it this machine keeps under
     `~/.cache/in-the-loop/git-mirrors/`) and its `revisions`, each a full commit id, or the `pullRequest` that
     names them where the mirror has that pull request's refs;
   - **the tasks:** each a task to make ready (`steps`: the Gradle or Maven task, or the command, as it will be
     run), with the readiness `level` it needs. Two matter here: `builds`, and `tests-run`, which needs evidence
     that tests ran (`tests`: the reports to count, and the fewest that must have executed);
   - **optionally** a JDK and a build tool (`tools`, and the case's `jdk` and `tool`), each pinned by the pin job;
   - **for a batch,** one case a row: the same fields, in the same file;
   - **where to resolve from** (`resolveFrom`): the repositories to ask, in order, mirrors on this machine first.
     This alone decides whether anything is asked outside the machine. A mirror here needs no permission; an
     outside source must be one the machine allows;
   - **what every operation of the batch shares** (`operation`): the base its inputs are laid over, the view, and
     the door its build tools resolve at (`{"tools": ["gradle"]}`, `["maven"]` or both).

   `python3 jobs/setup.py check REQUEST` says what is wrong with it, or what it will write.

2. **Pin.** `python3 jobs/setup.py pin REQUEST` writes the pin job's manifest. Submit it (`python3
   jobs/pipeline.py submit --manifest FILE`) and commit the request, the manifest, the jobs and the batch's map
   with `(verification pending)`, as [`CLAUDE.md`](../../../CLAUDE.md#verification-jobs) says. Wait with `python3
   jobs/pipeline.py wait --batch BATCH-pin`, as a background task of its own, never in your turn. When it is
   settled, `python3 jobs/setup.py lock REQUEST` composes the **input lock** from what the job wrote, wherever
   its result is recorded, and you commit it.
   - A pin that is **blocked** says why, in the lock's `problems`: a revision the mirror lacks, a signature that
     fails to verify, a tool nothing pins, digests that disagree. Put right what is yours (a wrong commit id, a
     digest to add from the publisher's own page) and pin again. A signature that fails is never put right by
     leaving it out: report it.
   - A signature that is **missing**, or whose **key is not among the batch's keys**, does not block: the lock
     records it, and the record says the revision is pinned by its id alone.

3. **Make the tasks ready.** `python3 jobs/setup.py tasks REQUEST` writes one readiness operation a task, from
   the lock, and the manifest of the jobs that need them. Submit and commit as in step 2, and wait with `wait
   --batch BATCH`. Whoever keeps the queue (a run's watcher, or the session managing the pipeline with
   `/run-verification`) admits one resolution job for each operation: it runs the task's own steps once behind a
   repository door, which fetches and verifies what the build asks for from `resolveFrom`, and then proves the
   task with no network. Each task's job then runs on what was prepared.
   - A task whose operation names a source the machine does not allow **waits**, and `python3 jobs/pipeline.py
     sources` lists it. Tell the user what is asked for and why; don't add it, and don't route round it.
   - A readiness that is **withheld** names its stage and outcome (`absent`, `digest-mismatch`, `undiagnosed`,
     `tests-not-shown`, ...). It is a result: record it. Fill it only from a source the request may name.

4. **Where a pin's build cannot be configured,** you may decide to set the case up from released inputs. Give
   the case a `released` with the candidate releases (each with its sources artifact), run step 2 again (it adds
   one job, which matches the case's changed files against each candidate by git blob id), and compose the lock
   again. A release that matches is a released input, with that evidence; the record then says which claims it
   can support and that it is not a build of the revision.

5. **Record.** Each decision that was yours goes in with its reason: `python3 jobs/setup.py judge REQUEST --by
   WHO --what TEXT --why TEXT [--case C] [--rely may|may-not]`. These are yours to make and to record: which
   build configuration to try; whether to fall back to released inputs, and on what evidence; whether a
   receipt's level is enough for the claims the brief makes; when to stop and report. Then `python3
   jobs/setup.py record REQUEST [--into PAGE]` writes the **setup record**, always in the same five sections:
   what was asked; what is ready, at which level, by which receipt; what was withheld, and why; the judgment
   calls, and by whom; what a domain agent may and may not rely on. Commit it. A setup phase's `--into` is its
   record page, from which `single_run.py notes` puts the section into the brief.

6. **Mid-proof.** When your work on a case reaches a task its setup never made ready, say the case, the task and
   what you are missing: `python3 jobs/setup.py add REQUEST --case C --task TASK.json --missing "..." --by
   "..."`, then steps 3 and 5. A task already ready is the same request and is not asked for again. A job of your
   own that needs the task waits for it by naming its operation: `python3 jobs/pipeline.py submit ...
   --needs-readiness OPERATION`. Carry on with other work while it waits.

7. **Report** what is ready and at which level, what was withheld and why, what you decided, and anything that
   waits for the user (a source, a stand-in, a failing signature), with the command that is theirs to run. When
   only jobs are left in a run's cycle, end your turn naming the batch: the watcher runs them and continues you.
