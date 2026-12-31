# Review Java runs

What happened to the one assignment left on hold? Which measurements counted? What did the reviewer know when the work ended?

Run from the repository root on Linux with Python 3.11 or later. No Git history, watcher, private queue, proof tools or installed itl binary are needed.

```sh
java_runs=loops/java-formal-verification/runs/review.py
python3 "$java_runs" list
python3 "$java_runs" compare proof-backlog-sweep-2 proof-backlog-sweep-3
```

For an optional [private snapshot](../../README.md#browse-privately), use
`python3 "$java_runs" browse "$HOME/java-runs.html"`. Source links open local files that can change after export.

For a smaller copy, keep the `loops/` readers and the visible Java documents in their original relative layout.
Without the factory history tools or their supporting policy files, review still opens reports and compares the recorded sweeps.
It identifies reports by `report:NAME` and leaves out the queue associations.
For full attribution, retain the factory tools and their local data files, including `llm-dlc/site/policy.json`.

## Follow a result

Set `java_runs=loops/java-formal-verification/runs/review.py` at the repository root.

| Question | Try after `python3 "$java_runs"` |
|---|---|
| Which entries cite a particular report? | `list --source llm-dlc/loops/proof-backlog-sweep-2-results.md` |
| Which two commissions contributed to the same sweep report? | `compare proof-backlog-sweep proof-backlog-sweep-2` |
| Where did checker improvements fall short? | `show 18-jvmcontract-enhancements` |
| How did the team operate the loop before the queue? | `list --kind loop-operations` |
| Did returning from eight delegated rounds create nine independent runs? | `show in-the-loop-concurrency-proof-library --json` |
| What did the core product effort report? | `list --kind core-product` |
| Which entries have only setup work in preparation? | `list --kind preparation` |
| Which reports mention a particular PR in the excerpt? | `list 13083` |

Use the full SHA-256 from `show ID --json` with `list --source` to follow the same bytes after a move.
Check for the `report` role, the [attribution](#how-attribution-works) and each entry’s own admission.
A `candidate brief` is a lead only.

### Reopen a held assignment

```sh
python3 loops/java-formal-verification/runs/review.py compare proof-backlog-sweep-2 proof-backlog-sweep-3
python3 llm-dlc/tools/brief_queue.py report https://github.com/grpc/grpc-java/pull/13083 --revision b73115867acdc --assessment channel-termination-1
```

The first command checks the [sweep comparison](sweeps.py) offline. The second opens the later
[project review](../../../llm-dlc/project-proof.md#reopen-an-existing-review) in a full checkout.
Keep the assessment ID. An earlier test exercised a fixture. Check the later review’s
loaded classes, runtime origins and controls before attributing the shutdown behavior to the shipped code.

The first roster records a hold among fourteen assignments, without the revision pair.
The follow-up names its predecessor and revisits just that assignment.
It records three finite histories on each revision with publication pending.
The later review is compared by upstream URL, both commits, assessment, plan digest and the observed return for each question and side.
These are finite observations. The other thirteen assignments stayed outside the follow-up.
If the review disappears or changes, the rosters still tell their part of the story.
Other ID pairs show the two records side by side without inferring a verdict.

## How attribution works

The [catalog](java_runs.py) reads the visible files under the [historical Java folder](../../../llm-dlc/loops/).
A commissioning entry keeps its queue name as a local lookup key.
Use the SHA-256 of the exact admission occurrence in its sources to distinguish identities across snapshots.
The [links](links.json) associate exact report bytes with zero or more admission occurrences.
They also assign display categories independently of the original queue kind.
One report can appear under two commissions. A second report on an existing commission adds a source.
Renaming the only copy within `llm-dlc/loops/*-results.md` preserves attribution by digest.
A second copy in that set withdraws attribution for both. Changing a report, changing its
admission or withholding a required brief also removes the affected link.
Keep uncertain matches separate. A filename match earns a candidate link only.

- `report:NAME` locates an unattributed results page. Titles and excerpts come from the visible page, including a stopping point where available. Read the full page for qualifications.
- `file:NAME` locates other top-level Markdown, including setup, generation and shared instructions. These file keys are local navigation aids. Moving a file can change its key.
- An entry with no linked report can still have a brief, phase runs, a preparation or a recorded queue action. An admission or a reserved preparation alone establishes no launch.
- `list --json` gives counts for the visible file families, including round files, inputs and journal shards. It counts regular files separately from review records. Those counts do not certify completeness. The reader leaves earlier trace metrics, nested round contents, private receipts, costs and session reconstruction outside this view.

The launcher hands the adapter its [queue reader](queue_reader.py). Without one the reports and both sweeps stay readable, and the
notes say that queue attribution is missing. [Phase history](phase_history.py) uses the existing [ordered journal reader](../../../llm-dlc/tools/viewer_snapshot/watcher_history.py) and [lifecycle rules](../../../llm-dlc/tools/brief_lifecycle.py).
A frozen line has a one-based line number and its own byte digest. Each append must match its filename digest.
A malformed journal suppresses phase history while reports remain readable.
A missing file can leave a partial history. Entries require a unique visible admission and its public input.
The phase sources preserve transitions and repeated starts, including round returns.
Older starts can have a phase inferred by the existing lifecycle rule.
An observed transition alone does not establish a launch or a leg's cost.
Durable delivery observations are shown only for a matching admitted definition and phase.
Queue observations, delivery and author statements can disagree or arrive at different times.

## Check a historical import

`python3 loops/java-formal-verification/runs/check_history.py` requires the full December 17 inputs.
It checks the first 2,546 ordered occurrences against a digest from `3f44923fa45afd336d937d93c4edbd50bfdeabd1`.
The control compares 285 admissions and a digest of 282 phase identities with their start and return counts.
The 182 start records include 21 returns. A further 121 phase names are visible through transitions alone.
The check also requires the selected report links and the complete sweep comparison.
Ordinary review has no historical minimum. Use the [small fixtures](test_java_runs.py) for missing inputs and the [comparison tests](test_sweeps.py) for changes to a single observation.
