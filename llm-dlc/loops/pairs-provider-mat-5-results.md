# Work updates · real data · mat-5

26 December 2026 · MAT and ma-r · starting revision `12533a800e6c224c6b652213a3170f0256940794`

Counts and times only. Nothing from the real journal is copied here, into a test or into a commit.

## A busy journal

A reading is only valid if the journal keeps the same head from its first page to its last question.
It started over once and then failed. A failed reading hides the published board, even one with
40 seconds left, until the next reading from the beginning succeeds.

One reading of the real journal took 0.38 s at the median and 0.75 s at most, in 96 readings
over eight quiet minutes. All 96 succeeded, with four new events in that time. The day before had about
10,000. Their arrival times, laid over a reading every 15 seconds, give the failed readings for a whole day:

| One reading takes | 2 attempts, before | 3 | 4 | 5 attempts, now |
|---|---|---|---|---|
| 0.38 s | 33 | 7 | 2 | 1 |
| 0.75 s | 72 | 24 | 10 | 5 |
| 1.2 s | 128 | 49 | 22 | 11 |

The figures are a calculation from recorded times, averaged over ten phases of the 15-second clock.
The ten-second limit of a whole reading is unchanged and ends the attempts too. A line that keeps
moving gets the same five attempts, then the board is published as partial, as before.

### The test against the old code

The invented journal moves in the first four attempts and stands still in the fifth. The file at
`12533a800e6c224c6b652213a3170f0256940794` gives up after the second attempt with `unstable work
position`. It also publishes a partial board after the second move of the line, although a later attempt finds
it at rest. The current file succeeds in both cases and still gives up when all five attempts fail. A still
journal is read once by both.

## Private readings

The initial source read and v2 validation took 740 ms for 7,138 pair events. The following
measurements overlapped a fresh private store catching up, a separate terminal read and the
Unix listener. Each sample used a new locked copy of the journal. Writer evidence was read
at its own position. No grant was issued, no board was served and the private copies were removed.

| Elapsed seconds | Cold read through validation, ms | Repeat on that copy, ms | Open editor rounds matching terminal updates |
|---|---|---|---|
| 0 | 676 | 357 | 12 of 12 |
| 15 | 696 | 341 | 12 of 12 |
| 30 | 798 | 356 | 12 of 12 |
| 45 | 699 | 339 | 12 of 12 |

The private follower caught up with 18,835 writer events in about 5.2 seconds. Without
permission all four CLI reads and four socket requests refused access. The follower's attempts
were 15,002, 15,009 and 15,012 ms apart. These are attempt intervals. The source heads did
not change inside this sample. Successful publication intervals during continuous arrivals
still need an operator-authorized measurement. The reader's ten-second budget also includes
child startup and grant checks, which the source measurements exclude.

## Four busy minutes with an invented journal

This trial covers what the ungranted reading of real data could not, successful publications while the
journal moves. A disposable installation held 7,024 invented events in 12 rounds and its own fixture
grant. A writer added 113 events at the pace of the busiest four minutes of the real journal, taken over
as gaps in milliseconds only. The real follower published and the real listener answered every 0.25 s.

| | Result |
|---|---|
| First board, with child start and grant checks | 0.92 s after the start of the follower |
| Boards in 240 s | 17 in one epoch, each 15.0 s after the last |
| Answers from the socket | 916, all HTTP 200 and complete |

The same trial with two attempts instead of five had the same result. At the calculated rates a gap in 17
readings is unlikely either way, so this shows the rhythm and not the gain from more attempts. The line did
not move in it.

## Compare after permission

The [operator check](../../factory/operational/pairs.md#check-refuse-and-recover) compares
open editor rounds only when both source positions match. Two open support-only rounds were
outside the terminal selection. In a further comparison all 12 editor rounds matched and
the terminal called for one check. Reporting the match alone would have hidden that warning.
The comparison preserves the warning and exits 3.

The [invented cases](../../factory/operational/test_pairs_read.py) include a successor with a
previous worker's handoff, an equal-size substitution of one round for another, changing source
positions, a new publication, expiry and revocation. A refusal reveals no counts. In review, 23 of 30
faults planted one at a time were noticed. A single missing round, a single extra one, a closed round, a
changed label, an unclear owner, a reported problem and a contradictory option were added as cases. Now all 30 are.
