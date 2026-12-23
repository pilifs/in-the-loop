# Workflow replay

Run `python3 verification/replay/replay_workflows.py` from the repository. To check another revision with precisely the same driver, corpus and expected observations, pass `--checkout /path/to/checkout`. A mismatch prints a unified diff and exits 1. Use `--observed` to inspect a candidate’s full observations. Changing the golden file is a reviewed behavior change.

Use `--verify-sources` to check the captured events, declaration, commit message and manifest fields against Git history. The reference is commit `85ea1051ae3a085a0006607f8e828bfc9debd134`. The numbered events in `workflow-corpus.json` come from its committed `llm-dlc/loops/queue.jsonl`. The journal does not hold complete historical queue snapshots. Each case supplies a complete `before` object in the durable queue format. This corpus reconstructs the relevant entries, time and caller, then exercises the actual queue command. Every historical event field must match. The golden response also checks newer log fields, full queue state and journal after each command, both output streams, exit status and requested commits. Retries and refusals run against the state left by the previous command.

The run-start scenario uses the name, session and time of a recorded admission, with a synthetic prompt and a stand-in process launcher. The run case also refuses a switch to a different client on restart. The trace case uses the reference commit’s actual description and a projection of its manifests. A synthetic transcript goes through the real sync and its incremental retry. Both manifests and the digest of the decompressed stored bytes are compared. The other sync cases use synthetic input, including a blocked stamp and a failed check after commit. They compare command behavior and the recorded calls to external writers. Timing, OS locks, private cache bytes and remote durability are outside this corpus. The commit, checkpoint, promotion, redaction and run suites cover those contracts separately.

The driver starts one network-isolated Bubblewrap process for the entire corpus. It mounts the source directories read-only and supplies a disposable home and working tree. It requires Linux, Bubblewrap, Python 3 and jj. No live queue or archive is mounted. To add a case, identify the source revision and record, reconstruct only the inputs the command reads, and inspect the additional observations on the reference checkout before accepting them.

### A watcher stops between launch and the queue write

Run the setup recovery experiment by itself with the same isolated worker.

```sh
python3 verification/replay/replay_workflows.py --recovery
```

The first two rows show the old behavior from the pinned replay. A watcher recovered the run name and completed start step, yet the brief still said `queued`. Once the loop stopped, `move` let another brief pass it. The remaining rows come from the checkout under test. Use `--checkout PATH` to compare another checkout against the same control, or add `--observed` to inspect the full observations.

All five cases use the ordinary brief added on journal line 2 and the setup start on line 4. These supply the brief, run name, time and session. The prompt, launcher and PID liveness are stand-ins. Four cases inject process death with `os._exit` inside a child running the real `brief_queue.py next`.

| Case | Where the watcher stops | What the next watcher must see |
|---|---|---|
| uninterrupted | No interruption | The setup start in the recorded control |
| running, stopped | After the controller saves its PID and before the queue state write | The same start, whether the loop is still running or has stopped |
| saved | After the durable state write and before the journal files are delivered | The same start, recovered from the prepared queue intent |
| unconfirmed | The launcher receives the request but never returns its PID | A problem at `setup-start` on both polls, with no start event or completed step |

The first two watcher polls after each acknowledged launch must agree with the uninterrupted setup on phase, run, completed steps, settings, session index and journal projection, including the complete start record. Every case must leave one launch request and one leg. Moving the brief past another after the loop stops must be refused. The full corpus checks these same invariants. This experiment exercises local queue recovery. It does not dispatch a model, classify a real controller exit or exercise writer replication.

Version 1 of the queue has an explicit version, a single session-history record, typed holds and durable transition events. The original golden observations remain pinned. The version-1 list view also shows the effective setup client alongside the model and effort, with the previous provider as its default. The version-1 fixture records just the intentional differences in the queue state, command output and journal. Since 2026-12-07 it also records that a queue command's commit names the log's folder (`llm-dlc/loops/queue-journal`, a file a line) where it named `llm-dlc/loops/queue.jsonl`; the events and states are unchanged, and the driver reads the journal through `queue_state.journal_lines`. Audit transaction identifiers and timestamps use a fixed clock and sequence inside the disposable worker. Use the read-only queue_history.py tool with a matching journal, snapshot and checkout to compare historical observations. Its result lists inferred landings, separate committed finish records, historical exceptions and unexplained differences.

On 2026-12-22 families, rounds and the assembly line were removed ([retired workflows](../../llm-dlc/retired.md#families-and-rounds)). The three cases that exercised them left the corpus: a staged round, an admission wave and its refused landing. In the other cases an entry no longer carries `family` or `workflow`, a start no longer carries `family` or `turn`, and three messages are worded anew. Every status, state, journal event and session is as recorded before.

Version 1 expects Claude Opus 5.6 as the default setup model since 2026-12-21, when the user moved the Opus role from 5.5. The original baseline still records 5.5.
Since 2026-12-23 it expects a run to wait 45 minutes for the watcher’s answer, where the baseline records 15, because one
watcher can have several runs.

### Check the first difference

The checkout reader runs the same driver through `simulate`. Choose a private output folder under `~/.cache/in-the-loop/` for `$out`.
It needs Linux, Bubblewrap and jj. The worker runs a fixed corpus with a disposable home and no network.
Use the trusted driver's own `--checkout PATH` option to compare another source tree.
Only the isolated worker imports the candidate. Its running queue module reports the format that selects the golden projection.
The driver rejects unknown formats.

```sh
python3 llm-dlc/tools/loop.py simulate --workflows --json > "$out/workflow.json"
pin=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["reportSha256"])' < "$out/workflow.json")
ITL_ENGINE=python python3 verification/replay/replay_workflows.py --expect "$pin"
python3 llm-dlc/tools/loop.py simulate --workflows --recovery
```

The receipt binds the driver, stand-in, source corpus, applicable goldens, format and experiment selection.
The comparison orders independent cases by name, preserving command order and the order of the interruption, both polls and attempted move within a case.
A sequence or a recovery case has a header so an empty case still counts. Other cases each contribute one observation.
The [shared reader](../../llm-dlc/tools/loop_review/corpus.py) commits to exact JSON types and field presence.
Both roots include an initial commitment to the experiment. The `common` count excludes that header.
The [first difference](../../engine/README.md#verify-the-first-difference) names the next observation on each side and carries the two paths needed to check the entire preceding prefix.
An equal result has two empty openings. The report digest covers canonical JSON without its own `reportSha256` field.

The approved recovery behavior derives from the recorded start, the original uninterrupted projection and the queue defaults in the reviewed list response.
After a successful comparison, `beforeRepair` also compares the old broken running and stopped cases with the current observations restricted to their old fields.
Both should diverge at the first poll. The unconfirmed case must retain its unresolved state across both polls.

This is a local comparison. It makes no claim about the identity of a candidate checkout or remote execution.
Keep the file private. Names and hashes can reveal information about small inputs.
A recipient needs independently trusted roots and experiment identity, or a fresh replay with the trusted driver.
