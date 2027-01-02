# Observe a script publication in a disposable writer

This experiment is off. It has no service switch, subscription, timer, live
directory argument or production import. A work session still does nothing
extra. The only producer uses the [Q193 fixture](../build/observability/script_dark_fixture.py),
its ordinary Git writer and two disposable ITL journals.

## Reproduce

Use local Git, jj and ITL. Run one case at a time from the checkout root.
Use the [isolated environment and timing baseline](script-dark.md#reproduce-a-comparison)
with the final module invocation replaced by one of these commands.

```sh
python3 -B -m factory.script_observations_example
python3 -B -m factory.script_observations_example --case parity
python3 -B -m factory.script_observations_example --case published
```

The [example](../build/observability/script_observations_example.py) prints counts, dispositions,
timings, sizes and an opaque digest. It fails if a control gives a different
answer. An expected gap is a successful test of refusal. Only a complete
cold comparison has `coldComplete` true. Every case is invented and contributes
zero real or prospective inputs. No report authorizes a switch.

| Case | What the reader should see |
| --- | --- |
| `clean` | One wait for the cost prerequisite, a later render input, one changed pair, one unchanged satisfaction and a caller-only control. Three negative landing decisions remain visible. |
| `pending`, `inapplicable` | A missing result with an open delivery is incomplete. A settled request with no installed script inventory in the input tree has a verifiable reason for no output. |
| `admitted` | Interrupt after admission and before the publication fact. After another landing, the real retry leaves two admissions and one publication. |
| `published` | Interrupt after the publication fact and before settlement. On the moved line the retry produces a second publication for the same request. |
| `stale` | Move the parent during the attempt. A later success cannot erase the stale attempt. |
| `parity` | From identical queued input, compare the ordinary writer with the observed writer. |
| `loss`, `bound`, `fault`, `retry-fault` | Remove a row, exhaust the byte budget, or fail capture during success or retry. The evidence stays incomplete and the ordinary effect still occurs. |
| `edition`, `unexpected` | Change a loaded classifier constant during the call, or allow an unobserved publication. Neither can qualify. |

The [producer](../build/observability/script_observation_lab.py) uses the ordinary projection
consumer for scheduling and delivery. It lets the actual retry delay expire.
Only the cost prerequisite is supplied as a fixture result. No cost job runs.
The interruption cases reach the worker's own lease release path. That path
can reduce the try count, so two different calls can both be try 1. An
ordinal alone cannot identify an attempt. The earlier simulated duplicate in
Q193 remains a separate case.

## What is kept

The [observer](../build/observability/script_observations.py) monitors selected Python call
boundaries on the consuming thread, only for the duration of one isolated
delivery. It observes the actual handler, renderer, admission, publication,
settlement and release. It does not replace the renderer or settle a delivery.
An occupied profile hook stays in place and leaves a gap. Edition samples
bracket rendering and the handler. A change that exists and disappears
entirely between samples is unobservable. An interruption that destroys the
process before export supplies no complete interval.

The private packet contains `form`, `interval`, `observations` and `gaps`.
The interval reuses Q193's Git record chain, delivery states, ledger and ITL
pages, including decisions that requested no script inventory. A row names
the full request ID, try, outcome, settlement and executing edition. A
completed row also identifies the input commit and tree, writer submission,
admission descriptor and publication. Its Q193 attestation binds the full
request including its landing cause and repository, publication with both
digests, receipt, input tree and producer edition. Only the original admission
can say whether it committed or satisfied. A recorded publication does not
prove acknowledgment.

The observer accepts only fixed fields and bounded state words, digests,
object IDs and attempt numbers. It drops raw retry details from the export.
The companion log has a 64 KiB limit and an independent running digest.
The envelope uses the Q193 8 MiB limit, 512-event bounds and five-row ITL
pages. Retained immutable object data has a separate 8 MiB bound. The fixture
links existing loose Git objects on the same filesystem. Missing or packed
objects prevent this form of export. No writer database, named refs, leases,
working tree or journal is handed to the cold reader.

## Reopen and compare

The producer replies with its digest through a separate pipe and exits.
The parent checks that digest against the bounded file before parsing.
The following interface accepts no input directory. Each invocation makes
one fresh sample, then grants temporary read access to its retained objects.

```python
from factory.services.script_observations import frozen_sample
from factory.services import script_dark, script_dark_render
from factory.base.refs import key

with frozen_sample() as (view, packet, pin):
    script_dark.require(key(packet) == pin and not packet["gaps"], "unverified")
    interval = packet["interval"]
    series = script_dark.Series()
    series.extend(interval, key(interval))
    report = script_dark_render.compare(view, series)
    script_dark.require(report["complete"], "incomplete")
```

The receipt file cannot select its own pin. This separation detects loss
and alteration after export in the exercise. Trust in a real producer or
clearance to read its data cannot come from that file or a fixture label.
Both the external pin and the independent decision, publication and byte
checks are necessary.

For the paired cost measurements, the ordinary path goes first on a copy
of the quiescent writer. The second run starts with the same pending work.
Compare event order, queue states and tries, requested and rendered pins,
file digests, submission, admitted tree and disposition. Independent commit
IDs, timestamps, lease tokens and elapsed times can differ. The timed call
includes optional capture, excluding setup and cold verification.
`extraBytes` counts the envelope and attempt references beyond the interval
with an empty attempt list. `retainedBytes` counts already stored Git objects.

## End the exercise

The hook leaves with the call and the scratch files leave with the context.
Retire the example, observer, producer fixture and associated tests and
registration together after their reader no longer imports them. There is no
writer configuration to undo. A prospective trial needs a separate decision
from Filip naming the authorized producer, independent custodian of the cut
and candidate pin, permitted retention and clearance for the reader. Existing
dark-run qualification, event declarations and writer policy remain unchanged.
