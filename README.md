# in-the-loop

- [Install `itl` on Linux](core/engine/install.md) or [use the event engine](core/engine/guide.md).
- [Check a reviewer’s answer offline](.itl/README.md#ask-a-question-about-this-checkout) with the pinned Commons Pool sample.
- [Explore a loop](loops/README.md) or [review a past run](loops/README.md#review-a-run) without starting an agent.
- [Review a Java pull request](llm-dlc/project-proof.md) from pinned revisions.
- [Follow a brief through the factory](briefs/README.md).

**What does a Java change mean for its callers?**

Given two revisions of a Java application or library, in-the-loop checks what callers should see change and what
they can still rely on. A domain agent registers the claims and controls. The [verifier](lib/README.md) can
establish a claim within its stated bounds, find a counterexample or leave the question open with a reason.

In the [example catalog](examples/README.md#all-examples), [example 338](examples/338-commons-io-bom-reset/README.md)
proves that the repaired Commons IO stream returns the expected remaining bytes and signals end of stream
in all 36 registered histories. The caller resets the stream in 24 of them.
[Example 586](examples/586-junit-dynamic-suite-leaves/README.md) reports how two versions of JUnit behaved on
three call histories. Those JVM observations cover only the recorded calls and deployments.
Entries marked **not run** have no verdict.

**History on develop** · [Changes](https://github.com/pilifs/in-the-loop/commits/develop/itl/changes/) · [Browse notes](itl/changes/) · [How to read them](llm-dlc/history.md) · [Checker](https://github.com/pilifs/in-the-loop/commits/develop/lib/src/) · [Workflow tools](https://github.com/pilifs/in-the-loop/commits/develop/llm-dlc/tools/) · [Findings](https://github.com/pilifs/in-the-loop/commits/develop/verification/findings.md) · [All activity](https://github.com/pilifs/in-the-loop/commits/develop/)

## Three answers, and none is the model's opinion

The model writes the claims and drives the tools. The answer to each claim comes from a model checker, or from
the original JVM running a registered call history.

| Answer | What it means |
|---|---|
| **Established** | The claim holds for every input in the stated domain, within the reported bounds and assumptions |
| **Refuted** | An in-scope input reproduces the claimed failure under the [required replay checks](lib/README.md#proof-output) |
| **Left open** | The report names the blocker. [Trace a loop limit](lib/README.md#when-unwinding-runs-out) or [check a replay](lib/README.md#when-a-replay-cannot-run) |

An **observation** is a fourth kind of result, and a narrower one: what the original JVM did on the inputs,
history and environment recorded, not on every input. A declared finite domain run exhaustively can establish that
domain.

[Example 285](examples/285-spring-boot-cve-2023-34055-unbounded-http-method-labels/README.md) is the first real
target, a Spring Boot security fix (CVE-2023-34055, 2.7.17 → 2.7.18) proved on the released JARs:

```
Does the fix bound the "method" metric label?

✗ 2.7.17: refuted      method(request{getMethod()=""}) returns ImmutableTag{key="method", value=""}
                       the same input, run on a JVM, fails too
✓ 2.7.18: established  the label is one of eight names or UNKNOWN, for every request of the domain
✓ preserved            outside the fix, both releases give the same tag
```

Its proof tasks first stopped at things the verifier could not model. The work extended the verifier, reran the
unchanged claims on the same JARs, and each came out as expected.

[Example 586](examples/586-junit-dynamic-suite-leaves/README.md) reports JVM observations for three histories.
Both JUnit deployments ran the same [compiled caller](examples/586-junit-dynamic-suite-leaves/caller/PublicCaller.java).
The two dynamic tests passed whenever they ran. Each [suite failure](examples/586-junit-dynamic-suite-leaves/observations.json)
reported `NoTestsDiscoveredException`.

| History | What the test factory returned | Suite on parent | Suite on fix |
|---|---|---|---|
| Intent | Two dynamic tests | Failed | Passed |
| Control | An empty stream with no container | Failed | Failed |
| Challenge, first call | A container holding the two tests | Failed | Passed |
| Challenge, second call | An empty container | Failed | Failed |

[Example 338](examples/338-commons-io-bom-reset/README.md) asks whether the Commons IO byte-order-mark stream
returns the expected remaining bytes and then signals end of stream. The [parent check](examples/338-commons-io-bom-reset/receipts/bytes-parent/20261120T195050Z-e78d3bc3/result.json)
found a counterexample at code 13, a reset without an explicit mark. The [original proof on the fix](examples/338-commons-io-bom-reset/receipts/bytes-fix/20261120T195057Z-abe53116/result.json)
established the claim for all [36 registered histories](examples/338-commons-io-bom-reset/controls/table.json).
Of these, 12 read without resetting, 12 read once and reset without an explicit mark, and 12 call
`mark(32)`, read once and reset.
[Follow the proof](loops/java-formal-verification/README.md#follow-a-claim-to-a-verdict).

[Design principles](docs/architecture.md) explain what a replay, a qualified result and a disclosure decision each establish.

## What is here

| Where | What it is | Its layout |
|---|---|---|
| [`examples/`](examples/README.md) | The [catalog](examples/README.md#all-examples) covers constructed examples and changes to published projects. It includes bounded proofs, counterexamples and observations of registered calls on a JVM. An open result names a blocker. Entries marked **not run** have no verdict. | [Find an example](examples/README.md#find-an-example), [Layout](examples/README.md#layout) |
| [`core/engine/`](core/engine/README.md) | Rust event engine for replaying and forking agent histories on one writer per partition | [Port a decision](core/engine/README.md#port-one-decision), [Measure replay](core/engine/README.md#measure-replay) |
| [`projects/`](projects/README.md) | Shared run review, [discovery investigations](projects/discovery/README.md) and the [Pelican workflow](projects/pelican-swarm-benchmark/README.md) | [Interface and dependencies](projects/README.md#interface-and-dependencies) |
| [`lib/`](lib/README.md) | `jvmcontract`, the verifier, in Rust: a class-file reader, a bytecode interpreter and its own bounded model checker, with JBMC as a second engine. It derives contracts without a JVM and proves without `javac` | [Layout](lib/README.md#layout) |
| [`jobs/`](jobs/README.md) | The job pipeline: builds, tests, setup and proofs are queued as jobs, not run inside a session, and run under memory and CPU caps, each with a recorded result. `python3 jobs/pipeline.py view` gives every job one state and its reason, `view ID` one job's | [What it owns](jobs/README.md#what-the-pipeline-owns-and-what-a-workload-owns) |
| [`replays/`](lib/README.md#replays) | What real runs of the tools recorded, in small cases that today's code must answer the same way at every commit | [Replays](lib/README.md#replays) |
| [`verification/`](verification/README.md) | The verification workload on that pipeline (preparing and interpreting proof jobs), its artifacts, and the historical jobs and results | [Layout](verification/README.md#layout) |
| [`llm-dlc/`](llm-dlc/README.md) | How the repository is built: runs and the tools under them, session records and the [publication policy](llm-dlc/publication-guard.md), and [what was retired](llm-dlc/retired.md) | [Layout](llm-dlc/README.md#layout) |

## Explore it, or reproduce a result

**Explore it with an agent.** The quickest way in is to clone the repository and ask a coding agent about it.
Follow the checked-in evidence for the question at hand.

- **Find an example** by number with `python3 examples/tools/find.py --id 338`. Open the report and
  [follow the evidence](examples/README.md#follow-the-evidence) named in `example.json`. Check the bounds
  for a proof or the calls and controls for a JVM observation. Look for an explicit status. The
  [index](examples/index.json) leaves `verdict` blank for both 338 and 586.
- **A proof job** has a specification in `verification/jobs/` and a collected result in `verification/results/`.
  Check the source revision and [follow the job to the submitting turn](loops/java-formal-verification/writer.md).
  A job can be reused. Its result alone cannot identify who submitted it.
- **A commit** ends its message with one or more `LLM-Trace` lines. Each links a session and the SHA-256 of its
  redacted log. A line says the session was at work when the commit was made; several lines on one commit do not
  say which session wrote it ([VF-079](verification/findings.md)).
- **A session** has a summary at `llm-dlc/traces/<session-id>/summary.md`, with what it was asked, what it
  committed, and a link to its full redacted transcript; `metrics.json` beside it has its tokens and costs.
- **What went wrong and what was decided** is in [`verification/findings.md`](verification/findings.md) and in
  the decision records under `llm-dlc/decisions/`.

Use [run review](loops/README.md#review-a-run) to check attribution. Keep missing links open.
For offline questions about [the pinned inventories](.itl/README.md), start with
`itl questions list --json` after installation. The catalog covers declared inputs only.

**Reproduce one result.** [The evidence guide](examples/README.md#follow-the-evidence) shows
where a result like this one comes from. On Ubuntu 24.04 or 26.04 ([`examples/setup/`](examples/setup/README.md) has the
components and what each installs):

```bash
examples/setup/ubuntu/install.sh        # the toolchain; prompts for sudo once
exec bash                               # pick up PATH
examples/setup/ubuntu/doctor.sh         # verify it
python3 examples/tools/build.py 002     # run one constructed example and rewrite its page
```

The last command ends with `002-equality-refactor-changes-null-handling: violation (as expected)`: a refactor
believed equivalent that changes how a null is handled, found by the verifier. It takes about 20 seconds once
Gradle has the build's dependencies. [Run an example](examples/README.md#run-an-example) has the rest.

**What it takes.** Reproducing a constructed example needs little. The tools accept a machine from 8 GB of
memory, 2 CPUs and 10 GB of free disk, and are comfortable from 16 GB, 4 CPUs and 25 GB;
`python3 llm-dlc/tools/doctor.py` measures yours and says what it limits. Running the workflow that produced this
repository is another matter. A run keeps an agent session, the verifier's builds and a queue of proofs going for
hours, a real-world target builds a whole upstream project, and a single proof job may run for up to six hours.
That takes a large Linux machine and the model usage of sessions that run that long, so it is for people who want
to work on the verifier itself, not for a first look.

## How it is built

The repository is written almost entirely by models, in **runs**: one agent works toward one outcome while a
watcher session outside it judges, after each of the agent's context windows, whether it gets another.
For a [Java pull request review](llm-dlc/project-proof.md#have-a-pull-request-verified), prepare a brief before
submitting it. The queue refuses a bare list of links. For other work,
[`/orchestrate-run`](llm-dlc/README.md#a-single-agents-run) can start from a prompt or a brief.
Proofs run as queued jobs under memory and CPU caps. Each commit names the sessions at work when
it was made and the digest of each redacted log. [Disclosure rules](llm-dlc/publication-guard.md) govern which material can be shared.

## Status

The [ITL CLI](core/engine/cli/README.md#install-one-binary) installs from source on Linux. [Earlier CLI links](engine/cli/README.md) still work.
The separate Java plugin `/in-the-loop:prove-java-change` was [retired at 0.10.0](llm-dlc/retired.md#plugin-and-runtime-mode)
on 2026-11-27.

## For agents

- [`CLAUDE.md`](CLAUDE.md) is the procedure: every session is traced. The [publication guard](llm-dlc/publication-guard.md) is in local rehearsal.
- Before moving code or adding a shared interface, check the [folder map and plugin plan](restructure.md)
  and the [migration status](restructure.md#migration-status).
- To find examples close to a task: `python3 examples/tools/find.py`
  ([`examples/README.md`](examples/README.md#find-an-example)).
- Proofs, model checks, builds and setup are queued as jobs ([`jobs/README.md`](jobs/README.md); for proof jobs,
  [`verification/README.md`](verification/README.md#for-agents-making-changes-submitting-a-job)). `CLAUDE.md` says
  the little that may run inline.
- A run is started by a person, or by a watcher at a person's word, with `/orchestrate-run`; an agent never starts
  one as a step of its own work. [`llm-dlc/retired.md`](llm-dlc/retired.md) lists the workflows that came before it.

## Background

The work is inspired by [LLM-assisted formal verification at scale](https://www.anthropic.com/research/formal-verification),
which proved properties of compiled RISC-V binaries, not source code. This repository asks what the equivalent looks
like for the JVM. It started as a set of demos, from source code down to bytecode and native code, with distributed
protocols model-checked in TLA+; [`examples/approaches.md`](examples/approaches.md) has the approaches by level.

## License

Code is licensed under Apache-2.0 ([LICENSE](LICENSE)).
`examples/approaches.md`, `llm-dlc/specification.md`, and the session records in `llm-dlc/` (`README.md`, `index.json`, `summary-template.md` and `traces/`, including the published logs they point at) are licensed under CC BY 4.0 ([LICENSE-CC-BY-4.0](LICENSE-CC-BY-4.0)).
