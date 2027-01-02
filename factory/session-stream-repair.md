# Recover one stream on a disposable restored owner

This exercise is off. Its [runner](../build/publication/sessions/session_stream_repair_example.py) accepts
only a case name. It creates the repository, providers, journal, stores,
policy and checkpoint under fresh private scratch. There is no command to
repair an existing owner. The ordinary [owner restore](session-owner.md)
and the [continuation checks](session-continuation.md) still apply.

## Repeat one case

Use the local Python, ITL, Git and jj programs. Run one case at a time under
the experiment limits. Only counts, states and the invented range are printed.

```sh
export TMPDIR="$HOME/.cache/in-the-loop"
umask 077
python3 lib/tools/experiment.py -- python3 -B -m factory.session_stream_repair_example verified
```

| Case | What must happen |
|---|---|
| `verified` | Report the missing interval. Restore its evidence once, reopen cold and compare with the uninterrupted owner. |
| `interrupt` | Stop before writing, before committing the transaction and after its commit. Reopen at each cut and retry. |
| `fence` | A second writer gets a refusal. After deliberate takeover in the fixture the previous generation cannot write. |
| `refusals` | Reject an altered source of equal length, absent or wrong protected bytes, a different native descriptor, policy, disposition, journal, generation or snapshot, and new pending work. |
| `siblings` | Keep one missing stream visible, capture one independent stream and refuse a group that requires the missing member, including when the provider no longer lists it. |

## Evidence before recovery

The [fixture](../build/publication/sessions/session_stream_repair_lab.py) reproduces the owner's snapshot
sequence. The custody database is copied at the boundary. While the backup
continues, capture adds an observation and a seal. The journal and the
segment store in this backup include that extension. The earlier database
does not. The original disposable host is kept separately during the
exercise. Its provider survives at the same location.

The [reader](../build/publication/sessions/session_stream_repair.py) can report the gap from the
verified snapshot and restored journal alone. In the bound example events
9 and 10 cover byte offsets 66 through 132 inclusive. A later append is
already present in the provider. It cannot fill or change the older interval.

The successful control has additional protected evidence. Before the loss,
the fixture retained the original 67-byte suffix and a witness for the exact
completed custody state. The keeper binds the witness to the verified
snapshot name separately from the provider. A digest calculated from a
damaged copy on arrival cannot establish its own origin. A real keeper,
its evidence retention and any permission for such a repair remain outside
this exercise. Without an independent witness and the matching bytes the
stream stays incomplete.

The witness binds the repository, stream, source generation, two cuts,
affected byte range, logical journal position, original digest, native
descriptor, policy history and disposition. The custody digest covers the
original chain, aliases, input membership, preparations, attempts, outbox
ordering, owed work and the owner's recorded position. Generation and lease
turnover are checked against the current holder separately.

## What can change

Only a paused, isolated owner can run this repair. The two journal rows must
be exactly the next observation and seal of the same stream and generation.
Both the snapshot and restored store must resolve the original descriptor.
The reader verifies the complete earlier original chain, the protected suffix,
the matching prefix of the retained provider and its identity. Rendering
those bytes from the start under the pinned policy must agree with the
descriptor and journal. Git must still hold the required bindings and refs.

A single fenced SQLite transaction appends the original suffix and exact
seal, advances the affected input and records the two existing journal IDs
as already sent. It advances the custody cursor only if the result matches
the independently retained state. No events, permissions, transfers, Git
requests or admissions are created. A retry verifies an already completed
repair without inserting anything. The owner stays paused. A fresh process
must still establish the owner normally.

The example keeps the earlier Git binding, a public denial and one pending
operation. It compares the next cut with an uninterrupted control and checks
a further append after cold reopen. The interruption controls raise at the
transaction boundaries and discard the connection. A machine power loss
is outside the test.

## When evidence is missing

The sibling control separately repeats the existing owner's explicit,
named loss acknowledgment on invented event IDs. Repair never performs
that acknowledgment. The stream still has its old input and remains
incomplete. A new owner asks about the loss again.

The disabled independent capture selects a producer by the ordinary rules.
It considers recent sessions and required children before recording any
work. An unmapped stream or overlap with the affected group stops the
capture. A healthy sibling leaves the gap visible. The ordinary joint
commit stays blocked. Later unrelated progress changes the verified
boundary, so an old witness cannot be applied to that new history.

This first shape is limited to a complete same-generation extension, an
unchanged policy, two journal rows and a prefix of at most 4 MiB. Keep
other cases paused for independent evidence. Never substitute a later file
or shorten the journal to make a comparison succeed.
