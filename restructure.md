# Restructuring in-the-loop

**Plan and handoff log · baseline `bce65343cbee` · 31 December 2026**

Use the [current layout](README.md#what-is-here) to find working code. Use this page to decide where
new work belongs and how to migrate one existing responsibility. All destination paths, plugin files
and plugin commands below are proposals until their [status](#migration-status) says otherwise.
This plan grants no permission to move folders, start runs or change operational authority.

```sh
python3 factory guide restructure.md#migration-status --full
python3 factory guide restructure.md#folder-map
python3 factory guide restructure.md#plugin-contracts
```

## Migration status

**P1, P2 and P3 are done.** The numbered follow-ups below have their own acceptance checks. A first pass of P4 is on the
line. Existing clients and review commands remain authoritative, and a live switch of any client is a decision of its own.
[Inspect the catalog](.itl/plugins.toml) with `itl plugins list`, `check` and `explain`
or see [how to declare a plugin](core/engine/cli/README.md#see-which-plugins-a-repository-exposes).

**31 December · Direction.** Use `build/` for how this repository builds software. Make ordinary interfaces
[easy to find](#finding-an-interface) without registration. Keep the two provider pilots focused on
selection. Give users a [common view of an agent turn](#agent-turns-across-clients) independent of the launcher.

| ID | State | Depends on | Deliverable and evidence needed to close | Owner and latest evidence |
| --- | --- | --- | --- | --- |
| P1 | Done | — | Validate one catalog with [two harnesses and two review readers](#first-adoption). Explain named and project selections without loading providers. | `a390e9e85ae3` · run `db90b3ac685a4f7393def115194e89c0` · [resolver](core/engine/python/itl_plugins.py) and [its tests](core/engine/python/test_plugins.py) · [clean consumer](core/engine/cli/tests/adoption.rs) `plugins_are_explained_from_the_root_without_loading_a_provider` · [catalog check](factory/test_harness_plugins.py) · both launchers unchanged |
| P2 | Done | P1 | Resolve the [two review adapters](#p2-call-the-two-review-adapters) through the same API an outside consumer uses. Match both old readers, prove override provenance and replay with no dispatch. | `63f873eccbaa` · run `1d2d1f538d3c4979b7161ba91b608a87` · [`attach` and `replay`](core/engine/python/itl_plugins.py) · [host](projects/plugin_review.py) and [comparison](loops/test_plugin_review.py) · custom `word-review/v1` in the [clean consumer](core/engine/cli/tests/adoption.rs) · both launchers kept |
| P2.1 | Done | P2 | Separate [inspection, exact replay and comparison](#replaying-a-selection). Change the implementation behind an unchanged ID. A mismatch must yield a gap before any provider loads. | `d9b9d765a50d` and `f80ca2f128c2` · on the line via `df84452a3846` and `2a43e5bd8941` · run `2c9ec78e4409401980f21de79d27af81` · [`inspect`, `replay` and `compare`](core/engine/python/itl_plugins.py) · [tests](core/engine/python/test_plugins.py) `SavedCalls` · [host](projects/plugin_review.py) and [its tests](loops/test_plugin_review.py) · [how to use it](core/engine/cli/README.md#repeat-a-call-later) |
| P2.2 | Done | P2 | [Test the public contract](#distribution-check) with a third `loop-review/v1` reader outside the checkout. Run the same cases against all three readers. | `5350b2f247fc` and `f80ca2f128c2` · on the line via `df84452a3846` and `2a43e5bd8941` · run `2c9ec78e4409401980f21de79d27af81` · [cases](projects/review_cases.py) and [three readers](loops/test_review_contract.py) · [queue input](projects/queue-history.toml) of the Java adapter · [how to add a reader](loops/README.md#add-a-review-adapter) |
| P3 | Done | P1 | Compare [all five harness plans](#p3-plan-a-turn-without-starting-it) with current decisions, including offline refusals and model mappings. | `733d0bda6d39` · run `889379454f514ad1aec01742111654e9` · [plan](factory/clients/harness_plan.py) · [comparison](factory/test_harness_plan.py) over every client, model and effort, no difference · [replays](replays/harness-plans/) · no caller switched |
| P3.1 | Done | P3 | [Freeze the planning decision](#p3-plan-a-turn-without-starting-it). Change a model mapping and recover the original effective request and its basis. Identify the one rule to keep after parity. | `e57b9802752f` · run `7cbee80e241e4a2da27556b166c12afe` · LAB and la-r, `lab-q263` · [kept decision](factory/clients/harness_decision.py) and [its tests](factory/test_harness_decision.py) · [the rule to keep](factory/clients/harness_rule.py) `decide` · [replays](replays/harness-decisions/) · [how to use it](factory/clients/README.md#keep-a-plan) · no caller switched |
| P3.2 | Prepared | P3.1, P4 | Let [today's launcher](factory/clients/agent_client.py) and the [offline workers](factory/clients/managed_worker.py) ask [the one rule](factory/clients/harness_rule.py), and remove their own copy. Done when every request gives the same turn, refusal and exit as before, and the saved cases still agree without the second copy. | INK and in-r, `ink-q322` · no difference from the launcher before in 47,375 answers, with the words of each refusal and the command line of each client · [saved answers of that launcher](replays/harness-plans/made-up-launcher.json) · [tables](factory/clients/harness_policy.py) · next verify admission |
| P4.0 | Done | P3 | [Protect the first turn](#p4-rehearse-execution-separately) of a session in today's launcher. Kill the host before the client names its conversation. No second client may start, and an uncertain attempt is held until it is reconciled. | `e048a5dcb167`, `f5f0049ad95e` and `f80ca2f128c2` · on the line via `51403890ba77` and `2a43e5bd8941` · run `2c9ec78e4409401980f21de79d27af81` (killed-host test filtered in that quick run; `esc-f8b1e6b78ea04a8384a470a42ee2d3e3` keeps live confirmation open) · [every turn is protected](factory/clients/README.md#after-a-killed-host-or-a-damaged-binding) · [tests](llm-dlc/tools/test_agent_client.py) and [killed hosts](factory/test_harness_execution.py) |
| P4.1 | Done | P3 | Define [agent turn events](#agent-turns-across-clients) for ITL consumers. Have one independent reader explain two clients' attempts, tool outcomes, usage and gaps from offline fixtures. | `ae840073685d` · run `572d43453fbc41e192db8ec69b07eb74` · LAB and la-r, `lab-q264` · [events and reader](core/engine/python/turns.md) · [clean consumer](core/engine/cli/tests/adoption.rs) `an_exported_reader_explains_the_turns_of_two_clients_and_a_cut_trace_without_a_project` · [decoder of two streams](factory/clients/turn_events.py) · [replays](replays/agent-turns/) · nothing live records them yet |
| P4.2 | Done | P4.1 | Record these events from today's launcher, [beside what it records now](llm-dlc/tools/client_events.py). Cover Claude and the offline workers, a compaction that Codex keeps in its own log, and a missed end. Printed output and recorded costs stay the same. | `98c1147d093e` and `f463d5244ce9` · SPY and sp-r, Q304 · P4.1 landed as `ae840073685d` · [off, and how to turn it on](factory/clients/README.md#record-the-turns-of-a-launch) · [recorder](factory/clients/turn_recording.py) and [tests](factory/test_turn_recording.py) · [Claude's saved stream](replays/agent-turns/made-up-claude.json) · switching it on for a live client is the user's decision |
| P4 | Done | P4.0, P2.1, P3.1, P4.1 | [Rehearse execution](#p4-rehearse-execution-separately) with stand-ins. Interrupt before send, after possible delivery and after settlement. Prove continuity, one result per settled attempt and no duplicate launch. Live dispatch stays unchanged. | `f844fc87ba4e` · run `c4bf8fe656be4ea0b7f63812d6d66d4d` · LAB and la-r, `lab-q271` · first pass `88ea9c1645d1` and `9421239b8f53` · [ledger and rules](factory/clients/turn_ledger.py) · [adapter](factory/clients/harness_execution.py) · [interruptions on four stand-ins](factory/clients/harness_rehearsal.py) · [tests](factory/test_turn_ledger.py) · [replays](replays/turn-recovery/) · [what a turn proves](factory/clients/README.md#what-an-interrupted-turn-proves) · live launchers untouched |
| P4.3 | Done | P4.0 | Close the last gap of [the mark of an open turn](factory/clients/README.md#when-nobody-knows-if-a-client-runs) in today's launcher. It starts the client and then notes its process. If it was killed between the two, the mark named no client, so the next turn or `reconcile` took the client for ended and could start a second one. Done when a launcher that is killed there holds its session, for a first and a later turn, and the rehearsal covers it. | `a388e88dc296` · INK and in-r, `ink-q321` · the mark says `starting` until the process is noted · only a restart of the machine or a person's `reconcile --no-client-runs` settles it · [each step](llm-dlc/tools/test_agent_client.py) `test_a_launcher_killed_while_it_starts_the_client_holds_a_first_turn` and `_a_later_turn` · [killed launchers](factory/test_harness_execution.py) `test_a_launcher_killed_while_it_starts_the_client_never_leads_to_a_second_client` · four more cases in the [rehearsal](factory/clients/harness_rehearsal.py) |
| P4.4 | Prepared | P4.3 | Mark [a compaction](factory/clients/README.md#after-a-killed-host-or-a-damaged-binding) of Codex like a turn. `compact` started the app server on the bound conversation and left no mark, so a turn could start beside it, and after a killed launcher nobody saw whether the server still worked. Done when a turn, another compaction and `reconcile` refuse while one may run, a killed launcher leaves a mark, and the rehearsal covers it with the stand-in. | INK and in-r, `ink-q322` · a compaction that is stopped ends its server and its mark · [killed and stopped launchers](factory/test_harness_execution.py) `test_a_compaction_holds_the_conversation_if_its_launcher_is_killed_and_not_if_it_is_stopped` · three more cases in the [rehearsal](factory/clients/harness_rehearsal.py) · next verify admission |
| P4.5 | Ready | P4.4 | Let only one of two commands win that start in the same moment on [a bound conversation](factory/clients/agent_client.py). A later turn and a compaction check the binding and mark it in two steps, so both can pass the check before either has marked it. Only a first turn is made in one step. Found by reading the code and never observed. Done when the second of two such commands starts nothing and says so. | Unassigned · changes the launcher of live loops |
| T1 | Done | — | [Exact development pins, installer declarations and drift detection](factory/lint.md#how-the-development-baseline-works) for the [root manifest](toolchains.toml). | Factory tools · `471cab4ac02c` · [pin controls](replays/source-lint/made-up-pins.json) · run `72f1f022b9164f59a77c6da070849a20` · 30 matched |
| T2 | Done | T1 | [Install isolated versions](factory/lint.md#install-a-pinned-tool) of Ruff and Nextest. Preserve the original Ruff directory and Cargo fallback. | Factory tools · `fbd3e3d939bc` · [selection replay](replays/source-lint/made-up-install.json) · run `4f15dd23aa0144b6923270d5e634c385` · real Ruff wheel and synthetic Nextest archives |
| T3 | Done | T2 | [Plan and synchronize tool groups](factory/lint.md#synchronize-tool-groups) with pinned readiness inputs and explicit manual steps. | Factory tools · `9d85a0ffbd03` · run `2c9ec78e4409401980f21de79d27af81` (at `f80ca2f128c2`; `ab65b5ab6bc344a0862c47d30c9fb38e` did not cover `9d85a0ffbd03`'s final tree) · [decision replay](replays/source-lint/made-up-sync.json) · [Nextest verification](verification/jobs/2026/12/31/20261231-211122-check-factory-nextest-readiness-and-isol-4760ff65b315.json) held in [priorities.json](verification/priorities.json) without resolving readiness `9bcd05af26df` · gap: Nextest was never installed or checked from its real release, only with made-up archives |
| T4 | Done | T3 | [Preview upgrades and rollback](factory/lint.md#preview-an-upgrade-or-rollback) for managed pins without changing installations or requests. | Factory tools · `9b95286397cf` · [release comparison](replays/source-lint/made-up-upgrades.json) · run `fd15685535284ad3ab6e2687caff60ab` · both pin round trips are offline, independent of T3’s held release job |
| T5 | Done | T4, P1 | [Check plugin tools](factory/lint.md#check-a-plugins-tools) by ID, project binding or operation, with source digests and separate pin and machine evidence. | Factory tools · `83dcd524c8d6` · [compatibility replay](replays/source-lint/made-up-plugin-tools.json) · run `326822115d6e41e6b72e8114b60b3c5f` · 7 providers, optional Java queue reader unpinned |
| M1 | Done | — | [Prepare both layouts](#before-a-move) for `factory/` → `build/`. Extend [existing boundary checks](#build). Verify ignores, classification, admission, service handover and discovery in a disposable checkout. Closes with its six parts. | M1.1 to M1.6 done on the line (`b6ad1e2afd`, `7022dc7c6e96`, `d71458cdc176`) |
| M1.1 | Done | — | [Ignore rules](.gitignore) for both layouts and one [table of whole-folder moves](build/libs/layout.py). Every tracked file is as visible at its planned place, and private notes stay ignored there. | `de5a2f79c52f` · on the line since `b6ad1e2afd` · [comparison and controls](factory/test_layout.py) · 542 tracked files would have been ignored before |
| M1.2 | Done | M1.1 | [Restart lists](build/libs/own_code.py) of the queue, the job runner and the [writer service](factory/services/writer_service.py) cover both places. The code before a move and the code after it list the same files, as a handover requires. | `de5a2f79c52f` · on the line since `b6ad1e2afd` · [checks](factory/test_layout.py) · today's lists and digests unchanged |
| M1.3 | Done | M1.1 | [Admission](factory/landing/writer_checks.py), the [resolver](build/libs/dependencies.py) and [borders](factory/borders.py) find the checker, its rules and the area map at either place, and refuse two of them. A folder can move together with its own rule. | `de5a2f79c52f` · on the line since `b6ad1e2afd` · [a real writer over a move](factory/test_deprecation_writer.py) · [replay](replays/deprecations/made-up-folder-move.json) · answers on today's tree unchanged |
| M1.4 | Done | M1.2, M1.3 | [Rehearse a whole-folder move](factory/services/rehearse_move.py) in a disposable copy. It checks tracking, old names, borders, handover lists, admission of the move and the next admission, and lists what to edit by hand. | `de5a2f79c52f` · on the line since `b6ad1e2afd` · `factory/base`, `landing`, `clients` and `operational` pass since N1 · the tools before M1 fail the same rehearsal · `factory/commands` and `lib/tools` are not ready, see [before a move](#before-a-move) |
| M1.5 | Done | M1.3 | [Check ownership](#build) of Python modules in nested packages and of Rust crate dependencies and features, in both layouts. A new module that no area covers is reported. | `fa2586e74028` · on the line since `7022dc7c6e96` · [checks](factory/README.md#python-and-rust-boundaries) · [both layouts](factory/test_borders.py) · [replays](replays/build-boundaries/) · [forwarding](factory/README.md#rechecking-a-nested-move) (`4e240c2d9b7b`) · [Cargo checks](factory/README.md#rechecking-cargo-workspace-selection) |
| M1.6 | Done | M1.3 | [Restrict consequential operations](#build) to their designated production callers. Test a second direct caller inside an allowed area and a missing owner, and report dynamic calls. | `d71458cdc176` · MAT, Q262 · [writer and intake owners](build/libs/operation_callers.py) · [both layouts](factory/test_borders.py) · [caller replay](replays/build-boundaries/made-up-callers.json) · [limits](factory/README.md#python-and-rust-boundaries) · runtime checks unchanged |
| M3 | Done | M1.6 | Extend [the caller check](build/libs/operation_callers.py) to the [plain commit hook](factory/older/sync_commands/hook_commit.py) and [writer submission](factory/older/sync_commands/writer.py). Require the hook caller of `after_plain_commit` and the existing production callers of `submit`. Reject an extra peer and a missing caller in both layouts. | `139b34d9bed8` (merge of `c38fddf68500`) · SPY and sp-r, `spy-q289` · [one hook caller and five submitters](build/libs/operation_callers.py) · [both layouts](factory/test_borders.py) · [replay](replays/build-boundaries/made-up-submission.json) · exercises listed apart, campaign admission among them until it goes live · [limits](factory/README.md#python-and-rust-boundaries) · hooks and admission unchanged |
| N1 | Done | M1.4 | Free the import name `build` before the first move into `build/`. The [command](examples/tools/build.py) keeps its path, and its code is in [example_build.py](examples/tools/example_build.py). Imported as `build`, the command file becomes the package at the root and runs its `__init__.py`. Older code still reads and patches the names it knew. | `e49f61bf1300` and `b399862724ca` · on the line via `231fde77ea6c` · run `ef4fa983bf894920aede258b18ffed6b` · [both uses of the name in one process](examples/tools/test_build.py) · [no live tool takes it](factory/test_layout.py) |
| M2 | Done | M1 | [Find an interface](#finding-an-interface) from a path or command. Demonstrate a plain Python feature, a script target and a selectable adapter. Only the adapter needs catalog exposure. | `f8af78c463f3`, `9ae40b4b8248` and `b3154b4965a6` · MAT and ma-r, mat-q266 · [guide lookup](factory/README.md#find-a-supported-call) · [old paths](llm-dlc/regressions/esc-71b526edf4ac4bb182386f019492570b.json) · [checks](factory/test_interfaces.py) · [exports replay](replays/interfaces/) |
| C1 | Active | M1 | Move the [Rust workspace](#core) intact. Check the installed CLI, Python exports, release fixture and a minimal downstream crate without host or project dependencies. | Q268 · M1.6 landed as `d71458cdc176` · [rehearsal findings](#engine-move-checks) require readers first · C1.5 (`c2bb08d70954`) verifies the moved workspace before closing C1 |
| C1.1 | Done | M1 | [Rehearse the move](factory/README.md#rehearse-the-engine-move) on a pinned tree and on a proposed moving commit. Show which readers would lose coverage. | MAT · Q268 · [controls](factory/test_rehearse_engine.py) and [replay](replays/build-boundaries/made-up-engine.json) · on the line at `f046d5a1f15d` and `a8788af60a2a` |
| C1.2 | Done | C1.1 | Teach test inventory, tier selection, replay, evidence, lint and guide readers both layouts. Keep the paths in earlier records. | MAT and ma-r · Q297 · C1.1 on the line at `f046d5a1f15d` and `a8788af60a2a` · all three reader changes admitted (`10b682f74888`, `d4b458056e19`, `b3e8448cbf21`) |
| C1.2.1 | Done | C1.1 | Discover the Rust workspace in the selected tree. Compare the nine packages, inventory, tier selectors and recorded targets across a disposable move. Check a saved pre-move run and an edit only under the new root. Reject two manifests. | MAT and ma-r · Q297 · [discovery](lib/tools/rust_test_run.py) · [tests](build/checks/test_engine_paths.py) · [replay](replays/engine-tests/) · on the line at `10b682f74888` |
| C1.2.2 | Done | C1.2.1 | Prepare [source lint](lib/tools/source_lint.py), Ruff, toolchain dependencies, guide and retirement scans. Select one Rust workspace when either side of a rename changes. Compare pinned diagnostics, stale entries, broken links and the two-manifest refusal. | MAT and ma-r · Q309 · C1.2.1 on the line at `10b682f74888` · [lint controls](build/checks/test_source_lint.py) and [guide checks](llm-dlc/tools/test_retired.py) · [path rules](factory/lint.md) · on the line at `d4b458056e19` |
| C1.2.3 | Done | C1.2.1 | Prepare [replay code selection](lib/tools/replay.py) from both revisions, the Python test recorder, [record lookup](llm-dlc/regressions/README.md) with its guards and strategies, and callers that count parents in the tests, inbox lab, ledger tools and timeout oracle. Verify old and new recorded inputs, Python selectors and one recording per call in scratch. | SPY and sp-r · Q310 · C1.2.1 on the line at `10b682f74888` · [results](#engine-move-checks) · [tests](build/checks/test_engine_paths.py) and [replay](replays/engine-tests/made-up-places.json) · release fixture remains with C1.5 · on the line at `b3e8448cbf21` |
| C1.3 | Done | C1.1 | Teach host imports, bundle assembly and service source lists [both paths](#engine-move-checks). Verify restart decisions, old journal and revision reads, and the listener and follower on made-up inputs before and after the move. | Pair LAB and la-r, `lab-q298` · [rehearsal of the host](factory/services/rehearse_engine_host.py), part of `rehearse_move.py engine` · [tests](factory/test_engine_host.py) and [replay](replays/build-boundaries/made-up-engine-host.json) · today's bundle keeps its bytes, installed programs unchanged · landed as `be0a5a231bd8` in `e46153938433`, run `99e18626e5724b28933adf749c36b2a2` · `build/` paths are H1.3.2 |
| C1.4 | Done | C1.3 | Operator handover of the Pairs reader. Confirm the installed copy can load either tree and restore the old copy while the old layout still works. | Filip · [launcher handover](factory/operational/pairs.md#replace-the-installed-launcher) on 1 January at 16:12 UTC, checked by the watcher and main:18 · installed launcher matches the line at `f463d5244ce9` · old copy retained for rollback |
| C1.5 | Prepared | C1.2, C1.3, C1.4 | Move only `engine/` to `core/engine/` in one commit. Leave the [tried forward](factory/services/rehearse_engine_host.py) at each old Python name, keep the other old entry points and resolve [path edits](#engine-move-checks) with the release owner. Repeat the candidate rehearsal, downstream compile, CLI comparison, link checks and service checks. | MAT and ma-r · Q300 · landed on the line as `c2bb08d70954` · [candidate checks](#engine-move-checks) and [sparse update](engine/install.md) · verify integrated Rust checks before closing C1 |
| C2 | Waiting | C1, P2.1, P2.2 | Extract one reusable cycle decision. Match the [cycle replays](replays/cycles/) and the host with identical observations. Pass the [distribution check](#distribution-check). | Unassigned |
| B1 | Active | M1 | Separate authoring and [intake](#planning). Resume an interrupted admission across the move with the same approved bytes, artifact paths and digest. Prove one receipt per approved revision under amendment and duplicate delivery. | MAT · Q269 · preparation only · keep the watched inbox and every approved record in place |
| B1.1 | Done | M1 | Separate [authoring](factory/briefs/brief_authoring.py) from queue delivery. Read both accepted paths and rehearse a destination change while admission is pending. | `e9dc75b9cf1b` and `a5eaebdd766c` · MAT · [intake rehearsal](llm-dlc/tools/test_brief_intake.py), [Git checks](factory/test_brief_paths.py) and [replay](replays/brief-paths/made-up-move.json) |
| B1.2 | Done | B1.1 | Check remaining consumers in [both layouts](#planning). Compare job source selection, watcher checks, viewer disclosure and service refresh with a missing pin, duplicate name and a historical revision. | SPY and sp-r, spy-q305 · landed as `e03b710a78c6` (`dacd12202c`, `6c8404e901`) · [what each reader does](#planning) · [job source](jobs/brief_source.py), [watcher check](factory/services/watcher_gate_git.py), [viewer](llm-dlc/tools/viewer_export/readers.py) and [follower](factory/operational/local_inputs.py) · [replay](replays/brief-paths/made-up-readers.json) and [Git checks](factory/test_brief_paths.py) · old records, approval and publication rules unchanged · no switch |
| B1.3 | Active | B1.2 | Rehearse the planning code and data moves separately. Verify private file ignores, manual and automatic routing, stale previews, writer restart and rollback with a single watched inbox. | SPY and sp-r · Q311 · split by folder into B1.3.1 to B1.3.4 · retain public entry points and every committed input at its recorded path |
| B1.3.1 | Done | B1.2 | [Rehearse the three moves](factory/README.md#rehearse-the-planning-moves), each by itself: the code of `planning/briefs/`, the code of `planning/intake/`, and the data with the way back. Move nothing. | `c82adc6e30` (landed via `c4064e8388`) · SPY and sp-r · Q311 · [data rehearsal](factory/services/rehearse_planning.py) and [tests](factory/test_rehearse_planning.py) · [what it found](#planning) |
| B1.3.2 | Waiting | B1.3.1, H1.4 | Move only the definition code to `planning/briefs/`, four files of the [table](factory/base/layout.py). Leave the old names. Repeat its rehearsal on the line first. | Unassigned · rename its one known link in `factory/borders.py` in the same commit, or the next rehearsal stops there · done when the rehearsal passes on the moving commit's parent, both names load one module and the next admission is accepted |
| B1.3.3 | Waiting | B1.3.2 | Move only the intake code to `planning/intake/`, three files of the table. Leave the old names. | Unassigned · `factory/borders.py` names four of its links · done as B1.3.2 |
| B1.3.4 | Ready | B1.3.1 | Cut over the data: one commit for the watched inbox and the folder of new definitions, the drafts carried over in the same stop. Existing definitions and attachments stay. | Filip decides when · [steps and limits](#planning) · doesn't depend on B1.3.2 or B1.3.3 · done when a made-up draft was previewed from the new inbox, the old one is empty and the way back was rehearsed on that line |
| A1 | Active | M1, P2.1, P2.2 | Move Pelican and shared review support [one folder at a time](#projects). Keep project IDs and reproduce a saved comparison at each step. | MAT and ma-r, mat-q270 · close after A1.1 to A1.5. Records stay in place throughout. |
| A1.1 | Done | M1, P2.1, P2.2 | Move only the [Pelican reader](projects/pelican-swarm-benchmark/runs/pelican_runs.py) and declaration. Reproduce a saved cover comparison through both launchers and the public replay API. Reject changed code before import. | MAT and ma-r, mat-q270 · admitted as `7fd9e59f154d` and [comparison fix](llm-dlc/regressions/esc-5d6b0e548f094f768a0948c019df1dcd.json) `24297ef8d1e8` · [rehearsal](factory/services/rehearse_review.py) 15 checks · [pin checks](loops/test_plugin_review.py) and [offline case](replays/pelican-review/) in `94779e34978f4dd0808acfd01124ad70` · old launcher retained |
| A1.2 | Done | A1.1 | Move shared review modules and contracts from the root of `loops/` to `projects/`. Keep one identity for shared types, imports and old commands. Rehearse both projects and the independent reader. Reproduce calls saved before each move. | MAT and ma-r, mat-q303 · [rehearsal](#projects), [three readers](loops/test_review_contract.py) and [saved pins](loops/test_plugin_review.py) · Java still owns its launcher and queue input · landed as `bc3383121a79` |
| A1.3 | Prepared | A1.2 | Prepare Pelican callers for both layouts. Classify active source, study inputs and retained evidence. Check guide links, example and test discovery, lint, scripts and pinned jobs against an offline trial move. | LAB and la-r, `lab-q277` · [files and callers](#a13-what-moves-and-who-keeps-the-old-route) · [trial move](factory/services/rehearse_projects.py) |
| A1.4 | Prepared | A1.3 | Rehearse and move the active Pelican workflow only. Keep the old commands. Compare scripted decisions and review identities without a provider, and verify the previous layout still reads its inputs. | LAB and la-r, `lab-q277` · [moved files](projects/pelican-swarm-benchmark/README.md) · [rehearsal](#a13-what-moves-and-who-keeps-the-old-route) against the parent · studies, job records and results in place |
| A1.5 | Prepared | A1.4 | Rehearse and move [discovery](projects/discovery/README.md) separately. Keep old routes and match both project examples on offline fixtures. Check the saved comparisons again before releasing A2. | LAB and la-r, `lab-q277` · [rehearsal](#a13-what-moves-and-who-keeps-the-old-route) against the parent · the pinned packets stay |
| A2.1 | Done | — | [Give job types a small set of runner functions](#a21-what-a-job-type-gets-from-the-runner) in place of the whole pipeline module, in today's layout. A generic job must reach `commit-paths` with the verification adapter absent. | `b3c07315b742` · run `18a769cbed404c4b910e832399971069` · LAB and la-r, `lab-q265` · [contracts](jobs/workload_services.py) · [adapters and runner](jobs/test_workloads.py) · [a generic job without the adapter](jobs/test_formats.py) `WithoutTheVerificationAdapter` |
| A2 | Waiting | A1, A2.1, N1 | [Separate the runner](#projects) from Java. `jobs/` doesn't move whole, so name the files of each side in the [table](build/libs/layout.py) first. Run a generic job through collection, commit-path selection and reporting with the Java project, adapter and JDK absent. Check both job formats and historical lookup by ID. | Unassigned |
| A2.2 | Done | A2.1 | [Let the runner work without the Java project](#a22-the-runner-without-the-java-project), in today's layout. Name its modules in the table, and find its adapter at either place. | LAB and la-r, `lab-q277` · `cdb20e645379` · [the real commands without any Java file or JDK](jobs/test_runner_alone.py), with a generic job, a proof that waits and a receipt of the first format |
| A2.3 | Done | A2.2 | [Move the Java side of `jobs/`](#a23-the-java-side-moves-and-its-keys-stay) to `projects/java-proof-workflow/workloads/`. Keep the old commands and the keys of prepared tasks. | LAB and la-r, `lab-q277` · `951e578abadc` · [rehearsal](factory/services/rehearse_workloads.py) on the commit of the move · two modules and the profiles stay for A3 |
| A2.4 | Active | A2.3, H1.5 | [Prepare the runner for `build/jobs/`](#a24-what-the-runners-own-move-needs), then move it in a commit of its own. Keep the old commands, and let a running runner hand over. | LAB and la-r, `lab-q277` · `build/` is a package since H1.5 · installed services stay with the operator |
| A3 | Waiting | A2, A3.1 | Move the checker, examples and active Java workflow in separate slices. [Resolve the checker at the job revision](#paths-with-continuing-obligations). Preserve model bytes, case IDs, qualification and evidence links. | Unassigned |
| A3.1 | Done | M1.1 | [Resolve the checker at the job revision](#paths-with-continuing-obligations). The builder, its cache lookup and the evidence validator ask [one rule](llm-dlc/tools/checker_source.py), at the job's own commit. | `4c627249e2c9` and `b399862724ca` · on the line via `231fde77ea6c` · run `ef4fa983bf894920aede258b18ffed6b` · [every state a move can leave](llm-dlc/tools/test_checker_source.py) · today's trees and kept builds unchanged |
| H1 | Active | M1, N1 | Relocate checks, libraries and command adapters by capability. Compare `python3 factory` and `python3 build` help, selected tests, results and exit codes before switching defaults. | [Order and import decisions](#one-name-for-each-build-module) · M1.6 landed as `d71458cdc176`, N1 in `b399862724ca` · [shared helpers](build/libs/README.md) first |
| H1.1 | Done | M1 | [Adopt two existing Python checks](#build) as named script targets. Compare their plans and results with the current commands. Keep the five required preflight checks unchanged. | `4dfe072e8bf1` · Pair LAB and la-r, `lab-q267` · [`guides` and `retired`](factory/scripts.md#two-checks-of-the-files-here) · one [definition](lib/tools/script_targets.py) for both routes, and a [runner](factory/services/file_checks.py) that can't publish · [tests](factory/test_scripts.py) · [replay](replays/checkpoint-scripts/made-up-file-checks.json) |
| H1.2 | Done | M1, N1 | Choose the checkout root, command loader and check imports. Rehearse both import orders in [disposable copies](#one-name-for-each-build-module). Move nothing. | MAT · Q273 landed as `cfe6e0366a1e` · trial on `a8788af60a2a` compared 39 check modules and 133 command entries |
| H1.3 | Done | H1.2 | [Prepare readers](#readers-before-the-first-build-move) for both layouts. Rehearse the actual forwards, isolated copies, service handover and admission. Move nothing. | H1.3.1 to H1.3.5 done on the line (`16adf3b73d09`, `12c2ea26a87c`, `b8e6cb1581eb`, `6223c73e17fe`, `3d609942ae`); H1.3.6 remains Ready; keep startup independent of the new paths until H1.4 |
| H1.3.1 | Done | H1.2 | Prepare checkout imports, small test copies, root ownership and writer, queue and runner lists. [Rehearse the base move](factory/README.md#rehearse-the-base-move) with rules in place, a permitted import and a forbidden one. | `16adf3b73d09` · MAT and ma-r, Q299 · [startup checks](factory/test_build_bootstrap.py) · [entry points](replays/build-boundaries/made-up-bootstrap.json) |
| H1.3.2 | Done | H1.3.1 | Teach the [Pairs source reader](factory/services/pairs_unit.py) and [restart checks](factory/operational/revision.py) both layouts. Exercise the dispatcher and offline copies on stand-ins with only their existing approved sources. Check incomplete packages, restart and rollback. | Pair LAB and la-r, `lab-q306` · H1.3.1 on the line at `16adf3b73d09`, C1.3 at `be0a5a231bd8` · [tests](factory/test_service_places.py) · [replay](replays/build-boundaries/made-up-service-places.json) · [folder rehearsals](factory/README.md#rehearse-the-base-move) ask the services, the bundle and the offline worker · landed as `12c2ea26a87c`, run `97019ac0ec734560b87ce5eb468131a4` · nothing installed |
| H1.3.3 | Done | H1.3.1 | Teach reference detection both loader names and both adapter trees. Exercise selective and stale admission, the later rules move and a public repair and forbidden caller with each isolated checker. Keep unknown subtrees unowned. | `b8e6cb1581eb` · MAT and ma-r, Q307 · [both routes](factory/deprecation.md) · [isolated checks](factory/test_build_admission.py) · [replay](replays/deprecations/made-up-build-loaders.json) |
| H1.3.4 | Done | H1.3.2, H1.3.3 | Prepare the [tool readers](#readers-before-the-first-build-move) and repeat the [import trials](#one-name-for-each-build-module) with real launchers in scratch. Verify checkpoint and job recognition, lint, guides, retirements, test guards, historical selectors and replays. | Pair LAB and la-r, `lab-q308` · [rehearsal](factory/README.md#rehearse-the-checks-move) with real launchers · [tests](build/checks/test_moved_checks.py) · replays of [places](replays/engine-tests/made-up-checks.json) and [test commands](replays/engine-tests/made-up-test-commands.json) · one recorder in a test and in its child, the five preflight actions unchanged · commands stay with H1.7 · landed as `6223c73e17fe`, run `dc2eb767cead4eca8fb3aa44bec2fe05` |
| H1.3.5 | Done | H1.3.4 | Read a run from before a move of its test. From a checkout after the move the [guard check](lib/tools/guard_evidence.py) and the [named tests](lib/tools/named_tests.py) accept the earlier place only with the same bytes, tier and packages, and keep every present refusal. | `2778591b0d` (landed via `3d609942ae`) · Pair LAB and la-r, `lab-q312` · [tests](build/checks/test_named_tests.py) · a trial move of two folders with real runs, and saved runs from before the [engine move](#engine-move-checks) read after it · a test that the moving commit edits stays refused, so read that one from a checkout of its own revision |
| H1.3.6 | Ready | H1.3.5 | Compare two runs across a move. `python3 factory test failures` and `test added` ([reader](lib/tools/failed_again.py)) join the cases of two runs by path and full name. A test that moved between them counts as left out of one and as new in the other, and its known failure as newly exercised. Join it by its [places](lib/tools/run_evidence.py) and class, and keep two tests with one name in different files apart. | Unassigned · useful before H1.6, no move depends on it · until then ask each run by itself with `test named` or `test handoff` |
| H1.4 | Done | H1.3 | Confirm installed readers can start from either layout. Exercise the same source selection on stand-ins and retain a way back. | Filip · C1.4 replacement serves H1.4 too · installed launcher matches the line at `c77530f76e31` (SHA-256 starts `3917581d6e43`) · rollback copy retained |
| H1.5 | Done | H1.4 | Move only [factory/base](factory/base/) to `build/libs/`. Add the path initializer. Preserve public aliases, restrict internal imports and keep rules at their current paths. Verify isolated admission of this move and the next change. | MAT and ma-r · Q274 · `8e49e9282b5b` · [rehearsal](factory/README.md#rehearse-the-base-move) checks both isolated checkers, repair, refusal, import order, service inputs and admission |
| H1.6 | Done | H1.5, H1.1, H1.3.5 | Move only [lib/tools](lib/tools/) to `build/checks/`. Keep script entry points and [one module per check](#one-name-for-each-build-module). | MAT and ma-r · Q275 · [checks](build/checks/) and [rehearsal](factory/README.md#rehearse-the-checks-move) · [judging tools](llm-dlc/tools/promotion.py) include both paths |
| H1.7 | Ready | H1.6 | Prepare command support in `build/commands/`. Give the [runner](factory/run.py), [loader](factory/areas.py), [words](factory/words.py) and [call recorder](factory/calls.py) one implementation each and retain their old imports. Keep the adapters in place. | MAT and ma-r · Q301 · verify one table, one call record and unchanged help through Factory |
| H1.8 | Waiting | H1.7 | Move only [factory/commands](factory/commands/) into the prepared `build/commands/`. Compare [both entry points](#one-name-for-each-build-module) before a default changes. | Unassigned · retain `python3 factory` and the standalone dispatcher |
| H1.9 | Waiting | H1.8 | Move only [factory/deprecations](factory/deprecations/) to `build/checks/deprecations/`. Compare policy digests, findings and coverage on both sides of the move. | Unassigned · require exactly one rules folder and verify the next admission before closing H1 |
| H2 | Waiting | H1, B1, C2, A2, P4 | Finish moving agent execution, integration, publication and observations. Exercise restart, replay and recovery with one writer. | Unassigned |
| R1 | Waiting | A3, H2, M2, H1.1 | Account for remaining callers. Retire obsolete paths individually. Verify [historical references](#paths-with-continuing-obligations) after removing a forwarder and record any permanent compatibility routes. | Unassigned |

### Leave a usable handoff

1. Check the current line, the assignment and existing work before taking a row. **Ready** means prerequisites
   are met. **Waiting** means a predecessor is still open. An assignment supplies ownership. Use **Active**
   with a stable brief, pair or work reference. Split a large row into numbered children before parallel work.
2. Record the source, destination, exported interface, consumers, data that must stay put and the comparison
   that would expose a regression. Use the [move checklist](#before-a-move). Link the owning report for long lists.
3. Update the row with the change. Use **Blocked** with the reason, next action and decision owner, or
   **Prepared** with the evidence and pending check. A private preparation still awaits admission.
4. In a subsequent update, mark **Done** after verifying the accepted revision and the row's checks.
   Record the revision, evidence or run IDs, preserved aliases and remaining gaps. Reopen a failed or
   reverted slice. Update newly unblocked rows. Keep old IDs stable and let Git retain superseded notes.

For example, a handoff can read `P1.1 | Prepared | owner <brief> | <revision or submission> |
<report and checks> | both launchers retained | next verify admission`. Keep sensitive inputs, inbox
content, transcripts and local machine settings out of this file.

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
| `core/engine/` | Move [the Cargo workspace](core/engine/Cargo.toml) together. Export the execution loop and typed rules, with optional journal, graph, series, analysis and delivery features. | Rust toolchain and declared crates. Keep the minimal feature set independent of the host, providers, planning and projects. |
| `core/engine/{standard,work,local,adapters,bridge,cli,python,swarm,sha}/` | Preserve crate names, the [installed CLI](core/engine/cli/README.md), exported clients and optional bindings. Keep the relative workspace layout initially. | Distinguish build dependencies from runtime Git, jj, filesystem, Python and provider requirements. Declare each on the adapter that uses it. |
| `core/orchestration/` | Version the policy inputs, decisions and effect requests. Try [cycle_decision.decide](factory/briefs/cycle_decision.py) first. Expose contract validation and selection as library calls. | Engine interfaces as needed. Supply clocks, settings and observations as data. No workspace, provider, queue or subprocess access while deciding. |

Review [timeout](core/engine/src/timeout.rs) and [turns](core/engine/src/turns.rs) individually. They currently ship
under the engine's `factory` feature. Keep the [Python timeout comparison](core/engine/timeout_oracle.py)
with the host. Extract the reusable rule only after its inputs and behavior can be tested separately.
The host continues to own thresholds, operator choices and actual dispatch.

#### Engine move checks

**C1.5.** The [rehearsal](factory/README.md#rehearse-the-engine-move) checks the moving commit against
its first parent. The draft kept all 347 files, the workspace metadata, lock and client bytes. All 19 old
Python names load the moved modules. Six also start programs. A scratch CLI exported nine clients matching
the source. Installed `804ed2845e2e` exported seven matching its own source. It predates the plugins and
turns exports and has older inference code. The minimal downstream crate compiled offline with only
`itl-engine` and `itl-sha`. A sparse checkout selecting `engine` retains the [update commands](engine/install.md).
Selecting `core/engine` brings in the new workspace and CLI. Existing ignored build outputs stay in place.

The Java receipt inventory changes only the path and digest of [the reader](core/engine/python/review_order.py).
The examples in `.itl` still name the paths in the revisions they measured. H1.3.5 restores receipt lookup for unchanged tests. The release owner approved only the path adjustments and sparse update instructions.
The release test was not run. Its README retains the old command spelling. The current script lives
[here](core/engine/release-test/release_test.py). Revert the move as a unit to restore the previous routes.

**C1.2.1.** On `b8e6cb1581eb` the new readers found nine packages, 23 expected Cargo targets and
473 Rust tests in each disposable tree. Removing only the workspace prefix for comparison gave the
same binary and case names, source inventory and four tier plans. After the [registration](llm-dlc/regressions/esc-d10e7a8398374dc0b37dfe9723674a6e.json)
and [native discovery](llm-dlc/regressions/esc-462a1f6ddf9243d5bd85b129f1beabe2.json) fixes in `72b64f092288`,
the Rust walker and Python inventory agreed on all 230 engine source files in both trees.
An edit to `core/engine/cli/src/main.rs`
alone selected the relocated workspace. The [inventory reader](lib/README.md#check-the-inventory)
keeps each path as recorded. C1.5 repeats the include and release checks below.

**C1.2.3.** On a disposable move of `e03b710a78c6` with the readers of this row, all 533 links of regression
records to tests and all 167 strategies resolved in both trees, with the records unchanged. The earlier readers
lost 18 links there. `replay.py run --code` asked the saved cases of both trees. In a made-up pair of revisions
five adapters had [answered from the working tree](llm-dlc/regressions/esc-e8c1bcb159344a5a8c9cd2f7d1d328d7.json), and now the runner refuses that.
One call of a client was recorded once, under `core/engine/python/`, whichever name imported it. A recording from before the
move runs its tests again, and one from after it doesn't. The engine's Python tests and tools import at both
places. Two files stay with C1.5. `engine/release-test/test_release_test.py` belongs to the release fixture.
`review_order.py` counts parents when started as a program, and the [receipt inventory](.itl/projects/java/python/project_receipts.py)
holds its path and bytes. The move changes that inventory's digest in [`project.toml`](.itl/project.toml) and its
fixture together. C1.5 checks the resulting inventory. `test_writer_receipts.py` notices the difference.

On `d71458cdc176` the [unedited rehearsal](factory/README.md#rehearse-the-engine-move) keeps all 341 files
visible, with identical Cargo metadata and feature edges. Three checks fail. Discovery goes from nine crates
to none. [The collaboration fixture](core/engine/cli/tests/agents/collaboration.rs) then counted four parents
to reach [the event declarations](.itl/events/pairs.toml), one short. The [release fixture](core/engine/release-test/release_test.py)
named `engine/install.md` and the old sparse checkout at lines 27 and 240. Its
[offline test](core/engine/release-test/test_release_test.py) counted parents at line 16.
The [install page](core/engine/install.md) selected `engine` and installed from `engine/cli`. The live release test remains a separate decision.

- **Consumer check.** A scratch CLI built offline from the relocated files exported all eight Python clients
  byte for byte. Installed `804ed2845e2e` agreed on six. It lacked the plugins export and its inference
  module matched its own revision. Both differences predate the move. A fresh downstream crate using
  `itl_engine::Event` with default features disabled compiled offline with only the engine and its local
  SHA crate. Compare each executable with its own sources again at C1.5.
- **Test and history readers.** Check [selection](lib/tools/test_costs.py), [inventory](lib/tools/cost_inventory.py),
  [landing observations](factory/rules/landings.py), [recorded inputs](lib/tools/replay.py), guard selectors,
  the Rust linter, `ruff.toml`, `toolchains.toml` and the guide and retirement globs. Keep original paths on
  stored records and select by the revision being read. Check imports that count parents in the Python tests,
  inbox lab, ledger tools and timeout oracle.
- **Service inputs.** [Pairs](factory/services/pairs_unit.py) copies regular blobs from the writer line, now
  from both places. So do the [restart comparisons](factory/operational/revision.py), the
  [saved reading](factory/operational/pairs_checkpoint.py) of a journal, the [bundle](factory/dispatch_bundle.py),
  the [worker check](llm-dlc/tools/managed_recording.py), the [review host](projects/plugin_review.py) and its rehearsal.
  Every import uses the old name, so these readers require it. If it forwards to missing code, the follower asks for
  a restart and the bundle is not made. Retiring the old names at R1 has to change the imports and this rule together.
- **Old Python names.** Host imports stay as they are and go through a forward. The forward that other tool
  folders use is not enough. It needs the checkout on the import path. A tool has that only once it has imported
  `factory` through the [shims](jobs/factory/__init__.py), and `project_plan.py` hasn't at that point. It takes the
  failed import for a checkout without a recorder and goes on unrecorded, without a word. `job_events` and
  `native_events` fail as the first import of a process. The [engine's forward](factory/services/rehearse_engine_host.py) finds the
  checkout itself. The basic forward serves imports only. C1.5 also runs the moved script at the old commands for `itl_turns.py`, `itl_inference.py`, `review_order.py`, `word_count.py` and the two `check_` files.
- **Ignored files.** Exercise both clean workspaces and ones with ignored `engine/target` and Python caches.
  Never discard those files to make a link fit.

### Build

| Destination | Current source and public interface | Dependencies and limits |
| --- | --- | --- |
| `build/libs/` | [Base helpers](build/libs/) and shared Git, filesystem, locking and process readers in `llm-dlc/tools/`. Export named capabilities such as pinned tree reads. | Standard library, Git or OS interfaces as declared. Keep landing refs with landing and brief parsing with planning. |
| `build/orchestration/{queue,runs}/` | Queue, conductor, settings, single-run and recovery code in [factory/briefs](factory/briefs/). Accept reviewed work, expose status and coordinate execution. | Core policies, host job and landing APIs, private queue state, jj workspaces and explicit execution permissions. |
| `build/orchestration/{clients,pairs,campaigns}/` | [Clients](factory/clients/), dispatch and campaign code in `factory/{rules,services,contracts}/`. Expose client capabilities, assignments and handoffs. | Client binaries, shared journal, permission and delivery checks. Keep agent mailboxes here and simulations isolated from live delivery. |
| `build/jobs/` | Generic [pipeline](jobs/README.md), lifecycle, scheduling, records, sandbox, schemas, [layout](verification/layout.py) and [capture](verification/capture.py). Submit, inspect and collect by job ID. | Resource controls, storage, trusted execution and workload contracts. Keep Java interpretation behind the workload interface. |
| `build/landing/` | [Commit writer](factory/landing/), admission checks and writer service. Preview, submit and read receipts. | Git, jj, scope, custody, disclosure and check APIs. One canonical line owns admission. |
| `build/publication/` | Redaction, archive, transfer, release and viewer tools under [llm-dlc](llm-dlc/README.md). Expose independent review, custody and disclosure operations. | Private stores and authorized destinations. Preserve the [publication guard](llm-dlc/publication-guard.md) and existing approval paths. |
| `build/observability/` | [Operational views](factory/operational/README.md), ITL observers and [launch attribution](core/engine/python/factory_launch.py). Expose projections and recorded evidence. | Read verified ledgers and receipts. Keep projected state separate from execution authority. |
| `build/checks/` | [Test selection](lib/tools/test_costs.py), inventory, guards and replay under `lib/tools/`, [borders](factory/borders.py), deprecation and retirement. Expose checks with scope, gaps and verdicts. | Git, jj, test runners and pinned policy. Move inventory generators, Rust tier lint, case selection and historical selector readers together. |
| `build/commands/` | [Factory commands](factory/commands/), [CLI runner](factory/run.py) and maintained launchers from `factory/older/` and `llm-dlc/tools/`. Parse arguments, select providers and render results. | Public component APIs. Keep `python3 factory` as a thin compatibility route to `python3 build` during the transition. Route substantive logic to its owner. |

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
[declaration order](factory/commands/__init__.py), including `dispatch` immediately before `pairs`.
Have the catalogue order the existing table in place by declaring module, keeping definition
order within each module. Importing an adapter early must not reorder help. Keep duplicate
command rejection. The [standalone dispatcher](factory/dispatch_bundle.py) must still load only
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
The three private modules have no old imports. The [visibility rule](factory/deprecations/deprecation-internals.json)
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
  [offline sources](factory/clients/offline_policy.py) and the isolated dispatcher bundle.
  Require a complete local package before handing off. Do not broaden an
  approved source list or change an installed program as part of a move. Since H1.3.2 the bundle and
  the [offline worker](factory/clients/managed_worker.py) follow a forward from an approved file to its one
  planned place, and refuse when that is missing. Nothing beside it comes along.
- **Services.** The [Pairs loader](factory/services/pairs_unit.py) reads today's folders and every place that
  the [table](build/libs/layout.py) gives their files, except the two project folders with applications and evidence.
  It refuses an old name without its code. The [restart checks](factory/operational/revision.py) watch both places of a folder that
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
  [list of places](lib/tools/run_evidence.py) leads guards, claims, lessons, recorded times, measurements and exceptions to a test at
  either place, and a commit that only moves a test doesn't count as an edit of it. Lint, guides and retirements read both places.
  On failure restore the preceding layout before retiring any route. Preserve the installed
  dual reader until the previous sources and imports have been verified again.

### Projects

| Destination | Current source and public interface | Dependencies and limits |
| --- | --- | --- |
| `projects/java-proof-workflow/jvmcontract/` | [Verifier](lib/README.md), manifests, sources, models, solvers, Lean, Python bindings, benchmarks, verifier tests and checker tools. Preserve the crate and binary names. | Rust and declared model or solver inputs. Document which operations actually require a JDK, JBMC or another external tool. |
| `projects/java-proof-workflow/examples/` | [Numbered catalog](examples/README.md), generators, schemas, controls and qualification. Find, validate and reproduce by case ID. | Checker and case-specific tools. Preserve pinned evidence and recorded input identities. |
| `projects/java-proof-workflow/verification/` | Java case data in `verification/projects/`, campaigns, case readers, findings and review logic from `llm-dlc/tools/`. Expose claims and verdict evidence. | Pinned upstream revisions, case data and job receipts. Preserve historical readers before changing any output destination. |
| `projects/java-proof-workflow/workflow/` | [Java loop](loops/java-formal-verification/README.md), Java rules and the domain part of [project registration](factory/briefs/project_register.py). Expose review and registration over verified setup and run IDs. | Public clients, project evidence and job contracts. Keep queue ownership with the host. |
| `projects/java-proof-workflow/workloads/` | [Verification adapter](projects/java-proof-workflow/workloads/verification.py), Java profiles, classpaths and case setup logic. Declare tool requirements, preparation and interpretation of step evidence. | Narrow runner API and task-specific JDK, build and checker tools. The runner controls limits, permissions and receipt collection. |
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
Restore it and check both formats. Preserve the host checks for [resolution](jobs/workloads/resolution.py)
and [release rehearsal](jobs/workloads/release_rehearsal.py).

#### A2.1: what a job type gets from the runner

Until A2.1 [`workload()`](jobs/pipeline.py) handed every adapter the whole pipeline module, and its calls handed over the whole runner.
Now an adapter sees [two contracts](jobs/workload_services.py), and a test compares them with what the adapters use.

| Contract | What it holds |
| --- | --- |
| `services`, set at loading | Eight readers: a log's lines, the count of signals, a tool's first line, a command on the runner's path, Git, the checkout, the generic adapter, a readiness receipt |
| `host`, for one job | The state folder and the memory of a build. For a job that has started: run a command before the steps, let the steps read a path. For a resolution job: the permission to fetch |

- **With the runner now:** the permission to fetch, the limits of a build before the steps, and every host check of a
  [release rehearsal](jobs/workloads/release_rehearsal.py). That adapter only says which job is one and which command it becomes.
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
- The tests of the moved modules stay beside the runner's tests, whose fixtures they share. They move with A2.4.
- The adapter left no old name. The runner finds it, and nothing else loaded it by its path.
- **A copy that takes `jobs/` needs the project's folder too.** Three copies lacked it: the metrics pages, the workflow replay and the rehearsals
  of the folders still to move. [A test](factory/test_service_places.py) compares four such lists with the old names.

#### A2.4: what the runner's own move needs

A trial in a throwaway copy of `8283a08604f1` moved the 60 modules of the runner to `build/jobs/` and left ordinary old names. 14 of them no longer
loaded, and five more loaded twice when the new name came first. So prepare these readers in today's layout first, as H1.3 did for the checks:

- **The checkout.** Thirteen modules count the folders above them to find it, the engine's client or the tools.
- **One identity.** [`pipeline`](jobs/pipeline.py) loads its parts by path under names of their own, and the same files are also imported by bare name.
  [`attempts`](jobs/attempts.py), [`batch`](jobs/batch.py), [`evidence`](jobs/evidence.py) and [`readiness`](jobs/readiness.py) put their own folder on the search path. An old name that is loaded by path
  gives an empty module, which [`verification/pipeline.py`](verification/pipeline.py) and [`sync.py`](factory/older/sync.py) would meet.
- **Lists of exact files.** The [follower](factory/operational/revision.py) names 22 modules of `jobs/`, and its `PLACES` needs them.
- **Services.** The units in `jobs/systemd/` start old names, which stay. The installed copy and its services change only when the operator installs again.

### Planning

| Destination | Current source and public interface | Dependencies and limits |
| --- | --- | --- |
| `planning/{inbox,accepted,artifacts,templates}/` | [Briefs](briefs/README.md), preferences and [authoring guidance](llm-dlc/loops/product-planning-handoff-v2.md). Expose reviewed definitions and artifact references. | Manual and automatic intake retain distinct meanings. Ignore private notes and pending attachments. Keep one watched inbox during cutover. |
| `planning/briefs/` | [Record reader](build/libs/brief_record.py) and definition parsing, validation, rendering and amendments from [durable briefs](factory/briefs/durable_brief.py). | Text, versioned schemas and digests. Separate parsing from client launch, queue mutation and delivery. |
| `planning/intake/` | Split [inbox](factory/briefs/brief_inbox.py), [preview](factory/briefs/brief_intake.py) and [delivery](factory/briefs/intake_delivery.py). Hand off the reviewed revision, settings, digest and attachment references. | The host rechecks the approved inputs and admits once under queue ownership. Execution prompts belong to the host or project. |

**B1 · Preserve approval.** The [artifact path](factory/briefs/brief_artifacts.py) appears in both
settings and the body covered by the [definition digest](factory/briefs/durable_brief.py). Keep
existing approved artifacts at their recorded paths. Use the new root for new definitions after
cutover. Teach [historical reads](factory/briefs/brief_read.py), [queue snapshots](factory/briefs/brief_queue.py)
and [merge checks](factory/landing/writer_workspace.py) both layouts first. Check conflicting edits to
the same brief across roots. Refuse a missing pinned file even if a namesake exists under the other root.

**Q269 rehearsal.** The [authoring reader](factory/briefs/brief_authoring.py) consumes draft
directives and builds a durable definition from the supplied settings, placement and artifact
inventory. Intake still owns reading attachments, previewing the queue and requesting confirmation.
The [host](factory/briefs/intake_delivery.py) retains the locks, staging, commit, verification and
receipt. New definitions still use `briefs/accepted`. No second inbox, switch or live data move.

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
| [Viewer refresh](llm-dlc/tools/viewer_invalidations.py) and the [follower](factory/operational/local_inputs.py) | A change is noticed | The removal is noticed | Both are noticed |
| [Watcher check](factory/services/watcher_gate_git.py) | An overlap needs judgment | Needs judgment | Any touched copy is outside the paths of the pilot |
| [Java reports](loops/java-formal-verification/runs/java_runs.py) | Named as a hint | No hint | Both are hints |

The follower's [restart list](factory/operational/revision.py), the viewer's reader digest, the [linter's records](lib/tools/source_lint.py)
and the [guide scan](factory/older/doc_links.py) know both places too. The [event demo](factory/older/event_demo.py) submits to
the one watched inbox and compares the admission with its receipt. Historical jobs and saved checks keep the paths and revisions
they name. [Isolated copies](factory/copies.py) take code and no briefs.

**B1.3 · Three separate moves.** The [rehearsal](factory/README.md#rehearse-the-planning-moves) tries each one in disposable copies.

| Move | What goes | What it still uses |
| --- | --- | --- |
| `planning/briefs/` | `durable_brief`, `brief_authoring`, `brief_artifacts`, `brief_read` | The queue's settings, run records, the change log, and the check of client, model and effort in `agent_client` |
| `planning/intake/` | `brief_inbox`, `brief_intake`, `intake_delivery` | The queue's state and order, early setup, runs and the writer's workspace |
| The data | The watched inbox and the folder of new definitions, two lines of code | Nothing of an admitted brief. Its queue entry pins every path |

Both code moves keep the area of each module, so they can come before the code is freed from the queue. Separating
parsing from the client launch and the queue remains a task of its own. The [record reader](factory/base/brief_record.py) goes to `build/libs/` with
the rest of `factory/base`, because the runner reads it too.

**The cutover of the data.** These steps come from the rehearsal. They are for the operator, and nobody has taken them on the real inbox.

1. Change `INBOX` and `ACCEPTED` in one commit. With only the inbox changed, a draft that was carried over keeps its old preview.
   In the same commit let [`add`](factory/briefs/brief_queue.py) refuse a file from either inbox. Today it knows only the watched one.
2. Once the new code is there, carry every draft over in the same stop, with its note and its attachments. Look for a name that is in
   both inboxes first, and compare the two before anything moves. A draft left behind or dropped there later is watched by nobody,
   and no message says so. Git ignores both inboxes.
3. Preview each draft again. Earlier previews are stale. A manual draft is named once more.
4. Let a wait that was already running end. It still looks at the old, empty inbox. It can't admit anything from there.
5. Resume an admission that was cut off by its queue name. It ends at the place that was approved, under either version of the code.

The way back is the same with the folders exchanged. What was admitted in between stays under `planning/` and can still be amended.
[Maintenance](factory/services/writer_service.py) takes over each version of the code once. If nothing else has landed since, the way back is a version that it
has had already. It then pauses and reports `restart-limit` until the operator starts it afresh.
Accepted definitions and attachments never move.

Three things change with the data. Lint refuses a setting for a folder that doesn't exist, so [ruff.toml](ruff.toml) gets the new folders then.
The skills describe where drafts go. The [intake guide](briefs/README.md) has to keep its path and its headings, or leave a short page
with them, because `CLAUDE.md` links to two of them and its edit stays with Filip. The rehearsal prints the other files that name the old places.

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

**A3 · Resolve by revision.** Give the [builder](projects/java-proof-workflow/workloads/verification.py) and
[evidence validator](llm-dlc/tools/project_first_evidence.py) one rule for locating the checker in the
job's source commit. Each verifies the tree at that revision. Use it for cache lookup, build inputs
and the existing `libTree` receipt. Test a pre-move job on the new runner, a new job, an old shim,
two conflicting checker roots and a warm cache with a changed tree. Refuse ambiguity.

A3.1 is this rule. A folder counts by a `Cargo.toml` that is a real file and names the crate `jvmcontract`. The move leaves
no manifest at `lib/`. Cargo refuses one that only points to a crate outside its folder, and the
[crate check](factory/rust_borders.py) allows one place. The rule covers what reads the checker at a job's commit. The tools that build or test it in the working copy
still name `lib/`, among them [the example runner](examples/tools/example_build.py), [its task runtime](examples/tools/targets/runtime.py),
[test selection](lib/tools/cost_inventory.py) and [the Rust test run](lib/tools/rust_test_run.py). The slice that moves the checker
has to teach them. The validator's own version changes with the rule, and [older plans](llm-dlc/tools/pinned_first_evidence.py)
still open with theirs.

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
[queue settings with recorded origins](factory/briefs/queue_settings.py). Keep their current semantics through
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
manifest = "factory/clients/codex/component.toml"

[providers."harness.pi"]
manifest = "factory/clients/pi/component.toml"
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
[agent_client.plan](factory/clients/agent_client.py) and [managed_worker.plan](factory/clients/managed_worker.py)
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
Check [durable brief validation](factory/briefs/durable_brief.py), [queue settings](factory/briefs/queue_settings.py),
[review selection](factory/briefs/run_record.py) and [run startup](factory/briefs/single_run.py) against
the same requests. Include unknown clients, unmapped models, conflicting settings and stored bindings.
Save representative inputs and expected decisions as replays. Resolve each difference before switching callers. No live calls are needed.

**P3.1** retains the resolved selection, mapping and policy identities, requested capabilities,
effective request and reasons alongside the host's decision. Preserve the existing CLI response.
Test a later mapping change against the frozen decision. All five manifests currently name
[one planner](factory/clients/harness_plan.py). One decision function serves both paths since P3.2, and the saved
cases are the independent expectations. New model aliases and effort settings belong in policy data.

The rule to keep is [`harness_rule.decide`](factory/clients/harness_rule.py). It works from the request and a policy
alone and imports nothing of this repository, so the launcher can ask it without a cycle and a
[kept decision](factory/clients/README.md#keep-a-plan) can be worked out again. P3.2 removed the copies in `agent_client.py`,
`agy_client.py` and `managed_worker.py`. The tables stay where the operator edits them, and
[harness_policy.py](factory/clients/harness_policy.py) gives them to the rule without loading the catalog.

### Agent turns across clients

**P4.1 · Product contract.** A reader using only ITL should be able to answer which attempt ran,
which tools completed, what it cost and what remains unknown across different agent clients.
Build on [existing events](core/engine/python/events.md) and [attempt attribution](llm-dlc/tools/client_events.py).
Put the reusable event definitions and examples in core. Keep native decoding, launch and recovery
in the host. Preserve [Claude-compatible output](factory/clients/agent_client.py) for existing callers.

Use versioned events for attempt reservation, launch, session binding or resume, message progress,
tool start and outcome, compaction, cancellation, usage and settlement. Correlate attempts, turns
and tool calls. Distinguish per-turn usage from cumulative counters, missing data from zero and
last output from a confirmed end. Carry permitted evidence references and mark partial coverage.

Give a clean consumer equivalent offline traces from two clients and a truncated trace. With no
provider packages or catalog it must recover the same supported facts, identify the interrupted
attempt and avoid double counting after resume. Keep the original client identity visible.

P4.1 has the [definitions, the reader and traces of two clients](core/engine/python/turns.md) in core and the
[decoding](factory/clients/turn_events.py) in the host. It starts from kept streams.

P4.2 [records them from a launch](factory/clients/README.md#record-the-turns-of-a-launch), for each client that the operator names,
and nobody does yet. The launcher writes the end of an attempt down before it tells the journal, so a later turn can
complete an attempt that the journal or its host lost. Claude Code's own running cost isn't used. The loop's
[figure for the turn](factory/briefs/session_costs.py) is, since a killed turn may be missing in the other.

For [session history](session-restructure.md#work-log), compare named operations in native records
and hook reports alongside P4.2. Only the launcher can attest to reservation and settlement.

### P4 Rehearse execution separately

Split the stateful operations from planning. Exercise instruction verification, fresh launch, resume,
compaction, cancellation and recovery through explicit capabilities using [stand-ins](factory/clients/README.md#exercise-the-four-queue-roles-offline).
Preserve the difference between source checks and rendered instructions. Start with the existing
[role fixtures](factory/harness_roles.py), [continuity tests](llm-dlc/tools/test_client_continuity.py)
and [turn tests](llm-dlc/tools/test_agent_client.py). Verify missing and changed bindings, partial streams,
one closing result, usage attribution, interrupted completion and recovery without a duplicate launch.
A missing resume capability must never start a new conversation.

Record fresh, resume or reconcile intent before handing off a turn. Extend the
[offline reconciliation rules](factory/clients/managed_worker.py) to both launch routes. Interrupt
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

**P4** now has one [ledger for both launch routes](factory/clients/turn_ledger.py), in the rehearsal alone. A turn is
written down with its frozen plan before it is handed over, and its launcher holds the session's lock. What the launcher
left then says whether the turn was never sent, has ended or is uncertain. Only a proven unsent turn is sent again, a
finished one gives its answer once, and an uncertain one is held. Run
`python3 -m factory.clients.harness_rehearsal` to interrupt all four stand-ins and count launches, endings and tokens.

**What stays in the catalog.** Nobody selects between implementations of starting, resuming, inspecting, compacting or
recovering a turn, or of reading its stream. Keep these as ordinary functions of the
[rehearsal adapter](factory/clients/harness_execution.py) with their tests. The clients differ there. Antigravity has no
command for compaction, only the offline workers can tell how a missed turn ended, and the shell loop starts the turns of
Claude Code. Until a consumer needs to choose one of them, only `harness-plan/v1` is in the catalog.

### Other extension points

These are candidates for ordinary interfaces. Promote one to a plugin only when a consumer needs
to select between interchangeable implementations. A second implementation alone can use direct
calls or an explicit argument.

| Priority | Opportunity | Smallest useful contract and control |
| --- | --- | --- |
| Next build integration | [Job workloads](jobs/pipeline.py) | Start with [generic](jobs/workloads/generic.py) and [verification](projects/java-proof-workflow/workloads/verification.py), which use [explicit host services](jobs/workload_services.py). Preserve both job formats, the generic default and execution without Java. Keep fetch and release permissions with the runner. |
| Next reusable library rule | [Cycle decisions](factory/briefs/cycle_decision.py) | Return a disposition and its basis from supplied facts. Exercise [saved cycles](replays/cycles/) under two policies. Keep clocks, thresholds and dispatch in the host. |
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
  `factory/base/` in isolation and reads `factory/deprecations/`. Exercise a permitted repair, a new prohibited
  use, a partial commit, a stale merge and the next admission after the move. Check restart after changing
  just a manifest as well as after changing code.
- **Rehearse.** Run `python3 factory/services/rehearse_move.py FOLDER` for a Python folder that moves whole. Leave no old name for a
  module that a visibility rule keeps inside its folder. Apply the [H1 import decisions](#one-name-for-each-build-module).
  `factory/clients` goes one level deeper, and its modules find the checkout by counting folders.
  The Python rehearsal says nothing about shell scripts, services outside the checkout, Rust, Java or pinned jobs.
- **Switch in stages.** Add the supported interface and its compatibility tests. Compare old and new answers
  before switching defaults. Use [visibility and deprecation](factory/deprecation.md) to keep internals private,
  observe old routes, block new uses and close old folders to additions. A long-running program hands over only to code
  that lists the same files, so land a new place in the [table](build/libs/layout.py) before the move that needs it. Avoid adding a second writer,
  watcher or live dispatcher. On disagreement keep the old route authoritative and retain the evidence.
- **Verify and close.** Follow the repository's [test procedure](llm-dlc/operating-notes.md#a-commit-runs-the-quick-tests-and-the-replays)
  and [application controls](loops/README.md#check-a-change). Compare identities and execution counts.
  Update links, service copies and the status row. Record remaining historical obligations.
  Use the [retirement register](llm-dlc/retired.md) only when removal is justified.
