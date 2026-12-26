# Quick tests return after a busy hour

Round `lab-11`, 26 December 2026, on `a9502fa5cfe7`. It repairs
[a defect in the test selection](../regressions/esc-c31b58c80e764430acb5762472fd30e8.json) that round `mat-4` found.

## Tests that a busy machine put out

The quick run leaves a test out when its last three times are all over 0.2 seconds. A test that is left out got no new time,
so three slow starts in the same busy hours kept a quick test out until somebody changed its text.
Now each quick run also has one second for such tests. It draws them at random from those that the change reaches and adds up
their least recorded times. One quick time is enough to bring a test back. A test whose least time is over a second never fits.
The run names the tests it drew, after `usually left out, now measured again`. The rule is in
[quick_tests.py](../../lib/tools/quick_tests.py), with a section in [the guide](../../lib/README.md#how-changed-tests-are-selected).

| Checked with | Before | Now |
|---|---|---|
| A made-up test of 0.03 s with the three times of the review test, 0.565, 0.611 and 0.48 s, over 30 quick runs | still left out | back, and it stays |
| A made-up test of 5 s in the same file | left out | left out in all 30 runs |

Seven deliberate faults in the rule were each noticed by
[the new test](../../lib/tools/test_quick_tests.py): no second at all, no limit, six seconds, a fixed order, a deleted test that takes
the room, a test that is named but not run, and room that isn't used up.

**How common it was.** Of 1,602 tests left out on 26 December, 336 had once taken at most 0.2 seconds here, 164 of them
less than 0.1. Some have a new text since. 749 have a least time under a second and can be drawn.

**Why one second.** The 1,536 quick runs since 23 December were replayed on paper, each drawing from the files it had started.
In those three days one second would have measured 292 of the 336 again. A fixed number of one test for each run would have left
247 of the 749 without a turn, and two seconds would have added 18 to the 292.

**What it costs.** The same large change ran 13 times with and 13 times without the second, in turns, on a busy machine.
The medians are 14.2 and 14.9 seconds, so the difference is below what this machine shows. A run of one file that has such
tests takes about one to two seconds longer. In the replay on paper the drawn tests with their whole set-up take 1.0 second in the middle,
1.8 at the 95th percentile and 5 at most, because a class can have a set-up that all its tests share.

**The first real draws.** The quick runs of this round drew 68 different tests, some more than once. 17 of them took at most
0.2 seconds and are back.
