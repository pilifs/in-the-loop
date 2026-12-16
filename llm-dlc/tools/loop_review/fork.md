# Fork one proof run

What could a teammate still rely on after changing the effort spent on jsoup #2615?
Try changing just the domain work, then the earlier setup.
A later assessment uses the same setup receipt.

## Compare two edits

Run these commands in a checkout with local Git history and Python 3.11 or newer.
The first call imports the reference history at `73efcaffb19e9e7c4bdada73914ec6077f4510e9`.
Subsequent calls check a private cache against the reader's pin.
Each output needs a new path. Keep the files private.

```sh
tool=llm-dlc/tools/loop.py
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/fork.XXXXXXXX")
gen=192a2eeaef305bc5bf29ac3335ced287b02ddc3f7ca1ff19dc4cbb999fcc2544
python3 "$tool" fork --check
python3 "$tool" fork --generation "$gen" --stage domain --effort medium \
  --save "$work/domain.json" --html "$work/domain.html" \
  --expect c0fd11525aed74e5c8ae1182b8db6271824551a0352eef22021c01eb1c7bdeb9
python3 "$tool" fork --generation "$gen" --stage setup --effort medium \
  --save-evidence "$work/phases.loop" --html "$work/setup.html" \
  --expect 150a32caea4054af1814c7af52db5e50593913b5def729a0ad02e45f3a28430a
```

With one generation selected, each page includes the original and all distinct single-stage effort edits.
The menu shows the number of blocked jobs and questions. Switch among **Original**, **Domain · medium** and **Setup · medium**.
Each option starts at the same original launch history. Changing the choice replaces the complete comparison, including its evidence links and downloadable fork.

In the first page, select **Domain · medium**, then **First blocked pass**.
The original domain job passed in 138 seconds after two failed jobs.
Open a question to see the jobs behind the original verdict.
In the second page, select **Setup · medium**, then **Shared setup**.
A different domain run has no recorded invocation, yet the handoff identifies exactly which setup task it used.
Follow the task back to the changed launch.
The original assessment and this later one have different handoff digests.
Only the receipt inside each establishes the dependency.

To try the change across all comparable setups, drop `--generation`.
To edit a [frozen brief](phases.md#try-an-edit), give `--generation` and `--brief FILE` together in place of the effort change.
The comparison uses the exact bytes at setup. The saved fork carries the digest alone.
Add `--check` to reject any blocked question, even one with other gaps.
Unknown and out-of-scope work stays visible. A passing check makes no assertion about it.

## Give a teammate the fork

With **Setup · medium** selected, use **Save fork** in the setup review and place the download beside `phases.loop` as `branch.json`.
The recipient needs a [trusted reader](README.md#share-and-verify) and an independently checked evidence digest.
The fork binds one proposal, the original evidence and the expected result.
The report digest also covers that fork.

```sh
python3 "$tool" reader "$work/reader.pyz"
pin=b5689bec87d1f5b3fe8c00278c917a775873a466012b279edd5532602ab73b1d
python3 -I -S "$work/reader.pyz" fork --evidence "$work/phases.loop" "$pin" \
  --branch "$work/branch.json" --html "$work/received.html"
cmp "$work/setup.html" "$work/received.html"
python3 "$tool" fork --evidence "$work/phases.loop" "$pin" --branch "$work/branch.json" \
  --rev 73efcaffb19e9e7c4bdada73914ec6077f4510e9
```

Only the last command needs the original Git history.
It checks the projection against a fresh import, including the client planner's answers for supported effort settings.
A received projection alone cannot authenticate its publisher or establish that the import was complete.

## What the counts mean

* The [importer](fork_capture.py) follows the same [launch checks](phases.md#evidence-boundary) as the intake comparison. For newer starts it checks [acknowledged queue choices](phases.md#read-a-new-launch). It also matches the [first transfer study](phase_costs.py) by position, case, generation, phase and unique producer at start and finish. It reopens each first leg’s base commit for the comparison, plan, frozen brief and handoff as applicable. Its initial prompt digest covers `first.md` before later guidance. No conversation or reply enters the comparison.
* The [reader](proof_fork.py) checks the recorded invocation against the imported planner choices. The first changed input in each generation requires new work. Later phases and domains using that setup elsewhere cannot reuse their finishes. An incomplete invocation remains a gap even if the dependency is known. The comparison holds unobserved inputs fixed. It does not predict what would be admitted by the scheduler.
* Job ownership requires the exact case, generation and producer from the specification. For a collected result the importer also checks the sealed assembly manifest, attempt and indexed receipt. It never assigns a job by a similar name or by proximity in time. The job seconds are summed recorded wall times. Missing receipts add no measured time.
* A [published JVM question](claims.md#what-the-links-establish) is in scope when at least one cited worker has an owner. It is available only when every worker has a matching launch and receipt. A single changed dependency blocks the path. The report counts already incomplete paths within that total. Each question is counted once per review.
* The watcher reported US cents per phase across its run legs. Whole-session token meters are excluded. Changing a request leaves both the new cost and the answer open. A recorded charge neither prices the new work nor measures savings.

[Measured results](../../loops/getintheloop-north-star-results.md#one-setup-used-by-two-proof-runs)
