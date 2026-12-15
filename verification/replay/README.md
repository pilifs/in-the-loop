# Workflow replay

Run `python3 verification/replay/replay_workflows.py` from the repository. To check another revision with precisely the same driver, corpus and expected observations, pass `--checkout /path/to/checkout`. A mismatch prints a unified diff and exits 1. Use `--observed` to inspect a candidate’s full observations. Changing the golden file is a reviewed behavior change.

Use `--verify-sources` to check the captured events, declaration, commit message and manifest fields against Git history. The reference is commit `85ea1051ae3a085a0006607f8e828bfc9debd134`. The numbered events in `workflow-corpus.json` come from its committed `llm-dlc/loops/queue.jsonl`. The journal does not hold complete historical queue snapshots. Each case supplies a complete `before` object in the durable queue format. This corpus reconstructs the relevant entries, time and caller, then exercises the actual queue command. Every historical event field must match. The golden response also checks newer log fields, full queue state and journal after each command, both output streams, exit status, staged declarations and requested commits. Retries and refusals run against the state left by the previous command.

The concurrency library's first round uses its original declaration. The run-start scenario uses the name, session and time of a recorded admission, with a synthetic prompt and a stand-in process launcher. The dispatcher runs its existing controlled-clock wave through generation, setup, domain and landing. A second wave reconstructs the recorded stage and entry of a refused landing, takes a snapshot at the refusal, then retries after a stand-in repair. The run case also refuses a switch to a different client on restart. The trace case uses the reference commit’s actual description and a projection of its manifests. A synthetic transcript goes through the real sync and its incremental retry. Both manifests and the digest of the decompressed stored bytes are compared. The other sync cases use synthetic input, including a blocked stamp and a failed check after commit. They compare command behavior and the recorded calls to external writers. Timing, OS locks, private cache bytes and remote durability are outside this corpus. The commit, checkpoint, promotion, redaction, run and dispatcher suites cover those contracts separately.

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

The version-1 admission wave and both states of the refused landing expect five concurrent download slots since `cd5c88a457`. The original baseline still records two.
