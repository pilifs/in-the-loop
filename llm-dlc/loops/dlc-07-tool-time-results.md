# Tests and job waits in the tool-time report

[`tool_time.py`](../../factory/briefs/tool_time.py) reports how long agents were blocked, by what they ran. At
`cd9a38671aebff1b336a4aef4858d760232bef77` it didn't know the commands of `python3 factory`, and it took any mention of a test file for a test run.
A turn's split ([`session_costs.call_kind`](../../factory/briefs/session_costs.py)) already told these apart. The report now asks it.

## Before and after

| Command | Before | After | A turn's split |
| --- | --- | --- | --- |
| `python3 factory test run`, `python3 factory change check` | other | factory or project tests | tests |
| `python3 factory job wait --batch sample`, `job show`, `job list` | other | job waits | jobs |
| `python3 jobs/pipeline.py wait --batch b` | other | job waits | jobs |
| `./mvnw test`, `validate_example.py 290` | other | factory or project tests | tests |
| `sed -n 1,40p lib/tools/test_costs.py` | python tests | other | other |
| `python3 lib/tools/test_costs.py run --changed` | python tests | python tests | tests |
| `python3 factory test run --help`, `job submit`, `echo python3 factory test run` | other | other | other |

The specific labels stay (integration check, cargo test, inline proofs and benchmarks, cargo build, python tests, `build.py`, `sync.py`),
and so does their order. A job wait has the lowest rank, so a command that also runs `sync.py` is still counted there.

A call that reads the output of a background factory test or job wait counts as waiting on it. The split of a turn that is read from its
log follows: such a wait was "other" there, and is now tests or jobs. A loop on the `result.json` that a background test writes was
taken for a job wait there, and is now tests. The split measured while a turn runs is unchanged.

One label is lost. A test file started by its path alone, as in `./test_x.py`, was python tests and is now other, as in the split.

## Checks and stopping point

The made-up log in [the tests](../tools/test_tool_time.py) has overlapping calls, a background test, a background job wait, an unrelated read and
a Codex wrapper. The sum of blocked time is 100 seconds with and without the labels, and the wrapper adds nothing. The 31 example commands
of [the split's tests](../tools/test_turn_split.py) are now data that both tests read. The existing tests on Cargo's timings and on logs without
factory commands pass unchanged. No real session log was read, and no earlier report was made again.

The implementation is the commit that brought this page. `python3 lib/tools/test_costs.py run --changed` passed 1,830 quick tests in 188
targets and 192 replays for it and the two commits before it, in run `1258873cf33b42a49884b7dd2f3f898d`. Lint and the guide links passed.
The 1,477 slower tests that the selection left out haven't been judged on this revision.

The three misclassifications of the brief are corrected, supported background waits agree, and the total time is the same. Integration is separate.
