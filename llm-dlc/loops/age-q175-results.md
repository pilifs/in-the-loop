# Appending a rendered cut from protected segments

27 December 2026 · Q175 · Isolated Q103 and Q101 rehearsal

**Keep the prompt serial schedule and the current storage contract.** The
[reader and writer](../../factory/services/session_archive_source.py) can hand off a cut
larger than memory reserved for a transfer. The largest test cut was 10,485,921 bytes.
Opening its source took about 548 kB of traced Python allocations. The transfer peaked at
3.44 MB. The original producer still reads and hashes the entire mutable provider file.

The writer checks each distinct inherited object version again on every request. It can
share evidence for duplicate references to one immutable object **within one attempt**.
For 100 distinct five-byte appends the [Q133 control](age-q133-results.md) still costs
16,547 origin operations. No caller, credential, store policy, journal kind, budget, closure
rule, dark-run count or publication path was enabled or changed.

## What each pass proves

1. Q103 reads the live fixture file and hashes all of it, including pending bytes, to
   detect interior edits. Original custody separately reads and hashes the new suffix
   when continuity holds. A cold start or a rewrite can require another complete read.
   The producer hashes the rendered cut and reuses qualified segments. Admission has its
   own checks. Neither capture nor Git supplies an archive grant.
2. On open, the [segment reader](../../factory/services/session_segments.py) checks the
   protected binding, walks the indexed chain backwards and hashes the canonical expanded
   v1 descriptor in forward order. It reads the rendered bytes once in 64 KiB blocks,
   checking the segment digests, lengths and whole-cut digest. Unnamed temporary files
   inside private custody contain 32 bytes per segment for ordering and 84 bytes per
   block for seeking and checksums. The ordering file closes at the end of verification.
   No payload or gzip goes to scratch.
3. The [Q101 planner](../../factory/services/session_archive.py) reads the prefix and
   delta, hashing the entire cut locally. The upload rereads only the delta. Each seek
   and read uses the same pin. Actual reads check the touched blocks against opening
   evidence. A partial read can fetch up to a block extra at each edge. The cursor
   returns at most one 1 MiB part. Only the protected writer asks the source for
   `reader(subject)`. The source itself has no raw read or seek interface, so passing
   the handle to a plain Q101 writer cannot bypass the admission checks.
   The owner lock and SQLite snapshot end before waits
   at the store. The writer checks the current ordinary grant, both closure sources,
   classification, policy, custody row and exact subject through its admission fences.
4. New objects get conditional writes and complete readback. A warm writer can remember
   which versions to check. It checks them against the actual origin before committing
   the inventory. A cold writer also rebuilds that list from inventories and receipts.
   At most 8,192 distinct key and version pairs share checks in one traversal. Excess
   references still get checked. No result of a prior attempt establishes presence.
5. After producer teardown a new reader uses replayed protected facts, an empty cache
   and the read identity. Restore checks the entire chain before output and reads the
   payload a second time for output. A counting digest sink compares length and SHA-256
   with a separate full normalization of each invented input. That reference calculation
   is outside all measured phases. No restore uses the newest occurrence as a substitute.

## Measurements

The [experiment](../../factory/session_archive_work.py) uses a directory origin. The
admission case ran the disposable Git writer, a real local ITL journal and recovery.
It removed the source before opening the archive. Two records gave 131 provider bytes,
119 rendered bytes, 357 bytes of Q103 verification including the archive open, zero
assembled bytes and one matching cold restore. The other cases use an in-process Q100
view with invented accepted bindings to isolate the actual Q103 capture, source,
Q101 transfer and restore. The substitute owner guard can raise on any block.

The short and long histories add 4 and 100 distinct records of 66 rendered bytes. The
repeat case adds six identical 59-byte records. The changes case makes a same-length
edit, rotates to identical content, then changes policy. The large cases start with one
record containing 1, 4 or 8 MiB of text, append a tiny record and finally add a single
roughly 2 MiB record. Each MiB has a distinct marker. An assertion checks that payload
writes exactly equal the final length. An earlier periodic input collapsed multiple
parts into one. The tables use the corrected large cases. Other measurements are from
the implementation before the review change that translates damaged local evidence to
a gap and validates sequence numbers during the backward walk.

### Local bytes and peak allocation

All byte columns except peaks are sums over the history. Originals read and written
were equal here. The rendered column gives the size of **each** of three passes,
producer hash, open verification and local planning. Cursor reads include planning and
the extra upload pass. The scratch peak counts logical metadata bytes, excluding
filesystem overhead. Peak allocation uses tracemalloc for each phase separately.
SQLite caches, kernel buffers and child processes are outside that measure.

| Case | Provider | Originals | Rendered per pass | Cursor reads | Scratch peak | Prepare peak | Open peak | Transfer peak | Restore peak |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Short | 720 | 288 | 660 | 924 | 464 | 562236 | 479308 | 1200003 | 1194602 |
| Long | 363600 | 7200 | 333300 | 339900 | 11600 | — | — | — | — |
| Repeat | 1365 | 390 | 1239 | 1593 | 696 | 562208 | 479308 | 1198532 | 1198803 |
| Changes | 256 | 128 | 232 | 464 | 116 | 562206 | 479308 | 1196804 | 1187447 |
| 1 MiB | 5243246 | 3145907 | 5243210 | 8389099 | 4380 | 18202539 | 548023 | 3425231 | 2241531 |
| 4 MiB | 14680430 | 6291635 | 14680394 | 20972011 | 8412 | 34162733 | 548470 | 3431044 | 2242070 |
| 8 MiB | 27263342 | 10485939 | 27263306 | 37749227 | 13788 | 67716534 | 547687 | 3433964 | 2243226 |

### Normal transfer

Operations include readback. Metadata and payload are written / fetched bytes crossing
the simulated service boundary. Probe bytes are the inherited bodies hashed **at the
origin** to model conditional HEAD, or fetched by the client in the GET comparison.
A fresh writer for each cut defines cold. The Q133 row excludes the separate pointer
observations as in the control.

| Case | PUT | GET | HEAD | Metadata | Payload | Inherited probes | Probe bytes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Q133 serial | 400 | 698 | 15449 | 323855 / 644467 | 500 / 500 | 14850 | — |
| Short | 16 | 26 | 41 | 12743 / 22244 | 264 / 264 | 18 | 17837 |
| Short cold | 16 | 38 | 47 | 12743 / 39685 | 264 / 264 | 18 | 17837 |
| Long | 400 | 698 | 15449 | 324749 / 646246 | 6600 / 6600 | 14850 | 15277211 |
| Long cold | 400 | 10598 | 20399 | 324749 / 15596757 | 6600 / 6600 | 14850 | 15277211 |
| Long GET | 400 | 15548 | 599 | 324749 / 15596757 | 6600 / 333300 | 14850 | 15277211 |
| Repeat Q101 | 19 | 40 | 80 | 19227 / 35212 | 59 / 354 | 45 | 45047 |
| Repeat | 19 | 40 | 70 | 19227 / 35212 | 59 / 354 | 35 | 44457 |
| Changes | 13 | 22 | 22 | 12219 / 18349 | 116 / 232 | 0 | 0 |
| 1 MiB | 15 | 22 | 31 | 9930 / 16364 | 3145889 / 3145889 | 11 | 2106246 |
| 4 MiB | 18 | 25 | 40 | 10263 / 17030 | 6291617 / 6291617 | 17 | 8398368 |
| 8 MiB | 22 | 29 | 52 | 10714 / 17925 | 10485921 / 10485921 | 25 | 16787864 |
| 8 MiB GET | 22 | 54 | 27 | 10714 / 28404 | 10485921 / 27263306 | 25 | 16787864 |

For distinct one-part deltas, validating the two metadata objects and one part of each
earlier cut takes `3 n (n - 1) / 2` probes. The bounded GET alternative checks each
body against the expected digest. It transfers another 15,277,211 bytes in the long
case and saves no requests. A missing or changed ancestor fails both methods. Reducing
this further would require fresh service evidence covering **every** pinned version in
the exact store generation, such as a verified batch response or a service guarantee
of durable retention of the whole authenticated set. A pointer, old receipt or cache
cannot provide that fact. Keep checking individually or refuse if evidence is missing.
Mutable input continuity and full local prefix hashing also remain quadratic over a
growing stream. Removing either would need a separately qualified continuity proof.

### Time and independent restore

Seconds below are one observation on a shared host. Only the long histories omit tracing to fit the
experiment bound. The other Q175 cases trace each reported phase separately. Cold restore always uses a fresh reader, regardless of writer reuse.
The tables support no inference about hosted throughput or price.

| Case | Prepare | Open | Transfer | Restore | Restored | Restore GET / HEAD | Metadata / payload bytes read |
|---|---:|---:|---:|---:|---:|---:|---:|
| Admission | 1.397 | .017 | .181 | .004 | 1 | 4 / 1 | 2803 / 238 |
| Short | 1.159 | .034 | .535 | .016 | 4 | 40 / 10 | 29292 / 1320 |
| Short cold | 1.187 | .035 | .461 | .015 | 4 | 40 / 10 | 29292 / 1320 |
| Long | 23.103 | .881 | 11.719 | 1.711 | 100 | 20200 / 5050 | 15252868 / 666600 |
| Long cold | 32.103 | 1.443 | 19.349 | 1.611 | 100 | 20200 / 5050 | 15252868 / 666600 |
| Long GET | 27.223 | 1.083 | 16.450 | 1.993 | 100 | 20200 / 5050 | 15252868 / 666600 |
| Repeat Q101 | 1.168 | .070 | .567 | .019 | 6 | 84 / 21 | 62051 / 2478 |
| Repeat | 1.617 | .107 | .755 | .026 | 6 | 84 / 21 | 62051 / 2478 |
| Changes | 1.165 | .083 | .450 | .013 | 4 | 16 / 4 | 11550 / 464 |
| 1 MiB | 2.038 | .064 | .710 | .038 | 3 | 34 / 6 | 18186 / 10486420 |
| 4 MiB | 2.777 | .131 | .754 | .071 | 3 | 52 / 6 | 19185 / 29360788 |
| 8 MiB | 2.621 | .076 | 1.092 | .132 | 3 | 76 / 6 | 20524 / 54526612 |

### Interrupted attempts

With the first two versions verified, hiding the first part or substituting a
same-length body stopped the third before a pointer or receipt write. A late hold
stopped the conditional pointer write. A rate limit yielded to the caller. After a
crash immediately after the move, the producer and old writer were discarded. The same
request resumed with no source, including a lost reply on the receipt. It needed 1 PUT
(receipt only), 12 GET and 6 HEAD, writing 1,428 metadata bytes and reading 10,706
metadata and 176 payload bytes. This took .025 s and peaked at 1,191,846 traced bytes.
A second retry proposed no effect. All three versions restored. The
[focused checks](../../factory/test_session_archive_work.py) also exercise a
missing local predecessor, a mutated blob, changed owner during a read, grant and
bucket mixups, and a policy change inside the pointer write.

## Reproduce with invented data only

From the checkout use a fresh private scratch directory. The limiter launches each
measurement separately. The wrapper discards the host environment before running the
fixture. Each fixture scopes its own stores and journals again. Confirm both listings
are empty before the first measurement.

```sh
set -eu
mkdir -p "$HOME/.cache/in-the-loop/tmp"
root=$(mktemp -d "$HOME/.cache/in-the-loop/tmp/archive-work.XXXXXXXX")
mkdir -p "$root/tmp"
fixture_path="/usr/bin:/bin:$(dirname "$(command -v jj)"):$(dirname "$(command -v itl)")"
archive_fixture() {
    python3 lib/tools/experiment.py -- env -i LANG=C.UTF-8 PATH="$fixture_path" \
        HOME="$root/home" TMPDIR="$root/tmp" XDG_CACHE_HOME="$root/cache" \
        XDG_CONFIG_HOME="$root/config" XDG_STATE_HOME="$root/state" XDG_DATA_HOME="$root/data" \
        GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_ALLOW_PROTOCOL=file \
        ITL_WORK_HOME="$root/journal" ITL_TRANSFERS_HOME="$root/transfers" ITL_HOOKS=off \
        ITL_ORIGINALS_HOME="$root/archive" ITL_ORIGINALS_STORE="dir:$root/store" \
        ITL_ORIGINALS_CACHE="$root/list-cache" ITL_ORIGINALS_OFF=1 python3 -B "$@"
}
archive_fixture -c 'import factory, artifacts
for access in ("ordinary", "restricted"):
    rows = list(artifacts.store_for(access).list(""))
    assert not rows
    print(access, rows)'
archive_fixture -m factory.session_archive_bursts 100 1
for scenario in admission short long repeat changes 1 4 8 failures; do
    archive_fixture -m factory.session_archive_work "$scenario"
done
for scenario in short long; do
    archive_fixture -m factory.session_archive_work "$scenario" --cold
done
archive_fixture -m factory.session_archive_work repeat --control
for scenario in long 8 failures; do
    archive_fixture -m factory.session_archive_work "$scenario" --get
done
```

Only packed v1 descriptors and indexed blobs produced by this rehearsal are supported
as new sources. Existing loose cuts and legacy gzip restores retain their original
readers. The actual reopening fence, future journal and binding formats, independent
store parity, private transport guarantees, operational transfer budget and migration
rehearsal still need integration checks. No real provider, archive, account or endpoint
was used. Leave the path off.
