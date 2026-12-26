# Q41 · Finish a long history across attempts

MAT and ma-r · mat-q41 · base `665fa90888f3b13f694a6924a3682932875df764`

## A read that could never finish

Three fresh attempts on an invented 102,510-event journal hit the original ten-second deadline
after 10.030, 10.032 and 10.033 seconds. Each returned 503 with no saved facts or board.
The journal had 120 groups of 12 two-seat rounds. All but the last group closed.

The [regression](../regressions/esc-6fda19d16b7d46c79d1c02404924b977.json)
uses `factory/operational/test_pairs_store.py::Publication.test_a_full_read_yields_an_unservable_prefix_and_resumes_at_the_safe_event`.
An invented clock passes the paging cutoff while the first batch contains a boundary at
event 5 (event 7 in the extended test) but still lacks a handoff at event 4.
The base reader ignored the cutoff and kept
working toward a board. At the real hard timeout such work was lost. In the bounded
comparison the corrected reader stops with an empty output file and a sealed prefix
through event 3. The next attempt can recover both the missing handoff and the boundary.

Changing the code, the reader, the checkpoint bytes or the journal between attempts
starts the unfinished read from zero. An unrelated code change does
not discard the selected facts of a completed publication. The last attempt checks current
owners, queues, writer evidence and permission before publishing.

## Automatic recovery

The same size of invented journal on `abc92be1047534bc5e06a50de69affb7a651b98d` completed in one
foreground follower with the normal ten-second limit per attempt. A rebuild of the isolated
store forced the first scan. Each row gives cumulative elapsed time and retained event count.

| Seconds | Events | Board fragments | Published version |
|---:|---:|---:|---:|
| 5.681 | 21,772 | 0 | None |
| 11.400 | 51,431 | 0 | None |
| 17.082 | 81,579 | 0 | None |
| 22.767 | 102,510 | 2 | 1 |

All 221 progress replies returned 503 on a private socket. The command returned the same
unavailable JSON and printed “still reading” in text mode. The first HTTP 200 was complete
and agreed with the command, including the expected 12 open rounds, eight recent closures
and the journal pin. Peak memory was 390 MiB including the harness and listener.

## A journal that keeps growing

The first handoff `bfcc64a91eb6e779096d62d8eb9f8e40b625d64f` discarded checked events
when the journal moved within an attempt. On 105,633 invented events a quiet reader took
25.3 seconds. With a report every 20 or five seconds it did not finish in 55 seconds.
In the latter case a retry at the deadline replaced 40,500 events with just 750.

The [growth guard](../regressions/esc-594cd58fce2e493986ebe5c78d7debac.json)
inserts reports after the last page and before checking owners. In the first handoff all
eight event types started at zero three times. With `62b8d796de6c075d8f160bbfc8ce242b73cd7a24`
the three passes start at 0, 6 and 7. The final observation matches a fresh reading.

That intermediate revision also kept progress through journal changes **between** attempts.
The restart test failed there. It kept five events from cursor 3 after a new event arrived.
The final version requires a matching head and sequence at the end of one attempt and
the start of the next. The same test now reads from zero and saves three events. A report
arriving **during** an attempt can advance the head without skipping unread events.
The last event covered by all cursors is still the paging position.

On the final reader code at `deb413b022fa`, the normal follower started cold on 102,510
invented events. Reports arrived at 5.039 and 10.006 seconds. It saved 38,573 events
at 5.886 seconds and 93,443 at 11.381 seconds. All 159 prior responses were 503,
158 with the progress header. At 14.023 seconds the first complete board included both
reports and matched the command and journal pin. The harness and reader used 421 MiB
at peak. On a 20-second reporting schedule the next cold reading took 10.594 seconds.
It finished before the first report, so that trial only measured a quiet journal.

With a report every second the follower saved 69,716 events, then published at
9.598 seconds. The first board matched the journal at event 102,520. It included eight
new reports. A ninth arrived after the selected position and before the HTTP reply.
This trial had 110 prior 503 responses. These are individual observations under
different machine loads. No interval guarantees completion.

## Interruption and damage

On the earlier implementation at `aa9a87aa6092`, a one-byte change to the completed
checkpoint forced a cold read after an append. Killing the next ingester 1.53 seconds into
its attempt left 27,704 checked events. A fresh process resumed there and reached 61,315.
Changing one byte in that unfinished state forced a new scan from zero. It reached 48,458,
91,478 and finally 102,511. Only the last attempt published version 2. The added report
appeared in the expected round. No intermediate read returned a board.

On `62b8d796de6c075d8f160bbfc8ce242b73cd7a24` ma-r tried 18 kinds of damage or change,
14 sudden stops and two restored journals. No early or incorrect board appeared.
One stop left a temporary file beside the publication witness. The existing replacement
routine predates this round. [Separate follow-up](../regressions/esc-49d1b8e54f1044bf81d1cc9809e574c0.json).

## Display and limits

The [operator commands](../../factory/operational/pairs.md#while-reading-a-long-history)
are unchanged. The provider signals `Pairs-Progress: reading` on a guarded HTTP 503 while
leaving the pinned JSON unavailable. A viewer must recognize this header to display
“Still reading”. A 403 still clears the data and reports refusal. No live store, account,
service, web page or port was used.

Changes between attempts can delay completion indefinitely. Loading the saved events
and the final evidence checks and rendering must still fit in one attempt.
