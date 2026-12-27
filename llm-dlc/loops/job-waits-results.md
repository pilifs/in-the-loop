# Explain a job wait once

The [human formatter](../../jobs/job_times.py) keeps the measured write-to-start time. It shows
an interval only if its recorded endpoints support its duration, it fits in that wait and it does
not overlap another interval. A runner can see work on a poll before the first nudge that identifies
the job. The nudge can even come after the start. A runner's presence at the nudge establishes
neither receipt nor causation.

## Before and after

These examples use invented clocks, in seconds from an arbitrary origin. The text is the wait
portion of the answer.

| Output and clocks | Before | After |
| --- | --- | --- |
| Clean report. Written 0, seen, admitted and started 75, nudge 79 | started 1m15s after it was written (1m19s until its commit was announced) | started 1m15s after it was written, first nudge recorded after start, a runner was active then |
| Attention report. Written 0, seen 10, nudge 20, admitted and started 30 | Two 20s parts for a 30s total | started 30s after it was written (20s from first sighting to admission), first nudge recorded after first sighting, a runner was active then |
| Pending status. Write absent, nudge 10, no runner active, now 85 | written 1m15s ago, announced with no runner at work, not seen by a runner yet | first nudge for this job 1m15s ago, no runner was active then, write time unknown, no runner sighting recorded |
| Pending status. Written 0, seen 10, nudge 15, now 85 | written 1m25s ago, announced to a runner at work | written 1m25s ago, first nudge recorded after first sighting, a runner was active then |

In the ordered control the total remains 39m54s. The first nudge accounts for the boundary at 14m45s,
the first sighting follows 25m05s later and admission follows that by 4s. Missing clocks leave gaps.
The formatter never allocates the remaining seconds to an inferred cause. It also checks the displayed
sum after rounding. For example, two 1.6s intervals would each display as 2s, while the total displays
as 3s. The formatter omits the later part and keeps both measurements intact.

## Checks and compatibility

The [tests](../../jobs/test_job_times.py) exercise `status` and `report` in process, with queue,
transfer, receipt and machine inputs supplied by the fixture. Clean reports and pending status keep
the one-minute threshold. Attention reports can show shorter waits. The [announcement controls](job-announcement-results.md)
and [queue guide](../../jobs/README.md#what-its-result-says) remain in force.

The original unscoped `status --json` response embeds formatted strings. It retains its old wording,
including the label for a nudge-only clock, for byte compatibility. Use a named status or the structured
view for the observed timestamps. The [pipeline](../../jobs/pipeline.py) separates this compatibility
case from the human answer. No event, span, result schema or historical receipt changed.

The 16 paired fixtures covered eleven completed or incomplete timelines and five pending timelines.
Queue blocks, pending values, JSON reports and both JSON status forms matched the earlier version
byte for byte. A separate ordering check fixed the write at 0, varied the nudge, sight and admission
independently over absent, −1, 0, 1, 10, 20, 30, 60, 75, 79 and 90, and used starts at 0, 30, 75, 90
and 3,601. Of 6,655 generated cases, 2,652 previously displayed parts exceeding the displayed total.
None did after the change. This synthetic count says nothing about the frequency of real waits.

The follower watches the timing helper. This change needs the ordinary integration path. No follower
policy, running service or queue state was changed in the trial.
