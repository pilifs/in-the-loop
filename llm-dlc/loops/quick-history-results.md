# Quick selection with incomplete local timings

Review of `8a2c07b0f7e85faa7387f019fcb72fa062c83a1f` on 27 December 2026 found two false refusals before any launch.

## Skipped suites

A named preview of `engine/tools/inbox_lab/test_cli.py` stopped for 26 methods.
The three optional suites reached by a change to `projection.py` accounted for 36.
All three skip without the optional CLI. Only passed methods contribute times,
so a complete file can have an empty object in a healthy timing file.

The isolated guard `TimingHistory.test_the_saved_entry_of_an_opt_in_suite_survives_a_skipped_run`
in [test_quick_history.py](../../lib/tools/test_quick_history.py) saved two skipped methods.
The preview returned 1 against the submitted selector. With the correction it returned 0 while
the opt-in was off and 1 with it on. A missing file or damaged sample also stopped.
The three real suites were checked by preview only. The named and changed previews both returned 0.

## First run after a commit

With the new test file already committed, a change to `factory/commands/tests.py`
reached 280 suites. The preview stopped for eight methods in `lib/tools/test_quick_history.py`.
That file had only been checked in isolation. Its first run elsewhere would never
get to record any timings, even alongside established suites with usable samples.

In `TimingHistory.test_the_first_run_after_a_commit_needs_coverage_from_an_established_suite`
the same refusal occurred with only two suites. The corrected preview included both and omitted the
five-second method. With the only sample in a file added by the current change, it stopped.
The 280-suite preview then included the unseen file and retained 2,110 omissions.
An individually named committed file with no timings of its own still needs a baseline.
