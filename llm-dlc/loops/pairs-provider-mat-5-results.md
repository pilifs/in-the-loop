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
