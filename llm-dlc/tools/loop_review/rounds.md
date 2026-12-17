# A job can survive a change that reaches its review

Two runs used one conversation. Pulsar #25988 had already requested two tests when Resilience4j #2506 entered the session.
Pulsar returned once more. The published review now cited a different test for nine observations.
What could a teammate keep if Resilience4j used less effort?

## Fork at the seventeenth session step

Use Python 3.11 or newer and local Git history. The first call imports the reference cohort.
Keep all files private and use fresh paths.

```sh
tool=llm-dlc/tools/loop.py
mkdir -p "$HOME/.cache/in-the-loop"
out=$(mktemp -d "$HOME/.cache/in-the-loop/rounds.XXXXXXXX")
generation=054ff9ae17c3234823e6c684a12eda01537fc6c8a6c97462ff0d5ba0ea73c9f1
python3 "$tool" fork --rounds --generation "$generation" --stage domain --effort medium \
  --save "$out/fork.json" --save-evidence "$out/phases.loop" --html "$out/index.html" \
  --expect 47fbcbd55edb8efd2ab3e88c3ea8b712a30cdf281c6f3b59531afd97a402fa4a
python3 "$tool" paths --rounds --branch "$out/fork.json" --html "$out/resume.html" \
  --save-evidence "$out/inputs.loop" --save-history "$out/factory.loop" \
  --expect d406f5efa9da64cac2e0d778ad51efea9c762bc752129a5b58acf70e81a13d2b
```

Open **First blocked question** in `index.html`. The two Pulsar requests remain comparable.
Follow **Final review** to the third Pulsar leg. The previous session step is the proposed change.
Choose **Original** to restore the historical links. Each choice can be saved for independent replay.
In `resume.html`, follow **Earlier citation** and **Final citation** to see when the requests and results were available.
Select **Changed on return** to inspect the context and worker inputs together.

The [phase fork](fork.md) requires a supported launch or a checked prior setup pass for each worker on a question.
The [worker comparison](paths.md) holds submissions with no matching phase fixed and also checks worker limits, prerequisites and readiness.
It therefore covers more questions and has its own gaps.
Both comparisons require the final review when a shared run returned to decide what to cite.

## Cut a test budget without losing its callers

Moving test jobs to a 2× stall threshold produces no new crossings in this history.
How many questions still depend on other requests?

```sh
python3 "$tool" diff "$out/factory.loop" --multiplier 2 --allow test \
  --keep build --keep resolve --keep verify --keep legacy --keep maintenance --save "$out/change.json"
python3 "$tool" paths --rounds --intent "$out/change.json" --protect cited --html "$out/returns.html" \
  --expect 487e1fc2773155119da5313ada62e896db738bb1735def3130953bf8aae2af8d
python3 "$tool" paths --rounds --intent "$out/change.json" --protect inputs --check --save "$out/kept.json" \
  --expect f235810fafdfcf08e007f85e5a3bfb90ccd8e43bff46d842142e98f2a9bbdcb9
```

Open `returns.html` on **Keep cited jobs** and follow the first change to the Commons Pool test ending in `35898e5b`.
Its historical 310 seconds were inside both budgets. A new request still needs a new result.
The next leg returned for that result. Another job on that leg supplied the published observation.
Switch to **Keep upstream jobs too**. Preserving three more requests clears all 168 blocked questions here.
These exceptions describe occurrences in the history. A general policy still needs an implementable rule.

## Send both edits

Use a [trusted reader](README.md#share-and-verify) and compare file pins independently.
Give a teammate the two private projections, the time history and the two small proposals.
Keep `--rounds` explicit on both sides. Ordinary comparisons use their original evidence and retain their original digests.

```sh
python3 "$tool" reader "$out/reader.pyz"
(
  cd "$out"
  phases=d01679af1bfe9292ae9baa38da6c997e49d18db793b4e708a5f55a3a29e90266
  inputs=e9089f1bfaf74a9f7b733e16851c936c8babcbe8ebb173f4688da9dcf17cd0af
  python3 -I -S reader.pyz fork --rounds --evidence phases.loop "$phases" --branch fork.json --html copy.html
  cmp index.html copy.html
  python3 -I -S reader.pyz paths factory.loop --rounds --evidence inputs.loop "$inputs" \
    --intent change.json --protect inputs --branch fork.json --html combined.html \
    --expect 90a4344685a65e18822237b366b06af2806aaca8377a889452ab07591aefb74d
)
```

The combined review retains 12 blocked questions. A worker exception cannot restore the earlier conversation.
Add `--check` to reject the combined proposal on that basis.
To recheck either projection from source, use its checkout command with `--evidence FILE SHA256` and `--rev 73efcaffb19e9e7c4bdada73914ec6077f4510e9`.

## Check the dependency behind a change

The [launch adapter](phase_replay.py) assigns a vertex to every start, continuation and worker.
A continuation requires the previous session context and its returned result.
A domain start requires its predecessor and its setup receipts, including receipts from other generations.
The [combined worker comparison](path_graph.py) extends those same edges with prerequisite and prepared input evidence.
The two views still have different coverage for unowned workers.

At a join, the earlier session context takes precedence over the generation and the generation over the list of tasks.
Within the task list, the first affected receipt wins.
The [graph](../../../engine/src/dependencies.rs) records both the source and the first affected session leg.
Changing a job requested before that leg and changing only the later publication are distinct edits.
The [regression tests](../test_loop_phases.py) cover both, an earlier setup on a later-sorting case and launch records that try to supply their own review outcomes.

## What the reconstruction assumes

* **One reviewed cohort.** The [importer](round_capture.py) starts with the ordinary [phase inputs](fork_capture.py).
  It matches declared slots, membership, revision pair, effective client and model, run, generation and tool revision.
  It checks the plan and outcome seal. The seal omits effective runs and charges, so the importer pins the whole result file too.
  The portable reader checks the complete projection against its own reference digest. Repeating the Git import requires the checkout.
* **A conditional request.** Four reviewed sets of factory sources bind the member settings, reject a different launch and fix the historical setup client.
  The importer checks these sources at the recorded admission line, tool revision and parent of the start commit.
  The recorded queue addition must agree on the fields it carries. A repeated addition or changed setting rules out inference.
  The queue transition must reproduce the run binding, controller acknowledgement and completed start step.
  A controller record alone cannot supply missing settings. The reconstruction also has to reproduce all 52 separate intake controls.
  No inference authenticates an invocation, prompt, reply or conversation.
* **Historical inputs.** Check the plan and frozen brief at the parent of the unique start commit.
  A plan there is a reconstruction. A domain also needs the exact handoff bound by its immutable start and the collected task receipts.
  Three handoffs have matching bytes only later. Unowned setup passes count only where the task and cited result agree and the exact pass is already present at both the admission line and the start parent.
* **One shared session.** The reader follows one linear Git history of starts, job continuations and finishes.
  It checks queue order, session identity by digest and reported leg counts. A changed input cuts later context, including returns to earlier runs.
  A job is charged to its latest possible submitting leg using the first subsequent start or return whose parent already contains the matching job specification or sealed attempt.
  At each return exactly one new result of that run is present. The [dependency graph](path_graph.py) requires that result and the previous session context.
  The final qualified observation must match the one at finish and differ from the version seen just before the last leg.
  This is a conservative requirement on carrying the publication forward. Git ordering cannot establish who authored it or what a client read.
* **Prices.** Original round amounts use reported US dollars per run, stored as integer millionths. The separate transfer study reports cents.
  Counts include whole affected phases even if only the last leg is open. Reservations and unknown future costs stay outside both sums.

[Measured coverage and limitations](../../loops/getintheloop-north-star-results.md#when-a-shared-session-resumes)
