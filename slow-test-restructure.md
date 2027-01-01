# Restructure slow tests

Keep a slow test when it catches a meaningful failure that a faster check misses.
Before changing a group, describe that failure and the observable result that would reveal it.
Work by component so a single fix can remove repeated setup from several cases.

**C.1 · 1 January 2027.** All ten [Phase C](#c-results--1-january-2027) pairs now use
[one declaration](#declare-the-boundary-once) and the [root commands](#select-mock-or-real).
Keep the full real checks available. Review the evidence before extending this to D and E.

## Decisions

| What we find | What to do |
| --- | --- |
| A duplicate or retired expectation | Identify the faster check or the decision that retired the requirement. Remove only the redundant part. |
| A decision hidden behind processes or storage | Read facts once. Give the production rule plain inputs and check its decision and intended effects in process. |
| Useful but expensive preparation | Use a small, deterministic input or a narrow substitute. Reuse immutable bytes and isolate mutable state. |
| An effect only the real dependency can demonstrate | Keep an independently selectable check for the actual effect. Examples include Git ancestry, concurrent writers, subprocess termination and JVM execution. |
| A failure, unstable result or uncertain overlap | Preserve the first failure and head. Resolve the contract before removing coverage. |

Prefer a concrete fixture or a small interface over an unrestricted mock. Keep the decision under
test real. Share the expectations between the mock and real paths, give each a distinct test
identity and make it clear which ran. Preserve existing guard identities on the real checks.
A mock result cannot certify a real effect. Keep the real path available on demand while we
learn how often it adds information. No recurring schedule or change to the quick threshold.

## A and B · Repair the baseline

The [audit repairs](llm-dlc/loops/slow-audit-results.md) cover timing history, JVM startup,
outdated fixtures and action references, concurrent delivery and historical readers.
A fresh job-start history comparison remains open. The recorded ITL decisions agreed.

## C · Reduce repeated setup

| Stream | Fast path | Real path to preserve |
| --- | --- | --- |
| Job reporting and scheduling | Feed submitted dates and job states to production renderers. Use a small history for missing, failed and completed dependencies. | Check the fields through the commands and freeze the source at the first qualifying Git tree, including a merge. |
| Writer staging and recovery | Supply pinned receipts, retained bytes and patches locally. Exercise conflicts, missing inputs, wrong bytes and recovery. | Check the admitted revision, real export and staged model reuse through the writer. |
| Migration rehearsals | Move a tiny package. Check import identity, references that need edits and refusal of unsafe destinations. | Keep the rehearsal on the actual source tree available before a folder move. |
| Pelican review | Give Pact checks small deterministic inputs where they can avoid rebuilding the prior rounds. | Preserve fresh generation, decoding and reopening with the existing offline responder. |

Keep Java class origins, Pairs journal contention and launcher kill checks on their real
boundaries. Treat the two fixture modes as one delivery per stream. Compare outcomes, count
external calls or setup work avoided and record first-attempt timings with fixture costs.
Compare like scopes and report host or workload differences. Parallel test durations overlap.

### Select mock or real

Use the [strategy](llm-dlc/regressions/strategies/slow-test-restructure.json) to find the
case, what its fixture replaces and what the real check adds. From the repository root,
preview one case or the ten fixtures together.

```sh
python3 factory test strategy slow-test-restructure --full
python3 factory test run --case slow-test-restructure/submission-dates --mode both --dry-run
python3 factory test run --strategy slow-test-restructure --mode fixture --dry-run --full
```

Choose `fixture`, `real` or `both` and omit `--dry-run` to execute within the
[test procedure](llm-dlc/operating-notes.md#a-commit-runs-the-quick-tests-and-the-replays).
Use the same flags with `python3 lib/tools/test_costs.py run`. Each side has its own identity
and timing. A fixture pass cannot close a real guard. A focused result covers only the
requested members. Normal quick selection, replays and the integrated slower suite keep
their existing roles. There is no schedule for additional real runs.

### C results · 1 January 2027

At `ecd94d0b6513`, all ten fast checks passed. For two checks the same run also exercised
the real dependency. The job paths share the date assertions. The writer paths compare the
exact set of output files, their bytes and their origins.

| Check | Fast test bodies | Real test body in this run | Work avoided on the fast path |
| --- | ---: | ---: | --- |
| Submission dates | 2.4 ms | 7.15 s | Submitting, committing, running and collecting two jobs and starting each reporting command |
| First qualifying source | 0.9 ms | Deferred | Creating a Git history for two job formats and querying the runner |
| Output recovery | 25 ms | 6.94 s | Preparing writer commits and a downstream export. Local patching and digest checks still run. |
| Review identity | 2 ms | Deferred | Rebuilding a model to reject a mismatched job, receipt or commit |
| Folder move | 111 ms | Deferred | Copying the whole checkout. A four-file repository still runs Git and both import orders. |
| Pact, five checks | 30 ms | Deferred | Rebuilding the earlier studies and generating ten seats of replies |

The Pact file took 0.44 s including startup. A different workload in the original audit took
72.85 s for the real file, with only 1.48 s in the test bodies. That audit used 14 Python
workers. The [A and B run](llm-dlc/loops/slow-audit-results.md) used seven and recorded
2.91 s for the real source selection, 14.55 s for the checkout move and 13.17 s for model reuse.
These older measurements describe the cost of distinct checks. The savings for the full
slower suite remain unknown.

The seven-worker quick run `b88dc3a33a8d443a9f41b388f602e790` from `88f3584fa0e7`
passed 355 targets on the first attempt. It executed 4,082 tests, skipped 13 and matched
288 saved replays. Of 50 distinct linked guard tests, 33 ran, 16 were filtered by time and
one file was outside the selection. No full slower run or recorded history comparison was
requested. No real case was removed in C. Checks deferred in this run include actual Git history
selection, the five-conflict export, staged model reuse, the full move and fresh generation
of the offline Pact study. Revisit their frequency after a comparable integrated run.

## C.1 · Integrate fixture selection into the build

**Foundation · 1 January 2027.** Keep two independently runnable tests when both earn their
place. Declare the relationship once, choose the dependency at the repository root and let
the existing runner decide which tests are quick. Start with the ten Python cases in C.
Use one runner and keep the current build dependencies and schedule.

### What the first implementation tells us

At `b53b2ca77d38` all twenty selectors in the [C strategy](llm-dlc/regressions/strategies/slow-test-restructure.json)
resolve to distinct methods in the [register](lib/tests/costs.json). The strategy already
explains the trade-off. At that revision, selecting a pair required knowing the import path,
test class and method. [Factory](build/commands/tests.py) now accepts the case ID.

- The [date tests](jobs/test_view.py) share `check_dates`. The [output recovery tests](llm-dlc/tools/test_writer_staging.py)
  share `check_outputs`. The [dates helper](jobs/fixtures/submission_dates.py) owns the disposable
  repository, receipt construction and scoped patch of `pipeline.load_results`. The assertion
  about dates stays in the test. Writer review identity spans `PrivateResults` and
  `PrivateReviews`. A naming convention cannot reliably select the corresponding real method.
- The [writer regression](llm-dlc/regressions/esc-7a35058f5bf549b6ab31486dc1fd96bc.json)
  has **three** real guards. C names two as alternatives. Keep the five-conflict export and
  setup reader visible as a separate real check. Running the output pair cannot close it.
- The [small checkout](factory/test_layout.py) still runs Git and imports Python modules.
  It is a tool test. Both sides of [Pact](loops/pelican-swarm-benchmark/test_pact.py) are
  registered as unit tests, yet `Pact.setUpClass` builds earlier studies. A fixture replaces
  a named dependency. “Real” for Pact means fresh generation with the offline responder.

### Declare the boundary once

The [claim format](llm-dlc/regressions/README.md#choose-a-strategy) adds one `fixture` field.
This excerpt shows the submission dates declaration alongside its existing selectors.

```json
{
  "fixture": {"id": "submission-dates", "boundary": "job submission and collection"},
  "tests": ["jobs/test_view.py::AJobsSubmissionTime.test_mock_submission_dates"],
  "alternative": "jobs/test_view.py::AJobsSubmissionTime.test_is_beside_its_id_in_the_view_the_status_and_the_report"
}
```

Only an explicit `fixture` marks a pair. Require one fixture selector and one real selector
for the pilot. The existing `claim` says what they share and `reason` says what only the real
one adds. Other alternatives include proof proxies and replays. Never infer a pair from
`alternative` alone or a `test_mock_` prefix. A real test can still stand alone.

| Owner | Responsibility |
| --- | --- |
| [Strategy reader](build/checks/claim_strategy.py) | Resolve both selectors against the current register without importing tests. Index by strategy and case ID and by either selector. Reject duplicate IDs, stale or ambiguous selectors, role conflicts and self-pairs. |
| Test support | Put reusable setup, scoped patches, temporary roots and cleanup in named test-only helpers. Keep a domain fake with the owner of its interface. Share cross-component helpers under `build/checks/fixtures/` when reused. Use normal imports so changes reach consumers. |
| Test method | Supply a small scenario, call the production rule and check the observable result. Share assertions only for genuinely common behavior. Keep distinct real checks for wiring, persistence and failure recovery. |
| [Build runner](build/checks/test_costs.py) | Own selection, timing, isolation, retries and evidence. Keep [Factory](build/commands/tests.py) and the [script launcher](lib/tools/test_costs.py) thin through the [build move](restructure.md#one-name-for-each-build-module). |

For example, `SubmissionDates.from_receipts()` and `SubmissionDates.from_jobs()` each return
the inputs to `check_dates`. The first owns the
scoped patch. The second owns the disposable job repository. Each existing test calls one
helper and the common assertion. The test file needs no mode logic.

Prefer a cheap real dependency, then fixed inputs, then a reusable fake. Where a call itself
matters, use a narrow, checked stub or spy. No nested mode branches, environment switches,
import-time setup or executable patch recipes in JSON. Share immutable inputs only. Give
each run fresh mutable state and restore patches on failure. A missing fixture fails locally.
Neither mode may silently contact a provider, refresh a recording or use a live workspace.

### Select at the root

Keep the existing `python3 factory test strategy slow-test-restructure --full` listing.
Show both exact selectors, the boundary, cost tiers, timing eligibility and unpaired guards.

Preview any of the three modes for a single case from the repository root.

```text
python3 factory test run --case slow-test-restructure/submission-dates --mode fixture --dry-run
python3 factory test run --case slow-test-restructure/submission-dates --mode real --dry-run
python3 factory test run --case slow-test-restructure/submission-dates --mode both --dry-run
```

Preview first. Omit `--dry-run` to execute the same request within its grant. Use the same
options on the script launcher. To select all declared pairs in a strategy, use
`--strategy slow-test-restructure` in place of `--case …`. A focused request selects exactly
the declared members of the requested mode. List unpaired guards separately.
A focused run cannot certify a changed series or replace its replays. Reject conflicting scopes and
out-of-scope members before launch. Return a nonzero result for a missing or skipped required
member. In `both` mode, report each outcome and the common assertion checked. Two passes
alone cannot establish equivalent coverage. A focused real check does not imply `--slow`.
Keep the existing limit of one named slower method when that is all the assignment permits.

| Ordinary scope | Scheduling rule |
| --- | --- |
| Changed or named quick tests | Include reached fixtures through normal discovery. A cheap real test can run too. Preserve tiers, new and edited methods, automatic suites and the ordinary remeasurement draw where applicable. |
| Expensive cases | Keep the [timing rule](build/checks/quick_tests.py). Three retained passing samples all above 0.2 s move a method out of the ordinary quick set, subject to existing exceptions. This applies to either mode. Flag costly fixtures for repair. |
| Quick-only | Preserve the [assignment limits](llm-dlc/operating-notes.md#a-commit-runs-the-quick-tests-and-the-replays), including stricter exclusions. A mode flag cannot bypass a refusal. |
| Authorized slower series | Keep both variants in scope when reached, plus unpaired real checks and recorded history. Only Filip selects the integrated slower run. |

Measure setup as well as bodies. The selector already apportions class setup and excludes
imports. Compare cold file wall time, shared setup, attempts and avoided external calls
on the same revision and worker count. A single selected method can still pay the entire
class setup. Preserve that cost in the focused receipt. Only a full class in a focused
attempt can contribute ordinary timing samples. Watch actual quick-run cost before
changing the threshold.

### Fit the existing test process

1. **Register.** Use `test add` for new methods and add the fixture member with the change.
   Extend [existing validation](build/checks/guard_links.py) and changed-file selection so a
   declaration, helper or data-only change reaches the affected checks. Use normal imports
   for helpers and the strategy's `paths` for otherwise invisible fixture files. Show why in
   preview. No second test list or new step for unrelated tests.
2. **Select safely.** Resolve the exact set before [splitting files](build/checks/quick_tests.py).
   Intersect every part and retry with that set. In the [worker](build/checks/unittest_evidence.py)
   an empty `ITL_TESTS_ONLY` means unrestricted. Never launch an empty part. Check discovery
   against the plan before class setup. A stale name, extra method or zero matches must fail
   a focused request. A fixture-only Pact run must never enter `Pact.setUpClass`.
3. **Show what ran.** Extend [run evidence](build/checks/run_evidence.py) with the case,
   requested mode, exact selectors and outcome per attempt. Keep older [receipts](build/checks/named_tests.py)
   readable. Preserve the first failure, separate timing histories and real guard IDs.
   Report filtered, skipped, failed and deferred members separately. Require the exact guard to pass
   against the verified revision. Confirm the intended boundary was exercised, for example
   by reopening the actual exported receipt instead of trusting the mode label.
4. **Prove the pilot.** Start with dates, then Pact for setup isolation and the writer for
   cross-class selection. Exercise fixture, real and both with a renamed method, a split
   file, a failed retry and a missing prerequisite. Break real collection while leaving
   fixture inputs intact. The real check must catch it. Verify an ordinary quick selection
   with no new options still works. All ten C cases now use the root commands.

### Pilot evidence

- Fixture run `8417e630c638413a88ea2b1f1dc8824e` ran exactly ten methods in four files.
  It ran all five small Pact checks without entering the class that generates earlier studies.
- Run `0a57b316690e4fff9e971d42e0fe602b` selected both submission date methods. The fixture
  body took 1 ms, the real body 2.76 s and the file 2.97 s including launch. Both were first
  attempts with a four-worker limit. No other real method was selected by name.
- The [runner checks](build/checks/test_fixture_selection.py) use disposable modules to
  break collection, skip a prerequisite, change a name, duplicate a discovered test and retry
  a failed member of a split file. Exact names and a verified revision determine guard credit.
  These checks do not estimate a speedup for the integrated slower suite.

### C.1 review decisions

Keep the ten case IDs in a single strategy. The [build checks](build/checks/README.md)
apply the following rules before expanding the pilot.

- Python changes follow imports and script references. A changed declaration or a
  non-Python data file at or below a listed path reaches the group. The selection check
  for `pact_review.py` now reaches only the Pact file among the four pilot files. The
  pipeline check reaches its actual consumers, including the layout and writer tests.
- `jobs/fixtures/` and `build/checks/fixtures/` hold test support. Code there still reaches
  tests through imports. Other folders named `fixtures` keep their existing owners.
- A single writer case lists the other paired guard and the independent five-conflict
  guard separately. Neither runs implicitly. A strategy request lists the independent
  guard once.
- A damaged timing on an unselected sibling cannot disqualify a valid selection. A
  missing or corrupt baseline cannot authorize multiple slow checks. Agent previews
  warn about the limit. A permitted one-off check cannot rebuild that baseline.
- Preserve the first failure and any retry. A failing class cleanup leaves a passing
  body visible as part of an incomplete attempt. The short answer leads with the run ID
  and affected cases. The log and `--full` retain the diagnostics.

Quick-only run `5e3255679b4943488b9d5f556a54e919` selected exactly the ten fixtures.
All ten passed without skips. The real checks stayed deferred.

### Practices worth adopting

- Bazel [groups named targets](https://bazel.build/reference/be/general#test_suite) and
  [declares runtime data and test size](https://bazel.build/reference/be/common-definitions).
  Use its separation of target identity, declared inputs and cost. ITL already has the
  register and measured selector. Keep both.
- Google's [test doubles guidance](https://abseil.io/resources/swe-book/html/ch13.html)
  recommends checking a fake against the real interface. Exercise a shared success and
  failure on both whenever the fake implements behavior. The [audit](llm-dlc/loops/slow-audit-results.md#test-fixtures)
  already found a stand-in missing a service binding.
- [pytest fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html) illustrate reusable,
  explicitly requested setup. Use that shape with the current unittest helpers.
- The OpenAI Agents SDK
  (`openai-agents-python@cbd64444f9a9`, `tests/conftest.py`) blocks accidental model calls.
  Pydantic AI (`pydantic-ai@a2e21a838d38`, `Makefile`) separates fixture refresh and integration targets.
  Keep offline defaults and make coverage gaps visible.

## D and E · Follow the evidence

Next, examine review and queue transitions, writer publication, runtime controls and campaign
integration. Start with costly groups that repeatedly prepare the same state. Then review the
remaining older tests in descending order of recurring cost. Prioritize checks linked to previous
defects. Keep uncertain cases until a controlled comparison settles them.

Use an existing real check alone when it is already cheap. Revisit a slow check’s frequency
when comparable runs show how often it catches a failure that its fixture misses. Record
fixture drift, failures seen only on the real path, and total time including setup. Keep
rare but consequential real effects covered even if recent runs agree.

## Stopping point

For each stream, record what the fast path covers, what still needs a real dependency and how
to select each. Verify a real counterexample or an independent negative control. Follow the
[replacement procedure](lib/README.md#replace-a-test-by-a-replay) when retiring tests. Keep the
[test register](lib/README.md#writing-a-test), guard links and replay explanations current.
Run focused checks and one final quick series per delivery. The user decides when to compare
the full slower suite on the integrated line.
