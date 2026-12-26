# The engine test that sometimes didn't get its lock

Round `lab-q42`, 26 December 2026, on `665fa90888f3`. It settles
[the test that failed now and then](../regressions/esc-f082243f5514459bb2f5136c7f54defc.json) since 24 December. Only the test was wrong.
The program is unchanged, so `itl` needs no new build.

## What happened

`report::a_report_detaches_an_already_unlocked_reader_before_rendering` in [report.rs](../../engine/cli/src/report.rs) opens a journal
for reading and then takes the writer's lock, because the reader should have let go by then. It had let go, by closing its file. But when another
thread starts a program at that moment, the new process has a copy of every open file until it runs the program. A lock belongs to the open file,
so it stays taken until that copy is gone too. The test tried once and gave up.

In each of the four recorded failures `catalog_help_works_with_compiled_sources_and_another_or_missing_build_interpreter` ran
in the same program. It is the only one of these tests that starts processes.

A made-up journal was opened and its lock tried right after, while other threads started `/bin/true`. In the last two rows each child waits before it runs.

| Threads that start processes | Lock refused at the first try | Longest time until it came free |
|---|---|---|
| none | 0 of 2,000 | |
| 1 | 73 of 2,000 | 1.1 ms |
| 4 | 464 of 2,000 | 3.6 ms |
| 4, children wait 2 ms | 801 of 1,000 | 22 ms |
| 4, children wait 20 ms | 265 of 300 | 47 ms |

The lock always came free while the reader was still open, so the reader hadn't kept it. The reviewer reproduced it separately, with a process
started on purpose while `Store::offline` was opening a made-up journal: refused 5 of 5 times, and free once the process was gone.

## Why the program isn't affected

`Store::offline` and `Store::writer` take this lock through `directory_lock` in [the store](../../engine/local/src/lib.rs). It tries again for at least
2 seconds, and 30 where nothing can be recorded later. Commands that write together ([waiting.rs](../../engine/local/src/waiting.rs)) take it
in a loop of their own that also tries again. This was read in the code, not measured. The other tests that try only once are in the store's own test
program, which starts no processes.

## The test under load

The test now tries for up to 2 seconds, as the store does, while the reader is still open. Only a taken lock is tried again, any other error ends the test. Beside four threads that start processes:

| Test | Failed in the first round | Failed in the second, with the final text of the test |
|---|---|---|
| before | 40 of 1,000 | 125 of 1,000 |
| now | 0 of 1,000 | 0 of 1,000 |

A second small test holds both sides: a lock whose copy goes away is taken, one whose copy stays isn't. With a planted fault in the store,
a reader that keeps its lock, the repaired test still fails, after 2 seconds.
