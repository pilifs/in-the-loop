# Which tests read a retained campaign recording?

## Selection comparison

The [earlier failure](../../build/orchestration/campaigns/campaign-pilot/README.md#the-earlier-recording)
left an open selection question. In a disposable source tree, compare
`test_costs.changed_selection` from `acd0da2a3587c0a9cdd7e7cb85b218462b7e88c9`
and the correction. Use the same Python sources, test inventory and input
files for both selectors. Supply a one-element changed list each time.
Do not launch the selected tests in this comparison.

Each row also selects the three [repository-wide Python suites](../../lib/README.md#how-changed-tests-are-selected).
None selects a Rust binary. The table shows every additional file.

- **P** is [the pilot test](../../factory/test_campaign_pilot.py).
- **V** is [the independent verifier test](../../factory/test_campaign_evidence.py).
- **R** is [the verifier review test](../../factory/test_campaign_evidence_review.py).
- The six retained files are under `factory/campaign_evidence/records/`.

| Only changed input | Before | After |
| --- | --- | --- |
| `the-return.json`, including deletion | — | P, V, R |
| `the-return.facts.json` | — | V, R |
| `side-by-side.json` | — | V |
| `side-by-side.facts.json` | — | V |
| `two-pauses.json` | — | V |
| `two-pauses.facts.json` | — | V |
| [Pilot manifest](../../build/orchestration/campaigns/campaign-pilot/pilot-evidence-v1.json) | P | P |
| Each recording basename under `factory/campaign_rehearsal/records/` | — | — |
| `elsewhere/the-return.json` or `elsewhere/the-return.facts.json` | — | — |
| `pilot-evidence-v1.json` at the root or in `elsewhere/` | P | — |
| After redirecting the disposable manifest, the new `other-place.json` under the retained folder | — | P |
| After the same redirect, the old `the-return.json` | — | V, R |

The baseline matched the manifest by its distinctive filename alone.
The exact manifest still has the reason `it names`. The pilot's new
recording reason names the manifest and the changed path. The verifier
reason names the exact retained input. [The reader](../../build/orchestration/campaigns/campaign_evidence/audit.py)
opens a recording and its companion facts even when a caller keeps only
the recording. The review uses the default `trace()` for the return.
No recursive search of other JSON or file contents is needed.

The [selection controls](../../lib/tools/test_changed_selection.py) also
check a missing or broken manifest, an ordinary unrelated reader with
a legitimate filename match, and the import between the verifier tests.
The first two selection checks failed on the baseline in
`7ec1988fe0134905b4bfc3ea353ffb45` and passed with the new rules in
`607f9a375c0e4db3adc54e8c1dfa5435`. The minimized fixtures subsequently
passed alongside all three reader suites in `85f0fa89b9ba41d7a59e7e523d977f7d`
with 52 executed, no skips and four slower selector methods excluded.
The table describes file reachability. Actual attempts still depend
on the selected tier, timing history and invocation.

## Pin control

Use [the unchanged pilot](../../build/orchestration/campaigns/campaign_pilot.py) with
`incomplete.json` at the pilot test's fixed time. Copy its inputs and
manifest into a disposable root. The original and copied assessments
agreed. Adding one newline to just the copied recording preserved its
parsed JSON but failed the existing digest check. The pilot reported
the prior sequence missing or changed. Restoring the bytes reproduced
the original assessment with four stand-ins, no scenario and a missing
Q112 version. Activation stayed off in all cases. No rehearsal,
campaign or live receipt is required.
