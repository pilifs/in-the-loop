# A private R2 store for session cuts · built, off and untried on R2

Round ink-q176, 27 December 2026. [The adapter](../../factory/services/session_archive_r2.py) runs the ordinary append, exact restore and
interruption checks of the [session archive](../../factory/session-archive.md) as real S3 requests against a local stand-in.
**No request went to R2**, and there was no account, key or network. [How it works and what a trial needs](../../factory/session-r2.md)

## The answer on ownership

- **A replaced owner is stopped by the store itself.** Taking over rewrites the stream's pointer, so its version changes. The old owner's
  signed write is refused, also from another process and after the stand-in was killed and started again from its folder.
- **An owner holds one stream, not the whole store.** R2 checks a condition only on the object it writes.
- **A lease that ended without a successor** is refused by the stand-in in the same step as the write. Whether R2 does that isn't known.
  If it only checks on arrival, a late write of the last owner can land. The successor sees it or has already prevented it.
- **Strict expiry needs more than this adapter.** Either R2 checks the deadline in the step in which it writes, or a trusted, durable authority
  holds the pointer that counts. A service that only sends the writes one by one isn't enough. The authority would be a new service with a new
  permission, so that decision is the user's. Writes to R2 stay off.
- **A pointer that was removed or put back from outside is noticed, not prevented.** The records of its moves show it to a new process.

## Requests

Five-byte appends to one stream with one lease, forty cuts. Q101's numbers are from its directory service, the others from the stand-in.
Received bytes include metadata. They say nothing about R2's prices or speed.

| Cut | Q101 total | Q101 PUT, GET, HEAD | Q101 received | R2 total | R2 PUT, GET, HEAD | R2 received |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 14 | 4, 5, 5 | 3,021 | 22 | 5, 10, 7 | 5,557 |
| 2 | 20 | 4, 7, 9 | 6,254 | 28 | 5, 15, 8 | 12,022 |
| 10 | 44 | 4, 7, 33 | 6,476 | 52 | 5, 39, 8 | 36,388 |
| 40 | 134 | 4, 7, 123 | 6,489 | 142 | 5, 129, 8 | 127,031 |
| All 40 | 3,017 | 160, 278, 2,579 | | 3,337 | 200, 2,818, 319 | |

- Each append takes eight requests more, at every length. They look after the pointer: its record, the owner and the check for a later move.
- The growth is the same as before, three requests for each earlier cut. In Q101 they are `HEAD` requests. Here they are full reads, since an opaque
  version proves no content. A long stream therefore reads all its earlier parts again with every append.
- Claims take 5 to 9 requests on top. A new process first asks which store it is and tries both conditions, which takes 3. An existing pointer
  needs one more read, for its record.

  | Claim | New stream | Existing stream |
  |---|---:|---:|
  | By a new process | 8 | 9, so also for a replacement writer |
  | By a process that claimed before | 5 | 6 |

- Restoring the fortieth cut takes 201 requests and reads each part twice, once before any output.
- The pointer needs one small record for each claim and each move. Nothing removes them.

A cheaper check of earlier parts needs proof from the store that a version stands for the same bytes, or a stored checksum that R2 vouches for.
Neither can be shown here.

## Checks

- 32 tests with invented bytes. Two client processes and the stand-in's process take part where ownership is the question.
- They cover a race for one pointer and for one new object, a lease that ends before, on the way and inside the store, lost and unsent writes of
  every kind, other bytes, denied reads, throttling, incomplete lists, removed and older pointers, another generation, a wrong store and wrong keys.
- The signature agrees with AWS's published example. The stand-in checks signatures with code of its own.
- 56 deliberate faults in the adapter are all noticed.

in-r found three gaps in the draft. Reads took no room in the transfer limit, a lost record was written again before anyone looked, and the stand-in
checked the deadline before the write instead of with it. All three have checks now. in-r also corrected what a service in front of the bucket
could guarantee.

**Together with [the protected source of Q175](age-q175-results.md):** a class that extends both writers sent two cuts of an invented session through
the stand-in, and both restored exactly. That ran once as a bounded experiment and is no test. The capture's databases alone take over a second,
so it would be one of the slower tests.

## Not shown

- Anything about R2 itself. The [list](../../factory/session-r2.md#what-r2-has-to-show-first) names what a trial has to show first.
- Large streams, many streams at once and several machines.
- An independent comparison of the whole store, which is Q173.
