# Could the runner have skipped either checker build?

**Keep the full `lib/` tree rule.** Two builds took **653.445 wall seconds** together.
Both produced the same reported checker digest as an earlier trial, but neither could be
certified for reuse in advance. The total bounds the build steps in this sample. Elapsed
time saved and net resource savings are unknown.

## Predict from the sources first

Run these commands at the repository root with the named Git objects available locally.
They use the standard library and read-only Git commands with lazy fetching disabled.
They never open the checker cache, invoke Cargo, run a proof or consult an investigation.

```sh
study=verification/experiments/checker-builds
python3 -B "$study/compare.py" predict | cmp - "$study/predictions.json"
python3 -B "$study/compare.py" controls
python3 -B "$study/compare.py" observe
```

The first command reproduces the [predictions](predictions.json) recorded before checking
the four output identities. The [script](compare.py) takes the source commits in the order
specified for the study. It uses neither receipt contents nor future outputs to decide.
A new key is relative to earlier observations in this sequence. There is no reconstructed
cache inventory.

| Row | Source | Current `lib/` key | Narrower comparison with the preceding row |
| --- | --- | --- | --- |
| Trial 197 | `ffe23750de76` | `07af7a5ae8ad` baseline | Baseline, original build conditions unknown |
| Portion 0, 312 | `93f934a892f7` | `ab4c455d099f` new | **Unknown.** Retained tracked inputs agree. Context and freshness are unproved. |
| M0, 313 | `ef378de5ff67` | `3a161afa4a93` new | **Rebuild.** Package README and pipeline source changed. |
| M1, 310 | `ef378de5ff67` | `3a161afa4a93` seen | Same source. Independent freshness is unknown. Existing reuse earns no extra credit. |

The experiment compares Git entries, including file modes and whole subtree IDs. It sets
aside only `lib/tests/` and `lib/tools/` as possible exclusions. The candidate still needs
evidence that an excluded file cannot affect the build. A path prefix cannot provide that
evidence. The check keeps all other `lib/` entries, root Cargo configuration and manifests,
toolchain files, Git attributes, submodule declarations and the source copies of the
pipeline and verification adapter.

- For 312 only `lib/tests/costs.json`, `lib/tools/test_costs.py` and
  `lib/tools/test_test_costs.py` changed in that scope. This is the strongest lead.
- For 313 the `lib/` changes were six test or cost files and `README.md`. The
  [manifest](../../../lib/Cargo.toml) names that README. The source copy of
  `jobs/pipeline.py` changed around reader selection, format stamping and submission.
  Retaining both is conservative. Neither change proves a binary difference. The job's
  source copy and the running pipeline can differ.
- The Rust source, manifest, lock, models and solvers remained identical across these
  builds. Checking only Rust source would miss the [embedded observer](../../../lib/src/observed/helper.rs),
  [model classes](../../../lib/src/models.rs), [contracts](../../../lib/src/contract_library.rs)
  and [solver metadata](../../../lib/src/bmc/bitwuzla.rs).

A candidate needs the complete input set for that build, including generated and embedded
files, dependency sources and build scripts, the Rust and native toolchains, target,
profile, features, flags, wrappers and relevant environment. The Git comparison alone
cannot attest to these. A known change or stale executable requires a rebuild. Missing
evidence leaves the decision open. Even a positive synthetic candidate would still need
the existing origin checks before use.

## Check the observations separately

The final command refuses a changed prediction. For each pinned receipt it checks the job,
attempt, source revision and `libTree`, then verifies the report path, byte count and SHA-256
before reading its identities. Every task's `after.checker` has to agree with its statistics,
including the checker's commit and tree. No verdict enters the comparison. Build time is
counted once per distinct attempt with a successful build step, independently of task count.

| Receipt on 27 December | Tasks | Build step, seconds | Following comparison, seconds |
| --- | ---: | ---: | ---: |
| [Trial 197](../../results/2026/12/27/20261227-000822-trial-of-the-declared-inputs-decide-3-ol-b42320703566/result.json) | 3 | Cached | 11.485 |
| [Portion 0, 312](../../results/2026/12/23/20261223-225600-older-example-proofs-312-294b26d2/result.json) | 4 | 285.904 | 9.852 |
| [M0, 313](../../results/2026/12/23/20261223-225600-older-example-proofs-313-64251139/result.json) | 4 | 367.541 | 18.126 |
| [M1, 310](../../results/2026/12/23/20261223-225600-older-example-proofs-310-3d5542ef/result.json) | 7 | Cached | 119.386 |

For the trial, read the report at `ee3fcdd54ddc`. Its digest begins `5bdc96f870e9`.
The [replacement](../../../llm-dlc/loops/recheck-portions-results.md#the-report-of-row-197)
at the same path begins `4e61b914d59e` and fails that binding. For the other three reports
and all receipts use the study snapshot `5ed53a9c2085`. Only the successful 312 observation
ending in `.001.f20b17` is included. The failed earlier observation contributes nothing.

All 18 tasks report checker SHA-256
`b5e2ddfffac5741d08728af977721d69acabd4bf80cf6a1114511dfb2a0eae71`.
The receipts report x86_64, rustc and Cargo 1.99.1. Both builds used the same recorded
release command. The runner code digest changed after 312 and again after 313, while the
verification adapter blob stayed the same. These facts cannot establish the original
cached build's inputs, inherited flags, native tools, freshness or a complete dependency
list. There were zero positive cross-tree candidates, so zero observed false positives.
This sample cannot estimate a false reuse rate.

## Controls and feasibility

The real [class-table change](../../../itl/changes/2026/12/class-table-entry-fold-2c13f0bbcb799eda.md)
at `2060e9fafb72` requires a rebuild even though it also edits tests. Synthetic changes to
source, the subtree containing `models/observer.zip`, the lock, toolchain or flags each
require a rebuild. A stale executable does too. Unknown freshness or missing input evidence
returns unknown. With complete invented evidence, an irrelevant test or tooling change alone
produces a candidate. The controls supply freshness as a fact and never inspect live files.

Five separate local Python invocations per mode took median wall times of 166 ms to
predict, 81 ms for controls and 249 ms to observe including prediction. These are costs of
the offline comparison only. Gathering trustworthy build inputs and validating a stored
executable would add costs this exercise cannot measure.

The [runner](../../../jobs/workloads/verification.py) uses the full key for reservation
and lookup, serializes builds and rejects an executable older than the build start.
The timestamp check follows an incident where thirteen trees used one binary.
The [runtime](../../../examples/tools/targets/runtime.py) records the checker origin.
The [receipt reader](../merged-proofs/proof_evidence.py) requires the source's actual
`lib/` tree and checks the report against the receipt. Reusing a binary under another
tree's name would misstate that origin. Neither observed rebuild qualifies under this rule.

Where the work already permits a common source revision, sharing its existing full-tree
build is the cheapest supported option, as for M1. Keep independently pinned inputs
unchanged. Cross-tree reuse would require a separate decision on build input evidence
and how to retain the actual build origin alongside the requested source.
