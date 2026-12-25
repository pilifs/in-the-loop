# Timing A · archive waits and commit spans

25 December 2026 · MAT and ma-r · base `98e7268abd4bdec40f6a25a83d0c5cb4fbf7d51c`

The two timing probes stay in their tier. Saved cases now cover the decisions on every quick run.
The archive settlement test keeps its name and tier and checks what started and what finished.
The [original incident](in-the-loop-promotion-design-proposal-results.md#the-fourth-cycle) involved
a 300 s sleep with the slot held and a 2 s settlement that took 13 s and uploaded 120 unrelated occurrences.

## Coverage by test

| Original test | Strategy and new decision check | Effect retained and remaining exposure |
|---|---|---|
| [Uploads, staying uploader](../tools/test_artifacts.py) | **Extract for replay** → **Replay** [between passes](../../replays/drain/made-up-between-passes.json). The uploader leaves with nothing pending or at the stay limit, waits 1–60 s between looks and hands over to different readable code. | **Deterministic test** scripts the service clock, pending receipts and marks, a later busy slot and a failed handover. **Real boundary** uses a temporary SQLite journal, two connections and kernel locks. At a barrier the stayer lock must be held and the uploader lock free. The other drainer writes three objects and one receipt without sleeping. The first resumes and leaves. Actual wakeup latency, process failure and disk durability remain outside this guard. |
| [Incremental, live commit span](../tools/test_performance.py) | **Extract for replay** → **Replay** [ten explicit rows](../../replays/spans/made-up-margins.json). Include the exact ±120 s edges, exclude the next second outside, keep blank mutable rows, match overlapping trailer prefixes and retain only immutable object IDs. Missing bounds disable only date selection. This governs cache reuse, never attribution. | **Real boundary** uses one more index query in the small jj fixture. All 303 spans must include the changes selected by independent revsets. Six also go through `session_state` and individual queries. Extra cache inputs are allowed. **Live proof** would check actual historical spans, topology and trailer variations at a pinned operation. That timing audit remains available. |
| [Uploads, caller settlement](../tools/test_artifacts.py) | **Deterministic test** keeps six unrelated occurrences untouched while the caller gets its own receipt. On one local lane, the first intent finishes after the cutoff, then the first and last objects reach later deadlines exactly. Check the requests and all six pending states after each cut. | **Real boundary** includes SQLite, the transfer budget, a directory store and actual readbacks. An admitted object may finish verification. No further object or receipt starts at equality. A later call completes all six with 6 intent, 12 object and 6 receipt writes, each once. This cannot bound transport latency or simultaneous admissions on several lanes. |

## Evidence and controls

- `5965cea25454` separated the wait and handover rules in [artifacts.py](../tools/artifacts.py).
  The SQL test checks the earliest object eligible after **both** its retry and lease, including
  newly sealed work. A bounded variant holding the slot through the callback failed the independent
  lock attempt. Ignoring the lease produced 105 instead of 115. The saved case detected 15/15
  generated rule changes. Quick run `089914565fef401aaa1ea90b86e9e043` passed 191 targets.
- `3367e1d91b98` replaced the settlement sleep and elapsed upper bound with the checks above.
  In `7ee99865eadd4d9f9f18daf79b092a56` all four targets passed. Omitting the intent deadline,
  allowing object admission at equality or allowing receipt admission at equality failed separate
  assertions. File synchronization for power loss is disabled only in the relevant test fixtures.
- `a354c85eaf3c` moved selection into [trace_store.session_commits](../tools/trace_store.py),
  called by [sync](../../factory/older/sync.py). Quick run `7b24892adeac41f194df26804cb1b1fc`
  passed 188 targets including the small jj fixture. Exclusive lower and upper bounds lost the
  corresponding edge rows. Exact trailer equality lost the tagged row. The case detected 32/33
  generated changes. Python 3.14 also parses the original UTC `Z` suffix when the normalization
  no longer matches, so the changed literal left this input's answer intact.
- `991f8e66c736` covered the connection to the service after ma-r found faults that survived
  the rule checks. All eight controls failed as expected. They removed the receipt, mark or
  newly sealed case, forced a constant delay, renewed the deadline, left on later contention,
  kept waiting after handover or suppressed the default sleep. Quick run
  `d66a9860e4a449bdb178f630a11161a2` passed 192 targets.

Changed-code experiments ran under [experiment.py](../../lib/tools/experiment.py), one minute,
1 GiB, no swap. An initial harness copied module globals and lost the test clock. Discarded its
results, including one scope timeout. The repeated controls used the live module globals and
passed on unchanged code before each deliberate fault. No test was retired. The mutation runner
skips timing tests at tool tier, so it cannot establish parity with either timing probe.
The old elapsed assertion on settlement could notice arbitrary slowness. The new check
detects a forbidden single admission even on fast storage. No performance guarantee follows.

## Measurement

The base had 197 saved examples in 20 components. Both timing methods were outside the quick
selection. The local passing samples also put the unchanged settlement and small jj methods above
the quick limit. The register now has three additional unit tests. The selector includes rewritten
methods on the change and uses recent costs on future runs. The two new cases have explicit
expected answers and no private history source. Neither the journal nor the sync cache records
every input needed for a historical comparison.

| Check | Before, median of three prior passing samples | Observed on this work |
|---|---:|---|
| Stayer | 7.434 s | 27 ms for SQL, 49 ms for lock handoff and 41 ms for the scripted service in `d66a9860`. No polling or real sleeps. Barrier timeouts only guard against a hung test. |
| Settlement | 13.409 s | 139 ms in `7ee99865`, 250 ms in `d66a9860`. Removed the 300 ms sleep per write and the 3 s wall-clock assertion. |
| Live span | 23.108 s | Left out. The small jj fixture took 2.033 s including the extra query, compared with 2.848 s in earlier samples. The quick selector can omit that fixture on later unchanged runs. |

These are different runs and loads. For the **same** ten synthetic commit rows, seven batches of
2,000 selections gave median 14.49 µs before extraction and 14.64 µs after. Seven batches of 100
saved-case calls gave 41 µs for drain and 64 µs for spans, including input copying, excluding
startup. Neither saved answer needs a subprocess, disk write or wait.

Recheck with `python3 lib/tools/replay.py run drain spans` and
`python3 lib/tools/replay.py review --from 98e7268abd4b`. On the implementation head,
199/199 saved cases agreed across 22 components. Review identified the two made-up cases,
no changed historical answers and no removed tests. Inventory lint, links and retired names passed.
No slow selection, extended history, full default run, timing tier, live trial or promotion ran.

## Screen and follow-ups

At the base, 2,314 registered methods in 152 Python files under `llm-dlc` comprised 1,762 unit,
547 tool and five timing methods. The earlier review's four files now have 285 methods, 12 with
direct sleeps including nested code, eight outside timing. Across all files, an AST screen found
19 sleep users, 27 polling candidates, 52 wait candidates, 46 clock readers, 13 potential elapsed
assertions, six possible clock comparisons and 15 filesystem timestamp users. Of 295 methods with
Git or jj spellings, 54 also mention a checkout or history helper. Inventory calls flag 545 process
and five network candidates. Categories overlap. Mock commands and scripted clocks also match.
Indirect calls and scripts in strings can escape. Passing samples do not establish failure or retry rates.
The screen counted `time.sleep` calls and loops containing them or polling calls, waits and timed
joins, clock reads near assertions or comparisons, and mtime, ctime and utime references.
For example, `test_kept_from_tests.py:72` mocks the repository command. A clock and an assertion
about the word “deadline” in `test_writer_upcoming.py:384` do not measure latency.

Remaining questions are ranked by known failures first, then observed cost. Lines refer to the base.

1. Check archive lease admission (`test_artifacts.py:644`, 2.957 s median). A claim once led to
   duplicate transfers. Synchronize on admission before expiring the lease. In `test_queue_order.py:423`
   a recorded 7.5-minute stall still has a 10 s elapsed check. Preserve that lock boundary.
2. Coordinate the two admitted writes in `test_artifacts.py:720` (26.466 s) and acknowledge the
   script rewrite in `test_feature_loop.py:626` (7.813 s). A sleep cannot prove either overlap or ordering.
3. Signal the attempted writer lock at `test_performance.py:3332` (1.117 s). At lines 1338,
   391 and 3243 (54, 36 and 14 ms) separate real ctime behavior, an mtime no-op and thread-local
   nesting. Prefer an explicit initial mtime and a controlled interleaving. Keep a real ctime check.
4. Leave the remaining run-loop timing work for part B. No edits to the run loop or its single-run tests.
