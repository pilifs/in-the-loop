# Summarizing outstanding jobs

On 25 December 2026, `5371bed262c7` still built a list of finished jobs and searched it for
every outstanding ID. Prepared revision `1b13d571bcfdaf53d52c44381ac6dee75cf67156`
introduced [one traversal](../../build/orchestration/queue/machine_budget.py). The formatter counts finished
jobs, subtracts that count from the total and keeps the first names for each group in input order.
The review follow-up computes the preview size before the loop. The measured final module has
SHA-256 `590219cee31190d71e7f6338feecfc5652fca78b3dbcc92767b6483d667bf107`.

[The setup check](../../build/orchestration/queue/early_dispatch.py) asks about the jobs of one run and
uses the default limit of three per group. The large backlogs below are synthetic stress cases.
These measurements make no prediction about the duration of an ordinary watcher pass.

## Work and storage

The input alternated finished and queued jobs, starting with finished. Each ID was the same
string object as its key in the state map. A string subclass kept the normal hash and counted
equality comparisons. A list subclass counted each ID yielded.

| Jobs | Source visits before | After | ID comparisons before | After |
| ---: | ---: | ---: | ---: | ---: |
| 1,000 | 2,000 | 1,000 | 374,750 | 0 |
| 2,000 | 4,000 | 2,000 | 1,499,500 | 0 |
| 100,000 | Unmeasured | 100,000 | Unmeasured | 0 |

With 100,000 jobs the preview showed IDs 0, 2 and 4 first, then 1, 3 and 5.
Each group counted 50,000 jobs with 49,997 more. The [regression tests](../tools/test_machine_budget.py)
also count live ID copies at the end of a traversal. At most seven remain for the default preview,
including the current ID. Keeping a full list in either group fails the check.

In separate runs with ordinary strings, `tracemalloc` measured peak allocations during formatting
on CPython 3.14.4, after building the inputs. At 1,000 jobs the peak fell from 9,865 to 1,745 bytes.
At 2,000 it fell from 19,147 to 1,747 bytes. At 100,000 the new peak was 1,757 bytes.
No test depends on elapsed time or a particular allocation size.

## Exact text

Before editing, I saved summaries for ten fixed examples and 512 generated examples
using seed `20261225`. Each used limits 0, 1, 3, one above its length, −1, −4 and −100.
All 3,654 summaries matched byte for byte and the inputs were unchanged. The cases cover
empty, single, finished, queued and mixed lists, repeated IDs, missing states and reasons,
whitespace across lines and clipping at 120 characters.

The empty summary still says `0 outstanding job`. A zero limit keeps the leading semicolon
before the remaining count. A negative limit keeps the original slice from the end and
the original remaining count, even when that exceeds the group size. A further 39 comparisons
covered unusual slice arguments. The first implementation changed some exception messages for
invalid limits. The follow-up leaves those arguments to the original slice and count operations.
Both outputs and exception messages now match in those cases.

## Stopping point

The goal is met. Each nonnegative integer limit bounds the number of retained IDs per group.
Negative limits can still need the full group. The collection hint, ordering, counts and reasons
are unchanged. The change leaves `jobs_of`, admission, transitions, reservations and collection alone.

The implementation passed the eight focused tests and inventory lint. Quick run
`4fb35bec076b47acab4af49a5faf6bfb` passed 1,937 tests and 192 replays. It left 1,282 slower tests
for the integrated line. The landing preview reported zero errors. The extended nine-test file
passed with the retention check, and the summary tests detected all 22 deliberately incorrect
variants supplied during review. No slow or promotion-wide suite ran.
