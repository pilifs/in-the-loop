# Restarting the pairs follower

MAT and ma-r · mat-6 · 26 December 2026 · base `515e30d1fb7ac52681b967bcccdf88ccf60662f9`

## Time to a fresh board

Each row uses an invented installation. Seconds run from starting a new follower process until
a guarded read first returned a complete new publication, including process startup and up to
15 ms of polling. Each restart figure is the median of three new processes. The upgrade column
shows the first run of the new code with no saved position.

| Pair events | Previous restart | First full read with new code | Restart with checkpoint | Restart after one new event |
|---:|---:|---:|---:|---:|
| 7,138 | 0.616 s | 0.691 s | 0.404 s | 0.402 s |
| 28,552 | 2.108 s | 2.162 s | 0.669 s | 0.668 s |
| 85,656 | — | 7.203 s | 1.350 s | — |

The first two sizes had the same database, journal, fixture grant and epoch before and after
upgrading. After four starts on the base we changed the provider files in the disposable
writer's line. Version five populated the checkpoint. Versions six through eight resumed
after the full event count. For version nine an event added while stopped changed the work
pin and the visible seat state. Each database gained exactly one checkpoint row. The last
size is an additional check on a new installation.

## The ten-second limit

The deadline starts later than the process launch. Counting from `checkedAtMs` through the
successful guarded read gives a conservative estimate of how much of the budget was used.
This includes publication and the confirming read. The median times were 0.268, 0.511 and
1.204 seconds, leaving about **9.73, 9.49 and 8.80 seconds** respectively. At the largest
size the full read used 7.04 seconds. A missing or damaged checkpoint still needs that slower path.

In this example the restart cost grew by roughly 12 ms per additional thousand events.
Extending that slope to ten seconds gives about 820,000 events. At an assumed 6,300 new
pair events per day from the smallest size, that is about four months. This is an
extrapolation well beyond the largest measurement. A full read at the measured rates could
still reach the deadline in roughly three weeks. Large backlogs, more seats and receipts,
slower storage or a busy machine can shorten either interval. Remeasure before relying
on either projection. The follower still checks the selected facts in memory on every reading.

## Reproduction and recovery

Each isolated installation used its own Git repository, synthetic writer, ITL journal,
state directory and fixture grant. The journal had 8, 32 or 96 successive groups of 12
two-seat rounds. Work reports alternated with checkpoint boundaries. All but the last
group closed. The command was `python3 factory store ingest --pairs --follow`, stopped
after each fresh observation. The harness checked the next version, epoch, 12 open rounds
and the checkpoint position as well as the guarded payload. No live journal or access
setting was used. The two-size measurement used the implementation at `88fda2c84fa3`
before separating the exhausted-retry error. The larger case used `d1b43578b416`.

The saved facts used 2.35, 9.42 and 28.29 MB before SQLite overhead. At the largest size
the whole experiment peaked at 272 MiB for the first read and 195 MiB on restart.
The figures include the harness, the follower, its child and file cache.

Changing one byte of a saved chunk in the smaller installation, preserving its size and
JSON syntax, caused a full read of 7,139 events. The checked result arrived in 0.909 s.
The next restart continued from the repaired checkpoint in 0.410 s. The
[storage tests](../../factory/operational/test_pairs_store.py) also check failed commits,
missing chunks, a replaced journal, a changed owner, a different writer answer and loss
of the old event. See the [operator guide](../../factory/operational/pairs.md#restart-with-the-same-store)
for the upgrade and recovery behavior.
