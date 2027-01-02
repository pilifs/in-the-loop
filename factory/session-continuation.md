# Continue a disposable session journal

The [continuation reader and writer](../build/publication/sessions/session_scale.py) run only in a new,
disposable ITL repository. They share the [v1 session transitions](session-events.md).
Existing clients still use v1. No host declarations, archive transfers, capture hooks
or landing rules change.

## Use one committed position

This example uses invented data, an installed ITL executable and the checkout's Python
tools on the import path. Use a private scratch home and archive. Keep a real recovery
position separately from the data it names, under the owner's fence.

```python
from factory.services import session_scale
from factory.test_session_events import REPO, DIGEST, ref, turn

with session_scale.rehearsal(REPO, policy=DIGEST) as writer:
    start = writer.read()
    first = writer.append(*turn(1, 11), expect=start.head)
    pin = session_scale.position(first)
    with writer.resume(pin) as consumer:
        assert session_scale.position(consumer.read()) == pin
        second = writer.append(*turn(3, 11, 2, previous=first.view.heads[ref(11)]),
                               expect=first.head)
        observed = consumer.read()
        assert session_scale.extends(pin, observed)
        assert observed.head == second.head
```

A position names the logical repository, actual ITL repository, original empty head
after registration, initial request count, recorder, declaration digest, policy digest,
form and reader version. It also names the exact end head, event sequence, batch count
and ordered digest. A policy digest identifies the reader's pinned policy context.
Historical event fields still identify the policy used for each occurrence.

- Each append checks up to 128 envelopes against the current prefix in a private transaction.
  ITL records all fresh events and the new digest together with the expected head and
  previous digest generation. The request ID includes the prior head and the digest of
  the prior position and ordered new envelopes. A retry compares actor and occurrence
  time too. A repeated request cannot substitute another event under the same ID.
- The writer verifies readback before exposing a result. If another writer appended after
  the accepted request, its verified chain must contain the exact head in the receipt.
  A conflict needs a fresh read. A lost acknowledgment can be retried with the original
  IDs and contents. An exact retry alone adds nothing, even after the head has moved.
- Each reader follows missing requests in pages of 128 rows. Page head, sequence, cursor,
  recorder, request grouping, ordered digest, named value and request counts must agree.
  A truncated, mixed or invalid tail rolls back. Earlier views remain fixed while their
  [private index](../build/publication/sessions/session_scale_index.py) is open. Use one reader per connection.
- For a fresh process, `session_scale.resume(fixture, pin, policy=digest)` takes a reopened
  disposable v1 rehearsal handle to the same underlying ITL journal. It checks declarations
  and rebuilds from an empty index, checks the audit and requires the independently supplied
  end. Use `catch_up=True` only to accept a verified extension of that pin. A distinct
  consumer can read without becoming the recorder. No index, copied position, restored
  receipt or recovered grant by itself permits an external effect.

## One preparation with many pins

Use [`session_parts.preparation`](../build/publication/sessions/session_parts.py) with the original operation ID,
actor, occurrence time, repository, revision, change, attempt and ordered primary pins.
Pass all returned rows to `append` for a single atomic write. When a v1 preparation fits
it is emitted unchanged. The 16 KiB envelope and 32-element list limits still apply.

A larger list uses up to 32 [ordered parts](../build/publication/sessions/session-parts.toml) of eight pins each.
The size leaves room for 32 authors and a parent on every pin. The manifest uses the
original preparation ID, all ordered part IDs, count and digest of the complete logical
binding. More than 256 pins is unsupported. A committed part reserves its preparation and
attempt. It has no binding or permission. Retry an interrupted group with the same rows.
A conflicting reservation needs investigation. There is no automatic cancellation.

Assembly checks the canonical transport and all v1 pin rules together, including parent links
across parts. Only then can the original Git outcome and preparation join. The projected
`view.events[preparation]` shows the complete `CutBindingPrepared` with version 2 for a wide
group. Use `view.record(id)` for the actual wire envelope. Preserve the whole ITL journal
for audit. A logical view is insufficient to recover recording metadata. Retained edges and
private tails are outside the primary pin list. None gains new authority here.

## Costs and remaining limits

[Tests](test_session_scale.py) exercise v1 compatibility, continuation, failures and wide bindings.
The index stores versions on disk. Three unchanged reads fetch no events. Appending nine
fresh facts reads back nine events, with two ITL asks and one atomic apply when uncontended.
Lookup costs still depend on index depth. A cold rebuild scans and audits the entire history.
An explicit enumeration of all facts or pending decisions can also take time proportional
to history. Keep the authoritative history even when discarding the index.

| Prior events | Events fetched by a nine-event append | Cold rows through the new end | Index bytes after append |
|---:|---:|---:|---:|
| 128 | 9 | 137 | 167,936 |
| 1,024 | 9 | 1,033 | 1,118,208 |
| 4,096 | 9 | 4,105 | 4,390,912 |

These are sample observations with invented nine-event updates, padded to each starting
size with missing observations. The largest cold rebuild read 33 pages. Each projection
has a 2 MiB SQLite cache target and a 256 MiB database limit. Budget separately for
rollback files, the original ITL journal and its indexes. Exhaustion fails the read or
preflight. Discarding older evidence is never a recovery procedure.

The [archive reader](../build/publication/sessions/session_archive.py) still checks at most 1,024 linked
inventories including the selected one. A longer chain needs separate work. The
offline pages, protected occurrence supplement, owner recovery, Git writer, migration
and release paths keep their current formats. Connecting them would require handling
the physical manifest separately from its logical projection and pinning the verified
journal together with private custody and Git. This rehearsal does not select that switch.
