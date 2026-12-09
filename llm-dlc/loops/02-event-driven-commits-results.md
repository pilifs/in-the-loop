# Event-driven commits and trace publication

## Acceptance

The local writer passed the two-commit outage, competing watcher, crash, cold restore and release rehearsals.
The final changed-path run passed 2,290 tests across 116 suites with zero skips. The worker verified 30 fault
controls and nine reader and compatibility cases. The normal host cutover and independent live polling remain
operator decisions. Brief 03 owns independent readback in real proof-workflow workspaces.

The final product change is `rmwsklkzspkp`. Its checked Git revision with recorded session trailers is
`a2b37830f2aef28ac83d2b48b3ab784b8fd9e8a8`. Its product files match the reader job's measured source
`0876df75958d6fea090de97b24d529d4e3f2a004`. The handover below gives the submission key, receipt lookup,
restart and rollback commands. [Final fault receipt](../../verification/experiments/event-driven-commits/final-receipt.json) · [Historical reader comparison](../../verification/experiments/event-driven-commits/reader-parity.json)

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

The collector returned a pass in 2.4 seconds at 51.9 MiB for the five authority controls. The measured job source is `b528be61f25b`. The trace-aware commit finished at `3a6fa57d96a1024b767abcd23c6a56ef99dd9427`.

## Two landings during an outage

`python3 verification/experiments/event-driven-commits/rehearse.py` exercised the normal scoped commit, watcher landing, checkpoint and release. Two independent producers kept their unrelated edits. The first producer was removed after its landing. Both original redacted snapshots were then restored from local custody. The bare remote's develop reached the second commit while main and its annotated tag subsequently selected the first. The CDN served exactly the first cut's 102 verified bytes. The second cut held 103 bytes and awaited its own authorization.

The first local execution that passed the full gate control recorded default run `a781bc8610e04b30ac00107eae9a10d5`, two passing targets on tree `20312cfadce90866a7aa8239dc6f313880bc2da9`. It ran the repository's ordinary test runner on the fixture's entire Rust and Python inventory. The negative control withheld coverage, observed release refuse, and read main and the tag again before the positive run. Preparation took 0.428 and 0.421 seconds and the watcher landings took 0.335 and 0.362 seconds. The functional tests used local stand-ins for every destination.

Worker verification job `20261209-162014-rehearse-two-watcher-landings-during-a-p-498a5365cdc2` returns the pinned implementation's two commit IDs, custody occurrences, descriptor IDs, released-byte readback and test receipt. Job `20261209-162021-exercise-the-stock-release-rehearsal-for-c03d7340f09c` runs the stock rehearsal at base `df5608fce6f3e1f713b77aaa2b7fa5dae2e1dc30` and candidate `3a6fa57d96a1024b767abcd23c6a56ef99dd9427`. Next add segmented capture, conditional delivery and generation-fenced continuations on the demonstrated writer.

Both jobs passed from `dc4a2b7ff27824f698905aa53d97c77adca8bb17`. The collector at `d9816b9c23ae45a384d2bbf9491017c8d6392eb6` verified their outputs. The outage took 3.8 seconds with 120.4 MiB peak. Main and its tag selected `de3422e8f11a` and develop selected `3f4dcbd4dc38`. Covering run `f3ca79d6f6e843119d599b866cf659fc` passed the complete fixture suite. The stock rehearsal took 57.0 seconds with 4.4 GiB peak and all five outside checks passed. Its stock test exception is separate from the exercised positive gate. [Outage receipt](../../verification/experiments/event-driven-commits/outage-receipt.json) · [Stock receipt](../../verification/experiments/event-driven-commits/stock-receipt.json)

The five capture controls cover partial Unicode records, stateful providers, private or unreviewed input, rotation, altered bytes and an approved correction. The three-record correction rescanned one record. Restoring the old cut and scanning the corrected representation with full audit produced the expected bytes. The outage rehearsal also completed with segmented custody and independent private transfer. Next fence conditional public transfers and review generations, then integrate the run controller and its cutover controls.

## Publication deliveries

Three remote-effect controls passed in 6.614 seconds. A transfer whose acknowledgement was lost produced one PUT
across two workers. An integrity mismatch preserved the other bytes at the key. A withdrawal during transfer
removed the object and verified the purge. A later checkpoint that already contained an earlier selection
reported the individual transition as unconfirmed. The combined outage and real fixture promotion gate passed
with covering run `f6bd9dd1ea674f66a56b5b5006647631`. The independent worker job for the capture and remote-effect
controls is `20261209-164432-check-segmented-capture-and-fenced-publi-0c7899789221`. The next slice binds review
preparation and conditional visibility to the original collector input, then fences queue and agent generations.

The collector passed all eight capture and remote-effect controls at source `96b9c2315220`, in 5.0 seconds
at 78.3 MiB peak. The tests verified remote bytes through the stand-in CDN and forced the withdrawal race.

## Review publication and run recovery

The original JUnit job `20261208-181053-pr-junit-framework-6-review-e8fa692f` rendered 42 files after the
injected renderer error. Its receipt SHA-256 was `750b93a9578d7d368ab9fb8154ec7e088b36c024a7b8fec485875c26f46b8749`.
The Resilience4j job `20261208-181125-pr-resilience4j-2506-review-b556d961` retained receipt
`b27ac82362bea88872be785c418699b6b95952f8461ef5b270c98c5b57cca5d2`. Its contradictory X4.7 observations
stopped publication. The existing derived evidence preserved the open fix side. Both replays used the original jobs.

The focused run, review and recovery suites passed 4, 2 and 2 tests respectively. They reopened a lost launch
acknowledgement, checked the exact Pulsar parent opened by jj, interrupted review publication on both sides
of the canonical transaction, and killed real child processes at three authority and event boundaries.
The restored host retained its stopped queue and uncertain reservation. The Jackson worker originated one
ordinary handover when armed. The watcher-only trigger requested attention once. Competing synthetic
classifications retained the independent decisions and surfaced the incompatible update.

Integrated verification job `20261209-172537-exercise-integrated-writer-recovery-and-6addaf6a9081` runs
`python3 verification/experiments/event-driven-commits/rehearse.py --all`. Migration inventory job
`20261209-172544-compare-the-pinned-writer-migration-inve-508ebfe8b99a` compares the reviewed and kickoff SHAs.
The next decision is to qualify the switch from the old writer at a paused baseline, restore pending work on
an empty host, and evaluate both worker receipts before recommending a live cutover.

At source `1af1cd29f797ae07969a5645152d3d46b5eb6c32`, the shadow job passed in 8.4 seconds at 279.6 MiB.
It counted 5,998 commits, 998 manifests, 8,731 bindings and 998 metrics files. All 7,978 reachable distinct
trailer bindings were present. Of the dispositions, 1,407 had verified publication evidence, 24 were withdrawn
and 7,300 were pending. Of the pending bindings, 5,583 carried only a historical locator. Publication receipts
or tags supplied 154 links absent from the manifests. The selected range included 144 commits, five merges,
42 jobs and 209 trace snapshots. All 204 queue entries were inspected and this observation found zero pending
source choices. The output matched the collector's declared 1,387 bytes and SHA-256
`3dfb9bbde28bae6478f440392dfb970b62279d15b0866b6becd528dfbb58c503`. [Shadow receipt](../../verification/experiments/event-driven-commits/shadow-receipt.json)

The integrated attempt exhausted its 3 GiB ceiling after 31.7 seconds and produced no functional receipt.
Job `20261209-173216-exercise-integrated-writer-recovery-and` repeats the same source and command with a
9 GiB limit. Continue qualifying cutover and existing authorization while it runs.

The same-source retry passed in 39.3 seconds at 3.5 GiB peak. The collector at
`70c14b538419ac758c9c01ec8295fb1701df664c` returned 4,736 bytes with SHA-256
`25f3c50bf420b5f835e39885ed2d303d3832d6527a615db3418e41f51952f94d`. Its 22 fault controls passed.
The reported intervention window covers one completed case with identified telemetry. The two feeds agreed
on one manual handover, one user wakeup, zero permission denials and five calls without a verdict. Coverage
outside that window is unknown. Replaying the events caused zero external actions. The two product landings
took 0.241 and 0.234 seconds. The two preparations took 0.258 and 0.260 seconds and verified private transfer
took 0.030 seconds. [Functional receipt](../../verification/experiments/event-driven-commits/functional-receipt.json)

## Cutover, historical evidence and independent acceptance

The public cutover command installed a paused baseline in a disposable jj repository. Repeating it recovered
the same import. The next checkout opened the retained brief even after its source changed. The test observed
one historical blocker, zero imported deliveries and watcher-only polling. A later incompatible activation
left the line paused. Another test restored both accepted cuts and the unresolved launch on an empty host.
The site test read the promoted inventory from a fresh Git clone, then refused a stale and a broken refresh.
Two normal watcher landings raced while a passive observer was present. One lost the compare-and-swap,
retried on the winning tip and recovered its own receipt. The second producer used a non-colocated jj workspace.

The first committed Antigravity session identifies its client as `agy`, started at 2026-12-08 02:21:14 UTC.
Its first commit-bound representation was `95f9dba43041bc6d49b32aa9c4fbb9d89e6d3c7eb18bd295264fd0dc64eba573`.
The five committed log identities have no matching public disposition in the host's publication facts or tags.
Automatic approval review reserved the restricted source occurrence lookup for the watcher. That watcher must
review the original with `artifacts.py analyze` and record the historical format decision. The synthetic nested
provider control and its fail-closed unknown-format sibling ran here. The operator also owns historical
republication, the 61 editorial classifications and the decision to arm independent live polling. Brief 03
requires an independent evaluator to repeat readback in real proof-workflow workspaces.
[Antigravity manifest](../traces/8ade5155-b8d0-4bd6-adb8-5d77a38a8de3/manifest.json)

Job `20261209-174725-qualify-the-writer-cutover-correction-an-ec5336e6b147` exercises the final public
paths, checks corrected bytes and purge, and compares promotion membership and historical metrics at the pinned
baseline. The next decision is to inspect its two outputs and the complete changed-path test selection, then
hand the compatible writer revision to brief 03 with the operator's live authority still explicit.

## Reproduction and handover

Run from the repository root. The heavyweight functional and historical-reader exercises are verification
jobs on the proof host. Each job specification records its executable command and required output.

```bash
python3 llm-dlc/tools/sync.py perf 10 commit
python3 llm-dlc/tools/landing_timing.py
python3 llm-dlc/tools/test_performance.py WorkspaceBytes.test_a_policy_change_reuses_verified_workspace_bytes_and_checks_its_own_literal
python3 lib/tools/test_costs.py run --changed --from d3fee0b1f1af691ae63b45db3e21a099751fea9b --python-jobs 5
python3 llm-dlc/tools/sync.py release rehearse --base df5608fce6f3e1f713b77aaa2b7fa5dae2e1dc30 --rev 3a6fa57d96a1024b767abcd23c6a56ef99dd9427 --keep
python3 verification/experiments/event-driven-commits/rehearse.py --all
```

For briefs 04, 06 and 07, choose one logical submission key per upstream change and route each immutable
attempt through `sync.py writer submit --submission KEY --expected OLD --rev CANDIDATE --only PATH`.
A stale receipt gives the observed tip. Rebase and validate a new attempt under the same key. A recorded
attempt can await custody. `writer receipt KEY` identifies the accepted SHA or outstanding attempts. A
private proof phase uses its watcher's scoped landing. Query the exact review or transfer with `writer status
--command ID`. A completed proof job and a visible review have separate receipts.

| Synchronous caller | Inputs and scope | Required invariant |
| --- | --- | --- |
| Producer capture | One registered provider stream and its subagents, through the last complete normalized record. Stateful adapters replay their own source prefix. The approved correction in the focused control rescanned one of three records and hashed the resulting prefix. | Every immutable digest covers the exact concatenated redacted JSONL. An incomplete provider event stays private. |
| Local submission | One immutable candidate, its new ancestry and exposed objects, the selected paths, manifests of newly named sessions and locally verified cuts. The two outage cuts were 102 and 103 bytes. | The candidate passes exposure and scope checks and every new binding survives workspace loss. |
| Canonical writer | Expected and observed SHA, control generation, descriptor, acceptance key and Git ref transaction. | Exactly one successful transition can consume the expected tip. |
| Watcher checkout refresh | Current working-copy parents and dirty names versus the paths changed since the previous parent. | Preserve edits belonging to other people and report an overlapping view separately. |
| Run authorization | One selected parent and delta, member, predecessor receipt, operator controls and existing budget reservation. | Qualify the exact workspace before one paid launch. An uncertain response retains its reservation. |
| Manual checkpoint or promotion | One selected remote transition. The shadow range had 144 commits, five merges, 209 trace snapshots and 42 jobs. A required default run covers the selected tree. | The observed ref, test coverage, inventory, evidence and annotated tag support the promised receipt. The queued forms return the command ID before execution. |
| Cutover and backup | One integration baseline, legacy writer locks and queue stamp, or a paused ref bundle, private database, local cuts and prepared commands. | A restart or compatible rollback resumes the same accepted lineage and pending obligations. |

The cold-host control also restored the original continuation text and reconciled a previously started
controller from another boot to `launch_unknown`. The rejected-checkpoint control used a rejecting hook
on the disposable bare remote. Its develop ref held, another local change landed, the stopped poll made zero
mutations, and the original selected checkpoint succeeded after the hook was removed. The production watcher
persisted three distinct action occurrences through the precursor's wait, stuck-sibling and recovery sequence.

Job `20261209-175650-verify-restored-run-custody-and-final-wr-5b426d709cc3` runs the final fault suite with
these controls and first-readback timing. The next decision is to reconcile its measured output, the reader
parity receipt and the changed-path verdict before closing the implementation.

Both steps of the cutover job passed in 58.5 seconds at 3.5 GiB. Its source was
`a4f23667f4d53f45228f7e8fa8841c3cb3c8137e`. The collector at `246304951f58a6470454ee04b19dc548cfc69119`
returned the declared 5,942-byte functional output and 1,996-byte reader comparison. The existing metrics reader
and the pinned reader matched for all 998 sessions, and the promotion inventory contained exactly the commits
independently enumerated by Git. The 28 controls included a corrected 124-byte cut. Local qualification took
5.3 ms after normalization and remote readback took a further 99.2 ms. The old address retained its identity,
the successor required one PUT, and both addresses were purged. The two writer lock sections took 11 and 9 ms.
[Cutover receipt](../../verification/experiments/event-driven-commits/acceptance-receipt.json) · [Reader parity](../../verification/experiments/event-driven-commits/reader-parity.json)

## Final fault controls

The final recovery job passed all 30 controls in its integrated rehearsal. The complete job took 47.1 seconds
and peaked at 3.5 GiB. Its source was `5f27f9a9643c0260234ad80ac98bce92cb5b2854`. The collector at
`1f453dca9aee1908a0916b980b2194c6c20ce29b` retained the raw job receipt with SHA-256
`f40a0a7a196f6221f15c0ccc79e6c527419ed42fc8f54cb5320d98254c00b3ec`. The 5,942-byte declared output
matched `1d338ab0703094cf20ba42fc770bbe1a4661105d35c8d849bb1c9593bc32b84f`. The first submission's
descriptor was `9c188c5b2eae816bdb683d78209f3923efc4b7e6`. Independent Git readback placed main and
its tag at `3af13b8f5d4d`, and develop at `f724bfb9199c`. The positive gate used covering run
`2641ac7637b740659dc65f1953abb0ff`. Both original proof reviews were replayed, with zero proof-job minutes
repeated for presentation. [Final fault receipt](../../verification/experiments/event-driven-commits/final-receipt.json)

Changed-path run `77d302f0bd38485da0f9118bb2d8ea9a` passed 113 of 116 suites. The remaining cases exposed
two compatibility issues. An older trace caller supplied its own revision reader without a Git working tree,
and an export hook had no repository service. The fixes keep both entry points usable while real Git clones and
initialized writers use the verified reader. Job `20261209-180936-verify-explicit-writer-cursors-and-compa-e1ad7c3cc5f8`
checks the operator's cursor and parent-selection commands and those compatibility paths. The next decision is
to compare its verdict with the full corrected changed-path run and record the final handover.

The reader job passed in 4.6 seconds at 71.1 MiB peak. Its step promised nine tests and reported nine
executed, zero failed, zero errors and zero skipped. Collector `97e790d07420eca03c20b80d64e9e472ed8a9bea`
retained the receipt with SHA-256 `5c558583a225e100e70d4637cf92a5d9dbd6cafeab086c5fa0e57ba59826a04f`.
Changed-path run `ab96f9f7e44c4017a9ad78c8e0f8e2fc` then passed all 116 selected suites and all 2,290
executed tests. The runner verified that the tested inputs remained covered between its start and end trees.
The named scanner-policy test passed separately. Of this brief's ten queued jobs, nine passed and the
superseded 3 GiB attempt remains recorded as out of memory. All ten have terminal receipts.

### Revisions for the independent evaluator

| jj change | Slice | Verification |
| --- | --- | --- |
| `uumyyszqltty` | Pin the kickoff and incident inputs | 19 precursor tests and the scanner-policy control |
| `lroulooszprs` | Admit immutable candidates and reconstruct their receipts | Five writer controls including same-base competition and disk exhaustion |
| `uokqtvrsrrws` | Route ordinary scoped commits and watcher landings through the writer | Two-commit outage, independent ref and byte checks, stock release rehearsal |
| `mzlrkoopqvxr` | Seal normalized provider segments and immutable cuts | Five capture controls, including partial records, rotation and bounded correction |
| `mpurkwqrlqtm` | Freeze checkpoint and promotion intents and fence public transfers | Three remote-effect controls plus five capture controls on the worker |
| `mllvsxymynrr` | Publish whole proof reviews and recover run continuations | JUnit and Resilience4j original evidence, Pulsar parent selection, Jackson polling and process-crash controls |
| `mnoltsllslpw` | Retain the shadow inventory and the larger-budget retry | Verified collector digest and same-source 22-control functional receipt |
| `quzpwxkwmzzs` | Install the paused cutover, restore evidence and serve tag-based views | 28 controls and reader parity across 998 sessions |
| `mkmlxxnutorw` | Preserve pending controller inputs and reconcile stale process identity | 30 controls and positive and negative promotion gates |
| `rmwsklkzspkp` | Expose consumer cursors and preserve the existing hook and trace readers | Nine independently executed checks and the corrected changed-path run |

The old integration host had 117 historical landing attempts on record when inspected. Its longest writer
section was 1,198.414 seconds. The final two disposable workload sections took 9 and 10 milliseconds.
The recorded repository workloads differ in size and scope.

### Decisions before publication

The repository check reported zero errors and seven warnings for a person to judge. Five sessions each have
one call with a missing model identifier priced at zero. Their IDs begin `01a24c7a`, `01a24ee6`,
`01a24f90`, `01a25010` and `01a250a5`. The two source decisions concern earlier fetches from
`https://ajax.googleapis.com/ajax/` (three requests) and `https://services.gradle.org/distributions-snapshots/`
(five requests). The operator owns pricing and source-list changes. The restricted Antigravity review,
historical republication, editorial decisions and live polling authority are recorded above.
