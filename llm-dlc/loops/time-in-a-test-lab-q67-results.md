# Two tests that expected a run to be held after exactly one second

Round `lab-q67`, 27 December 2026, on `2202e67f867c`. Only two tests in [jbmc.rs](../../lib/src/jbmc.rs) changed, no code of
the product. The defect is recorded as [esc-09691bc3fc4f450bb0b4eff0fd9b6df0](../regressions/esc-09691bc3fc4f450bb0b4eff0fd9b6df0.json).

## What happened

A JBMC run without a verdict is held after a while, and its formula is tried once on Z3 with extra lemmas. A note in the
run's log says after how many seconds. The test
`a_run_without_a_verdict_is_held_while_z3_proves_its_formula_with_the_lemmas` sets one second and expected the words
"after 1 s".

On 27 December at 01:49 UTC the machine was busy, and the run was held after two seconds. The note said "after 2 s", which was
right, and the test failed. It passed when repeated, but a push had to wait. The log of that failure isn't kept here, and which
revision was pushed isn't known. The line had `5d9aefbfafe7` then, with the same `jbmc.rs` as the revision used here.

The product rounds the time that has really passed, so any delay of half a second or more was enough.

## What changed

- The note has to give the seconds that the result itself records for the run, rounded as the product rounds them. Those
  have to be at least one second and at most as long as the whole run.
- `without_a_proof_from_the_lemmas_the_run_goes_on_from_where_it_was` had the same words and the same fault. There is no such
  record without a proof, so the note has to give a whole number from one second to the length of the run, rounded alike.
- Everything else that the two tests check is as strict as before. No other test in the file expects an exact time.

## The tests with a delay and with faults

The old and the new tests ran by name in one scratch copy. A pause stood in for the busy machine, so there was no load on it.
It is in `invoke` of [tla.rs](../../lib/src/tla.rs), after the program has seen that the second is over and before it stops the
run and measures the time.

| Pause | Old tests | New tests |
|---|---|---|
| none | both pass | both pass |
| 1 s, note says "after 2 s" | both fail | both pass |
| 3 s, note says "after 4 s" | both fail | both pass |
| 5 s, note says "after 6 s" | both fail | both pass |

Each of these faults in the product still makes the new tests fail:

| Fault | Test with a proof | Test without a proof |
|---|---|---|
| the note is missing, also with a pause of 3 s | fails | fails |
| the note gives no seconds | fails | fails |
| the note says "after 0 s" | fails | fails |
| the note says three or ten seconds more than it was | fails | fails |
| the note says "after 01 s" | fails | fails |
| the proof isn't taken, also with a pause of 3 s | fails | doesn't apply |

## What a very busy machine can still do

Two limits belong to what the tests set up and not to the sentence, so they are unchanged. Pauses showed where they are.

- The attempt on Z3 has two seconds, a tenth of the run's limit. With a pause of 3 s inside the attempt, between writing the
  formula and solving it, the first test fails. With 1 s it passes.
- In the second test JBMC's stand-in ends after three seconds. In the table above the program had already decided to hold the
  run when the pause came. Here the pause comes earlier, at the end of a round of the same loop, before the program looks
  whether the run has ended. After 3 s it has, so the run isn't held at all and the test fails. With 1 s it passes.
