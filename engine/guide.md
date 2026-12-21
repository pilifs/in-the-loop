# Choose your starting point

| Goal | Start here | What you can leave out |
|---|---|---|
| Extend the Rust dependency graph | [Test a public graph example and check its links](README.md#check-the-graph-example) | The verifier, a factory build and a running journal |
| Follow a change across two sessions | [Record a handoff and confirm a contribution](cli/README.md#reopen-a-session) | A transcript or factory setup |
| Build a local pipeline | [Record a document edit](python/events.md) and [run a second step](python/events.md#run-a-step-after-a-successful-handler) | A scheduler, provider and Java project |
| Hand out work, or keep a decision for every checkout | [Use the shared journal](work/README.md) | Sessions, the worktree journal and the factory |
| Follow a PR from discovery to review | [Watch the local factory](../llm-dlc/factory-events.md) or [reopen a retained merge](../llm-dlc/factory-events.md#follow-a-retained-merge-through-review) | Live queues, provider accounts and new proofs |
| Find a project question | [Check a reviewer’s answer offline](../.itl/README.md#ask-a-question-about-this-checkout) or [test a new rule](cli/README.md#keep-examples-that-can-fail) | Project imports, live agents and providers |
| Compare the last two attempts | [Run `itl inference`](cli/README.md#why-did-todays-run-differ) | Transcript access and a model account |
| Check input order and repeated observations | [Align the two direct input lists](python/inference.md#did-the-input-order-change) | Deciding whether an input was influential |
| Find which requests list a particular source | [Inspect direct occurrences and labels](python/inference.md#where-does-a-source-appear-directly) | Tracing every ancestor |
| See how a source reached a decision | [Trace paths in the journal](cli/README.md#can-a-source-reach-the-same-decision-two-ways) or [check many handoffs in Python](python/inference.md#how-did-the-source-get-there) | Opening every intermediate record |
| Compare a variation with an unchanged repeat | [Group all three by case](python/inference.md#compare-a-change-with-an-unchanged-repeat) | Explaining a difference from counts alone |
| See which groups have all their replies | [Name the inputs each group needs](python/inference.md#which-groups-have-all-their-inputs) | Choosing when a group should proceed |
| Find which earlier results fed each request | [Follow the dependencies through derived records](python/inference.md#which-earlier-results-fed-each-request) | Replaying earlier worker decisions |
| Check whether a source still reaches a decision without the conversation | [Exclude links by their recorded labels](python/inference.md#which-paths-depend-on-a-particular-label) | Editing the history or rebuilding the index |
| See what changed between sessions | [Install and run the CLI](cli/README.md) | All factory tools, services and accounts |
| Write a first query outside the checkout | [Run `itl python .` beside your script](cli/README.md#use-the-same-binary-from-python) | A package installer, project or recorded session |
| Try a review in your browser | [Run `itl demo first-review` and follow two returns](cli/README.md#try-a-review-in-your-browser) | Git, Python, a server or an agent account |
| Check who might rely on a file before editing it | [Ask about recorded instruction bytes](cli/README.md#what-would-changing-these-instructions-disturb) | File paths in the journal or a list of invocation IDs |
| Check when a conversation carries work between projects | [Record the previous turn](cli/README.md#what-if-we-started-a-separate-conversation) and [test a split](python/README.md#follow-a-recorded-conversation) | Session inference or transcript capture |
| Find where to start fresh | [Protect a result](cli/README.md#find-the-fewest-fresh-starts) or [price the alternatives](python/README.md#where-should-we-start-fresh) | Enumerating all conversation splits |
| Keep useful evidence on a split | [Find possible file handoffs](python/README.md#which-files-can-we-carry-into-a-fresh-start) and [check one](cli/README.md#what-if-starting-fresh-discards-a-useful-file) | Carrying the previous conversation |
| Check a proposed experiment before spending work | [Prepare a request](cli/README.md#check-the-plan-before-launch) or [build the arguments in Python](python/README.md#prepare-one-experiment-for-another-worker) | Sending a command, recording arguments or repeating work after a lost reply |
| Decide what to run next | [Set a remaining budget](cli/README.md#what-should-we-run-next) or [check the tradeoffs in Python](python/README.md#which-experiments-fit-the-remaining-budget) | Pricing a shared prerequisite twice or assuming that earlier attempts matched |
| Check what a fresh run actually kept | [Compare declared inputs](cli/README.md#did-the-fresh-start-keep-the-required-inputs) or [check the whole plan](python/README.md#did-the-new-runs-follow-the-plan) | Inferring a change in context from matching files |
| Identify work before launching it | [Reserve a local attempt](cli/README.md#give-an-attempt-a-name-before-launch) | Stderr parsing or guessing which invocation finished last |
| Ask which results need fresh support | [Review a replacement](cli/README.md#what-would-a-different-setup-change) or use [Rust forks](src/dependencies/forks.rs) | Provider SDKs and factory code |
| Defend one result after an edit | [Follow the change and price matching files](cli/README.md#can-i-still-defend-one-result) | Python or a graph export |
| Check a different rule for picking a result | [Choose among completed attempts](cli/README.md#which-result-would-we-have-chosen) or [compare project reviews](python/README.md#which-attempt-came-first-in-a-project-review) | Worker scheduling, transcripts and wall clocks |
| Check which files still match after a different attempt wins | [Name the selected outputs](python/README.md#what-if-only-some-files-match) | A separate choice for each file |
| Prefer a retry only when it preserves the evidence | [Compare project attempts under file requirements](python/README.md#which-later-attempts-preserve-the-files-we-use) | Repeating any of the original jobs |
| Review a decision made while other work was pending | [Wait for a result](cli/README.md#what-if-we-waited) | New executions and reconstructed wall times |
| See what one more matching file could protect | [Set a file budget](cli/README.md#what-could-one-more-matching-file-protect) | A prepared experiment request or Python |
| Choose experiments under a budget | [Find the cheapest matching outputs](python/README.md#choose-the-least-expensive-evidence-to-seek) | Worker dispatch and outcome predictions |
| Find one experiment that helps several proposals | [Compare experiments](python/README.md#compare-experiments-across-proposals) | Separate funding for each proposal |
| Choose how to rebuild a file | [Compare methods with different inputs](python/README.md#which-way-of-rebuilding-a-file-would-help) | A project, provider, or recorded journal |
| Catch a wrong file or dependency before launching | [Pin the selected methods](python/README.md#check-a-chosen-method-before-launch) and [inspect their status](cli/README.md#check-a-file-experiment) | Recording private paths or command lines |
| Check what the chosen experiments restored | [Review returned files and plan another round](python/README.md#did-the-selected-experiments-deliver) | A custom script to reconcile competing suppliers or earlier returns |
| Divide a limited budget across proposals | [Price combinations after a return](python/README.md#what-can-we-protect-with-a-shared-budget) | Assuming all proposals have the same evidence |
| Limit how much work an edit reopens | [Plan under a hard cap](python/README.md#set-a-hard-limit-on-collateral-changes) | A price or time estimate per claim |
| Compare many proposals and check the answers offline | [Python queries](python/README.md) | Python packages, native bindings and services |
| Replay your full history offline | [Save a private snapshot](cli/README.md#replay-privacy-and-removal) | Pausing all active sessions or copying unrelated files |
| Check combined edits against earlier file matches | [Try all eligible sources together](python/README.md#can-we-combine-the-edits) | Enumerating every transfer or assuming a circular chain can support itself |
| Reopen a multi-round review or return a competing fork | [Replay one packet against a private snapshot](python/README.md#send-a-checked-review-and-get-another-proposal-back) | Rebuilding the original analysis script or attaching unrelated work |
| Share a conclusion with limited evidence | [Send one question](python/README.md#send-one-question-without-sending-your-history) | The original history, names and undisclosed observations |
| Change the report | [Failure counter](local/examples/failures.rs) and [local store](local/README.md) | Git and client processes during replay |
| Add another provider | [Adapters](adapters/README.md) and [standard records](standard/README.md) | Any particular Git, jj or command adapter |
| Use another persistence service | [Journal](src/journal.rs) and [conditional writer](src/journal/conditional.rs) | Local filesystem convention |
| Run your own domain | [Execution loop](src/lib.rs) and [a policy in a downstream test](tests/core.rs) | All dependencies and product types |
| Route thousands of histories | [Single-threaded swarm demo](swarm/README.md) | CLI, durable storage, factory and providers |
| Decide when to share context across projects | [Change the grouping of turns](python/README.md#should-two-projects-share-a-conversation) | Model calls or changes to the original conversation |
| Explore the offline factory review | [Shared conversations and proposed budget rules](python/README.md#plan-with-constraints) | A running factory, model accounts and network access with cached inputs |
| Work on the existing factory | [Bridge and reference comparisons](README.md#use-the-engine-from-python) | Product CLI and local observation store |

## Start small

A downstream crate needs just this dependency for the execution loop. Set the path to this workspace.

```toml
[dependencies]
itl-engine = { path = "../engine", default-features = false }
```

Define one typed `Rule` per domain. Give each ordered partition one `Owner`.
Convert external IDs to dense slots at the boundary. Check the slot mapping and rule revision when restoring a history.
Capture clocks, replies, randomness and configuration edits as inputs.
Return work requests as data. A replay observer can compare those requests but must never dispatch them.
Only a committed receipt authorizes external work. Reconcile uncertain attempts with the sink before retrying.

The [manifest](Cargo.toml) keeps the original engine API by default.
Add `graph` for dependency queries, `journal` for persistence and checked recovery, `series` for related versions and timelines, `delivery` for tracked delivery, or `analysis` for graph and evidence tools.
`factory` includes analysis and adds the existing timeout and prompt rules.
These are compile-time choices. Keep provider discovery, serialization and dispatch out of the replay loop.
The [CLI](cli/src/main.rs) selects the graph, journal, standard model, local store and adapters directly.
The factory's [Python bridge](bridge/Cargo.toml) explicitly selects its own features.
Cargo combines features when building several consumers together. Check a single selected package or a separate adopter to see its actual dependencies.

## Reproduce the boundaries

For a public Rust API change, [run the graph example and Rustdoc checks](README.md#check-the-graph-example).
The [test selector](../lib/README.md#how-changed-tests-are-selected) distinguishes source edits from guide edits.

From this directory, use

```sh
cargo tree --locked -p itl-engine --no-default-features
cargo test --locked -p itl-engine --no-default-features --all-targets
cargo tree --locked -p itl --edges normal
cargo test --locked --workspace
cargo run --release --locked -p itl-engine --no-default-features --example throughput -- 10000000 262144 0 1 4
```

The last command checks every decision, request and final state against a scalar control.
Time predecoded replay separately from journal sync, process startup and model latency.
See the [benchmark contract](README.md#measure-replay) for workload shapes and counters.

## Where to extend

For a different question about the same facts, write a projection first.
Check it against a pinned archive and include missing evidence and corrections in its tests.
For another provider, emit existing records from a narrow adapter and validate installation on a dirty project with real hooks.
For a new domain, start at [the swarm rule](swarm/src/lib.rs) and replace the command, state and effect types.
Exercise duplicate replies, a lost acknowledgement and a restart against an uninterrupted control before connecting a transport.
Local replay alone cannot establish how remote workers would respond or whether an external sink can fence a stale writer.
