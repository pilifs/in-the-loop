# Proof Workflow review

The original binder returns allocator ownership after failed handoff; a successful handoff retains readable values until close.

**Primary intent — open on both revisions.** Only independently recorded ownership facts. Wider memory safety remains open.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `1ba29db6142f`.** Open. Recover the existing upstream assertions and outcomes. Separate pre-teardown child bytes from root bytes after teardown.

**Landed revision `1c571606649a`.** Open. Recover the existing upstream assertions and outcomes. Separate pre-teardown child bytes from root bytes after teardown.

[Landed comparison](https://github.com/apache/arrow-java/compare/1ba29db6142f94329e3db8367b1e3fd4e48b6f30...1c571606649af3065d3352a8499d7ab811ac9670) · [Submitted PR](https://github.com/apache/arrow-java/pull/1459) · [Registered plan](plan.json) · [Recorded setup](../../../../../setups/guided-java-pr-calibration-10/setup-record.json)

## Caller claims

### Intent · allocation

The registered original allocation-failure test preserves the expected exception and inspects child allocation before teardown.

Recorded individual failed handoffs and a successful control in an isolated child allocator.

Read the recorded upstream binder tests at each pin and the named allocator/statement observations they assert.

Falsifier — Wrong exception, no pre-teardown accounting, wrong values or missing positive control.

Independent control — success

- **parent** · open · open. Recover the existing upstream assertions and outcomes. Separate pre-teardown child bytes from root bytes after teardown.
- **fix** · open · open. Recover the existing upstream assertions and outcomes. Separate pre-teardown child bytes from root bytes after teardown.

### Intent · handoff

The recorded failed statement handoff preserves the exception and discharges allocation.

Recorded individual failed handoffs and a successful control in an isolated child allocator.

Read the recorded upstream binder tests at each pin and the named allocator/statement observations they assert.

Falsifier — Wrong exception, no pre-teardown accounting, wrong values or missing positive control.

Independent control — success

- **parent** · open · open. Require evidence of the timing of the allocator read.
- **fix** · open · open. Require evidence of the timing of the allocator read.

### Control · success

A normal handoff retains readable text then returns the child allocator to its original baseline.

Recorded individual failed handoffs and a successful control in an isolated child allocator.

Read the recorded upstream binder tests at each pin and the named allocator/statement observations they assert.

Falsifier — Wrong exception, no pre-teardown accounting, wrong values or missing positive control.

Independent control — success

- **parent** · open · open. Original JVM observer reads the statement before close and the child allocator afterwards.
- **fix** · open · open. Original JVM observer reads the statement before close and the child allocator afterwards.

## Preservation and coverage

Registered controls include success.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

0 job attempt(s). 0 maintainer question(s).

## Setup limitation

Qualify each registered observation using the original collector receipts and case-owned readbacks.

- [Original two-revision setup record](../../../../../setups/guided-java-pr-calibration-10/setup-record.json)
- [Original upstream build or test job](../../../../../results/2026/12/03/20261203-170600-guided-java-pr-calib-arrow-java-1459-land-2de0db3c/result.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
