# Reading one attempt for several guards

The [guard reader](../../lib/tools/guard_evidence.py) checks each target's
guards together, then returns results in the original order. It keeps
the decoded attempts only for the current target. Every reference still
has to agree on the run, path, target and attempt number. A duplicate
first attempt still means ambiguity. An attempt that changes during its
read is unavailable. Another request starts fresh.

## Structured reads

An isolated probe compared `d44bec3785d9` with the revised reader. It
counted reads of `attempt.json` in invented run folders. Ten guards in
one Python file and two in another used the shape of
[the first-launch record](../regressions/esc-ea78203e17474a798b19df49d3ccd18b.json).
For the retry, one method in the larger file failed and passed on its
second attempt. A second fixture doubled the selectors in both files.

| View | 12 guards | 12 with retry | 24 guards | 24 with retry |
|---|---|---|---|---|
| Automatic report | 12 → 2 | 22 → 3 | 24 → 2 | 44 → 3 |
| Explicit guard lookup | 12 → 2 | 22 → 3 | 24 → 2 | 44 → 3 |
| Record comparison | 12 → 2 | 22 → 3 | 24 → 2 | 44 → 3 |

The named view also reads details independently. Its totals without a
retry fell from 14 to 4 and from 26 to 4. The replay-only request opened
no attempt. A Rust build and test required two reads and the build earned
no credit.

## Time and memory

For the twelve clean guards, the median of five calls in milliseconds
went from 1.129 to 0.283 for the automatic report, 2.764 to 1.216 for
the explicit lookup and 1.928 to 1.260 for record comparison. These
measurements describe the fixtures on one machine.

A separate automatic report used two selectors per target and added
64 KiB of padding to each attempt. The table shows peak Python allocations
from `tracemalloc` during assessment. Output and grouping space grow with
the requested answers. The reader does not keep all the padded records.

| Targets | Before, bytes | After, bytes |
|---|---:|---:|
| 2 | 140,924 | 142,364 |
| 32 | 156,294 | 165,342 |
| 128 | 193,840 | 230,814 |

## Evidence checks

All 68 paired answers agreed, including rendered text, JSON and exit codes
where applicable. The fixtures include a stale tree, shared selectors,
missing and malformed attempts, duplicate names, wrong profiles and plans,
skips, failures, retries and conflicting references. An unrelated target
was never opened. A separate seeded check compared 10,594 individual
answers over 1,250 arrangements of valid and damaged references. It found
no changed answer and no repeated read within one assessment.

If two targets claim one slot, the recorded owner can use it after its
own checks. Only the first conflicting slot matters for any other target,
since reaching that reference already makes the attempt unavailable. The
[controls](../../lib/tools/test_guard_evidence.py) try either claimant first
and also replace the bytes during a read.
