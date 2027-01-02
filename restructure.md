# Restructuring in-the-loop

**Plan and handoff log · baseline `bce65343cbee` · compared with the line on 1 January 2027 at `6c6fa14a3a66`**

Use the [current layout](README.md#what-is-here) to find working code. Use this page to decide where
new work belongs and how to migrate one existing responsibility. A destination below is a plan until its
row in the [status](#migration-status) says **Done**. This plan grants no permission to move folders,
start runs or change operational authority.

```sh
python3 factory guide restructure.md#migration-status --full
python3 factory guide restructure.md#folder-map
python3 factory guide restructure.md#plugin-contracts
```

## Migration status

**1 January 2027.** These now lie at their new places, and the old names still work: the engine in `core/engine/`, the shared helpers in
`build/libs/`, the checks in `build/checks/`, the command adapters in `build/commands/`, the code that defines and admits briefs in `planning/`, and Pelican's workflow, discovery and
run review in `projects/`. A tool that lists its files or folders can still miss a new place, so check those with every move.

**Running:** the runner without Java (A2), one reusable cycle decision (C2), and the preparations for H2.
**Next:** the moves of agent execution, landing, publication and observations (H2).
**On hold:** the checker, the examples and the Java workflow (A3). They have a [plan of their own](java-proof-restructure.md).
**Waiting for Filip:** any switch of a live client, including the recording of agent turns (P4.2).
**In parallel.** [Session history](session-restructure.md#work-log) has started alongside the restructure.
**Left for later:** smaller deferred items, among them H2.23, in the [cleanup after the restructure](cleanup-restructure.md).

**On its own:** the slow tests have a [plan of their own](slow-test-restructure.md). No row here waits for it.

[Inspect the catalog](.itl/plugins.toml) with `itl plugins list`, `check` and `explain`
or see [how to declare a plugin](core/engine/cli/README.md#see-which-plugins-a-repository-exposes).

| ID | State | Depends on | Deliverable and evidence needed to close | Owner and latest evidence |
| --- | --- | --- | --- | --- |
| P1 | Done | — | Validate one catalog with [two harnesses and two review readers](#first-adoption). Explain named and project selections without loading providers. | `a390e9e85ae3` · run `db90b3ac685a4f7393def115194e89c0` · [resolver](core/engine/python/itl_plugins.py) and [its tests](core/engine/python/test_plugins.py) · [clean consumer](core/engine/cli/tests/adoption.rs) `plugins_are_explained_from_the_root_without_loading_a_provider` · [catalog check](factory/test_harness_plugins.py) · both launchers unchanged |
| P2 | Done | P1 | Resolve the [two review adapters](#p2-call-the-two-review-adapters) through the same API an outside consumer uses. Match both old readers, prove override provenance and replay with no dispatch. | `63f873eccbaa` · run `1d2d1f538d3c4979b7161ba91b608a87` · [`attach` and `replay`](core/engine/python/itl_plugins.py) · [host](projects/plugin_review.py) and [comparison](loops/test_plugin_review.py) · custom `word-review/v1` in the [clean consumer](core/engine/cli/tests/adoption.rs) · both launchers kept |
| P2.1 | Done | P2 | Separate [inspection, exact replay and comparison](#replaying-a-selection). Change the implementation behind an unchanged ID. A mismatch must yield a gap before any provider loads. | `d9b9d765a50d` and `f80ca2f128c2` · on the line via `df84452a3846` and `2a43e5bd8941` · run `2c9ec78e4409401980f21de79d27af81` · [`inspect`, `replay` and `compare`](core/engine/python/itl_plugins.py) · [tests](core/engine/python/test_plugins.py) `SavedCalls` · [host](projects/plugin_review.py) and [its tests](loops/test_plugin_review.py) · [how to use it](core/engine/cli/README.md#repeat-a-call-later) |
| P2.2 | Done | P2 | [Test the public contract](#distribution-check) with a third `loop-review/v1` reader outside the checkout. Run the same cases against all three readers. | `5350b2f247fc` and `f80ca2f128c2` · on the line via `df84452a3846` and `2a43e5bd8941` · run `2c9ec78e4409401980f21de79d27af81` · [cases](projects/review_cases.py) and [three readers](loops/test_review_contract.py) · [queue input](projects/queue-history.toml) of the Java adapter · [how to add a reader](loops/README.md#add-a-review-adapter) |
| P3 | Done | P1 | Compare [all five harness plans](#p3-plan-a-turn-without-starting-it) with current decisions, including offline refusals and model mappings. | `733d0bda6d39` · run `889379454f514ad1aec01742111654e9` · [plan](build/orchestration/clients/harness_plan.py) · [comparison](factory/test_harness_plan.py) over every client, model and effort, no difference · [replays](replays/harness-plans/) · no caller switched |
| P3.1 | Done | P3 | [Freeze the planning decision](#p3-plan-a-turn-without-starting-it). Change a model mapping and recover the original effective request and its basis. Identify the one rule to keep after parity. | `e57b9802752f` · run `7cbee80e241e4a2da27556b166c12afe` · LAB and la-r, `lab-q263` · [kept decision](build/orchestration/clients/harness_decision.py) and [its tests](factory/test_harness_decision.py) · [the rule to keep](build/orchestration/clients/harness_rule.py) `decide` · [replays](replays/harness-decisions/) · [how to use it](build/orchestration/clients/README.md#keep-a-plan) · no caller switched |
| P3.2 | Done | P3.1, P4 | Let [today's launcher](build/orchestration/clients/agent_client.py) and the [offline workers](build/orchestration/clients/managed_worker.py) ask [the one rule](build/orchestration/clients/harness_rule.py), and remove their own copy. Done when every request gives the same turn, refusal and exit as before, and the saved cases still agree without the second copy. | `59bf83da8761` · run `9f3d83726e8e4c7b8b14b0b19e4c38a7` · INK and in-r, `ink-q322` · no difference from the launcher before in 47,375 answers, with the words of each refusal and the command line of each client · [saved answers of that launcher](replays/harness-plans/made-up-launcher.json) · [tables](build/orchestration/clients/harness_policy.py) |
| P4.0 | Done | P3 | [Protect the first turn](#p4-rehearse-execution-separately) of a session in today's launcher. Kill the host before the client names its conversation. No second client may start, and an uncertain attempt is held until it is reconciled. | `e048a5dcb167`, `f5f0049ad95e` and `f80ca2f128c2` · on the line via `51403890ba77` and `2a43e5bd8941` · run `2c9ec78e4409401980f21de79d27af81` (killed-host test filtered in that quick run; `esc-f8b1e6b78ea04a8384a470a42ee2d3e3` keeps live confirmation open) · [every turn is protected](build/orchestration/clients/README.md#after-a-killed-host-or-a-damaged-binding) · [tests](llm-dlc/tools/test_agent_client.py) and [killed hosts](factory/test_harness_execution.py) |
| P4.1 | Done | P3 | Define [agent turn events](#agent-turns-across-clients) for ITL consumers. Have one independent reader explain two clients' attempts, tool outcomes, usage and gaps from offline fixtures. | `ae840073685d` · run `572d43453fbc41e192db8ec69b07eb74` · LAB and la-r, `lab-q264` · [events and reader](core/engine/python/turns.md) · [clean consumer](core/engine/cli/tests/adoption.rs) `an_exported_reader_explains_the_turns_of_two_clients_and_a_cut_trace_without_a_project` · [decoder of two streams](build/orchestration/clients/turn_events.py) · [replays](replays/agent-turns/) · nothing live records them yet |
| P4.2 | Done | P4.1 | Record these events from today's launcher, [beside what it records now](llm-dlc/tools/client_events.py). Cover Claude and the offline workers, a compaction that Codex keeps in its own log, and a missed end. Printed output and recorded costs stay the same. | `98c1147d093e` and `f463d5244ce9` · SPY and sp-r, Q304 · P4.1 landed as `ae840073685d` · [off, and how to turn it on](build/orchestration/clients/README.md#record-the-turns-of-a-launch) · [recorder](build/orchestration/clients/turn_recording.py) and [tests](factory/test_turn_recording.py) · [Claude's saved stream](replays/agent-turns/made-up-claude.json) · switching it on for a live client is the user's decision |
| P4 | Done | P4.0, P2.1, P3.1, P4.1 | [Rehearse execution](#p4-rehearse-execution-separately) with stand-ins. Interrupt before send, after possible delivery and after settlement. Prove continuity, one result per settled attempt and no duplicate launch. Live dispatch stays unchanged. | `f844fc87ba4e` · run `c4bf8fe656be4ea0b7f63812d6d66d4d` · LAB and la-r, `lab-q271` · first pass `88ea9c1645d1` and `9421239b8f53` · [ledger and rules](build/orchestration/clients/turn_ledger.py) · [adapter](build/orchestration/clients/harness_execution.py) · [interruptions on four stand-ins](build/orchestration/clients/harness_rehearsal.py) · [tests](factory/test_turn_ledger.py) · [replays](replays/turn-recovery/) · [what a turn proves](build/orchestration/clients/README.md#what-an-interrupted-turn-proves) · live launchers untouched |
| P4.3 | Done | P4.0 | Close the last gap of [the mark of an open turn](build/orchestration/clients/README.md#when-nobody-knows-if-a-client-runs) in today's launcher. It starts the client and then notes its process. If it was killed between the two, the mark named no client, so the next turn or `reconcile` took the client for ended and could start a second one. Done when a launcher that is killed there holds its session, for a first and a later turn, and the rehearsal covers it. | `a388e88dc296` · INK and in-r, `ink-q321` · the mark says `starting` until the process is noted · only a restart of the machine or a person's `reconcile --no-client-runs` settles it · [each step](llm-dlc/tools/test_agent_client.py) `test_a_launcher_killed_while_it_starts_the_client_holds_a_first_turn` and `_a_later_turn` · [killed launchers](factory/test_harness_execution.py) `test_a_launcher_killed_while_it_starts_the_client_never_leads_to_a_second_client` · four more cases in the [rehearsal](build/orchestration/clients/harness_rehearsal.py) |
| P4.4 | Done | P4.3 | Mark [a compaction](build/orchestration/clients/README.md#after-a-killed-host-or-a-damaged-binding) of Codex like a turn. `compact` started the app server on the bound conversation and left no mark, so a turn could start beside it, and after a killed launcher nobody saw whether the server still worked. Done when a turn, another compaction and `reconcile` refuse while one may run, a killed launcher leaves a mark, and the rehearsal covers it with the stand-in. | `998dd9de24f2` · run `9f3d83726e8e4c7b8b14b0b19e4c38a7` · INK and in-r, `ink-q322` · a compaction that is stopped ends its server and its mark · [killed and stopped launchers](factory/test_harness_execution.py) `test_a_compaction_holds_the_conversation_if_its_launcher_is_killed_and_not_if_it_is_stopped` · three more cases in the [rehearsal](build/orchestration/clients/harness_rehearsal.py) |
| P4.5 | Done | P4.4 | Let only one of two commands win that start in the same moment on [a bound conversation](build/orchestration/clients/README.md#after-a-killed-host-or-a-damaged-binding). A later turn and a compaction checked the binding and marked it in two steps, so both could pass the check before either had marked it. Only a first turn was made in one step. Done when the second of two such commands starts nothing and says so. | INK and in-r, `ink-q323` · found by reading the code. Two launchers that wait for each other after the look both started a client before, and now one does · [two at once](factory/test_harness_execution.py) `test_of_two_commands_in_the_same_moment_one_starts_its_client` · [each command](llm-dlc/tools/test_agent_client.py) `test_a_command_that_was_overtaken_starts_nothing_and_changes_nothing` · six more cases in the [rehearsal](build/orchestration/clients/harness_rehearsal.py) · landed as `9a24edba1e4a` |
| T1 | Done | — | [Exact development pins, installer declarations and drift detection](factory/lint.md#how-the-development-baseline-works) for the [root manifest](toolchains.toml). | Factory tools · `471cab4ac02c` · [pin controls](replays/source-lint/made-up-pins.json) · run `72f1f022b9164f59a77c6da070849a20` · 30 matched |
| T2 | Done | T1 | [Install isolated versions](factory/lint.md#install-a-pinned-tool) of Ruff and Nextest. Preserve the original Ruff directory and Cargo fallback. | Factory tools · `fbd3e3d939bc` · [selection replay](replays/source-lint/made-up-install.json) · run `4f15dd23aa0144b6923270d5e634c385` · real Ruff wheel and synthetic Nextest archives |
| T3 | Done | T2 | [Plan and synchronize tool groups](factory/lint.md#synchronize-tool-groups) with pinned readiness inputs and explicit manual steps. | Factory tools · `9d85a0ffbd03` · run `2c9ec78e4409401980f21de79d27af81` (at `f80ca2f128c2`; `ab65b5ab6bc344a0862c47d30c9fb38e` did not cover `9d85a0ffbd03`'s final tree) · [decision replay](replays/source-lint/made-up-sync.json) · [Nextest verification](verification/jobs/2026/12/31/20261231-211122-check-factory-nextest-readiness-and-isol-4760ff65b315.json) held in [priorities.json](verification/priorities.json) without resolving readiness `9bcd05af26df` · gap: Nextest was never installed or checked from its real release, only with made-up archives |
| T4 | Done | T3 | [Preview upgrades and rollback](factory/lint.md#preview-an-upgrade-or-rollback) for managed pins without changing installations or requests. | Factory tools · `9b95286397cf` · [release comparison](replays/source-lint/made-up-upgrades.json) · run `fd15685535284ad3ab6e2687caff60ab` · both pin round trips are offline, independent of T3’s held release job |
| T5 | Done | T4, P1 | [Check plugin tools](factory/lint.md#check-a-plugins-tools) by ID, project binding or operation, with source digests and separate pin and machine evidence. | Factory tools · `83dcd524c8d6` · [compatibility replay](replays/source-lint/made-up-plugin-tools.json) · run `326822115d6e41e6b72e8114b60b3c5f` · 7 providers, optional Java queue reader unpinned |
| T6 | Done | — | Check tests in `factory/` and `build/` that start a process and wait a fixed time. [Measurements](llm-dlc/loops/eff-q353-results.md) explain the waits, and the [shared wait](build/checks/test_child_processes.py) still fails if a process ends early or never gets ready. Follow up `2fa94aac6254` by [explaining short timing histories for real checks](lib/README.md#run-a-fixture-or-its-real-check) and [isolating retry tests from the launching client](build/checks/test_fixture_selection.py). | EFF and ef-r · `eff-q353` · `09f467cf5168` · `e7214023a934` |
| T7 | Done | — | Cut the computing time of the guard check by about 40 percent in the landing preview, with the same answer. [Its reader](build/checks/guard_links.py) parses each test file once per check and finds a guard's test by name. A file that changes while it is read leaves no kept answer. The limits of time and memory stay, and a check that stops at one still answers `unknown`. | SPY and sp-r, `spy-q327` · measured on 2 January 2027 on a busy machine: 2.6 to 3.8 s of computing time instead of 4.7 to 6.5 s, if a changed file calls for the [test strategies](llm-dlc/regressions/README.md#choose-a-strategy) · the old and the new reader gave the same answers word for word on six lines of the last days and on nine planted faults. [Tests](build/checks/test_guard_answers.py) pin such answers, also for [a file that changes in the middle](build/checks/test_one_parse.py) |
| T10 | Done | — | Lock lasting run and campaign worktrees against pruning. Keep a scripted inspection pending until the host interrupts it. Describe campaign cleanup in the order it runs. Let the reader populate its own file pages in the Python memory rehearsal. | MAT and ma-r · `mat-q355` · [Locks](llm-dlc/tools/test_take_back.py) · [interruption](llm-dlc/tools/test_harness_roles.py) · [removal before forgetting](llm-dlc/regressions/strategies/campaign-retention.json) · [memory](factory/test_python_limit_measure.py) |
| T11 | Done | — | Take the variables that lead Git to another repository, such as `GIT_DIR`, out of every test run. [The runner](build/checks/test_costs.py) forgets them before it chooses or starts anything. Git's settings and the author stay. Test files that set up a writer also [drop them by themselves](build/checks/own_git.py). Other files started without the runner still inherit them. | SPY and sp-r, `spy-q327` |
| T12 | Done | T10 | Lock the workspace in which [the writer](build/landing/writer_workspace.py) has a merge settled by hand, and finish an opening that stopped before its marker with the next request. A lock that fails is named in the answer and doesn't hold up the merge. | SPY and sp-r, `spy-q327` |
| M1 | Done | — | [Prepare both layouts](#before-a-move) for `factory/` → `build/`. Extend [existing boundary checks](#build). Verify ignores, classification, admission, service handover and discovery in a disposable checkout. Closes with its six parts. | M1.1 to M1.6 are on the line · [checks](factory/test_layout.py) |
| M1.1 | Done | — | [Ignore rules](.gitignore) for both layouts and one [table of whole-folder moves](build/libs/layout.py). Every tracked file is as visible at its planned place, and private notes stay ignored there. | `de5a2f79c52f` · [comparison and controls](factory/test_layout.py) |
| M1.2 | Done | M1.1 | [Restart lists](build/libs/own_code.py) of the queue, the job runner and the [writer service](factory/services/writer_service.py) cover both places. The code before a move and the code after it list the same files, as a handover requires. | `de5a2f79c52f` · [checks](factory/test_layout.py) |
| M1.3 | Done | M1.1 | [Admission](factory/landing/writer_checks.py), the [resolver](build/libs/dependencies.py) and [borders](factory/borders.py) find the checker, its rules and the area map at either place, and refuse two of them. A folder can move together with its own rule. | `de5a2f79c52f` · [a real writer over a move](factory/test_deprecation_writer.py) |
| M1.4 | Done | M1.2, M1.3 | [Rehearse a whole-folder move](factory/services/rehearse_move.py) in a disposable copy. It checks tracking, old names, borders, handover lists, admission of the move and the next admission, and lists what to edit by hand. | `de5a2f79c52f` · [how to rehearse](#before-a-move) |
| M1.5 | Done | M1.3 | [Check ownership](#build) of Python modules in nested packages and of Rust crate dependencies and features, in both layouts. A new module that no area covers is reported. | `fa2586e74028` · [checks](factory/README.md#python-and-rust-boundaries) |
| M1.6 | Done | M1.3 | [Restrict consequential operations](#build) to their designated production callers. Test a second direct caller inside an allowed area and a missing owner, and report dynamic calls. | MAT · Q262 · `d71458cdc176` · [caller replay](replays/build-boundaries/made-up-callers.json) and [limits](factory/README.md#python-and-rust-boundaries) |
| M3 | Done | M1.6 | Extend [the caller check](build/libs/operation_callers.py) to the [plain commit hook](factory/older/sync_commands/hook_commit.py) and [writer submission](factory/older/sync_commands/writer.py). Require the hook caller of `after_plain_commit` and the existing production callers of `submit`. Reject an extra peer and a missing caller in both layouts. | SPY and sp-r · Q289 · `139b34d9bed8` · [replay](replays/build-boundaries/made-up-submission.json) · campaign admission becomes an owner when it goes live |
| N1 | Done | M1.4 | Free the import name `build` before the first move into `build/`. The [command](examples/tools/build.py) keeps its path, and its code is in [example_build.py](examples/tools/example_build.py). Imported as `build`, the command file becomes the package at the root and runs its `__init__.py`. Older code still reads and patches the names it knew. | `b399862724ca` · [both uses of the name in one process](examples/tools/test_build.py) |
| M2 | Done | M1 | [Find an interface](#finding-an-interface) from a path or command. Demonstrate a plain Python feature, a script target and a selectable adapter. Only the adapter needs catalog exposure. | MAT and ma-r · Q266 · `b3154b4965a6`, with `f8af78c463` and `9ae40b4b82` · [guide lookup](factory/README.md#find-a-supported-call) |
| C1 | Done | M1 | Move the [Rust workspace](#core) intact. Check the installed CLI, Python exports, release fixture and a minimal downstream crate without host or project dependencies. | C1.1 to C1.5 are on the line · the engine lies in [core/engine](core/engine/guide.md) · 473 Rust tests passed at the new place before the landing, by the watcher's report. Not run: the slower suite, Clippy and the release test |
| C1.1 | Done | M1 | [Rehearse the move](factory/README.md#rehearse-the-engine-move) on a pinned tree and on a proposed moving commit. Show which readers would lose coverage. | MAT · Q268 · `a8788af60a2a` · [controls](factory/test_rehearse_engine.py) |
| C1.2 | Done | C1.1 | Teach test inventory, tier selection, replay, evidence, lint and guide readers both layouts. Keep the paths in earlier records. | C1.2.1 to C1.2.3 are on the line |
| C1.2.1 | Done | C1.1 | Discover the Rust workspace in the selected tree. Compare the nine packages, inventory, tier selectors and recorded targets across a disposable move. Check a saved pre-move run and an edit only under the new root. Reject two manifests. | MAT and ma-r · Q297 · `10b682f74888` · [tests](build/checks/test_engine_paths.py) |
| C1.2.2 | Done | C1.2.1 | Prepare [source lint](lib/tools/source_lint.py), Ruff, toolchain dependencies, guide and retirement scans. Select one Rust workspace when either side of a rename changes. Compare pinned diagnostics, stale entries, broken links and the two-manifest refusal. | MAT and ma-r · Q309 · `d4b458056e19` · [path rules](factory/lint.md) |
| C1.2.3 | Done | C1.2.1 | Prepare [replay code selection](lib/tools/replay.py) from both revisions, the Python test recorder, [record lookup](llm-dlc/regressions/README.md) with its guards and strategies, and callers that count parents in the tests, inbox lab, ledger tools and timeout oracle. Verify old and new recorded inputs, Python selectors and one recording per call in scratch. | SPY and sp-r · Q310 · `b3e8448cbf21` · [replay](replays/engine-tests/made-up-places.json) |
| C1.3 | Done | C1.1 | Teach host imports, bundle assembly and service source lists [both paths](#engine-move-checks). Verify restart decisions, old journal and revision reads, and the listener and follower on made-up inputs before and after the move. | LAB and la-r · Q298 · `be0a5a231bd8` · [tests](factory/test_engine_host.py) |
| C1.4 | Done | C1.3 | Operator handover of the Pairs reader. Confirm the installed copy can load either tree and restore the old copy while the old layout still works. | Filip, 1 January 2027 · the installed launcher equals `f463d5244ce9`, and the old copy is kept · [how to replace it](build/observability/pairs.md#replace-the-installed-launcher) |
| C1.5 | Done | C1.2, C1.3, C1.4 | Move only `engine/` to `core/engine/` in one commit. Leave the [tried forward](factory/services/rehearse_engine_host.py) at each old Python name, keep the other old entry points and resolve [path edits](#engine-move-checks) with the release owner. Repeat the candidate rehearsal, downstream compile, CLI comparison, link checks and service checks. | MAT and ma-r · Q300 · `c2bb08d70954` · [what was checked](#engine-move-checks) · 473 Rust tests passed at the new place before the landing, by the watcher's report. Not run: the slower suite, Clippy and the release test |
| C2 | Done | C1, P2.1, P2.2 | Extract one reusable cycle decision. Match the [cycle replays](replays/cycles/) and the host with identical observations. Pass the [distribution check](#distribution-check). | L-C-2 and lc-r-2, `lc-2-q272` · [cycle_decision.py](core/orchestration/cycle_decision.py), [contract](core/orchestration/cycle-decision.toml), [contract cases](core/orchestration/cycle_cases.py), [bundle export](core/orchestration/bundle.py), [guide](core/orchestration/README.md) and [tests](core/orchestration/test_cycle_decision.py) · [host wrapper](build/orchestration/runs/cycle_decision.py), [minimal copy](factory/copies.py), [loop](llm-dlc/tools/feature-loop.sh) and [replays](replays/cycles/) · [minimal distribution check](core/engine/cli/tests/adoption.rs) `minimal_distribution_exercises_list_explain_selection_replay_and_missing_provider` (no host install or release test; `publish = false` packaging policy stays separate) |
| B1 | Done | M1 | Separate authoring and [intake](#planning). Resume an interrupted admission across the move with the same approved bytes, artifact paths and digest. Prove one receipt per approved revision under amendment and duplicate delivery. | All parts are on the line, and the real drafts have moved (B1.3.4) |
| B1.1 | Done | M1 | Separate [authoring](factory/briefs/brief_authoring.py) from queue delivery. Read both accepted paths and rehearse a destination change while admission is pending. | MAT · Q269 · `a5eaebdd766c` · [replay](replays/brief-paths/made-up-move.json) |
| B1.2 | Done | B1.1 | Check remaining consumers in [both layouts](#planning). Compare job source selection, watcher checks, viewer disclosure and service refresh with a missing pin, duplicate name and a historical revision. | SPY and sp-r · Q305 · `e03b710a78c6` · [what each reader does](#planning) |
| B1.3 | Done | B1.2 | Rehearse the planning code and data moves separately. Verify private file ignores, manual and automatic routing, stale previews, writer restart and rollback with a single watched inbox. | SPY and sp-r · code and data have switched |
| B1.3.1 | Done | B1.2 | [Rehearse the three moves](factory/README.md#rehearse-the-planning-moves), each by itself: the code of `planning/briefs/`, the code of `planning/intake/`, and the data with the way back. Move nothing. | SPY and sp-r · Q311 · `c82adc6e308e` · [what it found](#planning) |
| B1.3.2 | Done | B1.3.1, H1.4 | Move only the definition code to `planning/briefs/`, four files of the [table](factory/base/layout.py). Leave the old names. Repeat its rehearsal on the line first. | SPY and sp-r · `spy-q313` · [the four files](planning/briefs/), and the old names still lead there · [rehearsal](factory/README.md#rehearse-the-planning-moves) |
| B1.3.3 | Done | B1.3.2 | Move only the intake code to `planning/intake/`, three files of the table. Leave the old names. | SPY and sp-r · `spy-q313` · [the three files](planning/intake/), and the old names still lead there · [rehearsal](factory/README.md#rehearse-the-planning-moves) |
| B1.3.4 | Done | B1.3.1 | Cut over the data: one commit for the watched inbox and the folder of new definitions, the drafts carried over in the same stop. Existing definitions and attachments stay. | SPY and sp-r · `spy-q313` · `1210778b03f4`, agreed by Filip on 1 January 2027 · [what it changed](#planning) · the watcher carried the real drafts over, 52 files with an identical digest |
| A1 | Done | M1, P2.1, P2.2 | Move Pelican and shared review support [one folder at a time](#projects). Keep project IDs and reproduce a saved comparison at each step. | LAB and la-r, MAT and ma-r · A1.1 to A1.5 are on the line · records stay in place |
| A1.1 | Done | M1, P2.1, P2.2 | Move only the [Pelican reader](projects/pelican-swarm-benchmark/runs/pelican_runs.py) and declaration. Reproduce a saved cover comparison through both launchers and the public replay API. Reject changed code before import. | MAT and ma-r · Q270 · `7fd9e59f154d` and `24297ef8d1e8` · [offline case](replays/pelican-review/) |
| A1.2 | Done | A1.1 | Move shared review modules and contracts from the root of `loops/` to `projects/`. Keep one identity for shared types, imports and old commands. Rehearse both projects and the independent reader. Reproduce calls saved before each move. | MAT and ma-r · Q303 · `bc3383121a79` · [rehearsal](#projects) · Java still owns its launcher and queue input |
| A1.3 | Done | A1.2 | Prepare Pelican callers for both layouts. Classify active source, study inputs and retained evidence. Check guide links, example and test discovery, lint, scripts and pinned jobs against an offline trial move. | LAB and la-r · `lab-q277` · `4fb2965be4` · [files and callers](#a13-what-moves-and-who-keeps-the-old-route) |
| A1.4 | Done | A1.3 | Rehearse and move the active Pelican workflow only. Keep the old commands. Compare scripted decisions and review identities without a provider, and verify the previous layout still reads its inputs. | LAB and la-r · `lab-q277` · `1dd06b329f` · [moved files](projects/pelican-swarm-benchmark/README.md) |
| A1.5 | Done | A1.4 | Rehearse and move [discovery](projects/discovery/README.md) separately. Keep old routes and match both project examples on offline fixtures. Check the saved comparisons again before releasing A2. | LAB and la-r · `lab-q277` · `72fb373594` · [moved files](projects/discovery/README.md), the pinned packets stay |
| A2.1 | Done | — | [Give job types a small set of runner functions](#a21-what-a-job-type-gets-from-the-runner) in place of the whole pipeline module, in today's layout. A generic job must reach `commit-paths` with the verification adapter absent. | LAB and la-r · Q265 · `b3c07315b742` · [a generic job without the adapter](jobs/test_formats.py) `WithoutTheVerificationAdapter` |
| A2 | Done | A1, A2.1, N1 | [Separate the runner](#projects) from Java. `jobs/` doesn't move whole, so name the files of each side in the [table](build/libs/layout.py) first. Run a generic job through collection, commit-path selection and reporting with the Java project, adapter and JDK absent. Check both job formats and historical lookup by ID. | LAB and la-r · `lab-q277` · A2.1 to A2.4 are on the line · [what stays in `jobs/`](#a24-the-runner-moves-and-hands-over) |
| A2.2 | Done | A2.1 | [Let the runner work without the Java project](#a22-the-runner-without-the-java-project), in today's layout. Name its modules in the table, and find its adapter at either place. | LAB and la-r, `lab-q277` · `cdb20e645379` · [the real commands without any Java file or JDK](jobs/test_runner_alone.py), with a generic job, a proof that waits and a receipt of the first format |
| A2.3 | Done | A2.2 | [Move the Java side of `jobs/`](#a23-the-java-side-moves-and-its-keys-stay) to `projects/java-proof-workflow/workloads/`. Keep the old commands and the keys of prepared tasks. | LAB and la-r, `lab-q277` · `951e578abadc` · [rehearsal](factory/services/rehearse_workloads.py) on the commit of the move · two modules and the profiles stay for A3 |
| A2.4 | Done | A2.3, H1.5 | [Prepare the runner for `build/jobs/`](#a24-the-runner-moves-and-hands-over), then move it in a commit of its own. Keep the old commands, and let a running runner hand over. | LAB and la-r · `lab-q277` · `9a118f48f599`, `52d482417235`, `f3176cf40db8` and `0c85faab91ea` · [rehearsal](factory/services/rehearse_runner.py) with a stand-in runner · installed services stay with the operator |
| A3 | Blocked | — | The checker, the examples and the Java workflow have a [plan of their own](java-proof-restructure.md). | On hold since 1 January 2027 · starts only when Filip says so |
| A3.1 | Done | M1.1 | [Resolve the checker at the job revision](#paths-with-continuing-obligations). The builder, its cache lookup and the evidence validator ask [one rule](llm-dlc/tools/checker_source.py), at the job's own commit. | `b399862724ca` · [every state a move can leave](llm-dlc/tools/test_checker_source.py) |
| H1 | Done | M1, N1 | Relocate checks, libraries and command adapters by capability. Compare `python3 factory` and `python3 build` help, selected tests, results and exit codes before switching defaults. | [Order and import decisions](#one-name-for-each-build-module) · H1.1 to H1.9 complete · Factory stays the default · H1.3.6 is separate |
| H1.1 | Done | M1 | [Adopt two existing Python checks](#build) as named script targets. Compare their plans and results with the current commands. Keep the five required preflight checks unchanged. | LAB and la-r · Q267 · `4dfe072e8bf1` · [`guides` and `retired`](factory/scripts.md#two-checks-of-the-files-here) |
| H1.2 | Done | M1, N1 | Choose the checkout root, command loader and check imports. Rehearse both import orders in [disposable copies](#one-name-for-each-build-module). Move nothing. | MAT · Q273 · `cfe6e0366a1e` · [decision](#one-name-for-each-build-module) |
| H1.3 | Done | H1.2 | [Prepare readers](#readers-before-the-first-build-move) for both layouts. Rehearse the actual forwards, isolated copies, service handover and admission. Move nothing. | H1.3.1 to H1.3.5 are on the line · H1.3.6 may follow, and no move depends on it |
| H1.3.1 | Done | H1.2 | Prepare checkout imports, small test copies, root ownership and writer, queue and runner lists. [Rehearse the base move](factory/README.md#rehearse-the-base-move) with rules in place, a permitted import and a forbidden one. | MAT and ma-r · Q299 · `16adf3b73d09` · [startup checks](factory/test_build_bootstrap.py) |
| H1.3.2 | Done | H1.3.1 | Teach the [Pairs source reader](build/orchestration/pairs/pairs_unit.py) and [restart checks](build/observability/revision.py) both layouts. Exercise the dispatcher and offline copies on stand-ins with only their existing approved sources. Check incomplete packages, restart and rollback. | LAB and la-r · Q306 · `12c2ea26a87c` · [tests](factory/test_service_places.py) |
| H1.3.3 | Done | H1.3.1 | Teach reference detection both loader names and both adapter trees. Exercise selective and stale admission, the later rules move and a public repair and forbidden caller with each isolated checker. Keep unknown subtrees unowned. | MAT and ma-r · Q307 · `b8e6cb1581eb` · [isolated checks](factory/test_build_admission.py) |
| H1.3.4 | Done | H1.3.2, H1.3.3 | Prepare the [tool readers](#readers-before-the-first-build-move) and repeat the [import trials](#one-name-for-each-build-module) with real launchers in scratch. Verify checkpoint and job recognition, lint, guides, retirements, test guards, historical selectors and replays. | LAB and la-r · Q308 · `6223c73e17fe` · [rehearsal](factory/README.md#rehearse-the-checks-move) |
| H1.3.5 | Done | H1.3.4 | Read a run from before a move of its test. From a checkout after the move the [guard check](lib/tools/guard_evidence.py) and the [named tests](lib/tools/named_tests.py) accept the earlier place only with the same bytes, tier and packages, and keep every present refusal. | LAB and la-r · `lab-q312` · `3d609942ae93` · [tests](build/checks/test_named_tests.py) · a test that the moving commit edits stays refused, so read that one from a checkout of its own revision |
| H1.3.6 | Done | H1.3.5 | Compare two runs across a move. The [reader](build/checks/failed_again.py) for `python3 factory test failures` and `test added` joins a test at its [two places](build/checks/run_evidence.py) by class and method. It keeps the first spelling and each run's attempts. | MAT and ma-r · `mat-q330` · [tests](build/checks/test_failed_again.py) cover the move from `lib/tools` to `build/checks`, a retry and namesakes in other files |
| H1.4 | Done | H1.3 | Confirm installed readers can start from either layout. Exercise the same source selection on stand-ins and retain a way back. | Filip, 1 January 2027 · the installed launcher reads both places and equalled the line at 16:51 UTC, checked by main:18 |
| H1.5 | Done | H1.4 | Move only [factory/base](factory/base/) to `build/libs/`. Add the path initializer. Preserve public aliases, restrict internal imports and keep rules at their current paths. Verify isolated admission of this move and the next change. | MAT and ma-r · `mat-q274` · `7c95839eb85f` · [rehearsal](factory/README.md#rehearse-the-base-move) |
| H1.6 | Done | H1.5, H1.1, H1.3.5 | Move only [lib/tools](lib/tools/) to `build/checks/`. Keep script entry points and [one module per check](#one-name-for-each-build-module). | MAT and ma-r · `mat-q274` · `246300e1ac21` · [rehearsal](factory/README.md#rehearse-the-checks-move) |
| H1.7 | Done | H1.6 | Prepare command support in `build/commands/`. Give the [runner](build/commands/run.py), [loader](build/commands/areas.py), [words](build/commands/words.py) and [call recorder](build/commands/calls.py) one implementation each and retain their old imports. Keep the adapters in place. | MAT and ma-r · Q301 · `ae732c6bc16b` · one table, one call record and unchanged help through Factory |
| H1.8 | Done | H1.7 | Move only [factory/commands](factory/commands/) into the prepared `build/commands/`. Compare [both entry points](#one-name-for-each-build-module) before a default changes. | MAT and ma-r · Q276 · [rehearsal](factory/README.md#rehearse-the-command-move) · retained `python3 factory` and the standalone dispatcher |
| H1.9 | Done | H1.8 | Move only `factory/deprecations` to `build/checks/deprecations/`. Compare policy digests, findings and coverage on both sides of the move. | MAT and ma-r · Q302 · [one rules folder](build/checks/deprecations/) · [next admission](factory/README.md#rehearse-the-rule-move) |
| H2 | Done | H1, B1, C2, A2, P4 | Finish moving agent execution, integration, publication and observations. Exercise restart, replay and recovery with one writer. | INK and in-r, `ink-q326`, took the queue, runs, clients, pairs and campaigns with H2.1 to H2.10 · SPY and sp-r, `spy-q327` took landing and the session files with H2.11 to H2.15 · LAB and la-r, `lab-q345` took the observations with H2.19, H2.20 and H2.22 · MAT and ma-r, `mat-q330` took the moves out of `llm-dlc/tools` · Restart: a stand-in service and then the real one took over the moved code. Replay: the saved cases and the code from before each move give the same answers. Recovery: a [writer restored into an empty repository](llm-dlc/tools/test_writer_recovery.py) lands the next commit from a fresh process. H2.23 and H2.25 aren't part of it |
| H2.1 | Done | B1.3.3 | [Prepare the readers](#moving-agent-execution) for both places and move nothing. Name the `rules` folders of pairs and campaigns in the [table](build/libs/layout.py). Teach the restart lists, small copies, recording check, kept plans, viewer and area map. Let the [rehearsal](factory/services/rehearse_move.py) ask about each of them. | INK and in-r · `ink-q326` · `fc21d329c8f7`, repairs `78dd23c1f757` and `25fc5a53a4f9` · [questions](factory/services/rehearse_readers.py) and [guide](factory/README.md#rehearse-one-place-of-a-split-folder) · 13 trial moves in a row pass · `feature-loop.sh` is left to C2 |
| H2.2 | Done | H2.1 | Name the full package in the imports between the modules of pairs and campaigns. The commit that moves a folder adjusts the modules that count folders. Files that are started by path keep their own start. Behavior stays the same. | INK and in-r · `f0fa9e483460` · 475 relative imports |
| H2.3 | Done | H2.1, H1.9, C2, A2 | `factory/clients` is now [build/orchestration/clients](build/orchestration/clients/), with its provider declarations and their paths in the [catalog](.itl/plugins.toml). The old names forward. | INK and in-r · `ink-q326` · `ea719c4191d5` · [limits](#moving-agent-execution) |
| H2.4 | Done | H2.3 | The queue's files of `factory/briefs` are now [build/orchestration/queue](build/orchestration/queue/), with the queue's schema and the viewer's kept cases. The old names forward. | INK and in-r · `ink-q326` · `75cfb59ad212` · [limits](#moving-agent-execution) |
| H2.5 | Done | H2.4 | The files of a run are now [build/orchestration/runs](build/orchestration/runs/). The old names in `factory/briefs` forward. `regression_record.py` was left there, and went to `build/libs` with H2.24. | INK and in-r · `ink-q326` · `8d7c2de4a4cd` · [limits](#moving-agent-execution) |
| H2.6 | Done | H2.2, H2.5 | The pairs' files of `factory/rules` are now [build/orchestration/pairs/rules](build/orchestration/pairs/rules/). The old names forward. | INK and in-r · `ink-q326` · `425ea1c46d31` · [limits](#moving-agent-execution) |
| H2.7 | Done | H2.6 | The campaigns' files of `factory/rules` are now [build/orchestration/campaigns/rules](build/orchestration/campaigns/rules/). The old names forward. | INK and in-r · `ink-q326` · `d9a1a68cd2e8` · [limits](#moving-agent-execution) |
| H2.8 | Done | H2.7 | The pairs' files of `factory/services` are now [build/orchestration/pairs](build/orchestration/pairs/). The old names forward. The installed dispatcher stays as it is, and the [check](build/orchestration/pairs/dispatch_installation.py) of where it lies names the new path for a later bundle. | INK and in-r · `ink-q326` · `c57c4892f757` · follower and listener each restarted once by themselves and came back · [limits](#moving-agent-execution) |
| H2.9 | Done | H2.8 | The campaigns' files of `factory/services` are now [build/orchestration/campaigns](build/orchestration/campaigns/). The old names forward. The lists `PARTS` and `OWN` of the [campaign rehearsal](build/orchestration/campaigns/campaign_rehearsal/evidence.py) ask Git about both places and didn't change. | INK and in-r · `ink-q326` · `a01e69735d9e` · [limits](#moving-agent-execution) |
| H2.10 | Done | H2.9 | The files beside these folders moved in three groups: the offline trial of a client to [clients/trials](build/orchestration/clients/trials/), the dispatcher's [bundle list](build/orchestration/pairs/dispatch_bundle.py) to the pairs, and the pilot, evidence and rehearsal of campaigns to [campaigns](build/orchestration/campaigns/). The old Python names forward. Data and pages leave none. The contracts of pairs are left to H2.25. | INK and in-r · `ink-q326` · `a9526669999d`, `67a6685d5a53`, `946d25092dca`, `009df4f41539` and `2ed6804fd0c6` · the bundle that the list builds stayed the same byte for byte · the pilot's pinned list is unchanged, and renewing it is Filip's · `rules/reviews.py` and `review_inputs.py` are left to the Java plan, the loop helpers to [D2](cleanup-restructure.md#status) · the pages stay, because `CLAUDE.md` and the skills link to them |
| H2.11 | Done | H2.1 | Prepare the readers for landing, publication and observations at both places and move nothing. Name the new subfolders in the [table](build/libs/layout.py) and the area map. Give every module that is started a forward that starts it. Teach the [follower's restart check](build/observability/revision.py), the [script comparison](build/observability/script_dark.py), the session release worker and the sandbox of the [workflow replay](verification/replay/replay_workflows.py). | SPY and sp-r · `spy-q327`, delivery 2 · [limits](#moving-landing-publication-and-observations) · a trial of H2.12 to H2.15, H2.19 and H2.20 in a row passes the extended rehearsal, each started module refuses a wrong argument under its old name, and 177 quick test files have the same outcome before and after · the watcher runs [`factory/test_started_units.py`](factory/test_started_units.py) by name before the landing |
| H2.12 | Done | H2.11 | Move only `factory/landing` to [build/landing](build/landing/). | SPY and sp-r · [limits](#moving-landing-publication-and-observations) · in a sandbox the code from before the move landed it, the writer service took it over, and the code from after it landed the next one. The identity of the review rules, the collector's check of its own code and the versions of the campaign's parts follow the files. The [list of callers](build/libs/operation_callers.py) stays as it is, and a second direct caller is refused under both names |
| H2.13 | Done | H2.12 | Move only the landing's five files of [factory/rules](factory/rules/) to [build/landing/rules](build/landing/rules/). `watcher_gates` exists in the rules and in the services, so they need a folder of their own. | SPY and sp-r · [limits](#moving-landing-publication-and-observations) · the queue and the job runner still list all five · a question to code from before 23 December 2026 gets the same answer as before the move, because [`replay.py`](build/checks/replay.py) gives that code the moved file |
| H2.14 | Done | H2.13 | Move only the writer service and the watcher's files of [factory/services](factory/services/) to [build/landing/service](build/landing/service/). | SPY and sp-r · [limits](#moving-landing-publication-and-observations) · a stand-in ran the real service command in a sandbox and took over each of the six moves in the same process. The way back was tried in both cases: a service started just before the move returned to the old code by itself, and one that came to the old code through a handover stopped at `restart-limit`. The way back is a [plain revert](#moving-landing-publication-and-observations), and Filip then restarts the service. The trial was repeated on this version |
| H2.15 | Done | H2.11 | Move only the session archive and release files of `factory/services` to `build/publication/sessions/`, with their two event declarations. | SPY and sp-r · [limits](#moving-landing-publication-and-observations) · `factory test sessions` and `factory test pin-session` give the same answers to made-up data before and after, and they are the only commands that load one of these modules · the old names also work in a small copy of the tree, so the session work can start from `session_sources` · no hook, allowed command or judging tool of the release names them · unchanged bytes, no change to what is released · a fault is repaired [forward](#moving-landing-publication-and-observations) · [session work](session-restructure.md#work-log) runs in parallel |
| H2.16 | Done | H2.11 | Move the 11 shared helpers of `llm-dlc/tools` to [build/libs](build/libs/). Both import orders load one module. The old commands keep their arguments and exit codes. | MAT and ma-r · `mat-q346` · [rehearsal](factory/services/rehearse_move.py) with `llm-dlc/tools:build/libs` · the follower watches the two moved sources, small copies carry the helpers and the [digest check](llm-dlc/tools/test_performance.py) edits the implementation. Keep `run_common` and `queue_lock` for [D2](cleanup-restructure.md#status). |
| H2.17 | Done | H2.16 | Move the exporter and snapshot tools to [build/publication/viewer](build/publication/viewer/). The original CLI paths still start both packages. | MAT and ma-r · `mat-q346` · [limits](#moving-landing-publication-and-observations) · The [old schema path](llm-dlc/viewer-export.md#ownership-boundaries) still works for a running exporter. Only the operator restarts it. The synthetic batch stays identical. The layout and launcher edits change the resume key. Editing the moved reader invalidates it again, and full reconciliation still reads stored changes. |
| H2.18 | Done | H2.16 | Move the 17 archive, transfer and trace modules to [build/publication/archive](build/publication/archive/). Keep the two offline transcript readers in the clients area and the [same three credential readers](llm-dlc/tools/test_architecture.py). | MAT and ma-r · `mat-q346` · [limits](#moving-landing-publication-and-observations) · Editing only the moved `metrics.py` caused all three synthetic sessions to get fresh figures. The uploader digest matches through the forwards and detects edits to either implementation. The digest fixture edits the moved files. |
| H2.19 | Done | H2.11 | Move only factory/operational to [build/observability](build/observability/), with its tests and two pages. | LAB and la-r · `lab-q345` · [limits](#moving-landing-publication-and-observations) · the two Pairs services take over the code by themselves. Tried in a made-up checkout across the landing and its revert, each time until the reader had delivered new boards |
| H2.20 | Done | H2.19 | Move only the backup, the dark run and the script comparison of `factory/services` to `build/observability/`. | LAB and la-r · `lab-q345` · [limits](#moving-landing-publication-and-observations) · the two timer units take the new code at their next start. Before the landing the watcher runs two tests by name, in [`factory/test_started_units.py`](factory/test_started_units.py): `Started.test_the_backup_unit_writes_a_copy_to_both_disks` and `Started.test_the_dark_run_unit_records_the_landings`. The dark run also ends with exit 0 when it has stopped, so its exit code never counts as proof |
| H2.21 | Done | H2.16, H2.19 | Move 14 recording adapters to [build/observability/recording](build/observability/recording/). The seven readers of Java evidence wait for A3. | MAT and ma-r · `mat-q346` · [limits](#moving-landing-publication-and-observations) · The four launchers keep their old names, including `llm-dlc/tools/native_session.py`. The feature loop still follows its link to `claude_events.py`. Removing the compaction marker from the moved `loop_events.py` stops worker preparation. The mixed-worker fixture copies both files. |
| H2.22 | Done | H2.14, H2.15, H2.20 | Move the files beside these folders in four parts, each with its own landing. First the five tools of `factory/older` to `build/commands/`. Then the script examples after H2.20, the watcher fixtures after H2.14 and the session files after H2.15, which SPY and sp-r take. `sync.py` and its commands stay for [D1](cleanup-restructure.md#status). | LAB and la-r · `lab-q345` · [limits](#moving-landing-publication-and-observations) and [follow](#what-the-moving-commit-has-to-follow) · all four parts are done and nothing stays open here. The script examples and the three watcher fixtures start under both names. The session files, all 25, are in [build/publication/sessions](build/publication/sessions/) (`spy-q327`): 25 starts of their exercises answer as before, and a small copy of the tree still brings the two Node files · `doc_links` and `retired` can't go to `build/checks/`. Modules there load by their short names, and [a rule](build/checks/deprecations/doc-links-short-name.json) has closed the short name `doc_links` · the pages stay, because guides link to them |
| H2.23 | Deferred | H2.18 | Move redaction, the publication guard, approvals, held results, promotion and the [sync commands](factory/older/sync_commands/). | Filip, 1 January 2027: they will move later and stay where they are for now. The publication guard wasn't named, so it stays too until Filip decides about it · [D1 in the cleanup](cleanup-restructure.md#status) has the reason and the files · H2 can close without this row |
| H2.24 | Done | H2.5, H2.10 · the tools also H2.14, H2.18, H2.20, H2.21, H2.22 | Move the files of `factory` that no other row moves, in three steps: `regression_record.py`, the memory limit for Python, and last the tools that check and rehearse, because the other moves still use them. | [what to prepare](#the-tools-that-move-last) · all three steps are done by SPY and sp-r, `spy-q327` |
| H2.25 | Waiting | none, and nothing depends on it | Decide whether the [contracts of pairs](factory/contracts/README.md) move at all. They are frozen releases. Each pin file names the path of its own manifest, and the [wire test](build/observability/test_pairs_wire.py) demands the pin of v2 byte for byte, so a move would change approved pins. The [Pairs follower](factory/operational/revision.py) has three files of the v2 contract on its list and would restart. | Filip decides · INK recommends to leave them in `factory/contracts` · a data file leaves no old name for anybody who checks a release by the command in the [guide](build/observability/pairs.md) |
| R1 | Waiting | H2, M2, H1.1 | Account for the remaining callers of the folders that moved. Java callers and forwarders belong to the [Java plan](java-proof-restructure.md). Retire obsolete paths individually. Verify [historical references](#paths-with-continuing-obligations) after removing a forwarder and record any permanent compatibility routes. The paths of D1 to D4 in the [cleanup](cleanup-restructure.md#status) are still in use and aren't retired here. The old folders `engine/`, `factory/base/` and `lib/tools/` are [closed to new files](factory/deprecation.md#record-one-decision). Give `factory/clients`, `factory/briefs`, `factory/rules`, `factory/services`, `factory/landing` and `factory/operational` the same rule, each once its last file has moved. Correct every production caller of a [listed old tool name](#before-a-move) before a move, or the check refuses the move itself. | Unassigned |

### Leave a usable handoff

1. Check the current line, the assignment and existing work before taking a row. **Ready** means prerequisites
   are met. **Waiting** means a predecessor is still open. An assignment supplies ownership. Use **Active**
   with a stable brief, pair or work reference. Split a large row into numbered children before parallel work.
2. Record the source, destination, exported interface, consumers, data that must stay put and the comparison
   that would expose a regression. Use the [move checklist](#before-a-move). Link the owning report for long lists.
3. Write your row as it will be true on the line, in the same delivery as the work. It gets there only together
   with the work, so a finished row says **Done**, with the round, its revision, one link to the evidence and what is left.
   Use **Prepared** only for a row that still needs a named check after the landing, and **Blocked** with the
   reason, next action and decision owner. **Deferred** is for a row that Filip moved to the [cleanup](cleanup-restructure.md).
   It doesn't keep its parent open. If the watcher has to run a slower test before the landing, name it,
   for example `Done · the watcher runs TEST before the landing`.
4. In the same delivery close the parent if this was its last child, and set the rows that it makes ready to **Ready**.
   Reopen a failed or reverted slice. Keep old IDs stable and let Git retain superseded notes.
5. The actions advisor compares this page with the line after each group of landings, at least once a day while work
   is running. Corrections go into the next delivery of a free pair, not into a round of their own.

A commit can't name itself. So write the round, and let the next delivery that touches the row add the revision.
Keep sensitive inputs, inbox content, transcripts and local machine settings out of this file.

## Folder map

| Where the decision belongs | What the folder owns |
| --- | --- |
| `core/engine/` | Ordering, persistence, delivery, replay and forks |
| `core/orchestration/` | Reusable decisions over explicit observations, defaults and plugin contracts |
| `build/` | How this repository selects, runs, checks, admits and publishes work |
| `projects/` | The applications that give the work its domain meaning |
| `planning/` | What someone commissioned, reviewed or amended |
| `.itl/` | This checkout's project identities, exposed plugins, selections and event declarations |

Dependencies point toward the public contracts in core. The engine knows nothing about orchestration.
Planning and projects can each use core independently. Build supplies the runtime and connects providers
to contracts by ID. A project can request a job through a public interface without importing runner internals.
Keep the [design guarantees](docs/architecture.md) in force during the transition.

The following tables are the initial interface inventory. The last column names important dependencies
to verify when moving each component, including dependencies outside Python and Rust. Keep tests, examples
of use, replay cases and implementation details with their owner where the existing tools support it.
A folder can be a private implementation of its parent. Only a replaceable provider needs a plugin ID.

### Core

| Destination | Current source and public interface | Dependencies and limits |
| --- | --- | --- |
| `core/engine/` | [The Cargo workspace](core/engine/Cargo.toml), moved together. It exports the execution loop and typed rules, with optional journal, graph, series, analysis and delivery features. | Rust toolchain and declared crates. Keep the minimal feature set independent of the host, providers, planning and projects. |
| `core/engine/{standard,work,local,adapters,bridge,cli,python,swarm,sha}/` | Crate names, the [installed CLI](core/engine/cli/README.md), exported clients, optional bindings and the relative layout are as before the move. | Distinguish build dependencies from runtime Git, jj, filesystem, Python and provider requirements. Declare each on the adapter that uses it. |
| `core/orchestration/` | Version the policy inputs, decisions and effect requests. [cycle_decision.py](core/orchestration/cycle_decision.py), [cycle-decision.toml](core/orchestration/cycle-decision.toml), [cycle_cases.py](core/orchestration/cycle_cases.py), [bundle.py](core/orchestration/bundle.py) and [guide](core/orchestration/README.md) extract [cycle_decision.decide](build/orchestration/runs/cycle_decision.py). Expose contract validation and selection as library calls. | Engine interfaces as needed. Supply clocks, settings and observations as data. No workspace, provider, queue or subprocess access while deciding. |

Review [timeout](core/engine/src/timeout.rs) and [turns](core/engine/src/turns.rs) individually. They currently ship
under the engine's `factory` feature. Keep the [Python timeout comparison](core/engine/timeout_oracle.py)
with the host. Extract the reusable rule only after its inputs and behavior can be tested separately.
The host continues to own thresholds, operator choices and actual dispatch.

#### Engine move checks

**C1.5.** The [rehearsal](factory/README.md#rehearse-the-engine-move) checks the moving commit against
its first parent. The move kept all 347 files, the workspace metadata, lock and client bytes. All 19 old
Python names load the moved modules. Six also start programs. A scratch CLI exported nine clients matching
the source. Installed `804ed2845e2e` exported seven matching its own source. It predates the plugins and
turns exports and has older inference code. The minimal downstream crate compiled offline with only
`itl-engine` and `itl-sha`. A sparse checkout selecting `engine` retains the [update commands](engine/install.md).
Selecting `core/engine` brings in the new workspace and CLI. Existing ignored build outputs stay in place.

The Java receipt inventory changes only the path and digest of [the reader](core/engine/python/review_order.py).
The examples in `.itl` still name the paths in the revisions they measured. H1.3.5 restores receipt lookup for unchanged tests. The release owner approved only the path adjustments and sparse update instructions.
The release test was not run. Its README retains the old command spelling. The current script lives
[here](core/engine/release-test/release_test.py). Revert the move as a unit to restore the previous routes.

**Before the move** C1.1 and C1.2 taught the readers both places: [test discovery and inventory](lib/README.md#check-the-inventory),
lint, guides, replays and regression records. The records keep the paths of their time. The
measurements of each step are in earlier versions of this section.

- **Service inputs.** [Pairs](build/orchestration/pairs/pairs_unit.py) copies regular blobs from the writer line, now
  from both places. So do the [restart comparisons](build/observability/revision.py), the
  [saved reading](build/observability/pairs_checkpoint.py) of a journal, the [bundle](build/orchestration/pairs/dispatch_bundle.py),
  the [worker check](llm-dlc/tools/managed_recording.py), the [review host](projects/plugin_review.py) and its rehearsal.
  Every import uses the old name, so these readers require it. If it forwards to missing code, the follower asks for
  a restart and the bundle is not made. Retiring the old names at R1 has to change the imports and this rule together.
- **Old Python names.** Host imports stay as they are and go through a forward. The forward that other tool
  folders use is not enough. It needs the checkout on the import path. A tool has that only once it has imported
  `factory` through the [shims](jobs/factory/__init__.py), and `project_plan.py` hasn't at that point. It takes the
  failed import for a checkout without a recorder and goes on unrecorded, without a word. `job_events` and
  `native_events` fail as the first import of a process. The [engine's forward](factory/services/rehearse_engine_host.py) finds the
  checkout itself. The basic forward serves imports only. The move also left the old commands of `itl_turns.py`, `itl_inference.py`, `review_order.py`, `word_count.py` and the two `check_` files working.
- **Ignored files.** Exercise both clean workspaces and ones with ignored `engine/target` and Python caches.
  Never discard those files to make a link fit.

### Build

| Destination | Current source and public interface | Dependencies and limits |
| --- | --- | --- |
| `build/libs/` | [Base helpers](build/libs/) and shared Git, filesystem, locking and process readers in `llm-dlc/tools/`. Export named capabilities such as pinned tree reads. | Standard library, Git or OS interfaces as declared. Keep landing refs with landing and brief parsing with planning. |
| `build/orchestration/{queue,runs}/` | Queue, conductor, settings, single-run and recovery code in [factory/briefs](factory/briefs/). Accept reviewed work, expose status and coordinate execution. | Core policies, host job and landing APIs, private queue state, jj workspaces and explicit execution permissions. |
| `build/orchestration/{clients,pairs,campaigns}/` | [Clients](build/orchestration/clients/), dispatch and campaign code in `factory/{rules,services,contracts}/`. Expose client capabilities, assignments and handoffs. | Client binaries, shared journal, permission and delivery checks. Keep agent mailboxes here and simulations isolated from live delivery. |
| `build/jobs/` | Generic [pipeline](jobs/README.md), lifecycle, scheduling, records, sandbox, schemas, [layout](verification/layout.py) and [capture](verification/capture.py). Submit, inspect and collect by job ID. | Resource controls, storage, trusted execution and workload contracts. Keep Java interpretation behind the workload interface. |
| `build/landing/` | [Commit writer](factory/landing/), admission checks and writer service. Preview, submit and read receipts. | Git, jj, scope, custody, disclosure and check APIs. One canonical line owns admission. |
| `build/publication/` | Redaction, archive, transfer, release and viewer tools under [llm-dlc](llm-dlc/README.md). Expose independent review, custody and disclosure operations. | Private stores and authorized destinations. Preserve the [publication guard](llm-dlc/publication-guard.md) and existing approval paths. |
| `build/observability/` | [Operational views](build/observability/README.md), ITL observers and [launch attribution](core/engine/python/factory_launch.py). Expose projections and recorded evidence. | Read verified ledgers and receipts. Keep projected state separate from execution authority. |
| `build/checks/` | [Test selection](lib/tools/test_costs.py), inventory, guards and replay under `lib/tools/`, [borders](factory/borders.py), deprecation and retirement. Expose checks with scope, gaps and verdicts. | Git, jj, test runners and pinned policy. Move inventory generators, Rust tier lint, case selection and historical selector readers together. |
| `build/commands/` | [Factory commands](build/commands/), [CLI runner](build/commands/run.py) and maintained launchers from `factory/older/` and `llm-dlc/tools/`. Parse arguments, select providers and render results. | Public component APIs. Keep `python3 factory` as a thin compatibility route to `python3 build` during the transition. Route substantive logic to its owner. |

Group each capability's rules, service and tests together. A helper belongs in a shared library once multiple
consumers need it and its imports respect the [area order](factory/README.md#the-areas-behind-the-commands).

**M1 · Check ownership.** Extend the [area map](build/libs/area_map.py), [border tests](factory/test_borders.py)
and [visibility rules](factory/deprecation.md) across both layouts. Check new Python modules in nested
packages and Rust crate dependencies and features. A move must not make a dependency disappear from
coverage. Use the existing caller checks to restrict consequential operations to their designated
production owners. Start with the [writer commit caller](factory/older/sync_commands/commit.py) and
[intake delivery](factory/briefs/intake_delivery.py). Test an illegal import, a second direct caller
inside an allowed area and a missing owner. Report dynamic calls the checks cannot resolve.
Keep authority checks where the action occurs.

**H1.1 · Reuse [script targets](factory/scripts.md).** The guide links and the retired names are now targets of their own,
[`guides` and `retired`](factory/scripts.md#two-checks-of-the-files-here). [Change check](factory/commands/changes.py)
and the targets read the same commands from [the target reader](lib/tools/script_targets.py). It keeps the five actions
that `preflight` requires apart from the checks of files. Neither kind can replace the other, and only `checkpoint`
publishes. Add further checks the same way. Keep shell text out of declarations. Leave one-off scripts local.

#### One name for each build module

**H1.2 decision.** Define `ROOT = Path(__file__).resolve().parents[1]` in `build/__init__.py`.
Keep this initializer limited to paths. It must work before importing
any command, including through the [examples launcher](examples/tools/build.py). Re-export the same
root from `factory`. A caller's working directory never selects the checkout.

Put the lazy area loader and subprocess adapter in `build.commands.areas` and keep the single
`TABLE`, decorator, answer types and dispatch function in `build.commands.run`.
Keep `build.commands.__init__` inert. Both launchers import `build.commands.catalog` to register the
ordinary commands once. The old `factory.commands` import does the same. Preserve the
[declaration order](build/commands/catalog.py), including `dispatch` immediately before `pairs`.
Have the catalogue order the existing table in place by declaring module, keeping definition
order within each module. Importing an adapter early must not reorder help. Keep duplicate
command rejection. The [standalone dispatcher](build/orchestration/pairs/dispatch_bundle.py) must still load only
its own commands without the catalogue. Replace parent-relative imports of base helpers with
`build.libs` and name still-unmoved owners explicitly, including `factory.services`, `factory.rules`
and `factory.operational`. Recheck imports inside functions as well as the ones run on startup.

**Checks.** Use `build.checks.NAME` for each implementation. The old bare `NAME` and
`lib.tools.NAME` routes forward to that module object via `sys.modules`. Keep old file launchers
calling the same entry function exactly once, including the recording and exit handling of
[test_costs.py](lib/tools/test_costs.py). Never add `build/checks` to the module search path.
Use qualified or sibling imports inside it. A path launcher must remove the implementation
directory from the search path before its first sibling import. Retain `lib/tools` for old
bare callers while they need it. The [area map](build/libs/area_map.py) can still compare
edges by their historical short identifiers. Those identifiers do not select runtime modules.
Keep stored test and job names intact and resolve them at the requested revision.

Since H1.3.4 no check adds its own folder to the search path. They name `lib/tools` from the root, at either place.
An old file launcher runs the script at its new place as a script, so arguments, usage and exit code stay. It also keeps its first line and
its permission to be started by itself. Start the checks by these old names. Python puts the folder of a script it starts on the search path,
so a start at `build/checks/` would break the rule. A moved test starts
from the root as `build.checks.NAME`, with `lib/tools` on the search path for its neighbours. The [recorder](build/checks/test_uses/sitecustomize.py)
keeps no old name, because the runner finds it beside itself.

**What to repeat.** At `a8788af60a2a`, the [ordinary rehearsal](factory/services/rehearse_move.py)
lost `ROOT` for commands. For checks, 37 of its 38 aliases loaded the same file twice.
The first import of `case_selection` put its new folder first. The rehearsal also skipped
`test_costs.py` as if it were a test. In a disposable comparison, keeping the old directory
for bare imports and forwarding to qualified implementations gave one object and shared writes
in both import orders for all 39 modules, including the runner and `test_uses.sitecustomize`.
Repeat with the implementation first and with each old spelling first in fresh interpreters.
Include a test child with the real startup path and made-up recording inputs. Require one
monitor and one attribution per use.

In the command trial, importing `changes`, `pairs` or `tools` before the catalogue changed the
order. Explicit catalogue order restored all 133 entries when each of the 23 adapters was
imported first. Compare names, kinds, usage, replacements and full help against the parent.
Both trial launchers agreed on output, errors and status for no arguments, `--help`,
`--help --full`, `pairs --help`, `test run --help` and an unknown command, including
from another directory with an unrelated `build` on the search path.
This did not exercise operational commands. At H1.8 compare the same pinned quick selection
and replay results, a refusal and an interrupted stream on stand-ins. Keep Factory as the
default on any difference.

#### Readers before the first build move

**H1.5.** The 19 public modules in `factory/base` forward to [the shared helpers](build/libs/README.md).
The three private modules have no old imports. The [visibility rule](build/checks/deprecations/deprecation-internals.json)
still lives with the other rules. Both orders of import must produce one module per file.
Factory re-exports the checkout root defined in [the path initializer](build/__init__.py).
To undo the move, restore the package, visibility paths and root definition together.

**H1.3.1.** The [rehearsal](factory/services/rehearse_move.py) simulates the path initializer in scratch.
Before this change a competing `build` package won from all three tool folders and both small copies.
The [shims](jobs/factory/__init__.py) now select the checkout root. The test-cost observation reader
in `lib/tools` gets there through `jobs/factory`. Compare both import orders, keep the three internal
modules private and retarget the rules in place. A future real move still needs to account for
the intentional root import in [the bare-name check](factory/test_layout.py) and update guide locations.
The four command support files now have individual [destinations](build/libs/layout.py).

- **Bootstrap and copies.** Starting in `jobs/`, `llm-dlc/tools/` or `lib/tools/` without the
  checkout root on the search path failed in the trial. Resolve the local root in their
  compatibility shims before importing `build`. Check the [job](jobs/factory/__init__.py) and
  [tool](llm-dlc/tools/factory/__init__.py) shims, [small copies](factory/copies.py), managed
  [offline sources](build/orchestration/clients/offline_policy.py) and the isolated dispatcher bundle.
  Require a complete local package before handing off. Do not broaden an
  approved source list or change an installed program as part of a move. Since H1.3.2 the bundle and
  the [offline worker](build/orchestration/clients/managed_worker.py) follow a forward from an approved file to its one
  planned place, and refuse when that is missing. Nothing beside it comes along.
- **Services.** The [Pairs loader](build/orchestration/pairs/pairs_unit.py) reads today's folders and every place that
  the [table](build/libs/layout.py) gives their files, except the two project folders with applications and evidence.
  It refuses an old name without its code. The [restart checks](build/observability/revision.py) watch both places of a folder that
  moves whole. They refuse a file that moved to a place their list doesn't name, or nobody would notice an edit there. So the
  changes that split `factory/{briefs,rules,services}`, `jobs` and `llm-dlc/tools` have to add their places to `PLACES` there.
  The rehearsal of each `factory/` folder asks these readers. `factory/commands` can't pass before H1.7. Verify
  [writer inputs](factory/services/writer_service.py),
  [queue and runner lists](build/libs/own_code.py) and the watcher exclusions for the exact
  new files, including `build/__init__.py` and `build/__main__.py`. Require matching lists from
  old and new readers. Keep a working old tree through the operator handover.
- **Admission.** Classify the new root files without giving unknown subfolders a default owner.
  Teach the [reference reader](build/libs/references.py) both loader spellings and cover both
  adapter trees in the caller rules. Check the [writer's isolated copy](factory/landing/writer_checks.py)
  with only the selected checker folder, independent of parent initializers. The base rehearsal
  retargets rules in place for H1.5 and leaves no forwards for `dependencies`, `deprecation_rules`
  or `references`. The [admission checks](factory/test_build_admission.py) repeat the same refusals
  with the original layout, the checker alone moved and the rules moved later at H1.9.
  Both adapter folders keep the short-name restriction and queue warning. Only the caller paths change.
- **Tools.** Include earlier destinations in later rehearsals. Cover the real runner, script
  launchers, test guards, module imports in both orders and packages whose destination already
  exists. Check the [checkpoint invocation](factory/services/checkpoint_scripts.py), the job
  runner's test command recognition and estimate hook, lint, guide and retirement globs, historical
  selectors and replay inputs. Keep the five preflight checks and all recorded evidence in place. Since H1.3.4 the
  [list of places](lib/tools/run_evidence.py) leads guards, claims, lessons, recorded times, measurements, exceptions and now comparisons of two runs to a test at
  either place, and a commit that only moves a test doesn't count as an edit of it. Lint, guides and retirements read both places.
  On failure restore the preceding layout before retiring any route. Preserve the installed
  dual reader until the previous sources and imports have been verified again.

#### Moving agent execution

**H2.3 to H2.9** were tried one after the other in a disposable clone of `06f513034be9`. With the
imports, the table, the area map and the small test copies prepared, each one passed the rehearsal, and the next one
started from its result. Without that none of the split folders passed.

**What a passing rehearsal still missed.** An old name that forwards helps an import only. H2.1 closes these gaps and adds them to the rehearsal.

- **Restart lists.** 21 names exist in both `rules` and `services`, so the rules need a folder of their own. The table names only the
  parents. The [queue](build/orchestration/queue/brief_queue.py) and the [job runner](jobs/pipeline.py) then no longer notice a change in 31 files.
- **Reading a file as text.** The [loop](llm-dlc/tools/feature-loop.sh) reads the cycle rule from its file and would get only the forward.
  The [recording check](llm-dlc/tools/managed_recording.py) no longer finds the client.
- **Starting a module.** `python3 -m OLD.NAME` of a plain forward does nothing and exits zero. A module that is started needs a forward that starts it.
- **Files without a forward.** The queue's schema, the viewer's kept cases and the providers' declarations exist at one place only.
- **Digests.** A [kept plan](build/orchestration/clients/harness_decision.py) pins its rule by path, and the viewer's reader digest covers named files.
  Both must name the code and not its forward.

**Order and way back.** One commit moves one folder. Undo the newest move first, by reverting its commit. The forwards go with it.
Try the revert on the candidate before it lands. A run at work keeps the code of its own workspace.

After a plain revert the [writer service](factory/services/writer_service.py) gets exactly the code that it had before the move. If it came to the
moved code through a handover, it has tried that code already. It then pauses its maintenance and reports `restart-limit` until the operator starts it afresh.
Landings still go through. A repair on top of the move gives it new code, which it takes over by itself.

#### Moving landing, publication and observations

**Order.** H2.12 and H2.13 don't need the moves of agent execution. Before them and after them they gave the same tree in a trial. H2.15 needs only H2.11.

**Tried.** H2.12 to H2.15, H2.19 and H2.20 were made one after the other in a disposable clone of the revision of H2.11, and each one passed the rehearsal. After all six,
137 of 137 old names loaded the moved module, and no import broke the order of the areas. Reverting the six commits gave the tree from before.
The [move rehearsal](factory/services/rehearse_move.py) also covers H2.16 to H2.18. Give it `llm-dlc/tools:build/libs`,
`llm-dlc/tools:build/publication/viewer` or `llm-dlc/tools:build/publication/archive` with the revision of that move.
Check the old names in both import orders. Follow actual source reads even when a digest uses an old path as its key.
The moves of H2 that still wait are in the rows above.

**Who judges the commit that moves the writer.** The code from before it. The writer that is running and the [checker of its admitted parent](factory/landing/writer_checks.py)
decide, so the moved code can't admit itself. Then the [service](factory/services/writer_service.py) compares the new tree with what was admitted. In the trial the old and the
new code named the same files. It starts the new code by its old name for a check and then replaces its own process
with it, so there is never a second writer. That check needs a writer's state. It stopped in the clone before the moves and after them, so H2.14 repeats it with a stand-in.

**What a plain move would have broken.** H2.1 and H2.11 repaired these for H2.12 to H2.15, H2.19 and H2.20.

- **Started modules.** `itl-backup` and `itl-dark-run` start `-m factory.services.…`. A plain forward does nothing there and reports success, so no backup would be written. A module that is started now leaves a forward that starts it.
  The same happens inside: [the Pairs view](build/observability/pairs_refresh.py) starts `pairs_capture`, and the dark run starts `dark_box` and `dark_queue`.
- **The follower.** Its restart check read a folder in Git with subfolders and every `.toml`, but on disk only the `.py` files beside each other. One declaration below
  `build/observability/` would have made it ask for a restart forever.
- **Restart lists.** Without the subfolders in the table the queue would have missed 59 of the 137 files, and the job runner the five rules.
- **Fixed paths.** The script comparison refused code that lies elsewhere, the session release looked for its worker file one folder up, and the viewer's reader digest would have followed a forward.
- **Import order.** Landing and publication rank low, and many of their service files use the queue, pairs or commands. They get subfolders with the area they have today.

**Live programs.** Installed unit files equal the ones here and keep the old names. Changing or restarting one stays with the operator. The installed dispatcher holds none of these files.

**Order and way back.** One commit moves one folder. Undo the newest first by reverting its commit. What the service does then depends on how it got there. It remembers
the code it took over and the codes it tried since it was last started by hand, but not the code it was started with. So a service started just before the move takes the old code
back by itself. One that reached the old code through a handover stops at `restart-limit` until the operator starts it afresh. So tell Filip after such a revert. Landings go on while it is stopped, the follow-up work waits.
This holds for every move here, because the service compares everything below `factory/`, `build/landing/`, `build/publication/`, `build/observability/` and `build/orchestration/`.

**Decided by Filip, 2 January 2027, for seven moves:** H2.8, H2.9, H2.12, H2.13, H2.14, H2.19 and H2.20. Each may land once it is reviewed and the watcher's full run has passed. If one has to be
reverted, the way back is a plain revert. The writer's maintenance may pause after it, and Filip then restarts the service in person. Filip ruled out a revert that also changes a comment. This is no rule for other moves.

**Our own working rule,** between the watcher and the pairs: in the other moves of H2 a fault is repaired forward.

**A repair forward** is a new version, so the service takes it over by itself. It did so in the sandbox after the move. A service that had stopped after a plain revert
came back with the next landing that changed one of its files, without a start by hand.

#### What the moving commit has to follow

These name a moved file by its path. After the move they read the forward, or find nothing, and most of them say nothing about it. Neither the rehearsal nor a comparison of
test results shows that. So the commit that moves the folder changes them too, and a planted change at the new place has to be noticed.

| Move | Follow the path in | What stays quiet otherwise |
|---|---|---|
| H2.13, H2.20 | nothing. [`dark_run.py`](build/observability/dark_run.py) counts the live landings since the last change to the files of its rules | the count starts again at zero, because a moved rule is a changed file. H2.20 does that for jobs, H2.13 for landings. It only delays a switch |
| H2.22 | `session_release_worker.mjs`, which reads the Worker's source by a path relative to itself | the rehearsal looks at Python files only and says ok. The worker stops at a missing file |

H2.12 had three readers of this kind. A planted change was missed after the trial move and noticed once the path was followed. Repeat the search and the comparison on the line as it is then.

#### The tools that move last

H2.24 had 22 files. The table sent most of the tools to `build/checks/`, where the rehearsal stops, and two rehearsals were missing in it or came later. So steps 1 and 3 corrected the table first.

| Step | After | Files | To | Prepare first |
|---|---|---|---|---|
| 1 | H2.5 | `regression_record.py` of `factory/briefs` | `build/libs/`, not `build/checks/` | The final review of a run uses it, and the checks come after the runs in the order of the areas. `build/libs/` comes before. Its own area changes from briefs to base on purpose. The area goes by folder, so the map needs no change, and the rehearsal stops at this one question. The writer service loads the file when it polls the queue, through `brief_queue.py` and `final_review.py`. |
| 2, done | H2.10 | `python_limit.py`, `python_limit_measure.py`, `python_limit_start.py`, `rehearse_python_limit.py` | `build/orchestration/clients/` | Their area changes from commands to clients on purpose. `python_limit_start.py` keeps its bytes, because the report compares them with the copy that is installed for an agent. Its count of folders up to the home folder is right only for that copy, so leave it. The copy reads no checkout, and the move changes nothing installed. The dispatcher's bundle names the file by its old name and brings the moved one along. |
| 3, done | all other moves of H2 except H2.23 | the 17 tools `file_checks.py`, `interfaces.py` and `rehearse_*.py` | `build/commands/`, not `build/checks/` and `build/orchestration/queue/` | `file_checks.py` and `interfaces.py` imported by relative names, which are now written in full. `rehearse_planning.py` leaves itself out of its own search by its path, so it names both places. No running service loads them, and the dispatcher's bundle has none of them. |

**Why not `build/checks/`.** Seven of these tools use commands, the board, the pairs' service, the writer service, the viewer's export or the border check, which come after the checks in the order of the areas. A small copy of the tree takes no modules
from `build/checks/`. Modules there also load by their short names, which already sent `doc_links` and `retired` to `build/commands/`. `rehearse_keeper.py` uses the writer service, which the
queue's area may not.

**Three steps, each with its own landing.** They share no files, and a fault in one doesn't hold up the others. Step 3 moved the tool that rehearses it, so the version
from before the move and the moved one both rehearsed it. A strategy's `rule` follows in the same commit. Records of earlier mistakes keep the old path.

### Projects

| Destination | Current source and public interface | Dependencies and limits |
| --- | --- | --- |
| `projects/java-proof-workflow/` | The verifier, the numbered examples and the Java workflow. They stay where they are for now. The [Java side of the job tools](projects/java-proof-workflow/workloads/verification.py) is there since A2.3. | On hold, with a [plan of their own](java-proof-restructure.md) |
| `projects/pelican-swarm-benchmark/` | [Pelican's workflow](projects/pelican-swarm-benchmark/README.md) and its reviews. The [guide, studies and records](loops/pelican-swarm-benchmark/README.md) stay in `loops/`. | Public ITL clients and project fixtures. Keep live provider use separate from offline review. |
| `projects/` shared support | [Run review](projects/run_review.py), [HTML renderer](projects/run_html.py) and [discovery examples](projects/discovery/README.md). Share the review types and presentation. | Explicit project adapters. Move a shared interface into the product only when an independent consumer can use it. |

**A1 · Preserve saved calls.** For a trusted moving commit `REV`, run
`python3 factory/services/rehearse_move.py loops/pelican-swarm-benchmark/runs --rev REV`.
For a series add `--before BASE` with its unmoved base. The rehearsal records the scripted comparison
at that base or the first parent, checks the new catalog, change diagnostics and both launchers,
then changes the relocated source in scratch. Exact replay must refuse it before import.
Use the unmoved parent as `REV` to simulate relocation with the admitted A1.1 host.
Keep input paths fixed. To undo A1.1, revert the source move, launchers and catalog together.
Keep the reverse location map for saved calls made under `projects/` and repeat the comparison.

For A1.2 run `python3 factory/services/rehearse_move.py loops --rev REV`. Only the four shared
modules and three contracts move. Before the move this tries the proposed host on relocated copies.
For the moving revision it checks both command paths and import orders too. Use `--before BASE`
for a series. Compare a pre-A1.1 Pelican call and both pre-A1.2 calls in scratch. The Java example
uses two made-up reports without a queue. Check the exported reader separately with the
[independent consumer](loops/test_review_contract.py). To go back, restore the host, modules
and catalog together and reverse the shared path map for calls saved after the move.

#### A1.3: what moves and who keeps the old route

| Kind | Files | Place |
| --- | --- | --- |
| Active workflow | The 17 modules behind the commands of the [guide](loops/pelican-swarm-benchmark/README.md), their four pages and ten tests. The [rehearsal](factory/services/rehearse_projects.py) lists them. | [projects/pelican-swarm-benchmark/](projects/pelican-swarm-benchmark/README.md) |
| Discovery reader | `review.py`, its page and script, its test | [projects/discovery/](projects/discovery/README.md) |
| Studies | The 28 `*-study` folders with their reports, modules, pages and tests, and the shared study modules such as `rooms.py`, `desk.py`, `focus.py` and `paired_review.py` | stay |
| Retained evidence | `runs/`, `dialogue-batch.json`, `ballots.py` and the seven pinned packets in `loops/discovery/` | stay |

The moved files keep their bytes, so the source pins in receipts and saved reviews stay the same. Both folders keep their depth.

**These use the old route.** An old module loads the new file under its old name, and an old command starts it.

- Most studies and their tests import `providers`, `packet`, `production`, `replay` and `workshop` from their own folder.
- [verify_dialogue.py](.itl/tests/verify_dialogue.py) and the [rebuild of the discovery examples](projects/discovery/README.md#recheck-and-challenge) import `dialogue`.
- The [dialogue batch](loops/pelican-swarm-benchmark/dialogue-batch.json), change notes and finished results name old commands. Queued jobs of that
  batch are pinned to their own commit.
- The examples in `.itl/examples/` and `.itl/projects/pelican/` read study files only, which stay.

**These had to learn both places.** The page reader in `replay.py` serves the studies' pages. The [Pool trial](loops/java-formal-verification/pool_trial.py)
loads the provider by its file. The discovery reader found its neighbours and packets beside itself. Without these changes the trial move stops.

For A1.4 run `python3 factory/services/rehearse_move.py loops/pelican-swarm-benchmark --rev REV`, and for A1.5 the same with `loops/discovery`.
Before the move it tries it in a copy. On the moving commit it compares with the parent, or with `--before BASE`. To go back, move the files of its list
to their old names again. Nothing else depends on the new place.

**A2 · Exercise the entire job.** Workloads use [narrow services](jobs/workload_services.py) since A2.1.
Keep resource limits, execution and output approval with the runner. A missing verification adapter must leave old receipts readable and refuse execution of a v1 job.
Restore it and check both formats. Preserve the host checks for [resolution](build/jobs/workloads/resolution.py)
and [release rehearsal](build/jobs/workloads/release_rehearsal.py).

#### A2.1: what a job type gets from the runner

Until A2.1 [`workload()`](jobs/pipeline.py) handed every adapter the whole pipeline module, and its calls handed over the whole runner.
Now an adapter sees [two contracts](jobs/workload_services.py), and a test compares them with what the adapters use.

| Contract | What it holds |
| --- | --- |
| `services`, set at loading | Eight readers: a log's lines, the count of signals, a tool's first line, a command on the runner's path, Git, the checkout, the generic adapter, a readiness receipt |
| `host`, for one job | The state folder and the memory of a build. For a job that has started: run a command before the steps, let the steps read a path. For a resolution job: the permission to fetch |

- **With the runner now:** the permission to fetch, the limits of a build before the steps, and every host check of a
  [release rehearsal](build/jobs/workloads/release_rehearsal.py). That adapter only says which job is one and which command it becomes.
- **Without the verification adapter** a generic job reaches `commit-paths`. A job of the first format and `submit --example` say what is
  missing. Before, `collectors_own()` failed there for every job.
- **Hooks.** An adapter states what its command of `after_collect` writes (`COLLECT_HOOKS`). `commit-paths` names the files of the hooks
  that ran for the results at hand. `collect` and `commit-paths` report a command that no adapter knows.
- **Loading.** A runner loads all adapters at its start. Before, it could meet a newer one after a landing.

#### A2.2: the runner without the Java project

`JAVA_JOBS` in the [table](build/libs/layout.py) names eleven modules of `jobs/` that go to the project. Every other module there is the runner's.

| The runner needed | Now |
| --- | --- |
| The setup tool, to read a file back from a result's diff | That reader is [a module of the runner](jobs/result_diff.py), and the setup tool uses it too |
| The reader of registered project inputs | It goes to the project. Without it a job that names such inputs waits, and every other job goes on |
| The project's adapter in the folder beside it | The runner is told the adapter's name and also looks at its planned place. Nothing else in that folder becomes a job type |
| The examples command in [pipeline.toml](verification/pipeline.toml) | The adapter names it (`COLLECT_HOOKS`). A list in the settings still replaces what the adapters name |

- **These stay with the runner:** [`network_tests`](jobs/network_tests.py), which [the evidence of any job](jobs/evidence.py) reads, and [`step_tools`](jobs/step_tools.py), which finds
  a declared tool for a step. [Readiness](jobs/readiness.py) keeps its Maven and Gradle doors. They are formats that it reads, and no project code.
- **Three adapters are known by name.** `verification` is the one of the first job format and of `submit --example`. `resolution` and
  `release_rehearsal` carry permissions, so their names stay in the runner's checks.

#### A2.3: the Java side moves, and its keys stay

Eight modules and the adapter are in [the project's folder](projects/java-proof-workflow/workloads/verification.py). Each module left its old name in `jobs/`.

- **The old commands are the public ones.** A prepared task is known by a key that covers its commands, such as `python3 jobs/case_task.py`, and a digest of the
  code behind them. So the commands stay in every new request too, and the code of the steps moved with unchanged bytes. The rehearsal computes the
  keys of all committed setups on both sides.
- **Two modules stay in `jobs/` until A3:** [`lean`](jobs/lean.py) and [`project_inputs`](jobs/project_inputs.py). Their bytes at that path are in the work keys of registered
  proofs. A forward in their place would make finished evidence look out of date. Their move needs a key that reads both places.
- **The [profiles](jobs/profiles/README.md) stay too.** Requests, records and proposals name them by path, and the queue reads them there.
- The tests of the moved modules stay beside the runner's tests, whose fixtures they share. They stay in `jobs/` for now.
- **The [list of actions](factory/actions.md) names a function by its file.** Seven rows still named `jobs/setup.py` after the landing. A quick check now refuses an old name there.
- The adapter left no old name. The runner finds it, and nothing else loaded it by its path.
- **A copy that takes `jobs/` needs the project's folder too.** Three copies lacked it: the metrics pages, the workflow replay and the rehearsals
  of the folders still to move. [A test](factory/test_service_places.py) compares four such lists with the old names.

#### A2.4: the runner moves and hands over

58 modules and three job types are in [`build/jobs/`](build/jobs/pipeline.py). Every old name in `jobs/` stays, as a command and as an import.

- **The readers came first.** A trial of `8283a08604f1` lost 14 modules and loaded five twice. They counted the folders above them, or put their own
  folder on the search path. Now each finds the checkout from either place and asks for its neighbours by the one name in `jobs/`.
- **An old name that is loaded by its path gives an empty module.** So a program that opens a runner file follows the old name to the file behind it.
- **A running runner hands over by itself.** It sees the new code after a landing, waits until nothing runs, and becomes that code as the same process. It starts again
  by its public name `jobs/pipeline.py`, by which the memory limiter knows it. Taking the move back works the same way.
- **What stays in `jobs/`.** [`archives`](jobs/archives.py), [`lean`](jobs/lean.py) and [`project_inputs`](jobs/project_inputs.py), whose content is in the keys of prepared tasks and registered proofs.
  The [schemas](jobs/schema/job-format.json) and the [storage policy](jobs/storage-policy.json). A runner that started on older code still reads them there, and a data file leaves no old name behind.
  [`door`](jobs/door.py), which a sandbox shows with its folder alone. A job that runs during the landing would find only an old name there.
  Two places show this folder, the setup that is prepared and the job that uses it. The first repair missed the second. The rehearsal now runs both, and a quick check refuses a file named by another module's folder.
  The units in `jobs/systemd/`, the guides, the profiles and the tests.
- **A check that reads a moved file by its old name sees nothing.** Three did: the snapshot of the script list, a helper that is loaded by its path, and the choice of tests for a
  changed schema. Look for such readers in each move, and plant a violation at the new place.
- **Services.** The units start old names. The installed copy changes only when the operator installs again.

A slow test of the follower still compared two fixed paths in `jobs/` with the files that its process had loaded, and failed on the line after this move
(`esc-feaa0815dbad42fead3f9d34d14bba13`). No quick run reaches it. So a handoff of a move names every slow test, in any folder, that names a moved file by its old path.
A second one copied `jobs/immutable.py` alone into a made-up checkout and got only the old name (`esc-c03390463350440785b684bf3f031652`). So look for tests that copy single files too.

### Planning

| Destination | Current source and public interface | Dependencies and limits |
| --- | --- | --- |
| `planning/{inbox,accepted,artifacts,templates}/` | [Briefs](briefs/README.md), preferences and [authoring guidance](llm-dlc/loops/product-planning-handoff-v2.md). Expose reviewed definitions and artifact references. | Manual and automatic intake retain distinct meanings. Ignore private notes and pending attachments. Keep one watched inbox during cutover. |
| `planning/briefs/` | Definition parsing, validation, rendering and amendments from [durable briefs](factory/briefs/durable_brief.py). | Text, versioned schemas and digests. Separate parsing from client launch, queue mutation and delivery. |
| `planning/intake/` | Split [inbox](factory/briefs/brief_inbox.py), [preview](factory/briefs/brief_intake.py) and [delivery](factory/briefs/intake_delivery.py). Hand off the reviewed revision, settings, digest and attachment references. | The host rechecks the approved inputs and admits once under queue ownership. Execution prompts belong to the host or project. |

**B1 · Preserve approval.** The [artifact path](factory/briefs/brief_artifacts.py) appears in both
settings and the body covered by the [definition digest](factory/briefs/durable_brief.py). Keep
existing approved artifacts at their recorded paths. Use the new root for new definitions after
cutover. Teach [historical reads](factory/briefs/brief_read.py), [queue snapshots](build/orchestration/queue/brief_queue.py)
and [merge checks](factory/landing/writer_workspace.py) both layouts first. Check conflicting edits to
the same brief across roots. Refuse a missing pinned file even if a namesake exists under the other root.

**Q269 rehearsal.** The [authoring reader](factory/briefs/brief_authoring.py) consumes draft
directives and builds a durable definition from the supplied settings, placement and artifact
inventory. Intake still owns reading attachments, previewing the queue and requesting confirmation.
The [host](factory/briefs/intake_delivery.py) retains the locks, staging, commit, verification and
receipt. That round switched nothing.

The recovery test interrupts after reservation and before installing attachments. It removes the
draft, changes the destination for future definitions and resumes from staging. The old definition
and its artifact router keep their approved bytes. Separate cases amend an existing definition
and admit a new one at the new location. Retries leave one queue decision and one confirmation
per revision. The tests substitute the publisher and verify the bytes in temporary Git commits.
The [path rules](build/libs/brief_paths.py) distinguish an exact pin from a name lookup.
Two branches changing one name under different roots require reconciliation.

**B1.2 · Readers at both places.** Each asks the [path rules](build/libs/brief_paths.py), and none searches for a namesake
of a pinned copy.

| Reader | One copy at either place | Missing pin | Two copies |
| --- | --- | --- | --- |
| [Jobs after a brief](jobs/brief_source.py) | Each commit is read at its own place, so a move keeps an earlier source | The job waits, also when a commit can't be read | That commit supplies nothing, and the job waits while the head has two |
| [Viewer paths](llm-dlc/tools/viewer_export/readers.py) | The pinned copy is shown. Notes, attachments and guides are not | A note and partial or unavailable coverage | The pinned one. Two pins of one name are refused |
| [Viewer refresh](llm-dlc/tools/viewer_invalidations.py) and the [follower](build/observability/local_inputs.py) | A change is noticed | The removal is noticed | Both are noticed |
| [Watcher check](factory/services/watcher_gate_git.py) | An overlap needs judgment | Needs judgment | Any touched copy is outside the paths of the pilot |
| [Java reports](loops/java-formal-verification/runs/java_runs.py) | Named as a hint | No hint | Both are hints |

The follower's [restart list](build/observability/revision.py), the viewer's reader digest, the [linter's records](lib/tools/source_lint.py)
and the [guide scan](build/commands/doc_links.py) know both places too. The [event demo](build/commands/event_demo.py) submits to
the one watched inbox and compares the admission with its receipt. Historical jobs and saved checks keep the paths and revisions
they name. [Isolated copies](factory/copies.py) take code and no briefs.

**B1.3 · Three separate moves.** The code moved in two steps, and then the data. The [rehearsal](factory/README.md#rehearse-the-planning-moves) tries each move in disposable copies.

| Move | What belongs to it | What it still uses |
| --- | --- | --- |
| `planning/briefs/` | `durable_brief`, `brief_authoring`, `brief_artifacts`, `brief_read` | The queue's settings, run records, the change log, and the check of client, model and effort in `agent_client` |
| `planning/intake/` | `brief_inbox`, `brief_intake`, `intake_delivery` | The queue's state and order, early setup, runs and the writer's workspace |
| The data | The watched inbox and the folder of new definitions, two lines of code | Nothing of an admitted brief. Its queue entry pins every path |

Both code moves kept the area of each module, so they came before the code is freed from the queue. Separating
parsing from the client launch and the queue remains a task of its own. The [record reader](build/libs/brief_record.py) lies in `build/libs/` with
the other shared helpers, because the runner reads it too.

**The cutover of the data.** One commit changed `INBOX` and `ACCEPTED`. With only the inbox changed, a draft that is carried over
would have kept its old preview. [`add`](build/orchestration/queue/brief_queue.py) refuses a file from either inbox.

1. A program can't carry the drafts over, because Git ignores both inboxes. The watcher does it around the landing, and compares every file.
2. A file that stays in `briefs/inbox/` or is dropped there later is read by nobody. `intake list` and the watcher's notice say how many lie there, without names.
3. Each draft needs a new preview. Earlier ones are stale. A manual draft is named once more.
4. A wait that was running already still looks at the old inbox until it ends. It can't admit anything from there.
5. An admission that was cut off is resumed by its queue name. It ends at the place that was approved, under either version of the code.

The way back is the same with the folders exchanged. What was admitted in between stays under `planning/` and can still be amended.
[Maintenance](factory/services/writer_service.py) takes over each version of the code once. If nothing else has landed since, the way back is a version that it
has had already. It then pauses and reports `restart-limit` until the operator starts it afresh.
Accepted definitions and attachments never move.

The [intake guide](briefs/README.md) keeps its path and its headings, because `CLAUDE.md` links to two of them and its edit stays with Filip.
The rehearsal prints the files that still name the old places.

### Paths with continuing obligations

Keep `.itl/project.toml`, `.itl/events/`, `.agents/`, `.claude/`, `.codex/`, `docs/` and `itl/changes/`
at the repository root. Retain shared [replay discovery](replays/README.md) until stable selectors and digests
work across a move. Preserve frozen handoffs, historical reports, session records and controlled data under
`llm-dlc/`. Extract active tools by responsibility. Keep existing job specifications and results in place.

Of 116,449 tracked paths at the baseline, 74,223 were under `verification/`, including 40,970 under
`results/` and 5,068 under `jobs/`. These are file counts. Moving a pending specification can change
the revision it tests. [The layout reader](verification/layout.py) explains this rule. Keep `verification/schema/` too.
Records of the first job format name it by a relative path, and `jobs/schema/` has files of the same names. Preserve job IDs,
the selected source commit and the link between a job and its receipts across any new layout.

**A3.1 · Resolve the checker by revision.** The [builder](projects/java-proof-workflow/workloads/verification.py), its cache lookup and the
[evidence validator](llm-dlc/tools/project_first_evidence.py) find the checker in the job's source commit by
[one rule](llm-dlc/tools/checker_source.py) and verify the tree at that revision. A folder counts by a `Cargo.toml` that is a
real file and names the crate `jvmcontract`. Two conflicting places are refused. A move leaves no manifest at `lib/`. Cargo
refuses one that only points to a crate outside its folder, and the [crate check](factory/rust_borders.py) allows one place.
The validator's own version changes with the rule, and [older plans](llm-dlc/tools/pinned_first_evidence.py) still open with theirs.
What the move itself still needs stands in the [Java plan](java-proof-restructure.md#before-the-checker-moves).

**R1 · Keep saved references meaningful.** For persisted references that need translation, preserve
the original value and resolve it on read to a stable ID. Keep its current location separate. Test
two moves and removal of the old launcher. Unknown or ambiguous references stay visible as gaps.
Never rewrite an approved record or redirect a published identity to another component.

### What the review of M1 found

The first handoff of M1 (`2d9e9e81ff31`) read a moved folder only by its whole name. `jobs/` and `lib/tools/` are flat, and their
modules go by bare names. Two readers were wrong for them. No folder had moved, so nothing on the line was affected.

| Fault | On the first handoff | Now |
| --- | --- | --- |
| A bare name with its old file left behind | Two files answered to it, so the resolver called it ambiguous. A new use of a closed module passed. | A name beside its own destination is one module. Two real files, or two old names, stay ambiguous. |
| A link through such an old name, or a whole name like `build.jobs.x` | Borders knew neither and dropped the link. | One name for each module, however it is written. Six links inside `jobs/` that were never seen before show too. |

`jobs/` was also listed as a whole although its Java part goes to the project. The places of that part were neither watched by the
writer service nor closed to the watcher's pilot. Both are now. The rehearsal had missed all this because no flat folder was
rehearsed. One check now goes through every row of the table, with and without an old name left behind.

Admission parsed each file up to three times. For the move of `factory/base` in the whole repository that took 28 of the 60 seconds
that the writer allows on a quiet machine. It takes 17 now.

## Finding an interface

Use [`python3 factory guide PATH --interface`](factory/README.md#find-a-supported-call) or quote a command name.
Try [a normal module](build/libs/headings.py), `'scripts guides'` and [the Pelican reader](projects/pelican-swarm-benchmark/runs/pelican_runs.py).
The [checks](factory/test_interfaces.py) add an ordinary export with no catalog and exercise discovery without running the subject.

Start with [command help](factory/README.md#add-a-command), [script targets](factory/scripts.md) or
`python3 factory change explain PATH`. Extend these views and [guide lookup](factory/commands/guides.py)
so an agent can find the owner, supported entry point, inputs, outputs, effects, dependencies and a
working example or test. Link to the owning README, native package exports and existing declarations.
Use `change callers` for observed uses and coverage gaps. Avoid maintaining a second inventory.

| What someone wants to add | Smallest change |
| --- | --- |
| A helper or new feature in one area | Write ordinary code and tests there. Private helpers inherit the area's rules. |
| A reusable function, command or data type | Expose it through the owning module, package or command help. Document a working example. |
| A repeated build check | Reuse a reviewed action or add one [script target](factory/scripts.md#add-a-target) with its tools. |
| A choice between implementations of the same operation | Document who selects, what varies and how to test interchangeability. Use the [plugin catalog](#plugin-contracts) when the host needs that choice. |

For M2, give an agent a path and a task in a clean checkout. It should find the supported call and
its test, then add a normal feature without editing a central catalog. Repeat with a named check
and a project-bound reader. Show the provider selection only for the reader. Discovery must work
without loading providers or probing the machine.

## Plugin contracts

The contract owner defines the operations and compatibility cases once. Each provider declares
its implementation and requirements. The consuming repository chooses the exposed subset in
`.itl/plugins.toml`. Keep domain logic callable through ordinary code outside the catalog.

Before expanding either pilot, show what someone can now change independently. For example,
bind a third reader to a project without editing the resolver. If adding a client still requires
editing a central switch and duplicating its policy in a manifest, keep the direct adapter and
simplify the declaration. Keep client-specific features available through their own interfaces
until another consumer needs a shared operation.

### At each folder boundary

Give each independently maintained area a short README section named **Interface and dependencies**.
Name the owner and link to the supported calls, types, errors, effects, requirements and a working
example. Reuse command help and package metadata. Private folders inherit the area's restrictions.

For a provider exposed through the catalog, keep a `component.toml` beside the implementation.
Ordinary libraries and commands need no plugin manifest. Name the provider's public entry points
and give it a stable ID independent of its directory. Keep visibility in the existing build rules.
A provider can implement one or more versioned interfaces. Declare direct
internal dependencies by interface and version, including optional ones. For each external package, executable,
service or data store give the operation that needs it, required version or compatibility test, whether it is
optional and what happens when unavailable. Reference the owning manifest or lock for exact versions.
Keep machine-local paths out of contracts. Factory matches a declared external name to the tool ID in
[toolchains.toml](toolchains.toml). Run [the plugin tool check](factory/lint.md#check-a-plugins-tools)
with `--pins-only` for a review without machine probes.
Declare reads, writes, processes and network access separately from library dependencies.

For example, this proposed `loops/java-formal-verification/runs/component.toml` describes one provider.
The function names belong to a reviewed adapter binding. The manifest contains no executable command.

```toml
schema = "itl-component/v1"
id = "java.run-review"
version = "1.0.0"
owner = "java"
provides = ["loop-review/v1"]
requires = ["review-types/v1"]
public = ["java_runs.catalog", "java_runs.compare"]
effects = ["read-project-evidence"]

[[external]]
name = "python"
version = ">=3.11"
for = ["catalog", "compare"]
optional = false
on_missing = "unavailable"
```

In P1b, `review-types/v1` names the host-supplied types in [run_review.py](projects/run_review.py).
A JDK is unnecessary for this reader. Declare it on operations that actually run Java. Keep the host contract
small enough that another provider can implement it without importing this repository's build tools.

### At the repository root

Use one explicit catalog at the Git root, beside the existing [project manifest](.itl/project.toml).
Preserve the existing project IDs, fixture pins, questions and [event schemas](.itl/events/landings.toml).
The catalog references components by ID and manifest. These sample paths point to proposed manifests
beside today's readers. A future folder move changes the locator and keeps the ID.

```toml
schema = "itl-plugins/v1"

[interfaces."loop-review/v1"]
contract = "projects/loop-review.toml"

[interfaces."review-types/v1"]
contract = "projects/review-types.toml"
host = true

[providers."java.run-review"]
manifest = "loops/java-formal-verification/runs/component.toml"

[providers."pelican.run-review"]
manifest = "projects/pelican-swarm-benchmark/runs/component.toml"

[defaults."loop-review/v1"]
page_size = 12

[projects.java]
bindings = { "loop-review/v1" = "java.run-review" }

[projects.pelican]
bindings = { "loop-review/v1" = "pelican.run-review" }

[projects.pelican.defaults."loop-review/v1"]
page_size = 8
```

The `interfaces` table names the contract that defines each interface's operations and settings. P1 added it, so that
the resolver holds no list of interfaces and a third party can declare its own. `host = true` marks what the application supplies.
The `providers` table is the complete exposure list. A project binding chooses one listed provider for an interface.
A host can also request a listed provider by exact ID for a named client. Listing a plugin grants no authority to execute it. Discovery reads data only, follows
no symlinks, scans no arbitrary folders and runs no project code. A repository without a catalog retains
its existing commands and exposes no additional plugins. A broken declaration must give a diagnostic
without falling back to an unlisted provider.

Reject duplicate IDs or bindings, unsupported schemas, unknown keys, unresolved projects, missing required
dependencies, cycles, escaping paths and mismatched versions. Check that the ID in the manifest agrees with
the catalog. An unavailable optional dependency affects only the declared operation. Show the dependency
chain and the remedy. Resolve an exact compatible implementation from trusted installed or explicitly
registered adapters. Never install or fetch code during discovery.

### Override levels

Keep **exposure**, **selection**, **settings** and **permission** separate. Define legal settings, types,
bounds and overridable levels in each interface contract. For project selection, check the project binding first.
An explicitly invalid selection fails. Only the root catalog may choose the allowed providers.
The project binding wins over a repository-wide `[bindings]` entry. If neither exists, leave the interface
unbound. For the pilot, an invocation can change settings but cannot switch providers.

Resolve ordinary settings in this order, later values winning per field.

| Level | Example |
| --- | --- |
| 1. Shipped interface defaults | The review interface shows 12 entries. |
| 2. Repository defaults | `.itl/plugins.toml` sets the checkout's standard page size. |
| 3. Project defaults | Pelican opts into eight entries in the example above. |
| 4. Named workflow, kind or question | `[workflows.NAME.defaults]` in the catalog. An explicitly configured review workflow requests six. |
| 5. Explicit invocation or reviewed brief | An interactive preview requests four. A durable brief freezes approved settings at admission. |

Omitted fields inherit. Lists and structured values replace as a whole unless the contract defines another
merge rule. Reject unknown or disallowed overrides, including conflicting values at one level. For the example,
Pelican resolves to eight, the configured workflow to six and its explicit preview to four. A plain Java list
stays at twelve. The eight-entry override is a test case only. Preserve today's twelve for both pilot readers.

This builds on [question defaults](core/engine/cli/README.md#declare-a-question) and
[queue settings with recorded origins](build/orchestration/queue/queue_settings.py). Keep their current semantics through
adapters, including kind selection, explicit-only fields and durable amendments. Machine limits, source
permissions, disclosure, operator grants and required writer checks remain independent constraints.
A lower level cannot waive them. A later invocation cannot reinterpret an admitted brief.

Version each contract independently of its providers. A breaking change gets a new interface version.
Support both versions during migration and use [deprecation](factory/deprecation.md) on superseded entry
points. A newly installed version never wins merely because it is newer.

Expose a read-only explanation of the selected provider, effective fields, source of every value, rejected
overrides, dependency chain and limits. For a recorded decision, retain the revision, contract version,
catalog and manifest digests, resolved provider version and code identity, effective non-sensitive settings
and origins. Use references for private inputs. Replay uses the recorded selection and inputs. If an exact
dependency cannot be recovered, report the gap. Replay never dispatches work.

## First adoption

**Start with agent CLI planning. Use run review for the first call through the registry.**
These exercise two different selection rules. A brief already names a client. A review asks for the
reader bound to one project. Both need the same contract validation, dependency diagnostics and explanation.
Keep the current paths until the interfaces work and the [move checks](#before-a-move) pass.

### P1 One catalog with two kinds of consumer

1. **P1a · Codex and Pi.** Add `.itl/plugins.toml`, two component manifests and a data-only resolver.
   Start with a queue-supported client and a fixture-only client. Use the existing
   [Python client](core/engine/python/README.md) and its CLI export. Provide planned read-only
   `itl plugins list`, `itl plugins check` and `itl plugins explain ID` with JSON answers from the
   same library. Do not change how any command launches a worker.
2. **P1b · Java and Pelican.** Add the [project bindings above](#at-the-repository-root). The same
   resolver should work unchanged with a new contract definition and two more manifests. Verify one
   interface with two project defaults, plus a repo without either project. A review-only consumer
   needs no installed agent CLI.
3. **Exit check.** From a nested directory in a clean consumer, identify the selected ID, version,
   interface, source of settings, required operations and missing inputs. Compare with the root answer.
   Check an empty catalog, conflicting bindings, invalid overrides, an unlisted provider, a dependency cycle
   and a fixture that would fail if imported. Discovery must do zero imports of provider code, launches,
   account probes, downloads, hook installations or queue writes. Report unchecked availability as unknown.

For named providers use the exact ID selected by the host. Map the existing `client=codex` to
`harness.codex` and `client=pi` to `harness.pi` in a compatibility adapter. Require catalog membership
and the requested contract. All five clients keep their existing execution paths.
A missing named binding never falls through to a project default. The existing host chooses the role
and client before resolution. Keep this convention local to the build so the resolver has no list of client names.

The following proposed entries extend the [root example](#at-the-repository-root). Keep the first
descriptors beside the existing clients. Declare only `harness-plan/v1` initially. This requires no implementation move.

```toml
[providers."harness.codex"]
manifest = "build/orchestration/clients/codex/component.toml"

[providers."harness.pi"]
manifest = "build/orchestration/clients/pi/component.toml"
```

### P2 Call the two review adapters

The [Java](loops/java-formal-verification/runs/review.py) and
[Pelican](loops/pelican-swarm-benchmark/runs/review.py) launchers already supply `catalog(root)`
and `compare(root, left, right)` to the [shared reader](loops/README.md#add-a-review-adapter).
Bind those functions in the trusted application using a small map from provider ID to implementation.
Keep the host responsible for parsing arguments, selecting the input root, rendering and writing any output.
A third-party application supplies its own map through the public API. No import string from a checkout
selects executable code. The first operations return data only. Leave `browse` and file writes with the host.

```sh
python3 loops/java-formal-verification/runs/review.py list --all --json
python3 loops/java-formal-verification/runs/review.py compare proof-backlog-sweep-2 proof-backlog-sweep-3 --json
python3 loops/pelican-swarm-benchmark/runs/review.py list --all --json
python3 loops/pelican-swarm-benchmark/runs/review.py compare cover-only cover-and-title --json
```

At the baseline the lists returned 891 Java cards and three Pelican cards. Both comparisons reported
complete coverage. Use identical pinned inputs through both routes. Compare `loop-review/v1` IDs,
phases, sources, digests, partial coverage, outcomes, text limits, invalid IDs and exit codes.
Change a default and prove that a pinned replay stays unchanged. Preserve both launchers and compare
a third provider in a clean consumer before relying on the new route.

### Replaying a selection

**P2.1** builds on [the selection report](core/engine/python/itl_plugins.py) and the
[review host](projects/plugin_review.py). In P2 a gap could be printed while the current adapter still
ran. Distinguish three requests in both the API and its output.

- **Inspect** the recorded choice and report gaps without loading code.
- **Replay** the recorded operation on the same pinned inputs. Before loading, check the expected
  interface, provider ID and version, actual implementation artifact, required dependencies and
  input identities against the trusted host binding. Return structured gaps if exact recovery is
  impossible. A saved selection alone can explain the choice without proving an old result.
- **Compare** a different implementation or policy on those inputs by explicit request. Show
  which identities changed. None of these requests may dispatch work.

Test a change to a loaded helper, replacement of the callable behind an unchanged ID, a missing
input and the wrong interface. Count zero provider loads for rejected exact requests. Moving identical
bytes to a verified new locator or changing today's defaults must preserve a recoverable replay.

### P3 Plan a turn without starting it

The proposed `harness-plan/v1` contract takes the selected client, requested model and effort,
explicit capability requirements and the applicable model mappings. It returns a proposed plan or
a reason for refusal. Include requested and effective values, provider identity, required tools and
the reason for every adjustment. Keep model equivalences, role selection and reviewer independence
in host policy. The same model reached through two different CLIs still belongs to one family. Changing the CLI alone cannot establish a different model family.

Expose all five clients for this comparison. Check the proposed answers against
[agent_client.plan](build/orchestration/clients/agent_client.py) and [managed_worker.plan](build/orchestration/clients/managed_worker.py)
before substituting a caller. Preserve the existing command's JSON shape and exit behavior. Use the
new explanation for extra metadata. Here are controls observed at `3dcfb27ded90`.

| Client and request | Expected result |
| --- | --- |
| Claude Code, `claude-opus-5-6`, high | Preserve the requested model and effort. |
| Codex, `claude-opus-5-6`, high | Map to `gpt-6.2-sol` and retain the original name. |
| Antigravity (`agy`), `claude-fable-5-2`, max | Map to `gemini-4-carbon` and cap effort at high. |
| Codex, `gpt-6.3-astra`, ultra | Accept. Check the Codex-only effort restriction separately on other clients. |
| OpenCode and Pi, `fixture/local`, low | Accept offline only. Reject queued roles and live models. |

Keep four facts distinct in the answer. A provider can be listed, support a request, have the required
tools installed and be authorized for that particular role. Only the host can establish the last fact.
Check [durable brief validation](factory/briefs/durable_brief.py), [queue settings](build/orchestration/queue/queue_settings.py),
[review selection](build/orchestration/runs/run_record.py) and [run startup](build/orchestration/runs/single_run.py) against
the same requests. Include unknown clients, unmapped models, conflicting settings and stored bindings.
Save representative inputs and expected decisions as replays. Resolve each difference before switching callers. No live calls are needed.

**P3.1** retains the resolved selection, mapping and policy identities, requested capabilities,
effective request and reasons alongside the host's decision. Preserve the existing CLI response.
Test a later mapping change against the frozen decision. All five manifests currently name
[one planner](build/orchestration/clients/harness_plan.py). One decision function serves both paths since P3.2, and the saved
cases are the independent expectations. New model aliases and effort settings belong in policy data.

The rule to keep is [`harness_rule.decide`](build/orchestration/clients/harness_rule.py). It works from the request and a policy
alone and imports nothing of this repository, so the launcher can ask it without a cycle and a
[kept decision](build/orchestration/clients/README.md#keep-a-plan) can be worked out again. P3.2 removed the copies in `agent_client.py`,
`agy_client.py` and `managed_worker.py`. The tables stay where the operator edits them, and
[harness_policy.py](build/orchestration/clients/harness_policy.py) gives them to the rule without loading the catalog.

### Agent turns across clients

**P4.1 · Product contract.** A reader using only ITL should be able to answer which attempt ran,
which tools completed, what it cost and what remains unknown across different agent clients.
Build on [existing events](core/engine/python/events.md) and [attempt attribution](llm-dlc/tools/client_events.py).
Put the reusable event definitions and examples in core. Keep native decoding, launch and recovery
in the host. Preserve [Claude-compatible output](build/orchestration/clients/agent_client.py) for existing callers.

Use versioned events for attempt reservation, launch, session binding or resume, message progress,
tool start and outcome, compaction, cancellation, usage and settlement. Correlate attempts, turns
and tool calls. Distinguish per-turn usage from cumulative counters, missing data from zero and
last output from a confirmed end. Carry permitted evidence references and mark partial coverage.

Give a clean consumer equivalent offline traces from two clients and a truncated trace. With no
provider packages or catalog it must recover the same supported facts, identify the interrupted
attempt and avoid double counting after resume. Keep the original client identity visible.

P4.1 has the [definitions, the reader and traces of two clients](core/engine/python/turns.md) in core and the
[decoding](build/orchestration/clients/turn_events.py) in the host. It starts from kept streams.

P4.2 [records them from a launch](build/orchestration/clients/README.md#record-the-turns-of-a-launch), for each client that the operator names,
and nobody does yet. The launcher writes the end of an attempt down before it tells the journal, so a later turn can
complete an attempt that the journal or its host lost. Claude Code's own running cost isn't used. The loop's
[figure for the turn](build/orchestration/runs/session_costs.py) is, since a killed turn may be missing in the other.

For [session history](session-restructure.md#work-log), compare named operations in native records
and hook reports alongside P4.2. Only the launcher can attest to reservation and settlement.

### P4 Rehearse execution separately

Split the stateful operations from planning. Exercise instruction verification, fresh launch, resume,
compaction, cancellation and recovery through explicit capabilities using [stand-ins](build/orchestration/clients/README.md#exercise-the-four-queue-roles-offline).
Preserve the difference between source checks and rendered instructions. Start with the existing
[role fixtures](build/orchestration/clients/trials/harness_roles.py), [continuity tests](llm-dlc/tools/test_client_continuity.py)
and [turn tests](llm-dlc/tools/test_agent_client.py). Verify missing and changed bindings, partial streams,
one closing result, usage attribution, interrupted completion and recovery without a duplicate launch.
A missing resume capability must never start a new conversation.

Record fresh, resume or reconcile intent before handing off a turn. Extend the
[offline reconciliation rules](build/orchestration/clients/managed_worker.py) to both launch routes. Interrupt
before send, after possible delivery but before a thread ID arrives, and after settlement before
acknowledgement. Only a proven unsent request qualifies for retry under current authority.
Hold an uncertain attempt for reconciliation. Recover an exact completion once. Count actual
stand-in launches, closing results and usage in each case. A missing binding alone proves neither
a first turn nor a failed send.

The [shell loop](llm-dlc/tools/feature-loop.sh) launches Claude directly and uses the Python adapter
for Codex and Antigravity. Preserve those paths while comparing plans and event streams. The host owns
session bindings, permissions, sandboxing, budgets and dispatch. Keep OpenCode and Pi fixture-only.
The Rust [foreground harness](core/engine/adapters/src/harness.rs) runs processes and the
[hook clients](core/engine/cli/src/events/hooks.rs) describe recording. Neither determines queue eligibility.
Live cutover requires a separate decision and evidence for the selected client and role.

**P4.0** comes first and waits for nothing else, because it is a fault of today's loops. A session gets its binding only
when the client names the conversation. A host killed before that left no trace, and the next start launched a second
client beside the first. Now the first turn is on record before its client starts, and a lost one is held for `reconcile`.
**P4.3** covers the moment after that, when the client has started and its process isn't noted yet.

**P4** now has one [ledger for both launch routes](build/orchestration/clients/turn_ledger.py), in the rehearsal alone. A turn is
written down with its frozen plan before it is handed over, and its launcher holds the session's lock. What the launcher
left then says whether the turn was never sent, has ended or is uncertain. Only a proven unsent turn is sent again, a
finished one gives its answer once, and an uncertain one is held. Run
`python3 -m factory.clients.harness_rehearsal` to interrupt all four stand-ins and count launches, endings and tokens.

**What stays in the catalog.** Nobody selects between implementations of starting, resuming, inspecting, compacting or
recovering a turn, or of reading its stream. Keep these as ordinary functions of the
[rehearsal adapter](build/orchestration/clients/harness_execution.py) with their tests. The clients differ there. Antigravity has no
command for compaction, only the offline workers can tell how a missed turn ended, and the shell loop starts the turns of
Claude Code. Until a consumer needs to choose one of them, only `harness-plan/v1` is in the catalog.

### Other extension points

These are candidates for ordinary interfaces. Promote one to a plugin only when a consumer needs
to select between interchangeable implementations. A second implementation alone can use direct
calls or an explicit argument.

| Priority | Opportunity | Smallest useful contract and control |
| --- | --- | --- |
| Next build integration | [Job workloads](jobs/pipeline.py) | Start with [generic](build/jobs/workloads/generic.py) and [verification](projects/java-proof-workflow/workloads/verification.py), which use [explicit host services](jobs/workload_services.py). Preserve both job formats, the generic default and execution without Java. Keep fetch and release permissions with the runner. |
| Next reusable library rule | [Cycle decisions](build/orchestration/runs/cycle_decision.py) | Return a disposition and its basis from supplied facts. Exercise [saved cycles](replays/cycles/) under two policies. Keep clocks, thresholds and dispatch in the host. |
| When adding a test format | [Evidence readers](jobs/evidence.py) | Parse a supplied report or summary into counts and named outcomes. Keep the promise and pass decision with the runner. Check malformed reports, double counts and successful steps with zero tests. |
| When adding an independent replay suite | [Replay components](replays/README.md) | Describe the existing `answer` function and its input schema separately from history access. Keep case IDs and reviewed digests stable. Preserve automatic coverage of repository tests. |
| When adding a recording client | [Agent hooks](core/engine/cli/src/agents.rs) | Describe supported events and versions separately from turn execution. Exercise synthetic input and preserve explicit user activation. |

Use ordinary configuration for [build profiles](jobs/profiles/README.md), prompts, model aliases and
per-project settings. Keep a single implementation directly callable.
Keep writer admission, redaction, disclosure, approval and publication decisions outside plugin selection.

### Distribution check

Ship the public definitions, validator, resolver and minimal example with ITL. Give each public plugin
contract a reusable suite of required cases and cases for declared optional capabilities. Keep test
helpers separate from runtime imports. This repository owns its own exposure list.

**P2.2** keeps the [custom word counter](core/engine/cli/tests/adoption.rs) as a test of new interfaces.
Also implement a third `loop-review/v1` reader from the exported contract and [review types](projects/run_review.py)
alone. Use the same fixtures for Java, Pelican and the external reader. Check serialized successes
and errors, partial coverage, missing IDs, duplicate IDs and a malformed nested source digest.
Treat the optional [Java queue reader](loops/java-formal-verification/runs/component.toml) as a
host-supplied capability. Replace the unpinned tool declaration with an explicit optional input
to `catalog`. Exercise its absence without installing a tool or losing document comparisons.

For C2, build the minimal engine and install the client outside the checkout. Verify that the
advertised definitions and cases are present in the distribution. With a new root catalog exercise
list, explain, selection and exact replay. Remove the provider and check the diagnostic. Require
no source checkout on the import path, Java tools, private stores or agent accounts.

The [Rust workspace](core/engine/Cargo.toml) currently has nine packages marked `publish = false`.
Before distribution, decide how dependency versions, packaged manifests, supported interface versions and
upgrade compatibility are tested. Moving the workspace alone leaves those decisions open.

## Before a move

- **Find callers.** Use `python3 factory test escapes PATH`, `python3 factory change explain PATH` and
  `python3 factory change callers PATH --json` at both ends. For verification scripts also use
  `python3 jobs/script_inventory.py --callers SCRIPT --at REV`. Check hooks, skills, startup paths and pinned
  jobs separately. At the baseline, [borders](factory/borders.py) found 81 classified modules outside
  `factory/` with a resolved dependency into it and 399 links in the other direction. The map normalizes
  forwarders and omits dynamic calls and most tests.
- **Protect inputs.** [Git ignores](.gitignore) name the planned folders under `build/` one by one, and anything else there
  is ignored without a word. Add a folder's line, and its row in the [table of moves](build/libs/layout.py) if it moves whole,
  before creating it. The commit that moves the admission checker is judged by the checker before it, so what a move needs has
  to land first. The [layout test](factory/test_layout.py) compares every tracked file at both places. Verify tracked source, ignored generated output, model classes, fixtures,
  inspection targets, private inbox drops, pending attachments and runner state with `git check-ignore -v --no-index`.
- **Teach readers first.** Land dual-layout support in the [writer](factory/landing/writer_checks.py),
  [resolver](build/libs/dependencies.py), [area map](build/libs/area_map.py), import checks, tests,
  guide readers and service restart lists before relocating their inputs. The admitted writer materializes
  `build/libs/` in isolation and reads `build/checks/deprecations/`. Exercise a permitted repair, a new prohibited
  use, a partial commit, a stale merge and the next admission after the move. Check restart after changing
  just a manifest as well as after changing code.
- **Rehearse.** Run `python3 factory/services/rehearse_move.py FOLDER` for a Python folder that moves whole. Leave no old name for a
  module that a visibility rule keeps inside its folder. Apply the [H1 import decisions](#one-name-for-each-build-module).
  `factory/clients` goes one level deeper, and its modules find the checkout by counting folders.
  The Python rehearsal says nothing about shell scripts, services outside the checkout, Rust, Java or pinned jobs.
- **Look by hand for what the rehearsal doesn't see.** It raises a count of folders only where it starts at `Path(__file__)`.
  Search the moved files for every other `parents[N]`, `parent` chain and path kept in a variable. It runs none of the programs
  that use the files, so compare [their quick tests](factory/README.md#rehearse-one-place-of-a-split-folder) before and after the trial move.
  Find each check that reads a moved file as text. Point it at the new place in the same commit, and show that it fails on a
  planted violation there. Over the old name it would read the forward and always pass.
  Correct production callers of a listed [old tool name](build/checks/deprecations/llm-dlc-tools-moved-forwarders.json) before the move.
  With one left, the check refuses the move as a new use. On 1 January 2027 there were none.
- **Switch in stages.** Add the supported interface and its compatibility tests. Compare old and new answers
  before switching defaults. Use [visibility and deprecation](factory/deprecation.md) to keep internals private,
  observe old routes, block new uses and close old folders to additions. A long-running program hands over only to code
  that lists the same files, so land a new place in the [table](build/libs/layout.py) before the move that needs it. Avoid adding a second writer,
  watcher or live dispatcher. On disagreement keep the old route authoritative and retain the evidence.
- **Verify and close.** Follow the repository's [test procedure](llm-dlc/operating-notes.md#a-commit-runs-the-quick-tests-and-the-replays)
  and [application controls](loops/README.md#check-a-change). Compare identities and execution counts.
  Update links, service copies and the status row. Record remaining historical obligations.
  Use the [retirement register](llm-dlc/retired.md) only when removal is justified.
