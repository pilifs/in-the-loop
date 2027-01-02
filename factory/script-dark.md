# Compare both script inventory files in isolation

The [exercise](../build/observability/script_dark_example.py) creates disposable repositories and two
private ITL journals. A synthetic writer produces the old evidence first.
The [comparison](../build/observability/script_dark.py) consumes the frozen observations and
immutable objects. It has no live feed, database argument, timer, delivery or
authority to retire the current writer. Nothing starts an observation period.

## Reproduce a comparison

Use an existing checkout with Python, Git, jj and ITL on the local path.
Run one example at a time under the experiment limit. The command accepts no
external repository, archive, journal or event file. It prints counts, elapsed
milliseconds and opaque evidence pins. It never prints raw records.

```bash
set -eu
umask 077
export TMPDIR="$HOME/.cache/in-the-loop"
D=$(mktemp -d "$TMPDIR/scripts.XXXXXXXX")
mkdir -p "$D"/{bin,home,tmp,config,cache/in-the-loop,state,store,archive,lists,transfers,data,remotes}
cp "$HOME/.cache/in-the-loop/python-case-seconds.json" "$D/cache/in-the-loop/"
for cmd in itl jj; do ln -s "$(command -v "$cmd")" "$D/bin/$cmd"; done
python3 lib/tools/experiment.py -- env -i PATH="$D/bin:/usr/bin:/bin" \
  HOME="$D/home" TMPDIR="$D/tmp" XDG_CONFIG_HOME="$D/config" XDG_CACHE_HOME="$D/cache" \
  XDG_DATA_HOME="$D/data" XDG_STATE_HOME="$D/state" ITL_DEFAULT_CHECKOUT="$D/remotes" \
  ITL_ORIGINALS_STORE="dir:$D/store" ITL_ORIGINALS_HOME="$D/archive" ITL_ORIGINALS_CACHE="$D/lists" \
  ITL_TRANSFERS_HOME="$D/transfers" ITL_ORIGINALS_UPLOAD=manual ITL_HOOKS=off ITL_LANDING_RELAY=off \
  GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null GIT_ALLOW_PROTOCOL=file \
  python3 -B -m factory.script_dark_example
```

The smallest exercise has one script request and a changed publication.
Append `--full-fixture` for the three-interval history. The fixture explicitly
settles a made-up test-cost prerequisite without running a cost job. It also
represents a lost acknowledgment by leaving the delivery open for retry and
then recovering the earlier durable publication. No external consumer runs.
The [tests](test_script_dark.py) cover corruption and missing observations.

## Evidence at three revisions

| Revision | How the comparison uses it |
|---|---|
| A, the request | Read the actual Git delta and repeat the existing landing decision. Check the cause and both script request IDs. Include landings with no request. |
| B, the render input | Read `PagePublished.madeFrom` through the matching request, then check the original writer's `requested`, `input`, submission and receipt. Feed only this commit to the private renderer. |
| C, the result | Read both admitted regular blobs and compare the complete paths, bytes and SHA-256 digests with the private pair and receipt. A changed C needs B as its sole parent. An unchanged result needs an explicit satisfaction with C equal to B. |

The [fixture](../build/observability/script_dark_fixture.py) maps disposable writer events with
the [ledger importer](../core/engine/work/ledger_load.py). The landing-only journal
has different IDs and does not promise publication outcomes. Its existing
[dark rules](../build/observability/dark_box.py) decide from Git independently of the recorded
projection requests. The [landing replay](../replays/landings/component.py)
also gets the actual changed paths. Both implementations share the landing rule,
so agreement cannot rule out a mistake in that rule itself.

The legacy publication payload lacks the loaded classifier. The fixture samples
the running writer, decision and classifier code before and after the call.
It binds the edition, actual input tree, full request, publication and Git
receipt in a private companion observation. A future authorized producer would
have to keep that observation independently. A nearby timestamp, message,
shortened ID, maintenance heartbeat or file in B cannot establish it.

The [ITL consumer](../build/observability/script_dark_render.py) uses the one Q192 render at B.
It computes both private outputs before opening the old blobs. A caller-only
landing without a request is checked separately against the writer renderer
on the same tree. This control can show that the saved inventory is stale.
It never supplies a publication or a qualifying input.

## Extend and recover

Keep each interval with its independent full pin. Start a fresh `Series` and
use `series.extend(interval, pin)`. For the next segment use
`fixture.freeze(series.end)` and extend with that return pair. Each successor
covers new records and ITL rows, updated delivery evidence and a digest of the
prior observations. The first and last records, origin, line, journal heads,
sequences, repository identities and edition must agree. A delayed relay stays
distinct from a truncated or mixed page. An invalid segment leaves the last
good position intact. A repeated segment counts once. Rebuild cold from the
same ordered pinned segments. The demonstration limits the writer ledger to
512 events, uses ITL pages of five rows and caps an interval at 8 MiB.

A pending request has no completed result. A proven publication awaiting a
delivery acknowledgment has its own count. Only separate attempt observations
establish an attempt count. A terminal state and try counter alone produce
`null`. Keep the earliest gap even if a later request succeeds. Group equivalent
inputs by the Q192 digest of relevant paths, modes and blobs and by the loaded
classifier and renderer. A difference in any repeated observation prevents a
match for that class. Rebuilding the example also checks nonzero sentinel
landing and brief counts in separate disposable state.

## Joined fixture result

The private renderer was Q192 `3c2b114922cc5f12addac4e0c262c4b9ebe0280f`
on the admitted line at `a04b661223c9b19f16688b6a5dfafc552db1f040`.
The extended exercise selected 19 Git records across three windows.

| Measure | Count |
|---|---:|
| Positive and negative decisions | 4 and 3 |
| Distinct requests and observed attempts | 4 and 6 |
| Pending, awaiting acknowledgment | 0 and 0 |
| Inapplicable, duplicate deliveries | 1 and 1 |
| Changed, unchanged publications | 1 and 2 |
| Same-code comparisons, repeated relevant inputs | 3 and 1 |
| Matched distinct inputs, differing, incomparable | 2, 0, 0 |
| Separate caller-only control | 1 |

The cold rebuild agreed. No gap remained. Comparing the private pair and
reading the two admitted blobs took 11.63, 11.81 and 17.63 ms respectively
in this sample. This excludes setup, history capture, the caller-only control
and rebuilding. These are small inputs, not estimates for a whole repository.

## Remaining evidence

The two bounded saved landing replays cover one positive and one negative
decision. Neither includes a complete real publication observation. The first
untested historical step is joining a verified request and complete writer
publication to the producing edition at B. That needs a permitted, bounded
snapshot with the original full cause, submission, descriptor, admitted objects,
both paths and digests, independently attested running code and the corresponding
ITL prefix. Attempt-level observations are additionally needed to report tries.

All rendered observations here are synthetic same-code controls. No real
or prospective input has been established. The current minimum is **100
distinct real script inputs, including 30 first observed prospectively after
the candidate was frozen**. There is no minimum number of days. One day
can suffice. Changed and unchanged publications, recovery and every
unaccounted case still matter. Only Filip can approve retiring the writer.
The earlier exercise and its measured results remain in the history.

## Resume a bounded comparison

Use the same isolated command above. On its final line substitute
`python3 -B -m factory.script_sample_example` for the one-shot example.
Append `--producer` to read [the independent producer's evidence](script-observations.md)
after the disposable writer has exited. Both paths rebuild from the beginning
and require a byte-identical final checkpoint. Neither accepts a path to an
existing writer, archive, database or journal.

The [example](../build/observability/script_sample_example.py) exercises
[the reader](../build/observability/script_sample.py). Each input is a bounded, closed
landing interval and a digest kept separately by the fixture producer.
Choose cuts after the landing decision and its request have been recorded.
A cut through an unanswered Git landing request is refused. Retain
the previous checkpoint and take a longer interval that includes the
answer. Script deliveries may still be waiting. Each page of ITL events has at most
five rows. Each stream can advance by at most 512 rows per interval. The
envelope and the checkpoint each have an 8 MiB limit. A full checkpoint
stops the comparison. Keep the old boundary and disclose the limit.

1. Keep a `Selection` independent of the submitted bytes. It identifies the
   disposable repository, the full candidate ID, the digest of the last
   packet before the freeze and the producer. Use `BEGIN` only for an
   independently established cut before the very first observation. A
   missing cut blocks a complete result.
2. Start `Sample(selection)`. For each separately pinned packet call
   `sample.append(fixture, packet, pin)`. The `q193` adapter accepts the
   original interval. The `q211` adapter requires the entire companion
   envelope under its external digest. The lease rows must agree with
   requests, actual attempts, loaded edition, render input, submission,
   receipt, publication and settlement. This adapter accepts waits, completed
   publications and verified inapplicable attempts. An inapplicable result
   earns no render or recovery credit. A capture gap or another attempt
   state stops intake. The extra observation rows have a 64 KiB limit.
3. Keep the private bytes from `raw, receipt = sample.checkpoint()` outside
   Git. Retain the latest receipt and selected final packet pin independently.
   Never establish either by hashing unknown bytes on arrival. Write new
   bytes before replacing the last known good receipt. Keep the previous
   checkpoint until the new one has been checked.
4. Call `Sample.reopen(selection, raw, receipt)` before appending the next
   interval. A stale candidate, different implementation, changed source,
   missing checkpoint or broken chain requires recovery from an independently
   verified boundary or an explicit cold replay. Start a new sample to replay
   the original ordered packets. Never turn a missing file into a fresh
   sample at the next packet.
5. Use `sample.report(last_pin)` to require the selected endpoint.
   `verifiedThrough` counts the leading windows whose evidence has settled.
   `windows` also includes inspected windows beyond a gap. The earliest
   discrepancy stays visible. `sample.work()` reports the starting window,
   intervals consumed, publication scans and checkpoint size for this read.

The [interval reader](../build/observability/script_windows.py) checks the next record
parent, line, admission journal and both ITL cursors. It retains identity
indexes, settled delivery digests, incomplete requests and the outcome for
each input group. It reads the new Git records and compares every new
publication, even a repeat. Acknowledging the earlier publication does not
scan that tree again. Recovery requires a settled retry with a verified
pair. A differing repeat invalidates its whole group.
The ledger's cumulative delivery snapshot and checkpoint indexes still
grow with the sample.

## Read the result

The saved decisions, caller-only controls and synthetic publications are
separate. An input first observed before the cut stays in that group across
retries and later appearances. `meetsCounts` checks just the two numbers.
A gap, an unresolved delivery or an unknown cut prevents `passes` even
when the numbers suffice. Review changed, unchanged, late, retried
and recovered publications separately in `coverage`. The `synthetic` result
is a diagnostic. Only the private fixture adapters exist. Real and prospective counts stay zero, and
`authorized` stays false. The one-date and twelve-date controls exercise
the file-pair counting step with invented inputs at 99/30, 100/29 and
100/30. Only the last meets both numbers. They make no claim about the
cost of rendering 100 actual trees.

In one joined exercise the independent producer had exited before the reader
opened the frozen sample. Two requests and three attempts led to one changed
and one unchanged pair. Both matched. Three negative decisions and a
caller-only comparison stayed separate. In the other exercise the last of
three windows scanned two publications. A cold rebuild scanned three. Both
reached the same checkpoint, with one distinct input on each side of the
cut. The examples report the encoded packet and checkpoint sizes, elapsed
time and peak memory of the reader process. Its memory figure excludes
children. The sizes exclude temporary Git and writer data.

A future real intake needs separate clearance for one frozen repository
and contiguous range. The independent record must identify the producer,
the repository and both ITL generations, the immutable Git objects, each
ordered envelope digest and the selected end. It must bind the candidate
and producer edition to the cut before prospective capture starts. Include
prior observations needed to rule out a repeat. Require explicit authority
to read that material in isolation. Until those conditions are met, stop at
the fixture. No file label, timestamp, replay date or self-supplied approval
can establish a real source. No collection, existing qualification or
release authority changes here.
