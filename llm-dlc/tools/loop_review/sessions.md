# Fork a session handover

The watcher normally continues a review session at 443,240 tokens.
An earlier compaction would change what the next turn receives.
Follow that change through the recorded starts that share the session and the briefs they worked on.

## Open the first change

Start with a full clone and Python 3.11 or later.
The following command imports a committed journal and checks its handovers before replaying the proposal.
All outputs need fresh paths.

```sh
tool=llm-dlc/tools/loop.py
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/handovers.XXXXXXXX")
rev=73efcaffb19e9e7c4bdada73914ec6077f4510e9
report=6ae0eb638fc687c0c8c2007bd9124d14f3058f0382b070328e9308d20efc00cb
python3 "$tool" sessions --rev "$rev" --save "$work/starts.loop" \
  --threshold 400000 --allow review --html "$work/review.html" --expect "$report"
python3 "$tool" reader "$work/reader.pyz"
```

Open `review.html` and follow event 2099 to 2494.
A review reused the original session seven more times across different briefs.
The last of those reviews fed a final pass on another session.
The two reviews on an independent session keep their original handover decisions.
Select **443,240 tokens** and then **443,241 tokens** to see where the first change disappears.
Each button switches to a separate replay of the same watcher rule.
With the [local engine](../../../engine/README.md#replay-changes-across-shared-contexts), all proposed thresholds share one checked projection of the starts.
The standalone reader computes each alternative independently.
**Reproduce this comparison offline** gives the command and the report digest for that selection.

By default `--threshold` replaces the threshold on explicitly labelled review handovers.
Use `--phase domain` for domain starts or `--phase all` for both.
`--at N` starts the replacement at a matching handover and leaves earlier decisions alone.
`--through N` ends a replay at any journal position, inclusive.
Positions count events in the frozen file followed by journal files in name order.
`--allow review`, `--allow domain` or `--allow all` declares intent independently of scope.
Without it every difference is unexpected.
`--check` returns 1 on a surprise.
`--json` prints all starts through the selected position.

## Restart after the changed decision

Copy the reader and history to a private directory.
Run the following commands in that directory.
The reader has no Git or model adapter and needs only the Python standard library.

```sh
cd "$work"
python3 -I -S reader.pyz sessions starts.loop --threshold 400000 --allow review \
  --through 2099 --snapshot changed.snap
python3 -I -S reader.pyz sessions starts.loop --resume changed.snap --audit --expect "$report"
python3 -I -S reader.pyz sessions starts.loop --resume changed.snap \
  --pin 6bc0f3c433b179d55881276d7e05bfa34b4fe94071aa9bebe3326ade00aa2224 --expect "$report"
```

A restart inherits the saved rule and intent.
A pin from a trusted source checks the whole snapshot before reuse.
Without one, use `--audit` to compare both the snapshot and the resulting state with full replay.
A checksum in the file itself only guards against accidents.
The state digest covers decisions and outstanding dependencies.
The report digest also covers the policy, inputs, revision, code digests and counts.
Changing an earlier event, including one with no start, invalidates that snapshot.

## Fork a longer history

From the repository root, save the earlier baseline and use it to begin a branch on the later journal.
Here the new rule begins at event 2099.
A named starting position gives the same decisions as the original comparison but a different report digest.

```sh
python3 "$tool" sessions --rev 76d884bd406166511ed44d3416df8898fc43b37b --snapshot "$work/dec11.snap"
python3 "$tool" sessions "$work/starts.loop" --resume "$work/dec11.snap" --audit \
  --at 2099 --threshold 400000 --allow review \
  --expect de2256b01db26334c6119af9b77872cd9f43af02b65dc0a7d33fed94d7c8a2e6
```

The [importer](session_capture.py) checks journal file names against the source bytes and reconciles the labelled launch settings with the recorded threshold and setting.
The private history carries each event’s SHA-256 and only decision fields and source references for starts.
It omits session files, prompts, free-form explanations and original session IDs.
Session digests are linkable, and run names, timings and brief names remain identifiable.
No issuer signs this import.

The [replay](session_replay.py) checks each available action with the [watcher’s rule](../handover_policy.py).
It checks even the recorded baselines whose branch measurements become inadmissible.
An already compacted session and a missing measurement both lead to no action.
New receipts record the distinction as `compactedSince`.
Older ones use the exact basis recorded by the watcher.
If a record carries both a count and a later compaction, the count stays in the input digest.
Compaction takes precedence in the decision. The two coverage counts can overlap.
A start with no handover might have started fresh.
A fork or proving override might change the ordinary rule.
The reader leaves such choices unassessed.

A changed action opens that session and brief to fresh work.
The parent of a fork supplies an input and stays untouched.
A proving run can consider continuing one session, leave it behind and start a child of a different parent.
In that case the proposal could also have continued the first session. Its later measurements become unsupported.
Prefixes that contain this three-session case bind the [extended reader](session_case.py) in the engine digest.
A snapshot from before such an event remains usable. An older reader's snapshot covering it needs a fresh replay.
Subsequent starts that touch either pass the uncertainty to their own sessions and briefs, even without a handover.
For these rows `blockedBy` traces the original change, `via` the preceding dependency, and `proposed` stays empty.
Other starts are conditional on the recorded launch order and session selection.
Preservation concerns the handover action alone.
The comparison cannot establish a compaction’s success, any model answer, or the effects of altered scheduling.

## Keep the comparison as a regression test

Choose **443,240 tokens** in the browser and select **Save regression case**.
The download matches [the case kept in the repository](examples/review-at-boundary.json).
At equality, the watcher asks for a compaction.
A change that requires the count to be strictly higher would agree with all 74 historical decisions at their original settings.
The saved proposal exposes the difference.

In a checkout or a source export, check the current reader and handover code against that case with one command.

```sh
python3 -B -S llm-dlc/tools/loop.py check-sessions llm-dlc/tools/loop_review/examples/review-at-boundary.json
```

To create the same case from a trusted reader, or check against a portable history, use the following commands in the directory with `starts.loop` and `reader.pyz`.

```sh
python3 -I -S reader.pyz sessions starts.loop --threshold 443240 --allow review --save-case boundary.json
python3 -I -S reader.pyz check-sessions boundary.json --history starts.loop \
  --expect b295ca15a4c2c6ed051994871baa752d3f2df765b16d4880962eba2b25503de0
```

A [case](session_case.py) fixes the journal prefix, proposal and intent, summary, changed and dependent decisions, and the digest of the complete replay state.
Preserved choices and starts without a comparison follow from the inputs.
It contains no commands or paths to execute.
The SHA-256 pin covers canonical JSON without the final newline.
The original revision and code hashes describe the source of the expectation.
Supply a trusted case or pin to detect a substituted expectation.
Anyone with the repository can look up the events.

The checker replays the selected prefix from the beginning, allowing a newer checkout to have more events.
It refuses missing inputs, changes in that prefix, or a mismatch between the watcher rule and a recorded action.
It reports the first difference in the proposed decisions and exits nonzero for a case mismatch.
`--json` includes the differences, coverage and code hashes.
An edit to code alone need not fail the check.
A matching case can preserve an unexpected action if the original proposal had one.
Inspect the original review before adopting it.

The [default regression test](../test_loop_review.py) checks the real case and changes the comparison in memory to demonstrate detection of the boundary error.
The [isolated job](../../../verification/jobs/2026/12/15/20261215-231729-check-the-review-handover-at-exactly-443-b70266733dd3.json) asks for the same check in a clean export with the network disabled.

## Follow the fork into a worker decision

The [verification warning](examples/verify-only.json) changes the treatment of one historical pass.
Would we still have the inputs for that comparison after a session change?
Use the same revision for both histories.
The first comparison below places the change one brief before the job’s producer.

```sh
tool=llm-dlc/tools/loop.py
rev=73efcaffb19e9e7c4bdada73914ec6077f4510e9
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/linked.XXXXXXXX")
python3 "$tool" sessions --rev "$rev" --save "$work/starts.loop"
python3 "$tool" capture "$work/factory.loop" --rev "$rev"
cp llm-dlc/tools/loop_review/examples/verify-only.json "$work/time.json"
python3 "$tool" reader "$work/reader.pyz"
cd "$work"
python3 -I -S reader.pyz sessions starts.loop --at 1068 --phase domain --threshold 57101 \
  --allow domain --jobs factory.loop time.json --html review.html \
  --expect eff62bdc19701b5a7daa9de1856c99727677afef41fd4a5ac3f10fd059c8ad5a
```

Open **Affected start #1076** and follow its dependency back to 1068.
The worker review is still true for the recorded job.
On the session branch we cannot say the worker would even have received that request.
Choose **57,942 tokens** and then **57,943 tokens**.
That single token restores the comparison for all 13 jobs from this brief.
The first changed handover moves to event 1144.

With the attachment, `--check` fails on surprises in either proposal or if a linked change to a time decision loses its supporting context.
At 57,942 it returns 1.
The following command checks the other side of the boundary.

```sh
python3 -I -S reader.pyz sessions starts.loop --at 1068 --phase domain --threshold 57943 \
  --allow domain --jobs factory.loop time.json --check \
  --expect edea05eaaa4500804425b31f63bac292b3032d88af9412c28af45849060e3b2c
```

The [reader](downstream.py) reproduces the time receipt, checks the queue events in its lineage against the session history and joins by run, entry and launch position.
Jobs from repeated launches have no unique leg.
Advance preparation, missing links and events outside the selected range stay separate.
A preserved handover makes a time comparison available under the same assumptions as the original job review.
A gap in the job evidence can still leave that decision unknown.
A changed worker request still has no supported result.

`--expect` binds the combined report, including the time report digest.
The snapshot and downloaded regression case cover only the session decisions.
Attaching a time review rebuilds its evidence from the two supplied files on each run.
The private page includes job IDs and historical times.

## Check every threshold

Which thresholds preserve support for the changed time decision?
Use the four files from [the linked comparison](#follow-the-fork-into-a-worker-decision) in the private directory.
The following survey checks all 999,001 integer choices between 1,000 and 1,000,000 for domain work from event 1068.

```sh
pin=d25cbf7372d861c829a9d88fc1788994a181206276a0abb762819acbd09b73b8
python3 -I -S reader.pyz sessions starts.loop --at 1068 --phase domain --allow domain \
  --jobs factory.loop time.json --ranges 1000 1000000 --expect-ranges "$pin" --audit
```

There are 19 ranges. Within a range the first change, individual decisions and their causes stay fixed.
The threshold itself belongs to the policy, so two reports within a range can have different digests.
The lowest value passing the declared check is **57,943**. Open that branch by adding `--threshold`.

```sh
python3 -I -S reader.pyz sessions starts.loop --at 1068 --phase domain --allow domain \
  --jobs factory.loop time.json --ranges 1000 1000000 --expect-ranges "$pin" \
  --threshold 57943 --check --expect edea05eaaa4500804425b31f63bac292b3032d88af9412c28af45849060e3b2c
```

At 57,942 the first change is 1076. Raising the threshold by one restores 13 job comparisons and moves the first change to 1144.
Another 25 jobs remain blocked, including 15 historical passes. No new job ran.
Only 127 of 4,031 jobs have an unambiguous direct link. This attachment measures changes to those launches.
Use [the path review](paths.md) for worker prerequisites and readiness dependencies.

* Both ends are inclusive. Supply a lower bound of at least 1,000. With `--through`, the comparison ends at that journal position. A restart would skip candidate inputs, so `--ranges` requires the original history.
* With no selection, `--check` requires **every** threshold to pass. With a selection it checks just that decision trace. An unexpected handover, a surprise in the attached time report or a blocked time change fails the check. Missing evidence stays visible and can remain even when the check passes.
* `--json` without a selection returns the survey. Its digest covers the history, scope, intent, code commitments, interval endpoints, first changes and counts. A job attachment adds its history and complete report digests, source gaps and a breakdown for each range. Obtain the expected digest independently.
* A selection checks the counts by ordinary replay before returning the full report. It can be saved as a snapshot, case or HTML page like any other single proposal. These outputs cover the selected branch. The survey has its own pin.

Add `--html choices.html` to the selection command. Open **Explore 19 decision ranges** and try **Previous range**.
The preview moves to 57,942. It shows the blocked warning change while leaving the current detailed report and its case in place.
Choose **Open detailed comparison** to switch the report, then **Open affected start** to inspect the missing support.

A page made with `--ranges` includes every range summary. The browser can look up any exact threshold and give you the reader command with the survey pin.
Detailed comparisons include the original settings, the selection, its range endpoints, their immediate neighbors within the survey and the lowest passing choice if one exists.
For any other count, run the displayed command to obtain the full comparison. Replace `--json` with `--html another.html` to build the page around it.
Only the reader runs the rule. A saved case always belongs to the active detailed comparison.

The [Rust engine](../../../engine/README.md#find-every-threshold-that-changes-a-decision) constructs ranges in one pass over the contexts.
The adapter checks the rule on the endpoints and on either side of each applicable measurement.
It assumes the watcher's inclusive comparison and fixed routing. Counts beyond 64 bits use the order of the boundaries without rounding.
The portable reader runs the original comparison at every possible cut and coalesces consecutive identical state commitments.
`--audit` checks the native ranges against that slower calculation. A changed comparator requires a fresh review of the rule.

A script can keep one verified survey for several proposals. Set `PYTHONPATH` to the absolute path of the checkout’s `llm-dlc/tools` and run the example from the directory with the four inputs.

```python
from loop_review import files, sessions

history, _ = files.read("starts.loop")
forks = sessions.Forks(history, 1000, 1000000, phase="domain", at=1068,
                       allow=["domain"], jobs=("factory.loop", "time.json"))
pin = "d25cbf7372d861c829a9d88fc1788994a181206276a0abb762819acbd09b73b8"
for threshold in (57942, 57943):
    report = forks.select(threshold, expect_ranges=pin)
    print(threshold, report["summary"]["first"], report["jobs"]["lost"])
```

`forks.ranges()` returns a detached survey. `sessions.ranges(history, low, high, **options)` runs a one-time comparison.
A prepared instance copies the session history and retains only the checked job attachment. Reopen it to read newer evidence.
The optional dispatcher override must be a Boolean. An older snapshot whose prefix includes a separate third session now needs replay because it binds the prior validator.
The original December snapshot and report pins above still apply.

## Reproduce a response reported by a worker

A [collected test](examples/review-worker.json) returned the whole handover check in the first line of its step log.
Compare it locally, with Python 3.11 or later.
Use the checkout’s journal or add `--history starts.loop` with the portable reader.

```sh
tool=llm-dlc/tools/loop.py
ex=llm-dlc/tools/loop_review/examples
pin=a1621d6247175cccb041e33d8eebc3348607a0f500d426ab01adeb68be419ae8
python3 -B -S "$tool" check-sessions "$ex/review-at-boundary.json" \
  --worker "$ex/review-worker.json" --expect-worker "$pin"
```

The reader checks the regression case as usual.
It also checks the tested rule and engine digests and the exact bytes of the JSON response, including the state digest and coverage.
An otherwise harmless change to the rule’s source can therefore break exact reproduction.
The observation pin covers canonical JSON without the final newline.
Obtain it independently or check the observation against Git.
On its own a match with an unverified import says nothing about the worker.

With the collector, runner, source and original review commits available locally, check the evidence from scratch.

```sh
job=20261215-231729-check-the-review-handover-at-exactly-443-b70266733dd3
collector=43a4be6a264517000bddfa8bc8bebc80e33a6250
python3 -B -S "$tool" check-sessions "$ex/review-at-boundary.json" \
  --worker "$ex/review-worker.json" --expect-worker "$pin" --collect "$job" "$collector"
```

Here `--collect` only reads local Git objects.
It reconciles the declaration at the job source with the collected receipt and result index.
The [importer](session_worker.py) accepts a single network-isolated test step that checks a pinned case under `loop_review/examples` and runs one named companion test.
It rebuilds the runner code digest, checks the full log against its digest, reads back the test count and name and retains the first line’s digest.
It requires identical journal projections through the requested event at the case origin and worker source.
No code or command is loaded from those trees for execution.
Use `--save-worker FILE` with `--collect` to save a fresh observation after the checks.
The portable copy omits scripts, log bodies, host details and session identifiers.

The worker reports the execution, network isolation and test outcome.
The reader reproduces the calculation locally using the same rule.
It neither reruns the companion process nor authenticates the worker’s identity.
