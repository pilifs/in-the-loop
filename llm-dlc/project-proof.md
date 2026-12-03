# Review a Java pull request

Use the repository-operated checkout that your watcher monitors. Its operator supplies the watcher, the configured brief author and domain agent, a verification runner, the toolchains and the repository sources allowed on that machine. Submission reads public GitHub metadata. A maintainer needs the PR URL and access to this checkout.

```sh
python3 llm-dlc/tools/brief_queue.py prove https://github.com/apache/commons-io/pull/879
python3 llm-dlc/tools/brief_queue.py status https://github.com/apache/commons-io/pull/879
python3 llm-dlc/tools/brief_queue.py report https://github.com/apache/commons-io/pull/879 --revision 4f1e3e564d0b
```

Pass an existing file of PR links in place of the URL to submit a list. The **Proof Workflow** generates a brief for each distinct PR. The submission returns its pinned comparison, queue entry and report path. Repeating a pair reopens it. A changed pair gets its own directory and a link to the previous report. Status and report retrieval use the checkout's records and work offline. Before the review is ready, the report command returns its status and destination. A queued submission writes its comparison, routing and list, and no file at the review's path: the run that does the work publishes there, from a workspace of its own when it submitted from inside itself, and its landing meets nothing of the submission's.

For an open PR the comparison starts at the merge base and ends at the submitted head. For a landed PR it covers the landed change. A one-parent multi-commit landing requires evidence of the aggregate change. When a revision is unavailable, the review identifies the missing fact.

To commission work on this verification product, submit the written brief with `python3 llm-dlc/tools/brief_queue.py add path/to/brief.md`. The **Brief Workflow** keeps its existing settings, including `--no-setup`. Links used as examples in the brief remain examples. That command is for the person who queues the brief and stays outside it: a brief is read by the agent that works it, which queues nothing, and `add` warns of a brief whose text tells its reader to queue it. A brief says where its work stops under a `## Stopping point` heading.

The project worker runs `brief_queue.py project-setup URL --revision SHA` after setup. It verifies the input lock, each task's offline receipt and the collector digests of the original artifact inventories. The resulting `handoff.json` names the JDK, immutable revisions and job receipts. If a small inventory was retained only in the collector's patch, the worker reconstructs it and checks its byte count and digest.

Once the plan selects a caller, `original-deployment.json` combines those inventories with its actual launch order. It retains the order on each side, including runtime dependencies. A multi-JAR inventory alone leaves the order open until the worker recovers it.

Setup artifact manifests can include a `members` map of ZIP names to SHA-256s of their uncompressed bytes. On a whole-JAR mismatch the worker compares the executed archive with that inventory. The review names added, removed and changed members, or reports identical contents. Earlier receipts with only selected class hashes retain their limited coverage. The full archive digests still identify both builds.

## Worker handoff

The project queue belongs to the default jj workspace. Submitting from another workspace sends the pinned comparison to that watcher. The submission prints a batch ID. `brief_queue.py assembly --batch ID` lists each input position, its comparison, its report and any blocker. A watcher can opt in to the measured single-host settings with `brief_queue.py assembly --measured`. It uses two setup slots, one generation slot and one proof slot. The policy's spend cap counts what each phase's turns reported, with a reservation for a phase that has reported nothing yet, and `brief_queue.py assembly` shows where it stands. [Controls](../jobs/README.md#concurrent-proof-workflow-jobs) · [Measured results](loops/in-the-loop-proof-assembly-line-brief-results.md#throughput-and-operating-point)

The watcher writes that handoff when it lands setup. The project agent freezes `plan.json` beside `comparison.json`, with the URL, parent and fix IDs, caller-visible summary, questions, and one row per claim. Each row names its role, statement, domain and independent basis. A numbered-target row names its task on each side. A public-comparison row uses the public caller's question ID and expected results. Its route names the asset directory, setup task and kind, `numbered-target` or `public-comparison`. An explicitly blocked claim records its first operation and the evidence for the stop. The agent can request a missing task with `jobs/setup.py add` and reopen the same pair. A plan can name a separate pinned build in `sourceSetup`, using the same fields as the comparison’s `setup`. The public handoff checks both locks and names the original record. Register the source-build domain and any support dependencies with its claim.

A public comparison can register the same invocation's stdout, files and exception chain alongside its primary outcome. Set `stdoutBytes` to canonical base64, including `""` for empty output. Under `files`, map each path relative to the fresh trial directory to its SHA-256 or to `null` for absence. A directory or symbolic link at that path refutes either prediction. On a `throws` prediction, `causes` lists the observed exception types from the outer exception inward, up to 16 throwable objects. Each declared field participates in the finite JVM verdict. The separate change-plan verifier currently accepts return values and exception types for these callers. A paired conclusion requires independent readbacks covering the full prediction. [Spring Boot T05.4 registration](../verification/merged-pr-links/t01-t10/t05-effects/comparison.json)

A public caller history and its project claim can select a named `deployment` from the frozen runtime manifest. This lets a working processor path and its missing-dependency control use the same caller bytes. The collector retains the JVM exception type chain and the binary name of a missing class. Publication checks which deployment actually ran each selected history.

A plan may also name a `formalAttempt` with its checker entry, assumptions, assertion and independent JVM inputs. A receipt-bound change-plan job runs it on the same original JARs and records each side’s first checker operation and JVM readbacks.

A follow-up numbered target can qualify that same predicate on the original caller bytecode. The comparison’s `caller-target.json` identifies the frozen plan, earlier native receipts, target sources, bounds and controls. The publisher checks the ordered upstream dependencies against the original setup, verifies the target receipt and applies the registered oracle to the independently observed JVM inputs. The review retains both the prior readbacks and the new formal result for each revision. A case may link supporting upstream tests and its remaining obligations from `evidence-notes.md`.

The worker runs `brief_queue.py project-job URL --revision SHA`, submits the printed manifest with `python3 jobs/pipeline.py submit --manifest FILE` and commits it with the job. After collection, `brief_queue.py project-publish URL --revision SHA` verifies the outputs and renders the review. The watcher checks the same review at completion. A qualified target receipt, a finite JVM observation, a setup receipt and an open checker obligation are shown separately. The job ledger retains earlier attempts.

For a cohort submitted in one verification manifest, the plan can name its `verificationBatch` with the batch `name` and the comparison's `row`. Publication follows that row's complete job history and checks that each collected job names this comparison.

Project-specific hints can live in `hints.md` beside their source review. Later submissions for the same repository name these files in their comparison record. The worker checks the hint's module, release family and substitutions against the new artifacts before reusing it. [Worked reviews and setup limits](loops/in-the-loop-project-pr-proof-workflow-brief-results.md)

The first strict attempt runs at unwind 32 and array bound 96. When a loop goes round more often, the checker names that exhausted unwinding as its first stop, before any gap it met past the loop, with the loop's class, method and line, its trip count where that is a constant, and the unwind that covers it ([`lib/README.md`](../lib/README.md), *An exhausted unwinding is the first stop*). The worker keeps the loops in the attempt's row as `exhaustedUnwinding` and, where every one has a constant trip count, the bounds a retry can take as `offeredBounds`; the review says which unwind covers the stop.

For a public caller whose first strict attempt reached its loop limit or summarized an initializer, a `project-caller-target/v2` registration in `caller-target.json` records `previousBounds`, the target `bounds` and a `reason`. The standard project job can rerun the caller target with a larger unwind limit. Where the earlier receipt offered a bound, the registered unwind is at least that: a lower one is refused, since it would run out at the same loop. Publication checks that the original JARs, caller bytecode, precondition, assertion, array bound and independent JVM predicates still match the original attempt. The resulting review links both receipts.

A review states what its setup did to the build it rests on. Where the setup turned the project's own verification of its inputs off, built on a tree whose files differ from the pin, or built against an unreleased input rebuilt from its own repository, the setup record carries a condition on that task, the handoff repeats it, and the review lists it under *Setup conditions* with the setup receipt. A claim that depends on what such a condition touches says so in its own text.

## Classify and reassess a pinned change

New submissions record the complete tree difference in `routing.json`. Each subject identifies the consumer, evidence method, smallest required input and both sides' Git blobs. Documentation and changes confined to repository tests can complete at intake with zero behavioral claims. The source handoff reopens both pinned trees before publication. Missing trees or ambiguous packaging leave an explicit prerequisite. A Java conformance audit is a separate assessment.

For a standard Maven test source or resource, intake checks the module POM for an attached test JAR. A direct `test-jar` execution names the archive and its downstream consumer for a focused check. Profile-dependent or filtered output needs an effective build configuration and artifact member inventory before scope can be concluded. [Maven JAR Plugin test-jar goal](https://maven.apache.org/plugins/maven-jar-plugin/test-jar-mojo.html)

```sh
python3 llm-dlc/tools/brief_queue.py prove URL --reassess KEY --revision LANDED_SHA
python3 llm-dlc/tools/brief_queue.py prove URL --reassess AUDIT_KEY --revision LANDED_SHA --audit
python3 llm-dlc/tools/brief_queue.py report URL --revision LANDED_SHA --assessment KEY
```

A key names one assessment under the exact comparison. Redelivery reopens its existing plan and receipts. The assessment records its predecessor. Ordinary revision lookup continues to open the original report. A routed plan records the comparison's `routingSha256` and assessment key. The project setup, job and publication commands take the same `--assessment KEY` option.

If a list member lacks its original comparison or reuse evidence, its review records the first missing input and the other positions proceed. A later delivery can resume it. Completed source reviews use the saved handoff on redelivery. An older collector view leaves the last published evidence in place.

When a historical claim remains open, a reassessment can publish a narrower caller on its original JVM deployment. Under the assessment's `callers/NAME/public/`, put the new caller and its `comparison.json`. Give every child a new ID, its original `parentQuestions`, the routed `subjectId`, a domain, a falsifier, both side predictions and a distinct control history. The control declares the same expected observation on both revisions. The caller's request binds its sources and fixtures to the existing setup lock, JDK and ordered original artifacts. The review reports its actual values on both revisions and counts children and controls separately from the historical questions.

The routing study registers these callers and submits one manifest per independently repeatable comparison. Run the commands with `CASE_CALLER` set to the named caller folder inside the assessment.

```sh
python3 verification/experiments/pr-intake-routing/register.py --linked-caller "$CASE_CALLER"
python3 jobs/pipeline.py submit --manifest "$CASE_CALLER/jobs.manifest.json"
```

The aggregate brief author supplies an ordered JSON array of `url`, `before` and `after` to
`python3 llm-dlc/tools/brief_queue.py classify PINS --output ROUTING`.
`--isolated` runs the classifier with only that input's pinned changes, their packaging metadata,
the classifier and the system interpreter. The resulting index binds each input position to its decision.

A frozen source index can be supplied to `prove` with `--routing-index FILE`. For an explicitly assisted reassessment,
`--reassess KEY --reuse-from FULL_REPOSITORY_COMMIT` reopens the original collector evidence after freezing the new
decision. The original comparison, claim domain, plan digest and job receipt digests must agree. A source disposition
keeps earlier executable checks in a separate historical population.

A Java class named `README.java` follows the same executable-content check as other Java sources. A changed executable document or script needs evidence of how the project invokes it before intake can close the review from sources.

An executable plan can register `environments` by role (`compile`, `upstream-test`, `observation`, `checker`).
Each specifies its readiness task, exact runtime build or compatible feature version, and, when material, vendor,
JDK tree digest and a map of original artifact names to SHA-256 per side. The domain gate and job manifest
check those requirements before dispatch. An upstream test run with another Java update cannot qualify an exact
observation environment.

For a public comparison, set `route.runtimeSha256` to the SHA-256 of the registered `public/runtime.json` bytes. Admission checks the pin before scheduling. The worker and publisher check the JDK, ordered classpaths, provider indices, launch options and dependency identities on both sides. A rebuilt project JAR needs an attestation from its registered setup digest to the executed digest on the same side. Every public caller requires its observation role, and every numbered target requires both the checker and observation roles, including when a claim lists fewer roles.

For a public comparison with an optional strict attempt, declare `requiresRoles` on the independent JVM questions.
The strict claim always requires its checker role. When only the JVM questions are eligible, the manifest requests
a test job with Java and javac. The review links both withheld sides to the recorded admission decision.

Reconstruct the counts for a recorded submission with
`python3 llm-dlc/tools/brief_queue.py routing-report verification/project-submissions/BATCH/EDITION.json`.
Each position retains its assessment, and repeated positions share their qualified claim evidence.
The report separates a finite paired prediction from a strict proof on either revision.

Each position’s `subjectEvidence` lists the changed paths and the questions registered against each subject.
Two shipped modules can therefore have different verdicts and receipts. The list identifies whole questions,
linked callers and supplemental inspections. An empty evidence list on a bound subject means it has no registered
check in that assessment. A missing plan binding is reported as unknown. Receipt paths are relative to the comparison.

An open subject retains its first unresolved operation under `unresolvedSubjects`. Its comparison counts as partially unresolved even when another subject has an eligible job. A claim whose control is withheld inherits the control’s first blocker. In a reassessment, `priorRoutingEvidence` holds the earlier side receipts and verdict when the new routing cannot qualify them.

A reassessment may register a narrower class-file question in `bytecode-question.json`. It identifies the original obligations, sides, artifacts, bounds, independent control and verifier job row. The publisher checks the registration at the job's source revision, the setup inventory and the collector's output digest. The rollup gives these inspections and their attempts a separate count. A method eligibility refusal identifies the first unsupported operation on each side.

For a strict retry after observed initialization, the registration also identifies the original target receipt, the initializer and a linked observation of its actual operation on the original JVM. The publisher checks the first capture against a second capture in the target receipt. It verifies the caller bytes, JDK, dependency order, claim, bounds and original JVM control values. The rollup counts a qualified result under `strictProductProofsAfterObservedStartup` with the side on which it ran.

Guava’s `cold-start-1` assessment reruns both original targets with cold application classes. Its public review links each new target to the earlier receipt and lists its independent JVM inputs. A bootstrap miss also needs the exact image binding in the checker statement and the qualified lookup on the original Guava path. Withholding that observation leaves the dependent parent open. The ordinary rollup counts the paired property when both revisions qualify. [Registration and controls](../verification/projects/google/guava/8921/0934bda08fa75a2d3bfb30ba721904b436dd82d3-9d7e29c251d8ad9ae0401a5b21f795409661c99c/assessments/cold-start-1/bytecode-question.json)

A reassessment can check a bounded protocol under explicitly registered atomic transitions. Its `protocol-question.json` names the model, configuration, invariants and states that must be reached. The publisher reopens the TLC output and checks those observations against the complete scalar state dump. An optional `model-readbacks.json` compares chosen scalar values with existing two-revision JVM observations. The rollup counts protocol results separately and the implementation questions retain their own verdicts. [Kafka registration](../verification/projects/apache/kafka/24425/9c86d95c9cb64e0da63f5b6298ea841b0e15ee6f-23d53d245fbabf46a820258f6c0245e5a047c08d/assessments/protocol-1/protocol-question.json)

For a generated URL-list brief, its `.routing.json` sibling covers each input position in order.
The watcher verifies the handoff before queuing setup. An all-source aggregate can finish at that boundary.
The setup launch carries the frozen index into its task planner. A setup request records that file through `routingIndex.path` and `routingIndex.sha256`.
A focused task identifies its `routingSubject`. Setup omits source-only and unresolved tasks and records
why each was withheld. An independently ready case can proceed.

A generation author can submit `--reassess KEY --correction FILE`. A `project-routing-correction/v1` record names
the URL, revisions, superseded routing digest, author and reason. Each amended row names its original ID, new
subject and primary question, and a `basis` with a pinned side, path and blob. The assessment retains both
decisions. A proposed downgrade from executable work to source-only scope first needs an artifact check.
