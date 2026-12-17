# Fork one proof run

What could a teammate still rely on after changing the effort spent on jsoup #2615?
Try changing just the domain work, then the earlier setup.
A later assessment uses the same setup receipt.

[Follow a shared session across projects](rounds.md) to see how a change can reach the final review while leaving its worker requests intact.

## Compare all launches

Which single launch edits would cost the most in lost evidence?
The survey starts every change at the same checked baseline and lists the eight launches affecting the most previously available question paths.
Use the printed arguments after `loop.py fork` to trace one change. For a brief edit, supply your own file in place of `FILE`.
Run the following in a checkout with the December history.

```sh
tool=llm-dlc/tools/loop.py
python3 "$tool" fork --survey --expect 9ce616ad327c7f9342d21750467d3a3cb37bc04ce5b1524fee0d22aaff36fe04
python3 "$tool" fork --rounds --survey --expect 13ee5e525357f2ce2d4c034ee686c766f81f1b37324959065077083d54a01638
python3 "$tool" fork --rounds --generation 2d106d642ff0730206c74018398b0329ae14f270800977189ece563cca35d67c \
  --stage generate --effort high --expect 065b3ddba743e30fbc58f023804b949dd7fc372faeeca530c871340bd77fa026
```

The third command opens one of the largest changes in the second survey.
Three original Commons Codec #434 jobs passed in 200 recorded seconds altogether. Changing the generating launch blocks reuse of 262 question paths.
Those observations describe the original work. The new duration and answers remain open.

* Add `--json` for all launches, including those without enough evidence for a distinct edit. Each eligible row names the affected jobs and the zero-based indices of the affected questions in the survey. Each question carries its original verdict and baseline availability. Several launches can reach the same question.
* `efforts` lists only settings that change the resolved invocation. A setup row with `briefSha256` also covers any changed frozen brief. These alternatives all change the same first input, so the blocked requests are identical. Even with missing settings, a changed brief can establish a blocker.
* `previouslyAvailable` and `alreadyUnknown` partition the blocked paths. `publicationOnly` counts previously available paths that lose just the final review. An unavailable launch has no result lists. An empty list on an eligible launch means no linked observations were reached.
* Use `--check` to reject any survey that reaches a linked question. The baseline counts show the limits of coverage. Choose a single fork for `--save` or `--html`. A survey issues no requests and makes no changes to the factory.
* Share the same [pinned projection and standalone reader](#give-a-teammate-the-fork) as for an individual fork. The recipient can pass `--survey` with `--evidence FILE SHA256` and the expected survey digest. Keep `--rounds` on both commands for the [shared-session cohort](rounds.md).

The [reader](proof_fork.py) checks forward sweeps against the reverse index for every edit.
It also reproduces one concrete fork for every 32 eligible launches, beginning with the first.
To compare one full fork for **each** eligible launch on both locally cached projections, run `python3 engine/review_benchmark.py --launches`.
The audit compares exact worker IDs and question positions as well as the counts.
[Timings and coverage](../../loops/getintheloop-north-star-2-results.md#comparing-every-eligible-launch)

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

## Edit a brief when the effort setting is missing

The setup for Jackson Core #1825 supplied three task receipts to eight later assessments.
The [frozen file](../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-1/assembly/1d47d3d20af0e914ddd8d0339b28e14bdf763ecb0f4bafc00e498be9ea518a5b/brief.md) and the start agree on the original digest.
Changing the file is enough to establish a different input. The original invocation remains unknown.

```sh
tool=llm-dlc/tools/loop.py
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/brief.XXXXXXXX")
rev=73efcaffb19e9e7c4bdada73914ec6077f4510e9
gen=1d47d3d20af0e914ddd8d0339b28e14bdf763ecb0f4bafc00e498be9ea518a5b
pair=a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074
case_dir=verification/projects/fasterxml/jackson-core/1825/$pair/assessments/pool-link-coverage-1
git show "$rev:$case_dir/assembly/$gen/brief.md" > "$out/original.md"
cp "$out/original.md" "$out/edit.md"
printf '\nRecord which other assessments consume the same setup inputs.\n' >> "$out/edit.md"
python3 "$tool" fork --generation "$gen" --html "$out/review.html" --save-evidence "$out/phases.loop"
```

Use a page generated by a trusted reader before selecting private files.
In **Compare a local brief at setup**, choose `original.md`, then `edit.md`.
The page hashes the exact bytes locally with Web Crypto. An identical file opens the original comparison.
An empty or whitespace-only file leaves the last choice in place.
Select **First blocked question** to follow the original work.
Select **Save fork** and put the download in the output directory as `branch.json`.
The download includes the replacement digest and expected review, without the text or file name.
Keep the edited file separately. Someone who can guess a brief can compare its digest.

```sh
pin=b5689bec87d1f5b3fe8c00278c917a775873a466012b279edd5532602ab73b1d
python3 "$tool" fork --generation "$gen" --brief "$out/edit.md" --save "$out/expected.json"
cmp "$out/expected.json" "$out/branch.json"
python3 "$tool" fork --evidence "$out/phases.loop" "$pin" --branch "$out/branch.json" \
  --brief "$out/edit.md" --expect 2c8f1918b7f3b83026052c0315ba4902c9ba107027916ee774044f566864fdd6
python3 "$tool" paths --branch "$out/branch.json" --intent llm-dlc/tools/loop_review/examples/protect-jvm.json \
  --html "$out/inputs.html" --expect 3cee4759e68f59a5e3cd6c7b60b9b9c772d860855a1de69883b1aec67e5be257
```

Omit `--brief` on a received fork to check just the committed comparison.
Supplying the file also checks its bytes. The [combined comparison](paths.md) tests the same change alongside a time policy.
Neither command submits work. The edit applies at the first setup decision, leaving generation fixed.
All changed brief digests stop the comparison at the same boundary.
The page includes that comparison in canonical byte segments, so it can bind a locally chosen file without rounding historical values or predicting a new response.
The reader independently recomputes the comparison from the original inputs.

[Measured results](../../loops/getintheloop-north-star-results.md#a-brief-edit-without-a-recorded-effort-setting)

## Fork a revision before the study was published

The following commit has the original roster and no cost file. The fork checks the frozen setup brief without assuming later settings or charges.
Use a fresh private directory for the local edit.

```sh
tool=llm-dlc/tools/loop.py
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/early-fork.XXXXXXXX")
rev=953088f091981d2b33151953c059f69953a420e8
gen=24af2cda2e83f951c30c6fff0c1d345bd192dd0693d562cc68b9aca37ed434cc
printf 'Check the original task evidence before continuing.\n' > "$work/brief"
python3 "$tool" fork --rev "$rev" --generation "$gen" --brief "$work/brief" \
  --save "$work/branch.json" --save-evidence "$work/early.loop" --html "$work/early.html" \
  --expect bc24877229ca8abd399f8d7dff37477bf3e4a36d802e8b3833d574979b52606d
```

The five blocked questions already had gaps in their original launch evidence.
The comparison establishes which requests depend on the edited file. All 31 original invocation settings remain unknown.
The exported evidence records null for a missing study file and the actual digest for a present one.
Only the exact pair of [study digests](proof_fork.py) can support the historical charges.
If the pair matches, any contradiction between the study and the launch records still stops verification.
Use a reader with this capability to open the earlier revision offline.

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
