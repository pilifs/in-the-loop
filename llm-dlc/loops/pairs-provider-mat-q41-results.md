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

Changing the journal head, even at the same event count, or changing the code, reader or
checkpoint bytes starts the unfinished read from zero. An unrelated code change does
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

Continuous journal changes can restart recovery repeatedly. The history must stay stable
across attempts, and the final evidence checks and rendering must still fit in one attempt.
