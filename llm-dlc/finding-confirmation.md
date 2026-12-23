# Investigate a potential defect

The delivery records an investigation trigger for each claim the [viewer](viewer-export.md) calls Refuted on the compared revision. `contradicted` means the execution challenged a prediction. `matched-defect` means the agent predicted a remaining defect and the execution matched that prediction. Neither tells us which contract was violated. A parent-only failure, open proof or question alone requires no automatic investigation.

## First ask whether it could be a security problem

Could somebody use the result to harm people who use the project? Think of input from outside that skips a check,
reads or writes what it shouldn't, mixes up users, or makes the program hang or run out of memory.

- **No.** Add `"attack": "no: REASON"`. A predicted defect (`Remaining defect`) has it in `plan.json`, and no job runs
  without it. An investigation has it in its proposal.
- **You can't rule it out.** Write nothing about it, stop the case and go on with the others.

```sh
python3 factory result hold "$case" --why "what somebody could do, and how"
```

While a case waits it can't land, nothing its jobs measured is pushed, and no session log is uploaded. The command
answers with a number such as `H1`. Say no more than that in commits, notes and messages. The reason stays on this
machine. Only the user reads it and decides, at their own terminal, with [`held_results.py`](tools/held_results.py).

- **Every session that saw the case runs the command.** It joins the hold that is there, and its log stays here too.
- **A hold covers all that lies below the case,** its assessments and the caller's input included, in every commit that
  would go out, even if a later one takes the file away. Only its registration can go on with the brief:
  its own `comparison.json`, `routing.json` and `handoff.json`.
- **A case the user keeps stays private.** They can name parts that may be published all the same, such as `runs`.
  Check those files and their history first. Collected outputs can include claim text, arguments and source
  files. Permission covers the named paths across outgoing commits and can also release the job's result record.

A push asks the same question and stops at a new finding without an answer. But what a job returned is on the line as
soon as the job has finished, and the next push publishes it, often before anyone has judged it. So stop a case as soon
as the question comes up.

## Say three things before the proof

A claim that predicts a defect (`Remaining defect`) answers three questions in `plan.json`. No job runs without them.
`project_plan.py check` asks for what is missing.

```json
"promise": {"says": "Returns the configuration of all loggers", "url": "https://docs.example.org/logging", "from": "documentation"},
"notice": {"who": "Whoever lists the loggers after one was garbage collected", "effect": "exception", "input": "unusual"},
"attack": "no: the caller only gets an exception, and nothing from outside reaches this call"
```

- **Who promised otherwise?** Give the sentence, its link and where it stands: `specification`, `documentation`, `test` or
  `change` (the pull request's own description). If nobody did, write `"none: REASON"`. Then it is a question, not a defect.
- **Who would notice, and what?** Data that is lost or wrong (`data`), a `hang` or leak, an `exception` nobody expects,
  or a wrong `message`. With `ordinary`, `unusual` or `contrived` input.
- **Could somebody use it to harm people?** The question above.

A result nobody predicted gets the same answers when it is judged.

## Then ask the newest release

A maintainer first wants to know whether it still happens. Run the case's own program on the newest published JARs:

```sh
python3 factory result check "$case"          # one job. Several cases can share it
```

Ask once the case's own job has returned. A held case stops the request before it creates a job. Repeated
paths in one request run once. Commit the job like any other. It leaves `runs/JOB/release.json` in the case:
which release, how its class path was put together, what the program said there and what that means for each claim.

- **The controls decide whether it can be compared.** Stable controls have to behave as they did in the case.
  Each claim also needs its own named control to match the merged side, even when it changed between revisions.
- **The pull request's own claim says whether the release has the change yet.** A defect the change brings in can still be
  stopped before it is released.
- **Dependencies stay as they were tested,** except snapshots, which become the newest release of their line. If the
  newest release can't be compared, the newest one of the tested line is tried.
- A project whose build doesn't name its Maven group has it in [`upstream-projects.json`](../verification/upstream-projects.json).

## In the domain session

Use the visible comparison folder, including its named assessment if applicable. After the comparison's jobs return, read the scoped worklist. Add `--prepare` to qualify the current receipts in scratch before publication. Private proof workers use the same prepared revision and canonical collector as project staging. Use the view assigned to the case. Do not expand a blind view.

```sh
python3 llm-dlc/tools/review_candidates.py worklist --case "$case" --prepare --json
```

For each new behavior, do one pass with existing evidence in this session. Share checks across related witnesses. The worklist omits reusable decisions. With `--all` it includes them and cases outside the automatic trigger. An unchanged decision requires no additional work. A scope that needs a new caller, missing input, additional release or maintainer response can stop here with its next check named. The proof can finish even when the investigation is blocked. Late receipts surface on the global worklist and in the writer's review receipt. Never spin waiting for confirmation, start a separate run, invent an issue or rewrite a frozen comparison.

1. Read the pinned comparison, plan, claim, both observations and any successors. Specify the input and domain, the prediction, its polarity and the actual consequence on each side. Preserve the original verdict. Check a failed control before attributing any failure to the implementation.
2. Identify the minimal obligation, its owner and its preconditions. Cite the applicable API, internal promise, tests or maintainer explanation. Give the strongest competing reading. A change in behavior alone cannot settle intent.
3. Establish who can supply the input. Check a real supported caller, the runtime and artifact identities, a neighboring control, and any applicable ordering. For a helper, test a legal call and trace guards outward. Explain who could observe the result. Exclusion requires a named invariant, exhaustive argument or proof for the entire claimed scope.
4. Reuse qualified evidence with the same caller and assumptions. Distinguish parent, merged revision or proposed head, released artifacts and later branch tests. Keep separate effects separate. A proposal cannot establish a shipped regression. New execution belongs to a [named successor assessment](project-proof.md#classify-and-reassess-a-pinned-change) using ordinary setup and jobs.
5. Before a draft, search open and closed issues, changes, PRs and release notes by symptom and distinguishing input. Record the search date, scope, exact matches, proposed and merged fixes separately. Retain links regardless of author. Record unavailable trackers honestly. Compare the same witness and control before and after a repair, cite evidence that the tested version includes it and keep other affected branches visible.
6. Record failed attempts, limitations, competing explanations, stopping reason and a reopening condition. A reviewed question or unresolved impact can be a complete investigation. An internal breach and an externally demonstrated consequence are separate conclusions.

## Investigate on demand

Use the global worklist for triage, even for registered and superseded observations. For another proof, name either the RC or the full Git revision, visible evidence path and claim. A typed source remains local to the decision history without a fabricated RC URL.

```sh
python3 llm-dlc/tools/review_candidates.py worklist --json
python3 llm-dlc/tools/review_candidates.py inspect RC-ec0cc6d6f6
python3 llm-dlc/tools/review_candidates.py inspect --rev "$commit" --source "$path" --claim "$claim"
```

## Preview and record

Start with the shape of one [pilot proposal](../verification/experiments/finding-confirmation/pilot.json) and add [`attack`](#first-ask-whether-it-could-be-a-security-problem). Supply one JSON object or an array of independent proposals. Use the [closed vocabulary and validation rules](tools/finding_reports.py). Each local check names a repository-relative evidence file or a verified HTTPS reference. A positive RC decision needs the observed fix-side receipt under a reproduced check. Include additional caller, configuration, control and artifact files in `inputs`. The binding retains these digests with the claim, deployment, controls and original and successor identities. Recheck a change of assumptions even if observed values stayed the same. A narrower assessment omitting an earlier claim leaves that history intact.

Use a shared primary ID and the complete list of members on each grouped decision only when the same obligation, explanation and remedy apply. Give the same group reason. Include all affected members on regrouping. Cite the properties separately in `effects` when a single observation has more than one origin.

```sh
python3 llm-dlc/tools/review_candidates.py preview "$proposal" --output "$new_local_folder"
```

For unlanded evidence add `--prepare "$case"`. For local draft copy add `--drafts "$local_drafts"`. This second file maps primary IDs to objects containing summary, audience, setup, code, command, expected, actual, comparison, optional suggestion and links. Include a complete caller, prerequisites and command. Supply verified HTTPS links for Contract, Implementation and Results. The optional Viewer link must point at the correct public record. Keep working material under the user's cache outside any checkout. Open `drafts.html` locally to copy titles or Markdown. The preview never posts.

Review the local assessment, `preview.json` and `request.json`. Report each candidate's decision and the path to this handoff. Only the frozen request goes to the writer. **On an unprotected line the entire recorded request can reach public Git history.** Use repository-safe summaries and evidence throughout the proposal. Keep private notes separate. The draft body is excluded. On an unprotected line `public: false` limits viewer visibility only. With the publication guard, a private assessment also prevents the linked case from appearing through an older viewer or a Git projection. A protected withdrawal requires a person at the terminal. A withdrawn member must be split out of its group. No review can withdraw already distributed bytes.

After the applicable evidence lands, an approved request can be recorded explicitly from integration.

```sh
python3 llm-dlc/tools/review_candidates.py record "$new_local_folder/request.json"
```

This operation changes the writer's canonical line. Retry the same file after an interrupted response. An existing receipt wins. Re-preview if the evidence or a member decision changed. Preserve the earlier history with a reason. The legacy `classify` command remains available for the original classifications. A register citation records provenance.

Only the user at their terminal can record a filing choice. `choice` takes an ID, one of `pending`, `reported`, `declined` or `handled`, and `--why TEXT`. A report also requires `--issue URL`. A third party's issue can be linked in a new assessment independently. No command files an issue. See the [reconciliation](../verification/experiments/finding-confirmation/README.md) and [publication controls](viewer-export.md).

## Answer a disclosure question

This step applies only when the protected writer adds a disclosure question to the prepared case worklist. It is off by default. The writer accepts completed proof work privately while publication waits.

In the existing producing turn, inspect the output list and evidence, including the parent, controls and each compared claim. Could these materials, alone or with what's already public, materially expose users to harm? Use the worklist's `disclosure.answer` object as the template. Keep its schema and inputs digest. Supply a brief private reason and set `decision` to `clear`, `doubt` or `pending`. Use `doubt` for a credible disclosure concern on any outcome. Use `pending` for missing information. An ordinary confirmed bug or disputed interpretation can be safe to disclose.

For each Refuted claim in `checks`, use the same vocabulary. For a failed control, check the fixture first and use `fixture-checked` if that check is complete and safe. Carry the overall doubt separately. Reuse the existing bounded investigation and its reviewed preview, or a current recorded assessment. No new investigation is needed for the other claims. Store the answer outside the checkout in a private folder. Never put its reason in a public proposal, brief or commit.

```sh
python3 llm-dlc/tools/review_candidates.py disclose --case "$case" "$answer"
python3 llm-dlc/tools/review_candidates.py disclose --case "$case" "$answer" --confirmation "$new_local_folder/request.json"
```

Use the second form for a fresh confirmation from this turn. The private writer records this answer independently of recording a finding, deciding to file or granting publication rights. The accepted review wakes the disclosure check even if the agent has finished. When receipts arrive late or the rendering changes, reopen the scoped worklist at the next eligible continuation. Do not start a new session or wait for publication. A person at their own terminal can use `review_candidates.py worklist --disclosure` for human holds and machine waits, with `--all` for settled items. Use `disclosure.py` for exact previews and private actions.
