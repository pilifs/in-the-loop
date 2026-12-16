# Reviewing loop changes with the Rust event engine

**A warm review of the signed Tika selection took 2.08 ms and the Hop selection took 3.25 ms.**
The two implementations returned the same four fork responses byte for byte.
Opening the signed parent still took 1.37 seconds with the source evidence cached locally.
The [brief](../../briefs/accepted/getintheloop-north-star-2.md) asks how fast a reviewer can learn the consequences of a change.
These are separate measurements of an initial review and the next edit.

## What runs

Build the [engine and Python adapter](../../engine/README.md#use-the-engine-from-python) once in a trusted checkout.
With the library installed, the existing review commands use Rust in the same process.
Use `ITL_ENGINE=rust` to require that path.
The standalone reader stays source-only and supplies an independent check.
The factory retains scheduling, dispatch, process control, publication and signing authority.

* The [stream rule](../../engine/src/stream.rs) checks the optional observer’s event order, tool requests and completion.
  The reader verifies the signed records and runs the same rule.
  On the [eight-turn example](../tools/loop_review/turns.md), changing turn 2 leaves three supported replies, one fresh request, three dependents and one unknown.
  The verifier made no model call.
* The [dependency graph](../../engine/src/dependencies.rs) follows prerequisites, prepared inputs, phase launches, shared continuations and worker results.
  The [budget index](../../engine/src/budget.rs) handles repeated edits on exact purpose and estimate classes.
  A selected guard must account for every occurrence.
  Forward sweeps and reverse reachability check one another with the supplied observation inventory.
* [Pinned recovery](../../engine/src/journal/snapshot.rs) restores state from authenticated pages and checks every later decision, effect and touched state to the requested head.
  A snapshot skips earlier frame bytes. A full scan remains necessary to audit those bytes, recover all historical effects or resume writing.
* [Delivery](../../engine/src/delivery.rs) separates requested, visible and acknowledged effects.
  The [inbox reader](../tools/loop_review/outbox.py) checks the original framing and the output commitments.
  A visible file after interruption still needs acknowledgement.
  A missing file cannot establish whether an external action ran.

## What the measurements cover

The [benchmark](../../engine/review_benchmark.py) restores the signed Tika comparison on the December cohort.
It covers 4,031 jobs, 4,215 graph vertices and 1,021 linked questions out of 1,281.
It checks the full reply on each timed fork against an audited result.
The sweep is a graph query over 470 individual request changes with 2,483 links.
It does not run a worker or infer a different worker result.

| Operation | Rust with Python adapter | Python reference |
|---|---:|---:|
| Restore and verify parent, prepare first query | 1,372 ms | 1,390 ms |
| Sweep 470 edits | 0.612 ms | 0.772 ms |
| Tika, five linked questions | 2.08 ms | 4.97 ms |
| Hop, two linked questions | 3.25 ms | 6.16 ms |

These are medians of three invocations per implementation on CPU 6 of a shared virtualized AMD Ryzen AI Max+ 395 host, rustc 1.99.1 release, 16 December 2026.
Each invocation times 21 warm requests per case with automatic full audits still enabled.
The native Tika medians ranged from 2.06 to 7.64 ms.
The parent measurement excludes interpreter startup and import from Git.
Profiling found repeated JSON encoding of reports, parent rows and receipts among the largest costs.
The source-only and Rust paths use the same original time rules and historical digests.

The [expanded publisher comparison](../tools/loop_review/consequences.md) also reproduced its original digest with 38 additional links.
The Tika detector change still reaches other questions.
The separate Hadoop choice reproduced its pinned result through the shared session path.
These checks retain the correction to the [first run’s](getintheloop-north-star-results.md) narrower analysis.

The [predecoded synthetic lease workload](../../engine/README.md#measure-replay) took 429 ms for 10 million events on one core, the median of five trials.
The longest history held 70 events and the run emitted 9,707,653 intents.
Every decision, intent and final state matched the scalar execution.
This excludes parsing, disk and dispatch.
On a separate local storage experiment with 100,000 inputs in 98 groups and 4,096 slots, median full recovery took 134.47 ms.
The 501,430-byte snapshot in memory plus a 672-event tail took 4.58 ms, across three runs with a warm filesystem cache.
All final states matched. Snapshot disk I/O is excluded.

## What changed for earlier evidence

The [projection scheduler](../tools/writer_projections.py) keeps experimental policy receipts out of project review intake.
Replaying five historical test receipts produced zero review triggers. Removing the marker in the test produced four.
Existing assessments and change records remain intact.
The [publisher regression](../tools/loop_review/publisher_history.py) reads 234 pinned files and matched 10,859 calls covering 943 finite decisions in 117 assessments.
The [occurrence tests](../tools/test_loop_evidence.py) cover mixed retained and fresh attempts, unknown citations, typed inputs and refinements to queue lineage.

The changed-test run from the starting revision through the graph and stream migration passed 175 targets with 3,065 tests executed and two skipped.
A separate delivery run passed 19 targets with 415 tests executed.
The Python and Rust readers also agreed on 360 generated inbox packets including 240 deliberate corruptions.
The timeout oracle matched all 2,873 inputs over 38 steps.
The tests exercise local recovery and simulation. No live failover or provider attribution was established.

## Reproduce

Use the checkout with its December history, Python cryptography dependency and cached Rust dependencies.
The commands read local evidence and generate no new verification work.

```sh
cargo build --release --locked --offline --manifest-path engine/Cargo.toml
cargo test --locked --offline --manifest-path engine/Cargo.toml
ITL_ENGINE=rust PYTHONPATH=llm-dlc/tools python3 -m unittest test_loop_engine test_loop_evidence
ITL_ENGINE=rust python3 engine/review_benchmark.py
ITL_ENGINE=python python3 engine/review_benchmark.py
ITL_ENGINE=rust python3 llm-dlc/tools/loop.py consequences --expect ba88a9dd972be83e841fed7d9639ea52a6bfe88d8c1b1bc59e43a3f5e614df7e
ITL_ENGINE=rust python3 llm-dlc/tools/loop.py consequences --pick llm-dlc/tools/loop_review/examples/hadoop-keep-resilience.json --check --expect c0813e69d1d57686e7702ba20c2f0fb7d69791e2f927f283f7c0177cb1212b77
python3 llm-dlc/tools/loop.py publisher
```

## Stopping point

Reached for this cycle.
The checkout uses the compiled core for projected stream handling, prompt forks, dependency queries, indexed budget selection and delivery verification.
Pinned histories reproduce through the script interface.
A corrupt snapshot, changed effect, missing dependency or incomplete delivery cannot silently become a supported result.
The independent portable path remains available.
The original factory and historical publication policy are unchanged.

Migrating the entire scheduler, commissioning independent witnesses and testing recovery across separate hosts remain outside this cycle.
No new formal proof was attempted.
