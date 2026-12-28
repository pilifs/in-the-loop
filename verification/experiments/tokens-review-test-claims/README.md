# Did this run check this method?

A worker reports “Both runs exercised six tests. The preview picked our
method, so it passed on the first attempt.” Split the claim into three
questions. What did the invocation select, what ran and which revision
does the evidence cover?

## Check one claim

Use an existing run you may read. From the project root, set `run` to
its ID, `revision` to the requested Git commit and `selector` to a name
such as `north/test_bin.py::Bin.test_fit`. The local test definitions
must match that commit. This [lookup](../../../lib/tools/named_tests.py)
starts no tests.

```sh
python3 factory test named "$selector" --run "$run" --rev "$revision" --json
```

The text view shows scope, tested tree and draw count or gap when
available. JSON also gives the coverage decision and attempt references.

1. **Which code?** Match `run`, `requestedRevision` and the resolved
   `revision`. The top-level `tree` belongs to that revision.
   `invocation` gives `scope`, `testedTree`, `endTree` and `treeVerified`.
   Use [the reader's coverage check](../../../lib/tools/guard_evidence.py).
   Some changes to generated records still qualify. If `invocation` is
   missing, check `problem`. The reader lacks a usable receipt for this request.
   For a quick-only claim compare [`invocation.quickRequest`](../../../factory/README.md)
   with the preview. Check the policy, comparison bases, language limits,
   timing inputs and `scopeSha256`. A different digest means the files or targets
   changed. If the digest is missing, compare the original lists. A missing
   request leaves the guard unknown.
2. **What ran?** Match `tests[].selector`. Credit a first pass only with
   `invocation.covered` true and `evidence` of `first pass`. Check `tier`
   and each attempt's number, profile and status in `attempts`. Keep
   failures, retries, skips and `problem` details. `uncreditedAttempts`
   show what happened on the tested tree only. If this settles the
   first-pass claim, stop here.
3. **What was selected?** Read that method's `selection.state` and
   `selection.reason`. Distinguish `filtered` from `drawn` for remeasurement
   and `included` for reasons such as an edit or an unconditional file.
   Check for `other tier`, the reason for `unknown` and any
   warning. For [timing](../../../lib/README.md#how-changed-tests-are-selected),
   check `samples` and `minimumSeconds`. Three samples must all exceed
   200 ms to count as slow. A short or missing history leaves that open.
   A preview can draw differently. Neither selection nor a pass grants
   permission. Refer unresolved assignment questions to the person
   who gave the instruction.

### When to open another record

- **Draw order or missing selection.** `invocation.drawCount` gives the
  recorded count. Check `invocation.drawGap` for disagreement with method
  choices or a missing order. Do not credit conflicting names, even if
  the totals agree. `invocation.selectionGap` explains why a readable receipt lacks
  a usable selection. The receipt's `quickSelection` groups choices by
  file in method-name order. Use `python3 factory test handoff "$run" --rev "$revision" --full`
  for the ordered draw, exclusions and guard gaps. If an older receipt lacks
  the order, check that run's saved [compact answer](../../../factory/README.md).
  Use `selectedForRemeasurement` for `factory test run` and
  `tests.selectedForRemeasurement` for `factory change check`. An empty
  list records no draw. A missing list adds no evidence. Keep valid
  attempts either way.
- **Filter names unavailable.** In the handoff JSON check `filterGap`.
  A run can still give `recordedOmissionCounts` by category. To recover
  the names, seek that run's original `quick-filter.json` alongside
  `run.json`. The reader checks its digest and group sizes, observed
  attempts and choices for matching registrations. If these disagree,
  leave the exclusions open. Preserve any independently supported pass.
  A new run cannot settle which names the earlier one excluded.
- **Missing or conflicting evidence.** To check the underlying
  [receipt](../../../lib/tools/run_evidence.py), use `<run ID>/run.json`
  under `$ITL_TEST_RUNS` or its default
  `$XDG_STATE_HOME/in-the-loop/test-runs` (`XDG_STATE_HOME` defaults
  to `~/.local/state`). An attempt's `slot` identifies
  `<run ID>/<slot>/attempt.json`. A plan alone cannot establish execution.
  The `leftOut` flag names no methods.
- **Change in coverage.** Run `python3 factory test added "$earlier" "$run" --json`
  for two distinct saved IDs, earlier first. Match the named row's
  `target` and full `name`. Check order, trees, profiles and gaps.
  The [comparison](../../../llm-dlc/loops/added-tests-results.md)
  can leave a case open. It supplies neither scope nor selection.

## Worked example

These invented observations concern methods named `Bin.test_fit`.
The preview drew the northern one.

| Saved evidence | What the reviewer can say |
|---|---|
| `north/test_bin.py` recorded `passed on retry` | It recovered. Retain the original failure. |
| `south/test_bin.py` shows `drawn` and `skip` | This invocation drew the southern method. It was never exercised. |
| A sibling passed in the northern file's failed attempt | A clean first pass is still unproved. |
| A covered first pass has `selection not recorded` | Credit the pass. The draw remains open without more evidence. |

Two claims can both be **unknown** and need different follow-up.
If `covered` is false and `uncreditedAttempts` shows a pass, cite the
tested tree and seek a run covering the requested revision. If attempt
1 is unavailable, keep the run ID and slot and ask for that record.
Retain a covered first pass in another file of the same run.

## Why keep the sources

Q184 · 27 December 2026 · Before the Q198 reader update

One reviewer read 36 invented claims using the existing readers and
a compact index, varying the order across sets. The trial supplied
invented selection and launch records in addition to the receipts. Both readings
matched the answer key on every decision. A [paired ITL comparison](../../../engine/cli/README.md#compare-two-arms-on-your-own-cases)
confirmed four differences in the evidence the reviewer cited. Twice
the index omitted a pass on another tree. Twice it left the missing
record's identity one lookup away.

Checking only flagged rows would miss a false claim. The unflagged
timings were 310, 200 and 420 ms. Only two exceed 200 ms. Rejecting
every flagged claim would discard nine supported ones, including a
correct timing claim about a skipped method.

We withdrew the index. Keep the worked example and check each claim
against the sources. The same reviewer already knew the selection issue.
The trial cannot show how an unfamiliar reviewer would do or establish
token savings.
