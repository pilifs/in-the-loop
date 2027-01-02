# Restructuring the Java proof project

**On hold at Filip's word since 1 January 2027. Nobody starts a row here until Filip says so.**

This is the part of the [restructure](restructure.md) that moves the checker, the examples and the active Java
workflow to `projects/java-proof-workflow/`. Until then these stay where they are, and the current paths are the right ones.
The Java side of the job tools [has moved already](restructure.md#a23-the-java-side-moves-and-its-keys-stay), with A2.3.
This plan grants no permission to move folders, start runs or change operational authority.

## What has to be on the line first

- **A2**, the runner without Java. See its [row](restructure.md#migration-status).
- **A3.1**, one rule that finds the checker at a job's revision. It is [done](restructure.md#paths-with-continuing-obligations).

## Status

| ID | State | Depends on | Deliverable and evidence needed to close | Owner and latest evidence |
| --- | --- | --- | --- | --- |
| A3 | Blocked | A2, A3.1 | Move the checker, examples and active Java workflow in [separate slices](#the-three-slices). [Resolve the checker at the job revision](#before-the-checker-moves). Preserve model bytes, case IDs, qualification and evidence links. | On hold · next, Filip decides when it starts · then give each slice a numbered row and a pair |

Write the rows as [restructure.md](restructure.md#leave-a-usable-handoff) says.

## The three slices

Move one at a time, each with its [rehearsal](restructure.md#before-a-move) on a disposable copy.

1. **The checker**, from `lib/` to `jvmcontract/`.
2. **The examples**, from `examples/` to `examples/` in the project.
3. **The active Java workflow**: the loop, the domain rules, the case readers and what the job tools left behind in `jobs/`.

Records, job specifications and results stay where they are.

| Destination | Current source and public interface | Dependencies and limits |
| --- | --- | --- |
| `projects/java-proof-workflow/jvmcontract/` | [Verifier](lib/README.md), manifests, sources, models, solvers, Lean, Python bindings, benchmarks, verifier tests and checker tools. Preserve the crate and binary names. | Rust and declared model or solver inputs. Document which operations actually require a JDK, JBMC or another external tool. |
| `projects/java-proof-workflow/examples/` | [Numbered catalog](examples/README.md), generators, schemas, controls and qualification. Find, validate and reproduce by case ID. | Checker and case-specific tools. Preserve pinned evidence and recorded input identities. |
| `projects/java-proof-workflow/verification/` | Java case data in `verification/projects/`, campaigns, case readers, findings and review logic from `llm-dlc/tools/`. Expose claims and verdict evidence. | Pinned upstream revisions, case data and job receipts. Preserve historical readers before changing any output destination. |
| `projects/java-proof-workflow/workflow/` | [Java loop](loops/java-formal-verification/README.md), Java rules and the domain part of [project registration](build/orchestration/queue/project_register.py). Expose review and registration over verified setup and run IDs. | Public clients, project evidence and job contracts. Keep queue ownership with the host. |
| `projects/java-proof-workflow/workloads/` | Here since A2.3: the [verification adapter](projects/java-proof-workflow/workloads/verification.py), class paths and case setup. Still to move: [`lean`](jobs/lean.py), [`project_inputs`](jobs/project_inputs.py) and the [profiles](jobs/profiles/README.md). | The bytes of the two modules at their present path are in the keys of registered proofs. Give these a key that reads both places first. The runner controls limits, permissions and receipt collection. |

## Before the checker moves

The rule of A3.1 covers what reads the checker at a job's commit. The tools that build or test it in the working copy
still name `lib/`, among them [the example runner](examples/tools/example_build.py), [its task runtime](examples/tools/targets/runtime.py),
[test selection](build/checks/cost_inventory.py) and [the Rust test run](build/checks/rust_test_run.py). The slice that moves the checker
has to teach them.

The rule has made-up tests for these. Repeat them with the real move: a pre-move job on the new runner, a new job, an old shim, two conflicting checker roots and a warm cache with a
changed tree. Refuse ambiguity. Use the rule for cache lookup, build inputs and the existing `libTree` receipt.

## After the moves

Account for the remaining Java callers and retire their old paths one by one. Verify
[historical references](restructure.md#paths-with-continuing-obligations) after removing a forwarder.
