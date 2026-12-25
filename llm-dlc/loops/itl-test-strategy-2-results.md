# Finding an escaped defect on the next change

On 25 December 2026, base `98e7268abd4bdec40f6a25a83d0c5cb4fbf7d51c` supported a named VF-150 check only.
An escape counts from the worker's final handoff. Earlier comments on individual commits stay in the
review report. The [tracked log](../regressions/README.md) now works without local session history.

```sh
python3 factory test escapes jobs/setup.py
python3 factory test escapes --changed --from 98e7268abd4bdec40f6a25a83d0c5cb4fbf7d51c
python3 factory test escapes --patterns
python3 factory test escapes VF-150
```

The [first pin](../regressions/esc-9248288247824aef8feceefd20471776.json) is one independent fault with
three additional sightings. Its original run is unknown. The named check matched all three answers.
The generated views say **guard health not checked**. The quick run ID in `factory change check`
identifies what ran. It cannot establish which individual guards matched.

## What changed

| Revision | Result |
|---|---|
| `3ff187d7496f` | One record per fault, changed-path and pattern views, exact selector lookup and a minimal capture example |
| `abbe7af3b26f` | Directory matches respect path boundaries. Invalid paths and blank searches are visible errors |
| `e6350ad53d59` | One line in existing pair reports and brief notes, including review annotations on durable briefs |
| `0dd72b584109` | The combined check reuses its diff and receipt. An unreadable record leaves the check verdict intact |
| `65ffb5f70bbd` | One validator for the review and the views. Contradictory or malformed dispositions require reconciliation |

## Evidence and cost

- **Independent captures.** [Two temporary Git work trees](../../lib/tools/test_escapes.py) on one parent
  wrote distinct files before either side saw the other. Both records survived a real merge, provisional VF
  numbering and replay maintenance. A second sighting kept the first run. A recurrence after a fix had its own ID.
  The merge fixture took 80 ms in quick run `9f94b361b5b04b2f9c3d062e870e6dac`.
- **Ordinary and durable briefs.** The [review fixture](../tools/test_review_phase.py) saved the refusal of
  `ready`, corrected a word list and checked acceptance alongside rejection of `other`. Both formats returned
  the linked change for one final pass. The durable definition digest stayed fixed. Notes alone skipped the
  pass. A harmless rename with an explicit disposition counted no defect. Stale and fenced examples could
  not cover a substantive edit. Failed or skipped reviews stayed unknown. The fixture used stand-in revisions
  and stopped before launching a client. Its two initial tests took 44 and 43 ms in run
  `1f579cd1b60249158728153cd87cdc4e`.
- **Pair.** A temporary [pairs journal](../../factory/test_pairs.py) used stand-in actors and revision
  admission. After the worker handoff the reviewer replayed `aca4df77ca7b`. Exactly
  `setups/made-up-vf-150` differed at `entries/0/how`. The reviewer recorded the failure before proposing
  a fix. After adoption, `da185afa0a32` matched all eight cases. The new handoff and review shared one
  revision and one record ID, with a single escape line in each report. The next path and selector lookups
  found that record. This reconstruction used the actual historical readers and took 3.75 s with the largest
  child at 132 MiB. The whole experiment had a 1 GiB limit, no swap and 60 seconds.
- **Lookups.** Single observations with both tracked records took 0.33 s for the setup path, 0.12 s for
  patterns and 7.34 s including the jj diff for the series. The combined check avoids a second diff.
  Quick run `4bbcc01230454261bfd929a45b3c1464` passed 1,738 tests and all 197 saved cases. The test
  inventory, guide links and retired names passed.

## Pre-existing inventory failure

During independent review the [action inventory test](../../factory/test_commands.py) rejected
the [Git recording action](../../factory/actions.md). At `f4ab2b6279ba` and the round base,
[the declaration](../../engine/cli/src/agents/git.rs) is `pub(super) fn run`. The matcher accepts
`pub(crate) fn` only for Rust. The quick selector omitted the test. The [observation](../regressions/esc-73221f6cd91d47faa80456236431a888.json)
is separate from the escape count. Neither the declaration nor the test changed here.

## Remaining work in order

1. Have the inventory maintainer check both visibility forms and an absent function before repairing the matcher.
2. Check the next natural shallow setup for an accepted first-pin lock. Only that field observation can settle
   [VF-150](../../verification/findings.md#vf-150-a-pin-job-that-completes-a-shallow-mirror-writes-a-word-the-input-lock-refuses).
3. At a natural handoff check whether the one-line reports lead the next agent to a useful guard. Older
   frozen prompts can lack the line. A substantive change then reports `unclassified review change`.

No slow suite, full default run, timing tier, proof job, live trial or protected retry ran for this round.
