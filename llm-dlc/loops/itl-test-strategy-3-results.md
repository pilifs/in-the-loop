# Checking which guards passed

On 25 December 2026 a temporary fixture showed that two cases with the same ID and two wrong answers
still produced exit zero. The record reader also accepted a nonexistent test. A reviewer needs the
exact link and the outcome of its first attempt. The [guard instructions](../regressions/README.md#link-a-guard)
give the record format.

```sh
python3 factory test strategy VF-150
python3 factory test escapes replay:setups:made-up/vf-150
python3 factory test guards --run RUN_ID --escape VF-150
python3 factory test guards --run RUN_ID --guard replay:setups:made-up/vf-150 --rev COMMIT
```

The last command checks the saved case alone. The previous command also needs both Python tests.
The read-only query checks the named private run against the selected revision. A **link** identifies a
guard in the reviewed sources. A **demonstration** records how it detected a fault. **Execution** says
what happened on the named tree. A proxy or a later success cannot discharge a missing first attempt.

## What changed

The initial quick run on `9230966fcab8` encountered the [earlier inventory failure](itl-test-strategy-2-results.md#pre-existing-inventory-failure).
The line had fixed it in `26a3d5be5d`. The worker synced the unpublished draft to
`64f5d22cf84abf8cb212e7d004bbe79668bb027d` and regenerated its new inventory entries.

| Revision | Check |
|---|---|
| `cacaf036ab01` | Resolve both ends of each link. Check reviewed replay digests against the effective answer. Keep guards through bulk save. |
| `7e6097d31d9e` | Record exact outcomes from the same pass and separate private history completeness. Check replaced cases and reopened gaps. |
| `ce100ba165ea` | Look up a strategy, verify one private receipt and identify the exact obligations requested. |
| `2152b55f45f2` | Refuse contradictory plans, execution counts and failure flags. |

## Evidence

- The [VF-150 record](../regressions/esc-9248288247824aef8feceefd20471776.json) has three links.
  We isolated its made-up lock and used `replay.py run setups --code REV --outcomes FILE` with the network
  disabled. On `aca4df77ca7b` it differed only at `unshallowed`, rejected at `entries/0/how`. On
  `da185afa0a32` it matched. Both ordinary commands exited zero. Both stored `made-up/vf-150`
  and digest `e9264823ec3ff79c09d565c026299ab88bd88d977b87c2ec599ba3739701bef1`.
- A temporary repository ran a made-up Python test and a saved case through the quick runner. The
  named query matched both. Changing the assertion without taking another snapshot made the query refuse
  the old evidence. The fixture's history function would have failed on any call. The final observation
  took 0.70 s and its largest child used 79 MiB. Intentional changes ran under the experiment wrapper
  with 1 GiB, no swap and 60 seconds for the group.
- [Link fixtures](../../lib/tools/test_guard_links.py) cover source and inventory drift, both merge parents,
  deleted links, dry and empty selections, duplicate IDs, replay maintenance and changes to just the input
  or effective answer. [Receipt fixtures](../../lib/tools/test_guard_evidence.py) exercise missing,
  mismatched, skipped, incomplete, retry-only and stale evidence. A deliberately contradictory record
  with zero executions and a passing case initially fooled the query. It now returns incomplete.
- Quick run `2f3c4e9093144a249003a5eed092417e` passed 1,592 tests and 199 saved cases across 22 components.
  No slow suite, full default, timing tier, proof job or live agent trial ran. No comparison used live history.

## Review at handoff

The reviewer began on `ce100ba165ea` before the worker's handoff of `bd31aa2dbf29` at 22:17:49 UTC.
The directory lookup and overly broad inventory comparison were already identified before handoff.
Four other faults were first confirmed at 22:18:39 and still present in the submitted revision. To
resolve the overlap we counted those four from their first confirmed failures. Their record IDs
are linked below. The same four tests failed against the submitted code in a temporary read-only
view and passed against the correction. The two processes took 0.65 and 0.53 seconds including startup.

| Record | What the original checker did | Control |
|---|---|---|
| [Retry](../regressions/esc-298578a76ffb41e1a799a7988159e74d.json) | Called two failures a successful retry | A failed first attempt followed by a clean success is retry-only |
| [Profile](../regressions/esc-e5304c40406e4de3a1921b693261706b.json) | Accepted a tool test in unit mode and missed a pending proof in tool mode | The tool profile still leaves an ordinary proof out |
| [Metadata](../regressions/esc-2900aca33e374ebea38717eab081288b.json) | Raised AttributeError on a null reason | A complete record still validates |
| [Rust source](../regressions/esc-2369c343bcf84921a16a46c36e3ac221.json) | Mistook quoted attribute text for the start of the test | Renaming just the method or changing the ID still fails |

The isolated repository also checked an older revision after adding an unrelated inventory row.
That lookup passed. Changing the selected test's tier or its assertion invalidated the evidence.

## Remaining work in order

1. Leave VF-150 open for a natural first lock from a shallow mirror. The local Git test is linked.
   Its independent historical demonstration is still missing. A quick run that omitted it cannot certify it.
2. Preserve old receipts as they are. Without exact evidence the query cannot establish a pass. The
   strategy view counts unreviewed inventory tests so those limits stay visible.
3. Use the next ordinary guard replacement to check the recorded reason and discrimination evidence.
   Metadata checks can require a fresh reference. The reviewer still judges whether it demonstrates the claim.
