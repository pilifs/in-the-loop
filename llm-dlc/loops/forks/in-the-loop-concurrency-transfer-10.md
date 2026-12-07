# Fork record: in-the-loop-concurrency-transfer-10

Every new fork of this family's parent session is told to read this page before its first case. It is guidance,
not a script: a fork chooses its own approach. Before a fork solves a major snag, it checks here whether an
earlier fork met the same one.

Who writes what:

- **The tooling** (`llm-dlc/tools/fork_record.py`, called by the brief queue) writes what stands between a
  `facts` marker and its end, from the records, and rewrites it whenever the records change. Don't edit there: an
  edit is undone.
- **A fork** writes the story of each of its case turns in its own case folder (`CASE/fork-story.md`). The
  tooling adds that story to the fork's entry once, when the turn has landed.
- **The parent** keeps its own section, and curates each entry when the entry's round is back: it checks the story
  against the records, corrects and trims it, and marks what is settled. An entry stays near 40 lines outside its
  facts; the detail lives in the files it points to.

<!-- facts family -->
- **Family** `in-the-loop-concurrency-transfer-10`. This page is `llm-dlc/loops/forks/in-the-loop-concurrency-transfer-10.md`; new entries and stories follow `llm-dlc/fork-record-template.md`.
<!-- state {} -->
<!-- /facts family -->

## The parent's section

### What the brief is after

A measured answer to one question: how many of six concurrency properties from six unfamiliar Java projects does the concurrency library, **frozen as it stood at `4df18de2034a`**, establish on the merged bytecode, each with a control that would show a wrong answer. Four further cases show where the abstraction ends. A case that stops at an unsupported operation is a result, as long as the stop is named exactly. A verdict reached with a new rule, a hand-written stand-in for the algorithm or an unqualified JDK summary is not a transfer: it is a gap, recorded and not used. [Brief](../in-the-loop-concurrency-transfer-10-brief.md) · [What was fixed before any proof](../../../verification/experiments/concurrency-transfer-10/registration.md)

### What is settled

- **The baseline and the counting rules** are in the registration and are not reopened by a case: the three frozen folders by their tree ids and the six publishers by their digests, the seven routes with their bounds, what stayed open in the library and which cards that touches, what counts as a core transfer, a parent witness and a stretch result, and the bar (4 of 6, one stretch, one replayed parent counterexample). [Registration](../../../verification/experiments/concurrency-transfer-10/registration.md) · [Baseline as data](../../../verification/experiments/concurrency-transfer-10/frozen-baseline.json)
- **Each case has a card**, written before any plan or job: the property on each revision with the call that observes it, the actors, the initial state, the memory model, the controls and what counts. The card is the case's hint, and its claims go into the plan as they stand. [Cards](../../../verification/experiments/concurrency-transfer-10/cards/)
- **Setup is done before the round**, and each card names its receipt. Eight cases are under `verification/setups/concurrency-transfer-10/`, both pins built offline with their runtime closures. Flink and Ratis are under `verification/setups/vf128-wrapper-readiness/`: their first setup was withheld (this machine's Maven could not read either project), and they were set up again at the same pins on the Maven their wrappers name. A case reuses the setup in which its task is ready. What a case needs beyond it (a class path entry, a task nobody ran) is asked of setup as a job (`/run-setup`), never built inline. [First setup record](../../../verification/setups/concurrency-transfer-10/setup-record.md) · [Second, for Flink and Ratis](../../../verification/setups/vf128-wrapper-readiness/setup-record.md)
- **Round 1 is ten first attempts and no shared repair.** A repair is chosen only after its seal, from the first stops ranked by how many independent cases each halted.

### Conventions

- Cases are T1 to T6 (core) and X1 to X4 (stretch); a position is named `t1-commons-pool`, `x3-ratis`, and so on.
- Keep five kinds of evidence apart on every row: a legal model witness, a replay on original Java, exhaustive SC coverage of original bytecode, Java memory-model evidence, an inductive result. A finite JVM observation is a control, never the transfer.
- Name a first stop with one word of the registration's list (`startup`, `jdk-summary`, `operation`, `lock`, `wait`, `exception`, `actors`, `memory`, `setup`, `harness`) and the exact operation: class, method, bytecode index.
- A case writes its own folder only. What it would change in shared code is a patch under its `proposals/`, with the operation it would admit and the control that rejects a wrong one.
- A harness may be copied from one case into the next. A rule one case needed is a gap of the next case too.
- Record per case: states and transitions, first stop, runtime, peak memory, cost where known, and the files and lines of its own adapter.
- A caller's class path comes from the setup receipt (`python3 jobs/classpath.py write RECEIPT --module MODULE`), not from a list written by hand.

### Where things are

[Registration](../../../verification/experiments/concurrency-transfer-10/registration.md) · [Cards](../../../verification/experiments/concurrency-transfer-10/cards/) · [Frozen baseline](../../../verification/experiments/concurrency-transfer-10/frozen-baseline.json) · [Earlier work on the ten projects](../../../verification/experiments/concurrency-transfer-10/earlier-work.json) · [Setup request and record](../../../verification/setups/concurrency-transfer-10/) · [Flink's and Ratis's setup](../../../verification/setups/vf128-wrapper-readiness/) · [Library methods and their limits](../../../lib/README.md#bounded-schedule-coverage) · [Library results and receipts](../in-the-loop-concurrency-proof-library-brief-results.md) · [The library family's fork record](in-the-loop-concurrency-proof-library.md) · [Rounds and seals](../rounds/in-the-loop-concurrency-transfer-10) · [Results page](../in-the-loop-concurrency-transfer-10-brief-results.md)

## Past fork sessions

One entry for each session that worked this family's cases, oldest first.

<!-- entries -->
<!-- /entries -->
