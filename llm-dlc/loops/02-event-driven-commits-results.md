# Event-driven commits and trace publication

## Starting point

The integration workspace and the local tracking ref for `origin/develop` both named `d3fee0b1f1af691ae63b45db3e21a099751fea9b`. Its tree was `66af19c7661e8eaf6517763179106ebfffef6f71`. The reviewed design baseline was `90ae2dab96277848ca42907f742e086f56d38a43`. Both supplied copies of the brief had SHA-256 `2572da4ea77c91bc086bc2b130a21d3edc26a8c9e890e44d6ee26a0eb9886d34`.

| Existing owner at kickoff | Observed behavior and work to carry forward |
|---|---|
| Commit and landing | `sync_commands/commit.py` freezes private and default workspace changes, acknowledges scoped paths, records the running session and checks the resulting checkout. `landing.py` moves or merges the shared working-copy parent and runs projections under the writer and collector locks. The queue, collector, finding allocator and review candidate writer use the scoped commit command. The post-tool hook can also describe a commit. |
| Capture and custody | The precursor separated verified byte identities from findings. The archive fsyncs ordinary trace objects and intake records before journaling them. The current bulk sealing interface can skip a failure. Admission needs a required receipt for each newly bound digest. |
| Publication | Checkpoint already checks outgoing objects, merge ancestry, target-revision decisions and remote leases. Promotion already freezes its range, verifies original and public dispositions, and atomically advances main with its annotated tag. The rehearsal uses a bare remote and separate private archive and CDN. |
| Proof reviews and monitoring | The landed precursor supplies frozen-input review preparation, operational source identities and persisted alert deduplication. Its search job `20261209-132823-verify-the-runner-search-tool-in-isolate` passed. This is a prior receipt. |
| Run handover | Existing queue authorization, budgets, stop decisions and named finishes remain authoritative. The existing ordinary poll can land and admit work when invoked. |

`git diff --name-status 90ae2dab9627 d3fee0b1 -- llm-dlc/tools` identified 31 changed tool files. The changes include the archive, scanner, redaction rules, queue, project review preparation and attention accounting. The baseline versions of `landing.py`, `single_run.py`, `checkpoint.py`, `promotion.py`, `trace_uploader.py` and `sync_commands/commit.py` were unchanged.

`python3 verification/experiments/run-operations-recovery/rehearse.py` passed 19 focused tests in 22.686 seconds at the kickoff tree. It matched the expected zero false wait alarms, one alert per fresh blockage, zero repeat alerts after restart and zero replacement proof executions for both review cases. `python3 llm-dlc/tools/test_performance.py WorkspaceBytes.test_a_policy_change_reuses_verified_workspace_bytes_and_checks_its_own_literal` passed. `python3 llm-dlc/tools/sync.py perf 10 commit` reported prior host commit wall times from 31.2 to 1,983.5 seconds. `python3 llm-dlc/tools/landing_timing.py` found no landing timing record in this domain checkout. [Precursor receipts and fixture identities](../../verification/experiments/run-operations-recovery/handoff.md)

## First decision and controls

Use a private Git ref for the canonical tip. Pin immutable attempts and record the once-only outcome with the same Git ref transaction that advances the tip and its journal. Reconcile that journal into a disposable SQLite event index. The first controls are competing attempts against the same base, retries after a lost acknowledgement, loss of the producer workspace and recovery across the Git-to-SQLite boundary. Exercise them before extending the workers. The first new jobs, if needed, belong to the integrated rehearsal. No new verification job was submitted at kickoff.

The domain session owns this implementation and its technical evaluation. Brief 03 owns its separate independent readback on real proof-workflow workspaces. Enabling independent polling on the live host, decisions on historical republication and the editorial disposition of the 61 prior review candidates belong to the operator.

## Recovering local acceptance

Five focused controls passed in 2.746 seconds with `python3 llm-dlc/tools/test_commit_writer.py -v`. Two candidates raced from one base. One was accepted and the other received the winning SHA in a stale receipt. The stale change rebased and landed once. A new authority instance reopened a lost acknowledgement, and a blank SQLite database reconstructed three descriptors and six consumer deliveries. The local archive reproduced the original uncompressed bytes after the producer's copy was removed. Lowering available custody headroom kept the line at its baseline and the original attempt succeeded after the space became available.

Worker verification job `20261209-160446-recover-canonical-landings-and-verified-05d064949a04` runs the five controls from the committed source. Next connect the normal commit and watcher landing entry points, refresh the integration working copy from the authoritative receipt and exercise two landings while the public uploader is stopped.
