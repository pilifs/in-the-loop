# Where can a proof run fork?

A reviewer edits an instruction in the generated brief for JSON-java #1083.
Which decisions from that generation still have evidence?
The comparison holds generation fixed, changes the brief just before setup, and stops at the first changed request.
Other generations can still be inspected.

## Try an edit

Use a checkout with the historical commits.
This command reads the frozen document locally and writes only the reviewer's copy.
Keep that copy and the detailed reports private.

```sh
tool=llm-dlc/tools/loop.py
rev=73efcaffb19e9e7c4bdada73914ec6077f4510e9
generation=6abb1c4f7f3b4fbbd4fddec223dcd677074142219118db26811914ec3af92981
case_dir=verification/projects/stleary/json-java/1083/b55c69e65034e0531f643ae5670d645b15a1f721-18e8ef6e610108be1558bfbfa148744d00d88f25
mkdir -p "$HOME/.cache/in-the-loop"
work=$(mktemp -d "$HOME/.cache/in-the-loop/phases.XXXXXXXX")
git show "$rev:$case_dir/assembly/$generation/brief.md" > "$work/fork.md"
python3 "$tool" phases --rev "$rev" --generation "$generation" --brief "$work/fork.md"
printf '\nIn the setup report, identify which deployment each test actually exercised.\n' >> "$work/fork.md"
python3 "$tool" phases --rev "$rev" --generation "$generation" --brief "$work/fork.md" \
  --html "$work/phases.html" --expect 7dcc25001b2f1ac0e1507ab5c382eef86595aeab0db307dd4b4cccba38188a5f
```

Open `phases.html` to see the first changed launch.
Select **Domain** for the dependency and its two original task receipts.
To see how the reader found a replaced handoff, search for `10df6e5d680b` and select **Domain**.
**First change** returns to the proposal.
The filters count individual phases and show the surrounding generation for context.
The file includes all rows, even under a filter. The browser displays the comparison without running any rules.

**Preserved** means that the phase inputs compared here agree.
**Needs work** (`fresh` in JSON) marks the first changed launch that needs a separate execution.
**Dependent** means that the earlier launch prevents using the later decision.
**Unknown** means that the baseline lacks evidence.
The totals include every recorded phase start, even with one generation selected for editing.
A branch compares raw brief bytes conservatively, including whitespace.
No command changes the frozen file, commissions a run or authorizes a new launch.

When the start and generation freeze establish the original brief, changing its bytes identifies a new setup request even without the effort setting.
Matching that file leaves other missing inputs unresolved. [Try a local edit in the offline fork review](fork.md#edit-a-brief-when-the-effort-setting-is-missing).

## Compare effort settings

Run either proposal on all eligible generations.
Add `--generation` to narrow a change to one generation, or use `--json` for every comparison and source locator.

```sh
python3 "$tool" phases --rev "$rev" --stage setup --effort medium \
  --expect 9bebddd483eba6a9fa469e5af342543a29bd288097c9392564fa9deb8110fcbf
python3 "$tool" phases --rev "$rev" --stage domain --effort medium \
  --expect 667855a104b9a9e07e13c0b335019324ccae60e41628b2deac8011f21f8c5dea
```

The digest covers the entire report including the selection, the proposed edit and the original observations.
Omit `--expect` for a new proposal.
An unsupported selection or an inconsistent binding fails the comparison.
[Measured results](../../loops/getintheloop-north-star-results.md#a-changed-instruction-in-a-proof-run)

## Evidence boundary

* The [reader](phases.py) scans the recorded events of the retired [assembly line](../../retired.md#assembly-line) at one local commit. It checks event identity, stage order and the producer, profile and tool revision of a matching finish. It treats each generation separately, in case path, generation and phase order.
* It replays [the client planner](../agent_client.py) against the requested client, model and effort in a recorded launch decision. It checks the wave, merge observation, revision pair and routing digest. For setup and domain it checks the frozen brief and finds the matching plan bytes within that comparison, including retained revisions.
* Domain decisions bind the handoff and its exact task receipts. When the current handoff differs, the [local reader](pinned.py) checks the full available history at that literal path in batches. It tries Git's ordinary path order first, then searches merged history for an exact SHA-256 match. A shallow checkout can leave a gap. The [job reader](../viewer_snapshot/job_history.py) reconciles each referenced result. A passing job alone establishes no claim about the original JVM.
* The `before` and `after` digests bind the recorded start, resolved invocation and frozen brief input. The `finish` field locates the original phase record. Only unchanged decisions can carry that locator into `historicalFinish`. A later dependent row has no proposed request. A case report alone cannot establish which generation finished.

This checkout-only comparison checks phase decisions at the factory boundary.
It does not reconstruct the complete message, provider version, conversation, enabled tools or model output.
Every historical finish is an observation about the original run.
A changed input never borrows the original response.

## Read a new launch

A start recorded in December 2026 without an intake effort receipt can include a `proof-launch-choice/v1` observation. Nothing writes new ones.
It says that the returned start named the run, that the queue record identified this entry and stage, and that the client, model and effort matched the launch settings.
It records those three requested identifiers, the result of the client planner and the SHA-256 of the plan before setup or domain dispatch when available.
The record describes an acknowledged queue choice. A provider response, prompt text, session identifier and later continuations are outside its scope.

If the controller was already running and the queue lost its acknowledgement, another pass keeps the original event.
A launch without that evidence stays unknown. The importer searches for the recorded plan in retained revisions and earlier changes to the plan file at the pinned commit.
A missing plan leaves a gap. A different resolved invocation fails the check.

A verified setup can supply the original deployment without a new setup session.
When the queue has completed the setup steps without a setup run, the domain event records `reusedSetup`.
The reader requires a comparison that names an existing setup and checks its task receipts for a comparable domain launch.
A missing setup start by itself cannot establish reuse.
An effort edit can target only a phase that actually launched.
Use [the fork review](fork.md) to follow the earlier setup into this assessment.
