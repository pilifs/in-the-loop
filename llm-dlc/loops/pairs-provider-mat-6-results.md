# Restarting the pairs follower

MAT and ma-r · mat-6 · 26 December 2026 · base `515e30d1fb7ac52681b967bcccdf88ccf60662f9`

## Time to a fresh board

Each row uses an invented installation. Seconds run from starting a new follower process until
a guarded read first returned a complete new publication, including process startup and up to
15 ms of polling. Each restart figure is the median of three new processes. The upgrade column
shows the first run of the new code with no saved position.

| Pair events | Previous restart | First full read with new code | Restart with checkpoint | Restart after one new event |
|---:|---:|---:|---:|---:|
| 10,251 | 0.831 s | 0.865 s | 0.415 s | 0.431 s |
| 41,004 | 2.941 s | 3.064 s | 0.881 s | 0.678 s |

Both sizes had the same database, journal, fixture grant and epoch before and after
upgrading. After four starts on the base we changed the provider files in the disposable
writer's line. Version five populated the checkpoint. Versions six through eight resumed
after the full event count. For version nine an event added while stopped changed the work
pin and the visible seat state. Each database gained exactly one checkpoint row.

## The ten-second limit

The deadline starts later than the process launch. Counting from `checkedAtMs` through the
successful guarded read gives a conservative estimate of how much of the budget was used.
This includes publication and the confirming read. The median times were 0.272 and 0.742
seconds, leaving about **9.73 and 9.26 seconds** respectively. The first upgrade readings
used 0.723 and 2.921 seconds. A missing or damaged checkpoint still needs that slower path.

In these two examples the restart cost grew by roughly 15 ms per additional thousand events.
Extending that slope to ten seconds gives about 647,000 events. At an assumed 6,300 new
pair events per day from the smaller size, that is about 100 days. This is an
extrapolation well beyond the largest measurement. A full read at the measured rates could
still reach the deadline in roughly three weeks. Memory pressure, more seats and receipts,
slower storage or a busy machine can shorten either interval. Remeasure before relying
on either projection. The follower still checks the selected facts in memory on every reading.

## Reproduction and recovery

Each isolated installation used its own Git repository, synthetic writer, ITL journal,
state directory and fixture grant. The journal had 12 or 48 successive groups of 12
two-seat rounds. Work reports alternated with checkpoint boundaries. All but the last
group closed. The command was `python3 factory store ingest --pairs --follow`, stopped
after each fresh observation. The harness checked the next version, epoch, 12 open rounds
and the checkpoint position as well as the guarded payload. No live journal or access
setting was used. The comparison used the base above and the implementation at
`dcd32b906978` including the selection check described below.

The saved facts used 3.37 and 13.53 MB before SQLite overhead. At four times the starting
size the experiment peaked at 168 MiB for the first read and 124 MiB on restart.
The figures include the harness, the follower, its child and file cache. An additional
sanity check at 85,656 events on `d1b43578b416` before the selection correction took
7.203 s from launch for a full read and a median of 1.350 s for three restarts.

In an earlier trial at `88fda2c84fa3`, changing one byte of a saved chunk, preserving its size and
JSON syntax, caused a full read of 7,139 events. The checked result arrived in 0.909 s.
The next restart continued from the repaired checkpoint in 0.410 s. The
[storage tests](../../factory/operational/test_pairs_store.py) also check failed commits,
missing chunks, a replaced journal, a changed owner, a different writer answer and loss
of the old event. See the [operator guide](../../factory/operational/pairs.md#restart-with-the-same-store)
for the upgrade and recovery behavior.

## A change to event selection

During review of `a60e1541ae77e063a2ee0629414e9eb170a4ed35`, the
reviewer changed how a synthetic installation interpreted earlier reports. Restart still
showed 12 seats as reviewed, while a full read under the new code showed 12 incomplete.
The handoff was outside the writer line at detection. It was still outside at
`239c26ebe77173dfb5c30438d2eac8a36af39c01`. The last event was unaffected.

The [regression](../regressions/esc-964b965f94a64b50910c38c531ee632c.json)
uses `factory/operational/test_pairs_store.py::Publication.test_restarted_child_checks_the_anchor_and_never_reuses_the_saved_board`.
An invented handoff precedes an unchanged boundary. The bounded comparison loaded
the historical capture module with the same test and a temporary store. At `a60e1541ae77`
the restart kept `working` instead of reporting `blocked`. At `384c4af344cc` the changed
selector forced a full read and the report changed correctly. In a second check, removing
a role from the accepted vocabulary did not invalidate the earlier assignment at that
revision. Including the vocabulary in the same identity makes that reading fail safely.
With unchanged rules the next reader still asks only for events after the boundary.

The installed reader and selection rules determine whether facts can be reused. A changed
grant or changed holds require fresh access checks and a new publication epoch but leave
the immutable journal facts alone. A checkpoint cannot authorize disclosure.
