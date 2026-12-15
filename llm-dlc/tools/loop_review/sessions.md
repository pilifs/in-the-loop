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
Each button switches to a separate replay by the same Python rule.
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
A start with no handover might have started fresh.
A fork or proving override might change the ordinary rule.
The reader leaves such choices unassessed.

A changed action opens that session and brief to fresh work.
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
