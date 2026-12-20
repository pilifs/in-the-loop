# Watch a local factory

[Start with a session](../engine/cli/README.md#reopen-a-session) to try recording, file handoffs and bounded commit links without the factory.
The next example needs a trusted checkout, Linux, Git, Rust 1.89+, Python with the repository's dependencies including cryptography, and no service.
It creates its own Git repository, agent state, runner, writer and local release destination. Keep the whole directory private.

```sh
export TMPDIR="$HOME/.cache/in-the-loop"
mkdir -p "$TMPDIR"
lab=$(mktemp -d)
cargo build --locked --manifest-path engine/Cargo.toml -p itl
itl="$PWD/engine/target/debug/itl"
python3 -I llm-dlc/tools/event_demo.py --itl "$itl" --keep "$lab/run"
copy=$(find "$lab/run/copy" -mindepth 1 -maxdepth 1 -type d)
python3 llm-dlc/tools/factory_events.py --itl "$itl" show --offline "$copy"
python3 llm-dlc/tools/sync.py writer status --history "$copy" --itl "$itl" --consumer test-costs
```

Pick the invocation printed by the demonstration or the ID beside `ViewPublished`.
Repeat `show --offline "$copy"` with `--from ID`. Each line lists the observations it used.
A number orders arrivals in this journal. Source positions and times belong to the original records.
To revisit the local agent and its commit, run

```sh
(cd "$lab/run/project" && export XDG_STATE_HOME="$lab/run/state" && "$itl" show && "$itl" why HEAD~2)
```

The scripted client submits the same manifest twice. The runner counts registered claims once.
Each side of the historical comparison uses the original Java job, separate from that local count.
The writer accepts the retained report, then an automatic refresh records its request and outcome.
The example checks the resulting consumer progress and viewer invalidations against the writer,
deletes just the derived file and rebuilds it from the saved ITL snapshot without a writer.
A second import adds zero observations. A pending obligation stays pending.

## Connect another program

[Export the Python client and try the word count](../engine/python/events.md).
Use `append` for historical input. Only use `emit` for a new live observation in an explicitly configured application.
[The progress handler](tools/writer_events.py) subscribes to one version of a delivery snapshot.
The application chooses the destination. A consumer can be removed without losing the history.

For existing submissions set `ITL_EVENT_CLI` to an absolute trusted binary in the calling environment.
Optionally set `ITL_EVENT_REQUEST` to a logical request and `ITL_EVENT_INVOCATION` to its local start ID.
`ITL_EVENT_INPUT` can name another earlier observation. Keep references within this worktree.
Every actual submit call gets its own attempt. Previews do nothing.
An interrupted observer can lose attribution after the job file is durable. A diagnostic reports recording errors.
Do not resubmit solely to repair history. A receipt can recover the work and outcome, never an unobserved submitter.

For an existing writer copy, run `factory_events.py --itl "$itl" import-writer FOLDER` from a separate Git worktree
using the script's absolute path. Supply the [lab](../briefs/artifacts/getintheloop-events-north-star/lab/README.md)
format with ordered `events.json` and `deliveries.json` from the same cut.
Use trusted, complete, small scans of one writer. Save a private `itl snapshot` after import.
To try another retained comparison use `import-java ABSOLUTE_CASE_DIRECTORY` with a case in this checkout.
Try the revision directory under `verification/projects/fasterxml/jackson-core/1693` to see an open formal claim.
These adapters read existing records and never authorize a handler.

## Which part did the work?

| Family | Authoritative input and ITL fact | Consumer and demonstrated boundary |
|---|---|---|
| Merge | `merge_discovery.observe` → MergeObserved | Intake follows the observation ID. Local provider facts use retained revision IDs and fixture metadata. |
| Admission | Durable definition and `intake_delivery.journal` → BriefAdmitted | The claim selection references the reviewed definition and settings. Admission is simulated locally. No queue change. |
| Agent | Foreground invocation, receiving client, `agent_client` binding and `CaptureStore` → ContextSupplied, ClientAttempt, SessionCaptured | The job references the supplied context. The real adapter uses a scripted client. A sealed log ID stays private. |
| Jobs | `batch.submit`, `pipeline.py` and collector → BatchSubmitted, JobResolved, JobAdmitted, JobCollected | The submission and receipt views distinguish write, reuse and execution. A private runner executes a tiny build. |
| Registration and checks | `project_evidence`, plan revisions and worker outputs → ClaimRegistered, CheckerExecuted or WorkerOutput | The side view follows the registered claim and collector pins. Commons IO 879 reuses one retained job for three claims. |
| Qualification | `project_review.verify_target` and the retained review → ClaimReviewed | Follow a parent or fix independently. The adapter preserves separate JVM and formal results. No new prover runs. |
| Landing and review | Git, `Authority.admit`, receipt and projection handlers, `writer_reviews.accepted` → CommitLanded, SubmissionSatisfied, ViewPublished | The viewer distinguishes evidence availability and acceptance. A fixture evaluator and prepared manifest replace production admission and preparation. |
| Disclosure | `finding_decisions` and the rehearsal guard → FindingAssessed, DisclosureDecision, EvidenceDelivered | A separate synthetic assessment supplies one cleared summary and one pending item. Signed delivery goes only to a local file. No issue filing or human approval is inferred. |
| Projections | Writer observations and delivery state → DeliveriesObserved, Requested, Completed | Recorded writer status and the existing viewer invalidation function rebuild without the source database. No viewer is deployed. |

The opt-in path keeps scheduler policy, proof judgment, Git admission and disclosure authority with their original owners.
The historical status command no longer needs a checkout of the writer line, delivery leases or a reconstructed SQLite database.
A snapshot describes current delivery state at its cutoff. It cannot recover every earlier lease transition.
Automatic catch-up, unbounded imports, cross-worktree joins and operational cutover remain outside this path.
