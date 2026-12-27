# Private session cuts in a disposable archive

## Permission before the transfer request

On 27 December 2026, after AGE handed off `71f2ea78ab5bc3e4c229ec85bb73de3c9747ed41`,
ad-r reported an earlier request blocked by a later permission. The writer raised
`Gap: predecessor has no request` while considering the newest cut on the same stream.
The second cut had permission but no transfer request. The first cut already had both.

At detection the writer line was `e805b2365bc8f9d7a4c8b74198b99063810b012d`.
`factory change show` reported the submitted revision unlanded. The ancestry check
also returned 1. This concerns the disposable archive only. No production switch was made.

The [event contract](../../factory/session-events.md) records a permission and a request
as separate events. The first transfer should proceed. Only an outstanding request for
another local cut can justify delaying a pointer update.

The [regression](../../factory/test_session_archive.py) replayed the two permissions
with only the first request in the journal. It reproduced the exception against the
submitted source. At `929e2c3338d322b3bae5ac9ed58b5e8fc3f06097`, the writer checks
whether the successor has a request before asking for its location. The first cut
became current. After appending the second request the second cut took its place.
Both restored correctly. The three-request control still rejects a premature final
transfer and advances only once when processed in order.

The exact guard for [the review finding](../regressions/esc-c9281f0b1b944a648740134169f3321d.json)
matched on its first attempt in `c919167ec7c34f2a96f8575f7ac53077` against that fix.
All 23 archive checks ran. No live store or activation was involved.
