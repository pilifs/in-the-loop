# Quick tests return after a busy hour

Round `lab-11`, 26 December 2026, on `a9502fa5cfe7`. It repairs
[a defect in the test selection](../regressions/esc-c31b58c80e764430acb5762472fd30e8.json) that round `mat-4` found, and settles
the two observations of [VF-138](../../verification/findings.md#vf-138-a-new-plan-attempts-test-fails-under-python-314-when-the-terminal-allows-colour-and-a-stale-jvmcontract-fails-a-proof-output-test-in-the-default-checkout) that [part B](escape-b-results.md) had left.

## Tests that a busy machine put out

The quick run leaves a test out when its last three times are all over 0.2 seconds. A test that is left out got no new time,
so three slow starts in the same busy hours kept a quick test out until somebody changed its text. Two changes repair that.

**An import no longer counts.** Each test's time included a share of its file's import beyond 0.3 seconds. That share put out the review
test where the defect was found: 0.03 seconds of its own, and three imports of about two seconds divided by three tests. In the last 1,500 runs each of the 345
test files without a shared set-up was imported in at most 0.34 seconds at least once, and the same imports took up to 26 seconds when the
machine was busy. So the share says something about the machine and nothing about the test. A test with a file of its own would have carried the whole import.

**A quick test that went out is measured again now and then**, because its own time grows on a busy machine too.
`run --changed` has one second for tests that are left out but took at most 0.2 seconds at least once on this machine. Each of them that the
change reaches has a chance of one in ten to be drawn, as long as there is room by its least recorded time. One quick time is enough to
bring a test back. A test that was never quick or whose least time is over a second is never drawn, and a run of named files draws none.
The run names the tests it drew, after `usually left out, now measured again`. The rule is in [quick_tests.py](../../lib/tools/quick_tests.py),
with a section in [the guide](../../lib/README.md#how-changed-tests-are-selected).

| A made-up file, the first four rows over 100 quick runs | Before | Now |
|---|---|---|
| A test of 0.03 s with the three times of the review test, 0.565, 0.611 and 0.48 s | still left out | back, and it stays |
| Two tests of 0.7 and 0.8 s that were quick once | left out | each measured now and then, never both in one run |
| Tests of 0.4 s and 0.82 s that were never quick, one of them alone in its file | left out | left out in all runs |
| A test of 5 s that was quick once | left out | left out in all runs |
| The recorded time of a test of 0.03 s after an import of 5.7 s, in a file of three | 1.832 s | 0.03 s |

Eleven deliberate faults in the rule were each noticed by [the new test](../../lib/tools/test_quick_tests.py): no second at all,
no limit, six seconds, drawn every time, never drawn, drawn for named files, drawn though never quick, forgotten that it was quick, a deleted
test that takes the room, a test that is named but not run, and room that isn't used up.

**One command after the landing.** Each run now remembers its quick tests. What earlier runs know has to be learned once on this machine:

```sh
python3 lib/tools/quick_tests.py
```

It reads the recorded runs, took 11 seconds in a trial on a separate file, and changes no recorded time.

Each run also takes in what the three stored times still show, before the oldest one goes. Without that, a test with one quick time and two slow
ones would have been forgotten at its next slow time, as the review of an earlier version showed. Three faults planted there were noticed too.

**How common it is.** At 16:05 UTC on 26 December 1,755 tests were left out. 489 of them had once taken at most 0.2 seconds
here, 297 less than 0.1. Some have a new text since. All but 3 of the 489 have a least time under a second and can be drawn.
In a quarter of an hour of that afternoon 158 tests went out that had been quick in one of the five runs before. Several sessions were
testing at the same time, and more than half of the slow times came from the comparison below. Only 13 of the 1,755 were out for the import alone,
all of them once quick and none over a second. So the stored times need no conversion: a draw brings these back.

**How soon a test returns.** The 1,536 quick runs since 23 December were replayed on paper, each drawing from the files it had
started. Within those three days 447 of the 489 would have been measured again, half of them within 11 hours. If every test were
drawn as long as there is room, it would be 455. But then a small change would run its one such test every time, as the review of
the first version showed.

**What it costs.** The first version, which drew whenever there was room, was compared with no draws at all: the same large change 13 times
each, in turns, on a busy machine. The medians are 14.2 and 14.9 seconds, so the difference is below what this machine shows. The final
rule draws less: a change that reaches at most ten files draws 0.3 seconds on average, and half of them draw nothing. A drawn test can take longer
than its least time, because its class can have a set-up that all its tests share. By their last times half of the draws take
at most a second in all, 95 of 100 at most 1.8 and the longest 5.

**The first real draws.** The quick runs of the first version, which drew any test under a second, drew 68 different tests, some more than
once. 17 of them took at most 0.2 seconds and are back.

**What stays out.** A quick test waits for its next change of text or for `--slow` in two cases. Its own three times are all over a second:
the three such tests that had once been quick take between 1.5 and 10 seconds in most of their runs. Or it was never quick in a recorded run. That can
happen to a new test in busy hours: for 207 of 5,360 tests the first three times were over 0.2 seconds and a later one wasn't, and 96 of them
later took less than 0.1. Drawing such tests as well would also start tests that are truly slow, and three slow times can't tell the two apart.

## A closed output in a colour terminal

[A test](../../llm-dlc/tools/test_plan_attempts.py) of the plan command gave it an output stream that was closed from the start. Where
colour is allowed, Python 3.14 asks that stream whether it is a terminal while it builds the command's options, so the test failed
there and never reached the write. Setting `NO_COLOR` had made it pass, but only for a terminal without colour.
[The record](../regressions/esc-906dee17d6b843dd8630123f69583701.json).

| Stream | Colour allowed | Colour off |
|---|---|---|
| closed from the start, as before | `ValueError` in `argparse`, nothing recorded | the write fails, the check is recorded as failed |
| closes at its first write, as now | the write fails, the check is recorded as failed | the same |
| never closes, as a control | the test fails | the test fails |

The command itself didn't change.

## An old local checker

Six tests ask the checker in `lib/target/release` if there is one. Until now they couldn't tell an old build from a wrong answer.
Cargo keeps a list of the files that it built the checker from. `jvmcontract_unfit` in
[runtime.py](../../examples/tools/targets/runtime.py) compares their dates with the checker's.
[The record](../regressions/esc-6719eacf17b4409c8a8dc9db93e45f9f.json) stays unclassified, because the binary of 21 December is gone.

| Checker | What the tests do |
|---|---|
| missing | skipped, `no built jvmcontract` |
| a source changed after the build or is gone | skipped, with the number of such sources, one of them and the build command |
| no source changed since | they run, and a wrong answer fails |
| no list, a list for another binary, or one that isn't Cargo's | the same |
| built by a pipeline job from its own commit | the same, whatever the dates |

A date that fits is no proof of a matching build. The check only refuses what is known to be old. A skipped test has checked nothing.
[The new test](../../examples/tools/targets/test_proof_output.py) puts a made-up checker through all rows. On the old code the
second row fails like a wrong answer. Ten deliberate faults were each noticed.

The case is real again: on 26 December 49 of the 203 sources had changed since the checker in the default checkout was built on
the 23rd. The live tests with a real checker didn't run in this round.
