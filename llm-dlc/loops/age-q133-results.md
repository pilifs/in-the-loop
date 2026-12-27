# Session archive requests · grouping costs more reads

**Keep issuing requests as they become ready.** In the disposable [Q101 archive](../../factory/session-archive.md),
grouping 100 updates saved 99 pointer writes but added 14,355 requests overall.
It also left the pointer absent for the first 99 completed cuts. Exact reads by request
still worked. No schedule or custody rule changed.

## Warm writer, 100 updates

Every row stored the same 500 payload bytes in 100 parts and read back those same 500 bytes.
Every cut retained its inventory and receipt. All rows made 14,850 conditional HEAD probes
of inherited objects. The HEAD totals include those probes. The two byte columns count
metadata bodies only. One transfer attempt per cut, no retries.

| Group size | Pointer moves | Peak lag | Predecessor visits | PUT | GET | HEAD | Total | Metadata written | Metadata read |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 100 | 0 | 99 | 400 | 698 | 15,449 | 16,547 | 323,855 | 644,467 |
| 2 | 50 | 1 | 148 | 350 | 746 | 15,498 | 16,594 | 312,654 | 780,857 |
| 5 | 20 | 4 | 295 | 320 | 1,010 | 15,645 | 16,975 | 305,934 | 1,216,257 |
| 10 | 10 | 9 | 540 | 310 | 1,490 | 15,890 | 17,690 | 303,694 | 1,950,877 |
| 16 | 7 | 15 | 810 | 307 | 2,027 | 16,160 | 18,494 | 303,024 | 2,761,931 |
| 25 | 4 | 24 | 1,275 | 304 | 2,954 | 16,625 | 19,883 | 302,355 | 4,160,008 |
| 50 | 2 | 49 | 2,500 | 302 | 5,402 | 17,850 | 23,554 | 301,909 | 7,842,612 |
| 100 | 1 | 99 | 4,950 | 301 | 10,301 | 20,300 | 30,902 | 301,686 | 15,208,489 |

The serial control reproduced Q101. The single group matched the forecast exactly.
[The writer](../../factory/services/session_archive.py) revisits predecessors through the last
pointer, including the pointed-to cut. Every visit costs a HEAD on the inventory and a GET
each for the inventory and receipt. Saving a pointer move avoids a PUT and its readback.
The 4,851 extra visits therefore add 14,553 requests while 99 fewer moves save 198.

For a first group of size `k`, visits start at zero and sum to `k(k-1)/2`.
Each later group of size `m` starts at one and contributes `m(m+1)/2`, including a short
final group. For `n` cuts, `g` groups and `v` visits the counts are
`3n + g` PUTs, `4n + g + 2v` GETs and `5n + v + 3n(n-1)/2` HEADs.
The last term checks the part, inventory and receipt of every earlier cut.
The experiment counts actual calls and checks these predictions separately.

## Shorter streams

Total transfer operations with the same rules. A dash indicates an unmeasured combination.
The last column repeats the serial observation for one cut.

| Cuts | Serial | Groups of 2 | Groups of 5 | All pending |
|---:|---:|---:|---:|---:|
| 1 | 14 | — | — | 14 |
| 2 | 34 | 32 | — | 32 |
| 4 | 83 | 82 | — | 86 |
| 6 | 144 | 144 | — | — |
| 10 | 302 | 304 | 334 | 392 |
| 25 | 1,322 | — | 1,420 | 2,102 |

The small saving comes from starting with an empty store. For any later group of
`m` cuts, combining its requests adds `m(m-1)/2` visits and saves `m-1` moves.
Even a pair adds one request. The largest possible initial saving is two requests
by grouping just the first pair. It costs one completed cut of pointer lag.
There is no compelling reason to wait for more work.

## Availability and work outside the transfer

Lag counts completed, verified cuts since the cut named by the current pointer.
An absent pointer counts as zero completed cuts represented. Each full group of width
`m` has lag 1 through `m-1`, then zero. The sum of those observations for the 100-cut
group was 4,950, or 49.5 completed cuts behind on average. Reading an exact cut by
request does not require a current pointer.

- **Restoration.** After closing the sources and dropping the writer, replay the events
  and restore every request byte for byte with a fresh reader and empty caches.
  At 100 cuts every schedule added 5,050 HEADs and 20,200 GETs, reading 50,500 payload
  bytes and 15,208,266 metadata bytes. The reader checks the full chain before delivery
  and reads the parts again to emit them.
- **Cold writer.** At ten cuts, recreating the writer before every transfer under the
  same lease added 90 GETs and 45 HEADs to reload ancestors. Total operations rose
  from 302 to 437 for serial, 334 to 469 for groups of five and 392 to 527 for one group.
- **Interruption.** On the third cut, throttle the pointer write, then lose the reply
  to its retry. The retry alone, with no source, needed 2 PUTs, 14 GETs and 7 HEADs
  for serial, or 2 PUTs, 16 GETs and 8 HEADs for one group. Neither resent payload.
- **Controls.** Both schedules restored each of three cuts immediately after verification.
  Closing a digest denied that read before any output. A hold during transfer blocked
  custody. Hiding the first part prevented the third receipt and pointer move. In a
  separate stream, a same-size rewrite followed by a generation change preserved all
  three versions.

## Reproduce

Run the [comparison](../../factory/session_archive_bursts.py) from the repository root.
Each invocation is independent and bounded to one minute and 1 GiB. The normal arguments
are total cuts and maximum group width. Substitute the counts and widths in the tables.

```sh
python3 lib/tools/experiment.py -- python3 -B -m factory.session_archive_bursts 100 1
python3 lib/tools/experiment.py -- python3 -B -m factory.session_archive_bursts 100 100
python3 lib/tools/experiment.py -- python3 -B -m factory.session_archive_bursts 10 5 --cold
python3 lib/tools/experiment.py -- python3 -B -m factory.session_archive_bursts --controls
```

Measured on 27 December 2026 against `036075e72624`. The [fixture](../../factory/test_session_archive.py),
writer and [simulated origin](../../factory/services/session_archive_store.py) match `4177dc809f02`.
For each group, request every cut before transferring its members in order.
Each addition is a distinct four-digit counter followed by a newline. The same Q101 fixture
assigns input boundaries, authorizations and generation. Each cut uses nine journal events,
so 100 cuts fit the 1,024-event limit. For a given length the `facts` digest over the complete
event map and classifications matched across schedules. Event arrival order alone can differ.

Each JSON operation entry gives request count and body bytes. The totals remove one
instrumentation GET of the pointer per completed cut, reported in `pointerObservations`.
The experiment counts receipt reads inside predecessor lookup and observes each inherited
version probe. No archive check is bypassed. The largest uncertainty is how the eventual
store and service would implement these version checks. The totals count all requests
equally and say nothing about provider pricing or production latency.
