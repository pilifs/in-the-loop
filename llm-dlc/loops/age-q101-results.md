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
