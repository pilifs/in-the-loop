# Simulate a swarm on one CPU

This optional application depends only on [the engine](../Cargo.toml) with its default features disabled.
Each simulated agent handles one job. No threads, subprocesses, network calls or model credentials are needed.
The library keeps its input logs in memory.

From the repository root, run the complete simulation and fork checks with

```sh
cargo test --locked --manifest-path core/engine/Cargo.toml -p itl-swarm
```

Call it from another Rust application with

```rust
use itl_swarm::{demo, DEFAULT_AGENTS, DEFAULT_PARTITIONS};

let report = demo(DEFAULT_AGENTS, DEFAULT_PARTITIONS).unwrap();
println!("{report}");
```

With 4,096 agents in four partitions, 3,072 jobs finish successfully and 1,024 exhaust their retry allowance.
The simulation delivers 13,312 events, including 2,048 stale or duplicate responses.
Choose 1 to 1,000,000 agents and up to 1,024 partitions with at least one agent per partition.
Partitions run sequentially, so peak memory depends on the largest partition.

## What the simulation checks

The router assigns job `j` to partition `j % partitions` and local slot `j / partitions`.
The [worker rule](src/lib.rs) uses the original job and attempt numbers to match replies.
It returns requests as data, leaving execution to the application.

| Job modulo 4 | Scripted responses | Expected result |
|---|---|---|
| 0 | Acknowledgement lost, then success confirmed | Request reconciliation and finish without retrying |
| 1 | Failure, duplicate failure, success on the next attempt | Retry once and ignore the stale failure |
| 2 | Success delivered twice | Complete once |
| 3 | Two confirmed failures | Stop after the second attempt |

Each partition runs once uninterrupted.
Another owner processes the first two rounds, rejects a repeated batch and is dropped with work outstanding.
A fresh owner replays the retained prefix and consumes the remaining responses in reverse slot order.
The report counts the requests and responses once, even when the restart visits the same events again.
The simulation compares every position, decision, request and terminal state with uninterrupted execution.
The restart exercises deterministic reconstruction from retained inputs. Disk durability and delivery to external workers require separate checks.

## Replace the policy

Start with `Worker::transition` and the public `Input`, `State`, `Decision` and `Effect` types.
Keep the application responsible for routing and explicit observations.
For example, to add another retry, extend the scripted failures through the new terminal attempt and check the revised completion counts.
No registration or edits to the core are required.
