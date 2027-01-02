# Restoring private session cuts

This is a disposable rehearsal of the [ITL cut contract](session-events.md). There is no
production entry point or switch. Existing [whole logs, raw streams and job artifacts](../llm-dlc/specification.md#original-outputs)
keep their stores and receipts. The writer and ITL executors keep their current ownership.
No changes to the commit hook, its warnings or its retry path are needed to exercise this code.

## Exercise an append and restore

From the root use `python3 factory test run factory/test_session_archive.py`. The
[fixtures](test_session_archive.py) start with a fresh home, state, cache, archive, list cache,
directory store and transfers area. They never open an existing archive or send a request over
the network. The [prefix replay](../replays/session-archive/made-up-prefix.json) also runs in the
changed check. The [parity example](session-parity.md) supplies six ordinary occurrences.
Compare their decoded outputs against the independent archive plan, including two names for
the same bytes. Neither the public plans nor the restricted captures are inputs to the writer.

## Who can do what

- Keep the approved routing table separate from provider input. The [transport](../build/publication/sessions/session_archive_store.py)
  requires distinct sessions, originals, restricted and public destinations. Each has an
  opaque destination, environment, positive store generation and configurable bucket name.
  Rebinding any of these requires a new authorized mapping. The sessions bucket is private.
  There is no Worker binding, custom domain, r2.dev, endpoint option or default credential.
- A rehearsal creates only a disposable sessions origin. Its separate read and write
  identities stand in for bucket-scoped service principals. The operator gives a writer both
  identities for upload and readback. The observer gets only the reader. Give agents neither
  identity nor a key lookup. The fake origin is held by the trusted test harness.
- The [service](../build/publication/sessions/session_archive.py) requires an authority callback returning a current
  repository view, the protected classification by descriptor and independent closure checks
  across the old and new locations. Only a granted, requested ordinary rendered cut is eligible.
  Supply explicit negative closure results, including any permanent withdrawals. Missing or
  stale evidence must stop delivery. A closure by digest can bar many occurrences. A withdrawal
  of just one cut leaves another independently authorized occurrence readable.
- The protected service alone maps a request to a source. Keep raw, unclassified, restricted
  and private helper input outside this path. Recheck the decision at each write and before
  delivery. A part shared by two cuts grants no access to either.

## What the origin retains

Keys are private to one repository, bucket, environment, destination, store generation and
access class. The canonical records use sorted compact ASCII JSON. These are private
records. Only the declared ITL fields go into a journal.

| Object | Contents | Write condition |
| --- | --- | --- |
| `parts` | At most 1 MiB of rendered bytes, addressed by SHA-256 within the scope | Create only |
| `cuts` | `session-archive-cut/v1` under the grant's descriptor. Exact occurrence and target, optional parent request and inventory digest, delta start and ordered offset, length and SHA-256 for each new part | Create only |
| `receipts` | `session-archive-receipt/v1` under the request. Repository, scope, request, decision, binding, complete target and occurrence, inventory digest and encoded byte count | Create only |
| `current` | `session-current/v1` per stream and rendered encoding. Request, inventory digest, owner generation, increasing generation and fresh nonce | Create if absent or replace against the observed version |

The occurrence retains the observation, source boundary, stream generation, predecessor,
normalizer, redaction, decision snapshot, uncompressed length and digest. A revised cut also
names its original. The target pins the representation, grant generation, descriptor and
location. A matching ID requires byte-for-byte agreement on the immutable receipt.
Keep the independent protected mapping, closure evidence and [journal backup](session-events.md#backup-and-limits)
alongside this store. A bucket alone cannot recreate permissions.

## Transfer and recovery

For a [disposable session commit](session-commits.md), use the
[protected writer](../build/publication/sessions/session_archive_source.py) with the same constructor as
the directory writer. Open
`book.archive_source(request, authority, layout.sessions)` as a context manager
for one `writer.perform` call. It binds a seekable cursor to that
writer’s exact grant and checks the owner again before a conditional write. Close the
source before recording the resulting facts. Use the same writer with `None` for a
source-free retry. The [measurements and limits](../llm-dlc/loops/age-q175-results.md)
cover packed v1 segments, memory, inherited proofs and independent restore.

1. Read one pinned journal prefix. Take a current service lease outside the commit path.
   Give `Writer.perform` the request ID, a seekable stream of the exact approved rendered cut,
   the lease and fresh attempt and receipt IDs and UTC time. A seekable stream can read
   segments in place. No full gzip or new copy of the prefix is required.
2. The writer hashes the supplied prefix locally. It reuses a predecessor only for the same
   policy, stream and generation with actual byte agreement. It checks the total digest
   before sending and checks each block again during upload. Rewrites and rotations retain
   independent inventories. A withdrawn or legacy-only predecessor can leave a new local
   root. An outstanding required local cut blocks advancing past it.
3. New objects use the equivalent of `If-None-Match: *` and a GET of the stored bytes.
   Inherited objects require conditional HEAD checks of the versions previously read back.
   A missing inventory or changed part leaves a gap. When several cuts are already requested,
   process them in order and retain each proof. Only the last needs to move the pointer.
   A correction or backfill behind the head cannot roll it back.
4. The simulated service checks the owner and lease again at the conditional write.
   Replacement requires the equivalent of `If-Match` on the version read. Inspect lost
   replies. A rate limit yields a retry to the caller. After an interruption on either side
   of the move, retry with the same request. Once the inventory exists the source can be
   `None`. Re-read the bytes before resuming. No request clears a spool or authorizes deletion.
5. Append the proposed `CutEffectAttempted` and `CutReceipt` to the disposable journal under
   the observed head. A moved journal requires rereading the decision. If only the performed
   attempt survived, `Reader.readback` verifies remote objects and supplies the receipt for
   that exact attempt. A corrected receipt needs a fresh attempt. The writer and observer can
   both call `verified(request)`. This requires a live ITL verification and the exact physical
   proof and bytes, including all ancestors. Equal content elsewhere cannot satisfy it.
6. Use `Reader.restore(request, out)` or add `compressed=True` for a compatibility gzip.
   Preflight the complete chain before emitting bytes. The second pass streams checked blocks.
   The caller owns the binary output stream. For gzip, each nonempty write to that stream
   must return the exact number of bytes offered, including the header and the trailer
   written on close. A short or missing count stops the restore without retrying.
   Discard interrupted output and retry into a fresh stream. The reader leaves the caller's
   stream open. A successful return confirms acceptance of the bytes, without guaranteeing
   durability.

   `restore_legacy` accepts only an explicit legacy grant and a
   trusted legacy resolver that already checks the original occurrence, inventory, receipt
   and withdrawals. It rechecks the decoded identity and preserves the gzip. A missing new
   store never triggers an old-store lookup.

## Bounds and operational checks

A delta has at most 1,024 parts and an inventory at most 256 KiB. Restore retains up to 2 MiB
of encoded inventory equivalents and bounded references within the 1,024-event journal limit.
The writer caches at most 8,192 version references for one prefix and stages one new part
at a time. A cold verifier needs neither the source nor any cache.

Metadata written per small append stays bounded. Checking every inherited version costs
linearly many HEAD requests per append and quadratically many over a long stream. Measure
that request cost before proposing a switch. The fake origin computes versions from bytes.
A live adapter must prove immutable version identity or read the bytes again. It must also
prove atomic conditional creation and replacement, durable owner fencing and rollback
detection across restarts, reliable inventory, private credentials, independent closure
availability and adherence to the host transfer budget. The fixture lock, versions and
principals model these properties in one process only. Without guarded replacement the
writer refuses to start. The [R2 adapter](session-r2.md) is off and names what is still unproven.
No provisioning, activation or cleanup is included.
