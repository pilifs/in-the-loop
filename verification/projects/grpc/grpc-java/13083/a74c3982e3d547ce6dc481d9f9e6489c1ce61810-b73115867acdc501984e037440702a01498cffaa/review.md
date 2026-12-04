# Proof Workflow review

The listener and registry settle in the registered client lifecycle; the production shutdown claim has a separate evidence requirement.

**Primary intent — open on both revisions.** An individual upstream test can establish its assertions. Production channel shutdown and unrestricted schedules stay open.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `a74c3982e3d5`.** Open. Inspect original collector results; the parent stopped at its first failed assertion.

**Landed revision `b73115867acd`.** Open. Inspect original collector results; the parent stopped at its first failed assertion.

[Landed comparison](https://github.com/grpc/grpc-java/compare/a74c3982e3d547ce6dc481d9f9e6489c1ce61810...b73115867acdc501984e037440702a01498cffaa) · [Submitted PR](https://github.com/grpc/grpc-java/pull/13083) · [Registered plan](plan.json) · [Recorded setup](../../../../../setups/guided-java-pr-calibration-10/setup-record.json)

## Caller claims

### Intent · registry

The registered upstream history establishes the fixture registry, terminal listener and transport observations it records.

The named upstream deterministic fixture and its ordinary registration control.

Inspect existing two-revision upstream recorder receipts for callback order, membership, number of substreams and terminal close.

Falsifier — A mismatching or unrecorded event, or an unavailable independent registry control.

Independent control — normal

- **parent** · open · open. Inspect original collector results; the parent stopped at its first failed assertion.
- **fix** · open · open. Inspect original collector results; the parent stopped at its first failed assertion.

### Control · normal

Ordinary registration and cancellation produce the expected terminal close.

The named upstream deterministic fixture and its ordinary registration control.

Inspect existing two-revision upstream recorder receipts for callback order, membership, number of substreams and terminal close.

Falsifier — A mismatching or unrecorded event, or an unavailable independent registry control.

Independent control — normal

- **parent** · open · open. Require the actual ordinary test and its result.
- **fix** · open · open. Require the actual ordinary test and its result.

### General obligation · shutdown

The production channel terminates over the broader concurrency domain.

The named upstream deterministic fixture and its ordinary registration control.

Inspect existing two-revision upstream recorder receipts for callback order, membership, number of substreams and terminal close.

Falsifier — A mismatching or unrecorded event, or an unavailable independent registry control.

Independent control — normal

- **parent** · open · open. No independent production shutdown or unrestricted schedule evidence.
- **fix** · open · open. No independent production shutdown or unrestricted schedule evidence.

## Preservation and coverage

Registered controls include normal.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

0 job attempt(s). 0 maintainer question(s).

## Setup limitation

Qualify each registered observation using the original collector receipts and case-owned readbacks.

- [Original two-revision setup record](../../../../../setups/guided-java-pr-calibration-10/setup-record.json)
- [Original upstream build or test job](../../../../../results/2026/12/03/20261203-170600-guided-java-pr-calib-grpc-java-13083-land-ca7274c0/result.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
