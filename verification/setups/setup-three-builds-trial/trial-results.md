# Trial of the shorter first run

Five Spring Boot pull requests with a setup on record were set up again on 2026-12-24 with `"fetch": "resolve"`: the
fetch run asked for the files that the Gradle tasks name as their inputs, and built nothing. It was to stay if it found
nearly all files in at most a third of the time of the full builds. It did not, and the user had it removed on 2026-12-25.
All five cases became ready. The [setup record](setup-record.md) has their receipts.

## The first run against the three offline builds of the same job

| Case | First run | Three builds | Share | Files missed | Estimated net effect |
|---|---|---|---|---|---|
| V03 | 528 s | 960 s | 55 % | 0 of 1,372 | 237 to 291 s saved |
| V10 | 549 s | 926 s | 59 % | 0 of 1,494 | 160 to 454 s saved |
| U33 | 242 s | 461 s | 53 % | 0 of 2,242 | 155 to 220 s saved |
| U16 | 354 s | 376 s | 94 % | 8 of 1,022 | 776 to 1,221 s lost |
| U18 | 253 s | 402 s | 63 % | 4 of 1,028 | 717 to 1,094 s lost |

Over the five cases that is a loss of 529 to 1,763 s.

U16 and U18 lose because their tests load Log4j files while they run, which no task names as an input. The first offline
run then fails, and the failed steps run once more behind the open door.

- The shares are elapsed time within one job, from the receipts. The machine was at a load of up to 140 on 30 cores.
- The net effect is an estimate, since no case ran without the option. It takes a first run that builds both pins to last
  as long as the offline builds of both, or as long in proportion as in the case's earlier receipt. The lost time is the
  failed offline run and the second fetch run, with the failed run counted as measured or as long as the one that passed.

## CPU time against the earlier setups

| Case | Before | Trial | Change |
|---|---|---|---|
| V03 | 2,679 s | 2,535 s | -5 % |
| V10 | 3,897 s | 2,868 s | -26 % |
| U33 | 3,205 s | 1,810 s | -44 % |
| U16 | 1,534 s | 3,692 s | not comparable |
| U18 | 1,556 s | 3,793 s | not comparable |

Each figure adds up the resolution and the task's job that passed, from the job results. The earlier setups of U16 and U18 ran
no tests. U18's first resolution of the trial used another 2,079 s and failed on a fault of the resolver (`9e97c2a61441`).
The change is not the option's alone: since the same day the task's job reads back what the resolution built, where it
built everything again before. That took 520 to 1,690 CPU seconds a case and takes 2 at most now.
