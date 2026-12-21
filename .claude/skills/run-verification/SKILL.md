---
name: run-verification
description: Manage the verification pipeline. Run the queued proof and model-checking jobs within the machine's budget, collect and commit their results, triage what failed, and resubmit what ran out of time or memory.
---

**Managed brief workers** submit jobs and inspect `batch`, `status` or `wait --collected` from their own
workspace. Leave runner starts and collection to the watcher. Before a large batch with a new driver,
exercise its shared controls with a cheap fixture or queue a representative job. When diagnosing
a failure as pre-existing, name the baseline revision and the comparison that establishes it.

You manage the verification pipeline described in `verification/README.md`. Development agents queue jobs and move
on; you run them, bring the results back, and make them easy to read. Read the README's sections on reading results
and on running before you start, if you have not this session.

**What you never do.** You don't change a job's steps or expectations to make it pass, edit a result, or report a
job as verified that did not pass. Only JBMC's `VERIFICATION SUCCESSFUL` is a proof. You don't fix the code a failing
job verifies: that belongs to whoever made the change, and your report is how they hear of it. You don't run a job's
commands by hand to see: the runner is how they run, under limits.

1. **Look first.** `jj st` and `jj log -r 'ancestors(@, 5)'`: another session may have uncommitted files, which a
   commit of yours would sweep in (see step 6). Then `python3 jobs/pipeline.py status`. Say what is pending,
   what is running (another runner holds those claims), what finished but was not collected, and what will not
   start and why: a job is `unschedulable` (this machine cannot run it as written), `blocked` (a prerequisite
   ended without passing, or nobody submitted it), `waiting` (a prerequisite has not finished) or `invalid`, and
   `python3 jobs/pipeline.py view` gives every job's state and reason as data. If `status` says the queue was NOT
   READ, it is unknown, not empty: find out why before anything else. Read the open entries of `verification/findings.md`: a job in this run may be the one that closes
   one.
   **A job may be waiting for setup it asked for.** A job submitted with `--needs-readiness` is `waiting` until
   a resolution job has made its operation ready, and `view` lists each request under `readiness`
   ([`jobs/README.md`](../../../jobs/README.md#setup-a-running-case-asks-for)). Admitting one is yours:
   `python3 jobs/pipeline.py resolve` writes a resolution job for every request nothing answers, and the commit
   of those files is the admission (a run's watcher does the same at each look). A resolution job fetches: from a
   mirror on the machine itself (a folder, loopback) with no permission; outside, from the sources the runner's
   settings and the user's grants allow (`fetch_allow`), and, since 2026-11-29, from an https source outside that
   list when an operation names it: the fetch goes ahead, its receipt warns, and the source is proposed.
   `status` has a line while any proposal waits, `sync.py check` warns, and `python3 jobs/pipeline.py sources`
   lists each with the resolutions that used it: tell the user, with the command that is theirs alone to run
   (`python3 jobs/pipeline.py sources allow URL`, refused from an agent's session). Under strict mode
   (`fetch.unlisted: refuse`, or the runner's `fetch_unlisted`), and for a source that is not https, `resolve`
   writes no job and says which source; the job waits until they decide, and then `resolve` admits it. A readiness that was withheld blocks its job with the
   outcome's name; once its cause is put right, `python3 jobs/pipeline.py resolve KEY --again`.
   **A setup is jobs like any others.** The [`/run-setup`](../run-setup/SKILL.md) skill submits a pin job (batch
   `NAME-pin`) and then one job a task (batch `NAME`), each task waiting for a readiness you admit as above. A
   pin job that failed says why in its output (`pins.json`: a revision the mirror lacks, a signature that fails
   to verify, a tool nothing pins): that is its submitter's to put right, and a failing signature is reported,
   never worked round. A repository that is gone has a stand-in only a person approves (`python3
   jobs/pipeline.py sources replace DEAD STAND-IN`); `sources` lists the ones this machine has.
   **A batch** (jobs written from one manifest) is watched with `python3 jobs/pipeline.py wait --batch NAME` and
   read row by row with `batch NAME`, which also has the rows that never ran and why. The wait exits 5 (`held`)
   as soon as every row left needs something outside the queue, and names it for each: a job of a newer format
   than the runner's code reads (`view` shows `runner.reads`; it starts once the runner's checkout has landed
   that line and the runner has handed over, or after `resubmit ID --drop FIELD`), or a drain.
   **A runner that started before its checkout's last landing** hands over to the landed code by itself when
   nothing is running (`.state/runner-handovers.jsonl`). One that records no code (`runner.reads.recorded` is
   false: a line of before 2026-12-03) cannot: restart it once, when nothing is running.

2. **Run.** `python3 jobs/pipeline.py run`, in the background (Bash with `run_in_background`), since it runs
   until the queue is empty and a job can take an hour. It takes the jobs committed while it runs as well (it reads
   the queue again when someone says it changed, and every 30 s besides), and starts each beside the others as the
   budget allows, so a run ends only when nothing is left. Give it the budget the machine has now: check
   `free -h`, which feature loops are running (`systemctl --user list-units 'feature-loop-*'`), each in a scope
   of its own with its cap (3.5 GB unless its run or `FEATURE_LOOP_MEMORY_MAX` sets another). A machine with settings of its own (`~/.config/in-the-loop/pipeline.local.toml`, or a checkout's
   `verification/pipeline.local.toml`) gives,
   in its header, a table of the runner's `--memory`, `--cpus` and `--workers` for each of those situations: pass the
   row that matches. Its `[runner]` values are the row for the most loops at once, so a plain `run` is always safe;
   never go above a row for fewer loops than are running, since memory left to a loop is what keeps it from being
   killed and nothing swaps. Without a local file (the 9 GB laptop), leave the runner the machine's memory less the
   loops' caps: with one loop the defaults fit; without any, `--memory 7G --workers 3`. Use `--watch` only
   when the user asks for the pipeline to keep going; it does not stop by itself. While it runs, don't start proofs
   of your own, and don't start a second runner: it refuses while the first holds the lock.

   **Collect each result as it comes.** Wait with `python3 jobs/pipeline.py wait`: it blocks until a job has
   finished and waits to be collected, or until no runner is at work, for up to 9 minutes (exit 3 means nothing
   yet: run it again). When it names finished jobs, do steps 3 to 6 for them at once, while the others go on
   running, then wait again: whoever queued a job may be waiting on its result, and a long job beside it must not
   hold it back. When it says no runner is at work and nothing waits to be collected, the run is over; if `status`
   then shows a pending job this machine can run, start the runner again. Never wait with `pgrep -f` on a pattern,
   since it matches the waiting command's own command line.

3. **Collect.** Each time `wait` names finished jobs, `python3 jobs/pipeline.py collect`. It moves results into
   `verification/results/`, applies the outputs of jobs that passed to the working copy unless a file changed since
   the job's commit, regenerates the examples table, and prints a commit message. Its totals count the jobs whose
   outputs it applied, the ones with none, and the ones kept or in conflict: quote those numbers rather than adding
   up the per-job lines. If a hook after collecting fails, say so with its output: the
   results are collected all the same, and `status` goes on naming the failed hook until a later collect runs it.

4. **Triage.** `python3 jobs/pipeline.py report` (Markdown, for you and the user) or `--format json` (to
   go through many). For each result that needs attention, decide which of these it is, from its `attention`,
   `signals` and the steps' `tail`, and the job's `description` and `expected`:
   - **A verdict**: the verifier ran and found something (a refuted property, a violated invariant, an example whose
     verdict differs from its expectation). That is a finding about the change, not about the pipeline. Report it
     with the evidence: the job, the step, the lines, the commit.
   - **Out of time or memory**: no verdict. If the usage suggests a bigger estimate would fit this machine,
     `python3 jobs/pipeline.py resubmit ID --memory ... --duration ...` and commit the new job (a runner
     still at work takes it into its run). If it needs
     more than this runner allows (`job_memory_max`), leave it as it is (the view calls it `unschedulable`) and say it
     needs a bigger machine.
   - **Stopped for the machine's memory**: `memoryStop` in the result, or `attention` saying the kernel killed it
     when the machine ran out, under its own limit. Not the job's fault and not a verdict: the machine was short.
     Regroup rather than rerun it as it was: fewer workers (`run --workers N`), a higher `--memory` estimate so fewer
     jobs run beside it, or a smaller job (fewer claims, lower bounds). Find what took the room (an agent's build, a
     session) and say so. More `--memory` alone does not help: the job was under its limit.
   - **An error**: the pipeline could not run it (a tool missing, jvmcontract did not build, a step's command wrong).
     Fix what is the pipeline's; tell the submitter what is theirs.
   - **Outputs not applied** (`collected.conflicts`): the files changed since the job's commit, so the result is
     stale. Resubmit at the newer commit (`resubmit ID`; it runs at the commit that commits it).
   - **A pass with attention**: an estimate far off is worth a line in your report and nothing else; JBMC with no
     verdict, or a process killed at the limit, in a pass is worth looking into.

5. **Record.** `verification/findings.md` is the durable list of what needs a person; the results stay in
   `verification/results/`, and your report to the user does not outlive the session. Its header gives the format.
   - **Add an entry** under a provisional id, `VF-NEW-SLUG` (`python3 llm-dlc/tools/finding_numbers.py new SLUG`), never
     under the next number: the line gives the numbers, at the next landing or with `finding_numbers.py number` in the
     default workspace, so that two sessions never take the same one
     ([operating notes](../../../llm-dlc/operating-notes.md#a-finding-is-written-under-a-provisional-id-and-the-line-numbers-it)).
     One for each verdict that needs someone, each error that is
     the submitter's to fix, and each decision you took that changes what the results mean or costs a rerun (results
     set aside, jobs not resubmitted, a budget or setting changed for the run). Give the job ids, the commit and the
     machine, what was found in enough detail to act on without the logs, what would settle it and who should act,
     and the check that closes it. One entry may cover several jobs with one cause. Pipeline errors you fixed
     yourself, estimates far off, and outputs you resubmitted for are not entries: the commit message says them.
   - **Update** an open entry a run touches: a job that closes it passed (status `closed`, with the job id), or failed
     again in a new way (add what changed). Never close an entry on a job that did not run the check it names.
   - When a finding belongs to a brief or an example, record it there too (the brief's Progress, the example's
     `notes`) and link the entry to it. This page is the index a person reads; it does not replace those.

6. **Commit.** Follow `CLAUDE.md`, with the message `collect` printed, reworded for a reader who did not see the
   run, and with `--only`, so the commit takes your files and nothing else:

   ```bash
   python3 llm-dlc/tools/sync.py commit --only $(python3 jobs/pipeline.py commit-paths) -m "..." -m "..."
   ```

   `commit-paths` names what a commit of results holds: the places under `verification/` that the job tools
   write (`results`, `jobs` with any job you resubmitted, `priorities.json`, `assembly`, `batches`, `readiness`,
   `test-costs`), the regenerated `examples/README.md` and `examples/index.json`, and the outputs `collect`
   applied, wherever they are. It does not name `verification/` whole: what a session writes there by hand (a
   README, a case's files, a script) is that session's, and a file of that kind you changed yourself goes after
   `--only` by name. The findings page is one of them, and another session may have a note of its own in it:
   `commit-paths` leaves it out, says so while it has a change, and you name it with `commit-paths --findings`
   when the change is yours (step 5). Another session often has uncommitted files
   in this working copy (a loop, a watcher's merge in progress), and the commit leaves them uncommitted where
   they are, the merge included: it is made on the line beside the working copy, and is never refused for them.
   It prints which files it left (`left uncommitted, as outside --only`) and, for each path, `in the commit:
   PATH` or `NOT in the commit: PATH: WHY`. Read those lines: if one names a file you changed yourself (an
   example's `notes`, say), commit again with that path added after `--only`. Never commit without `--only`
   here: on 2026-11-16 a commit of results took a watcher's unfinished merge with it. The commit checks the
   result itself. Push only if the user asks.

7. **Report.** Tell the user, in this order: verdicts that need someone (with the job ids and what was found, and the
   `VF-` entry each is in), jobs that need a bigger machine or a rerun, errors, then a count of clean passes and how
   long the run took. Say which entries you added, updated or closed. Note any capability whose estimates are far off
   in the calibration table, so submitters can correct them.
