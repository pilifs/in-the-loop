# The list of upcoming work shows the time that is left

`sync.py writer upcoming` reads a snapshot that can be up to two minutes old. On 25 December 2026, at revision
`dd4ba15f6ea0`, it counted a deadline from the moment the snapshot was made, not from the moment somebody read it.

## Before and after

A lease that runs out 30 seconds after the snapshot, read at different times.

| Age of the snapshot | Before | After |
| --- | --- | --- |
| 0 s | `lease active · in 30s` | `lease active · in 30s` |
| 20 s | `lease active · in 30s` | `lease active · in 10s` |
| 20 s, and the list is stale for another reason | `STALE`, with `in 30s` | `STALE`, without a time |
| 30 s and 31 s | `STALE`, with `in 30s` | `STALE`, without a time |
| Any, with a reason of 50 characters | The number is cut off: `· in` | The reason is shortened, the number stays |

## How it works

- `human` in `factory/briefs/writer_upcoming.py` takes one moment for all rows: the time of the snapshot plus the age that
  `read` has measured already. Both the age and the time shown are rounded down to whole seconds, so the time can be off by
  up to a second either way. In the last second it says `in 1s`.
- What makes a list stale is unchanged. A source that can't change the listed rows doesn't, so a list of deliveries keeps
  its times when only the queue moves. A stale list shows no time in any row and keeps its line `STALE · verify before acting`. A deadline that has passed always
  makes the list stale. The list doesn't say that the work ran.
- An incomplete list still shows the time, beside its line `INCOMPLETE · verify before acting`.
- What a row says first is unchanged: the counts of a batch, then a dependency, then the next step, then the time.
- The snapshot, `--json`, `--item`, the exit status, the refresh and the checks for a stale list are unchanged.

## Checks

`test_a_deadline_counts_from_the_moment_of_reading_while_the_list_holds` covers all states of a list, a retry, long reasons,
missing and past deadlines and the order above. `test_reading_a_lease_later_shows_less_time_and_changes_nothing` reads one real
snapshot of a throwaway writer at 0, 20, 30 and 31 seconds: the rows and the file stay the same, and nothing asks for a refresh.
Both fail against the earlier code. The second takes 0.6 seconds, which is over the limit of a quick test. A quick run takes
new tests along all the same, so both passed in the quick run of the whole series, on the final code.
The other quick tests and the replays passed too. The other slower tests have not run on this change.

A snapshot belongs to the exact code that wrote it. After this change lands, the list says `Unknown` until the integration service
runs the new code and writes the next snapshot, as after every change to this file.

## Stopping point

Reached. The list shows a realistic time while it holds, and otherwise says to verify. Nothing about the schedule changed.
