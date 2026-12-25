# Trial of the shorter first run

Five Spring Boot pull requests with a setup on record were set up again on 2026-12-24 with `"fetch": "resolve"`: the
fetch run asked for the files that the Gradle tasks name as their inputs, and built nothing. It was to stay if it found
nearly all files in at most a third of the time of the full builds. It did not, and the user had it removed on 2026-12-25.
All five cases became ready. The [setup record](setup-record.md) has their receipts.

## The first run against the three offline builds of the same job

| Case | First run | Three builds | Share | Files fetched later | Estimated net effect |
|---|---|---|---|---|---|
| V03 | 527.5 s | 960.5 s | 55 % | 0 of 1,372 | 237 to 291 s saved |
| V10 | 548.9 s | 926.5 s | 59 % | 0 of 1,494 | 160 to 454 s saved |
| U33 | 242.3 s | 461.2 s | 53 % | 0 of 2,242 | 155 to 220 s saved |
| U16 | 354.3 s | 375.7 s | 94 % | 27 of 1,022 | 776 to 1,221 s lost |
| U18 | 253.0 s | 401.5 s | 63 % | 17 of 1,028 | 717 to 1,094 s lost |

Using the unrounded estimates, the five cases together lost an estimated 529 to 1,763 s.

U16 and U18 load Log4j files during tests. The shorter run missed these undeclared inputs. After the first offline
round failed, the resolver fetched 8 files for U16 and 4 for U18. Rerunning the failed steps behind the open door
added another 19 and 13 respectively. The table counts both phases against all distinct paths fetched for each case.

- The share divides the two initial fetch steps’ combined time by the three successful offline steps’ combined time
  in the same receipt. The machine was at a load of up to 140 on 30 cores.
- No case ran both ways in this trial. For the ordinary first run, the estimate uses the two offline pin builds’
  combined time, either directly or multiplied by the earlier setup’s ratio of fetch to offline step time.
  For U16 and U18 it adds the elapsed time of the second fetch run and the failed offline round. The range uses
  either the measured duration of that failed round or the duration of the round that passed.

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
The trial also changed the task’s job. It now reads back what the resolution built. Rebuilding the same files had
taken 518 to 1,689 CPU seconds per case. Reading them back took less than 2 CPU seconds per case.
