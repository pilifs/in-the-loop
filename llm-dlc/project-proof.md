# Review a Java pull request

[Find a report offline](#reopen-an-existing-review) · [Submit a comparison](#submit-a-comparison) · [Read the answer](#what-a-review-says-first)

## Reopen an existing review

Use the offline readers to find the pinned comparison and its [qualified answer](#what-a-review-says-first).
A report still in preparation gives its status and destination. Include `--assessment KEY` for a
[reassessment](#classify-and-reassess-a-pinned-change) of the same revision.

```sh
python3 llm-dlc/tools/brief_queue.py status https://github.com/apache/commons-io/pull/879
python3 llm-dlc/tools/brief_queue.py report https://github.com/apache/commons-io/pull/879 --revision 4f1e3e564d0b
```

To look for numbered examples, [search by PR](../examples/README.md#find-an-example).
The [worked example](../loops/java-formal-verification/README.md#follow-a-claim-to-a-verdict)
follows a single property through the receipts.

## Submit a comparison

Submission reads public GitHub metadata and can queue new work. Use the repository checkout that
the operator’s watcher monitors, with its configured brief author, domain agent, verification runner,
toolchains and permitted sources. For an [as-briefed run](#register-a-prepared-comparison-index-in-an-as-briefed-run)
check the registration route before submitting.

```sh
python3 llm-dlc/tools/brief_queue.py prove https://github.com/apache/commons-io/pull/879
```

Pass an existing file of PR links in place of the URL to submit a list. The **Proof Workflow** generates a brief for each distinct PR. The submission returns its pinned comparison, queue entry and report path. Repeating a pair reopens it. A changed pair gets its own directory and a link to the previous report. A queued submission writes its comparison, routing and list, and no file at the review's path: the run that does the work publishes there, from a workspace of its own when it submitted from inside itself, and its landing meets nothing of the submission's.

A submission whose exact pair an earlier setup asked for reuses that setup when it has a task of the case ready. Among several, one in which the asked task is itself ready is taken before one that has only a fallback ready (a released input beside a build that was withheld), and among equals the one whose task a later job made ready (a pair is set up again because the first setup lacked something), then the first by name.

For an open PR the comparison starts at the merge base and ends at the submitted head. For a landed PR it covers the landed change. A one-parent multi-commit landing requires evidence of the aggregate change. When a revision is unavailable, the review identifies the missing fact.

To commission work on this verification product, submit the written brief with `python3 llm-dlc/tools/brief_queue.py add path/to/brief.md`. The **Brief Workflow** keeps its existing settings, including `--no-setup`. A brief with no settings of its own takes its kind's: the client, model, effort, session policy and setup phase for `product` and for `pull-requests` are in [`loops/brief-kinds.json`](loops/brief-kinds.json), beside the texts. The same file holds the models of the Proof Workflow's phases (`proof-generate`, `proof-setup`, `proof-domain`), which every case submitted after 2026-12-04 reads when a phase of it starts; each phase still starts in a session of its own. `brief_queue.py defaults` shows them, and `brief_queue.py defaults --kind KIND KEY=VALUE` changes one and commits the file. Links used as examples in the brief remain examples. That command is for the person who queues the brief and stays outside it: a brief is read by the agent that works it, which queues nothing, and `add` warns of a brief whose text tells its reader to queue it. A brief says where its work stops under a `## Stopping point` heading.

The project worker runs `brief_queue.py project-setup URL --revision SHA` after setup. It verifies the input lock, each task's offline receipt and the collector digests of the original artifact inventories. The resulting `handoff.json` names the JDK, immutable revisions and job receipts. If a small inventory was retained only in the collector's patch, the worker reconstructs it and checks its byte count and digest.

Once the plan selects a caller, `original-deployment.json` combines those inventories with its actual launch order. It retains the order on each side, including runtime dependencies. A multi-JAR inventory alone leaves the order open until the worker recovers it.

Setup artifact manifests can include a `members` map of ZIP names to SHA-256s of their uncompressed bytes. On a whole-JAR mismatch the worker compares the executed archive with that inventory. The review names added, removed and changed members, or reports identical contents. Earlier receipts with only selected class hashes retain their limited coverage. The full archive digests still identify both builds.

## Register a prepared comparison index in an as-briefed run

In a running `proofMode=as-briefed` pull-request domain, use the domain workspace and the original setup request.
Here `prove` can create a separate queue entry for each PR. Use this command when the same domain owns the work.

```sh
python3 llm-dlc/tools/brief_queue.py project-register verification/setups/BATCH/request.json --json
```

The admitted durable brief needs a `## Comparison index` table with the case in the first column and
its backtick-quoted `Decision SHA-256` in the last. Include each distinct PR once in setup order.
A case that setup prepared with several tasks on the same pins is still registered once.
Setup may add a case of its own on the exact pins of an indexed one, such as the same landed tests on another JVM.
It stays test evidence in the setup record and is not registered. On any other pins it stops registration.
The command reopens the input lock, checks the parent and landing on the local first-parent chain
and reproduces each executable routing decision from both pinned trees. A mismatched case, digest,
workspace or owner stops registration. A missing object goes back to setup.
The refusal says which check failed. For a digest it names the decision the pinned trees give beside
the one in the index. The decision covers each changed file's Git mode as well as its blob, so an index
written without modes differs for an executable file. The index belongs to the admitted brief:
its owner corrects it, and no case of the batch is registered meanwhile.

The domain entry reserves the case paths. Its workspace gets `comparison.json`, `routing.json` and
an ordered submission record under `verification/project-submissions/`. Repeating the registration
reopens the same files. The command creates no child entries, jobs, commits or reviews.

**Optional caller type check before registering predictions.** A readiness receipt lists runtime inputs
even if the build directory has gone. For a task that recorded the module's runtime classpath, use
`python3 jobs/classpath.py write RECEIPT --module MODULE --side fix --out FILE` with its receipt key or file.
Include the document in a [build job](../jobs/README.md#a-job-of-the-second-format) using the pinned JDK
and prepared inputs. Put the landing jars under `DIR/fix` with the recorded names.
In the same step that rebuilds the pinned jars, run
`python3 jobs/classpath.py lay FILE --jars DIR --m2 "$ITL_READINESS_M2" --to DEST --json`.
Use the returned `classPath.fix` as `CP` for `javac -proc:none -cp "$CP" -d CLASSES SOURCES...`.
Stop before running the caller.
Ask [setup](../jobs/README.md#setup-as-a-tool) for missing inputs. A successful compile supplies no observation.

**Register and measure.**

1. Commit the pins. For each case, design the caller, predictions, challenges and independent controls.
   Write the plan before measurement. Set `verificationBatch` to the observation batch name and row.
2. Run `python3 llm-dlc/tools/brief_queue.py project-setup URL --revision SHA` for the setup handoff,
   then `python3 llm-dlc/tools/project_plan.py check URL --revision SHA`. Use the landed SHA.
   Inspect `firstBlocker` even on exit 0. Describe withheld cases separately.
3. Generate each admitted case's manifest with `python3 llm-dlc/tools/brief_queue.py project-job URL --revision SHA`.
   For a shared batch check that `batch`, `created` and `submitted` agree. Keep the first manifest's header
   and concatenate the complete `rows` in setup order, preserving each `projectParent`. Keep different
   owners in separate batches. Submit with `python3 jobs/pipeline.py submit --manifest FILE`.
   Commit the plans and jobs with their IDs. Use one bounded `python3 jobs/pipeline.py wait --batch NAME --timeout 540 --json`.
   While a background wait runs, do independent work. Avoid parallel sleep loops and reads of live runner workdirs.
   If blocked or timed out, tell the watcher the outstanding IDs and next action. The watcher owns continuation.

**After collection.** A settled batch can contain blocked or invalid rows. Check each comparison separately.

1. Run `python3 llm-dlc/tools/brief_queue.py project-publish URL --revision SHA --stage`. Check for state
   `reported` and compare `manifest.planSha256` and `manifest.receipts[JOB].receipt` with the digests
   of the registered plan and collected `result.json`. Use the staged `review.json` beside the returned
   `report`. Read collected files from the returned `canonicalCommit` when the worker is on another line.
2. For public comparisons match each claim and side in `runs/JOB/observations.json` to the registered
   `plan.json` prediction and the staged verdict. Preserve disagreements. Check the ordered file names
   and digests in `runs/JOB/runtime.json` against `original-deployment.json` on each side.
3. Use `python3 llm-dlc/tools/review_candidates.py worklist --case CASE --prepare --json`. For a new
   [assessment](finding-confirmation.md#preview-and-record), preview with
   `python3 llm-dlc/tools/review_candidates.py preview PROPOSAL --prepare CASE --output NEW_PRIVATE_FOLDER`.
   Give the watcher the path to `request.json` and leave publication to them.
4. On the results page link to the accepted brief at the queue entry’s `copy` path. Label requested step time,
   preparation and total attempt time separately using the receipt's `timing.requestedSteps`,
   `timing.preparation` and `timing.elapsed`. State when a measure is partial, derived or unknown.

## Finite domains and observer controls

Register `observerChallenge` on the claim before submitting its job. State the plausible alternative, the public observation that distinguishes it and an independent control. A scoped preservation claim also names the stronger question still open. Both review formats retain this registration.

For a new public-comparison caller, a plan's `finiteDomains` contains `project-finite-domain/v1` records. Each names an aggregate `claim`, a separate unchanged `control` history, a `deployment`, its `runtimeSha256` and the exact `callerClasses` per side. Register the `parameter` (name and type), `guard`, `selectorArgument` and `histories` (one `question` and typed `selector` per value). Give the ordinary public `trueOutcome` and `falseOutcome`, boolean `prediction` per side, `deterministic`, and `remaining` lists for `symbolicInputs`, `schedules` and `environment`. An optional `strictClaim` retains its own grade. The publisher reads the regular project job's registered arguments, both deployments, control and collected observations. Each selector must occur exactly once. The complete finite answer applies to that guard on the pinned JVM.

For an existing receipt, the `firstEvidence` binding selects the collector job, output digest, original source and versioned rule. The four first-stop replays and the checked-method examples give the full registrations and lookup commands. [First-attempt evidence results](loops/pr-first-attempt-evidence-brief-results.md)

A checked nested-search rule can register separate bounded JVM witnesses in `certificateDetails`.
The [publisher](tools/certificate_details.py) reopens each caller’s source and registration at the
producing revision and checks the ordered deployments and readbacks on both sides.
Keep the witnesses’ finite scope distinct from the rule’s guard and assumptions.

## A brief that delegates rounds

With `proofMode=single-parent` (the product default), the domain session implements the change and proves its PR examples in the same run. Use the prepared comparison and setup receipts, register claims and controls before measurement, submit jobs, and publish the requested evidence. The session can work on another obligation while those jobs run and return to the first after compaction. Request missing preparation through the setup procedure. Brief writing and setup keep their own handoffs.

Inside that domain run, use `brief_queue.py prove URL` in the parent workspace. A call registers the comparison there with no child entry. Repeating it for the same pins and assessment reopens the case. Commit the registration and evidence with your work. When you reach the stopping point, use the cycle’s closing message to summarize the outcome and cite the evidence. For an unsuccessful proof, name the first blocker and what would make a later attempt worthwhile. The existing watcher verdict uses that message, and the same session produces the final run summary. Codex and Claude Code turns disable their native subagent tools in this mode.

For a campaign commissioned to use separate evaluators, the product run is the campaign's evaluator: it commits its work, declares one finite round, and ends its turn. The watcher lands the run, the line produces each review, and the same brief is started again, once, with the round's results. One round is declared at a time, since what a round shows decides the next.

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
- **A review that exists already** is taken with `{"operation": "observe", "review": ".../review.json", "commit": "<40 hex>"}`: nothing runs and nothing is spent. A delegated member whose question is reported already is refused and names the report, so decide which you mean. A repeat of one of your own sealed first attempts is `{"attempt": "reassessment", "assessment": NEW-KEY, "of": {"round": ID, "slot": SLOT}, "reason": TEXT}` (refused for a slot that was sealed `held-by-policy`: such a case is neither retried nor rerouted, so replace the position or work without it), with `"repairInformed": true` when it knows of a repair (it is then labelled assisted). A pull request one of your earlier rounds attempted is refused as a first attempt under a new key, unless that member was refused when its round was released (it attempted nothing); and a reassessment names an attempt of the same pull request. A pull request that an earlier round only observed counts as attempted too: repeat it as a reassessment of the observed slot. A member whose pull request GitHub could not be asked about when the round was released is not refused: the release waits and asks again, and no case of the round starts before every member has its entry.
- **A shared change** (`"workType": "shared-change"`) names what it writes beyond its own case folder in `writes`: shared source under `lib/`, `jobs/`, `examples/tools/` or `llm-dlc/tools/`, or what an upstream project's cases share under `verification/projects/OWNER/REPO/`. One writer at a time is admitted for an overlapping scope, and its landing is held whole if the line changed one of those files since it began. A case that declares nothing lands only its own files, and leaves a shared edit as a proposal as before.
- **A view** says what a case is given of this repository's earlier work on the project: the hint files and the earlier report you name for it. Without one a member has what an ordinary submission discovers. The simplest is the line as it stands with your files named: `"views": {"with-hints": {"mode": "ordinary", "assets": [{"path": ..., "sha256": ..., "role": "hint"}, {"path": ".../review.md", "sha256": ..., "role": "previous-report"}]}}`, and `"view": "with-hints"` in each member that takes it. Only what you name replaces discovery (your hints when you list any, your report when you list one), and a member with an assessment key, which is otherwise given no hint, gets the ones you name. An asset is one file with its digest (list a folder's files each), and a member whose asset is not on the landed line with that digest is refused when the round is released: name what the case needs, the hints and the report, and not every record it might read. The two stricter modes give exactly what they list and nothing discovered: `{"mode": "assisted-assets", "snapshot": "<40 hex>", "assets": [...]}`, and `{"mode": "blind", "snapshot": "<40 hex>"}` for no hint and no earlier report. Both name the `snapshot` they are frozen at.
- **A view hides nothing unless it asks to** (since 2026-12-06). Every worker has the whole checkout, whatever its view's mode: the receipt says `checkout: whole` for a member under a declared view, lists no exposures for it, and names the arms of a pair that were not kept apart (`notNarrowed`). Until then every declared view narrowed its worker's checkout, and in the six cases that ran so it cost more than it gave: a reused setup's record could not be written, files that landed later were missing from disk, a case was refused by a pinned digest, and asset lists grew to 69 files, while no result depended on what was hidden. The narrowing is still there for a campaign whose result does depend on it (a blind arm against an assisted one): `"narrow": true` in a `blind` or `assisted-assets` view. The queue then makes that worker's checkout hold only its view: the project's other cases, the other arm, your own records and notes, an asset only the other view lists, another case's generated brief, and what any run recorded since the snapshot (jobs, results, decisions, later examples) are not on its disk. Other sessions' trace folders (`llm-dlc/traces/`) stay there, because the commit check reads them, and are watched: a worker that reads one is reported. The receipt reports what the worker's own logs show beyond the view (`exposures`). The repository's history, other checkouts, the web and other sessions' logs are detected, not closed: treat a pair with an exposed arm as assisted or unpaired, and don't read a worker's log to decide otherwise. A `single line` row and a `quoted lines` row are yours to judge: one matching line may be a coincidence, and lines of data, table rows and quotations are what two arms that read one pull request write alike; neither is held against the pair. A member that declares `writes` is shown those files as the line holds them, which the receipt reports as a `declared` exposure, so keep a shared change out of a blind arm. The view mode `fork` is not declared any more (it was never built): a session that starts from yours is your family's setting, not a view.
- **Notes the workers must not find** (a pre-registered question, a case card, a grading note) are sealed, not committed. Write the note outside the checkout (under `~/.cache/in-the-loop/`: jj takes every file of a workspace into its working-copy commit, so a note written inside it is refused), run `python3 llm-dlc/tools/worker_view.py seal PARENT NAME FILE --until ROUND`, then commit the `sealed.json` it wrote. The line holds a salted digest, which fixes what you wrote and when without letting a short note be guessed, and the queue publishes the text and the salt when that round is sealed. A note sealed until a round you never declare stays a digest: `worker_view.py list PARENT` shows what is still sealed. `worker_view.py show PARENT NAME` reads it back.
- **Who works your cases** is your family's to say, or the round's. Without a word a member has the pull-requests kind's defaults. `"settings": {"domain": {"client": "claude", "model": "claude-fable-5-2", "effort": "xhigh"}}` at the top of the declaration is for the whole round, and the same table on a position is for that position; the phases are `generate` (`client`, `model`, `effort`), `setup` (`model`, `effort`) and `domain` (`client`, `model`, `effort`, `session`). The watcher or a person can set the same for every round of your family (`brief_queue.py families set KEY members.PHASE.FIELD=VALUE`), under what you declare. Each member is given what it resolved to when the round is released, and `brief_queue.py rounds` shows it. Name a phase's client, model and effort together: a member whose phase resolves to three that do not go together (Claude Code with a Codex model, or with Codex's effort `ultra`) is refused when the round is released, with the three and the reason, and nothing is submitted for it.
- **One proving session for your cases** (`"domain": {"session": "family"}`): the proof phases of the round's cases are turns of one session for each client, one after the other, and each case keeps its own run, review and row of the receipt. The session knows the cases before it, so such a case is labelled `assisted`. A `blind` member, or one whose view asks to narrow its checkout (`narrow: true`), cannot ask for it, since the session's one checkout is not narrowed to a view and the session knows the cases before it: `delegate` refuses the declaration, and such a member works in a session of its own (`"session": "fresh"` on its position) also when your family's settings name a shared one. A proving session's key (`FAMILY/CLIENT`) in place of `family` goes on in a session an earlier family kept. A case of the session that is set aside before its turn has landed keeps the session, and the cases behind it wait until the watcher has said what becomes of it.
- **A proving session that starts as a fork of your own session** (`"domain": {"session": "parent-fork"}`, usually set for the family by the watcher): the round's first case forks the session your last leg ran in, compacts the copy and works in a workspace of its own; nothing writes to your session. The cases run on your client, and on your model and effort unless the family names its own. Under `forkLife: round` (the default) each round forks you afresh, so what you write and conclude between rounds reaches the next round's cases; under `brief` one fork serves all your rounds. A case under a view that asks to narrow works in the whole checkout all the same (its receipt says the view was not applied), and a `blind` member keeps a session of its own. What a fork should know beyond your conversation belongs in a committed file: the family's record of its forks, `llm-dlc/loops/forks/FAMILY.md`. Keep its first section (what the brief is after, what is settled, conventions, where things are), and when a round is back, curate the entries the queue names: check each story against the records, trim it to about 40 lines, mark what is settled, then `python3 llm-dlc/tools/fork_record.py curated FAMILY SESSION`. Don't edit between the `facts` markers: the tooling rewrites them.
- **If your session began as such a fork** (your first text says so): work only in the checkout it names, never in the brief's workspace your inherited conversation mentions. Read the family's record first; it is guidance, not a script. Before your turn ends, write the story of the case in `CASE/fork-story.md` under the four headings your text gives, and commit it with your work. Before you solve a major snag, look in the record for an earlier fork that met it; read past sessions through their published forms only (`llm-dlc/traces/ID/summary.md` and `logs/`), never a raw transcript or a Codex rollout, and when that is not enough ask the past session: `python3 llm-dlc/tools/fork_record.py ask FAMILY SESSION --question-file FILE --case CASE_FOLDER` (one answer, counted in your case's cost; it can take minutes, so run it as a background task, one question at a time; a flagged session is never asked).
- **A hint is most of what a member's session starts with.** The session that works a member is new: it holds the project prompt, the generated brief and your hint, and nothing of what you know. Write the hint for that reader. Say what the change is meant to establish, and put each thing you ask for as a property each revision should have, with the call that observes it. Name every file, step and assessment key for what it establishes, not for the looking it does or the method under study. Leave raw material out: link a diff, and give a listing of bytecode, a class file's bytes or any long output as a file's path and SHA-256 with a line on what it shows (a file the view lists as an asset, or one the member makes with `python3 llm-dlc/tools/case_material.py keep --to FILE -- COMMAND`). `python3 llm-dlc/tools/case_material.py check FILE` reads a hint for the three, and `delegate` repeats what it lists as `wording` in its answer: that is advice, and the stage is not refused. The project prompt asks the member for the same, and the brief author's texts ask it of each case. The reason is in [VF-061](../verification/findings.md): two new member sessions were stopped by the provider's filter minutes into one case each, why is not known, and this costs nothing whichever reading of it is right.
- **`policy`** `{"budget": "seal"}` returns the round with what it has when the spend limit stops it; the default parks the round until the limit changes. **`exclusive`** `{"through": "5"}` keeps other briefs from a turn until your round 5 is sealed.

What comes back is `results/SEAL.md` and its receipt beside the declaration: every declared position with its outcome and review, each blocker exactly as the line recorded it, any exposure, and the round's cost. A blocked, refused or budget-stopped member is in the denominator, never dropped. A member that is `held-by-policy` (a provider's filter stopped its run) is not a blocked case: nothing repairs or returns it, and it is neither retried nor rerouted. Replace the position with another pull request, or decide without it; don't declare a reassessment of the same material. A member that your round sealed as blocked stays with that round: when you have what unblocks it, declare it again as a `reassessment` that names the slot, which gets a folder and a setup handoff of its own, and never pin a file of the blocked attempt that the line may write again. `reported` means the review is landed for that exact question; read it for what it proved and what it left open. A campaign's whole plan can be checked without starting anything: `python3 llm-dlc/tools/rounds.py forecast FILE` reads a list of rounds and prints their sizes, the unique comparisons, the first-attempt memberships, the evaluator phases and the handoffs. [Records and rules](specification.md#families-and-rounds)

### One fork owns the proof work for each PR

An assisted product batch can give each PR one assessment covering its agreed obligations and let a single fork work through the batch. Declare the pins, controls, permitted shared writes and stopping conditions once. If the proof boundary changes, use `project_plan.py revise` to register the new prediction and control before gathering their evidence. Keep the initial attempts, counterexamples and reproducible blockers in the case. The parent gets the sealed batch when its positions have dispositions.

Select the proof mode on the parent queue entry. Both of these commands apply to a brief already on the queue. The same key works with `add` or as `queue.proofMode` in a new brief’s front matter.

```sh
python3 llm-dlc/tools/brief_queue.py set BRIEF proofMode=two-pr-fork
python3 llm-dlc/tools/brief_queue.py set BRIEF proofMode=single-parent
```

The queue ships named presets for the concurrency proof library and concurrency transfer study in `brief-kinds.json`. An entry’s own setting takes precedence. The product default is `single-parent`. The compatibility setting `as-briefed` uses the brief’s texts and its existing round and family settings. The domain start and continuation texts use the selected mode, including when the brief supplied its own texts. Each domain leg records its mode. The loop appends its instructions to the first and subsequent cycles beside the saved message, including on return from a round. A setting change takes effect at the next queue launch of the parent domain session. A staged or released round keeps its policy across later setting changes. In single-parent mode a new round may observe existing evidence. Staging new delegated proof work requires a different mode.

Two-pr-fork sets the assisted members’ session, lifetime and capacity together. Blind assessments keep separate sessions. For a campaign using `as-briefed`, the equivalent lower-level family settings are:

```sh
python3 llm-dlc/tools/brief_queue.py families set FAMILY members.domain.session=parent-fork members.domain.forkLife=brief members.domain.openCases=2
```

New members of a brief-lived parent fork default to two open cases. With `openCases=1` the fork finishes one PR at a time. With `2`, when the first PR's agent has stopped successfully with committed work and outstanding jobs, the dispatcher can give the same session a second authorized case. It first lands the waiting run's committed progress under the ordinary scope and conflict checks. The queue records a job checkpoint and keeps the assessment open. When its jobs return, the dispatcher reacquires the workspace, restores the case's own producer scope and resumes its run. A failed intermediate landing keeps the checkout assigned to its owner. One model turn uses the workspace at a time. Blind arms use their separate sessions.

A worker can take another leg for unfinished technical work within the same assessment. Commit the next action in the case notes and `touch "$ITL_CASE_CONTINUE"` before ending the leg. The request applies to that leg alone and the next technical start goes through the configured admission budget. Job returns use the existing job continuation. A normal finish lands and publishes the case once. Use a new assessment for an independent transfer trial. The parent is needed again for a new campaign decision, an exhausted budget or a blocker outside the delegated scope.

`brief_queue.py status --json` exposes the waiting entry's `jobCheckpoint` with the session, landed commit, leg count and time. Queued switches are decided from current job state and capacity, so an isolated short wait with nobody ready incurs no intermediate landing.

## Worker handoff

When readiness metadata lives in private storage, the [handoff](tools/project_evidence.py)
supplies the isolated worker with a `workerReceipt` under the job input digest.
It includes the last offline result and the required runtime, archive and dependency bindings.
Admission and publication rederive that subset from the verified receipt and use the full
bundle for provider checks. A mismatch calls for refreshing the handoff. The worker needs
no private metadata-store access.

For a changed direct Maven runtime dependency, intake asks which class a downstream JVM actually loads and from which archive. For changed service merging, check the published bundle's descriptor, enumerate and instantiate the provider, and check its defining archive. Register an unchanged public call or a second provider on both revisions. Test-scoped dependencies keep their build consumer. The proposed observation in `routing.json` guides the caller author and needs its own measured result.

The project queue belongs to the default jj workspace. Submitting from another workspace sends the pinned comparison to that watcher. The submission prints a batch ID. `brief_queue.py assembly --batch ID` lists each input position, its comparison, its report and any blocker. A watcher can opt in to the measured single-host settings with `brief_queue.py assembly --measured`. It uses two setup slots, one generation slot and one proof slot. The policy's spend cap counts what each phase's turns reported, with a reservation for a phase that has reported nothing yet, and `brief_queue.py assembly` shows where it stands. A wave runs from submission to its last publication on the watcher's polls alone: the dispatcher lands a phase that ended by itself, continues one whose jobs are back, and calls the watcher for a run that did not end by itself or a landing that was refused. An entry with a named blocker (a frozen routing that leaves the change open, a setup handoff the domain gate refuses) is set aside in the queue's dead-letter list and asked again after each landing; `brief_queue.py list` shows the list and what a person can do for each entry. [Controls](../jobs/README.md#concurrent-proof-workflow-jobs) · [Measured results](loops/in-the-loop-proof-assembly-line-brief-results.md#throughput-and-operating-point)

The watcher writes that handoff when it lands setup. The project agent freezes `plan.json` beside `comparison.json`, with the URL, parent and fix IDs, caller-visible summary, questions, and one row per claim. Each row names its role, statement, domain and independent basis. A numbered-target row names its task on each side. A public-comparison row uses the public caller's question ID and expected results. Its route names the asset directory, setup task and kind, `numbered-target` or `public-comparison`. An explicitly blocked claim records its first operation and the evidence for the stop. The agent can request a missing task with `jobs/setup.py add` and reopen the same pair. A plan can name a separate pinned build in `sourceSetup`, using the same fields as the comparison’s `setup`. The public handoff checks both locks and names the original record. Register the source-build domain and any support dependencies with its claim.

The plan looks its tasks up by name: `route.setupTask`, and `environments.ROLE.task` for each role. A setup prepares each under that name, and its landing writes the handoff only when every name is accounted for: a ready task of that name, or a mapping the setup recorded (`python3 jobs/setup.py map REQUEST --case C --plan-task NAME --task TASK --by WHO --why TEXT`) to a ready task whose own receipt meets what the role needs. The handoff carries the mappings as `serves`, each with the name of the record `map` kept of it (a mapping without that record is none), the gate takes the mapped task and names it in its answer (`servedBy`, `routeServedBy`), the review lists it, and the proof job runs on it. A name that nothing serves, or a mapping whose receipt falls short, stops the setup's landing with both names and what is lacking (`setup-stop.json`), and the same reason is the gate's. A plan's `environments` may also pin the JDK a role runs on (`match`, `version`, and optionally `vendor`, `treeSha256`, `jdkId`): the setup takes those pins as inputs (`setup.py expand` reads them into the request, and an exact release becomes a tool of the case), `setup.py record` fails while the JDK a role would run on is not the pinned one, and the handoff is checked where the setup lands. A handoff on which the gate would admit no claim, or one that cannot be written, sends the setup back to its agent once, in the same session, before the entry is set aside. A task under the plan's own name is held to its role by its receipt as well. A task the request asks for and could not make ready, or one that is ready and short of its role, is withheld: where every claim needs it (the route's task, a role every claim requires itself or through its control) the setup does not land as complete, and otherwise the questions that do not need it proceed. [The rule and its states](../jobs/README.md#setup-as-a-tool)

A later phase can revise the plan. `plan.json` is the plan in force, and every gate and the review read it. `python3 llm-dlc/tools/project_plan.py revise URL --phase setup|domain --run RUN --what TEXT --why TEXT` takes the successor whole (`--plan FILE`) or renames a task wherever the plan names it (`--rename-task OLD=NEW`), checks it as a plan is checked, and records it beside the plan: `plan-revisions/frozen.json` keeps the plan as the generate stage froze it, byte for byte, and `plan-revisions/N.json` says what revision N changed, of which kind (`task`, `environment`, `observation`, `other`, and the registrations `prediction`, `control`, `question`, `check`), why, and which phase and run made it. A revision never changes the pull request, the two revisions, the routing decision or the assessment. A revised plan is changed again only by a further revision: one edited in place is refused where the registered plan is read (the gates, the handoff, the review), and so is a record whose account of what it changed is not what the two plans show. A plan that was never revised has no such anchor: the first revision keeps what is on file as the frozen plan. The review names the revision in force and lists each revision with its reason, and `project_plan.py show URL` prints the same.

A revision that changes a prediction, a control, the question or how a claim is checked is a registration, made before the evidence for it is gathered. How a claim is checked is the strict attempt's assumption, assertion and replayed inputs, the tasks or the deployment a claim is proved on, the roles it requires and which batch the review collects; a change the tool does not know is one too, so that only a task's name, an environment, where the caller and its runtime are and the plan's description of itself are not. The record lists the results already collected for the claims it touches (finite observations, target and caller-target receipts, a strict attempt's verdict), and a revision made after any of them is labelled, in the record and in the review; the publisher labels again from the attempts it collected (those with a finish time, against the time the revision's record gives), since a workspace can revise before a result has reached it. An attempt made under an earlier plan is graded against that plan in the review, for its finite observations: a prediction revised after an attempt contradicted it keeps "unexpected difference" on the page beside the later match. That grade holds the attempt's own outcomes to the earlier predictions and does not check its artifacts' binding to the setup again. Nothing asks a phase to look for revisions: a setup prepares what the plan asks, and may instead revise the plan to name the task it prepared, in which case that task's receipt is held to the plan's role exactly as a mapped one is.

A setup records where its tasks keep the archives they build when that is not the side's own folder (`python3 jobs/setup.py staged REQUEST --case C --task TASK --at main`, or `staged` on a row of the task's `artifacts-SIDE.json`). The handoff repeats it, and the proof job finds each archive through that record.

A public comparison can register the same invocation's stdout, files and exception chain alongside its primary outcome. Set `stdoutBytes` to canonical base64, including `""` for empty output. Under `files`, map each path relative to the fresh trial directory to its SHA-256 or to `null` for absence. A directory or symbolic link at that path refutes either prediction. On a `throws` prediction, `causes` lists the observed exception types from the outer exception inward, up to 16 throwable objects. Each declared field participates in the finite JVM verdict. The separate change-plan verifier currently accepts return values and exception types for these callers. A paired conclusion requires independent readbacks covering the full prediction. [Spring Boot T05.4 registration](../verification/merged-pr-links/t01-t10/t05-effects/comparison.json)

A public caller history and its project claim can select a named `deployment` from the frozen runtime manifest. This lets a working processor path and its missing-dependency control use the same caller bytes. The collector retains the JVM exception type chain and the binary name of a missing class. Publication checks which deployment actually ran each selected history.

When checking an additional provider from a dependency, name the original project class in `route.provider` and include both classes in the deployment’s `providers`. If a question specifies `callProviders`, include the original class on each call that checks the dependency. Use a receipt-selected classpath and pin the runtime file. The publisher verifies the dependency’s path and digest in the very bundle the job ran on (or, for a rebuilt-input dependency with `"bundle": null`, inside a verified `operation.door.held` tree attested by both the readiness receipt and the observation job's `reads`). A hand-written path or a replacement for an original JAR cannot qualify as a supporting provider.

A plan may also name a `formalAttempt` with its checker entry, assumptions, assertion and independent JVM inputs. A receipt-bound change-plan job runs it on the same original JARs and records each side’s first checker operation and JVM readbacks. For an exact `public static (I)Z` Boolean predicate over a finite signed `int` guard, a fresh plan can omit `replay.main` and preregister `parameter`, `selectors`, `expected`, `providers`, `batchMode` (`"claims"` whole-guard + false-postcondition batch by default, or `"selectors"` `(I)Z` specialization + false-postcondition control) and a distinct `independentControl` under `controls/` ([`project_formal_predicate.py`](tools/project_formal_predicate.py)). The ordinary `project_worker.py` job then runs direct `jvmcontract replay` in a fresh JVM per selector, checks the independent public Java control with `-Xlog:class+load` origin bindings, executes the strict native batch and qualifies both sides during `brief_queue.py project-publish` without a handwritten replay launcher or follow-up control runner:

```json
"formalAttempt": {
  "claim": "D01.law",
  "entry": "FieldLaw#reciprocal(int)",
  "parameter": "choice",
  "assume": "choice >= 0 && choice <= 1",
  "assert": "result",
  "selectors": [0, 1],
  "expected": {"parent": [false, true], "fix": [true, true]},
  "unwind": 32,
  "maxArrayLength": 96,
  "providers": [
    {"role": "caller", "class": "FieldLaw"},
    {"role": "module", "class": "org.springframework.data.elasticsearch.core.query.SimpleField"},
    {"role": "control", "class": "FieldControl"}
  ],
  "independentControl": {
    "class": "FieldControl",
    "source": "controls/FieldControl.java",
    "sourceSha256": "<64 hex>",
    "field": "property",
    "summary": "Retrieve a fresh descriptor from a real HashMap; require lookup agreement, reflexive equality and non-null inequality."
  }
}
```

Register the module and dependency providers at their exact classpath positions in `runtime.json` under `deployments.pins.providers`. The publisher checks the control JVM against those positions and checks each provider reached during replay. At least one original module must be reached. Put the control in the single registered source file. A control may call the predicate to compare its answer with an independent operation, such as a real map lookup. The worker checks for an upstream method reference and the publisher checks the observations. Review the control source to confirm that the independent operation determines whether the check passes.

A follow-up numbered target can qualify that same predicate on the original caller bytecode. The comparison’s `caller-target.json` identifies the frozen plan, earlier native receipts, target sources, bounds and controls. The publisher checks the ordered upstream dependencies against the original setup, verifies the target receipt and applies the registered oracle to the independently observed JVM inputs. The review retains both the prior readbacks and the new formal result for each revision. A case may link supporting upstream tests and its remaining obligations from `evidence-notes.md`.

Copy the native receipt’s complete `callerClassSha256` map into the target’s `previousReceipts[side].callerClasses`. A packaged class uses its JAR member name, such as `org/example/Reader.class`. When a public history registers `preparedClasses`, copy the same per-revision pins onto its plan claim. The job checks agreement before it runs.

The worker runs `brief_queue.py project-job URL --revision SHA`, submits the printed manifest with `python3 jobs/pipeline.py submit --manifest FILE` and commits it with the job. After collection, `brief_queue.py project-publish URL --revision SHA` verifies the outputs and renders the review. The watcher checks the same review at completion. A qualified target receipt, a finite JVM observation, a setup receipt and an open checker obligation are shown separately. The job ledger retains earlier attempts.

A review job measures and then qualifies. A later job of the same comparison takes an earlier attempt's JVM observations in place of measuring again when nothing they rest on has changed ([`project_reuse.py`](tools/project_reuse.py)). Before it measures, the worker computes a measurement key from the records themselves: the plan and the handoff by digest, the JDK, every deployment's ordered class path with the digests of the bytes laid out for this attempt, the caller's sources, the inputs (the comparison as measured, fixtures, Java adapters), the launch manifest as executed, the archive each provider class must load from, and the measuring code. An earlier attempt is taken when it recorded the same key, its collected receipt vouches for its execution record, `observations.json` and `runtime.json` by digest, and those records bear the key out, down to one observation for each history asked. The records are then copied into the new attempt byte for byte, no history is run, and `execution.json` says what was taken and from which attempt (`measurement.reused`, with who measured). Anything missing or different means new measurements, and the attempt names the field that differed (`measurement.measuredAnew`). A repair of a case's qualification adapter alone therefore runs no JVM readback again: jsoup #2615's third review job repeated all 24 of its second's on 2026-12-04, with only the adapter changed. Never taken: a deployment with a service, a route with discovery, an attempt that recorded no key, and two earlier attempts with one key whose observations differ. `ITL_FRESH_OBSERVATIONS=1` in the job's step asks for new measurements outright. The build is still repeated and its class paths bound in every job, and the strict checker's attempt is run again: the checker is built from each job's source commit. Publication checks a reuse against the earlier attempt's own collected records, and the review says which attempt measured.

A case's own Python helpers are loaded by path ([`case_helpers.py`](tools/case_helpers.py)): `case_helpers.load(PATH)` gives the module in that file under a name made from its path, and puts nothing on `sys.path`. A case's script may still import by name a module that exactly one shared file carries (`project_evidence`, `classpath`, the `targets` package). An import of a name several files of the checkout carry, or of a file of the case's own folder, is refused with the files and the line: by `project-job` before it writes the manifest, and by the worker before it measures. jsoup #2615's second review job wrote `from measure import trace`, got `llm-dlc/tools/measure.py` in place of the experiment's file of that name, and failed after its measurements had run.

For a cohort submitted in one verification manifest, the plan can name its `verificationBatch` with the batch `name` and the comparison's `row`. Publication follows that row's complete job history and checks that each collected job names this comparison.

Project-specific hints can live in `hints.md` beside their source review. Later submissions for the same repository name these files in their comparison record. The worker checks the hint's module, release family and substitutions against the new artifacts before reusing it. A hint is written as a parent writes one for its members ([A brief that delegates rounds](#a-brief-that-delegates-rounds)): each point as a property each revision should have, names for what they establish, and raw material in files named by path and SHA-256; `python3 llm-dlc/tools/case_material.py check hints.md` reads it. [Worked reviews and setup limits](loops/in-the-loop-project-pr-proof-workflow-brief-results.md)

### Exhausted unwinding and retries

Read the [checker verdict](../lib/README.md#proof-output) before the loop list.
An [exhausted unwinding](../lib/README.md#when-unwinding-runs-out) can also occur on a path
covered by a proved invariant. For an open attempt, a gap reached only after that loop may
disappear when the checker follows more iterations exactly. Preserve the stopped receipt.

- For a [numbered task](../examples/tools/targets/README.md#a-numbered-target), repair preparation and
  retry the frozen key. Register a different bound or startup assumption as a new scope.
- For a public caller the [worker](tools/project_worker.py) defaults to unwind 32 and array bound 96.
  Check the actual bounds and `exhaustedUnwinding` in the attempt. When every loop supplies a covering
  bound, [the reader](tools/project_evidence.py) offers the largest in `offeredBounds.unwind`.
  A loop without a known count can leave no offer.

For a public caller that hit the limit or summarized an initializer, register
`project-caller-target/v2` in `caller-target.json` with `previousBounds`, `bounds` and a `reason`.
Keep or increase unwind, meeting any offer, and queue the standard project job.
[Qualification](tools/project_caller_qualification.py) checks the original JARs, caller bytecode,
precondition, assertion, array bound and independent JVM predicates. Keep the input domain
and classpath order fixed. A refutation requires JVM replay or the independent original JVM
returning false on the same integer witness. The review links both receipts.

The [Commons Codec #455 registration](../verification/projects/apache/commons-codec/455/7ab7a26bde60a0de8ab8b67a51844247ad321fed-1b087286f8b755a8c9776670d424f693b2e21e4e/assessments/strict-hex-1/caller-target.json)
increased unwind from 32 to 96 while retaining the array bound of 96. The initializer needed 65 iterations.

For a quick check run `python3 llm-dlc/tools/test_exhausted_unwinding.py`.
It uses a simulated checker and compiler. The [retry test](tools/test_exhausted_unwinding.py)
accepts 65 and rejects 48 when the receipt offers 65.

### Conditions inherited from setup

A review states what its setup did to the build it rests on. Where the setup turned the project's own verification of its inputs off, built on a tree whose files differ from the pin, or built against an unreleased input rebuilt from its own repository, the setup record carries a condition on that task, the handoff repeats it, and the review lists it under *Setup conditions* with the setup receipt. A claim that depends on what such a condition touches says so in its own text.

## What a review says first

Read the PR’s own question against the registered predictions for **both** revisions.
Check each side’s evidence, bounds and independent controls before calling a change a fix.
For a stopped loop, [check the retry registration](#exhausted-unwinding-and-retries).
A refuted parent can be the expected reproduction. A failed control can leave the change open.

- For a numbered target the [collector](tools/project_review.py) requires a reproduced
  counterexample or a non-vacuous proof. An unqualified checker answer stays in the receipt.
  The review side stays open and names the blocker. If the same registered side already has a
  qualified answer, a retry that repeats it without qualification or reaches no answer leaves the earlier
  receipt in force. The retry lists its own blocker and receipt. A retry with the opposite verdict,
  qualified or not, stops collection. An earlier answer that did not qualify blocks nothing. A later
  qualified answer replaces it, whatever it said, and the earlier attempt stays listed.
- For [finite observations](tools/finite_review.py) check the registered histories and controls.
  For a [caller proof](tools/project_caller_qualification.py) check the class bindings and JVM readbacks too.
- For a [bounded change](#consumer-evidence) inspect `changeOutcome` and the uniform property separately.
  The [assessment](tools/project_assessment.py) projects qualified sides into questions.
  The [headline](tools/review_findings.py) summarizes them. Follow the [individual findings](#findings-in-a-review)
  for other behavior observed on the same revisions.

### Prepare a review from verified outputs

The current publisher prepares a review privately. A queued job with an empty reason has one open attempt awaiting its receipt. Collection supplies the original receipt and its verified outputs. If rendering fails, the prior JSON, Markdown and retained members stay visible. The same evidence can be reopened after the renderer is corrected.

`review_preparation.freeze(root, pair, view, directory)` records the comparison, assessment, plan revision, batch, source commits, receipts and output digests. Pass that directory and a fresh destination to `review_preparation.prepare(frozen, destination)`. It returns the review and a manifest naming its input digest and every prepared member relative to the case. A changed registration or missing frozen output prevents delivery. The current single publisher installs the validated members under its existing publication lock. [JUnit and Resilience4j rehearsal](../verification/experiments/run-operations-recovery/reviews.py)

To publish a single historical public-comparison job in a separate assessment of the same pins, copy its numbered plan and register a `retainedAttempt`. Name the source `assessment`, numeric `revision`, repository-relative `comparison` and `plan` paths, `planSha256`, `job` and `receiptSha256`. The plan path is the source assessment’s `plan-revisions/N.plan.json`. The successor may change its assessment, entry, brief, summary and prior-work description. Supply the handoff the job executed and the case-relative fixtures named by the registration. The normal collector verifies the job’s original owner and digests, reads every case-owned output and qualifies it against the original predictions and controls. A later attempt in the historical batch does not enter this delivery. [Original-receipt regression](../verification/experiments/event-driven-commits-hardening/inputs.py)

### Consumer evidence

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

### Findings in a review

A review often finds more than the pull request's own question, and its first lines, after the summary, say so. They are generated from the claims and their observations ([`review_findings.py`](tools/review_findings.py)) and never written by hand. They say what was registered and what was observed, and conclude nothing more. Under *What this review found*, in this order:

- **Changed by the merge, and registered as a defect.** Each `Remaining defect` claim whose two revisions gave different observations, with the claim's own statement and what the parent and the merge each did. It is a candidate regression until someone has classified it. The page does not decide: the difference may be the defect, or the change at work beside a defect it left, when one observed string carries both.
- **Not as predicted on the merge.** Each other claim whose fix side did not bear out its prediction while the parent bore out its own, with the prediction beside the observation.
- **Left in place by the pull request.** Each `Remaining defect` claim both revisions observed the same.
- **Registered as a defect, and observed on one revision only.**
- **Registered as a defect, and not observed as predicted.** A `Remaining defect` claim a revision did not bear out is never headed as a defect that was seen, whatever the two observations are and whether or not the record kept that revision's value. A predicted regression that showed with another value than the predicted one is here too, to be classified, and not among the regression candidates.
- **Not as predicted on either revision.** Where a control is among these, the page says the harness or the fixture is the likelier cause. A control that fails on the fix side alone gets no such sentence: that is the change reaching it.

Then the pull request's own question, worded as the comparison it is: "the bug reproduced on the parent, and the fix holds on the merge", "the change was observed as predicted, on the parent and on the merge", "the property held on the parent and fails on the merge", "open on both revisions". The line never says a bare "refuted" where the fix held. A side that threw where its prediction expected a value, or another exception than the one predicted, is said as that ("the parent threw `java.lang.NoSuchMethodError`, which its prediction did not expect") and not as the bug reproducing or the property failing: a fixture that stops is no evidence about the change. A prediction that matched on both revisions while its verdict is not established says so. What each claim covers and what stays open are below, as before. An open pull request's fix side is called the submitted revision. A `Remaining defect` claim nothing observed heads nothing: it is an open claim. `primaryOutcome` in `review.json` keeps its word (`covered`, `refuted`, `open`) for the tools that count it.

**Every finding is a candidate for the register by itself.** A publication from 2026-12-04 on writes them as `findings` in `review.json`: each `Remaining defect` claim, each claim the fix side did not bear out, and each question the plan put to the maintainers, with the claim, what each revision was observed to do, the evidence and an id (`RC-` and ten hex digits, made from the pull request, the two revisions, the kind of finding and the claim). The id is the same however often the review is published, and in a later assessment of the same pair that keeps the claim. [`verification/review-candidates.md`](../verification/review-candidates.md) lists the candidates of every published review, read from each record's claims, so a review published earlier is listed too; a landing renders the page again, and `python3 llm-dlc/tools/review_candidates.py list` prints the same with its counts. A finding of an earlier assessment that the newest review of the pair no longer shows stays listed, and says so. A record that cannot be read as a review (a claim that is no table, revisions that are no table, a missing field) is named on the page and stops neither the list nor a landing.

**What a candidate is, once someone has decided:** `python3 llm-dlc/tools/review_candidates.py classify ID --as KIND --why TEXT [--evidence LINK] [--entry N]`, with KIND one of `regression` (introduced by the change), `left-in-place`, `artefact` (the harness or a fixture), `intended`, `question` (for the maintainers). The decision is kept in `verification/review-candidates.json`, which no publication writes, with who made it and the observations it was made for; a candidate whose observations have changed since is asked again. An unclassified candidate stays on the page until someone has decided, and a regression candidate on a merged revision is listed above the rest. The historical register of upstream investigations is VF-065 in [`verification/findings.md`](../verification/findings.md): `--entry N` says which of its entries holds a candidate, an entry that cites a candidate's id is recognised without the command, and a candidate the register holds is listed with its entry and not again. An agent prepares a report and its reproduction; the user files it or decides not to.

[Confirm a finding](finding-confirmation.md) in the existing domain session for each new Refuted claim on the compared revision. A correctly predicted remaining defect also triggers this check. A question or a parent-only failure alone does not. The worklist preserves registration and review status independently. The same v1 decision document supports append-only assessment revisions and separate human filing choices. An explicit, fresh breach with a legal supported witness and control is required to count demonstrated external impact. A narrower successor omitting a case leaves the older observation at its original scope. See the [pilot](../verification/experiments/finding-confirmation/README.md).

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

For an exact observation build the handoff first considers the case's build JDK, then the matching
installed trees in the named task's input lock. A single match supplies the caller and checker launcher.
If more than one alternative matches, register `jdkId` or `treeSha256` to identify it. A separate
`buildJdk` in the handoff identifies the toolchain used to build the original artifacts. Each runtime
role that uses the alternate launcher needs its verified tree in that task's readiness receipt.

For a public comparison, set `route.runtimeSha256` to the SHA-256 of the registered `public/runtime.json` bytes. Commit those bytes at the route's asset path. Run `python3 llm-dlc/tools/project_plan.py check URL [--assessment KEY]` during generation to check the registration. The queue repeats the check before setup and identifies the missing path or invalid control references. The worker and publisher check the JDK, ordered classpaths, provider indices, launch options and dependency identities on both sides. A rebuilt project JAR needs an attestation from its registered setup digest to the executed digest on the same side. Every public caller requires its observation role, and every numbered target requires both the checker and observation roles, including when a claim lists fewer roles.

Every history starts in a new JVM whose default charset is UTF-8, whatever the machine's locale is.
For a claim about text that the product reads with the JVM's default, give the deployment `"fileEncoding": "ISO-8859-1"`
or another single charset name. Its histories then start with that name in `file.encoding`. Register a second
deployment on the same class path without the option when the UTF-8 default is the control.
A JDK may ignore a name it does not support, and from JDK 18 only `UTF-8` and `COMPAT` are documented.
The caller therefore returns `Charset.defaultCharset()` with its answer. Use a runner whose release honours the name.

A history's environment holds the launcher's own `PATH`, `HOME`, `TMPDIR`, `TZ` and `LANG`, a service's variables
and nothing from the machine. For a claim about a setting that the product reads from the process environment,
give the deployment `"environment": {"NAME": "value"}`. Its histories then start with those variables as well.
The launch refuses its own names and the ones a JVM or its loader reads, such as `JAVA_TOOL_OPTIONS`, `CLASSPATH`
and `LD_PRELOAD`: any of them could change which classes run on an unchanged class path.
Register a second deployment on the same class path without the option when the unset variable is the control.
The caller returns what `System.getenv` gave it with its answer.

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

The [protocol reader](tools/project_protocol.py) selects the execution by the collector’s sealed
output names. It requires one `result.json` under `model-runs/JOB/` or the assembly worker’s
`runs/JOB/protocol/`. Without either the attempt stays open. Two records make it ambiguous.
A local copy cannot settle the question.

For the two-actor ownership model, a protocol registration can set `successorCover` to `one-slot-permission/v1` and pin both the permission checker and its coverage library in `inputs`. The model records a predecessor and action on each step. The publisher verifies the complete labelled relation and the invariant at every reachable prefix. The resulting `operationCountBound: null` applies to the abstract model. [Model and registration](../examples/650-reference-array-atomics/protocol/protocol-question.json)

### Conditional compiled steps

A public comparison may name a case-owned `route.frameQuestion` with schema `compiled-pool-link-transfer/v1`. Register the repaired side, subject, role-specific tasks, initialized receiver, array coordinate, two private frames, actor and identity choices, unchanged caller controls and falsifiers. This profile begins after a marked exchange. It admits the releaser's reference store to local 1 and the peer's strong reference-array CAS under sequential consistency. The worker records its bound instructions, the five prefixes of each actor and pool case, and projections for the old and fresh installations. [Registered example](../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-4/frame-question.json)

The publisher reads the fulfilled collector attempt at its source revision. It checks each enabled actor and intermediate state, the full one-slot model, the bytecode and JDK accessors, both control-side observations and the missing-edge and substituted-mark refusals. Its Markdown and `qualifiedQuestions` row give the conditional verdict. `conditionalFrameTransfer.publicEntry` gives the first operation still open from the public caller and its receipt. The strict paired-proof count retains its original meaning. [Publication checks](tools/project_frame_transfer.py) · [Collected result](../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-4/frame-readback.json)

The `compiled-pool-link-transfer/v2` profile starts at the clearing exchange. Register the two actor assignments, empty and occupied initial slot, both peer identities, return type and defining loader. The case records the original JVM loader observation, class bytes and all three orders of exchange, private store and competing CAS. The publisher checks the failed CAS and empty exchange labels, the saved installation's origin and the registered projections at each endpoint. The subject index carries the covered prefixes and transitions, the first instruction beyond each frame and the whole-caller scope. The registered callback projections describe the continuation after those endpoints. [Jackson exchange review](../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-5/review.md)

The `compiled-double-release-entry/v1` profile starts two original release frames at the clearing exchange. Register the empty and singly installed cells as separate claims, each with its own independent control. Retain the original classes and loader observation, both active and suspended frames, and the order in which the actors reach normal return or typed entry. The publisher independently checks enabled steps and path multiplicities. The subject index binds each claim to its own counts, collector, first public-entry blocker and remaining assumptions. [Qualification code](tools/project_callback_entry.py) · [Jackson review](../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-6/review.md)

The `compiled-public-release-entry/v1` profile starts two calls on the same initialized receiver at instruction zero. Register the stable field loads, actual handle and receiver coordinates, occupied and empty predictions and the seal for the earlier callback interval. Either actor can reach its exchange while its peer is still at method entry. The publisher replays the original interval, checks the exact frames and enabled actors at every reachable state, and compares independent counts by first exchanger and last endpoint. [Qualification code](tools/project_exchange_entry.py) · [Jackson public-entry review](../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-7/review.md)

The `public-slot-histories-question/v1` profile registers overlapping public calls and completed waves separately. Bind the receiver, exact pool implementations, call and return boundaries, independent JVM control and falsifier for each. The primary job retains each claim’s private frames and observations or its first unmatched operation. A separate job can reconstruct one or more completed graphs from those frames. Its registration names the original job, source and claim receipts. The review links that reconstruction for each matching claim and preserves an open claim’s own diagnostic. [Qualification code](tools/project_permission_history.py) · [Registered domains and observations](../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-8/permission-history.json)

### Schedules on the JVM

A public comparison may ask whether every schedule of a few calls ends in an allowed observation, on the original
archives themselves. Register it before any run, as a plan revision of kind `check`: `route.scheduleCover` names a
file of the case, its SHA-256, and `"execution": "project-worker/v1"` (with optional `estimatedDuration`,
`timeoutSeconds` and `resources` bound separately on the generated manifest), and the file
(`schedule-cover-question/v1`) lists one entry a claim:

```json
{
  "route": {
    "kind": "public-comparison",
    "scheduleCover": {
      "path": "schedule-cover.json",
      "sha256": "<of schedule-cover.json>",
      "execution": "project-worker/v1",
      "estimatedDuration": "35m",
      "timeoutSeconds": 8400,
      "resources": {"cpus": 6, "memory": "4G"}
    }
  }
}
```

```json
{"schema": "schedule-cover-question/v1", "claims": [{
  "claim": "T1.12", "actors": 2,
  "scenario": {"class": "OnePlaceAdds", "source": "public/scenario/OnePlaceAdds.java", "sha256": "<of the source>"},
  "allowed": ["created=1 idle=1 fifo=[A]", "created=1 idle=1 fifo=[B]"],
  "expected": {"parent": "refuted", "fix": "established"},
  "runLimits": {"parent": 450, "fix": 20000},
  "objective": "first-outside-witness"}]}
```

The scenario is a Java class of the case with `setup()`, `actor0()` … and `observe()`
([method and limits](../lib/README.md#every-schedule-on-the-jvm)). `allowed` are the strings `observe()` may return
at a terminal state when the property holds; `expected` is each revision's prediction, and a side the entry does not
name is not asked. `"timedWaits": "never-expire"` registers that assumption for a scenario with a timed park, `with`
lists any registered non-shadowing helper Java sources by path and SHA-256, and `"objective": "first-outside-witness"`
enables early witness stop on a single-property claim (exhaustive search remains the default; predictions never select
the policy). Each `(claim, side)` belongs to at most one producer across finite observations, schedule questions and
strict attempts.

Give each finite question one deployment when several are registered. The schedule worker uses the ordered
archives and the scenario classes. It rejects deployments that need package overlays, a source slice, upstream
test inputs, opened modules or a service. A v2 caller target replaces the public comparison and needs its own job.
Admission checks the registered step timeout independently of the duration estimate.

With `"execution": "project-worker/v1"`, no per-PR Python script is needed: `brief_queue.py project-job URL --assessment KEY`
and `jobs/project_inputs.py` bind the question file, scenario Java files, explorer, controller, launcher and checker,
and `project_worker.py` runs `targets.schedule_explorer.explore_case` directly on the verified ordered deployment and
pinned JDK (deriving `original` and `dependency` roles from setup artifacts, rejecting shadowing helpers, and keeping
finite JVM readback reuse independent). Each eligible side retains `receipt.json`, `classpath.json`, `runs.jsonl.gz`
and `stage.json` (`before-receipt`, `controller-refusal`, `limit-reached`, `early-stop-witness`, `checker-rejection`,
`completed-search`). Legacy assessments without `execution` preserve their custom scripts and records unchanged.

The publisher independently reopens the collector outputs, reads the run records again with `lib/python/schedule_cover.py`,
rederives the verdict, witness and any secondary checks, and requires the ordered classpath, roles, archive digests,
scenario sources and explorer digests to match. For shared execution it also checks the JDK version and JVM options,
the stage's claim and side, its file digests, the search policy and limits, and the rederived counts and verdict.
The review then says `schedule cover` (complete search, every schedule
allowed), `schedule counterexample` (a disallowed schedule repeated from the initial state), or `open` with the failing
stage and first blocker. A cover is not a strict native proof and is counted apart from one.
[Worker and qualification code](tools/project_schedule_cover.py)

For a generated URL-list brief, its `.routing.json` sibling covers each input position in order.
The watcher verifies the handoff before queuing setup. An all-source aggregate can finish at that boundary.
The setup launch carries the frozen index into its task planner. A setup request records that file through `routingIndex.path` and `routingIndex.sha256`.
A focused task identifies its `routingSubject`. Setup omits source-only and unresolved tasks and records
why each was withheld. An independently ready case can proceed.

A generation author can submit `--reassess KEY --correction FILE`. A `project-routing-correction/v1` record names
the URL, revisions, superseded routing digest, author and reason. Each amended row names its original ID, new
subject and primary question, and a `basis` with a pinned side, path and blob. The assessment retains both
decisions. A proposed downgrade from executable work to source-only scope first needs an artifact check.

### Select a registered Lean theorem

For an algebraic subproblem search `python3 jobs/lean.py find --algorithm ALGORITHM --property TEXT`, then select the exact declaration, proposition and domain in the recipe. Multi-module `lean-kernel-recipe/v1` registrations can declare [`lib/lean/WordLemmas.lean`](../lib/lean/WordLemmas.lean) ahead of a consumer or generated bridge module to discharge sign-extended byte masking, 1–4 byte little-endian packing, 32-bit word splitting/rejoining, rotations by 13 and 15 and XOR unit laws under [`foundational-v1`](../lib/lean/foundational-v1.json):

```json
{
  "name": "WordLemmas",
  "source": "lib/lean/WordLemmas.lean",
  "sha256": "<64 hex>",
  "imports": [],
  "open": ["WordLemmas"]
}
```

Two original Java bindings may share a model. Their deployment evidence and qualification remain separate. For the XXH32 live `java.util.zip.Checksum` view (`asChecksum()`), `"application": "xxh32-checksum-view/v1"` ([`xxh32-checksum-view.lean-recipe.json`](../lib/benchmark/stripe-stream/xxh32-checksum-view.lean-recipe.json), [`lib/python/checksum_view.py`](../lib/python/checksum_view.py)) reuses `StripeStream` and `StripeWords` alongside `ChecksumView` to bind the wrapper class and live `this$0` receiver, requalify warm initialization per archive, and check 28-bit vs 32-bit `getValue()` masking, single-byte unsigned widening, slice updates and bidirectional resets. When a second comparison reuses the validated mathematical model from a staged (`brief_queue.py project-publish ... --stage`, prepared under `verification/.state/staged-reviews/<reviewSha256>/` rather than published on the public branch) or published review, set `route.lean.reuseModel` so the worker verifies the retained receipt with zero Lean compiler executions (`"kernelExecutions": 0`):

```json
{
  "route": {
    "kind": "lean-kernel",
    "lean": {
      "recipe": "lib/benchmark/stripe-stream/xxh32-checksum-view.lean-recipe.json",
      "recipeId": "xxh32-checksum-view",
      "recipeSha256": "<64 hex>",
      "algorithm": "xxh32",
      "readiness": "<readiness key>",
      "reuseModel": {
        "case": "verification/projects/lz4/lz4-java/releases/<before>-<after>/assessments/checksum-view-lz4-releases",
        "reviewSha256": "<64 hex>",
        "job": "<prior job id>",
        "collectorSha256": "<64 hex>",
        "modelReceiptSha256": "<64 hex>",
        "stage": {"canonicalCommit": "<40 hex>", "sourceCommit": "<40 hex>"}
      },
      "sides": {
        "parent": {"side": "parent", "revision": "<40 hex>", "claim": "view-mask", "domain": "...", "archiveKey": "lz4-base", "jarSha256": "<64 hex>", "expectedMask": "mask28"},
        "fix": {"side": "fix", "revision": "<40 hex>", "claim": "view-mask", "domain": "...", "archiveKey": "lz4-head", "jarSha256": "<64 hex>", "expectedMask": "mask32"}
      }
    }
  }
}
```

Omit `"stage"` once the referenced review is published on the canonical branch. [Commands, controls and trust profiles](../jobs/lean.md)

## Whole-brief phase ownership

The opt-in `whole-brief` policy gives one generator, one setup owner when required and one domain owner the authorized multi-PR roster. The watcher seals each roster-wide handoff and can prepare selected later briefs ahead of their domain turn. [Commands, external generation and recovery](whole-brief.md)
