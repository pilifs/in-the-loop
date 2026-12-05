# Review a Java pull request

Use the repository-operated checkout that your watcher monitors. Its operator supplies the watcher, the configured brief author and domain agent, a verification runner, the toolchains and the repository sources allowed on that machine. Submission reads public GitHub metadata. A maintainer needs the PR URL and access to this checkout.

```sh
python3 llm-dlc/tools/brief_queue.py prove https://github.com/apache/commons-io/pull/879
python3 llm-dlc/tools/brief_queue.py status https://github.com/apache/commons-io/pull/879
python3 llm-dlc/tools/brief_queue.py report https://github.com/apache/commons-io/pull/879 --revision 4f1e3e564d0b
```

Pass an existing file of PR links in place of the URL to submit a list. The **Proof Workflow** generates a brief for each distinct PR. The submission returns its pinned comparison, queue entry and report path. Repeating a pair reopens it. A changed pair gets its own directory and a link to the previous report. Status and report retrieval use the checkout's records and work offline. Before the review is ready, the report command returns its status and destination. A queued submission writes its comparison, routing and list, and no file at the review's path: the run that does the work publishes there, from a workspace of its own when it submitted from inside itself, and its landing meets nothing of the submission's.

For an open PR the comparison starts at the merge base and ends at the submitted head. For a landed PR it covers the landed change. A one-parent multi-commit landing requires evidence of the aggregate change. When a revision is unavailable, the review identifies the missing fact.

To commission work on this verification product, submit the written brief with `python3 llm-dlc/tools/brief_queue.py add path/to/brief.md`. The **Brief Workflow** keeps its existing settings, including `--no-setup`. A brief with no settings of its own takes its kind's: the client, model, effort, session policy and setup phase for `product` and for `pull-requests` are in [`loops/brief-kinds.json`](loops/brief-kinds.json), beside the texts. The same file holds the models of the Proof Workflow's phases (`proof-generate`, `proof-setup`, `proof-domain`), which every case submitted after 2026-12-04 reads when a phase of it starts; each phase still starts in a session of its own. `brief_queue.py defaults` shows them, and `brief_queue.py defaults --kind KIND KEY=VALUE` changes one and commits the file. Links used as examples in the brief remain examples. That command is for the person who queues the brief and stays outside it: a brief is read by the agent that works it, which queues nothing, and `add` warns of a brief whose text tells its reader to queue it. A brief says where its work stops under a `## Stopping point` heading.

The project worker runs `brief_queue.py project-setup URL --revision SHA` after setup. It verifies the input lock, each task's offline receipt and the collector digests of the original artifact inventories. The resulting `handoff.json` names the JDK, immutable revisions and job receipts. If a small inventory was retained only in the collector's patch, the worker reconstructs it and checks its byte count and digest.

Once the plan selects a caller, `original-deployment.json` combines those inventories with its actual launch order. It retains the order on each side, including runtime dependencies. A multi-JAR inventory alone leaves the order open until the worker recovers it.

Setup artifact manifests can include a `members` map of ZIP names to SHA-256s of their uncompressed bytes. On a whole-JAR mismatch the worker compares the executed archive with that inventory. The review names added, removed and changed members, or reports identical contents. Earlier receipts with only selected class hashes retain their limited coverage. The full archive digests still identify both builds.

## A brief that delegates rounds

A product brief that needs proofs of pull requests does not run them itself and does not ask to be requeued. Its run is the campaign's evaluator: it commits its work, declares one finite round, and ends its turn. The watcher lands the run, the line produces each review, and the same brief is started again, once, with the round's results. One round is declared at a time, since what a round shows decides the next.

Write the round as a JSON file and stage it from your run's own workspace:

```json
{
  "parent": "kafka-affinity",
  "round": "2",
  "decision": "whether the two reusable assets from round 1 transfer to six further consumer-group changes",
  "requires": ["1"],
  "positions": [
    {"position": "kip-848-rebalance", "url": "https://github.com/apache/kafka/pull/14000"},
    {"position": "offset-commit", "url": "apache/kafka#14100",
     "revisions": {"parent": "<40 hex>", "fix": "<40 hex>"}},
    {"position": "shared-adapter", "url": "apache/kafka#14200", "workType": "shared-change",
     "writes": ["lib/python/kafka_adapter.py"], "after": ["kip-848-rebalance"]}
  ]
}
```

```sh
python3 llm-dlc/tools/rounds.py check round-2.json          # optional: validate, print the plan digest, write nothing
python3 llm-dlc/tools/brief_queue.py delegate round-2.json  # stage it: written to llm-dlc/loops/rounds/PARENT/ROUND/declaration.json
```

Then commit (the declaration is part of your phase), say in your last message which round waits, and end your turn. Nothing of a staged round runs until your phase has landed and the watcher has given the word `await-round`. Staging the same file again changes nothing, and until the release a corrected file replaces the draft. You may not release, requeue or pin sessions yourself, and the queue refuses a `delegate` from a run that is not the parent's.

- **A position** is one pull request under a name of your choosing. `revisions` pins both commits when the comparison must be exactly that pair; a pair the pull request does not resolve to is refused. `after` orders positions within the round. A position with one membership needs no `members`.
- **Two arms of one pull request** are two `members` with assessment keys and arms of their own (`{"assessment": "r4-baseline", "arm": "baseline", ...}`): each gets its own entry, folder, workspace and review, and the receipt says whether the two are a pair.
- **A review that exists already** is taken with `{"operation": "observe", "review": ".../review.json", "commit": "<40 hex>"}`: nothing runs and nothing is spent. A delegated member whose question is reported already is refused and names the report, so decide which you mean. A repeat of one of your own sealed first attempts is `{"attempt": "reassessment", "assessment": NEW-KEY, "of": {"round": ID, "slot": SLOT}, "reason": TEXT}`.
- **A shared change** (`"workType": "shared-change"`) names what it writes beyond its own case folder in `writes`: shared source under `lib/`, `jobs/`, `examples/tools/` or `llm-dlc/tools/`, or what an upstream project's cases share under `verification/projects/OWNER/REPO/`. One writer at a time is admitted for an overlapping scope, and its landing is held whole if the line changed one of those files since it began. A case that declares nothing lands only its own files, and leaves a shared edit as a proposal as before.
- **A view** says what a worker may see of this repository's earlier work on the project. Without one a member sees the line as it stands. Declare `"views": {"before": {"mode": "blind", "snapshot": "<40 hex>"}, "assisted": {"mode": "assisted-assets", "snapshot": "<40 hex>", "assets": [{"path": ..., "sha256": ..., "role": "hint"}]}}` and name one in each member (`"view": "before"`). The queue makes each worker's checkout hold only its view, gives its comparison exactly the view's hints, and reports in the receipt what the worker's own logs show beyond it (`exposures`). The repository's history, other checkouts, the web and other sessions' logs are detected, not closed: treat a pair with an exposed arm as assisted or unpaired, and don't read a worker's log to decide otherwise.
- **Notes the workers must not find** (a pre-registered question, a case card, a grading note) are sealed, not committed: `python3 llm-dlc/tools/worker_view.py seal PARENT NAME FILE --until ROUND`, then commit the `sealed.json` it wrote. The line holds the digest, which fixes what you wrote and when, and the queue publishes the text when that round is sealed. `worker_view.py show PARENT NAME` reads it back.
- **`policy`** `{"budget": "seal"}` returns the round with what it has when the spend limit stops it; the default parks the round until the limit changes. **`exclusive`** `{"through": "5"}` keeps other briefs from a turn until your round 5 is sealed.

What comes back is `results/SEAL.md` and its receipt beside the declaration: every declared position with its outcome and review, each blocker exactly as the line recorded it, any exposure, and the round's cost. A blocked, refused or budget-stopped member is in the denominator, never dropped. `reported` means the review is landed for that exact question; read it for what it proved and what it left open. A campaign's whole plan can be checked without starting anything: `python3 llm-dlc/tools/rounds.py forecast FILE` reads a list of rounds and prints their sizes, the unique comparisons, the first-attempt memberships, the evaluator phases and the handoffs. [Records and rules](specification.md#families-and-rounds)

## Worker handoff

For a changed direct Maven runtime dependency, intake asks which class a downstream JVM actually loads and from which archive. For changed service merging, check the published bundle's descriptor, enumerate and instantiate the provider, and check its defining archive. Register an unchanged public call or a second provider on both revisions. Test-scoped dependencies keep their build consumer. The proposed observation in `routing.json` guides the caller author and needs its own measured result.

The project queue belongs to the default jj workspace. Submitting from another workspace sends the pinned comparison to that watcher. The submission prints a batch ID. `brief_queue.py assembly --batch ID` lists each input position, its comparison, its report and any blocker. A watcher can opt in to the measured single-host settings with `brief_queue.py assembly --measured`. It uses two setup slots, one generation slot and one proof slot. The policy's spend cap counts what each phase's turns reported, with a reservation for a phase that has reported nothing yet, and `brief_queue.py assembly` shows where it stands. A wave runs from submission to its last publication on the watcher's polls alone: the dispatcher lands a phase that ended by itself, continues one whose jobs are back, and calls the watcher for a run that did not end by itself or a landing that was refused. An entry with a named blocker (a frozen routing that leaves the change open, a setup handoff the domain gate refuses) is set aside in the queue's dead-letter list and asked again after each landing; `brief_queue.py list` shows the list and what a person can do for each entry. [Controls](../jobs/README.md#concurrent-proof-workflow-jobs) · [Measured results](loops/in-the-loop-proof-assembly-line-brief-results.md#throughput-and-operating-point)

The watcher writes that handoff when it lands setup. The project agent freezes `plan.json` beside `comparison.json`, with the URL, parent and fix IDs, caller-visible summary, questions, and one row per claim. Each row names its role, statement, domain and independent basis. A numbered-target row names its task on each side. A public-comparison row uses the public caller's question ID and expected results. Its route names the asset directory, setup task and kind, `numbered-target` or `public-comparison`. An explicitly blocked claim records its first operation and the evidence for the stop. The agent can request a missing task with `jobs/setup.py add` and reopen the same pair. A plan can name a separate pinned build in `sourceSetup`, using the same fields as the comparison’s `setup`. The public handoff checks both locks and names the original record. Register the source-build domain and any support dependencies with its claim.

The plan looks its tasks up by name: `route.setupTask`, and `environments.ROLE.task` for each role. A setup prepares each under that name, and its landing writes the handoff only when every name is accounted for: a ready task of that name, or a mapping the setup recorded (`python3 jobs/setup.py map REQUEST --case C --plan-task NAME --task TASK --by WHO --why TEXT`) to a ready task whose own receipt meets what the role needs. The handoff carries the mappings as `serves`, each with the name of the record `map` kept of it (a mapping without that record is none), the gate takes the mapped task and names it in its answer (`servedBy`, `routeServedBy`), the review lists it, and the proof job runs on it. A name that nothing serves, or a mapping whose receipt falls short, stops the setup's landing with both names and what is lacking (`setup-stop.json`), and the same reason is the gate's. A task under the plan's own name is held to its role by its receipt as well. A task the request asks for and could not make ready, or one that is ready and short of its role, is withheld: where every claim needs it (the route's task, a role every claim requires itself or through its control) the setup does not land as complete, and otherwise the questions that do not need it proceed. [The rule and its states](../jobs/README.md#setup-as-a-tool)

A later phase can revise the plan. `plan.json` is the plan in force, and every gate and the review read it. `python3 llm-dlc/tools/project_plan.py revise URL --phase setup|domain --run RUN --what TEXT --why TEXT` takes the successor whole (`--plan FILE`) or renames a task wherever the plan names it (`--rename-task OLD=NEW`), checks it as a plan is checked, and records it beside the plan: `plan-revisions/frozen.json` keeps the plan as the generate stage froze it, byte for byte, and `plan-revisions/N.json` says what revision N changed, of which kind (`task`, `environment`, `observation`, `other`, and the registrations `prediction`, `control`, `question`, `check`), why, and which phase and run made it. A revision never changes the pull request, the two revisions, the routing decision or the assessment. A revised plan is changed again only by a further revision: one edited in place is refused where the registered plan is read (the gates, the handoff, the review), and so is a record whose account of what it changed is not what the two plans show. A plan that was never revised has no such anchor: the first revision keeps what is on file as the frozen plan. The review names the revision in force and lists each revision with its reason, and `project_plan.py show URL` prints the same.

A revision that changes a prediction, a control, the question or how a claim is checked is a registration, made before the evidence for it is gathered. How a claim is checked is the strict attempt's assumption, assertion and replayed inputs, the tasks or the deployment a claim is proved on, the roles it requires and which batch the review collects; a change the tool does not know is one too, so that only a task's name, an environment, where the caller and its runtime are and the plan's description of itself are not. The record lists the results already collected for the claims it touches (finite observations, target and caller-target receipts, a strict attempt's verdict), and a revision made after any of them is labelled, in the record and in the review; the publisher labels again from the attempts it collected (those with a finish time, against the time the revision's record gives), since a workspace can revise before a result has reached it. An attempt made under an earlier plan is graded against that plan in the review, for its finite observations: a prediction revised after an attempt contradicted it keeps "unexpected difference" on the page beside the later match. That grade holds the attempt's own outcomes to the earlier predictions and does not check its artifacts' binding to the setup again. Nothing asks a phase to look for revisions: a setup prepares what the plan asks, and may instead revise the plan to name the task it prepared, in which case that task's receipt is held to the plan's role exactly as a mapped one is.

A setup records where its tasks keep the archives they build when that is not the side's own folder (`python3 jobs/setup.py staged REQUEST --case C --task TASK --at main`, or `staged` on a row of the task's `artifacts-SIDE.json`). The handoff repeats it, and the proof job finds each archive through that record.

A public comparison can register the same invocation's stdout, files and exception chain alongside its primary outcome. Set `stdoutBytes` to canonical base64, including `""` for empty output. Under `files`, map each path relative to the fresh trial directory to its SHA-256 or to `null` for absence. A directory or symbolic link at that path refutes either prediction. On a `throws` prediction, `causes` lists the observed exception types from the outer exception inward, up to 16 throwable objects. Each declared field participates in the finite JVM verdict. The separate change-plan verifier currently accepts return values and exception types for these callers. A paired conclusion requires independent readbacks covering the full prediction. [Spring Boot T05.4 registration](../verification/merged-pr-links/t01-t10/t05-effects/comparison.json)

A public caller history and its project claim can select a named `deployment` from the frozen runtime manifest. This lets a working processor path and its missing-dependency control use the same caller bytes. The collector retains the JVM exception type chain and the binary name of a missing class. Publication checks which deployment actually ran each selected history.

A plan may also name a `formalAttempt` with its checker entry, assumptions, assertion and independent JVM inputs. A receipt-bound change-plan job runs it on the same original JARs and records each side’s first checker operation and JVM readbacks.

A follow-up numbered target can qualify that same predicate on the original caller bytecode. The comparison’s `caller-target.json` identifies the frozen plan, earlier native receipts, target sources, bounds and controls. The publisher checks the ordered upstream dependencies against the original setup, verifies the target receipt and applies the registered oracle to the independently observed JVM inputs. The review retains both the prior readbacks and the new formal result for each revision. A case may link supporting upstream tests and its remaining obligations from `evidence-notes.md`.

The worker runs `brief_queue.py project-job URL --revision SHA`, submits the printed manifest with `python3 jobs/pipeline.py submit --manifest FILE` and commits it with the job. After collection, `brief_queue.py project-publish URL --revision SHA` verifies the outputs and renders the review. The watcher checks the same review at completion. A qualified target receipt, a finite JVM observation, a setup receipt and an open checker obligation are shown separately. The job ledger retains earlier attempts.

A review job measures and then qualifies. A later job of the same comparison takes an earlier attempt's JVM observations in place of measuring again when nothing they rest on has changed ([`project_reuse.py`](tools/project_reuse.py)). Before it measures, the worker computes a measurement key from the records themselves: the plan and the handoff by digest, the JDK, every deployment's ordered class path with the digests of the bytes laid out for this attempt, the caller's sources, the inputs (the comparison as measured, fixtures, Java adapters), the launch manifest as executed, the archive each provider class must load from, and the measuring code. An earlier attempt is taken when it recorded the same key, its collected receipt vouches for its execution record, `observations.json` and `runtime.json` by digest, and those records bear the key out, down to one observation for each history asked. The records are then copied into the new attempt byte for byte, no history is run, and `execution.json` says what was taken and from which attempt (`measurement.reused`, with who measured). Anything missing or different means new measurements, and the attempt names the field that differed (`measurement.measuredAnew`). A repair of a case's qualification adapter alone therefore runs no JVM readback again: jsoup #2615's third review job repeated all 24 of its second's on 2026-12-04, with only the adapter changed. Never taken: a deployment with a service, a route with discovery, an attempt that recorded no key, and two earlier attempts with one key whose observations differ. `ITL_FRESH_OBSERVATIONS=1` in the job's step asks for new measurements outright. The build is still repeated and its class paths bound in every job, and the strict checker's attempt is run again: the checker is built from each job's source commit. Publication checks a reuse against the earlier attempt's own collected records, and the review says which attempt measured.

A case's own Python helpers are loaded by path ([`case_helpers.py`](tools/case_helpers.py)): `case_helpers.load(PATH)` gives the module in that file under a name made from its path, and puts nothing on `sys.path`. A case's script may still import by name a module that exactly one shared file carries (`project_evidence`, `classpath`, the `targets` package). An import of a name several files of the checkout carry, or of a file of the case's own folder, is refused with the files and the line: by `project-job` before it writes the manifest, and by the worker before it measures. jsoup #2615's second review job wrote `from measure import trace`, got `llm-dlc/tools/measure.py` in place of the experiment's file of that name, and failed after its measurements had run.

For a cohort submitted in one verification manifest, the plan can name its `verificationBatch` with the batch `name` and the comparison's `row`. Publication follows that row's complete job history and checks that each collected job names this comparison.

Project-specific hints can live in `hints.md` beside their source review. Later submissions for the same repository name these files in their comparison record. The worker checks the hint's module, release family and substitutions against the new artifacts before reusing it. [Worked reviews and setup limits](loops/in-the-loop-project-pr-proof-workflow-brief-results.md)

The first strict attempt runs at unwind 32 and array bound 96. When a loop goes round more often, the checker names that exhausted unwinding as its first stop, before any gap it met past the loop, with the loop's class, method and line, its trip count where that is a constant, and the unwind that covers it ([`lib/README.md`](../lib/README.md), *An exhausted unwinding is the first stop*). The worker keeps the loops in the attempt's row as `exhaustedUnwinding` and, where every one has a constant trip count, the bounds a retry can take as `offeredBounds`; the review says which unwind covers the stop.

For a public caller whose first strict attempt reached its loop limit or summarized an initializer, a `project-caller-target/v2` registration in `caller-target.json` records `previousBounds`, the target `bounds` and a `reason`. The standard project job can rerun the caller target with a larger unwind limit. Where the earlier receipt offered a bound, the registered unwind is at least that: a lower one is refused, since it would run out at the same loop. Publication checks that the original JARs, caller bytecode, precondition, assertion, array bound and independent JVM predicates still match the original attempt. The resulting review links both receipts.

A review states what its setup did to the build it rests on. Where the setup turned the project's own verification of its inputs off, built on a tree whose files differ from the pin, or built against an unreleased input rebuilt from its own repository, the setup record carries a condition on that task, the handoff repeats it, and the review lists it under *Setup conditions* with the setup receipt. A claim that depends on what such a condition touches says so in its own text.

## What a review says first

A case can bind an existing artifact observer to the ordinary publisher with `consumer-evidence.json`.
It names the frozen plan digest, collector job, observer source, the observation kind, the claim IDs and their
predictions. The publisher reopens the plan and observer at the job's source commit. It checks the assessment,
both revisions, the ordered archives against the setup and readiness receipts, and the independent control on
both sides. A service discovery observation checks the descriptor, enumeration, instance and defining archive.
A downstream POM observation compares the actual serialized bytes with the producer readback and the older
consumer's resolved sentinels. A dependency observation binds the defining archives of the selected class and
its unchanged caller. A separately registered producer mode keeps its own review and can be linked from the
original assessment. A missing control or swapped receipt names the first operation still open.

For a bounded change, `changeOutcome` records whether the qualified parent counterexample and the landed
proof answer the change question. The uniform property, each side's checker verdict, the independent JVM
control and the registered bounds retain their own records. Both `review.md` and `review.json` use the same
`consumerEvidence` records. [Consumer qualification](tools/project_consumer.py)

A review often finds more than the pull request's own question, and its first lines, after the summary, say so. They are generated from the claims and their observations ([`review_findings.py`](tools/review_findings.py)) and never written by hand. They say what was registered and what was observed, and conclude nothing more. Under *What this review found*, in this order:

- **Changed by the merge, and registered as a defect.** Each `Remaining defect` claim whose two revisions gave different observations, with the claim's own statement and what the parent and the merge each did. It is a candidate regression until someone has classified it. The page does not decide: the difference may be the defect, or the change at work beside a defect it left, when one observed string carries both.
- **Not as predicted on the merge.** Each other claim whose fix side did not bear out its prediction while the parent bore out its own, with the prediction beside the observation.
- **Left in place by the pull request.** Each `Remaining defect` claim both revisions observed the same.
- **Registered as a defect, and observed on one revision only.**
- **Registered as a defect, and not observed as predicted.** A `Remaining defect` claim a revision did not bear out is never headed as a defect that was seen, whatever the two observations are and whether or not the record kept that revision's value. A predicted regression that showed with another value than the predicted one is here too, to be classified, and not among the regression candidates.
- **Not as predicted on either revision.** Where a control is among these, the page says the harness or the fixture is the likelier cause. A control that fails on the fix side alone gets no such sentence: that is the change reaching it.

Then the pull request's own question, worded as the comparison it is: "the bug reproduced on the parent, and the fix holds on the merge", "the change was observed as predicted, on the parent and on the merge", "the property held on the parent and fails on the merge", "open on both revisions". The line never says a bare "refuted" where the fix held. A side that threw where its prediction expected a value, or another exception than the one predicted, is said as that ("the parent threw `java.lang.NoSuchMethodError`, which its prediction did not expect") and not as the bug reproducing or the property failing: a fixture that stops is no evidence about the change. A prediction that matched on both revisions while its verdict is not established says so. What each claim covers and what stays open are below, as before. An open pull request's fix side is called the submitted revision. A `Remaining defect` claim nothing observed heads nothing: it is an open claim. `primaryOutcome` in `review.json` keeps its word (`covered`, `refuted`, `open`) for the tools that count it.

**Every finding is a candidate for the register by itself.** A publication from 2026-12-04 on writes them as `findings` in `review.json`: each `Remaining defect` claim, each claim the fix side did not bear out, and each question the plan put to the maintainers, with the claim, what each revision was observed to do, the evidence and an id (`RC-` and ten hex digits, made from the pull request, the two revisions, the kind of finding and the claim). The id is the same however often the review is published, and in a later assessment of the same pair that keeps the claim. [`verification/review-candidates.md`](../verification/review-candidates.md) lists the candidates of every published review, read from each record's claims, so a review published earlier is listed too; a landing renders the page again, and `python3 llm-dlc/tools/review_candidates.py list` prints the same with its counts. A finding of an earlier assessment that the newest review of the pair no longer shows stays listed, and says so. A record that cannot be read as a review (a claim that is no table, revisions that are no table, a missing field) is named on the page and stops neither the list nor a landing.

**What a candidate is, once someone has decided:** `python3 llm-dlc/tools/review_candidates.py classify ID --as KIND --why TEXT [--evidence LINK] [--entry N]`, with KIND one of `regression` (introduced by the change), `left-in-place`, `artefact` (the harness or a fixture), `intended`, `question` (for the maintainers). The decision is kept in `verification/review-candidates.json`, which no publication writes, with who made it and the observations it was made for; a candidate whose observations have changed since is asked again. An unclassified candidate stays on the page until someone has decided, and a regression candidate on a merged revision is listed above the rest. The register of confirmed upstream defects is still VF-065 in [`verification/findings.md`](../verification/findings.md): `--entry N` says which of its entries holds a candidate, an entry that cites a candidate's id is recognised without the command, and a candidate the register holds is listed with its entry and not again. An agent prepares a report and its reproduction; the user files it or decides not to.

The page is generated, so two renderings of it are nobody's work: a run that classified in its own workspace lands though the line has rendered the page since, a copy a workspace rendered and did not commit does not stop its landing, and the landing renders the page from the merged records. The decisions file is somebody's work, and two lines that classified at once meet in it as any two edits of one file do.

A planner registers a `Remaining defect` claim where the code gives it reason to predict one, saying what each revision should do, and none where it does not: a plan that invents defects is worse than one that misses them. The brief author's rule and the Proof Workflow's own prompt both say so ([`brief-generation-template.md`](loops/brief-generation-template.md), [`domain-prompt-project.md`](loops/domain-prompt-project.md)).

A review published before 2026-12-04 was given the same first lines in place, with nothing else of its page changed (`review_candidates.py rerender`, which puts them into the published page and refuses a page that does not begin as its record says, or that words its question another way). The comparisons of a batch that is held (`loops/dead-letter-holds.json`) keep their pages as published for as long as the hold stands, whoever runs the command, and a hold whose record cannot be read stops the command before it rewrites anything; `--scratch DIR`, a folder outside the checkout, renders them for a reader.

## Classify and reassess a pinned change

New submissions record the complete tree difference in `routing.json`. Each subject identifies the consumer, evidence method, smallest required input and both sides' Git blobs. Documentation and changes confined to repository tests can complete at intake with zero behavioral claims. The source handoff reopens both pinned trees before publication. Missing trees or ambiguous packaging leave an explicit prerequisite. A Java conformance audit is a separate assessment.

For a standard Maven test source or resource, intake checks the module POM for an attached test JAR. A direct `test-jar` execution names the archive and its downstream consumer for a focused check. Profile-dependent or filtered output needs an effective build configuration and artifact member inventory before scope can be concluded. [Maven JAR Plugin test-jar goal](https://maven.apache.org/plugins/maven-jar-plugin/test-jar-mojo.html)

```sh
python3 llm-dlc/tools/brief_queue.py prove URL --reassess KEY --revision LANDED_SHA
python3 llm-dlc/tools/brief_queue.py prove URL --reassess AUDIT_KEY --revision LANDED_SHA --audit
python3 llm-dlc/tools/brief_queue.py report URL --revision LANDED_SHA --assessment KEY
```

A routing decision is frozen with its comparison, so a better classifier never changes it. For an entry that a frozen decision blocks, `python3 llm-dlc/tools/brief_queue.py reassess ENTRY KEY` is the same `prove URL --reassess KEY --revision LANDED_SHA` with the URL and revision read from the entry: the frozen decision and its entry are kept as they are, the new decision is recorded beside it under the key, and the two entries name each other. Whether to use it is the submitter's choice.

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

**What a phase may put on the line is declared once.** `jobs/assembly_records.py` holds the declaration: `PHASE_FILES`, the files each phase keeps for a brief (the generate phase its brief, the generation's record, the `.routing.json` and the `.earlier-work.json` beside it; the setup phase its record), and `PHASE_RULES`, everything else a phase may land (the comparison's own folder, its setup's folder, its jobs, batches and readiness operations, its reserved examples, proposals for the allow list). The landing of a phase's workspace checks every changed file against those rows and refuses the whole landing for one outside them. The prompts read the same rows: `single_run.py generate` and `setup` fill the file names into their templates from `PHASE_FILES` (the templates spell no file name out), and every phase is told the whole list in its first text and its continue message when it starts (`outputs_text`). A file a phase should save is added to the declaration, and then reaches the prompt and the landing together. Until 2026-12-04 the generate prompt named the two files beside the brief in its own words and the landing had a list of its own without them, so every generate land of the first live wave was refused. A change to anything outside the list (shared code, a shared page) is kept as a patch under the comparison's `proposals/`, as before.

For a generated URL-list brief, its `.routing.json` sibling covers each input position in order.
The watcher verifies the handoff before queuing setup. An all-source aggregate can finish at that boundary.
The setup launch carries the frozen index into its task planner. A setup request records that file through `routingIndex.path` and `routingIndex.sha256`.
A focused task identifies its `routingSubject`. Setup omits source-only and unresolved tasks and records
why each was withheld. An independently ready case can proceed.

A generation author can submit `--reassess KEY --correction FILE`. A `project-routing-correction/v1` record names
the URL, revisions, superseded routing digest, author and reason. Each amended row names its original ID, new
subject and primary question, and a `basis` with a pinned side, path and blob. The assessment retains both
decisions. A proposed downgrade from executable work to source-only scope first needs an artifact check.
