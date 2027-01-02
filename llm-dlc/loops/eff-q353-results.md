# Q353 · Pairs rehearsal waits

## First observation

The full run reported `not ready after 4 s` in
[`test_launch_pair_publish_and_stop`](../../factory/test_pair_briefing_rehearsal.py).
Six files ran side by side at a reported load near 40. The original run ID and exact
revision are unknown. The same message could come from reading a line or waiting for
the refresh. The first handoff, `4e6d65823523`, gave the four startup lines one
eight-second deadline. After handoff the coordinator identified line 119 of the
earlier test, the wait for a completed refresh. It still had four seconds.

Five serial launches of the audited child from `290d0012bbe2` took 0.710–0.807 s
from spawn to all four settings lines. The control reply took 0.3 ms. A separate
traced start took 1.197 s, including 0.412 s to create the source and 0.229 s to
start the briefing. These measurements ended before the refresh.

## Waiting for the receipt

I measured the disposable rehearsal from a checked queued response to the first
terminal receipt, then checked that it followed the request and said `published`.
Five successive refreshes in separate processes took 0.794–0.928 s. A traced one
took 1.718 s. Claiming took 0.247 s, then the scripted reviewer waited 0.487 s
before submitting. Submission took 0.308 s. The next steps include preparation,
publication and finishing the journal entry. The test keeps the default pace.

I doubled the four-second limit that expired under load. Polling every 50 ms
for eight seconds could exceed the [120 reads per minute](../../build/orchestration/pairs/pair_briefing_auth.py)
allowed to the session. A disposable reviewer taken offline after queuing did
indeed return HTTP 429 with that polling interval. Polling every 100 ms leaves
room for the initial read and about 80 polls. The offline control stayed in
`reviewing` and failed with `not ready after 8 s` after 8.006 s. Three ordinary
refreshes using this interval reached `published` in 1.933–2.023 s.

Startup is a separate wait. One launch failed to emit the settings within eight
seconds under heavy load. Allow twelve seconds for all four lines together,
leaving a further half of that eight-second window for scheduling. Neither
deadline delays detection of an early process exit. The exact load of the
original failure has not been reproduced.
