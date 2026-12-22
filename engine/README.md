# The inference event engine

**[Install itl and compare sessions](cli/README.md)** · [Choose a library or replace a component](guide.md) · [Simulate 4,096 workers](swarm/README.md)

The [standard library](standard/README.md) describes agents, sessions, invocation outcomes, commits and contribution evidence.
The [local store](local/README.md) and [adapters](adapters/README.md) compose them into a private foreground tool.
To record your own events, [try a local reaction](python/events.md).
To hand out work or keep decisions for every checkout of a repository, [use the shared journal](work/README.md).
To follow an agent from a job request to a review, [run the factory demo](../llm-dlc/factory-events.md).
If you change how `itl` is installed or set up, run the [pre-alpha release test](release-test/README.md).
The rest of this page covers execution, the existing factory application, persistence and performance.

How quickly can we tell an agent which decisions its change would affect?
This Rust crate starts at the unit of work in the [north star](../briefs/accepted/getintheloop-north-star.md#one-engine-for-live-work-and-replay).
One writer owns an ordered partition of histories.
A rule turns an explicit input and one history's state into a decision and zero or more requests.
The same rule runs when the history is replayed or forked.
The Python factory remains authoritative.

## Try it

For a small Rust example [check the dependency graph](#check-the-graph-example).
To [check a public sample](../.itl/README.md#ask-a-question-about-this-checkout), use the local CLI.
The throughput benchmark below belongs in a [measurement job](../jobs/README.md#a-job-of-the-second-format)
when working in this repository.

From the repository root with Rust 1.89+ and Python 3.11+, run

```sh
cargo test --manifest-path engine/Cargo.toml --locked
python3 engine/timeout_oracle.py | cargo run --manifest-path engine/Cargo.toml --locked --example timeout
cargo run --release --manifest-path engine/Cargo.toml --locked --example throughput -- 10000000 262144 0 1 5
```

The second command gives the [Python runner policy](../jobs/timeout_policy.py) synthetic clocks and readings.
It captures the state at the instant Python asks for a sample, then after it consumes the answer.
The [Rust check](examples/timeout.rs) verifies every decision, sample request and policy field on both sides of that boundary.
A missing CPU value differs from a missing sample.
An overdue process can keep running while making progress.

## Use the engine from Python

In a trusted checkout with dependencies cached, build just the bridge. The existing scripts use it
automatically when present. To require Rust and check a signed prompt example, run

```sh
cargo build --locked --offline --release --manifest-path engine/Cargo.toml -p itl-bridge --target-dir engine/target
export ITL_ENGINE=rust
python3 llm-dlc/tools/loop.py turns --example --expect 75d8595de052c5e16864a7de513c3386d0589fda0462da1c571b663f37ce809e
PYTHONPATH=llm-dlc/tools python3 -m unittest test_loop_engine
```

[The adapter](../llm-dlc/tools/loop_review/native.py) looks in this checkout’s `engine/target/release` for the Linux or macOS library.
For a trusted alternate directory, set both `ITL_ENGINE=rust` and `CARGO_TARGET_DIR` and omit
`--target-dir engine/target` when building. Keep those settings when running the check.
Use an absolute target path or one relative to the checkout root. The adapter appends `release` and the library name.
Automatic discovery stays in the checkout. The isolated quorum rehearsal mounts the selected build and rechecks its fingerprint.
It checks the embedded fingerprint of the Rust sources, build script, manifests, shared digest implementation and lockfile.
Rebuild after a source change. This detects stale builds and assumes a trusted local compiler, library and checkout.
No history can specify executable code or a library path.
Replay does no building, spawning or dispatching.
`ITL_ENGINE=python` selects the independent reference.
The default `auto` uses that reference when the library is absent and refuses an inconsistent library.
The standalone zipapp always uses the reference.

The [bridge](bridge/src/lib.rs) takes one typed batch per call, releases its index registry lock before computing, and copies output before returning to Rust.
Only this small host interface accesses Python-owned memory.
Each input and each callback transfer is limited to 256 MiB. A null pointer or missing callback fails the operation.
This is a transfer bound. Callers still own the validity of every supplied allocation, and individual operations can have narrower limits.
The graph adapter splits impact requests at 4,096 proposals or the output size limit, whichever comes first.
The engine crate forbids unsafe code.
An index holds immutable data and each query has its own scratch space.
The host releases an index with its Python owner. A retired handle cannot refer to a different index.

### Compare alternative edits

The [graph](src/dependencies.rs) takes one list of required inputs per vertex.
The [script interface](../llm-dlc/tools/loop_review/dependencies.py) resolves opaque keys once.
For example, with `PYTHONPATH=llm-dlc/tools` the following code compares three edits on one topology.

```python
from loop_review.dependencies import Index

graph = Index({"prepare": {"needs": []}, "test": {"needs": ["prepare"]}, "other": {"needs": []}})
questions = [{"needs": ["test"]}, {"needs": ["other"]}]
assert graph.sweep([["prepare"], ["other"], ["test", "other"]], questions) == [[0], [1], [0, 1]]
assert graph.routes(["prepare"], questions) == [["prepare", "test"], []]
assert graph.consumers(["prepare"], questions) == {"prepare": [0]}
```

An edit denotes a changed request. The result lists affected output positions, never a predicted reply.
Build a new index when any input edge changes. Supply the observations to each call, even when only a supplemental link changed.
Forward sweeps propagate up to 64 alternatives per pass. The reverse walk independently propagates up to 64 observations.
Both use one scratch word per vertex and return sparse matches.
The adapter chunks large responses before the bridge’s 32 MiB pair limit.
A gap can coexist with a change, and a second changed request hidden behind a first one remains a cause.
Shortest routes preserve declared parent order on ties.
Unknown keys and cycles invalidate the projection.

### Check the graph example

`Graph::frontiers` answers two questions about a set of proposed changes.
Which edits can act independently, and how many observations do they affect together?
Each request to change a vertex is active only if none of its ancestors changed. Multiple paths to a vertex count once.
Each observation references a vertex and carries one Boolean per label. Two observations at the same vertex contribute separately.
Use the counts to compare large alternatives without constructing the list of every affected pair.

See [the tested example on `Graph::frontiers`](src/dependencies.rs#L386-L397) for a shared descendant and repeated readings.
From `engine/` with cached dependencies, run the example and check Rustdoc links separately.

```sh
cargo test --locked --offline -p itl-engine --no-default-features --features graph --doc
RUSTDOCFLAGS="-D rustdoc::broken_intra_doc_links" cargo doc --locked --offline -p itl-engine --no-default-features --features graph --no-deps
```

Look for `Graph::frontiers` in the test output. A filtered run can succeed with no examples.
The graph feature enables the method. An ordinary README fence never reaches Rustdoc.
For a regression test, see [the frontier counts test](tests/event_engine.rs)
and [how to register tests](../lib/README.md#writing-a-test).

### Measure frontier counts

The [standalone example](examples/frontiers.rs) attaches 1,048,576 observations to a 65,536-vertex graph with overlapping paths.
It checks all 4,096 proposals against their known suffix counts after each timing.
The traversal uses one word per vertex. Each label uses 32 words as 64 parallel counters, so the number of observation rows must fit in a `u32`.
Graph construction, input generation and answer checks are outside the timed region.

```sh
cargo build --release --locked --offline --manifest-path engine/Cargo.toml --example frontiers
taskset -c 6 engine/target/release/examples/frontiers
```

### Explain an affected vertex

`explain` returns one witness per affected vertex in a single forward pass.
Each witness names the original source, the immediate input and the first marked vertex on that path, including either endpoint.
A source points to itself. A changed ancestor takes precedence over an edit further down the same path.
The first affected input in declaration order wins at a join.
This priority can select a longer path than `routes`. Use `propagate` to retain all applicable cause flags.
The [launch reader](../llm-dlc/tools/loop_review/phase_replay.py) marks session legs so a later return can identify the first affected launch without losing the earlier setup that caused it.

The [budget index](src/budget.rs) checks the default and proposed limits for the same worker inputs and binds an edit to every occurrence of an exact purpose and estimate.
A single unreviewed change invalidates a selected group.
The [interactive reader](../llm-dlc/tools/loop_review/scope_forks.py) reruns the retained jobs’ decisions with the frozen rule and checks a full replay on the initial selection, on request and every 32 proposals.
It retains the reference path for values outside the supported numeric representation.
The [stream rule](src/stream.rs) checks thread identity, call pairing, final message and completion in the optional observer and offline replay.
The script keeps signatures, source bindings, historical report formats and all outside actions.

### Connect changes to downstream observations

[Study](src/dependencies/impact.rs) borrows the graph and the current output inventory.
For each output, specify primary inputs, context inputs and whether to count it in a tagged subset.
At import, supply any edits and missing evidence that apply to every trial.
Each `trial` adds its own edits and gaps, clears the previous result and returns a borrowed view.
A changed ancestor blocks reuse. Missing evidence without a known change leaves the result unknown.
A change can also reach an already incomplete observation or shadow another edit.
An output with neither primary nor context inputs has unknown support.

For interactive comparisons use `Projection::new(Arc::clone(&graph), outputs, &changes, &missing)`.
Its `trial` uses the same rule as the borrowed study. A second projection may reorder or add observations without changing the first.
`projection.consumers(&selected, visit)` visits pairs of positions in the selection and the output inventory.
It follows primary and context inputs in reverse, 64 outputs at a time. This retains every source of a change, including shadowed inputs.
The lower-level `Graph::consumers` names the vertex itself in the first column.

[Budget sweeps](src/budget/sweep.rs) can call the study directly.
`sweep_requests` passes the original occurrence numbers of changed and unavailable requests to its callback.
The [bridge](bridge/src/budgets.rs) checks that each occurrence has a distinct valid vertex and supplies those edits to the study.
The two indices remain independent. No list of candidate worker records crosses into Python.
The [path reader](../llm-dlc/tools/loop_review/path_graph.py) retains one letter per linked question per edit and checks sampled results against independent scalar propagation.

Run `ITL_ENGINE=rust python3 engine/review_benchmark.py --paths` on the cached December inputs.
Use `ITL_ENGINE=python` for the complete reference comparison.
The benchmark includes sampled audits in the native timing, excludes preparation and prints the digest of the same 300 alternatives.
Add `--finite` to include the supplemental publisher measurements. A second measurement alternates 31 pairs of dependency comparisons for policy 98.
The first rebuilds the output bindings each time. The second retains them. Both include the script adapter and summary construction after the same time decisions.
[Open a selected edit](../llm-dlc/tools/loop_review/paths.md#compare-many-time-policies) to see its causes and possible exceptions.

### Count observations linked to each decision

Use [`bindings::origins`](src/bindings.rs) when many observations can name a single source.
The adapter supplies an optional pair of a source coordinate and a context commitment on each side.
Two source occurrences at a coordinate make every reference there ambiguous, even when one of the contexts is missing.
A complete reference matches exactly one source with the same context. The result preserves every reference position and gives the source offset or the reason no link was established.

[`Graph::reach_counts`](src/dependencies.rs) accepts one vertex and tag bit per linked observation.
It aggregates repeated links before walking back from up to 64 distinct targets at once.
Every vertex gets the number of observations and the tagged subset reachable through its dependents, including direct links.
Two paths to the same target count the target once. The temporary storage is linear in the vertex count.
[`Forks::exposure`](src/turns/survey.rs) filters out unsupported original replies before this walk.
For a [turn review](../llm-dlc/tools/loop_review/turns.md#which-jobs-came-from-the-affected-turns), the adapter checks the counts against the forward survey at the first, every 32nd offset thereafter, the last and the edited requests needing fresh work.

### Price a shared consequence once

Use [maximum weight closure](src/dependencies/closure.rs) when keeping one edit may require reopening several observations and two edits can share a consequence.
Give each vertex a pair of nonnegative integer weights for benefit and cost.
An implication from A to B means selecting A also selects B. Cycles make their vertices inseparable.
Here two edits each earn three units and both require the same two observations.

```rust
use itl_engine::dependencies::closure::Problem;
let plan = Problem::new(&[(3, 0), (3, 0), (0, 1), (0, 1)],
                        &[(0, 2), (0, 3), (1, 2), (1, 3)]).unwrap();
// At two units per observation neither edit alone pays. Together both do.
assert_eq!(plan.select(2, 1).unwrap().selected, [0, 1, 2, 3]);
let steps = plan.steps();
assert_eq!(steps.len(), 1);
assert_eq!((steps[0].benefit, steps[0].cost), (6, 2));
assert_eq!(plan.select(3, 1).unwrap().selected.len(), 4);
assert!(plan.select(301, 100).unwrap().selected.is_empty());
```

`select(price, unit)` maximizes `unit × benefit − price × cost`, taking the union of tied optima.
All vertices appear at price zero, including unreachable or zero-weight positions. To count downstream losses, include only reachable observations or replay the selection.
The solver reduces the problem to a minimum cut with exact 128-bit capacities.
Each implication carries more than the sum of all positive weights. An optimal cut therefore respects all implications.
At maximum flow, every vertex that can still reach the sink must stay out. The complement is the largest optimal closed set.

As the price rises these sets can only shrink. For optima A then B, adding B minus A to A is feasible, as is removing it from B.
The earlier price assigns at least as much value to the difference, so optimality at both prices and the tie rule imply B is contained in A.
`steps()` solves at the exact price where the two endpoints tie. If a better cut exists, it splits the remaining vertices into two smaller problems.
Otherwise those vertices leave together immediately above the tie.
The result names each removed position once, with a fraction for the inclusive endpoint. `frontier()` expands the schedule into full choices.
This solves linear price objectives. A hard cap on cost could favor an option absent from the schedule.

Run `cargo run --release --locked --offline --manifest-path engine/Cargo.toml --example closure` to exercise 65,536 vertices and cross-check every price boundary.

The [scope planner](src/dependencies/scope.rs) specializes this calculation to optional groups with positive benefits and shared output positions.
Register the number of observations, the positions lost under fixed edits, and the benefit and reachable positions of each optional group.
`within` returns all groups whose effects fit a target. `isolated` checks every part of a partition in one pass, including the effects of the fixed edits.
`tradeoffs` yields the initially reached positions and ordered withdrawals. Divide each withdrawn benefit by the number of restored positions for the exact upper price of that choice.
Only a reachable output enters the network, and fixed edits never leave it up to an optional group to pay for their effects.
For [the factory comparison](../llm-dlc/tools/loop_review/scope.md#find-the-tradeoffs-before-choosing-a-target), run `python3 engine/review_benchmark.py --tradeoffs` after building the bridge.

### Follow alternatives as observations arrive

Use [`causal::Alternatives`](src/causal/alternatives.rs) when the set of alternatives is fixed but the next observation can connect previously independent histories.
Assign each context one stable key across batches. Place all shared inputs in the read or write set, including context that the proposal would use.
This example compares two changes with an unedited control.

```rust
use itl_engine::causal::Alternatives;
let mut review = Alternatives::new(3).unwrap();
review.push(0, &[], &[10], true, &[1]).unwrap();
review.push(1, &[], &[20], true, &[2]).unwrap();
review.push(2, &[10], &[20], true, &[]).unwrap();
review.push(3, &[], &[10], true, &[]).unwrap();
assert_eq!(review.summary(0).unwrap().same, 4);
assert_eq!(review.summary(1).unwrap().dependent, 2);
assert_eq!(review.summary(2).unwrap().dependent, 1);
```

Each call supplies the next zero-based offset, read-only keys, updated keys, availability of the original observation and indices of alternatives changing this event on intact inputs.
Every update depends on that key’s previous value. At the join above, the change to 10 affects 20. The change to 20 has no effect on the later read of 10.
A missing result blocks the updated contexts even for the control. A missing input must also preclude proposing an edit there.
The caller authenticates observations and establishes which edits have the required inputs. No reply or request can be dispatched.

The stream keeps one bit per alternative per affected key and counts outcomes in groups of 64.
It retains no input tape. Keep inputs separately for explanations, a different set of proposals or a restart.
Run `cargo run --release --locked --offline --manifest-path engine/Cargo.toml --example alternatives` to check 1,024 alternatives across 1,048,576 events with late joins, including every count and first change at 16 cuts.

### Retract links as evidence changes

Use [`causal::Attributed`](src/causal/attributed.rs) when observations refer to the events arriving in a [streaming comparison](#follow-alternatives-as-observations-arrive).
Register a fixed list of references and tag the subset you want to count separately.
Choice zero is the original. Each source supplies a coordinate and an optional context commitment in the same namespaces as the references.

```rust
use itl_engine::{bindings::Status, causal::Attributed};

let link = Some(("reading-3", Some(42)));
let mut review = Attributed::new(2, [(link, true), (link, false)]).unwrap();
review.push(0, &[], &[7], true, &[1], None).unwrap();
review.push(1, &[7], &[], true, &[], link).unwrap();
assert_eq!(review.lost(1), Some((2, 1)));
review.push(2, &[], &[], false, &[], Some(("reading-3", None))).unwrap();
assert_eq!(review.lost(1), Some((0, 0)));
assert_eq!(review.origins(), &[Err(Status::Ambiguous); 2]);
```

A unique match needs the same known context on both sides. `linked()` counts these matches.
Only matches to an observation that the original could reuse count toward `supported()` and potential losses.
A second source at that coordinate makes every associated reference ambiguous, even after a disagreement or unreadable context.
The original observation and the comparison keep their place in history. Only the references lose their attribution.

The projection indexes only requested coordinates. Each reference is visited at most twice after registration.
It keeps one bit per choice at a matched coordinate with losses until ambiguity retires the coordinate.
Counting and retraction use the same groups of 64 choices. Query `choices().summary(i)` for the event counts.
Use `origins()` to inspect offsets and gaps in reference order.

Run `cargo run --release --locked --offline --manifest-path engine/Cargo.toml --example attribution`.
The [example](examples/attribution.rs) checks both kinds of loss after each of 16 updates, including the withdrawal of half the links.

### Check missing predecessors

[Continuity](src/continuity.rs) checks ordered selections of independently signed occurrences using one-time keys.
The importer verifies signatures, validates the envelope and interns opaque commitments first.
For each stream, positions increase and an adjacent occurrence names its exact parent receipt.
Once bound, the context must match every subsequent resume, including after a gap.
An incomplete close leaves the earlier outcome unresolved. A failed resume reporting a different context cannot transfer the binding.

Use `origin: None` in Rust `continuity::Occurrence` literals for independent streams. The serialized form still omits this field and accepts earlier records.
For a fork, set `origin` to the parent stream's key on every occurrence. The first visible record needs a resume context.
The origin names a stream. It gives no evidence of the exact prefix inherited, so the first resumed record still has a gap.
A stream cannot acquire, lose or change its origin. Parent streams may appear later or remain undisclosed.
A self-reference or cycle returns `Invalid::Origin`. Union by rank checks each new fork without walking the entire chain.
The log stages the changes alongside its other claims. Even a cycle at the last record of a batch leaves the previous forest intact.

The default `gaps` and `Log::default()` require unique positions.
For producers that allocate the first durable position only when a context binds, use `Starts::RetryUnbound.gaps(&rows, None)` and `Log::new(Starts::RetryUnbound)`.
Position one can recur only after an incomplete first record with no observed context. Both starts must lack a parent and resume token.
The new occurrence gets a gap bit. All issuers and receipt commitments remain reserved. A following position two must name the latest start.
For a filtered view supply the authenticated offsets as the second argument to `gaps`.
If the start that bound a context could be hidden between an unbound start and position two, the reader requires its missing digest and a distinct hidden position inside that interval.
Processing successors in order and using the earliest free position leaves later positions available to streams starting later.
Only consumed positions need storage. This checks space for each missing retry. The reader cannot establish which thread a hidden observation actually bound.

The checker returns a missing-context bit per occurrence or the offset and reason for a contradiction.
A resumed first position can have unknown earlier context. A parent claimed across a gap reserves its identity, even if a later record belongs to another stream.
A selection cannot establish that no other histories exist.
The [turn reader](../llm-dlc/tools/loop_review/turns.py) retains a portable inventory check for detached readers and positions exceeding the native unsigned 64-bit range.

For a growing selection, `continuity::Log::append(first, entries)` takes the current record count and pairs of `Occurrence<[u8; 32]>` with label masks.
Supply full commitments so an identity remains stable across batches.
The log checks each new link against both earlier claims and the proposed suffix before installing any of them.
The [index](#follow-only-new-matches) uses the receipt commitment from that very link.
A failure identifies the global offset of the contradiction and leaves all queries at the previous cut.
Only the latest occurrence per stream, identity claims and the index survive each batch. No signer or network access is needed by the core.
[Measure signed updates](../llm-dlc/tools/loop_review/turns.md#produce-updates-as-receipts-arrive) with `ITL_ENGINE=rust python3 engine/review_benchmark.py --turn-updates`.

### Measure the consequences of a prompt change

The [survey](src/turns/survey.rs) first replays the unchanged requests on a single owner slot.
A turn reads and updates the last context of its session and any reported run.
The dependency graph connects those predecessors and propagates up to 64 independent edits per pass.
Only originally supported replies can be lost.
The graph also groups weakly connected vertices into slots for indexed audits, including connections made near the end of the selection.
The first supported edit, every 32nd after it and the last are checked by rerunning the transition on that slot.
No synthetic request is dispatched. The [standalone reader](../llm-dlc/tools/loop_review/turns.md#which-prompt-should-i-revisit) replays all edits on a single slot.

For a warm measurement on 1,024 generated occurrences, run both commands from the root.

```sh
ITL_ENGINE=rust taskset -c 6 python3 engine/review_benchmark.py --prompts
ITL_ENGINE=python taskset -c 6 python3 engine/review_benchmark.py --prompts
```

Both start on projected commitments, rebuild the survey 11 times after one warmup and check the final answer against the known sequence for every session.
They include bridge encoding and decoding when used. They exclude signature verification, final report encoding, rendering and startup.

### Compare several prompts on a warm parent

[Prompt forks](src/turns/forks.rs) establish baseline eligibility in a single ordered replay.
They keep the survey graph and a [replay index](#change-several-inputs-together) with one slot per connected component, even if the first connection is at the last turn.
The stored input fixes the session, run, reply and original request. An edit supplies a position and a new request commitment.
The Rust API uses zero-based offsets. The script uses one-based turn numbers and hashes the candidate request with the original signer and surrounding context.

```python
from loop_review import digest, turns

receipts, first = turns.example()
rows, pin = turns.history(receipts)
parent = turns.Forks(rows)
proposal = [first, dict(at=4, prompt=digest(b"independent edit"))]
assert [r["number"] for r in parent.changes(proposal)] == [2, 3, 4, 5, 8]
assert turns.compare(rows, pin, proposal)["summary"]["fresh"] == 2
```

With your own receipt paths, use `rows, pin = turns.read(paths)` and check the history pin.
Only replace a prompt with a commitment produced for that specific turn.
The example uses an opaque value to force a different request.
The [sharing guide](../llm-dlc/tools/loop_review/turns.md#combine-prompt-edits-on-one-history) demonstrates making, opening and combining proposals.

The fast answer contains only changed outcomes, including changed blockers.
Each full report and the first and every 32nd script query compare the differences and expected requests with unpartitioned replay.
Use `changes(proposal, audit=True)` to request that check explicitly.
The source-only reader always replays from the start. No request is sent.

```sh
ITL_ENGINE=rust taskset -c 6 python3 engine/review_benchmark.py --prompt-forks
ITL_ENGINE=python taskset -c 6 python3 engine/review_benchmark.py --prompt-forks
```

The benchmark starts with decoded synthetic commitments. It checks 128 proposals per batch against the known loss sets across 1,024 independent sessions.
Each proposal targets four sessions twice. The second edit in each loses its context.
The timed portion includes request hashing, bridge calls, scheduled audits and collecting the changes. Signature checks, rendering and journal reconstruction are separate.

### Count alternative prompt edits together

The [prompt sweep](src/turns/sweep.rs) accepts full request commitments on the verified baseline.
It drops equal replacements after eligibility checks, then uses `Graph::frontiers` to count fresh requests.
Edited turns that have already lost their context stay dependent. A change to an interrupted request can require fresh work without losing a supported reply.
The rule counts losses among previously supported observations and a tagged subset. The [script](../llm-dlc/tools/loop_review/turns.md#choose-which-edits-to-keep) uses these for linked jobs and historical passes.
The first, last and every 64th alternative also run through the unpartitioned transition, checking the requested effects.

```sh
ITL_ENGINE=rust taskset -c 6 python3 engine/review_benchmark.py --prompt-sweep
ITL_ENGINE=python taskset -c 6 python3 engine/review_benchmark.py --prompt-sweep
```

The [benchmark](review_benchmark.py) opens 4,096 freshly signed synthetic turns on a single session.
It measures signature verification and the first comparison with index construction separately from seven warm batches of 256 proposals.
Each proposal changes an early prompt and the last one. All known suffix lengths must agree with individual calls to `changes` (three measured batches).
Request hashing and summary construction are included. Signing, startup, reading files, job links, report encoding and model responses are excluded.
The original selection digest varies as keys change. The choices digest must agree across readers.

### Continue a prompt sweep across new observations

[`turns::Watch`](src/turns/watch.rs) checks an initial selection and the complete menu of replacements.
It keeps the original in position zero of [the streaming comparison](#follow-alternatives-as-observations-arrive).
The remaining summaries follow proposal order. Use stable session and launch commitments throughout.
Each append checks every new occurrence before advancing either the interruption index or any alternative.
The [Python adapter](../llm-dlc/tools/loop_review/turns.md#keep-comparing-while-the-run-grows) checks the starting sweep against the graph and returns the existing report format at each cut.

```sh
ITL_ENGINE=rust taskset -c 6 python3 engine/review_benchmark.py --prompt-updates
ITL_ENGINE=python taskset -c 6 python3 engine/review_benchmark.py --prompt-updates
```

These commands generate 4,232 locally signed stand-in receipts across 64 sessions, including 17 starts without a close.
The initial 4,096 observations establish 256 alternatives. A further 17 batches of eight turns join previously independent sessions through shared runs.
The benchmark checks the first and last updates against full signature verification and replay.
It times opening the parent, preparing the comparison, the median update through JSON encoding, and rebuilding the last sweep from the start.
It excludes generation, signing, interpreter startup, disk and dispatch.

To track a fixed set of references, use `Watch::with_references` with a nonempty inventory and one optional coordinate per turn.
The importer assigns the same integer to the same source coordinate across all batches. Pass `None` for turns outside that inventory.
Each reference names a coordinate and an optional observed thread commitment, or lacks a coordinate entirely. Tag the subset to count separately.
Use `append_with_sources` for each subsequent batch. The writer requires a complete coordinate projection and takes the source context from the receipt.
`review().origins()` exposes each reference's current disposition. `summaries()` includes both loss counts at that same cut.

Add `--jobs` to either benchmark command to include 4,168 synthetic submissions.
The last 64 turns compete with earlier claims. The benchmark checks all 17 updates for the expected missing threads, ambiguous positions and match counts.
It also checks a full replay just before the first collision.

### Replay prerequisites at a recorded instant

The [precedence index](src/precedence.rs) accepts one optional predecessor and one result per occurrence.
For each requirement it finds a unique strictly earlier completion among the named occurrence and all its replacements.
An unresolved result anywhere on that line can make the answer uncertain.
The consumer itself is excluded, even if it replaced the required occurrence.
A second completion exactly at the boundary also defeats uniqueness.

The index validates the forest with the dependency graph and merges its nodes in reverse order.
At most three candidates per node suffice. After removing the consumer, the first two decide whether the result is unambiguous.
Unknown clocks come first. Construction and lookup together take linear work in occurrences and declared requirements.
A [forest](src/dependencies.rs) needs a child count and one parent per occurrence. Removing leaves in order avoids building a list for each vertex.

The [baseline projection](src/precedence/baseline.rs) takes decision, start, finish and visibility times on the same clock.
The caller identifies the rule, source and attempt independently. A missing result can conceal another successful replacement.
Each requirement can have at most one strictly earlier success and no other possible success through the decision tick.
Exposing just those successes at a poll forces a pass-first rule to pick the named providers, even when several inputs share a replacement line.
There is no pending edge to follow. This reduction only applies to checking recorded admissions with this evidence restriction.

For dependency tracking a separate flag records whether the named occurrence itself passed before the recorded start and any known admission.
Any replacement, clock contradiction or equality at either use boundary disqualifies that weaker link.
It never establishes an admission. Inspect all violations before using any provider.
The [experiment](examples/prerequisites.rs) sends 50,000 consumers to a line of 50,000 replacements with one earlier pass at the far end.

```sh
cargo run --manifest-path engine/Cargo.toml --release --offline --locked --example prerequisites
```

`precedence::Gate` is a journal rule over ordered decisions.
A step refers to earlier decisions by zero-based occurrence number within its slot.
An external result can be changed or unresolved independently of those decisions.
A gap in the baseline takes priority. Otherwise an established blocker takes priority over uncertainty.
A missing decision stays missing at that instant, even if it arrives later.
The step records whether a proposed visibility requirement applies and whether all the inputs were already visible.
A later input changes the decision. Ties and missing visibility leave it open.

`precedence::sweep` evaluates up to 64 activation patterns at a time using the same transition.
The [cutover comparison](src/precedence/rollout.rs) counts the results with one bit per alternative in each binary digit of each counter.
Its three labels indicate an allowed change, an observation to protect and a recorded success.
The caller supplies the first position of each tied group and the length of the dated prefix.
The adapter checks every 32nd summary starting with the first against scalar replay.
[Compare a change at every recorded start](../llm-dlc/tools/loop_review/admissions.md#compare-all-start-times)

### Measure the effect of losing evidence

[Loss sweeps](src/precedence/rollout.rs) share the cutover counters and the ordered gate transition.
A scenario names an arbitrary set of observations that a reviewer can no longer rely on.
An observation can support its own decision and the uniqueness of a witness on each ancestor line.
A successful decision requires both forms of evidence. Even a failed alternative may conceal a success once the evidence is unavailable.

The engine places up to 64 scenarios in each word. It propagates losses up the forest before processing the ordered decisions.
At each step a masked baseline takes precedence over a known change. Later decisions receive that masked outcome.
A separate counter tracks lost baseline support even when the proposed outcome was already unknown.
Memory is linear in the forest, decisions and input sets. A call accepts up to 4,096 scenarios.
The adapter groups losses by result or by shared index and compares every 32nd answer, including the first, with independent scalar replay.

[Capture a private admissions history](../llm-dlc/tools/loop_review/admissions.md#open-the-review) and [inspect a result or shared index](../llm-dlc/tools/loop_review/admissions.md#which-missing-evidence-could-hide-a-surprise).
Measure after decoding, with the release library built and the same history for both runs.

```sh
ITL_ENGINE=rust taskset -c 6 python3 engine/review_benchmark.py --admissions "$out/jobs.loop"
ITL_ENGINE=python taskset -c 6 python3 engine/review_benchmark.py --admissions "$out/jobs.loop"
```

The benchmark checks every result scenario against scalar replay, then times eleven preparations and eleven sweeps separately.
Sweeps include conversion, periodic checks and assembling the summaries. Both modes print a digest of the same ordered answers.

### Check a result published before completion

The [handoff check](src/precedence/handoffs.rs) handles an output that another worker can use while its producer still runs.
Pass the start and finish of each producing occurrence and a sequence of uses referring to those occurrences by zero-based index.
The adapter interns each complete result commitment, including the original timestamp representation.
Each use also supplies publication and consumption times on the same integer clock.

Publication must fall within the producer's interval and at or before consumption.
A known start cannot follow a known finish or consumption, even if publication time is missing.
A receipt explicitly naming the output supports a tie. Missing evidence cannot rescue a known contradiction.
A producer with two different commitments invalidates the projection.
The [adapter](../llm-dlc/tools/loop_review/path_graph.py) checks all findings before adding any handoff edges.
The pass is linear in producers plus uses and works independently of their ordering.

### Reproduce a complete fork receipt

The [fork index](src/budget/forks.rs) applies to independent decisions with nested limits.
It accepts only the supported occurrences that received the original edit.
It checks both effective limits and every nested limit against the observed and proposed values before indexing any decision.
Give it groups and individual positions to restore. Their union chooses the original policy at those occurrences.
It reports each remaining changed request in order, counts a crossing once per occurrence and lists the requests restored by the fork.
Elapsed time is historical evidence. A new request still needs its own answer.

The [Python reader](../llm-dlc/tools/loop_review/budget_forks.py) first reproduces the parent receipt from the full history.
It retains its checked decision bytes for this comparison only.
The reader regenerates restored rows even when a limit compares equal, since an integer and a float can have different encodings.
The receipt covers every row in order, including the unchanged ones and gaps.
Increasing the scope, changing a numeric term or the declaration of intent, and reviewing an inbox require a fresh full replay.
The source-only reader uses full replay throughout.

### Keep a regression small without moving the first failure

A regression can need one example of each distinct input *and* the exact group that produced a particular observation.
The [reducer](src/cover/regression.rs) takes a table of groups, required group positions and an ordered sequence of witnesses.
A witness names a group and a category, such as the first disagreement with a particular proposed rule.
Group and witness positions are zero-based. Coverage labels and witness categories have separate namespaces.
This script uses canonical bytes to keep integer and floating-point arguments distinct.

```python
from loop_review import corpus, encode

a, b = encode(["call", 1]), encode(["call", 1.0])
groups = [[a, b], [a], [b], []]
failures = [(1, b"omission"), (0, b"omission")]
assert corpus.regression(groups, required=[3], witnesses=failures) == ([0, 1, 3], [0])
```

Group 1 stays even though group 0 covers both calls. Group 3 stays even though it covers neither.
The result includes the first witness position for each category in encounter order.
Supply complete groups such as a question together with all the probes that depend on it.
The adapter owns group boundaries, input identity and the definition of a failure.

The engine starts with required groups and the earliest witnesses. It processes uncovered labels by ascending frequency and label,
preferring the group that covers the most remaining labels and then the earliest group position.
It decrements each provider's score once when a label becomes covered and removes redundant choices in reverse order.
Every remaining optional group contributes a unique label. A smaller cover may exist.
Run `cargo run --release --locked --offline --manifest-path engine/Cargo.toml --example regression` for a generated test checking every selection and witness.

### Choose a minimum set of changes

The [cover optimizer](src/cover.rs) accepts groups of targets and their costs.
The target set is the union supplied by the caller. The caller still reports any requested targets outside that union.
Each group has one additive weight and three sets of effects.
In priority order the optimizer minimizes the sizes of the three unions, then total weight, then group count.
The lexicographically smallest sorted selection of group IDs breaks an exact tie.
An effect reached through two groups counts once. A distinct primary outcome can outweigh many extra requests.

The engine groups alternatives by the least frequent outstanding target.
It keeps a stack of pending alternatives, reuses equal residual problems and shares unmodified parts of their bitsets.
The maximum ordinal has no bearing on memory usage.
The search refuses after 100,000 branches, 8,388,608 input entries or bit updates, or 1,048,576 distinct bitset words.
A refusal produces no suggested minimum.
The [script](../llm-dlc/tools/loop_review/scope_minimum.py) decides which recorded passes to protect and which jobs must retain a sampling window.
It verifies a plan by propagating the chosen requests through the original dependency index.

### Replay conditional calls

Use [`conditional::Plan`](src/conditional.rs) for pure rules where an initial answer supplies an argument to several other calls.
Each occurrence has an optional request with its recorded values and an optional observation for a final call.
Requests may include fixed components that bypass the second rule.
The plan assigns positions in first occurrence order and keeps components in a flat array.

1. Ask the initial questions once each. Bind each answer to its complete typed input and program.
2. Pass the exact answer identities and effective values to `expand`. A pair selects one initial answer and one recorded argument. Equal pairs share a call.
3. Supply the answers in pair order to `resolve`. Inspect `changed` for every occurrence and issue the selected final questions. Consume an answer only at the occurrences listed by `admitted`, even when another occurrence supplied the same question.

The plan carries no process, time or storage policy. The caller defines both equality domains and authenticates each round.
Only deterministic calls with the same context can share an identity. A raw model prompt alone is insufficient.
Prepare a new plan for a different history. Each attempt borrows the original plan independently and holds its own answers.

The [runner adapter](../llm-dlc/tools/loop_review/conditional.py) uses exact canonical JSON for calls and the binary64 representation of seconds for effective values.
It checks every changed or unchanged request against the full worker digest before asking about historical warnings.
Keep the borrowed history and the evidence shared by returned reports read-only while using a prepared comparison.

### Compare independent call histories

Use [`conditional::replay::Index`](src/conditional/replay.rs) for a deterministic transition that can ask several questions in sequence.
Build it only from complete paths you have independently checked.
Bind every fixed input and rule to the context, including versions and any policy used to construct the questions.
A node has exactly one action. Different replies may legitimately lead to different actions.
Inconsistent next questions or conflicting results after identical responses invalidate the index.

```rust
use itl_engine::conditional::replay::{Index, Next, Path};

let index = Index::new([Path {
    context: "policy-v1 on input 8",
    exchanges: vec![("limit", 60), ("elapsed", 42)],
    result: "within",
}]).unwrap();
let cursor = index.start(&"policy-v1 on input 8").unwrap();
assert_eq!(cursor.next_action(), &Next::Ask("limit"));
let cursor = cursor.answered(60).unwrap();
assert_eq!(cursor.next_action(), &Next::Ask("elapsed"));
assert!(cursor.answered(70).is_none());
```

Each cursor borrows immutable storage. It advances only with the new execution's own authenticated answer to that question.
An unknown context or reply requires recomputation on the new path.
Construction costs one insertion per exchange on average, with one stored edge per distinct continuation. A cursor step takes one lookup.
Keep authentication, authority to issue work and confirmation of a result outside the index.

The [paired reader](../llm-dlc/tools/loop_review/proposal.md#compare-signed-implementations) binds an index to one verified page and exact selection.
It uses program digests as roots. Its edges bind complete answer packets including question and code identities.
If a response differs, the reader feeds the current execution's replies through the ordinary computation, rechecking each question already consumed.
Every path needs its own signed result to confirm the report.
No reply, unconfirmed report or approval is transferred between executions.

[`conditional::difference::compare`](src/conditional/difference.rs) reconciles two batches by ordered key, including additions and removals.
It records the first positions and counts for each kind of difference in linear time and constant extra space.
Use `aligned` for observations with a fixed slot inventory.
Only the host can establish that the slots on both sides name the same inputs.
The [adapter](bridge/src/limits.rs) works on validated canonical keys and answers, comparing effective seconds only after the typed comparison.
The [script](../llm-dlc/tools/loop_review/contrast.py) links those positions to the original calls and uses the dependency graph for question routes.

Run `ITL_ENGINE=rust python3 engine/review_benchmark.py --compare` with local December inputs.
It verifies the Tika journal once, then compares its first attempt against the second Tika attempt and the separate Hop selection.
Each result is checked against an independent full replay before nine measured comparisons of each reference.
Timings include restoring the journal from an in-memory reference, authentication, comparison, encoding and checking the reply.
Use `ITL_ENGINE=python` for the source reader, which recomputes each attempt.

### Measure a signed review

Use a checkout with the [December inputs](../llm-dlc/tools/loop_review/reference.md) available locally and the reader's Python dependencies.
The benchmark restores the signed Tika review, checks both directions of the graph, and compares every timed Tika and Hop fork against an audited response.
It reports parent verification separately from warm medians over 21 trials, including Python projection, comparison and response encoding.
The separate `receipt_ms` line times five complete Tika forks on the verified parent.
After each measurement it compares the full report and receipt byte for byte with ordinary replay.
The comparison excludes interpreter startup, source import, terminal output and external work.
With `--startup` the benchmark launches a fresh local review process and times the first Tika reply through the pipe.
That includes interpreter startup, the separately pinned test packet and the first edit.
Run with the same preloaded local evidence for comparison. The reader still verifies its signatures on each run.
With `--calls`, the benchmark first verifies the signed Tika review, then replays the second edit on the prepared parent 11 times.
The median covers question generation, answer validation, worker commitments and construction of the source report.
After each trial it checks that report against the signed comparison. The timer excludes that final encoding, path traversal and candidate execution.

```sh
ITL_ENGINE=rust python3 engine/review_benchmark.py
ITL_ENGINE=python python3 engine/review_benchmark.py
ITL_ENGINE=rust python3 engine/review_benchmark.py --startup
ITL_ENGINE=rust python3 engine/review_benchmark.py --calls
ITL_ENGINE=python python3 engine/review_benchmark.py --calls
```

## Replay compressed observations

The [history reader](src/timeout/history.rs) accepts a threshold, requested samples and a final clock.
Each observation follows a poll and must answer the request at that exact offset.
The final poll can be the poll that requested the last sample.
A stopped history retains its decision and cannot take more inputs.

For a shared clock the first trace is the live one.
An earlier observer may stop monitoring while the worker continues.
Every sample request proves that every arm still running saw a poll there.
The reader checks all arms on those polls, including any unavailable CPU readings, and rejects conflicting answers.
The caller must supply only arms that shared measurements on one occurrence.
The reader cannot establish which polls were omitted by the producer.

The [adapter](../llm-dlc/tools/loop_review/rules.py) accepts a batch of independent histories through `replay_many`.
A row contains the ceiling, stall window and a list of threshold and journal pairs.
A complete v1 journal has at most 512 samples.
Use `python3 llm-dlc/tools/loop.py tour --progress --html FILE` to reproduce the original signed stall example and its fork.
The runner remains responsible for all measurements and signals.

### Replay a complete clock

Use [Timeline::verify](src/timeout/timeline.rs) when the producer recorded every elapsed time on one worker, including the polls where no rule took a sample.
Supply the ordered clock, hard ceiling, observation window and the original arm followed by any previews.
The verifier applies the same transition as the writer, checks all requested readings and returns the final state of each arm for comparison with the producer's claims.
The first arm must cover the entire clock. A preview can finish early.
A repeated clock value still occupies a distinct position.

`timeline.replay(threshold, window)` searches the ordered polls for the next sample or ceiling decision.
It reuses a measurement only at that occurrence, including when the measured CPU value was unavailable.
`Trial::Missing` gives the first unsupported position and number of earlier samples reused.
`Trial::Complete` gives the number reused and any stop position and reason through the recorded end.
Positions start at zero. A worker still running at the original stop would need fresh evidence to determine its fate.
The [timeout example](examples/timeout.rs) checks the full state and indexed result against the Python worker on the same inputs.

For ordered comparisons, `Evidence::prepare_on` checks the original claims before returning a reusable step.
Passing an explicit clock permits comparisons on either side of the original threshold.
Absent clocks retain the conservative interval rule below. A list of sample times alone cannot establish the clock.

### Compare earlier thresholds

[Evidence::prepare](src/timeout/comparison.rs) replays the original and any complete preview on their common clock.
It checks both decisions and releases the sample arrays.
The retained interval starts at the preview threshold and ends just before its first sample, if any.
A poll omitted before the first sample could not have crossed the preview threshold.
For every threshold in that interval, the first request is therefore unchanged.
Subsequent polls exceed both thresholds and see the same progress state and observations.

Pass stages in order to a new `Sequence` for each independent proposal and history.
Outside the interval a short clock may still exclude an earlier stall.
A changed stop or missing evidence blocks dependent comparisons until the next independent history.
The [budget index](src/budget/sweep.rs) can deliver just the changed stages to this check with `sweep_stages`.
The caller binds the original threshold, clock, window and tolerance and keeps the outputs private until the entire sweep returns successfully.

### Search a grid of earlier thresholds

[`Index::window`](src/budget/sweep/window.rs) borrows the audited budget index.
The grid uses positive integer ticks and a fixed denominator. Its final multiplier must equal the baseline.
Protect whole groups, designate the non-passing rows whose exposure should remain and supply one criterion per changed stage.
Choose either a new elapsed-time crossing or room for an interval, for example using `Step::horizon()` on a checked clock.
A missing duration and a zero duration have different meanings.

With fixed caps and floor the effective limit never decreases as the multiplier rises.
An initially changed stage follows the request until reaching its recorded limit.
The search evaluates the actual floating-point rule at integer ticks and locates that restoration and any earlier loss of exposure.
The output retains the last exposed tick per matching stage, the feasible interval, missing measurements and counts at each restoration.
There is no allocation per candidate. Preserve the audit’s baseline violations and coverage alongside the result.

On a [captured history](../llm-dlc/tools/loop_review/window.md#start-with-the-reader-alone), run

```sh
ITL_ENGINE=rust python3 engine/review_benchmark.py --windows "$out/factory.loop"
```

The benchmark times both searches on prepared inputs including the Python rendering of step boundaries.
It compares complete results to the independent source search, checks both bounds and endpoints by scalar replay and verifies counts of changed requests, changed stages and passing crossings at all 3,001 ticks against a full sweep.
Only the recorded clock bound is used to assess room for an interval. A stopping decision requires the separate progress comparison.

## Fork a prompt

Run the [eight-turn example](examples/turns.rs) with the Python reader's cryptography dependency installed.
Use a new file on local storage. The commands below keep it under the repository's usual scratch location.

```sh
mkdir -p "$HOME/.cache/in-the-loop"
scratch=$(mktemp -d "$HOME/.cache/in-the-loop/engine.XXXXXXXX")
python3 engine/turn_oracle.py | cargo run --manifest-path engine/Cargo.toml --locked --example turns -- "$scratch/turns.itl"
```

The [bridge](turn_oracle.py) calls the existing [offline reader](../llm-dlc/tools/loop_review/turns.py) on its pinned stand-in receipts.
Python verifies signatures, thread and parent links, and computes the [full request commitments](../llm-dlc/tools/loop_review/turn_protocol.py).
They bind the signer, attempt, prompt, session, model, configuration and other recorded context.
Rust takes this verified projection as input. The local journal alone cannot establish attribution.

The example drops the response to its baseline commit, recovers the receipts using the pre-submit head and original inputs, then forks immediately before the edited prompt.
The [turn rule](src/turns.rs) decides which historical replies apply. It propagates uncertainty through both session and launch identities.
A request for a new answer is returned as data. No model is called.
The example checks the fork against both Python and a complete Rust replay.

| Turn | After the edit |
|---|---|
| 1 | Reuse the unchanged prefix |
| 2 | The prompt changed. A fresh answer is needed |
| 3, 5 | Depend on 2 |
| 4, 8 | Keep the recorded replies on an independent chain |
| 6, 7 | An interrupted turn and its dependent remain unresolved |

### Reproduce a prompt journal outside Rust

Run [the signed example](../llm-dlc/tools/loop_review/turns.md#check-a-recovered-prompt-edit) with `--save-journal`.
Its file is an ordinary [v1 journal](src/journal.rs). Use `journal::history` with rule `turns::Review`, one slot,
revision `turn-review/v1`, the report's `historySha256` as stream and `journal.head` from a trusted report.
The selection digest binds the ordered signed receipts. Identifiers are interned by first appearance, session before launch.
Requests and replies are 32-byte arrays. Every original turn has equal `before` and `requested`.
Groups hold 256 turns except for a possibly shorter final group.
The [portable implementation](../llm-dlc/tools/loop_review/turn_journal.py) regenerates the exact frames.

[Journal edits](src/journal/comparison.rs) preserve every slot and offset and return an owner with no store.
At each suffix position the observer borrows the original receipt with its batch head, plus the proposed decision and effects.
For [turns](src/turns/trace.rs), the head always names the original group. Each receipt digest covers compact JSON with these positional fields in order.

1. The literal `itl-turn-receipt/v1`, original group SHA-256, zero-based offset and request SHA-256 for this arm.
2. An array containing the lowercase outcome and the one-based blocking turn or null.
3. The retained reply SHA-256 or null, then an array of proposed request digests.

All digests in the receipt are lowercase hexadecimal. State digests cover compact JSON maps with keys in numeric order and zero-based offsets.
An interrupted or dependent turn contributes no retained reply. The proposed effects have no delivery identifiers.

Use `python3 engine/review_benchmark.py --journal` to time rebuilding and comparing a late prompt edit.
The benchmark checks every returned receipt and journal byte against the source-only implementation on 128 independent synthetic sessions.
It starts after importing commitments and classifying the turns from scratch. It excludes signature checks, files and external actions.

### Check a long turn stream

During capture the [recorder](src/stream/recorder.rs) runs the same stream rule as the verifier.
An append must start at the exact next offset. A misplaced batch or an embedded close leaves the cursor untouched.
Only the final message commitment survives replacement. Earlier messages appear as activities, including across batch boundaries.
The last slot at the limit remains provisional. If one more signal arrives, an invalid marker takes that slot. The recorder clears any earlier message commitment because it can no longer identify the last message.

The bridge holds one lock per live recording and releases it before encoding the result or calling the host.
The only export consumes the recorder. Dropping one earlier leaves a signed start with no supported reply.
The checkout sends up to 256 signals at a time and receives canonical event bytes at close.
Signatures and side effects stay with the caller.

Compare building a whole list at once with incremental capture using

```sh
ITL_ENGINE=rust python3 engine/review_benchmark.py --record whole
ITL_ENGINE=rust python3 engine/review_benchmark.py --record batches
```

Each process generates 49,000 synthetic tool pairs per trial and checks the resulting event bytes against one digest.
Seven trials measure generation through encoding and the portion after the last signal.
The maximum resident size includes the interpreter and imports. Linux reports it in KiB.
The times exclude signing, disk and model or tool execution.

During offline replay [`Stream::read`](src/stream.rs) consumes a fallible iterator of typed signals.
It keeps the current state, including identifiers of active and completed tools. It allocates no event tape.
The caller supplies a bound and the only close. An embedded close, decoding failure or overflow invalidates the reading.
An interrupted exchange still needs a well-formed suffix.

The [bridge](bridge/src/observations.rs) borrows the original bytes of a closing frame.
It checks up to 100,000 signals using the same label, arity and lowercase digest decoder as live capture.
Borrowed ASCII strings exclude escapes, and the array may contain no whitespace.
The host checks canonical metadata around that exact byte span and verifies the signature over the **whole original body**.
Only after that check can the reader compare the result to the signed assessment.
Neither frame transport nor local signature verification establishes provider identity.

Measure signature verification through a complete prompt edit and export with

```sh
ITL_ENGINE=rust python3 engine/review_benchmark.py --read-turn
ITL_ENGINE=python python3 engine/review_benchmark.py --read-turn
```

Each process signs two synthetic turns with 98,004 signals apiece. One contains ordinary activity and the other 49,000 tool calls with paired results.
The first median measures an individual receipt, including both signatures. The second starts with a pinned parent packet, verifies the original turns, checks that a new prompt needs a fresh reply and compares every byte of the exported fork.
Both use one warm-up and seven trials, excluding signing, startup, file I/O and any real inference.
See the [measured comparison](../llm-dlc/loops/getintheloop-north-star-2-results.md#how-much-of-a-signed-turn-must-python-decode).

Use this synthetic stream to measure conversion, validation, tool tracking and return of the assessment.
It contains 49,000 tool calls with distinct commitments and paired results.
The measurement starts with ordinary Python lists in memory and includes the bridge request encoding.
It excludes generation, reading and verifying signed receipts, process startup and any real tools.

```sh
ITL_ENGINE=rust PYTHONPATH=llm-dlc/tools taskset -c 6 python3 - <<'PY'
from resource import getrusage, RUSAGE_SELF
from statistics import median
from time import perf_counter
from loop_review import digest, encode, native, turn_protocol

assert native.library()
events = [["thread", digest(b"thread")], ["start"]]
for i in range(49000):
    key = digest(str(i).encode())
    events.extend([["begin", key], ["end", key]])
events.extend([["message", key], ["complete"]])
end = dict(events=events, stream=digest(b"stream"), exit=0, answer=key, success=True, elapsedNs=100)
times = []
for _ in range(7):
    t = perf_counter()
    result = turn_protocol.assess(dict(resume=None), end)
    times.append((perf_counter() - t) * 1000)
    assert result["status"] == "complete" and result["tools"] == 49000
print(median(times), getrusage(RUSAGE_SELF).ru_maxrss, digest(encode(result)))
PY
```

Five alternating process pairs compared the release bridge at `4e05a369ffb5` with direct decoding.
On CPU 6 of the same shared virtualized AMD Ryzen AI Max+ 395 with Python 3.14.4 and rustc 1.99.1, the median of the seven-trial medians fell from 65.83 to 36.55 ms.
Median peak process memory on Linux, including the generated lists and interpreter, fell from 68.26 to 55.36 MiB.
All ten processes produced assessment digest `eaedc51d0cec06cfa79533bf84a38011851af3dbfc8e0abaddc3c264098238a5`.

### Replay changes across shared contexts

The [causal rule](src/causal.rs) takes ordered positions and opaque context IDs.
A step reads the current values of every ID it names. Some are read-only and the others are updated together.
An unsupported decision leaves its first cause and the most recent propagation position on each updated context.
At a join, the earliest cause wins. For two paths from the same cause the earlier incoming position wins.
No comparison runs on an input already blocked by an earlier change.

Use `causal::Review` as a journal rule or replay a projected range against `causal::State`.
The projected positions may skip unrelated records. They must increase strictly and fit inside the requested range.
The range reader validates every position before updating state.
A resumed projection needs the previous range boundary and the blocked contexts, with the same mapping of external identities.
The application must authenticate the earlier prefix and check compatibility of the policy.

The [session adapter](../llm-dlc/tools/loop_review/sessions.md) compares several thresholds in one batch.
It checks the actual decision rule on supported inputs and replays a branch with the reference if the two disagree.
Use `--audit` on restart to check the whole original prefix and the final state with the source-only replay.

### Find every threshold that changes a decision

Use [`causal::regions`](src/causal/ranges.rs) for a pure comparison with one unsigned integer parameter.
Give each step the contexts it reads and writes and its original predicate result.
`Test::AtLeast(value, recorded)` asks if `value >= bound` still equals `recorded`.
`Same` and `Changed` denote unconditional agreement and divergence on supported inputs.
Check the historical branch and the meaning of the predicate separately before using the result.

```rust
use itl_engine::causal::{survey, Outcome, Step, Test};

let steps = [
    Step { position: 2, reads: vec![], writes: vec![5], test: Test::AtLeast(100, false) },
    Step { position: 7, reads: vec![5], writes: vec![9], test: Test::AtLeast(50, false) },
];
let ranges = survey(&steps, 0, u64::MAX, |_, outcome| {
    let changed = outcome == Outcome::Changed;
    (changed, [changed as u64, (outcome == Outcome::Dependent) as u64])
}).unwrap();
assert_eq!(ranges.len(), 2);
assert_eq!((ranges[0].last, ranges[0].earliest, ranges[0].totals), (100, Some(2), [1, 1]));
assert_eq!((ranges[1].first, ranges[1].totals), (101, [0, 0]));
```

The second comparison would distinguish 50 from 51, but the first has already blocked those inputs.
Each context carries the interval where its inputs still agree. A join intersects all incoming intervals before updating any contexts.
On that intersection a test can switch at most once. Outside it the outcome is always dependent.
The whole domain therefore needs at most four entries per step, including its initial outcome.
All changes at one threshold apply together. Sparse context identifiers, gaps and read-only parents work exactly as in scalar replay.

`regions` returns the initial outcomes and ordered replacements at subsequent boundaries.
`survey` also sums the adapter's unsigned weights and tracks the earliest marked journal position.
The adapter may mark any outcome. Overflow invalidates the survey.
Two neighboring ranges can have the same counts and earliest marker but affect different occurrences.
For a detailed cause path, call `Review::replay` with any bound inside the selected range.
These operations assume that the candidate changes only the comparison, leaving context routing and historical order fixed.

Run the [threshold example](examples/thresholds.rs) with

```sh
cargo run --release --locked --offline --manifest-path engine/Cargo.toml --example thresholds
```

It checks every range against an analytic result and seven against complete replay.
The measurement covers the survey in memory on predecoded inputs. It excludes the checks and dropping the result.

## Compare resource limits

### Find the first unaffordable request

[Ledger](src/resources/ledger.rs) is the rule for sequential integer reservations.
Use one slot per independent account. `Reserve(amount)` emits one reservation on admission.
Only a `Settle` naming that partition offset can close the reservation.
A charge cannot exceed the amount reserved. A failed settlement leaves it pending.
An unaffordable reservation ends the observed sequence. Equality fits, including zero.
The [tracked writer](#recover-pending-effects) recovers the original amount and effect ID after interruption.
The ID identifies a reservation. Reconcile any outside operation separately before deciding whether to issue new work.

For completed observations, `Index::new` replays the same rule.
An `Entry` gives the reservation and the eventual charge, or `None` for a recorded refusal.
Keep any unresolved request on the journal side.
The index stores prior spend and each strictly increasing maximum of prior spend plus reservation.
Only those maxima can become the first refusal under a lower ceiling.
A higher ceiling can make a historical refusal affordable, at which point there is no evidence for a charge.

* `compare` uses binary search over the maxima and returns the number of preserved gates, retained charge and first change.
  A changed input at that position invalidates the measurement itself. An edit beyond a divergence is unavailable.
* `ranges` emits maximal inclusive intervals in order, in time proportional to the number returned.
  Even if prior spend plus the refused amount exceeds `u64::MAX`, every representable ceiling still has an answer.

The [script adapter](../llm-dlc/tools/loop_review/model-budget.md#compare-every-ceiling) supplies the operator measurements and checks the exact ranges against a separate ordered scan.
To [compare the index with scalar replay](examples/ledger.rs) on 200,001 synthetic observations, run

```sh
cargo run --locked --offline --release --manifest-path engine/Cargo.toml --example ledger -j 2
```

The example times construction, 300 independent scalar and indexed comparisons, and listing all intervals separately.
It compares every proposal and both endpoints of every interval outside the timed sections.
No storage, prompt processing or external work enters these measurements.

### Establish which reservations overlapped

Give each sequence of claims its own slot in the [occupancy ledger](src/resources/occupancy.rs).
Each claim lists all still active numbers in increasing order.
A missing receipt still costs a slot. Optional charge identifiers must be interned consistently across the stream and its snapshots.
Once seen, a charge stays bound to the claim through intervening unknowns.
The ledger rejects a reappearing number, an identity change or an impossible clock.
The first refusal ends an import. The last accepted state is still available for a corrected branch.

An admission cannot precede the start or finish of a peer that has already released.
That lower bound survives missing clocks, restarts and later admissions.
For example, suppose claim 1 finishes at 10 and is absent from claim 2, whose only clock is its start at 12.
Claim 3 cannot have been admitted at 5 even though the admission time of claim 2 is missing.
The ledger keeps only the latest active set and the lower bound.

`occupancy::project` accepts records in stable identity order and restores the claim sequences.
For records with no claim sequence, it indexes comparable intervals by finish as they start.
A peer must have started strictly before admission and finished strictly after this start.
The query skips all peers that ended in the intervening delay.
Equal admission and start ticks with positive duration form simultaneous groups.
Their presentation order gives no member priority. The bridge limits output to two million peer links and 32 MiB.

Run the [predecoded experiments](examples/occupancy.rs) with

```sh
cargo run --release --locked --offline --manifest-path engine/Cargo.toml --example occupancy
```

Each reports a median over eleven trials on one thread.
The first checks all 699,972 peer links during timed replay of 100,000 claims.
The second supplies the same claims in reverse order with fixed reservations and a tighter limit on every dimension.
It times building the admission index and retrieving the first review, then checks every charge and decision outside the timer.
The third builds a fresh interval index for 50,000 simultaneous starts and 50,000 delayed starts.
It checks the complete empty overlap lists, order and one tie group after timing.
These timings exclude decoding, storage and dispatch.

### Compare demand with ceilings

The [resource gate](src/resources.rs) works on slots, a fractional rate and an integer size.
It accepts a tolerance for the combined rate. An individual request must fit strictly.
Each observed demand is either exact or a lower bound on each dimension.
A lower bound can establish a conflict. It cannot establish a fit after tightening that dimension.
A missing observation occupies its own position in every result.

Use `resources::Gate` as a journal rule to review one observation at a time.
An inconsistent baseline is a refusal. Accepted events update the counts and first conflict offset.
The rule allocates no resources and issues no requests.
For independent alternatives, `resources::Index` checks a complete tape once and uses the same decision function for every edit.
It also checks disjoint groups of simultaneous observations against their common base.
The order inside such a group is unknown. Counting individual conflicts alone can understate the minimum.

The index sets aside members already in conflict.
Each survivor costs one slot, its own rate rounded down to whole units and the size beyond the common base.
For each attainable slot count and whole rate, the search retains the least total size.
The largest subset that fits gives the minimum additional exclusions.
Two overlapping populations can each have a different best subset.
The search stops above 50,000 distinct states and returns no partial result.
A sweep reuses the decision buffer across proposals and returns only summaries.

For a population labelled 0 or 1, [`Index::protect`](src/resources/protect.rs) pairs each proposal with a relaxation covering its visible demand.
It selects the first peak for each dimension, considering individual observations before unordered groups.
If any member carries the label, that member could have arrived last and the entire group's demand contributes to the peak.
The index evaluates each distinct triple once per call across both arms.
It reports the original summary, the returned limits, their summary and how many labelled observations were positively preserved.
The caller accounts for labelled positions without evidence. No visible demand for the label means no basis for a counterproposal.
Use `python3 engine/review_benchmark.py --protection jobs.loop` to measure 300 pairs and check all 600 summaries against scalar replay.

### Compile a history of admissions

[admissions::compile](src/resources/admissions.rs) takes occupancy records in stable input order, one optional request per position, an interned charge table, the comparison mode, a rate tolerance and the maximum number of peer links.
It returns the ready-to-query index and a baseline mapping each request to its visible peers and demand.
Baseline positions refer to the original input. Read index results in the permutation given by `order`.
In slots-only mode omit every budget and leave rate and size at least one when comparing limits.
A missing request occupies an unknown position and requires an ungrouped interval.

A snapshot binds the claim's interned charge to its first probe and checks every visible active charge against its owner's request.
A second probe can increase the required headroom. Each reported available size must cover that probe and the physical floor.
A complete snapshot counts active charges even where the corresponding requests are unavailable.
For a request without a snapshot the gate uses only known peers, rounding their individual rates down and requiring eligible sources for those observations.
A sequence still determines the full slot count. An unavailable source leaves the demand visible and the outcome unknown.

Size arithmetic is checked. The index requires the active rate sum to be exact and adds the current request separately.
A precision error lets the caller reproduce the comparison under its own summation semantics.
A failed compilation returns no usable gate.

The [adapter](../llm-dlc/tools/loop_review/reservations.py) maps these populations to historical passes and jobs outside the declared scope.
The [occupancy adapter](../llm-dlc/tools/loop_review/occupancy.py) interns groups, streams and charge pairs before calling the ledger.
The original readers supply the source checks, v1 report identities and an independent scalar comparison.
One projection covers both the worker chart and joint resource edits.
Use `python3 engine/review_benchmark.py --occupancy jobs.loop` on a capacity import to time both reports after decoding.
The benchmark checks both results against scalar replay. It measures rebuilding the projection and first report separately from querying the prepared index.
With `PYTHONPATH=llm-dlc/tools`, use the [private history](../llm-dlc/tools/loop_review/capacity.md#compare-hundreds-of-proposals) as follows.

```python
from loop_review import files, reservations

data, sha = files.read("jobs.loop")
review = reservations.Review(data, sha, ["test"], require_source=True)
plans = [{"workers": n, "cpus": 12, "memoryGiB": 48} for n in range(4, 14)]
summaries = review.sweep(plans)
assert summaries[4] == review.report(**plans[4], audit=True)["summary"]
```

Keep the checked input read-only while the index is in use.
The sweep checks the first summary of each block of 32 against full scalar replay.
The report audit compares every byte, including individual decisions, ties and source gaps.
The packaged reader uses the scalar path throughout.

## Port one decision

1. Isolate the Python decision and retain it as an oracle. Capture only the inputs it actually read, with their units, presence, order and identities. [Timeout adapter](timeout_oracle.py)
2. Implement [Rule](src/lib.rs) over typed inputs, immutable configuration and a small default state. Keep wall time, external calls, randomness and mutable globals outside. Return a refusal as a decision. Record a result as another input. [StepProgress](src/timeout.rs)
3. Give each atomic set of facts one slot. Intern external identities to dense u32 slots before replay. Keep the mapping stable with the input tape. Histories sharing a budget belong together, or need explicit reservation requests to a separate owner.
4. Feed contiguous slices to `Owner::replay`. The caller supplies the first zero-based partition offset. A gap, repeated batch or invalid slot rejects the whole slice before transition. Offsets catch delivery mistakes at batch boundaries. Domain duplicates at new offsets are the rule's responsibility.
5. Check decisions, ordered effects and state against the oracle before changing the rule. Fork at a known prefix with `Owner::branch` for a sparse edit or `Owner::fork` for an independent full copy. Apply a changed input only to the branch. Rebuild from the start for a different implementation.

The hot path uses a flat state array, monomorphized calls and a reused effect buffer.
The observer borrows requests only until the next event.
There is no dispatch service in the replay API.
Rust cannot prevent user-supplied code from performing I/O. Only run trusted rules and observers.
The [contract tests](tests/event_engine.rs) also run through the repository's tiered suite.
Keep the crate in this checkout so Cargo can find those tests and the shared SHA-256 implementation.

### Compare two small edits to a warm prefix

Use [`Owner::branch`](src/branch.rs) when a proposal touches only a small fraction of the slots.
It borrows the same immutable rule and parent table.
The first input to a slot makes one independent copy of that state.
Each subsequent access costs a lookup in a sorted map of the touched slots.
No table or effect buffer is copied at construction.

```rust
let mut original = prefix.branch();
let mut candidate = prefix.branch();
original.replay(prefix.next_offset(), recorded, observe_baseline)?;
candidate.replay(prefix.next_offset(), edited, observe_candidate)?;
original.compare(&candidate, |id, before, after| {
    if before != after {
        changes.push(id);
    }
})?;
```

The [turn example](examples/turns.rs) compares an edited prompt against a replay from the same verified cut.
Compare the requests and decisions in the observers as well.
Equal final states can hide different work.
`compare` checks parent identity and equal final offsets before calling the visitor.
It visits the union of touched slots in ascending order, once per slot.
When an edit routes an event to another slot, both slots participate.
The caller is responsible for matching the input context and for defining equality on observable state.

`touched_states()` compares a single branch to its starting prefix.
`into_owner()` moves updated slots and copies the rest to detach a candidate from its parent.
Use `fork()` directly for a long suffix that will visit most of the table.
Dense replay avoids a map lookup on each input.
All three paths check the complete batch before transitioning and leave external dispatch to the caller.

To measure both approaches, run the [branch benchmark](examples/branches.rs).

```sh
cargo build --manifest-path engine/Cargo.toml --release --locked --example branches
taskset -c 6 engine/target/release/examples/branches
```

It processes one million lease events into a 16 MiB table with 262,144 slots and changes the next decision by redirecting one tick.
The remaining 255 events concentrate on that slot or spread over the table.
Each process alternates 31 trial pairs after a warmup pair.
The clock starts before creating the fork, includes accepting the input and recording its result, and ends before teardown.
The observation vector is preallocated. Generating inputs, preparing the prefix, disk and dispatch are excluded.
After each trial the benchmark checks every offset, decision, request, final state and unchanged parent slot against scalar execution.

On 16 December 2026 on CPU 6 of the shared virtualized AMD Ryzen AI Max+ 395 host with rustc 1.99.1, three invocations gave the following medians of the trial medians.
Each time includes fork creation. Sub-microsecond results include clock overhead.

| Slots reached | Method | Through first input | Through 256 inputs | Emitted intents |
|---|---|---:|---:|---:|
| 1 | Dense copy | 740.05 µs | 742.41 µs | 140 |
| 1 | Sparse branch | 0.72 µs | 2.90 µs | 140 |
| 256 | Dense copy | 766.96 µs | 784.90 µs | 256 |
| 256 | Sparse branch | 0.69 µs | 26.90 µs | 256 |

Once the first event had run, the remaining scattered inputs cost 26.29 µs on a sparse branch and 17.48 µs on the dense table.
Most of the saving came from avoiding the initial copy.
The state checksums were `94de2445b01421be` and `200bbe92cb22b068` for the two layouts of events.

## Commit and recover

[Journal](src/journal.rs) is a reference implementation of the durability boundary.
It keeps a private owner. One call to `commit` computes a group, checks input serialization, writes one frame and waits for `Store::persist`.
The caller supplies a complete batch and owns the size and latency policy.
A failure consumes the writer without returning any speculative state or receipt.
Treat a lost acknowledgement as uncertain. Inspect the original storage before attempting more work.

* `Local` creates a new private file on Unix, takes an exclusive advisory lock, syncs the directory and calls `sync_data` for each frame. Cooperating writers must use the same file.
* `Committed::head()` and `receipts()` borrow the committed values. `requests()` identifies each request by the batch digest, offset and ordinal. Preserve those keys across delivery attempts. A receipt establishes a committed request only. Consumers must track external acknowledgements and reconcile ambiguous attempts separately.
* `recover` streams the log and checks every decision, request and touched slot at each batch boundary. An external `Head` detects rollback to an earlier intact frame. Without that pin it can only check internal consistency. Partial frames fail closed and remain on disk.
* `history` requires a pin and retains decoded groups for offline review, including original effect IDs. `History::prefix(n)` builds a warm owner after n inputs. Reuse it across candidate suffixes. `Journal::resume` reopens a file for writing only at a verified head.
* `History::into_revision(sha256)` consumes a verified full history and retains the original groups and receipts through that committed head. It rebuilds the owner at the selected boundary. Unknown revisions fail. An earlier revision gives no authority to change the journal on disk.

The v1 frame is a little-endian u32 payload length, up to 16 MiB of payload, then 64 lowercase ASCII hex digits of its [SHA-256](src/digest/sha256.rs).
The first payload is compact JSON `["itl-journal/v1", identity, rule]`.
Each subsequent payload begins with `[parentSha256, firstOffset, events]`, followed by one `[decision, effects]` per event and one `[slot, state]` per touched slot in ascending order.
LF separates rows with no trailing LF.
The writer rejects literal line feeds inside any encoded row, including raw JSON in the rule, decisions, effects and states.
Ordinary strings containing newlines round trip through JSON escaping.
The parent digest commits to the exact preceding bytes, including batch boundaries.
Keep the rule, configuration, slot mapping and encoding stable for the revision. Use lossless deterministic serializers and sorted maps.
Before committing inputs or returning a snapshot pin, the writer decodes the values and checks both value equality and the exact re-encoded bytes.
The first check catches fields skipped by the codec. The second catches a decoder that normalizes a signed zero.
Receipts take ownership of the serialized effects. The rule can emit requests that do not implement `Clone`.
Recovery discards those values unless a caller requests the history or outstanding effects.
Rules still own the meaning of their values and must exclude mutable shared state and lossy formats.
Keep large artifacts outside the log and bind their digests. Store pins independently.
The format is for local experiments with trusted inputs. It provides neither access control nor proof of origin.

### Resolve an uncertain append

Before submitting a batch, retain its ordered inputs and the current head independently.
After a lost acknowledgement, call `Journal::resolve(path, identity, rule, &previous, &inputs)`.
The local writer locks the file and checks the original chain through the previous head.

| File after that head | Result |
|---|---|
| Ends immediately | A writer at the previous head and no new receipts |
| Exactly the submitted batch | A writer at its successor and the original decisions and request IDs |
| Partial frame, different inputs or outcomes, or additional bytes | Error, no writer, file left intact |

Both successful paths sync the file and keep the writer lock.
Resolution never appends, truncates or dispatches. It assumes cooperating writers and intact storage.
A missing frame cannot distinguish an uncommitted append from storage loss.
Record the returned head independently and reconcile any external effects before acting on a recovered request.
The [turn example](examples/turns.rs) exercises the second case with a discarded response.

### Commit a batch to an external store

Use [Conditional](src/journal/conditional.rs) with a [SingleFlight](src/journal/pending.rs) rule when the acknowledgement will arrive later.
It uses the same v1 encoder, transition, effect IDs and pending snapshot as a synchronous [Journal](src/journal.rs).
The store must accept the entire frame atomically at its exact predecessor, preserve its bytes and fence competing writers.
The engine has no connection to the store.

```rust
use itl_engine::{Event, journal::{Conditional, Identity}, resources::ledger::{Input, Ledger}};

let id = Identity { stream: "two-accounts", revision: "ledger/v1", slots: 2 };
let mut partition = Conditional::new(id, Ledger { limit: 10 })?;
let mut bytes = partition.header().to_vec(); // local stand-in for a store
let previous = partition.head().clone();
let events = [Event { run: 0, input: Input::Reserve(4) },
              Event { run: 1, input: Input::Reserve(7) }];
partition.stage(previous.next, &events)?;
let (proposed, frame) = partition.proposal().unwrap();
let accepted = proposed.clone();
let cut = bytes.len();
bytes.extend_from_slice(frame);
assert_eq!(partition.slots().len(), 0);

// The reply was lost. A fenced read returns the next bytes and their head.
let decisions = partition.resolve(&bytes[cut..], &accepted)?.unwrap();
assert!(decisions.iter().all(Result::is_ok));
assert!(partition.slots().eq([0, 1]));
```

First establish the exact header at the store and independently retain the committed head.
Send the proposal only to the conditional store. A tentative frame includes its outputs but grants no permission to act.
Keep the proposal until the store confirms it or definitively excludes it.
Call `confirm(&accepted)` on an authenticated durable acknowledgement for the exact submission.
If the reply is uncertain, give `resolve` the complete suffix at the last confirmed boundary and its independently checked head.
An empty suffix at that head can race the write. Recheck later or retry the same bytes under the same condition.
Use `cancel` only before submission or after a definitive exclusion.
On any mismatch the old committed and tentative views remain intact.

Each touched state is cloned once per batch and must be independent.
The writer keeps only the final outstanding group per changed slot. Settling a request and issuing the next one in the same batch preserves the new request's original offset.
Snapshots while waiting include only confirmed work.
Use `Conditional::open(reader, id, rule, &pin)` on a complete fenced journal to reconstruct all outstanding requests after a restart.
Exclude stale writers and resolve any previous append before continuing. Reconcile each request against its sink before acting.
The store may count transactions or hash whole frames. The engine head counts **events** and hashes the **payload**. Check both positions at the adapter.

### Recover writer ownership

The event head can stay fixed across many writer changes.
Use [handoff](src/journal/handoff.rs) to recover the separate ownership register before [restarting a conditional writer](#restart-a-conditional-writer-from-a-record-stream).
The register consists of a generation and a unique 32-byte stamp in lowercase hex.
The store checks the generation in the same transaction as each append.
It must reject overflow, forbid resets and keep the registration fixed throughout.

At installation, save `Record::register(header_sha256, initial_stamp)?.encode()` before creating generation zero under the same header and stamp.
Keep the directory private, stable and exclusive to this supervisor.
Open it under a lock that survives replacement of the saved file.
Each replacement must sync its bytes, install them atomically and sync the containing directory.
A missing or malformed record stops recovery.

```rust
use itl_engine::journal::handoff::Record;

let record = Record::open(header_sha256, &saved_bytes)?;
let observed = connection.fenced_owner()?;
let grant = record.acquire(&observed, fresh_stamp,
    |bytes| local.replace_and_sync(bytes),
    |previous, requested| connection.compare_and_swap(previous, requested))?;
```

Keep the lock through the return from `acquire`. Discard the connection on error.
The swap must return success only to the connection that actually changed the register.
An identical duplicate must fail. After success, read the journal through a new fence, then reconcile the sink before resuming.
A previous writer could have committed just before losing ownership.

| Durable state | Fenced observation | Next swap |
|---|---|---|
| Settled | Current grant | Request a fresh successor |
| Prepared | Predecessor | Retry the same successor, even if an old operation may still arrive |
| Prepared | Requested grant | Request a fresh successor to fence the possible owner |
| Either | Anything else | Stop |

For asynchronous hosts, `prepare` computes the attempt. Save its encoding before sending the swap.
On a fresh acknowledgement use `confirm` and save the settled record before releasing the connection to the writer.
A restart needs only the last saved record.
The body is the compact JSON array `["itl-writer/v1",header,[generation,stamp],pending]` with an optional successor pair or `null`, followed by LF and the body's lowercase SHA-256.
The checksum detects damage. The host must protect the record and the remote register from substitution or rollback together.
A grant fences cooperating writers at the store. External actions need their own reconciliation.

Run the [in-memory schedule](examples/handoff.rs) with `cargo run --manifest-path engine/Cargo.toml --release --locked --example handoff`.
Each turn reopens the record, including when a delayed swap wins between the fenced read and an exact retry.
[Measurements](../llm-dlc/loops/getintheloop-north-star-2-results.md#what-if-the-supervisor-loses-the-grant-reply)

### Restart a conditional writer from a record stream

When the store gives you individual records, use [Recovery](src/journal/conditional.rs).
Keep the pending snapshot, its independently trusted pin and the exact engine and store positions together.
Start a fenced read after the store position. Check that boundary even when the response has no records.

```rust
use itl_engine::journal::Recovery;

let mut read = Recovery::from_snapshot(id, rule, snapshot, &snapshot_pin, &base)?;
for record in successors {
    read = read.push(&record?)?;
}
let writer = read.finish(&end)?;
```

Here `base` and `end` are authenticated engine heads. The snapshot includes pending effects and must be at exactly `base`.
For a full read, validate the registration and use `Recovery::new(id, rule)` before the first batch.
Each call consumes one complete frame with any number of events. The engine borrows the frame and retains only its working buffers, state and outstanding requests.
Only finish after the store has confirmed the complete read. A truncated response, changed boundary or transport error requires discarding the reconstruction.
The original offsets, effect IDs and logical byte positions survive restart. The skipped records need a separate full audit.
As with `Conditional::open`, the host must establish exclusive ownership and reconcile any earlier uncertain submission and sink observations before acting.

Run `cargo run --release --locked --offline --manifest-path engine/Cargo.toml --example pending -- stream` from the checkout.
The example keeps a simulated store in memory and compares complete recovery with the last checkpoint plus one frame, checking every outstanding request and the final snapshot.

### Compare whole policies

Use [budget::sweep::Index](src/budget/sweep.rs) to ask about multiple alternatives to the same baseline.
A row can support a budget, a threshold comparison, both or neither. Keep the original positions even for unsupported rows.
Use `Index::new` to require every supported baseline arm to match.
Use `Index::audit` to retain the other observations when an original limit, stage or signal is inconsistent.
It returns the positions of every violation and withholds both arms at each of those positions.
Always report those violations alongside the counts.

`Index::review` visits each decision in order and returns the same counts as one entry in `Index::sweep`.
The visitor can read the effective limit, the operand that supplied it, the usable signal and the stages of the request.
A product wins a tie with the floor, a request wins a tie with its ceiling and an explicit stage limit wins a tie with the request.
This lets a reader reconstruct a typed receipt when two equal numeric operands have different representations.
A combined edit may leave a supported request unchanged while lacking the signal needed for a verdict.
A pure threshold edit with that same missing signal has no comparison to display.

Each proposal carries two masks for up to 64 groups, one protecting their limits and signals and the other declaring intended differences.
Individual protected positions take precedence. One marker array serves the entire batch.
The hot loop examines individual stage limits only on changed requests. A crossing counts once per observation, even with several affected stages.
An unsupported request can still support a pure signal edit on the original observation.
A changed request leaves both the signal and any linked decision unresolved.

The [factory adapter](../llm-dlc/tools/loop_review/README.md#compare-many-time-policies) checks the full recording and maps names to ordinals first.
It uses scalar replay for values outside the compiled numeric domain, including negative zero.
[The script interface](../llm-dlc/tools/loop_review/timing.py) borrows one immutable history.
Use `timing.Review(history, pin).review(policy)` to inspect full decisions and keep the reader for further proposals.
The [bridge](bridge/src/budgets.rs) returns a JSON summary followed by one 13-byte record per position and one byte per visible stage.
Python restores the operand types, gaps, original evidence and v1 commitments.
Use `files.review` when including inbox observations or a parent policy.

Run `python3 engine/review_benchmark.py --budgets HISTORY` on a [captured history](../llm-dlc/tools/loop_review/README.md#change-a-rule).
The benchmark checks the entire encoded report and receipt digest against the Python reference.
It times constructing the index with a first proposal, reusing it and producing a receipt separately.
All three start from the decoded input. Select each reader with `ITL_ENGINE=rust` or `ITL_ENGINE=python`.

With `--progress HISTORY` the benchmark uses the same [300 policies and optional clock checks](../llm-dlc/tools/loop_review/progress.md#compare-stops-across-many-proposals).
The native measurement is the median of 31 prepared batches. The reference measurement runs once and includes full v1 report and receipt construction for each policy.
Both print the digest of the same ordered summaries. Import and the native reader’s sampled full comparisons are outside those timings.

To measure a prepared batch, call `Sweep.compare` repeatedly with complete policies. The command additionally checks a sample by full replay and hashes the complete comparison.

### Keep several versions without replaying the earlier ones

The [series writer](src/series.rs) stores original bytes, including signatures, delimiters and exact number spellings.
Use `push(file)` for an independent file or a new branch. Its content-defined boundaries can find identical blocks after an insertion.
Use `advance(suffix)` for the bytes since the last cut. It continues the incremental digest and stores the new bytes in consecutive blocks.
A stream started with `advance` needs at most one range to describe the entire prefix, even for a million identical bytes.
Alternating the operations retains the last whole file's run list until the next `push`.
The writer keeps a dictionary of distinct literal bytes. No registry, filesystem or application types are required.

```rust
use itl_engine::{series::{Series, Writer}, sha256};

let mut writer = Writer::default();
let (first, mut bytes) = writer.advance(b"start\n").unwrap();
let (last, extra) = writer.advance(b"finish\n").unwrap();
bytes.extend(extra);
let pin = sha256(&bytes); // send this pin independently
let series = Series::open(&bytes, pin).unwrap();
assert_eq!(series.restore(0, first.sha256, 64).unwrap(), b"start\n");
assert_eq!(series.restore(1, last.sha256, 64).unwrap(), b"start\nfinish\n");
series.audit(64).unwrap();
```

The writer returns each new fragment once. Retain an independent pin after persisting complete fragments.
After losing an append, reopen the pinned prefix and call `resume()` to recheck the last member and rebuild the dictionary.
Never infer a committed boundary from EOF. A shorter series can itself be well formed.
Opening checks the entire transport hash and framing, with work proportional to the encoded size.
Restoring checks the position, size limit and requested member digest. It walks literal slices directly.
Audit checks all recorded digests in order and charges each member's expanded length against the caller's byte budget.
To audit growing files efficiently the reader looks ahead one member.
It retains the running hash at the last identical block of the common prefix and finishes the current member on a copy.
A changed or reordered block ends reuse. When the next common prefix ends before the retained position, the reader starts that next member from scratch.
The series has no filenames, permissions, issuer, chronology or disclosure policy. Share only when every member may travel together.

#### ITLSER01 format

* Eight ASCII magic bytes `ITLSER01`, then 1 to 65,536 members up to EOF. All integers are unsigned little endian.
* A member starts with 32 raw SHA-256 bytes for the complete original file and a 64-bit expanded byte count, at most 256 MiB.
  Instructions follow until exactly that many bytes are accounted for. Empty members have no instructions.
* A 32-bit instruction from 1 through 8,192 stores that many literal bytes and adds them as one block to the series dictionary in encounter order.
  A literal shorter than 512 bytes must finish its member.
  The dictionary has at most 2³¹ − 1 blocks. Duplicates occupy distinct positions.
* A 32-bit instruction with its high bit set has a positive count in its low 31 bits. The next 32 bits give the first zero-based dictionary position.
  Copy that many consecutive, already defined blocks. They can include literals earlier in this member. Copies add no dictionary entries.
  Reject any other instruction, out-of-range reference, overrun, partial member or trailing data.

The chunker only affects transfer size. Readers need no chunking heuristics to verify any writer's bytes.
The [example](examples/series.rs) measures 128 generated cuts or one cut per LF in an optional small local input.
It times audit separately and checks every cut against a full hash outside the timed section.

```sh
cargo run --release --locked --offline --manifest-path engine/Cargo.toml --example series
```

### Check overlapping journals

The [copy planner](src/journal/copies.rs) takes the length and SHA-256 of every submitted file, in any order.
Compute these commitments yourself or audit the entire pinned series first.
The log must start with a common registration and allow interruption at any whole record.
Replay each requested copy under the same rules. Give the planner every verified boundary, starting with the registration.
Each cut commits to the **entire prefix**, including the framing. A digest of the last record alone cannot stand in for it.

```rust
use itl_engine::{journal::copies::{Cut, Plan}, sha256};

let cut = |b: &[u8]| Cut { bytes: b.len() as u64, sha256: sha256(b) };
let start = cut(b"open\n");
let yes = cut(b"open\nyes\n");
let no = cut(b"open\nno\n");
let mut plan = Plan::new(vec![start, yes, no, yes]).unwrap();
// This example already knows the boundaries. A real importer must
// authenticate every record and check its transition before accept.
assert_eq!(plan.next_copy(), Some(1));
plan.accept(1, &[start, yes]).unwrap();
assert_eq!(plan.next_copy(), Some(2));
plan.accept(2, &[start, no]).unwrap();
let tree = plan.finish().unwrap();
assert_eq!(tree.copies, [0, 1, 2, 1]);
assert_eq!(tree.forks, [(0, vec![1, 2])]);
```

The planner visits the largest uncovered copy first. All remaining files are at most as long, so this file cannot be a strict prefix of any of them.
A duplicate or shorter copy is covered only by a matching verified cut. Every distinct maximal path needs exactly one replay.
Copies on opposite sides of a split each undergo full replay. Their common positions appear once in the tree.
Each position references the supplying copy and one-based record count, so an application can project its own observations.
Neither a failed path check nor a reordered response changes the plan. `finish` refuses while any file remains unresolved.
The importer still owns signature checks, limits, any per-copy metadata or EOF obligations, and the decision on what to do with a split.

### Inspect pending requests across copies

Use [`journal::timeline::audit`](src/journal/timeline.rs) for a series of v1 binary journals under a [single-flight rule](#recover-pending-effects).
Supply the expanded byte budget, identity, rule and **one independently retained journal head per member**, including any shorter or duplicate copies.
The original head binds the event count and final frame. The series pin binds the transport. Audit checks both.

The reader streams each requested member across literal blocks into the regular frame verifier.
The journal header is the first position. Each subsequent position is a complete commit, which can contain several events.
The projection applies the writer's settlement checks in event order and saves only the final change for each affected slot per frame.
A rejected reply leaves the original request outstanding. A valid reply on one side of a fork cannot settle work on the other.

* `audit.tree().copies[i]` gives the point for the input member at zero-based index `i`.
  `audit.tree().forks` lists split points and their immediate successors even when no file ends at the split.
* `audit.at(point)` borrows a read-only view. Compare its `head()` and `slots()` on either side of the split.
  For any slot, `requests(run)` yields original batch digest, offset, ordinal and effect payload as in live tracking.
  The view never issues a request. An unresolved request can already have reached its destination.
* A slot lookup uses binary search in that slot's changes. Listing all outstanding slots visits the slots with changes on that path.
  The budget charges all expanded bytes including duplicates. Each maximal path separately initializes the trusted slot count and retains its heads and changes.
  Account for repeated shared history on divergent paths when sizing a review.

The [example](examples/timeline.rs) compares every cut with the original writer.
Pass `separate` to restore and reopen each member independently for comparison.

```sh
cargo build --release --locked --offline --manifest-path engine/Cargo.toml --example timeline
taskset -c 6 engine/target/release/examples/timeline
taskset -c 6 engine/target/release/examples/timeline separate
```

### Borrow exact fields from canonical records

[canonical::select](src/canonical.rs) checks one compact JSON value and returns views into the original input.
It visits every field once, including values outside the selection. A duplicate key or malformed sibling invalidates the entire result.

```rust
use itl_engine::canonical::select;
let raw = br#"{"body":{"event":[1,1.0,true],"previous":null},"sequence":0}"#;
let [Some(body), Some(event), Some(previous)] =
    select(raw, [&["body"], &["body", "event"], &["body", "previous"]]).unwrap()
else { panic!("missing required field") };
assert_eq!(body.members, Some(2));
assert_eq!(event.bytes, b"[1,1.0,true]");
assert_eq!(previous.bytes, b"null");
```

Use an empty path for the root. A missing path returns `None`. Paths descend through objects only.
The index holds up to 64 paths and bounds nesting at 128 containers. No data leaves the reader on a limit error.
The caller still checks the schema, signature and prior commitment before acting on a selected value.

The [review encoder](../llm-dlc/tools/loop_review/__init__.py) sorts decoded keys by Unicode code point.
It uses compact ASCII JSON with short escapes, lowercase UTF-16 escapes outside printable ASCII and no optional escapes or whitespace.
Numbers preserve the distinction between integers and finite binary64, including negative floating zero.
The scanner compares integer digits directly. It checks floats against the shortest round-trip spelling, using signed exponents with at least two digits below 1e-4 and from 1e16 in magnitude.
The host can impose further resource limits when decoding a value, including a maximum integer length.

Run `cargo run --release --locked --offline --manifest-path engine/Cargo.toml --example canonical` for a generated batch of readings.
The example also damages the last observation while selecting only the sequence number.

### Follow signed exchanges

[Exchange plans](src/exchange.rs) specify the attempt count, rounds per attempt and whether successful attempts must also supply a report.
Each slot tracks one registration. The initial position is attempt 1, round 1.
A start issues a single request. A returned observation must name its pending subject.
A recorded failure settles the request and skips the remaining rounds of this attempt. Silence leaves the request pending.
The rule supports [pending recovery](#recover-pending-effects) with original effect IDs.
An out-of-order input, repeated start or wrong answer leaves the position and any outstanding request intact.

For a separately committed stream, [`journal::Feed`](src/journal/feed.rs) owns the state and outstanding groups for any `SingleFlight` rule.
Open it with the digest of record zero, the registration. Supply a `Link` and the corresponding typed event to `accept` for each subsequent record.
The feed checks the offset and prior record digest before applying the event.
A duplicate, skipped position or conflicting link consumes the view. A rule refusal still occupies its ordered position.
The issuing record digest serves as the batch ID in `requests(run)`. Always use the original signed record when replaying the stream.

For a conditional write use `stage(link, event, admit)` on the recovered feed.
It checks the chain, clones one slot and computes its proposed state and change to the outstanding group.
The admission predicate can exclude a refusal from the external stream. Admit every decision when reproducing a stream that includes refusals.
The state clone must be independent and admission must have no side effects.
Until confirmation, `owner()`, `head()`, `slots()` and `requests(run)` still describe the last committed prefix.
A second stage fails. The host can read `staged()` to locate the unresolved link.

* After a durable acknowledgement or fenced read of the matching record, call `confirm(link)` to install that exact transition and return its decision. The rule runs only once.
* For a proposal never submitted, or one the host has definitively fenced out, call `cancel(link)`. A mismatched confirmation or cancellation preserves the outstanding stage.
* A lost reply leaves the proposal uncertain. Establish the store's actual head before proceeding. After losing the in-memory feed, rebuild it by replay of authenticated committed records from registration.

The adapter must establish authenticity, the binding of each event to its record and the meaning of a subject before calling the rule.
The feed checks the supplied commitments. It never sees signing keys or dispatches work.
In [factory reviews](../llm-dlc/tools/loop_review/proposal.md#follow-a-review-as-records-arrive) Ed25519 covers each record, including the sequence number and previous record digest.
The script rebuilds the registered program and checks every request, answer and report against that program and the reviewed inputs.
The [conditional planner](src/conditional.rs) supplies the three rounds of dependent questions.
The same exchange rule also drives single-round runner checks without an additional report.
The [bridge](bridge/src/feed.rs) keeps one cursor per registration.
The writer stages the signed line before writing and confirms the link after sync. An uncertain write prevents further publication on this file.
The offline reader supplies the link after verifying the signature and canonical encoding.
The bridge stages and confirms each replayed record under one lock. An unexpected position or refused transition leaves the previous state and outstanding requests intact.
The original signed JSON lines remain the exchange evidence. No second local journal is required.

Run `cargo run --release --locked --offline --manifest-path engine/Cargo.toml --example pending -- feed` to compare both paths.
The experiment prepares 204,544 hash-linked clock events over 512 slots. Each pair compares every decision, final slot and the original IDs and contents of all outstanding requests.
After one warmup it times eleven pairs in alternating order. These times include collecting the decisions. Link construction, persistence, authentication and final comparisons are outside the measurement.

Run `ITL_ENGINE=rust python3 engine/review_benchmark.py --follow` with the cached December inputs.
Repeat with `ITL_ENGINE=python` to use the independent adapter.
The benchmark checks each emitted byte count and prefix digest, the entire progress stream and the final report, summary and evidence against ordinary file review.
It times nine passes per case with journal bytes already in memory.

### Follow a growing journal

Keep the verified `History` from `history` or `history_from_snapshot` in memory.
Read its current `head()` and retain the corresponding byte boundary from the original transfer.
Ask the producer for bytes between that boundary and its next `Journal::committed_bytes()`.
Obtain the destination `Head` independently. A byte count alone gives no assurance.

Call `view.extend(suffix, &expected)` with exactly those frames. Save the new boundary only on success.
Then `view.suffix(previous.next)` returns every new input, decision and batch identity in order.
The same rule and frame checks apply to ordinary recovery and updates.
A wrong parent, changed outcome, partial frame, extra byte or wrong pin leaves the view unchanged.
An empty update succeeds only at the same head. Rebuild borrowed edit indexes after advancing the view.
The cost includes one independent clone per touched slot and storage for new groups.
Large individual states can still dominate that cost.

This checks a continuation of the in-memory history. To audit the bytes of a replacement file, read it from the beginning.
An extension grants no write access. Resume a writer under the storage lock with the full journal.

The [in-memory comparison](examples/follow.rs) checks the accumulated view against full recovery after each update.
Run it with `cargo run --release --offline --locked --manifest-path engine/Cargo.toml --example follow`.
It alternates which reader goes first and includes verification, decoding and retention in the timers.
Writing, comparing and dropping the histories are outside the timers.

### Verify the first difference

Given two prepared [evidence indexes](src/evidence.rs), `Index::common_prefix` finds the first unequal position in logarithmic time.
It tests whole aligned blocks from largest to smallest, skipping each equal block in one comparison.
The first unequal position can be the end of the shorter history. Equal histories share their entire length.

Use `select(0, &[position])` on each side that has a record there.
Pass that record and its hidden siblings as a `Boundary` to `Root::verify_boundary`.
At the end of a history use an empty boundary.
The verifier checks both paths and folds the left siblings into the two roots of the preceding prefix.
Those roots must agree. Two different authentic observations alone would allow a later difference to masquerade as the first one.

The [script adapter](../llm-dlc/tools/loop_review/corpus.py) commits to the experiment at position zero.
Its `common` count excludes that header.
For each subsequent entry it hashes the public checkpoint name and a digest of the canonical JSON observation with the schema and experiment digest.
Use JSON values with string object keys. A change from zero to false or a missing field changes the commitment.
Authenticate both full roots with their experiment independently before relying on a comparison.
An unsigned receipt cannot establish provenance. Checkpoint names and hashes can reveal sensitive or guessable inputs.

```sh
ITL_ENGINE=rust taskset -c 6 python3 engine/review_benchmark.py --prefix
ITL_ENGINE=python taskset -c 6 python3 engine/review_benchmark.py --prefix
```

Both readers index 100,000 generated observations twice, once with a change after 99,988 unchanged records.
Preparation includes encoding and indexing both arrays once. The warm measurements time 101 position queries, 31 checked comparisons and 31 separate decodes and verifications, reporting medians.
The source reader finds the position by scanning leaves.

### Check a selection against a growing journal

The [evidence index](src/evidence.rs) takes ordered records, each with a 32-byte application commitment and up to 64 overlapping labels.
A query returns every position matching any requested bit, any explicit positions and a shared Merkle proof.
For [just the earliest match](../llm-dlc/tools/loop_review/sharing.md#open-just-the-first-crossing), `Index::first(mask)` uses the same aligned prefix search as `common_prefix`.
It skips blocks whose combined labels exclude every requested bit and opens one position or none.
`Root::verify_first` authenticates the opening and checks the labels on each preceding sibling.
It returns all omitted labels, including later matches. The negative case requires the entire root to have no matching bit.
A reader needs only the authenticated root, the disclosed records at their original positions and that proof.
It can check which labels remain hidden and detect a missing match, including on an empty result.
Two authenticated roots also admit a short consistency check across an append.

```sh
cargo run --release --locked --manifest-path engine/Cargo.toml --example evidence
```

The [example](examples/evidence.rs) follows a verified lease journal, binding the enclosing batch head, original offset, input, decision and effects to each record.
It asks for retries in the first 16 slots and checks against a complete scan and a fresh rebuild.
The timer for projection includes encoding and hashing records. Selection and verification start from prepared commitments.
Neither timer includes journal capture or recovery.

**Encoding.** For a nonempty range, split at the largest power of two strictly below its length.
An integer is unsigned, 64-bit and big endian. Hash with SHA-256 and use raw digest bytes throughout.

* A leaf digest covers byte 0, the zero-based offset, the label mask and the application's digest.
* A node carries a mask and a digest. For a parent take the bitwise OR of both masks and hash byte 1 followed by the left then right child, each mask before digest.
* Authenticate the count and root node together with the application format, partition and cut. The journal's linear head alone does not authenticate this projection.
* Send one node per maximal omitted subtree from left to right. Derive every range from the count and strictly increasing positions.
  For consistency, send one node per maximal subtree wholly before or wholly after the earlier boundary. The reader folds the prefix and the full range from these same nodes.

The index stores completed subtrees, fewer than two nodes per record. It has no dispatcher, signing key or authority to release data.
An omitted subtree reveals its combined labels, sometimes down to a single record.
Applications must choose suitable labels and use private random nonces for guessable material.
A selection can check coverage under the published labels. Checking whether the issuer classified every record correctly requires a full audit.

### Follow only new matches

Start with a verified `Disclosure` for the first nonempty cut.
The producer's `Index::since(previous_count, mask)` returns a selection with only matching positions in the new suffix.
Send those position and record pairs in order, together with the selection's hidden nodes.
As with a full selection, authenticate the new root, application schema and stream independently of this response.

Call `Disclosure::advance(next, mask, &shown, &hidden)` on the recipient.
The path must establish that the old cut is unchanged and that every new record with any requested bit has been disclosed.
The mask can change between queries. A missed match from a previous cut remains withheld until a separate opening covers it.
Use `select` on the resulting view to obtain the canonical proof across the entire history or to identify the first missing span.
A repeated cut accepts an empty answer and one unchanged root node. A rollback, changed prefix, missing match or trailing node leaves all previous answers intact.

**Path format.** Split each range crossing the old boundary by the ordinary tree rule.
Emit a single node for each maximal block wholly before the boundary.
For each block wholly after the boundary emit the ordinary selection for the requested labels at their original offsets.
Read both kinds of block left to right. Folding the prefix blocks from right to left reproduces the old root.
Folding the entire tree reproduces the new root. With a zero mask the result is the standard consistency proof.
Only after both checks does the receiver move its earlier branches into the new tree and collapse fully hidden ranges.
The work depends on the new paths and the depth of the boundary. No scan or copy of earlier openings is required.

The [evidence experiment](examples/evidence.rs) times selection of the new matches, gathering their commitments and acceptance on a prepared peer.
It compares the resulting full selection to direct extraction after every trial.
The [turn adapter](../llm-dlc/tools/loop_review/turns.md#follow-interruptions-without-the-full-selection) uses this path for original receipts lacking a supported close.
It verifies signatures outside the engine and retains the bodies of disclosed receipts separately.

### Combine sparse evidence

Start a [`Disclosure`](src/evidence/disclosure.rs) with an independently authenticated `Root`.
Supply each peer’s sorted `(position, Record)` pairs and maximal hidden nodes to `include`.
The scalar verifier and this importer fold the same ordered paths.
The importer stages only the incoming tree. An invalid opening, repeated position or trailing node leaves earlier disclosures intact.
Space scales with the distinct paths and the largest incoming proof, even for a claimed count of `u64::MAX`.

`select` and `first` use the same traversal as the full index.
Each produces the original minimal selection or `Error::Withheld { start, len }` for the earliest missing span.
`bounds(mask)` returns lower and upper counts of hidden records carrying any requested bit, including labels on withheld singletons.
These operations reveal no record bodies. The application supplies those separately and binds the root to its encoding, issuer and range.

The [signed example](../llm-dlc/tools/loop_review/sharing.md#combine-disclosures-without-the-package) joins two overlapping packets and uses the resulting commitments to disclose a smaller selection.
The `--selection` benchmark also reports median time to load and verify two packets sharing the middle crossing and to query the resulting view.

### Revise a disclosed projection

Use `Index::revise` or `Disclosure::revise` to compute the same hypothetical root from sorted, unique `(position, Record)` replacements.
The sparse view refuses to edit a withheld leaf, including one whose label is already visible.
Each changed path is hashed once up to the next shared ancestor. An untouched subtree contributes its existing commitment.
The original view stays available for other proposals and later disclosures.

Pass an empty slice for the root alone or supply the original counts for the low label bits in ascending bit order.
The engine removes the old contributions and adds the new ones independently for every bit, including overlapping labels.
It checks the remaining counts against the number and combined mask of the unchanged records.
Hidden totals still rely on the issuer. Only a full recount can check them exactly.
The application must replay all affected records, including any dependencies, before passing replacements.
The resulting root describes a proposal. It carries no signature or authority to change the journal.

The [evidence experiment](examples/evidence.rs) changes labels on a selection from a verified lease history.
It checks the full and sparse results against rebuilding the entire tree and times both approaches on precomputed application digests.

### Find the next match after edits

Call `index.select_after(&edits, &totals, mask, first)` on the full index or a disclosure.
The [revision](src/evidence/revision.rs) gives the candidate root and counts, the matching candidate positions and one selection covering **every edit plus the requested matches**.
Use `first = true` to ask for just the earliest match. A zero mask asks for just the edits.
Only a matching candidate can end the search. An earlier edit that removed a match still needs its original opening.
Any missing required position returns the first withheld span, even if that edit follows the answer.

To send the result, supply the original records at the selection's positions and its hidden nodes.
The recipient can authenticate those records under the pinned parent, reproduce each replacement, and repeat the query on a sparse view.
The same hidden nodes also verify the revised records against the predicted root because every replacement is open.
Checking membership alone cannot establish that the answer is first. Repeat the query with the recipient's mask.
The lease example measures this step after the sparse view is ready and checks both roots and the first remaining retry against a full rebuild.

### Interrupt the writer in memory

The [simulator](src/journal/simulation.rs) accepts any journal rule whose configuration can be cloned exactly.
Start a `Simulation::new(id, rule)` and submit each group with the following cut.

| Cut | Expected result |
|---|---|
| `None` | Uninterrupted control |
| `Some(Cut::Before)` | The store refuses the write, resolution verifies the old head and the simulator submits once more |
| `Some(Cut::LostReply)` | The store keeps the whole frame and returns an error, resolution recovers the receipts |
| `Some(Cut::Inside(n))` | The first n bytes survive including the length prefix, resolution fails with `UnexpectedEof` |

Count from the first byte of the interrupted frame. Both endpoints are invalid for `Inside`.
Use `restart()` at a committed boundary to discard the owner and verify the bytes through its pinned head.
Compare `bytes()`, returned request IDs and observable state against the uninterrupted history with the same batch boundaries.
The [turn example](examples/turns.rs) checks the edited prompt at every before-write and lost-reply boundary.
Each trial gets a private buffer. Keep the whole history small enough for memory.
No simulated receipt authorizes dispatch. The retry assumes this store loses no committed data.
The test covers serialization, commit and recovery. File locks, device flushes and real worker actions need independent tests.
For independent trials, `simulation::sweep` takes a precomputed schedule and a number of lanes.
It divides the work into contiguous chunks and returns results in schedule order.
Each trial owns its writer. An error identifies the earliest failing trial when the caller includes the supplied index in the error.

### Interrupt a continuation

To compare many failures after one expensive prefix, use a tracked writer with a [single outstanding group per slot](#recover-pending-effects).
Capture it before the first group that could change. The control can keep advancing or close.
A conditional writer can even have another unconfirmed proposal. Only committed requests enter the checkpoint.

```rust
use itl_engine::journal::simulation::{Checkpoint, Cut};

let base = Checkpoint::capture(&control)?;
for cut in [Cut::Before, Cut::LostReply] {
    let (trial, decisions) = base.start()?.submit(&batch, Some(cut))?;
    let restored = trial.restart()?;
    assert_eq!(restored.suffix(), expected_frames);
    assert_eq!(restored.head(), &expected_head);
}
```

Each trial decodes the same private pending snapshot, verifies its pages and starts with an empty suffix.
A restart reconstructs the original request identities, checks every successor frame and requires the exact head and EOF.
Compare `requests(slot)` with the control separately from the decisions.
An absent write permits one retry in this lossless simulation. A torn write consumes only the affected trial.
Use `trial.checkpoint()` for further branches and `trial.snapshot(out)` to compare with the uninterrupted snapshot, including its absolute byte count.
The checkpoint has no external import path. The original journal and any external sink still need independent checks.

The [reservation example](examples/restarts.rs) repeats the same interruptions at three different prefix lengths.
It uses `Journal::create(Memory::default(), id, rule)?.track_pending()?` for a disposable control, where `Memory` comes from `journal::simulation`.

```sh
cargo run --release --locked --offline --manifest-path engine/Cargo.toml --example restarts
```

### Recover pending effects

When a slot has at most one outstanding group, implement [SingleFlight](src/journal/pending.rs).
The rule identifies which accepted input settles the group. A refusal leaves it open.
Replay refuses a second outstanding group or a settlement with no corresponding issue.
Rules with overlapping groups or partial acknowledgements need their own accounting over the full history.

`Journal::resume_pending` holds the exclusive writer lock and checks the full journal through the exact external head and EOF.
For an uncertain final group, `Journal::resolve_pending` takes the previous pin and the exact attempted events.
It returns the locked view and either the decisions of that single matching successor or `None` for an absent append.
Recovery checks the complete file once. Any other tail fails. The original effects still need separate reconciliation.
After sync, `slots()` lists every slot with outstanding work.
`requests(run)` borrows the original committed effects with their issuing frame digest, offset and ordinal.
The projection retains one group per outstanding slot plus temporary space for the frame being checked.
`Simulation::restart_pending` uses the same projection in memory.

Start a new tracked journal with `Journal::create(store, id, rule)?.track_pending()?`.
On a new or recovered view, `commit(first, events)` returns the advanced view and the decisions in order.
This path moves each issued group into the projection before persistence, rejecting overlaps and unmatched settlements before writing.
An error consumes the writer. Only a successful commit makes the new view available.
If a group is settled during the same commit, it is already absent from the view.
Use `into_writer()` to stop tracking and return to ordinary receipts for every event.

A tracked writer’s `snapshot(out)` records state and outstanding effects at one committed boundary.
The `itl-pending-snapshot/v1` index adds `state_pages`, the number of initial state pages.
The remaining pages hold outstanding groups in ascending slot order with the original batch digest, slot, offset and ordered effects.
Both states and effects must round-trip through the pinned codec.
The two snapshot formats are distinct even when all requests have settled.
As with [state snapshots](#restart-a-writer-at-a-snapshot), store the pin independently after durable storage.

`Journal::resume_pending_from_snapshot` takes the same arguments as `resume_from_snapshot`.
It authenticates all earlier frames under lock and trusts the snapshot pin for the projection and earlier decisions.
It replays only the later frames, settling or replacing earlier groups in order.
`Journal::resolve_pending_from_snapshot` additionally checks one attempted batch after the last known head.
A surviving batch updates the projection exactly once and returns its decisions.
An absent batch leaves the projection at the supplied head. Check the sink separately before taking any action.

The [sample clock](src/timeout.rs) settles a request only on a valid sample at the requested offset.
The [comparison](examples/pending.rs) prints each unsettled sample request and its original ID.
Run each reader in its own process to compare peak resident memory on Linux.
Use a fresh directory on the device under study.

```sh
cargo build --locked --offline --manifest-path engine/Cargo.toml --release --example pending
bench=engine/target/release/examples/pending
dir=$(mktemp -d "$TMPDIR/pending-XXXXXXXX")
"$bench" create "$dir/log" "$dir/cut" "$dir/suffix" >"$dir/pins"
cut=$(head -1 "$dir/pins")
pin=$(tail -1 "$dir/pins")
"$bench" resume "$dir/log" "$pin" >"$dir/resumed"
"$bench" resume "$dir/log" "$pin" "$dir/cut" "$cut" >"$dir/tail"
"$bench" audit "$dir/log" "$pin" >"$dir/history"
cmp "$dir/resumed" "$dir/history"
cmp "$dir/tail" "$dir/history"
```

### Share a checkpoint and only later frames

For an offline review a peer can receive the checkpoint and the frames recorded after it.
Use the preceding example's files to compare that peer's inventory with the full audit.

```sh
"$bench" replica "$dir/suffix" "$pin" "$dir/cut" "$cut" >"$dir/replica"
cmp "$dir/replica" "$dir/history"
wc -c "$dir/cut" "$dir/suffix" "$dir/log"
```

Obtain the snapshot pin and final head independently of the transferred bytes.
The recipient must know the exact stream, slot mapping, revision and rule configuration.
Check the disclosure policy for both files. They include the actual states, outstanding effects, later inputs and outcomes.

* A tracked writer records `committed_bytes()` at the checkpoint and again at the head being shared.
  Send exactly that half-open byte range, beginning at the next frame. Omit the journal header.
* [Replica::open](src/journal/snapshot.rs) checks a pending checkpoint and replays a non-seekable suffix.
  Use `slots()`, `requests(slot)`, `owner()` and `head()` to inspect the result.
  `advance(suffix, expected)` consumes this view and verifies another group of frames under the next independent head.
  Empty input works only at the same head. Any error consumes the view without exposing partial changes.
  Reopen the checkpoint and verified frames to recover the previous view.
* [history_from_tail](src/journal/snapshot.rs) accepts a state-only checkpoint instead and retains the decoded suffix for [forks](#fork-inside-the-verified-tail).
  Use `History::extend` for later frames. A state-only checkpoint cannot establish the earlier pending effects.

The pin vouches for the omitted prefix. The peer can check the pages, subsequent transitions and chain through the final head.
A full audit still needs the original journal. These readers hold no lock, authorize no deliveries and confer no ability to resume the writer.
An outstanding effect can already have reached a sink.

[Delivery](src/delivery.rs) is a rule for a fixed plan and an inspectable sink.
Each item carries a stable application key and a commitment to the expected output.
The ordered keys must be unique. Changing the batch size preserves those keys.
Each owner slot represents an independent delivery history.
Use a single slot for one queue.

* An `Issue` must match the entire next batch, including the shorter last group.
  It produces one request per item. Dispatch only the requests returned by a successful journal commit.
* An `Acknowledge` must bind every outstanding key to its exact output.
  A rejected transition leaves the state unchanged and emits nothing.
* After interruption, reconcile the reported inventory with committed state.
  Every acknowledged file must match. A pending group may have any subset visible.
  A visible output still needs acknowledgement. Absence alone cannot justify retrying an irreversible action.

For a recovered plan, `missing(run, &inventory)` validates the full slot inventory and returns the original IDs and payloads of just the absent requests.
An empty list can mean that all outstanding requests are visible. Commit the corresponding acknowledgement separately.
Use a distinct sink namespace for each slot.

The [inbox reader](../llm-dlc/tools/loop_review/recovery.md) applies this rule to a separate copy of recorded notifications.
The [compiled adapter](bridge/src/inbox.rs) and the Python reference verify v1 framing and compute each commitment from the original request bytes, including the file's final line feed.
It attributes the supplied inventory to the experiment alone.

Use `next_action` on a committed owner with a complete inventory.
It returns a proposal, the missing members of the outstanding batch, or completion.
Commit each issue separately before dispatching any request. Observe its results before committing the acknowledgement in a later group.
Replaying an imported batch containing both events can establish their logical order only.
For a single sequence of successful alternating events, `Plan::proposal` and `inspect` project the next range and check the inventory using the count of already checked events.
Always replay an untrusted prefix first. Rejected events also advance partition offsets, so an offset alone cannot serve as that count.

The [seeded experiment](src/delivery/experiment.rs) replays an uninterrupted control before interrupting any worker.
A single-batch trial starts at the checkpoint preceding the selected issue and rebuilds the earlier inventory from the plan.
It checks request identities, the exact two successor frames, the entire sink and the settled state before sharing the rest of the control.
`experiment::repeated` instead begins at the header, loses both the worker and its replacement in every batch and rotates its own checkpoint after each acknowledgement.
The selected issue has two inventories, `visible` and `repair_cut`. The latter is a separate export, excluded from the summary encoding.
The [script interface](../llm-dlc/tools/loop_review/recovery.md#compare-a-repair-with-the-simulation) checks the first repair against the independent reference and can save both inventories and the completed delivery.

### Verify several cuts of one delivery

For an import that contains only accepted issues alternating with complete acknowledgements, a fixed plan admits just one sequence.
[Chain](src/delivery/chain.rs) constructs that sequence with the delivery transition and a trusted encoder.
The encoder must bind the one-based position, previous digest and complete payload in deterministic bytes.
The index stores those bytes, the head and the state at each event, using space linear in the complete sequence.
Every check still compares the entire supplied prefix, tip and output inventory.
A matching head alone cannot hide omitted or altered events.
Use the journal for rejected inputs, overlapping histories or variable batching.

The [v1 adapter](bridge/src/inbox.rs) preserves each canonical request as supplied by the local script.
The script constructs requests only from a verified review. An imported packet cannot add to this plan.
Use [Replay](../llm-dlc/tools/loop_review/outbox.py) to check successive packets in any order.

```python
replay = outbox.Replay(report, 16)
before = replay.verify(interruption)
after = replay.verify(recovery)
outbox.require_prefix(interruption, recovery)
```

Individually valid cuts need not extend one another. The last check also requires every earlier visible output to remain present.
The [benchmark](review_benchmark.py) builds a test journal with the independent script transition.
Use a signed numbered package with supported inbox observations and a separately obtained publisher fingerprint.

```sh
ITL_ENGINE=rust python3 engine/review_benchmark.py --inbox "$package" "$pin"
ITL_ENGINE=python python3 engine/review_benchmark.py --inbox "$package" "$pin"
```

The first timing includes hashing the decoded report, preparing the plan and checking the complete packet.
The median of 31 subsequent checks includes returning all rows. Compare result digests at each batch size.
Neither timing includes interpreter startup, signature verification or building the independent test journal.

### Follow a conditional store

[Sequence](src/journal/sequence.rs) is for an external log whose successful records are predictable.
Supply the header, initial projection and each exact record with its projection.
Use `end()` to bind the preceding digest and position in the next record.
Call `follow()` to start a cursor at the header. Peeking at a proposal changes nothing.
`accept` takes confirmed records in order and exposes them together only after checking every byte.
A caller must establish the commit independently. This interface provides neither consensus nor dispatch.

After losing a reply, obtain a fenced read from the store that checks the cursor's count and digest.
Pass the attempted bytes, complete suffix, independently observed final head and a projection check to `resolve`.
Only absence or the exact single attempted record is admissible.
Without an attempt the suffix must be empty.
Even with an empty suffix the projection must reconcile.
The cursor remains usable on rejection. An absence describes the instant of the read.
A later retry still needs conditional append and duplicate detection.

The [delivery adapter](src/delivery/chain.rs) checks all issued outputs against the current inventory.
It derives pending and delivered ranges from the cursor and can return the original indices of just the missing items.
A reconnect checks at most one new record and scans only issued items, with one ordered-map lookup per item.
Storage includes all predicted records and states. For unpredictable responses use [Feed](src/journal/feed.rs).
A cold restart still checks every record from the beginning.

The [three-peer exercise](../llm-dlc/tools/loop_review/recovery.md#exercise-the-cluster) now uses the [conditional writer](#commit-a-batch-to-an-external-store).
Its logical exports still replay through the prepared cursor. The live experiment stages only the next frame.
The [transport adapter](bridge/src/replica.rs) requires one accepted transition per child, an immutable header digest and a full inventory at reconciliation.
To export a single-slot prefix, call `writer.delivery_events(id, &remote, &inventory)` on the recovered conditional writer.
Supply the remote frame count and SHA-256 of the last whole frame, including the header for an empty history.
This rebuilds the accepted inputs with the synchronous writer and checks the payload head, byte position, remote commitment and outstanding effects.
Only the confirmed position can be exported. A staged issue or acknowledgement remains invisible.
Recovery from a trusted checkpoint can skip earlier frames. Reproducing the export checks the expected commitments at the current position. Auditing the store still requires its actual bytes.
For a complete export, `delivery::experiment::against` takes the stream name and SHA-256 of the entire binary journal.
It verifies a synchronous control against that digest before checking every interruption against the control's bytes, effect keys and final state.

The `--inbox` benchmark above also reports the median cost of resolving an absent final acknowledgement at the penultimate cut.
It compares the retained cursor with a complete rebuild from the decoded plan and prefix, both including the inventory check.
It then supplies the committed acknowledgement and requires exact packet equality.
These measurements exclude consensus, reading the files and network transfer.

The same command times two fresh [partition restarts](../llm-dlc/tools/loop_review/recovery.md#restart-from-an-outstanding-issue).
One checks the entire record stream. The other reads the pending snapshot and just the final acknowledgement.
Each median covers 11 alternating trials after one warmup pair, including preparing the plan and checking the in-memory output inventory.
Every resulting checkpoint must match and every recovered packet must agree with the independent reader. The comparisons are outside the timer.

### Reopen a replicated delivery outside the factory

A teammate can replay a [rehearsal export](../llm-dlc/tools/loop_review/recovery.md#check-the-replicated-frames) with the engine crate alone.
The [delivery example](examples/delivery.rs) asks what the worker could still acknowledge if evidence for one output were missing.
It accepts a complete delivery journal of up to 64 MiB, its independently verified file digest and the selected effect ID.
No signature verification, network, publication or new delivery takes place in this example.

Obtain the digest and effect from an independent check of the signed input and both journals.
For example, in the review directory with the variables from the rehearsal, select the relevant numbered job.

```sh
python3 reader.pyz verify "$package" "$review" --publisher "$pin" \
  --inbox-journal "$out/recovered.json" --expect-journal "$end" \
  --engine-journal "$out/delivery.itl" --job "$job" > "$out/checked.json"
```

Set `effect` to the supported job’s `shadowDelivery.effect` and `file_sha256` to `engineJournalSha256` in the checked JSON.
Use these on the machine with the Rust crate. The journal and the two commitments suffice for the following check.
Keep them private.

```sh
cargo build --release --locked --offline --manifest-path engine/Cargo.toml --example delivery
engine/target/release/examples/delivery "$out/delivery.itl" "$file_sha256" "$effect"
```

The reader checks the exact file before taking the stream name and plan from its header.
It reproduces every committed event, request, effect position and resulting state and requires a complete delivery.
It then forks immediately before the acknowledgement of the selected output.
The child removes just that observation and checks that the rule refuses the acknowledgement without emitting any further work.
It reconciles the inventory up to that instant. The other files in the group are visible but still pending.
Later requests on this branch remain unissued. The reader never supplies their historical replies to the changed branch.

The result names both the stable effect ID and its original batch digest, zero-based issue offset and ordinal.
`refusedAt` is the zero-based offset of the changed acknowledgement. The four counts cover the full plan.
This simulates missing evidence. A file which was actually lost or an external action with an uncertain outcome needs separate investigation.

### Restore a snapshot and check the tail

Call `Journal::snapshot` with a new, empty output at a committed boundary.
Store the bytes durably before publishing the returned `SnapshotPin` independently.
The index at the end of the file records the schema, journal header digest, head, byte position and each ordered page’s length and SHA-256.
Pages contain LF-separated encoded states, split only at slot boundaries with a 1 MiB target and a 16 MiB hard limit per page and index.
The rule's state must round-trip through its deterministic codec.
Failure to create a snapshot leaves the journal usable.

[Recovery](src/journal/snapshot.rs) takes whole seekable files, the original identity and rule, the snapshot pin and a required final journal head.
It checks the index, page contents, header and frame digest at the cut before replaying the remaining frames through EOF.
It returns an owner for offline queries or forks.
The pin vouches for the prefix state. Damage inside skipped frames requires a full audit to detect.
Use full recovery for an audit and `history` for earlier request identities.

### Restart a writer at a snapshot

`Journal::resume_from_snapshot(path, identity, rule, snapshot, &snapshot_pin, &head)` opens the original file under the writer lock.
The snapshot reader takes a seekable handle or a cursor over the complete snapshot.
The writer checks every frame checksum and parent link from the header through the exact byte boundary in the snapshot.
It requires the recomputed digest there to match the pin's index, restores the slot states and replays the remaining frames.
As for `resume`, the independently supplied head, EOF and storage sync must all agree before the writer can append.

After losing one append response, use `Journal::resolve_from_snapshot` with the same arguments, the last known head and one final argument holding the attempted inputs.
The snapshot must precede or equal the last known head. [Resolution](#resolve-an-uncertain-append) checks the whole attempted batch even if its first event was a refusal.
Both operations leave a damaged file untouched.

The snapshot pin vouches for earlier decisions under the exact code revision and slot mapping that created it.
Retain that pin independently. Use ordinary `resume` to check an implementation against every earlier decision.
For [outstanding effects](#recover-pending-effects) use a tracked snapshot or full replay. A state snapshot alone cannot identify the frame that issued a request.

### Bound writable restart by rotating segments

[Segmented storage](src/journal/segments.rs) is an opt-in local store for a [tracked writer](#recover-pending-effects).
Choose the rotation interval to balance checkpoint and sync cost against the tail that restart must replay.
Use a new private directory on a local filesystem that supports directory locks, atomic rename and directory sync.
Give the partition one stable location. Keep the directory, selector and all generations together.
All cooperating writers must lock that same directory inode. Never expose a second writable copy or replace files under an active writer.

1. Call `segments::create(directory, identity, rule)` and retain the initial `generation()` and `head()` independently.
   Commit groups as usual. Keep the previous head and proposed inputs until each append is confirmed.
2. After one or more new groups, consume the writer with `stage()`.
   This checks every frame and parent link in the outgoing segment, writes a tracked snapshot and prepares a new empty segment.
   The lock remains held. The old generation is still current.
3. Save the candidate `generation()` independently beside the old pin and unchanged event head before calling `activate()`.
   Activation atomically replaces `CURRENT` and syncs the directories before returning the writer.
   After an uncertain switch, compare `segments::active(directory)` with those two pins.
   Use only the matching saved pin. A different selector needs investigation.
   Abandoned directories are left intact and skipped on subsequent rotations.
4. Use `segments::resume(directory, identity, rule, &generation, &head)` or pass the prior head and attempted batch to `segments::resolve`.
   Both require the same selector again under lock. The active checkpoint authenticates state, pending requests, revision and global byte position.
   All successor frames must reproduce through the exact head and EOF. Resolution can also accept one complete matching final append.
   Reconcile effects before dispatch.

Each `events` file begins with `ITLSEG01` and a checksummed descriptor binding the generation number, parent digest, logical byte offset and, after rotation, the preceding generation and snapshot pins.
The first segment then contains the v1 header. Every segment stores original v1 frames.
A single-file writer rejects the prologue. A stale generation is refused even when both event heads are equal.
Generation numbers can have gaps. Follow the pinned predecessor links for an audit.

Bounded restart relies on the trusted checkpoint and can succeed despite damage in a sealed file.
Use `history(segments::reader(directory, &generation)?, identity, rule, &head)` to check all archived events.
The reader strips only the segment prologues and streams the original bytes with one file open at a time.
It can audit the history independently of the snapshots. Keep independent backups of both.
The engine leaves retention and custody of pins to the host.
Use `segments::export` for a copy as of one boundary while the writer goes on.

If each input names its own request, a host can save less before a commit.
Give `segments::follow` the last head it saved and the byte where that ended.
It returns the groups finished since and removes a final write that never completed. The [shared journal](work/README.md) works this way.

To compare the same 204,544 events and 256 outstanding sample requests with the single-file run above, use the same `bench`, `dir`, `pin` and `cut`.
The example prints pins to stdout for an isolated experiment. A deployment must store them durably.

```sh
"$bench" rotate "$dir/partition" >"$dir/generations"
generation=$(head -1 "$dir/generations")
test "$(tail -1 "$dir/generations")" = "$pin"
"$bench" reopen "$dir/partition" "$pin" "$generation" >"$dir/reopened"
cmp "$dir/reopened" "$dir/history"
"$bench" export "$dir/partition" "$pin" "$generation" >"$dir/reconstructed"
cmp "$dir/log" "$dir/reconstructed"
```

### Recheck only the slot an edit can reach

After verifying a baseline, call `history.index()` on either a whole journal or a snapshot-backed tail.
For a caller-supplied tape use `owner.index(first, &events)` on the fixed prefix before those events.
It validates offsets and slot numbers. The caller still has to establish the original decisions.

The [index](src/indexed.rs) links each occurrence to the next one on its slot.
It borrows the rule, inputs and any starting state. Construction takes linear time and two machine words per event plus two per slot, excluding spare capacity.
`work(offset)` returns the exact number of transitions for one proposed edit.
`edit(offset, &replacement, observe)` rebuilds that slot from its starting state and calls the observer from the edit onward.
It preserves partition offsets even for interleaved events and returns the slot's final state.
Other slots inherit their verified decisions, proposed effect values and states.
A candidate has no committed batch digest or dispatch authority.

This requires a deterministic rule whose only mutable context is the given slot.
Put histories sharing data in the same slot, including any possible future link.
Rebuild for a change to routing, order, length or the rule itself.
A single long chain can still require full replay. Compare against full execution regularly.

### Retain state for late edits

If many edits fall near the end of a long slot, amortize the cost of rebuilding its prefix.
Ask the index to retain independent state copies at fixed intervals on each slot.

```rust
let mut index = history.index();
let saved = index.checkpoint_every(256, |_, _| true);
let work = index.work(offset).expect("offset in the verified history");
let branch = index.edit(offset, &replacement, observe).unwrap();
assert_eq!(branch.replayed, work);
```

Preparation starts at the original snapshot or default state. After each interval on a slot, the callback sees the **next** event's coordinates and the state just before it.
It can decline any copy, for example when the state is large or a memory limit has been reached.
The index offers no copy after the final event. A new call replaces all earlier choices. An interval of zero clears them.
The copies belong to this in-memory index. They cannot replace a journal or a verified snapshot and never release effects.

For one or more replacements, the engine looks up the most recent retained state at or before the first replacement on **each** affected slot.
With every checkpoint retained, at most `stride - 1` transitions per touched slot precede that replacement.
A skipped copy costs additional replay. The complete affected suffix still runs. Checkpoint lookup takes logarithmic time in the number of retained states.
The [turn adapter](src/turns/forks.rs) uses stride 256 and retains maps of at most 32 blocked contexts. The independent full scans still start at turn one.

The [late edit experiment](examples/edits.rs) changes one input 217 events from the end of a single chain of 1,048,576 lease ticks.
It checks every observed decision, effect and final state against a complete replay after each timed edit.

```sh
cargo build --locked --offline --release --manifest-path engine/Cargo.toml --example edits
taskset -c 6 engine/target/release/examples/edits --late
```

### Change several inputs together

Pass a nonempty list of strictly increasing partition offsets to `ReplayIndex::edits`.
Both the sparse index and `History::compare_edits` reject a malformed set before running the rule.
Neither can move an input to a different slot.

```rust
let index = history.index();
let states = index.edits(&[(7, &first), (15, &second)], observe_changes)
    .ok_or("invalid offsets")?;
let candidate = history.compare_edits(vec![(7, first), (15, second)], observe_suffix)?;
```

* The index visits only affected slots, starting the observer at each slot's first edit. Two edits on one slot see each other's consequences. All callbacks stay in partition order. The returned states follow first-edit order and include the work of reconstructing each affected prefix.
* The full comparison starts the observer at the first edit on **any** slot. It visits every later decision with its original request, receipt and enclosing journal head. Use it to audit the sparse result, including every effect and final state.
* To retain a decoded input vector independently of the producer, use `ReplayIndex::from_events(&rule, slots, events)`. It starts at zero with default states. As with `owner.index`, verify the original decisions separately.

The sparse path merges one cursor per touched slot. After locating each starting state, with K such slots and W remaining events on them, it takes O(W log(K + 1)) work and O(K) auxiliary space besides the rule's state and effects.
When both affected events and affected slots reach one eighth of their respective totals, the reader scans the tape once and still invokes the rule only on affected slots.
The choice affects cost alone. A fresh dense run can be faster when changing most slots.

Run the [coordinated lease experiment](examples/edits.rs) after building in release mode.

```sh
cargo build --locked --offline --release --manifest-path engine/Cargo.toml --example edits
taskset -c 6 engine/target/release/examples/edits
```

Each proposal changes two ticks per chosen slot on the same predecoded million-event tape.
The experiment compares the ordered decision and effect checksums and checks each final state against complete replay after every trial.
Index construction is timed separately. Preparation of the inputs, recovery, signing and storage are outside the clock.

### Fork inside the verified tail

Use [`history_from_snapshot`](src/journal/snapshot.rs) with the same arguments as `recover_from_snapshot` to review a late edit.
Keep the snapshot pin and the final journal head independently. The reader checks both before returning any requests.
It retains two state tables, at the cut and at the head, plus the decoded tail.
State and rule clones must be independent and preserve every value.
For a query about the final state alone, `recover_from_snapshot` uses one table and discards each verified batch.

```rust
let window = history_from_snapshot(journal, id, rule, snapshot, &cut, &head)?;
let parent = window.prefix(edit_offset)?;
let mut proposal = parent.branch();
proposal.replay(edit_offset, &changed, observe)?;
```

`first_offset()` is the earliest edit the snapshot supports.
Both `prefix(offset)` and `suffix(offset)` use the original journal offset, even in the middle of a group.
The suffix seeks the enclosing group by binary search and borrows each original input, receipt and enclosing batch head.
An edit at the final head has an empty suffix. Earlier than the snapshot or past the head is an error.
Check the admissibility of each historical response before presenting it to a candidate.
The reader cannot reconstruct requests before the cut or verify the skipped frames.

## Measure replay

The [benchmark](examples/throughput.rs) runs the [lease workload](examples/workload/mod.rs) from `durable-workflow-throughput.md`.
Each tick can start a lease, wait through backoff, account for work, retry or complete a job.
The optional arguments are event count, number of runs, percentage forced to run zero, number of owners and measured trials.
With no arguments they are `1000000 262144 0 1 5`.

```sh
cargo build --manifest-path engine/Cargo.toml --release --locked --example throughput
bench=engine/target/release/examples/throughput
taskset -c 6 "$bench" 10000000 262144 0 1 5
taskset -c 6 "$bench" 10000000 262144 50 1 5
taskset -c 6-9 "$bench" 10000000 262144 0 4 5
```

Adjust CPU IDs for the machine. One owner executes inline.
Independent owners use disjoint tables and preserve order within each run.
A global sequence carried in the input keeps logical time and intent IDs independent of routing.
The example routes by run number modulo owner count. Changing that count requires repartitioning before replay.
Do not compare runs by event rate alone. A hot run can spend most ticks waiting for backoff.
Compare the number of intents, longest chain and busiest partition too.

One untimed scalar pass applies the same business rule in global order without the engine.
After warm-up, every trial starts with fresh state and checks **every decision, emitted intent and final run state** against that pass.
Small golden vectors also check the workload translation.
The clock includes batch validation, transitions, output capture and parallel thread startup and join.
It excludes input generation, routing, state allocation, verification, parsing, disk and external work.
Checksums here are regression aids.

On 16 December 2026 with rustc 1.99.1, release defaults and an AMD Ryzen AI Max+ 395 virtualized host, the uniform 10M workload emitted 9,707,653 intents.
32-byte events and 64-byte run states used about 523 MiB peak RSS including the reference and output buffers.
The longest run was 70 events.
Across three invocations on the shared host the medians of five trials varied with load.

| CPU affinity | Median time per 10M | Million events/s |
|---|---:|---:|
| 6 | 256–506 ms | 19.8–39.1 |
| 6–9 | 69–107 ms | 93.9–144.6 |

Both layouts gave state `2a21ffed67384135` and outputs `37751a2ae03c6718`.
Report the workload, CPU affinity, compiler and host contention with comparisons.
A timing fluctuation never changes a correctness verdict.

Use the uniform single-owner case to compare per-event cost and the skewed case to measure the longest serial dependency.
For a new layout, check every output against the same scalar execution before comparing timings.
For a new rule, measure how many histories reached a supported conclusion and the time to first difference.
A comparison that skips uncertain turns can look deceptively fast.

## Measure local persistence

Use a fresh path in the scratch directory created above.
The [storage benchmark](examples/storage.rs) runs the same workload on 4,096 slots.

```sh
cargo build --release --locked --manifest-path engine/Cargo.toml --example storage
taskset -c 6 engine/target/release/examples/storage "$scratch/batched.itl" 100000 1024
taskset -c 6 engine/target/release/examples/throughput 100000 4096 0 1 5
```

The first command after the build measures generation, transitions, JSON encoding, input round trips, hashing, writes and synchronization.
It excludes file creation and the initial header. The p99 covers group processing with inputs available.
Readback, full replay verification and a warm fork are timed separately.
Each run checks the fork against the scalar reference.
On the same host, two 100,000-event runs produced a 21,162,444-byte log in 98 groups at 231–244k events/s.
Verified readback took 129–136 ms with a warm filesystem cache.
Both timing paths produced state `112d14d69f31eea0`.
These measurements characterize this host and reference codec. They establish no physical power-loss or failover guarantee.

To include a proposed clock change halfway through the final group, use a fresh output path.

```sh
taskset -c 6 engine/target/release/examples/storage "$scratch/fork.itl" 100000 1024 --review
```

The review timers include opening the warm file, verifying the history through EOF, rebuilding the edit point and executing the first changed event.
The full comparison runs first. The second starts from the in-memory snapshot and retains only the later groups.
After timing, the example compares every tail request and identity, the remaining decisions on the edited branches and all final states.
The full path retains all events and receipts in memory, so choose a bounded event count.

The last line times up to 128 evenly spaced, independent clock edits on the verified full history.
It reports index construction separately, then sums the times for each edit and each full replay.
Both collect decisions and proposed requests for the edited slot from the change onward.
Outside the timers it checks those results and all 4,096 final states after each edit.

The same benchmark takes an in-memory snapshot before the last group and verifies every restored slot against scalar execution.
The two writable restart timers (`resume_ms` and `snapshot_resume_ms`) include reopening, locking, reading the complete journal and syncing.
They run in that order after the read-only timings, with the journal warm in the filesystem cache.
Across three runs on CPU 6 on the same host, with 100,000 events in groups of 1,024, median full recovery was 134.47 ms.
Saving 501,430 bytes took 3.53 ms and restoring them plus 672 later events took 4.58 ms.
The journal was warm in the filesystem cache. These timings exclude snapshot disk I/O.

The v1 writer reuses the frame and touched-slot buffers across groups.
It still decodes every proposed input before committing the frame.
On recovery the original input bytes are available, so the reader decodes them once and requires a byte-exact re-encoding before applying the group.
It then compares the complete sequence of decisions, requests and touched states.
A frame with a valid checksum can still fail either comparison.

Five alternating trials of the storage command above compared the earlier implementation at `69b2b413041e` with this change.
On CPU 6 of the same shared host with rustc 1.99.1, the median time for full recovery fell from 134.18 to 105.68 ms.
Median group commit time for all 98 groups was 636.41 ms before and 614.77 ms after.
The first fork after readback took 4 µs before and 44 µs after, including allocation of the copied state.
All ten files were byte-identical, with SHA-256 `b5175ba7647f9eed1ef3d12d08ada2cec6c2a128c7d7d249d07eb719c911e9a3`.

### Reading canonical journal inputs

A rule can implement `Rule::read_input` to read one input from the start of its compact
JSON representation and report the number of bytes consumed. The journal re-encodes the
input line with the general encoder and requires an exact match before applying events.
If the rule declines or the encoding differs, the general decoder handles the line
and supplies any diagnostic. A rule reader must apply the same field checks as the
general decoder, including for values whose encodings round-trip. The standard
`Archive` uses [`Record::read`](standard/src/model.rs).
