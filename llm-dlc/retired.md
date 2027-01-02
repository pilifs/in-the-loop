# Retired workflows and commands

What this repository no longer has, what replaced each thing, and where to read it as it was.

Nothing here was removed from the history of work. Every file an entry names is in the repository's history, and
the traces, decision records and results of the runs that used it are untouched. The user decided the retirement
on 2026-11-27: the project converges on one run skill, `/orchestrate-run`, and every other proof workflow is
outdated. On 2026-12-22 they decided to remove families and rounds, whole-brief mode, the assembly line, the
merged-PR campaign and the generation phase as well, before several briefs can run at once in a new way.

## Where to find what was retired

- **The last commit with everything:** change `ulxlynunxlll`, tagged `before-orchestrate-run` once it is on
  `develop`. Each entry also names the change that removed it; that change's parent is the last commit with it.
- **To read a file as it was:** `jj file show -r 'ulxlynunxlll' PATH`, or with git
  `git show before-orchestrate-run:PATH`.
- **To see what a removal took out:** `jj show --stat CHANGE`, with the change an entry names.

For a route that still works, use [Factory deprecation](../factory/deprecation.md).
When it goes, reuse the decision ID here and name the removed files.

## How this page is kept

- **Status.** An entry is `planned` while its files are still in the repository, and `retired` once they are gone.
- **Names.** Each entry lists the names that should no longer turn up in live files: skills, commands, scripts.
- **The check.** `python3 llm-dlc/tools/retired.py check` lists every live file that names something `retired`
  in a paragraph that does not point at this page, every retired file that is still here, and every historical
  page or finding that names something retired without its line. `llm-dlc/tools/test_retired.py` runs it in the
  default test run, so a new page or docstring that sends a reader to a retired command fails there.
- **Three kinds of file:**
  - *Live* files are instructions and code an agent acts on: `CLAUDE.md`, the READMEs, the operating notes, the
    skills, the tools. They are rewritten, and where they described a retired workflow they point here.
  - *Historical* pages are briefs, results pages and findings that agents still open: the pages of
    `llm-dlc/loops/` that are neither live nor records, and each entry of `verification/findings.md`. Their text
    is left as it was written. One that names something retired gets one dated line that points here, at a
    page's top or as the first line of a finding's entry. `python3 llm-dlc/tools/retired.py banners --write`
    writes the lines that are missing, from this page's entries.
  - *Records* are never edited: `llm-dlc/traces/`, `llm-dlc/index.json`, the decision records, verification
    jobs and results, the queue's copies of the user's briefs and the briefs written for it (the pages
    `llm-dlc/loops/queue.jsonl` names), and the provenance an example carries. Studies that
    pinned the tools of the revision they ran on are records too, and still name retired files
    (`lib/benchmark/external-upgrades/`, `lib/benchmark/startup-facts/freeze.py`, `verification/blind-caller/`):
    they read those files from that revision, never from the working copy.
- **Adding an entry:** give it a `###` heading and the same six lines as the entries below. Under **Files**, list
  exact paths in backticks. A directory covers its contents. Patterns such as `*.py` would be read literally.

## Entries

### factory-base-legacy-tree

- **Status:** planned
- **What it was:** Shared Python helpers. The remaining files preserve old imports.
- **Replaced by:** [build/libs/](../build/libs/README.md). The [migration rule](../build/checks/deprecations/factory-base-legacy-tree.json)
  closes the old folder to additions. Review each caller and any permanent aliases under [R1](../restructure.md).
- **Names:** `factory.base`, `factory/base/`
- **Files:** `factory/base/`
- **Removed in:** Pending the compatibility review. No files have been retired by this entry.

### lib-tools-legacy-tree

- **Status:** planned
- **What it was:** Build checks and their command-line entry points. The original script paths remain supported.
- **Replaced by:** [build/checks/](../build/checks/). The [migration rule](../build/checks/deprecations/lib-tools-legacy-tree.json)
  closes the old folder to additions. Account for callers, saved jobs and permanent launcher paths under [R1](../restructure.md).
- **Names:** `lib.tools`, `lib/tools/`
- **Files:** `lib/tools/`
- **Removed in:** Pending the compatibility review. No files have been retired by this entry.

### single-agent-run

- **Status:** retired
- **What it was:** the skill a watcher ran one agent's run with: a domain run, a setup phase, a generation phase
  and the queue of briefs.
- **Replaced by:** `/orchestrate-run`, the same skill under a new name, with one page for each kind of run. Its
  commands are unchanged: `single_run.py` and `brief_queue.py`, and a run's folder is still `single-NAME`.
- **Names:** `single-agent-run`
- **Files:** `.claude/skills/single-agent-run/`, `.agents/skills/single-agent-run`
- **Removed in:** change `sylnnqzvumoo` (2026-11-27), which renamed it

### multi-agent-brief

- **Status:** retired
- **What it was:** a brief run as parallel streams. A foundation session on Fable 5.2 built what every stream
  would wait for, each stream ran a loop in a jj workspace of its own, and the watcher merged each stream the
  moment it finished. It had inboxes for telling a stream something, a rolling integration line, merge orders
  for lines that conflicted, and helper sessions in tmux panes. It was called `/run-brief` until 2026-11-20. The foundation
  session's prompt, which was the user's text, is `FOUNDATION_PROMPT` in `brief_run.py`.
- **Replaced by:** `/orchestrate-run`. Parallel work is several runs, each in a workspace of its own
  (`single_run.py start NAME --workspace WS`), each landed by `single_run.py land`. The foundation stage is an
  ordinary first run. Nothing replaces the inboxes, the integration line, the helpers or
  the transfer of a session to another machine. What the surviving tools shared with it is in `run_common.py`,
  `landing.py` and `queue_keeping.py`.
- **Names:** `multi-agent-brief`, `run-brief`, `brief_run.py`, `run-streams.sh`, `streams_status.py`,
  `inbox.py`, `integration.py`, `foundations-integration.sh`, `cleanup-integration.sh`,
  `example-targets-integration.sh`, `application-core-integration.sh`, `transfer-session.sh`
- **Files:** `.claude/skills/multi-agent-brief/`, `.agents/skills/multi-agent-brief`,
  `llm-dlc/tools/brief_run.py`, `llm-dlc/tools/run-streams.sh`, `llm-dlc/tools/streams_status.py`,
  `llm-dlc/tools/inbox.py`, `llm-dlc/tools/integration.py`, `llm-dlc/tools/foundations-integration.sh`,
  `llm-dlc/tools/cleanup-integration.sh`, `llm-dlc/tools/example-targets-integration.sh`,
  `llm-dlc/tools/application-core-integration.sh`, `llm-dlc/tools/transfer-session.sh`,
  `llm-dlc/tools/test_brief_run.py`, `llm-dlc/tools/test_inbox.py`, `llm-dlc/tools/test_integration.py`,
  `llm-dlc/tools/test_streams_status.py`
- **Removed in:** change `kkkqupwwxupp` (2026-11-27)

### proof-loop

- **Status:** retired
- **What it was:** the proof run behind `/prove-java-change` in a development checkout. A watcher started a
  session that evaluated the changes and designed their claims, a session that set the examples up, and a proof
  loop that took one example at a time ("Formally prove example NNN as elegantly and efficiently as possible"),
  moving to the next while a proof ran. The user confirmed the claims before a proof started.
- **Replaced by:** `/orchestrate-run`. A list of pull requests is written into a brief by a generation phase,
  which takes the place of the claim design; a setup phase does the mechanical setup; a domain run proves. The
  checks an example needs before a run (`preflight`) and the two product commands the tool had gained
  (`startup-facts`, `public-observation`) are in `examples/tools/`.
  `prove-plan.schema.json`, the plan's format, is kept: the scaffold and one study still write and read it. So
  are `changes.py` (where each example stands) and `doctor.py` (whether the machine is enough, and a loop's
  memory budget), which the surviving tools use.
- **Names:** `watch.py`, `prove-loop.sh`, `watch-summary-template.md`, `prove-plan-template.md`
- **Files:** `.claude/skills/prove-java-change`, `.agents/skills/prove-java-change`, `llm-dlc/tools/watch.py`,
  `llm-dlc/tools/prove-loop.sh`, `llm-dlc/watch-summary-template.md`, `llm-dlc/prove-plan-template.md`,
  `llm-dlc/tools/test_watch.py`, `llm-dlc/tools/test_prove_loop.py`
- **Removed in:** change `ykqmkpuomlqw` (2026-11-27)

### loops-by-hand

- **Status:** retired
- **What it was:** `feature-loop.sh` run by name or with a brief's file. The moonshots repeated one line every
  cycle (`features`, `tla`, `spring`, `relational`); the templated moonshots took one item of a list at a time
  (`prove-examples`, `prove-change`) with a judge outside the session saying when an item was finished; a brief
  ran by name (`engines`, `foundations`, `cleanup`, `application-core`, `example-targets`) or as `FILE.md`, with
  its own loop settings, a Progress section and a status line.
- **Replaced by:** `/orchestrate-run`. `feature-loop.sh` is kept as the loop under a run and has one kind left,
  `single-agent`, which `single_run.py` starts; it refuses the other names with a pointer to this page. The [loop statistics](#loop-statistics) count
  every earlier loop.
- **Names:** `feature-loop.sh features`, `feature-loop.sh tla`, `feature-loop.sh spring`,
  `feature-loop.sh relational`, `feature-loop.sh prove-examples`, `feature-loop.sh prove-change`
- **Files:** none: the script is kept
- **Removed in:** change `ykqmkpuomlqw` (2026-11-27)

### verification-loop

- **Status:** retired
- **What it was:** a loop that started a fresh Sonnet 5.5 session running `/run-verification` whenever jobs were
  queued or results waited to be collected.
- **Replaced by:** the watcher of a run keeps the queue itself: `single_run.py wait` collects and commits what is
  back and starts the runner (`verification/pipeline.py run`, no model). A session with no watcher runs
  `/run-verification`, which is kept.
- **Names:** `verification-loop.sh`
- **Files:** `llm-dlc/tools/verification-loop.sh`, `llm-dlc/tools/test_verification_loop.py`
- **Removed in:** change `ykqmkpuomlqw` (2026-11-27)

### plugin-and-runtime-mode

- **Status:** retired
- **What it was:** the published product. The plugin `in-the-loop` installed the skill `/prove-java-change`,
  whose bootstrap cloned the repository onto a user's machine and stood it on a release pinned by the digest of
  its tree. Such a copy ran in *runtime* mode: commits were plain, and nothing was traced, redacted or pushed.
  The last release was 0.10.0, cut on 2026-11-16.
- **Replaced by:** nothing yet. The repository has one mode, development. A product entry built on
  `/orchestrate-run` is future work. What is left of the mode: a commit contributed from such a copy carries an
  `In-The-Loop-Runtime` trailer, which `sync.py` still reads so that it never stamps one, and example numbers
  900 to 999, which were a user's own there, stay unused. The benchmark of external upgrades
  (`lib/benchmark/external-upgrades/`) measured this product at pinned revisions: its operator harness names
  the plugin's files and needs a new product entry before it can measure a later revision.
- **Names:** `prove-java-change`, `bootstrap.py`, `release.py`, `claude_setup.py`, `contribute.py`, `runtime.md`,
  `mode.py`
- **Files:** `plugins/`, `.claude-plugin/`, `llm-dlc/runtime.md`, `llm-dlc/tools/release.py`,
  `llm-dlc/tools/mode.py`, `llm-dlc/tools/claude_setup.py`, `llm-dlc/tools/contribute.py`,
  `llm-dlc/tools/test_release.py`, `llm-dlc/tools/test_mode.py`, `llm-dlc/tools/test_claude_setup.py`,
  `llm-dlc/tools/test_contribute.py`
- **Removed in:** change `vwytpwxyvmrr` (2026-11-27)

### The earlier promotion writer

- **Status:** retired
- **What it was:** the candidate-workspace writer that committed the publication record on top of the frozen revision and merged it back into develop.
- **Replaced by:** `sync.py release --rev REV`. Read an earlier summary with `release show REV`, and compare an archived inventory with `release inventory --of ID`.
- **Names:** `sync.py promote`, `promote.py`
- **Files:** `llm-dlc/tools/promote.py`
- **Removed in:** change `npoznkptymox` (2026-12-07). Its parent holds the earlier writer.

### families-and-rounds

- **Status:** retired
- **What it was:** an order of the queue that code enforced. Entries belonged to families, and only one family's
  entries started, went on and landed. A brief could hand proof cases to other sessions in rounds, and each round came
  back sealed. A case ran in a session of its own, in one proving session shared by the family, or in a fork of the
  brief's session (`proofMode=two-pr-fork`), and a view said what it could see. In one week it needed 20 corrections
  by hand, and it started two briefs out of the user's order.
- **Replaced by:** briefs take turns in a workspace (`build/orchestration/queue/queue_order.py`). A person or the watcher changes
  the order with `move`, `hold NAME` and `release NAME`. A brief's own domain session proves all its cases. The jobs of
  an early setup are held by its permit (`jobs/setup_permits.py`), where the family gate held them before. The records
  of finished rounds stay in `llm-dlc/loops/rounds/` and `llm-dlc/loops/forks/` as plain JSON.
- **Names:** `families.py`, `tools/rounds.py`, `rounds.py check`, `rounds.py forecast`, `rounds.py show`,
  `round_handoff.py`, `proving.py`, `fork_record.py`, `worker_view.py`, `family_gate.py`, `brief_queue.py families`, `brief_queue.py rounds`, `brief_queue.py delegate`, `await-round`,
  `two-pr-fork`
- **Files:** `llm-dlc/tools/families.py`, `llm-dlc/tools/rounds.py`, `llm-dlc/tools/round_handoff.py`,
  `llm-dlc/tools/proving.py`, `llm-dlc/tools/fork_record.py`, `llm-dlc/tools/worker_view.py`, `jobs/family_gate.py`,
  `llm-dlc/fork-record-template.md`, `llm-dlc/tools/test_round_handoff.py`, `llm-dlc/tools/test_forked_proving.py`,
  `llm-dlc/tools/test_fork_record.py`, `llm-dlc/tools/test_worker_view.py`, `jobs/test_family_gate.py`
- **Removed in:** change `zqpnmsmwkkkl` (2026-12-22)

### recording-of-rounds

- **Status:** retired
- **What it was:** readers that copied the records of finished rounds into the ITL journal. They linked a merged pull
  request to its selection, its admission, its registered plan and the runs behind its review.
- **Replaced by:** nothing, because no round has started since [families and rounds](#families-and-rounds) went. The
  records stay as plain JSON. `factory_events.py import-java` still records a case's plan, jobs and review, and
  `factory_events.py jobs` and `claims` show them.
- **Names:** `factory_events.py import-round`, `factory_events.py rounds`, `factory_events.py cases`, `import-round`,
  `import-java --workflow`, `import-java CASE --workflow`, `--history-rev`, `round_events.py`, `round_work.py`,
  `round_plans.py`, `round_records.py`, `workflow_events.py`
- **Files:** `llm-dlc/tools/round_events.py`, `llm-dlc/tools/round_work.py`, `llm-dlc/tools/round_plans.py`,
  `llm-dlc/tools/round_records.py`, `llm-dlc/tools/workflow_events.py`, `llm-dlc/tools/test_round_events.py`
- **Removed in:** change `tpqmzzkmyrpl` (2026-12-23), and `round_records.py` with the [factory review](#factory-review)

### factory-review

- **Status:** retired
- **What it was:** an offline tool that asked what a changed rule would have done to recorded work: job timeouts, runner
  capacity, session handovers, prompts, controls and published verdicts. It imported jobs, turns and reviews into signed
  histories, forked them and wrote reports and pages, with an optional Rust reader. One test job used it on
  15 December 2026. The [handover check](../verification/jobs/2026/12/15/20261215-231729-check-the-review-handover-at-exactly-443-b70266733dd3.json)
  passed at its source commit `a4c111657087`. No waiting job needs it.
- **Replaced by:** [replays](../lib/README.md#replays), which put recorded inputs through today's code before every
  commit. Nothing compares whole timeout or capacity rules any more. The Rust code that only this tool called is still in
  `engine/` for now.
- **Names:** `loop_review`, `loop.py`, `inbox_policy.py`, `review_benchmark.py`, `turn_oracle.py`, `factory_review.py`,
  `factory_page.py`, `citation_handoff.py`, `session_review.py`, `replay_limits.py`, `compare_policy.py`,
  `FEATURE_LOOP_TURN_RECEIPTS`, `ITL_ENGINE`
- **Files:** `llm-dlc/tools/loop.py`, `llm-dlc/tools/loop_review`, `llm-dlc/tools/inbox_policy.py`,
  `engine/review_benchmark.py`, `engine/turn_oracle.py`, `engine/python/factory_review.py`,
  `engine/python/factory_page.py`, `engine/python/citation_handoff.py`, `engine/python/session_review.py`,
  `engine/python/replay_limits.py`,
  `loops/java-formal-verification/compare_policy.py`,
  `llm-dlc/tools/test_loop_budget_sweep.py`, `llm-dlc/tools/test_loop_causal.py`,
  `llm-dlc/tools/test_loop_cli.py`, `llm-dlc/tools/test_loop_conditional.py`,
  `llm-dlc/tools/test_loop_contrast.py`, `llm-dlc/tools/test_loop_document.py`,
  `llm-dlc/tools/test_loop_engine.py`, `llm-dlc/tools/test_loop_evidence.py`,
  `llm-dlc/tools/test_loop_exchange.py`, `llm-dlc/tools/test_loop_gates.py`, `llm-dlc/tools/test_loop_inbox.py`,
  `llm-dlc/tools/test_loop_inventory.py`, `llm-dlc/tools/test_loop_lineage.py`,
  `llm-dlc/tools/test_loop_meter.py`, `llm-dlc/tools/test_loop_ownership.py`, `llm-dlc/tools/test_loop_phases.py`,
  `llm-dlc/tools/test_loop_recorder.py`, `llm-dlc/tools/test_loop_reservations.py`,
  `llm-dlc/tools/test_loop_review.py`, `llm-dlc/tools/test_loop_revisions.py`,
  `llm-dlc/tools/test_loop_selection.py`, `llm-dlc/tools/test_loop_series.py`,
  `llm-dlc/tools/test_loop_supply.py`,
  `llm-dlc/tools/test_runner_history.py`, `llm-dlc/tools/test_publisher_history.py`,
  `llm-dlc/tools/test_shadow_inbox.py`, `engine/python/test_factory_page.py`, `engine/python/test_citation_handoff.py`
- **Removed in:** change `plmltwnqrxro` (2026-12-23), and the two readers of its exports in change `ntztsszumxvt` (2026-12-23)

### stall-preview

- **Status:** retired
- **What it was:** a setting of the job runner, `[runner.stall_preview]`, that watched running steps with an earlier
  timeout and recorded when that timeout would have stopped them. It was off by default, and no committed result has it.
- **Replaced by:** nothing. Each step still records the measurements its own timeout used (`timeoutJournal`).
- **Names:** `stall_preview`, `stallPreview`
- **Files:** none of its own
- **Removed in:** change `uxzwwmzyylpw` (2026-12-23)

### loop-statistics

- **Status:** retired
- **What it was:** the code that added up every unattended loop by category, loop, run, cycle and item, with its time,
  tokens, cost and jobs. Every rendering computed the page and its data again, although no run had been added since
  18 November 2026: only the default workspace's run records are published, and the queue's runs work in workspaces of
  their own.
- **Replaced by:** nothing. [The last page](traces/loops.md) and its data stay as history. For a brief's runs, legs and
  cycles use `python3 llm-dlc/tools/brief_queue.py report`, and for where a session's time went
  `python3 llm-dlc/tools/tool_time.py`.
- **Names:** `loop_stats.py`
- **Files:** `llm-dlc/tools/loop_stats.py`, `llm-dlc/tools/test_loop_stats.py`
- **Removed in:** change `msnomrpzmrwz` (2026-12-23)

### copying-run-records

- **Status:** retired
- **What it was:** a command that copied a workspace's run records into the default workspace, so that `sync.py`
  published them. Nothing had called it since 27 November 2026.
- **Replaced by:** nothing. The records of single runs stay private, as the user decided on 24 December 2026. They are in
  the private archive, which each commit fills.
- **Names:** `run_records.py`
- **Files:** `factory/briefs/run_records.py`, `llm-dlc/tools/run_records.py`
- **Removed in:** change `kkkrnmyurrzq` (2026-12-24)

### rendering-schedules

- **Status:** retired
- **What it was:** two reports over the commit writer's ledger. One compared schedules for rendering the overview, which
  the operator used on 15 December 2026 to choose the 30-minute window. The other repeated measurements of the
  maintenance signals between two fixed commits.
- **Replaced by:** nothing. The chosen window and its reason are in the
  [specification](specification.md#change-records).
- **Names:** `writer_metrics_report.py`, `writer_signals_report.py`, `metrics-schedules.md`
- **Files:** `llm-dlc/tools/writer_metrics_report.py`, `llm-dlc/tools/test_writer_metrics_report.py`,
  `llm-dlc/tools/writer_signals_report.py`, `llm-dlc/metrics-schedules.md`
- **Removed in:** change `msnomrpzmrwz` (2026-12-23)

### questions-to-codex

- **Status:** retired
- **What it was:** `ask_codex.py`, with which a session could ask a Codex thread one question and keep the answer as a
  file, leave a note in an open session, or send another session a message through a folder. It was used four times.
- **Replaced by:** nothing. The threads that were asked stay out of the published traces (`sync.asked_threads`).
- **Names:** `ask_codex.py`
- **Files:** `llm-dlc/tools/ask_codex.py`, `llm-dlc/tools/test_ask_codex.py`
- **Removed in:** change `rslpwvttyxlt` (2026-12-23)

### copies-of-sessions

- **Status:** retired
- **What it was:** a run could start as a copy of another session (`single_run.py start --fork ID`), on Claude Code, Codex
  or agy, and the copy could be compacted before its first text. The streams of multi-agent briefs and the
  `two-pr-fork` proofs used it, both retired. The last run that began this way started on 8 December 2026, and the last
  copied session is from 12 December.
- **Replaced by:** a fresh session with a written brief, or `--session ID` to continue one. The queue continues the
  previous session by itself.
- **Names:** `--fork ID`, `FEATURE_LOOP_FORK`, `forkOwes`, `fork_source`
- **Files:** none of its own
- **Removed in:** change `ssrvqnzmukry` (2026-12-23)

### brief-commands

- **Status:** retired
- **What it was:** `brief_queue.py brief`, with which a durable brief could be inspected, compared, exported in full or as a
  shareable copy without private details, checked on another machine, amended by hand, bound to another session, and rebuilt
  from Git and the queue's history. All 22 recorded uses are from 13 December, the day it was built.
- **Replaced by:** `/brief` to read one, `brief_queue.py intake update` and `set` to change one, `jj diff` to compare
  revisions. Nothing makes a shareable copy any more. The ones that exist stay readable.
- **Names:** `brief_queue.py brief`, `brief import-preview`, `brief adopt-defaults`, `brief preview-migrate`
- **Files:** none of its own. `brief_records.py` keeps what launches, landings and reviewers write into a brief
- **Removed in:** change `txlqynvkvwnv` (2026-12-23)

### langfuse-export

- **Status:** retired
- **What it was:** the end-of-turn hook and `sync.py langfuse` sent each session's finished turns, redacted, to a Langfuse on
  the same machine, for browsing them there. `infra/langfuse/up.sh` started one. This machine has no record of any send.
- **Replaced by:** the published session summaries and metrics, and the viewer. The hook still asks the integration
  service to capture the session's log.
- **What stays:** the secrets in an `infra/langfuse/.env` that a checkout still has are redacted, ignored by Git and closed
  to agents, and so is the form of its keys.
- **Names:** `sync.py langfuse`, `langfuse-loop.sh`, `hook_unsent`, `infra/langfuse/up.sh`
- **Files:** `llm-dlc/tools/langfuse-loop.sh`, `llm-dlc/tools/sync_commands/langfuse.py`,
  `llm-dlc/infra/langfuse/docker-compose.yml`, `llm-dlc/infra/langfuse/up.sh`
- **Removed in:** change `mwmzzwmtquuq` (2026-12-23)

### old-ways-in

- **Status:** retired
- **What it was:** second ways to do what a run or the queue already does another way. `conductor.py wait`, `events` and
  `command` were the watcher's side before `single_run.py` had it, and a loop started by hand read the same lines from its
  terminal. `decisions.py depend` listed what was built on a decision. `agent_client.py compact` could ask agy for a
  compaction, which agy takes as ordinary text. An environment variable ended a turn at a compaction without a verdict,
  and `brief_queue.py inbox` read briefs from a folder outside the repository.
- **Replaced by:** `single_run.py wait`, `answer`, `cycles` and `stop`. `decisions.py record` takes the same fields. agy
  compacts by itself during a turn. Briefs come in through `planning/inbox/` or `brief_queue.py add FILE`.
- **What stays:** records written with the old commands are read as before, their two reasons for a stop included.
- **Names:** `conductor.py wait`, `conductor.py events`, `conductor.py command`, `decisions.py depend`,
  `brief_queue.py inbox`, `BRIEF_QUEUE_INBOX`, `FEATURE_LOOP_STOP_ON_COMPACT`, `FEATURE_LOOP_AGY_COMPACT`, `queue_merge.py`
- **Files:** `llm-dlc/tools/queue_merge.py`
- **Removed in:** change `rkwrwmqozsku` (2026-12-23)

### one-off-measurements

- **Status:** retired
- **What it was:** scripts that measured or compared one thing once. Three timed the maintenance service and the view of
  upcoming work, and one replayed a landing of 15 December. The viewer's import could be compared with the state of
  9 December, and a test ran the job runner of before 27 November beside today's.
- **Replaced by:** the results are in [their page](loops/maintenance-operations-results.md) and in the
  [viewer's first import](../build/publication/viewer/viewer_snapshot/reconciliation.md). The replayed landing is a test in `test_writer_gates.py`.
- **Names:** `benchmark_keeper.py`, `benchmark_maintenance.py`, `benchmark_upcoming.py`, `maintenance_replay.py`,
  `test_coexistence.py`
- **Files:** `llm-dlc/tools/benchmark_keeper.py`, `llm-dlc/tools/benchmark_maintenance.py`,
  `llm-dlc/tools/benchmark_upcoming.py`, `llm-dlc/tools/maintenance_replay.py`,
  `llm-dlc/tools/viewer_snapshot/legacy.py`, `jobs/test_coexistence.py`
- **Removed in:** change `ntztsszumxvt` (2026-12-23)

### whole-brief-mode

- **Status:** retired
- **What it was:** a mode for a brief over many pull requests (`proofMode=whole-brief`). One writer, one setup owner
  and one domain owner shared a roster, jobs were registered by position in it, and later briefs could be prepared
  ahead. The count `agents=N` of a kind, which let several briefs of one kind run at once, went with it.
- **Replaced by:** an ordinary brief that names its pull requests, with one setup phase and one domain session. A later
  brief's setup can run ahead of its turn as an early setup (`llm-dlc/early-setup.md`).
- **Names:** `brief_batch.py`, `batch_commands.py`, `batch_queue.py`, `batch_evidence.py`, `batch_rollout.py`,
  `brief_queue.py batch`, `whole-brief.md`, `proofMode=whole-brief`
- **Files:** `llm-dlc/whole-brief.md`, `llm-dlc/tools/brief_batch.py`, `llm-dlc/tools/batch_commands.py`,
  `llm-dlc/tools/batch_queue.py`, `llm-dlc/tools/batch_evidence.py`, `llm-dlc/tools/batch_rollout.py`,
  `llm-dlc/tools/test_brief_batch.py`, `llm-dlc/tools/test_queue_agents.py`
- **Removed in:** change `workkupumyoz` (2026-12-22)

### assembly-line

- **Status:** retired
- **What it was:** the way from a pull request's link to its published review without a brief. `prove` pinned the
  comparison and queued it. A dispatcher then wrote a brief, set it up and proved it in separate runs, several cases at
  once, under a spending cap, and asked blocked cases again after each landing.
- **Replaced by:** a brief that names the pull request. Its domain session uses `brief_queue.py project-register`,
  `project-setup`, `project-job` and `project-publish` ([guide](project-proof.md)). `brief_queue.py machine` shows and
  sets the limits that sessions and jobs share, which were part of the assembly settings. `jobs/assembly_records.py`
  still reads the labels of the line's old jobs. Such a job shows as invalid and is never started again.
- **Names:** `proof_line.py`, `queue_blockers.py`, `project_submission.py`, `brief_queue.py prove`,
  `brief_queue.py assembly`, `brief_queue.py reconcile`, `brief_queue.py reassess`, `brief_queue.py reopen`,
  `brief_queue.py blocked`, `brief_queue.py unblocked`
- **Files:** `llm-dlc/tools/proof_line.py`, `llm-dlc/tools/queue_blockers.py`, `llm-dlc/tools/project_submission.py`,
  `llm-dlc/tools/test_proof_line.py`, `llm-dlc/tools/test_wave_operations.py`, `llm-dlc/tools/test_phase_outputs.py`,
  `jobs/test_assembly_publication.py`
- **Removed in:** changes `zqpnmsmwkkkl` and `lkvtvkxtqzyk` (2026-12-22)

### merged-pr-campaign

- **Status:** retired
- **What it was:** a campaign that took merged pull requests from the collector, staged them as rounds and chose the
  effort of each case from a policy file.
- **Replaced by:** nothing automatic. `llm-dlc/tools/merge_discovery.py` still collects merges
  ([guide](merge-discovery.md)), and a person writes a brief for the ones worth verifying. Four scripts of the effort
  study in `verification/experiments/merged-pr-effort/` import the removed policy, so they run only at a commit that
  still has it.
- **Names:** `merge_intake.py`, `merge_project.py`, `merge_wave_view.py`, `merge_portfolio.py`, `effort_policy.py`,
  `effort-policy.json`
- **Files:** `llm-dlc/tools/merge_intake.py`, `llm-dlc/tools/merge_project.py`, `llm-dlc/tools/merge_wave_view.py`,
  `llm-dlc/tools/merge_portfolio.py`, `llm-dlc/tools/effort_policy.py`, `llm-dlc/effort-policy.json`,
  `llm-dlc/tools/test_merge_intake.py`, `llm-dlc/tools/test_merge_wave_view.py`, `llm-dlc/tools/test_effort_policy.py`,
  `verification/experiments/merged-pr-effort/test_merged_pr_effort.py`
- **Removed in:** change `zqpnmsmwkkkl` (2026-12-22)

### generation-phase

- **Status:** retired
- **What it was:** a first phase of a run, in which a model wrote the brief from a list of pull request links or from a
  planning handoff. The queue then admitted that brief by itself.
- **Replaced by:** a brief that is written before it is queued. `/intake-brief` reviews it with the user. `add` refuses
  a bare list of links.
- **Names:** `single_run.py generate`, `brief_queue.py rules`, `brief-generation-template.md`,
  `brief-generation-handoff.md`, `product-planning-template.md`, `product-planning-handoff.md`
- **Files:** `.claude/skills/orchestrate-run/generation.md`, `llm-dlc/loops/brief-generation-template.md`,
  `llm-dlc/loops/brief-generation-handoff.md`, `llm-dlc/loops/product-planning-template.md`,
  `llm-dlc/loops/product-planning-handoff.md`
- **Removed in:** change `zqpnmsmwkkkl` (2026-12-22)

### factory-installer

- **Status:** retired
- **What it was:** a shell installer for a launcher in `~/.local/bin` that found the current checkout.
- **Replaced by:** run [`python3 factory`](../factory/README.md) from the checkout root. Each workspace uses its own code.
- **Names:** `factory/install.sh`, `factory/test_install.py`, `~/.local/bin/factory`
- **Files:** `factory/install.sh`, `factory/test_install.py`
- **Removed in:** change `wpqmsvlrzptx` (2026-12-23)

### project-prompt

- **Status:** retired
- **What it was:** the two texts of a run that proved one pull request, with their own instructions about findings.
- **Replaced by:** the ordinary texts of a brief. The commands say what a plan and a result need, and
  [one page](finding-confirmation.md) says how to judge a result.
- **Names:** `domain-prompt-project.md`
- **Files:** `llm-dlc/loops/domain-prompt-project.md`
- **Removed in:** change `olstyspqyzlo` (2026-12-23)

### classify-command

- **Status:** retired
- **What it was:** the command `classify` of `review_candidates.py`. It recorded what a finding of a review is, as one
  of five kinds.
- **Replaced by:** the [judgment](finding-confirmation.md) of a case, checked by `python3 factory result judge CASE`.
  What was classified before is still read.
- **Names:** `review_candidates.classify`
- **Files:** none of its own
- **Removed in:** change `mtnlqptomozv` (2026-12-24)

### landing-without-a-writer

- **Status:** retired
- **What it was:** a run could merge directly in the default working copy when no commit writer was installed.
  A conflict could require taking that merge back beside other sessions' uncommitted work.
- **Replaced by:** `single_run.py land NAME` uses the [canonical writer](specification.md#local-commit-writer).
  It prepares merges in isolation and returns the admission receipt. Without that writer the command refuses.
  The [workspace and conflict instructions](operating-notes.md#a-landing-that-conflicts) still apply.
- **Names:** `landing._land`, `landing.integrate`
- **Files:** none of its own
- **Removed in:** change `wwpzplmrzsus` (2026-12-25)
