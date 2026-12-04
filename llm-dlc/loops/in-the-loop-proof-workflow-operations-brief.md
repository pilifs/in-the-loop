# Let a Proof Workflow wave run unattended

## Outcome

The first live parallel wave of the Proof Workflow (2026-12-04: JUnit #6307's original and the eleven first attempts of `java-pr-proof-transfer-20`, under the assembly policy) reached its results. But a person or the watcher had to step in again and again:
- every generate land was refused until a hand fix of the allowed outputs;
- two lands were refused over an allow-list change, and each left its phase open, holding a slot, until the user decided;
- a plan and its setup named the same task differently, and the entry blocked;
- a frozen routing blocked an entry that today's classifier settles;
- every finished run waited for the watcher's `--finish` before its slot freed;
- a queue command waited 7.5 minutes, silently, behind a landing;
- the spend and start limits had to be raised by hand because they never reset.

After this brief a wave runs from submission to its last publication without a person, except for the decisions that are a person's. Each item below is something the product does itself, or refuses with a named reason, with a test that fails on today's code. Update `ARCHITECTURE.md`, `llm-dlc/specification.md`, `llm-dlc/project-proof.md`, `llm-dlc/operating-notes.md` and `jobs/README.md` in the same commits, and the findings named below, item by item.

## Order and scope

This runs after `in-the-loop-redact-by-default` and before `java-pr-proof-transfer-20`, whose twelve first attempts have ended but whose ledger that study still has to freeze. So:
- **Don't reopen, rerun, replan or reland any entry of the batch `ad6115c77bb86fd11ec80cfede8f40e28d18c2b85136911bbda5c0925ae451c4`**, and leave its recorded outcomes as they are, blocked ones included.
- Test each change on stand-ins, or on cases of earlier campaigns (`verification-intake-fast-follow-10`, `guided-java-pr-calibration-10`). The batch's own records may be read, never rerun.
- A fix that would change how one of the twelve would have gone is recorded as such, for that study to read.

Leave these out:
- redaction (`in-the-loop-redact-by-default`);
- runner compatibility and the publisher's evidence rules (`pr-consumer-evidence`);
- the user's open decisions (VF-097 items 16 and 18, VF-100);
- reusing segments between a session's snapshots;
- the monitor checker's signature support.

## 1. Nothing blocked holds the rest

- **A blocked entry holds the whole queue.** `next` hands the queue to the dispatcher while the first entry left is a Proof Workflow entry (`brief_queue.py`, `cmd_next`), and goes no further. An entry blocked for a person's decision therefore stops every brief behind it: JUnit #6307's generated brief (frozen routing) and Spring #37234's (VF-108).
- **Move a blocked entry to a dead-letter list until it is unblocked.** An entry whose blocker is named leaves the queue for that list, keeping its state, its blocker, its batch and position, and the commit at which it blocked. The queue moves on.
  - After each landing, re-check every dead-lettered entry's blocker against the landed line.
  - An entry the line now unblocks returns to dispatch, and the record names the commit that unblocked it. That is how product or operational work that aims to unblock cases shows that it did.
  - A brief may name the dead-lettered entries it aims to unblock. Its results then say, for each, whether it was unblocked and by which commit.
  - A person can hold an entry in the list whatever the line does. Hold the blocked entries of batch `ad6115c77bb86fd11ec80cfede8f40e28d18c2b85136911bbda5c0925ae451c4` there until `java-pr-proof-transfer-20` has frozen its ledger: a fix from this brief must not restart one of its first attempts.
  - It takes an entry that has started, as long as none of its phases is running. Spring #37234 had run its setup before it blocked, so `move` refused it, and on 2026-12-04 it was withdrawn so that the queue could reach the briefs behind it (VF-108).
  - A withdrawn generation can be reopened (`brief_queue.py reopen NAME --generation G`, with `--dry-run`). It returns to the dead-letter list or the queue with its records and whatever of it had landed, its setup included, without rerunning what landed. Its history keeps both the withdrawal and the reopening. Reopening is a person's call.
  - `brief_queue.py list` and `status` show the list, and `release` and `hold` act on it.
- **A refused land keeps its phase open.** It held a session slot and its reservation until a person acted, and with five open phases the wave stopped at "session capacity" (VF-109). A refused land frees the slot, keeps the reservation's real cost, and marks the phase as awaiting a decision.
- **The queue lock is held through a whole landing.** `next --finish` lands and publishes inside `locked()`, so `add`, `set`, `move` and `remove` wait without a word. On 2026-12-04, an `add` waited 7.5 minutes behind Commons Collections #742's landing. Hold the lock only for the queue's own read-modify-write. A command that must wait says who holds the lock, since when and for what, and gives up after a stated time.
- **A commit from the shared default checkout can take another session's changes.** The watcher, the queue's commands and other sessions all write in the default working copy. Any tool that commits there (the queue's `add`, `move` and `remove`, and `sync.py commit --only`) can take what another session left uncommitted. It happened three times on 2026-12-04:
  - an advisor's `commit --only` of this brief committed only trace manifests, and the edit it left behind made the next landing refuse until it was committed again;
  - an advisor's finding note went into the watcher's "Record verification results" commit;
  - the watcher's merge of a landed change went into an advisor's `add` commit, under the add's description.

  The content was right each time, but the descriptions and the order were not, and the watcher now waits for the working copy to be clear before it merges. **Don't solve this by refusing or blocking** (the user, 2026-12-04): a command must not be held up because someone else has work in progress. Make each command commit only what it made, and leave everything else where it was, untouched and still uncommitted. It could build its commit from its own paths on top of the line rather than from the working copy, set other changes aside and put them back, or give the queue's commands and other sessions workspaces of their own. A commit that was asked for named files says whether each of them is in it.
- **Measure where a landing spends its time.** The watcher observed the jsoup #2615 domain landing still running the script-inventory projection at 942 seconds. For each landing attempt, including a refusal or retry, report the phase/run identity, outcome, total elapsed time after acquiring the landing writer, and time in rebase or merge, checks, generated-file projections, publication, and commits. Show time waiting for the writer separately. Count each interval once, expose any remaining overhead, and distinguish skipped stages from missing measurements. Keep these timings with the attempt so the watcher can identify the slowest stage across a wave.

## 2. The watcher only for what needs judgment

- **A finished run waits for `--finish`.** Each run's slot frees only when the watcher acknowledges it. When a run ends and its land is clean (no refusal, no conflict), the dispatcher lands it and admits the next. The watcher is called for a refusal, a conflict or a stop.
- **A phase waiting on its jobs counts as work in progress.** A setup or domain phase whose agent has stopped to wait for jobs (resolutions, builds, proofs) still takes its stage's slot, its session reservation and a place in `ahead`. On 2026-12-04 at 10:00Z, two setups waiting on resolutions held generation paused by the backpressure, while all three domain slots and most of the runner sat idle. A long proof job would hold a domain slot the same way. Use two kinds of limit:
  - **A running limit per stage**, for its phases with an agent at work. These alone count against `sessions` and in `ahead`.
  - **One cap on cases in flight**, across all stages, waiting phases included. Without it, a phase that starts waiting frees its running slot, so the dispatcher can keep opening cases. Each holds a workspace, its jobs' disk and its committed spend, and many half-finished cases would pile up behind the runner.
  A phase whose jobs return resumes only when its stage has a free running slot, so neither limit is exceeded when many waits end at once. A waiting phase holds no session reservation: its jobs are counted through the runner's claims, as today.
- **The limits never reset.** `maxSpendCents` and `maxStarts` are lifetime totals (VF-104, left open 2), so every later wave needs a person to raise them. Scope both to a wave, a submitted batch or a stated period, keeping the lifetime totals for reports. Let each also be set to `unlimited` (`brief_queue.py assembly maxSpendCents=unlimited maxStarts=unlimited`). The user runs on a subscription plan and manages spend there, for now. With a limit unlimited, nothing is refused for it, but the ledger still counts every phase's real cost and starts, and `assembly`, `status` and the reports show them. Make `unlimited` the setting on this machine once it is built, and say so in the results.

## 3. Phases that agree with each other

- **A phase's outputs are declared in two places.** The generate prompt tells the author to save files that `assembly_records.phase_outputs` refused, so every generate land was refused until the watcher's hand fix. Make the prompt's list of a phase's outputs and the landing's allow-list come from one declaration. Add a test that takes a real generate run, on a stand-in client, through to its land.
- **A plan and its setup name tasks independently** (VF-108). Three of the twelve first attempts blocked on it. Spring #37234's plan named `caller-runtime`, and its setup served it as `landed-tests` (J1). jsoup #2595's did the same (J2), and so did Resilience4j #2510's, whose plan named `micrometer-timer` for compile and observation. Each setup landed as complete, and the domain gate then refused, since it matches exact names. Jackson Core #1698's setup agent made the opposite call (J3, a separate `caller-runtime` task) and went through. The rule decides whether a case proceeds, yet nothing every setup agent reads states it. Fix it at each step:
  - **The request.** `setup.py expand` names every task the plan names (`route.setupTask`, `environments.*.task`) as a task of its own. `/run-setup` and the setup template state the rule.
  - **The setup's landing.** A setup can't land as complete while a task named by the plan's latest revision is neither ready nor mapped, and it says which.
  - **The mapping.** The gate accepts a mapping that setup recorded and named only when the mapped task's receipt meets the level and runtime the plan's role needs, for example `tests-run` with the runtime closure for an observation role. Check it against the receipt, not the setup agent's word. An unmapped or insufficient mismatch is refused, saying both names and what is missing.
  - **Reopening.** A reopened entry blocked this way needs only a short setup cycle that adds the task, records the mapping or revises the plan, not a new setup.
- **Setup and its readers locate artifacts independently** (VF-110). This is the same gap as VF-108, for a path rather than a task name. The shared worker (`project_worker.py`, `rebuilt`) looks for the rebuilt JAR at a fixed place under `jars/fix/`, but setups stage it where their build leaves it, `jars/fix/main/` for Commons Imaging #558. Commons Collections #742's review job and #558's first review job stopped at the first digest check, before any claim. Commons Imaging #551 got through with a case adapter that read the paths from the setup receipt. Have setup record where it put each artifact the plan needs, and have the worker, the adapters and the gates find artifacts through that record rather than a fixed layout. A setup whose record lacks an artifact the plan needs can't land as complete, as for a task. A first attempt is still graded as it ran.
- **The tooling lets a later phase revise the plan, rather than blocking it** (the user, 2026-12-04). A later phase can see further than the generate stage did, and following a plan for its own sake helps nobody. Today a better judgment either goes unrecorded or blocks the case: VF-108's two setups mapped a task in prose, and the gate held to the frozen name. Support a revision from any later phase: renaming, merging or adding tasks, changing an environment, deepening or replacing an observation. Don't ask the setup agent to look for revisions. Its job stays preparing what the plan asks, and a setup that goes looking for changes would do that job worse. When it does see a reason, such as a task it can serve better under another name, it may revise the plan, and the tooling accepts the revision. The point is flexibility in the product, which later briefs can build on as new opportunities appear.
  - The generate stage's plan stays as it was frozen. A revision is a successor beside it, saying what changed, why, and which phase made it. The gates and the published review follow the latest revision and name it.
  - A revision that changes a prediction, a control or the question is made before the evidence for it is gathered, as a registration is now. One made after results were seen is labelled as such. A first attempt is graded against the plan it was frozen with.
  - For VF-108 this gives a second way through. Setup's default stays preparing the task under the plan's name, but it may instead revise the plan to name the task it prepared. The level check applies either way.
- **A frozen routing never benefits from a better classifier.** JUnit #6307's original is blocked by a decision frozen on 2026-12-03 that today's classifier settles as documentation. Offer a reassessment under a new key: the frozen decision is kept, and the new one is recorded beside it, as the blocked entry's next step. Using it on JUnit's entry is the user's.

## 4. Smaller things the wave hit

- **Findings numbers collide at landing.** The run and the watcher both took the next VF number, and the watcher renumbered by hand. Allocate numbers once, or use ids that can't collide and number them at landing.
- **An expired login reads as an ordinary error.** At 00:17Z on 2026-12-04 it was taken for "an error after the closing message". The loop then waited 900 s for a watcher that was logged out too, and went on. An authentication error stops the loop as "a person must sign in" and reaches the user directly.
- **A failed `prove` leaves a half-submission** on the line (Spring #37234's first attempt, 2026-12-03). Leave nothing until the entry can be named, or clean up.
- **`brief_queue.py move` writes its log line but makes no commit.** Make it commit, as `add` and `set` do. **It also refuses any entry that has started**, even one with no phase running, and offers nothing in its place. Let it move a started project entry with no phase running behind the briefs, keeping its records, and have it say what it can't move and why.

## 5. Settings by kind of brief

The first and continue texts are chosen by the brief's kind (`KIND_PROMPT`: `pull-requests` or `product`), but the model settings are not. Every product brief on 2026-12-02 to 12-04 was queued with `client=claude model=claude-fable-5-2 effort=high session=…` typed by hand. Anything not typed fell back to the one set of queue defaults (`DEFAULTS`: Codex, Astra 6.2, max). The Proof Workflow's generate and setup models are constants in `single_run.py`.

Keep each kind's settings beside its texts, in a file a person can read and change with one command:
- client, model, effort and reasoning;
- session policy, handover and compaction point;
- the setup model and effort;
- the template.

Cover `pull-requests`, `product`, and the Proof Workflow's generate, setup and domain phases. `brief_queue.py defaults` shows them. Resolve in this order: the entry's own settings, then its kind's, then the queue's defaults. Each run's record names the kind and the settings it ran with. `session=previous` means the last session of the same kind and client, so a product brief never continues a pull-request campaign's session. Entries already queued keep the settings they have.

## 6. Several agents of one kind: the foundation, switched off

Build, but don't switch on, the ability to run more than one agent of a kind at a time. A future queue can then work several product briefs, or several pull-request briefs, in parallel.
- **A count of agents per kind**, kept with section 5's settings. It defaults to 1, which behaves exactly as today. A count above 1 lets the queue start that many briefs of the kind at once.
- **Each extra agent is forked from the kind's current session**, so it starts with what that session knows, and works in a jj workspace of its own. A client that can't fork a session says so, and the queue refuses a count above 1 for it rather than starting cold sessions.
- **Several sessions per kind and client, not one.** Record the current (primary) session and each fork: its parent, the point it was forked at, the entry it works and its state. `session=previous` keeps meaning the primary. Handover, compaction and the runs' records apply to each session. Which session a brief ran in, and what it was forked from, is in its run record.
- Landing stays one at a time, in the order the runs finish, with conflicts handled as they are today.
- **Which session worked on which brief.** Today the queue's `start` event names the session a brief began in. The rest is scattered: a run's legs, restarts after an error, a compaction at handover, the Proof Workflow's phases in new sessions. Keep one record that answers both directions:
  - for a session: every brief and phase it worked, with its runs, cycles and time spans, and what it was forked from;
  - for a brief: every session that worked it, in order.
  `brief_queue.py report` shows it. This is the base for later work across sessions (shared memory, handing context between agents), which isn't part of this brief.

## 7. Repairs and tests that don't redo work

jsoup #2615, one of the twelve first attempts, cost $54.79: $5.25 to generate, $4.40 to set up and $45.14 in its domain phase. That phase cost 3.2× the $14.06 median of the batch's four other completed domain phases, with a first turn of 105 minutes and 343 steps. Part of that was the evidence itself: 12 parser and form-ownership histories on both pinned JARs, three of them controls. The rest has direct evidence of avoidable work:
- **A case-local helper is taken for a shared module.** `lib/tools/test_costs.py run --changed` maps each Python file by the last part of its module name, so an import of a case's own `qualify.py` matches every file of that name. For the case's one-line adapter fix (`0d0e2cadc1f3`) it selected 92 of 93 test files that way, and its report change selected 89, 69 of them through the basename `result.json`. The same kind of clash broke the case's second review job at run time: its adapter imported the wrong `measure.py`. Tell case-local files (a case's folders under `verification/projects/`) from shared modules in selection, with a control showing that real shared consumers are still selected. Load case-local helpers by path, not by a name a shared module may also have.
- **A repair of the adapter reruns every measurement.** The case's second and third review jobs produced byte-identical observation and runtime records. Only the qualification adapter changed, yet all 24 JVM readbacks ran again. Let a review job resume qualification from an earlier attempt's observations when their digests verify and the plan, handoff, JDK, ordered classpaths, caller, inputs, runtime and class origins are unchanged. A change to any of them forces new measurements. Record the reuse in the attempt.
- **Nobody measures the time from a job's submission to its start.** The case's first review job started 40 minutes after its submission command. That span held the agent's tests, its commit, and a wait in which it reported no runner at work. Record each job's submission, admission and start in the ledger, and find out why the commit's announcement didn't start it sooner.
- **The ledger can't say where a costly turn went.** It measures whole turns, so tests, waits on jobs and repairs can't be told apart. Record each turn's time in tests, in waits on jobs and in the rest. `status` flags a case whose phase costs more than twice its batch's median.

The case's formal leads are research, not this brief's: enumerating the 13 remaining landed depths on the pinned JVM, and qualifying the ArrayList model at the JDK constructor where both strict checks stopped. Like any rerun of it, they belong in a new assessment after `java-pr-proof-transfer-20` has sealed its ledger.

## Acceptance

Each item gets the cheapest test that fails on today's code (unit before tool; stand-ins for the dispatcher, the runner, the client and the remote), tagged in `lib/tests/costs.json`. Then replay these, with stand-ins unless named:
- **Unattended wave:** a stand-in wave of four entries submits, generates, sets up, proves and publishes with no watcher call, under limits scoped to the wave. Run it again with both limits `unlimited`: nothing is refused for them, and the ledger still shows the costs and starts.
- **Blocks and refusals:** one entry blocks, moves to the dead-letter list, and the queue reaches the brief behind it. A later landing that removes its blocker returns it to dispatch, naming that commit. A held entry stays in the list. One land is refused and its slot frees at once.
- **The real list:** after this lands, JUnit #6307's original is in the dead-letter list, waiting for the user's choice between a reassessment and removal. Spring #37234, withdrawn on 2026-12-04, stays withdrawn: `reopen --dry-run` on it shows that it would return to the list, held for `java-pr-proof-transfer-20`, with its landed setup kept and nothing rerun. A stand-in shows a started entry with no phase running going to the list, and `move` taking one behind a brief. Show the list as the queue gives it.
- **Repairs and tests:** replay test selection, read-only, on jsoup #2615's recorded commits: the adapter fix selects the adapter's own tests and the shared modules' real consumers, not 92 files. On a stand-in case, an adapter-only repair qualifies from the earlier observations, and a changed classpath or input forces new ones. Check read-only that jsoup's second and third attempts would have qualified for reuse. Run nothing for the case itself. Show job submission-to-start times and the per-turn split for a stand-in wave.
- **Artifact locations:** a stand-in setup stages the landed JAR in a subfolder and records it. The worker finds it through the record, and a setup whose record lacks an artifact the plan needs doesn't land as complete.
- **Lock:** a queue command during a landing either finishes at once or says who holds the lock.
- **Shared working copy:** with another session's uncommitted change and a merge in progress in the working copy, `add`, `move`, `remove` and `commit --only` each commit exactly their own paths, and none of them is refused. The other session's change is still there, uncommitted, afterwards. A `commit --only` whose named file did not make it into the commit says so.
- **Landing timing.** With a controlled clock, run a successful stand-in landing with a slow projection and a second attempt that waits for the writer and stops during checks. Verify the per-attempt report accounts for elapsed time, identifies the slow projection and preserves the partial timing on refusal. In the results, compare available measured landings by stage and label historical observations where only the total or a lower bound is known.
- **Waiting phases:** with setups and domains waiting on stand-in jobs, generation and the other stages go on up to their running limits. With the cap on cases in flight reached, nothing new is admitted, even with running slots free. When more waits end than there are running slots, the extra phases wait their turn without exceeding either limit.
- **Plans and setups:** a generate run lands with exactly its declared outputs, and an undeclared file still goes to proposals. A plan and a setup with a recorded mapping pass the gate, and one without is refused with both names. A mapping whose receipt falls short of the role's level is refused. A setup that revises the plan to name its own task passes, with the frozen plan kept and the revision named in the review. A revision of a prediction made after its evidence is labelled. Replay the three recorded setups of 2026-12-04, read-only: Spring #37234's and jsoup #2595's are caught at their setup landing, and would pass with a mapping whose receipt meets the role, while Jackson Core #1698's separate task still passes. Run nothing for them.
- **Reassessment:** a stand-in entry with a frozen routing is reassessed under a new key, with the frozen one kept.
- **Logins:** an expired login stops the loop with the sign-in reason.
- **Settings by kind:** a product brief added with no settings runs with the product kind's model, effort, session and texts. A pull-request list runs with its own. An entry's own setting still wins. The run record names what was used.
- **Several agents (stand-ins only):** with a count of 2 for a stand-in kind, two briefs start at once. The second runs in a session forked from the first's current session, in its own workspace. Both sessions are tracked with their parentage, and both land in the order they finish. With the count at 1 (the default left in place), nothing changes. On the real queue, the record answers which sessions worked `in-the-loop-proof-campaign-fast-follow`, including its restart after the expired login, and which briefs session `2dca147d` worked since 2026-12-02.

Never run a real promotion, push or upload a real log in a test.

## No setup phase

Queue this without a setup phase. The work is in this repository's tooling, and its replays use stand-ins and the records already on this machine.
