# What broke after handoff

Before changing a component, look up its path with `python3 factory test escapes jobs/setup.py`.
Use `--search "shallow mirror"` to check the symptom or invariant too. An exact guard selector,
VF or record ID works in place of the path. `--changed` uses the working diff, or add `--from REV`
for a series. `--patterns` groups independent escapes and counts additional sightings separately.
Use `--full` or `--json` for evidence and open work. Guard health is **not checked** by these views.
The [VF-150 example](esc-9248288247824aef8feceefd20471776.json) also has a named check, `python3 factory test escapes VF-150`.

## Capture the first failure

A defect counts once the worker has given the **final handoff**. For a pair use the worker's
`pairs status handoff`. Earlier findings on individual commits stay in the review report.
For a brief the review starts on the submitted domain head. A fixer catching the defect before landing counts.
The author's development mistakes stay out. Watchers and agents receiving a later user report use the same log.

Before fixing or retrying, preserve the first failing observation and the implementation revision if known.
Check existing records first. For a new fault, generate an ID once with
`python3 -c 'import uuid; print("esc-" + uuid.uuid4().hex)'`. Save the following six fields in
`llm-dlc/regressions/ID.json`, replacing ID in both places. Use one file per independent fault even
when several share a VF or guard. A small fix needs no VF.

```json
{
  "id": "ID",
  "paths": ["jobs/setup.py"],
  "stage": "review",
  "symptom": "The lock refused the first pin after the mirror became complete.",
  "evidence": "llm-dlc/loops/boot-u06-u10-json-conversion-setup.md#what-was-decided",
  "next": "Pass the first mirror entry to the reader."
}
```

Use short public facts and repository-relative references. Check IDs, original answers, explanations and errors
as carefully as inputs. [Replay](../../lib/README.md#replays) can retain an original answer even when its input
was sanitized. Never copy raw traces, private observations, host paths, job payloads or sensitive material here.
Keep restricted evidence in [private custody](../specification.md#original-outputs).
For a potentially sensitive case use `python3 factory result hold --help` and the private hold procedure.
Only add a safe reference here.

## Reconcile and protect

- Give `date`, `head`, `originalRun`, `detectingRun`, and `vf` or brief where known. Use `unknown` for unsupported
  attribution. Concurrent sessions and trace trailers alone establish no authorship. Add `fix` after its commit.
- Choose `stage` from `review`, `final pass`, `integration`, `automated checks`, `use` and `unknown`.
  Only `classification` set to `escape` counts. Leave `pre-existing`, `suspected flake`, `new requirement` or
  `unknown` visible separately. Missing classification defaults to unknown.
- Add the expected behavior, `invariant`, `component`, `cause`, `miss`, `whyMissed` and one actionable `lesson`.
  Distinguish a missing scenario, weak assertion, missing integration and a test left out.
- Append a repeat observation to `sightings` with its own run, stage and evidence. Preserve the first failure
  even after a passing retry. For a new implementation repeating a verified fix, give it a new ID and set
  `recurrenceOf` to the old one. Keep related IDs and superseded references. Use Git for revision history.
- Save a failing replay and a clean control first where possible. List each guard's exact `selector`, strategy,
  claim and control under `guards`. Record the intended failure on the old revision and a pass on the fix under
  `differential`. Repeat after trimming. If the old revision cannot run, label an isolated targeted reversal
  `reconstruction`. A pending check stays pending. Limit deliberate code changes with
  `python3 lib/tools/experiment.py -- COMMAND` in a fixture.
- For any gap include its reason, `owner`, `next` and `settledBy`. Attach later confirmation from a natural run.
  [Findings](../../verification/findings.md) own issue status and operational closure. A test cannot close a VF.

At handoff report the IDs, exact guards run and remaining gaps in the existing notes. Use
`python3 factory test escapes --changed --from REV` to find new or amended records along with earlier lessons.
