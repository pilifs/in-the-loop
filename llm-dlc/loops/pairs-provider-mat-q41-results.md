# Q41 · Finish a long history across attempts

MAT and ma-r · mat-q41 · base `665fa90888f3b13f694a6924a3682932875df764`

## A read that could never finish

Three fresh attempts on an invented 102,510-event journal hit the original ten-second deadline
after 10.030, 10.032 and 10.033 seconds. Each returned 503 with no saved facts or board.
The journal had 120 groups of 12 two-seat rounds. All but the last group closed.

The [regression](../regressions/esc-6fda19d16b7d46c79d1c02404924b977.json)
uses `factory/operational/test_pairs_store.py::Publication.test_a_full_read_yields_an_unservable_prefix_and_resumes_at_the_safe_event`.
An invented clock passes the paging cutoff while the first batch contains a boundary at
event 5 but still lacks a handoff at event 4. The base reader ignored the cutoff and kept
working toward a board. At the real hard timeout such work was lost. In the bounded
comparison the corrected reader stops with an empty output file and a sealed prefix
through event 3. The next attempt can recover both the missing handoff and the boundary.

Changing the code, the reader, the checkpoint bytes or an event that was already read
starts the unfinished read from zero. New events do not. An unrelated code change does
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

The first handoff `bfcc64a91eb6e779096d62d8eb9f8e40b625d64f` tied an unfinished read to
the exact journal head. Every new event moves the head, so a working day started the read
over each time ([record](../regressions/esc-594cd58fce2e493986ebe5c78d7debac.json)).
Both versions ran as the normal follower on the same invented journal of about 105,600
events for at most 55 seconds, at a load of 30 to 40. One invented pair kept reporting.

| A report every | First board before | First board now |
|---|---:|---:|
| never | 25.3 s | 21.2 s |
| 20 s | none | 22.1 s |
| 5 s | none, stuck at 750 events | 23.4 s |
| 1 s | not tried | 26.9 s |

Each new board equals a separate reading from zero without a time limit, at the same
position. Within an attempt a moved journal now costs only the events that came later.
Before, the whole history was read again, and with little time left the first page of 750
events replaced the 40,500 just saved.

## Interruption and damage

On the earlier implementation at `aa9a87aa6092`, a one-byte change to the completed
checkpoint forced a cold read after an append. Killing the next ingester 1.53 seconds into
its attempt left 27,704 checked events. A fresh process resumed there and reached 61,315.
Changing one byte in that unfinished state forced a new scan from zero. It reached 48,458,
91,478 and finally 102,511. Only the last attempt published version 2. The added report
appeared in the expected round. No intermediate read returned a board.

## Display and limits

The [operator commands](../../factory/operational/pairs.md#while-reading-a-long-history)
are unchanged. The provider signals `Pairs-Progress: reading` on a guarded HTTP 503 while
leaving the pinned JSON unavailable. A viewer must recognize this header to display
“Still reading”. A 403 still clears the data and reports refusal. No live store, account,
service, web page or port was used.

The final evidence checks and rendering, and loading the saved part, must still fit in one attempt.
