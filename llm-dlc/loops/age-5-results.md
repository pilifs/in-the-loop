# Landing checks and cleanup

The starting line was `9230966fcab89e3f5214fcf1d4cd37cb9536cb87`. Before the first commit, the draft moved to `60532d27d2395e2e6c9b11d84cfdf24a6c26b00b` to pick up the existing fix for the action inventory check. All six changes started with reproductions using invented observations and temporary files.

## Terminal work updates

The new web display rules tighten what the [terminal board](../../factory/pairs.md#check-the-current-work-update) may say. With one invented accepted revision, the old short answer was identical with and without a matching review. It also ignored a blocker reported by a logger in the same round. At the boundary between the desk and terminal, an unchecked active base without a gap, inconsistent reports and explicit requests to recheck ownership or inclusion still showed success.

A second active worker, a missing worker and a different incoming revision already required a check. A worker who closed after handing off is a separate case. The desk has no active base for that seat. The terminal independently verifies the retained base and range while the reviewer remains.

The [synthetic cases](../../factory/test_pair_updates.py) now distinguish an open or partial review alongside inclusion, count active support blockers without adding editor seats, and refuse a success on an unchecked active base, inconsistent scope or an explicit recheck. The web contract and journal are unchanged.

## Stopping the simulator

At `60532d27d239`, an invented command received a stop just after it started a child. The simulator returned 143 and removed its temporary tree with the child still running. The fixture then stopped and collected the child. This leaves a window for a write during deletion. The original intermittent directory error is not needed to demonstrate the race.

The [simulator](../../engine/tools/power_cut.py) ignores repeated stops, terminates and collects its remaining direct children, then removes the temporary folder. The [quick check](../../engine/tools/test_power_cut.py) inspects the child at the start of removal. It uses a stand-in and no compiler. The Rust check `a_simulator_that_is_stopped_takes_its_disks_with_it` waits for the integrated run.

Review found a second stop condition. When the operating system automatically reaped the child, waiting for it again raised an exception. Cleanup now checks the simulator’s own threads, signals all remaining children before waiting, and accepts a child already collected. The exit code stays 143 in both cases.

## Explaining a late backup

With a made-up local copy dated 27 December and an archive copy dated 25 December, the old warning always referred the reader to service diagnostics. Even when the privacy rule was in force it gave no explanation. [The warning](../../factory/services/backup.py) now keeps the age of the last verified copy visible and explains an intentional local restriction. Other reasons and local disk problems keep the original advice. [The test](../../factory/test_backup.py) covers a missing date and an unreadable policy too. No backup, transfer or disclosure policy changed.

## A write during a ledger read

With two invented events in a temporary SQLite ledger, appending the second during the first copy caused an immediate refusal. The source was stable by the time the caller received the error. [The reader](../../factory/landing/writer_ledger.py) now retries a changed copy twice, with 20 ms between attempts. Each attempt starts in an empty folder so an older write-ahead log cannot be reused. A stable copy error still fails immediately and three changing copies still give the original refusal.

## Withdrawal during rendering

At `60532d27d239`, a synthetic reader that returned an invented log and simultaneously withdrew it led both full render paths to write a page and record a cache entry. The check used temporary output paths only. No real log or withdrawal was involved.

[Page preparation](../tools/trace_publisher.py) now rechecks the inputs before writing. A withdrawn parent leaves existing files and cache entries alone. A newly withheld child or historical log gets one recomputation, with the updated manifest used for the cache. The [synthetic check](../tools/test_capture_store.py) withdraws inputs during metrics calculation and summary formatting. Unchanged inputs still produce both pages.

## Maintenance handover

With a simulated preflight and process replacement, the sequence B, C, B attempted only B. The original process-wide limit rejected C before its checks ran. The opt-in mode now remembers attempts by admitted implementation digest across replacements. During review, a paused writer consumed an attempt before preflight. That check now waits for the writer to resume. A failed preflight still pauses that version. A new version still has to pass all checks. A repeated version cannot trigger a restart loop. A new manual service start begins a new history.

The [maintenance checks](../tools/test_writer_maintenance.py) use invented versions, a fake authority and a replacement function that starts nothing. The running service and its startup script are unchanged. To opt in at an authorized start, the operator adds `--handover` to `sync.py writer serve maintenance`.

## Verification scope

The quick Python selector, saved replays and [escape records](../regressions/README.md) cover the changes. The Python selection for the simulator excludes the Rust engine workspace because it contains the slower stop test. A separate integrated run remains with the operator. No run-loop pause is needed. The maintenance process still needs an operator to opt in.
