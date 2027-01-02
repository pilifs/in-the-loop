# Read a private session history in pages

Use this opt-in rehearsal to verify a copy, check an occurrence and follow one historical
revision. It leaves [the single-copy reader](session-readers.md), the live writer and the
release path unchanged. The copy, its independent evidence and every result are private.
There is no discovery, upload, customer data or activation in the example.

## Reproduce the measurements

From the checkout root run one invented case at a time in Bash. Use the repository's
one-minute, 1 GiB experiment envelope. The commands create a fresh directory, isolate
state before the fixture starts and use no existing archive, store or journal.

```bash
umask 077
D=$(mktemp -d "$HOME/.cache/in-the-loop/pages-XXXXXXXX")
mkdir -p "$D"/{home,tmp,state,archive,lists,store,cache/in-the-loop,config,data,transfers}
cp "$HOME/.cache/in-the-loop/python-case-seconds.json" "$D/cache/in-the-loop/"
session_page_exercise() {
    python3 lib/tools/experiment.py -- env -i PATH=/usr/bin:/bin LANG=C.UTF-8 \
        HOME="$D/home" TMPDIR="$D/tmp" XDG_STATE_HOME="$D/state" XDG_CACHE_HOME="$D/cache" \
        XDG_CONFIG_HOME="$D/config" XDG_DATA_HOME="$D/data" ITL_ORIGINALS_HOME="$D/archive" \
        ITL_ORIGINALS_CACHE="$D/lists" ITL_ORIGINALS_STORE="dir:$D/store" ITL_ORIGINALS_UPLOAD=manual \
        ITL_TRANSFERS_HOME="$D/transfers" ITL_UNDER_TEST=1 ITL_HOOKS=off \
        PYTHONPATH=.:llm-dlc/tools:lib/tools PYTHONDONTWRITEBYTECODE=1 \
        python3 -B -m factory.session_pages_fixture "$1"
}
session_page_exercise small
```

The [generator](../build/publication/sessions/session_pages_fixture.py) also accepts `1023`, `1024`, `1025`, `many`,
`large` and `long-record`. Each phase runs in a new interpreter. The production source
index is gone before the first cold read. The second read starts over for lookup.
The [quick controls](test_session_pages.py) use smaller examples, corrupt frames and
change authority at specific points. Preserve the machine timing file in an isolated
cache and inspect the quick selection with `--dry-run` before running tests.

## Supply an independently approved selection

Use [the Q99 source procedure](session-parity.md#pin-an-export), the original
[ITL boundary](session-events.md#backup-and-limits) and the
[Q104 release decisions](session-readers.md#how-to-supply-the-inputs). An authorized
inventory owner reconciles the complete range, origins, permissions and exclusions
separately from the candidate producer. The caller supplies the approval authorities.
A digest made by reading the candidate back cannot establish completeness.

The [Python API](../build/publication/sessions/session_pages.py) takes single-pass iterables of bounded
JSON values. Freeze the order of each stream independently. Use the same order for
the candidate. `Streams` takes these seven arguments in order.

| Stream | One record |
|---|---|
| `events` | A complete v1 event in original sequence order starting at 1. |
| `revisions` | One full Git ID, including the selected tip and every bound revision in scope. |
| `occurrences` | A Q104 census observation without `commits`. Preserve its independent occurrence handle, historical layout and nullable legacy cut ID. |
| `links` | A two-element list of occurrence and immutable Git revision. Keep the original order of each occurrence's links. |
| `grants` | A list of occurrence and its exact independently approved grant, including receipt and metadata digest. Omit denied grants. |
| `pages` | A list of occurrence and the approved Q104 metadata including approval digest, note, optional prior and policy. |
| `pricing` | Exactly one Q104 pricing document. |

The inventory owner keeps the following pin outside the copy. `original_head` is the
actual recording head. A restored journal can have identical events at a different
head. Do not substitute its new head. A producer may use only an independently
verified, frozen input corresponding to the same observed sequence and source range.

```python
from factory.services import session_pages as pages

selection = pages.pin(repo, revision, original_head, sequence, audited_streams)
receipt = pages.produce(path, selection, current, candidate_streams, open_object)

work = pages.Work()
answer = pages.read(path, receipt, current, permit, occurrence=opaque_handle,
                    revision=older_commit, work=work)
```

`path` is an absolute, new file in an existing owner-only, writable private directory.
`open_object(sha256)` returns a context-managed binary stream for an approved decoded
release. It must respect `read(n)` even on short reads. No provider or URL is opened
by the reader. Keep the immutable `Receipt` (including its `Pin`) separately in protected
custody. Preserve that exact value, including tuples for counts and lengths. The
file alone has no authority. `current()` returns the independently **current** pin
or fails. A permanently fixed callback is appropriate only for a quiescent authorized
rebuild. A delivery needs a fresh selection and the existing `permit(sid, kind, bytes)`
checks. Advance the approval digest on every decision change, including re-holds.

## What the answer covers

- `coverage` gives the same private counts as Q104. `inventory` separates event,
  occurrence, grant and link counts, origins, helper dispositions, visibility and
  legacy observations without a cut. Every input stream and required object is
  reconciled before an answer. `partial` covers pending roots, pending helpers
  and a still-approved prior selection during a pending extension.
- Supply an occurrence handle from the independent inventory to check its exact
  membership, origin, cut presence, selection, disposition and binding count.
  With `revision`, `linked` checks the pair. Iterate the independent inventory
  to identify every covered item. No list of all private identifiers is returned.
- `trace` follows the original revision's pins. It retains the current receipt for
  an earlier approved link even if the newer page is withdrawn. A held or withdrawn
  link has no URL, name or summary. Activity supplies no authorship. The visible
  session's existing Q104 page checks run again before returning a link. With no
  visible current page there is only the exact historical receipt to resolve.
- The copy needs each distinct selected public root and approved helper object once.
  Equal bytes do not combine identities or obligations. Compatible earlier sealed
  prefixes are checked in one pass at exact JSONL boundaries, including grandparents.
  A changed rendering, generation or policy makes no implicit prefix claim. An
  independently verified historical link alone promises no offline download.
  A denial also checks the earlier public target names of the denied occurrence.
- A recorded absence is a disposition. Unknown revisions, known unbound revisions
  and pending preparations differ. Missing inputs, unavailable evidence, unknown
  shapes, incompatible versions, stale selections, conflicting observations and
  unsupported limits raise `session_history.Incomplete` with a fixed state. An
  unreconciled hold or withdrawal stops the affected read. No fallback to another
  folder, older page, prior result or cached authority is available.

## Format, restart and bounds

Form 2, reader 1 uses the current v1 event declarations and logical prefix encoding.
The independent pin binds their versions, repository, full revision, original
head and sequence, logical event digest, census including revision links, grants,
edition including pricing, and seven record and byte totals. The physical receipt
also commits to the page width, count, total size and ordered manifest digest.
Each canonical page header names its ordinal, stream or object digest, half-open
byte range, length and SHA-256. JSON records may cross pages and UTF-8 code points
may cross reads. The consumer computes the expected header from the pinned range
and actual bytes. It requires an exact terminal commitment and EOF.

A checkpoint between metadata and objects binds the preceding headers, counts
and reconciled state. It is a consistency check, **never a shortcut for replay**.
Every open reconstructs the [private index](../build/publication/sessions/session_page_index.py), checks
all earlier events, verifies the checkpoint and reads all required objects. The
same v1 transitions operate on a bounded window of prerequisites fetched by ID.
The index retains needed facts and joins on disk. No v1 export is assembled and
no old index is trusted. Interrupted attempts confer no receipt. Retry from the
original selection, using a new path if a hard stop left private scratch behind.
A late failed current check removes only the just-installed file. Treat any copy
without both independently retained commitments as unusable.

| Resource | Limit in this rehearsal |
|---|---|
| Page | 64 bytes through 64 KiB, at most 1,048,576 pages. The width is fixed for one copy. |
| Records | 64 KiB including newline for metadata, v1's 16 KiB event limit, 4 MiB including newline for a release record. At most two million rows per metadata stream. |
| Object and copy | 512 MiB per decoded release, 8 GiB for one framed copy. Refuse a missing record terminator or a mismatched length, digest or claimed prefix. |
| Scratch | A fresh SQLite index capped at 512 MiB with a 2 MiB page cache and no persistent recovery journal. Production also needs the new copy. The final private link uses the same inode. |
| Memory | One bounded transition, frame, record and JSON parse at a time during verification. Approval can materialize one bounded Q104 session at a time. Python object overhead is additional. Use the process envelope above. |
| Lookup | Up to 128 bindings on one revision. At most 8,192 approved occurrence rows and links per session, 16 MiB of metadata and 16,384 release records. The combined approval payload defaults to 4 MiB. `approval_bytes` accepts 1 byte through Q104's 64 MiB ceiling. |

The ordinary permission check needs a whole derived session. Coverage and membership
can still be verified for a larger object. A lookup requiring an oversized page
raises `unsupported whole-session approval`. Splitting the approval into separate
checks could miss a refusal across the split. A streaming approval contract needs
a separate decision. Pricing, usage and publication policy stay unchanged.
The record count protects against many small records expanding into large in-memory
tables. Even at the highest byte budget, a session with more than 16,384 records
across its selected root and helpers cannot pass that approval step. Count both
dimensions when assessing readiness for Q106.

## Measurements on invented data

These observations used 65,536-byte pages. The first three workloads contain one
legacy object plus an observation, seal and repeated revised occurrences. Their
event and occurrence counts happen to match because the observation has no cut
and the legacy object has no journal event. The other workloads have zero events.
`many` has 5,510 independently named historical cuts and distinct objects.
`large` has one 67,239,910-byte object in 1,026 records and a 13,000-byte neighbor.
The large object splits a two-byte letter at the first page boundary. Its bytes
verify, its large approval is refused and the small link resolves. `long-record`
exercises a single 4 MiB line.

| Case | Events | Occurrences | Decoded bytes | Copy bytes | Pages | Production / verification scratch bytes |
|---|---:|---:|---:|---:|---:|---:|
| 1023 | 1,023 | 1,023 | 13,000 | 1,014,269 | 22 | 1,798,144 / 1,798,144 |
| 1024 | 1,024 | 1,024 | 13,000 | 1,015,244 | 22 | 1,802,240 / 1,802,240 |
| 1025 | 1,025 | 1,025 | 13,000 | 1,016,219 | 22 | 1,802,240 / 1,802,240 |
| small | 0 | 32 | 416,000 | 448,798 | 38 | 192,512 / 192,512 |
| many | 0 | 5,510 | 71,630,000 | 77,038,551 | 5,584 | 8,212,480 / 8,310,784 |
| large | 0 | 2 | 67,252,910 | 67,424,470 | 1,033 | 155,648 / 155,648 |
| long-record | 0 | 1 | 4,194,304 | 4,207,220 | 70 | 155,648 / 155,648 |

Each verification reads every copy byte and page above. A lookup repeats that full
pass, using the same verification scratch, then reads the additional pages below.
Times are individual wall-clock observations. The lookup time column covers only
the additional work after verification, including the first import of the renderer
and index close. Peak RSS covers the whole corresponding process, in KiB.

| Case | Production / verify / lookup peak RSS | Production / verify / added lookup ms | Added lookup pages / bytes |
|---|---:|---:|---:|
| 1023 | 26,884 / 26,760 / 35,720 | 361 / 182 / 164 | 1 / 13,153 |
| 1024 | 27,220 / 26,796 / 36,052 | 314 / 326 / 125 | 1 / 13,153 |
| 1025 | 26,484 / 26,932 / 36,088 | 285 / 199 / 80 | 1 / 13,153 |
| small | 25,808 / 25,656 / 34,264 | 52 / 16 / 184 | 1 / 13,153 |
| many | 28,340 / 26,964 / 36,272 | 3,221 / 2,835 / 206 | 1 / 13,155 |
| large | 26,432 / 25,848 / 34,404 | 526 / 179 / 118 | 1 / 13,152 |
| long-record | 50,084 / 42,252 / 50,056 | 100 / 47 / 151 | 64 / 4,204,566 |

The fixture's source generator and mapping are separate from reader scratch.
`Work` counts logical file bytes and allocated index pages. It excludes filesystem
overhead and OS caches. Scratch grows with indexed identities and bindings. Decoded
volume adds sequential reads. The longest record and whole-page approvals increase
peak memory. These are examples on a shared machine. Capacity planning needs separate measurements.

## Before Q106

Keep the original journal and audited inputs under their existing custody. Rehearse
private backup, restore and rollback with both independent pins, declaration versions
and current decision evidence. Account separately for index rebuild, old and new
storage, temporary files and interrupted copies. Establish a delivery fence, decide
how to approve large sessions and verify actual record sizes and resource limits
under separate authorization. Integrate Q103 and Q105 and migrate downstream
consumers separately. This exercise does not test production sizes, the maximum
index or copy, a live service, real approvals, crash durability, transfer or cutover.
