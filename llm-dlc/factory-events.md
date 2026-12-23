# Watch a local factory

[Check what ITL missed](evidence-coverage.md) with an independent call roster, private snapshots and incremental tags.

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
"$itl" sessions --offline "$copy"
"$itl" show --offline "$copy"
python3 -I llm-dlc/tools/factory_events.py --itl "$itl" turns --offline "$copy"
python3 -I llm-dlc/tools/factory_events.py --itl "$itl" claims bytes --offline "$copy"
"$itl" events reactions --offline "$copy"
```

In the session, look for **PlanChecked**. The turn report follows that check
to three claims and an accepted review. Under **submission**, the same client
asked twice and the runner did the count once. In the claim report, look for
the refuted parent and the established fix. These judgments come from a
separate retained Java job. The reactions list shows what ran automatically after the
writer scan. Open the outcome of `consumer-backlog` with
`"$itl" events inspect ID --offline "$copy"` to see what still needs work.

[Reopen a pending review](#reopen-a-pending-review) · [Follow a retained merge before review](#follow-a-retained-merge-through-review) ·
[Add a reaction](#connect-another-program) · [Find the owner of each event](#which-part-did-the-work)

<details>
<summary>Open the individual reports and rebuild writer progress</summary>

Use `--history DIRECTORY` when passing `--itl` to `merge_discovery.py status`,
`brief_queue.py intake show` or `sync.py writer status`.
Omit `--itl` to find the reader on `PATH`. All five commands reject an explicitly
empty value, including one supplied by an unset shell variable. Writer status
requires an absolute path for an explicit reader. Both `factory_events.py` and
`test_costs.py history` can also read a local journal when you omit `--offline`.

```sh
python3 llm-dlc/tools/merge_discovery.py status 70001 --history "$copy" --itl "$itl" --format md
python3 llm-dlc/tools/factory_events.py --itl "$itl" show --offline "$copy"
python3 llm-dlc/tools/factory_events.py --itl "$itl" briefs --offline "$copy"
python3 llm-dlc/tools/factory_events.py --itl "$itl" jobs --offline "$copy"
python3 llm-dlc/tools/factory_events.py --itl "$itl" submissions --offline "$copy"
python3 llm-dlc/tools/factory_events.py --itl "$itl" legs local-recheck --offline "$copy"
python3 llm-dlc/tools/factory_events.py --itl "$itl" turns --offline "$copy"
python3 llm-dlc/tools/factory_events.py --itl "$itl" releases --offline "$copy"
python3 lib/tools/test_costs.py history --itl "$itl" --offline "$copy"
python3 llm-dlc/tools/sync.py writer status --history "$copy" --itl "$itl" --consumer test-costs
```

Pick the invocation printed by the demonstration or the ID beside `ViewPublished`.
Repeat the `factory_events.py` command for `show` with `--from ID`. Each line lists the observations it used.
A number orders arrivals in this journal. Source positions and times belong to the original records.

</details>

To focus on the submitting process, take the invocation ID from `turns` and
run `"$itl" show INVOCATION --tools --offline "$copy"`. This opens its
selected context, plan check, tool result and commit link. Follow
**application references** to see both job requests. The two
automatic reactions are visible at the end. Add `--at` with the **Submission
head** printed by the demo to see the same step before collection. The
commit link and reactions are still absent there. Follow **full session**
to see other processes recorded under the same local session.

To see just the two submission outcomes, set `step` to the invocation ID
and run `"$itl" events --from "$step" --source-prefix jobs/ --kind JobResolved --offline "$copy"`.
Each row still gives the ID of its request. Open either result with
`"$itl" events inspect ID --offline "$copy"` to see which job it returned.
To trace the accepted review backwards, set `review` to the **Accepted review
in ITL** ID. Run `"$itl" events --from "$review" --kind ClaimReviewed --offline "$copy"`
to see the six side judgments used for that review.

For a script, start with [`history.sessions(offline=copy)`](../engine/python/events.md#find-a-recorded-session).
The demo uses the session's linked commit to open the submitting step.
At the submission head the session is present with no links yet.
The demo calls `history.contributions(commit, tools=True, offline=copy, at=index["head"])`
and checks the tool's start and finish IDs against the factory turn.
The [commit report](../engine/cli/README.md#check-the-tools-behind-a-commit)
reads all contributing steps together. Codex and agy use the client adapter. Claude
Code uses the stdout stream confirmed by the loop.

The ordinary discovery command replays fixture responses for an enrollment, a poll
and an independent check. The enrollment stays in shadow mode. A scripted reviewer
selects the recorded comparison and confirms a preview in the disposable queue. Intake verifies the committed
decision and definition. The demo reads the resulting plan from ITL to configure its client stand-in.
The generation check records three claims in a copy containing only the plan and comparison.
The writer reserves one controller launch. The scripted client checks the plan against the list to count
and submits the same manifest twice. The runner counts the recorded claims once.
Each side of the historical comparison uses the original Java job, separate from that local count.
The writer prepares a fresh review from the collected outputs and verifies the accepted files.
After the writer advances, a second local job compares the original count to the copy
the runner exported from the selected receipt.
An automatic refresh records its request and outcome. A second handler checks
the resulting file and records the outstanding counts for each busy consumer.
The example checks the resulting consumer progress and viewer invalidations against the writer,
deletes just the derived file and rebuilds it from the saved ITL snapshot without a writer.
A second import adds zero observations. A pending obligation stays pending.

### Reopen a pending review

The demo saves eight journal heads in `$lab/run/heads/`. Use one across
commands to see what the factory had recorded at that point. The same
snapshot also contains the later review and the results of both reactions.

```sh
pending=$(cat "$lab/run/heads/review-pending")
python3 llm-dlc/tools/brief_queue.py intake show local-recheck --history "$copy" --itl "$itl" --at "$pending"
python3 llm-dlc/tools/sync.py writer status --history "$copy" --itl "$itl" --consumer review-intake --at "$pending"
python3 lib/tools/test_costs.py history --offline "$copy" --itl "$itl" --at "$pending"
python3 -I llm-dlc/tools/factory_events.py --itl "$itl" claims bytes --offline "$copy" --at "$pending"
```

Check the admitted settings, then look for two outstanding notifications,
one test timing and six worker results across the three claims. The
`bytes` claim has both attempts and no judgment yet. Repeat without
`--at "$pending"` to see both notifications settled, a local estimate
and the accepted review. The writer still owes its own test-cost refresh.

The demo first imports a writer scan while the review is pending. Only
the later live scan triggers the two handlers. Before the first scan,
writer status reports that no delivery snapshot is available. With
`--cut ID`, only a scan already present at the chosen head can be selected.

### Watch a claim change

The **Registration head** and **Execution head** identify complete groups in the ITL journal.
All three commands read the same final snapshot.

```sh
registration=$(cat "$lab/run/heads/registration")
execution=$(cat "$lab/run/heads/execution")
python3 -I llm-dlc/tools/factory_events.py --itl "$itl" claims bytes --offline "$copy" --at "$registration"
python3 -I llm-dlc/tools/factory_events.py --itl "$itl" claims bytes --offline "$copy" --at "$execution"
python3 -I llm-dlc/tools/factory_events.py --itl "$itl" claims bytes --offline "$copy"
```

First the claim stands alone. Then the attempts appear. Finally the reader can
show the parent and fix judgments. The demo [resumes its view](../engine/python/events.md#resume-a-projection)
after registration and again after the local count job. To see the intervening
appends one by one, run
`"$itl" events changes --stream --groups 1 --offline "$copy" --after "$registration" --at "$execution"`.
The last page ends at the execution head. You can use the same
`--at` option on `briefs`, `legs`, `turns`, `jobs`, `submissions`, `rounds`, `cases` and `releases`.
The revision pins when this journal learned the facts. An imported result can
describe much earlier work.

### Follow a plan check from a commit

Set `commit` to the **Submission commit** printed by the demo and
`pending` to the [pending review head](#reopen-a-pending-review). The
[commit report](../engine/cli/README.md#read-commit-links-in-a-program) and
factory report can open the same work without a checkout.

```sh
factory=llm-dlc/tools/factory_events.py
"$itl" why "$commit" --tools --offline "$copy"
"$itl" events --commit "$commit" --offline "$copy" \
    --kind PlanChecked --kind JobResolved --kind ClaimCountChecked --kind ViewPublished
"$itl" events reactions --commit "$commit" --offline "$copy" --at "$pending"
"$itl" events reactions --commit "$commit" --offline "$copy"
python3 -I "$factory" --itl "$itl" turns --commit "$commit" --offline "$copy"
```

The event list shows one plan check, two resolutions for the same job,
the count check and the accepted review. The count check cites the collector
receipt as another input. Open that check with `events --from ID` to include
the receipt. The separate export job stays outside the client's trace.

To go back from **PlanChecked**, use its event ID in
`"$itl" events inputs ID --offline "$copy" --at "$(cat "$lab/run/heads/submission")"`.
The first and third references open the registration and the context
selection. The middle one names the invocation and its local session.
The [Python example](../engine/python/events.md#follow-mixed-event-inputs)
uses those types to open the application records together.

At the pending head the client has submitted work and the writer has two open
review deliveries. The commit reaches no reaction yet. At the final head
it reaches both the progress refresh and its backlog summary.

The factory turn report follows active **invocation** links only. It shows all
client attempts under each linked step. The link identifies the wrapper.
It cannot establish which retry contributed. A whole-session assertion
can grow later, so it stays in `itl why`. With `--json`, each selected turn
includes the assertion, local session, commit and journal head in
`contribution`. The factory reads all supporting records at that same head.

To look back before the link existed, use the linked invocation as `step`.
Set `submitted` and `execution` to the printed **Submission head** and
**Execution head**.

```sh
factory=llm-dlc/tools/factory_events.py
"$itl" events --session 1 --offline "$copy" --at "$submitted" --kind PlanChecked --kind JobResolved
python3 -I "$factory" --itl "$itl" turns --invocation "$step" --offline "$copy" --at "$submitted"
python3 -I "$factory" --itl "$itl" turns --invocation "$step" --offline "$copy" --at "$execution"
python3 -I "$factory" --itl "$itl" turns --invocation "$step" --offline "$copy"
```

At submission the check identifies revision 0 and its claims. At execution
the local count has a receipt and the retained checker appears under
**matching execution**. The last view adds judgments and their accepted
review IDs. Use `claims bytes` to go back through the same client selection.
Only the count job has a recorded request from this client.

## Connect another program

[Export the Python client and try the word count](../engine/python/events.md).
Use `append` for historical input. Use `emit` or [`emit_many`](../engine/python/events.md#react-to-a-group-of-changes)
for live observations in an explicitly configured application.
[The progress handler](tools/writer_events.py) subscribes to one version of a delivery snapshot.
The application chooses the destination. A consumer can be removed without losing the history.
The demo [checks the recorded reaction](../engine/python/events.md#check-a-reaction-without-running-it)
using the ID returned by the live writer scan and the name `consumer-progress`.
With `backlog=True` the progress handler installs a
[follow-up](../engine/python/events.md#run-a-step-after-a-successful-handler).
`consumer-backlog` checks the file digest and cutoff from the completed refresh.
Open the last result with `itl events inspect ID --offline COPY` to see pending
delivery counts. The demo deletes the file and reads both outcomes offline
before rebuilding the view. Reading either result leaves pending work untouched.

A recorded agent needs no prefix for this repository's tools. `pipeline.py`, `sync.py commit`, `brief_queue.py intake`,
`project_plan.py`, `merge_discovery.py` and `test_costs.py` ask [`itl agents session`](../engine/cli/README.md#what-an-agent-runs)
as they start. Automatic recording requires `itl agents on` here and an installed `itl` on an absolute search path
outside the checkout. If it returns a session ID, `itl show SESSION` lists the observations. An explicit recorder
keeps its settings. Automatic discovery skips opted-out sessions and isolated tests.
`factory_events.py jobs` then names the agent session that submitted a job. The older `verification/pipeline.py`
command uses the same startup checks as `jobs/pipeline.py`. The runner works for everybody and a queue leg
has its own recorder, so both start with `ITL_HOOKS=off`.

Without a recorded agent, use `itl run --events -- python3 jobs/pipeline.py submit ...` in a trusted checkout.
For existing submissions and collection set `ITL_EVENT_CLI` to an absolute trusted binary in the calling environment.
Optionally set `ITL_EVENT_REQUEST` to a logical request and `ITL_EVENT_INVOCATION` to its local start ID.
`ITL_EVENT_INPUT` can name another earlier observation. Keep references within this worktree.
Every actual submit call gets its own attempt. Previews do nothing.
An interrupted observer can lose attribution after the job file is durable. A diagnostic reports recording errors.
Do not resubmit solely to repair history. A receipt can recover the work and outcome, never an unobserved submitter.

Readiness resolution observes each job it actually writes. The collector pins
the receipt under its locks. After unlocking, it checks any retained readiness
output against unchanged receipt bytes, using the same validation as `import-job`.
The original verdict remains visible when that extra check is unavailable.

See [plan and test observations](evidence-coverage.md#count-plan-operations-and-test-runs)
and [selected runner attempts](evidence-coverage.md#read-runner-attempts) for
the evidence available before or independently of collection.

### When the recorder stops responding

Each optional Python observation gives the ITL command five seconds to
respond. The loop gives the same time to the recorder's help check before
launching a turn. The client and its work keep their usual time limits.
The check runs again on the next turn. If selection fails, a nested client
drops the inherited context so its jobs cannot be assigned to the parent turn.

A warning can mean an event was saved and the reply was lost. Check the
history before trying to fill a gap. Recover durable records with the relevant
import command. Never repeat a client turn, job or commit to recover a missed
observation. See [how to set a timeout for your own observer](../engine/python/events.md#limit-how-long-an-observer-waits).

### When the command works in a different checkout

Start `itl run --events` in the worktree that owns the work. For example, when
using `agent_client.py run --cwd DIR`, change to `DIR` first and pass absolute
paths to the executable and script. This keeps the session, plan checks and
job requests together. An invocation ID alone can occur in several histories.

The current wrapper supplies the [exact start revision](../engine/python/events.md#connect-a-command-to-its-session).
If that launch is absent from the target journal, the factory warns and saves
the local observation there without the inherited invocation or context.
Look for `LaunchUnconfirmed` with `itl events --from ID` on a submission,
admission, cost request, plan registration or discovery cut. It records a gap
in attribution. The command itself can have succeeded.

For Codex or agy with no controller binding, open `factory_events.py turns`
in the client worktree. **Invocation unconfirmed** means you can follow the
local selection through tools, plan checks and jobs by factory session.
The turn has no local wrapper or commit link. Claude confirmation and
controller bindings still require the original journal. Older launchers and
manually supplied IDs lack the revision check. Keep those in one worktree.

## Reopen a reviewed plan

```sh
python3 llm-dlc/tools/brief_queue.py intake show local-recheck --history "$copy" --itl "$itl"
```

This reads only the snapshot. Each revision lists the settings and their origins, any confirmation
receipt and controller starts tied to that exact definition. Follow the admission ID with
`"$itl" events --from ID --offline "$copy"` to see the selected merge, submitted jobs and accepted review.
A session setting is a preference. Fixed host sessions appear as `fixed`. Private advice, prompts,
attachment guidance and free-text reasons stay outside this view.

For authorized intake in a trusted worktree, configure an absolute `ITL_EVENT_CLI` as for jobs.
The normal preview writes nothing. After confirmation or successful recovery, intake releases its
locks and records the decision and receipt. Repeating confirmation adds nothing. Save the original
successful JSON output privately. An `ITL admission gap` after acceptance means recording failed.
Reimport the receipt to recover the facts. The receipt alone cannot identify the original caller.

## Follow a controller launch

A leg is one reservation to start or continue a run. A leg can carry several
client attempts.

```sh
factory=llm-dlc/tools/factory_events.py
launch=$(cat "$lab/run/heads/launch")
submitted=$(cat "$lab/run/heads/submission")
python3 -I "$factory" --itl "$itl" legs local-recheck --offline "$copy" --at "$launch"
python3 -I "$factory" --itl "$itl" legs local-recheck --offline "$copy" --at "$submitted"
python3 -I "$factory" --itl "$itl" legs local-recheck --offline "$copy"
```

The first view shows the writer command, reservation, controller start and
factory session. At that point the client has received no recorded prompt.
The second view shows the client invocation, selection, supply and result.
Look for two submissions, one write and one reuse. Both show the same job
with no matching receipt yet. The final view shows one shared result ID.
The controller has its own exit. Use the session with `turns`
or follow the selection with `itl events --from ID --offline "$copy"`.
A saved writer scan by itself can show a reservation with no recorded start,
or a completed controller with no observed client.

Try following the same submission before the local commit was linked.
Use the ID beside **selection** in the second view for `selection`.

```sh
python3 -I "$factory" --itl "$itl" show --from "$selection" --at "$submitted" --offline "$copy"
"$itl" show --tools --at "$submitted" --offline "$copy"
"$itl" show --tools --offline "$copy"
```

Only the last command shows the commit assertion. The commands printed
by the earlier session view carry its revision and snapshot directory.
The final session also shows `consumer-progress` and `consumer-backlog`.
Run `"$itl" events reactions --from "$selection" --offline "$copy"` to open
the delivery snapshot, automatic requests and results. Add `--at "$submitted"`
to see the earlier state before the refresh was requested.

The demo process acts as controller in a disposable Git checkout. It calls
the ordinary registration, reservation, start and end functions with host
capacity release stubbed. For an independently authorized writer controller
in a trusted Git worktree, setting `ITL_EVENT_LEGS` to the absolute path of
the trusted ITL binary enables observation in the agent worktree. Leave it
unset for ordinary operation. The controller copies just the selected writer
rows. Only a matching admission and predecessor already in that journal
become direct inputs. The writer still owns scheduling and delivery.

A [host-local policy](early-setup.md#recording-managed-work) can also select
managed legs and verification keeper work. `ManagedRecordingSelected` or
`ManagedRecordingGap` names the binding and worker protocol. The legs and
coverage readers report missing capabilities. A completed managed leg with
zero selections also warrants investigation.

In optional mode, if that initial observation fails, the controller reports a gap and continues
without wrapping the client. Once enabled, the loop uses
[`itl run --events-if-available`](../engine/cli/README.md#record-a-domain-event)
for each Codex, Claude Code or agy text turn, including the summary. It checks
for support before each turn. A missing or older recorder leaves the client
unwrapped. If the journal is busy or the start cannot be confirmed, the
command runs without event references or tool capture. A later turn can
record again. The loop still checks the client result in either case.
Do not repeat a launch to recover missing history. A writer scan can
restore the controller receipts. A lost client binding cannot be reconstructed
from a reused session, run label or thread. Compaction and forking retain their existing paths.

### Temporary worktree access for the Java pilot

An outer recorder can record a client turn even when a command inside the turn
cannot write a plan or job observation. Check the actual events against the
job specification and collector receipt. A successful command can still have an observation gap.

For a trusted managed run only, set `AGENT_CLIENT_ITL_JOURNAL_WRITE` to the same
absolute executable path as `ITL_EVENT_LEGS` in the controller environment.
Use the real executable path. The default is unset. This adds the existing
worktree journal directory to Codex in `auto` or `workspace-write` mode and
to agy in explicit `workspace-write` mode. It leaves read-only turns, agy
`auto`, Claude, job sandboxes and global client settings unchanged.
The launcher checks the active controller binding and turn selection, matches
`itl path` to the checkout and its `.git` identity and requires private,
owner-only directories. If validation fails the original permissions remain.
The launcher strips the opt-in from the client environment.

A managed Codex or agy turn reports `LaunchPolicy` with the requested mode,
the final sandbox and approval options passed to the CLI, and whether the
journal exception was requested and included. The turns and legs reports
derive `journalAccess` from those arguments. Full access requires no extra
grant (`not-needed`). In workspace-write mode, `missing` means the requested
exception was absent. A read-only launch remains read-only. Unknown settings
stay unknown.
These are launch arguments. Host enforcement requires an independent check.
The observer drops paths, config values outside the allowlist and prompt text.

This grants directory writes, including edits and deletion. Use independent
evidence when reconciling a run. Unset the variable after the pilot.
The storage follow-up is to remove this exception once a recorder outside
the sandbox can accept bounded declarations, verify their provenance and
identify missing evidence without requiring the worker to write the journal.

## Runner and collector observations

An explicitly configured runner with `ITL_EVENT_CLI` and no enclosing invocation
records `RunnerAttemptFinished` and `RunnerResultStaged` after releasing the job.
The runner needs the matching adapter and Python client. No service installation
is changed by upgrading the foreground CLI. A later attempt scan can recover
the finish alone. `jobs --json` shows these under `runnerFinishes` separately
from collector results. A finish can link to `CollectedStageRecorded` only when
the attempt, source, outcome and staged bytes agree in the same journal.
No observation grants admission, proof status or authority to collect.

## Managed compaction history

With a session-aware ITL binary, each controller leg continues one ITL session.
Run, phase, purpose and cycle identify the individual launches. A resumed leg
starts a fresh session even if the provider thread continues. Older binaries
without `ITL_EVENT_SESSION` can still record separate invocations.

`legs --json` lists each `ContextCompacted`, with the conductor question number
and verdict when observed. The question asks whether work is progressing
after compaction without a commit. No free-form question or reason is copied.
For agy, checkpoint input is a reported count whose timing is unknown. It
cannot establish the count before or after compaction. A manual compact
has its own invocation, `CompactionRequested` and any `CompactionResult`
records. A missing result leaves the outcome unconfirmed. Null turn cost
means the price could not be isolated. No replay calls a provider.

The same report separates the compact requested at handover from what the
loop did. `compactionPolicy` records `CompactionPolicy` against the exact leg.
Cycle zero precedes the first text. A managed agy handover records
`compact-first` and `skipped-auto` when it leaves compaction to the client.
An automatic checkpoint during work can still trigger a conductor question.
That question includes the elapsed display time and top-level tool calls seen
so far. The agent can keep working while the conductor decides.

`cycleDecisions` shows the decision the loop consumed, whether the cycle
committed, and the matching conductor event number when available. A
`CycleDecision` distinguishes a watcher answer from a timeout, an unavailable
watcher and a count that prompted no question. Follow the event number in
that run's conductor history for the original judgment. An interrupted cycle
can lack a decision.

`results` shows each `LoopTurnResult` for a cycle or summary, alongside
the existing `CompactionResult` observations. Each invocation numbers its
results from one. A resumed Claude invocation may have several. The fields
`steps`, `durationMs` and `turnUsd` use the displayed step count, provider
duration and the isolated turn cost from the loop's accounting reader. Keep
unknowns separate when totaling a leg. Count a compaction once, even when it
appears in both `results` and `compactions`. Loop observations alone cannot
confirm the provider thread, tool outcomes or process exit.

## Follow a client turn

For the ordinary terminal interface outside a managed run, use [native session recording](native-sessions.md).

The demo uses `agent_client.py run --client codex` by default. To try Antigravity
CLI (agy), use a fresh folder. Both options run the normal adapter with a local stand-in.

```sh
python3 -I llm-dlc/tools/event_demo.py --client agy --itl "$itl" --keep "$lab/agy"
agy_copy=$(find "$lab/agy/copy" -mindepth 1 -maxdepth 1 -type d)
"$itl" show --tools --offline "$agy_copy"
python3 -I llm-dlc/tools/factory_events.py --itl "$itl" turns --offline "$agy_copy"
```

Managed agy turns, declared streams and native hooks count `manage_task`
like other tools. The journal holds the operation and status without task text.

The wrapper reports the process it started. The turn line identifies the
client, its result and the child exit. Follow the result ID to inspect the
exact attempt. The `turns`, `legs` and `jobs` views carry that client identity
through both submissions. In JSON, `thread` holds the confirmed Codex thread
or agy conversation, or the confirmed Claude session. A requested resume
alone leaves that field empty.

If `turns`, `legs`, `briefs`, `jobs`, `claims`, `rounds` or `submissions` prints
**ITL history gap**, the report is partial. Each warning names a skipped
event by ID, source and kind.
Use `"$itl" events inspect ID --offline "$copy"` to open the event privately.
Warnings go to stderr, so `--json` still returns the usual array. A skipped
resolution leaves the submission without that job link. A bad tool finish
leaves its start open.

The same warnings apply to `brief_queue.py intake show NAME --history DIRECTORY`.
If a decision is unreadable, its receipt cannot confirm admission in the report.
A rejected session binding leaves the controller start and exit visible without
assigning the client turns to that leg. Use `turns` to inspect them separately.

A rejected worker observation also removes judgments that rely on it from
the report. The job receipt and independent sides remain visible. An invalid
review publication supplies no acceptance link. If two admissions both
match the same registered plan, the reader reports both links and leaves
the plan unassigned. You can still follow the IDs in the original history.
An inconsistent collector, setup or plan registration can
still stop a report. Python readers such as `factory_events.job_activity(rows)`
remain strict by default. Pass `on_gap=gaps.append` with an empty list to
receive skipped rows alongside the usable activity.

Agy reports command, file read and file change steps. An explicit start and
finish pair by tool name and step index in one conversation and attempt.
A finish alone stays visible. To agy every command that ran is done. So its
status comes from what agy says above the output, such as `Command exited
with code 1.` Without such a sentence the status is missing. Turns recorded
before 2026-12-23 show a failed command as completed.
The post-turn fallback for a plain commit requires a successful exit in that same header.
Printing a success message in the command output cannot trigger it.
A failed tool can precede a successful turn, and a child
can exit zero even when the adapter reports failure. When a result names a
different conversation from the binding, observation stops. A conversation
ID in an earlier step alone never establishes a binding.

When the agy or Codex observer cannot confirm a consistent identity, it
saves the remaining tool observations with a `TurnObservationInterrupted`
event. `itl show`, `turns` and `legs` name the stage and link to that event.
The client continues. `turns --json` shows an `interruption` and a null
`result`. Without a binding, the tools belong only to the observed process.
The conflicting ID stays out of the event. Neither a later result nor a
capture can complete this attempt. Losing the journal itself can still
leave just the last batch that reached disk.

To follow a Claude Code turn with a stand-in, run

```sh
python3 -I llm-dlc/tools/event_demo.py --client claude --itl "$itl" --keep "$lab/claude"
claude_copy=$(find "$lab/claude/copy" -mindepth 1 -maxdepth 1 -type d)
"$itl" show --tools --offline "$claude_copy"
python3 -I llm-dlc/tools/factory_events.py --itl "$itl" turns --offline "$claude_copy"
```

During a managed Claude turn, run `factory_events.py turns --json` in
the worker checkout with the same recorder. The `policy.permissionMode`
field reflects the fixed `--permission-mode auto` argument. The sandbox and
any journal grant remain unknown. Permission settings stay unchanged.

The live `streamStatus` starts at `awaiting-verification`. This means the
reader has the selected invocation without final stdout evidence at this
cut. Check the controller to determine whether the process is still live.
The loop sends provisional `TurnProgress` observations with cumulative
top-level tool starts, finishes and provider result counts. Only the latest
snapshot appears in `progress`. The first observed activity, result and
compaction boundaries can trigger an update. Other changes coalesce over
15 seconds. One background writer keeps one pending sample, sends at
most 512 interim updates and gets 250 ms to flush the end-of-file totals.
A failed or slow observer can leave partial counts. No prompt, tool name,
command or response is included in these updates.

After stdout validation the status is `awaiting-confirmation` until the loop
confirms the exact session and digest. A `verified` stream can contain zero
tools. `capture-failed` identifies the recorder's failure event and
`launch-failed` marks a failed exec. A verified stream's tools remain the
authority. Never add provisional counts to them. The `progress.comparison`
field shows `match` or `mismatch` when final counts can be compared. It
stays `partial` without sufficient evidence.

Look for **observed stdout** in both reports. They use the same tool event
IDs. Each recorded Claude cycle, manual compaction or summary has one
invocation. A submitted job can already cite the selected instruction before
the session is confirmed. When a background task finishes, Claude can resume
within the same process. The loop can report multiple results while ITL
still shows a pending invocation. At process exit, `itl show --tools` lists
the individual turns. The factory keeps one attempt for the selected
instruction and its submissions. For a resumed stream, `turns --json`
includes `result.providerTurns` with each outcome and its line positions.
When the command ends, the loop checks its temporary output against the
recorded digest and the client's initialization against the selected
session. The turn report then shows confirmed supply, session and result.
Shell status is separate from the reported outcome. For example, a zero
status can accompany a failed turn.

A conflicting session, missing copy or [stream outside the recorder's
limits](../engine/cli/README.md#record-tools-while-a-command-runs) leaves
the selection and any job requests visible. The factory has no confirmed
binding for a capture. A later declared import cannot supply one.
The ordinary loop still checks the client result independently.

For an existing trusted Codex or agy adapter launch, prefix the command with `itl run --events --` in the same
worktree. The recording option keeps the command's ordinary behavior and permissions.
A real client can contact its provider. Use the demo above to stay offline.
Plain `itl run -- codex` continues to record process metadata alone.

Use `"$itl" show --tools --offline "$copy"` to open the tool activity alongside
the local invocation and links to its events. Follow the command's finish
to see its exit and recorded start. Outside the factory, [`itl run --tools`](../engine/cli/README.md#record-tools-while-a-command-runs)
observes a command's JSON stdout. The [standalone importer](../engine/cli/README.md#follow-the-tools-in-a-codex-turn)
reads a declared recording.
Only the factory observer records context selection, supply and binding here.

Open `factory_events.py turns` with the same `--itl` option. Filter by factory session UUID,
`--invocation ID`, or both. Use `--json` to see individual references.
The ITL invocation printed by `itl show`, factory session and provider thread can all
have different lifetimes. Each client attempt has its own ID, including a failed start followed
by another attempt under one wrapper. A requested resume shows separately from a confirmed binding.

Set `ITL_EVENT_RUN` and `ITL_EVENT_PHASE` for optional labels and `ITL_EVENT_INPUT` for a declared
prior event, such as a phase input check in this journal. Only use identifiers safe for local history.
The adapter records the selected prompt digest before starting the process. After a successful start,
it records that the argument was supplied to the process. Model use remains unknown.
A submission in the child inherits the selection ID. This lets the job refer to the exact attempt
even when it arrives before the parent records the binding.

For Codex and agy, the [client observer](tools/client_events.py) reads tool types and outcomes from the stream
the adapter already processes. It saves no command text, arguments, file names, prompts or replies.
Follow a tool start with `itl events --from ID` to find its matching finish. Ambiguous IDs stay
unmatched. A client can exit zero without reporting a result. Tool records flush in groups of 128
and at the end. Interruption can leave a partial turn. A recording error goes to stderr and the
client continues. The older demo's binding snapshots remain readable.
If distinct results claim the same supplied prompt in that older format, the report
keeps the prompt and identifies the conflicting events as gaps on stderr. It omits
their thread, result and captures. Use `itl events inspect ID` on each event to
inspect the original observations.

## Follow a job

Open `factory_events.py jobs JOB --offline "$copy"` for the job printed by the demo.
The write and the reuse have distinct submission attempts. Both point to the same recorded result.
The execution has its own attempt, admission, start and finish. Collection has a separate time.
Use `--json` for the full set of references, including dependencies and supersession.
The retained Java run has no recorded requester. A missing match only describes this history.

Follow the linked factory session with `turns SESSION`, or the controller run
with `legs RUN`. The two views list the returned jobs in resolution order.
A link means the submission cited the selected context, supplied context or
thread binding. A shared session or wrapper ID alone cannot identify a turn.
The declared run comes from the job request and can differ from the controller run.

Matching uses the returned job with its batch, row and work digest, or the runner's normalized
specification digest for direct requests. The original requested row may differ from the returned one.
A later reuse can match an older receipt. It cannot become the cause of the execution.
Older direct observations without a specification pin stay unmatched.
For a direct reuse the stored run identifies who wrote the file. Older reuse
events only recorded that run, so the request's run appears as `null`.
A direct `resubmit` of a batch job shows the superseded ID and whether the
local map advanced. A second retry from that original job can leave the row
unchanged. Each direct retry matches its own specification, even when the
work digest stays the same.
Some older retries added a source revision and kept the old batch work ID.
For these, import needs a trusted copy with the batch map and both job files.
The job view shows the registered and specified work separately. A batch
submission alone cannot match such a result.
The example records its own use of the count only after checking the output and both matches.
The demo declares this local check when the commit writer receives the collection request.

To import a collected result from another trusted checkout into the current worktree, run
`factory_events.py import-job JOB --root CHECKOUT` with the script's absolute path and `--itl` as above.
This reads the named receipt without executing the job. Repeating the import adds nothing.
If the first demo already linked requests directly to admission, importing the same receipt
preserves those inputs and adds only the previously missing collection timestamp.
The view needs neither the job checkout nor a running scheduler after import.

### Follow the checker into the accepted review

The demo prints the retained job after **Collected**. Use the **Execution
head** from the same run for `execution`.

```sh
checker=20261130-001416-pr-commons-io-879-0f-review-d861f463
python3 -I llm-dlc/tools/factory_events.py --itl "$itl" jobs "$checker" --offline "$copy" --at "$execution"
python3 -I llm-dlc/tools/factory_events.py --itl "$itl" jobs "$checker" --offline "$copy"
python3 -I llm-dlc/tools/factory_events.py --itl "$itl" submissions --offline "$copy"
```

At the first cutoff the job passed and six worker rows were available.
At the second, look for **bytes parent refuted** and **bytes fix established**.
The acceptance ID beside that review also appears in `claims bytes` and on
the writer submission. The same landing carried the count job. Only the
checker receipt was selected for this review.

Use `jobs JOB --json` for the exact worker inputs of each judgment. A pair
can use an earlier job than the individual sides. A later caller
qualification has its own entry on the job that checked the caller.
An accepted review can select a receipt and cite none of its worker rows.
The reader lists matching judgments only for the exact case and review bytes.
Open any event ID with `"$itl" events inspect ID --offline "$copy"`.

### Follow a result into another job

Use the second job ID from **Verified exported count in** as `consumer`.
Open the same history twice.

```sh
selected=$(cat "$lab/run/heads/input-selection")
python3 -I llm-dlc/tools/factory_events.py --itl "$itl" jobs "$consumer" --offline "$copy" --at "$selected"
python3 -I llm-dlc/tools/factory_events.py --itl "$itl" jobs "$consumer" --offline "$copy"
```

The first view shows which receipt the request selected with `--use-result`.
The final view also shows the runner's export acknowledgment. A step can
still fail or ignore an exported file. The example runs `cmp` on the copy.
Open the first job to see which later results named it. For a batch request,
the requested pins stay with the requested row even if the map returned newer work.
The result's own specification determines what reached the runner.

An ordinary `--needs` only declares a scheduling prerequisite. The scheduler
can accept a later retry. A prepared readiness bundle has stronger evidence.
The jobs view matches the resolver job, operation key and bundle digest together.
Importing the resolver later fills the link without changing earlier views.
If its summary says `none`, `import-job` can check a retained step output at
the recorded digest. The view preserves the summary alongside the checked output.
If those bytes are unavailable, import keeps the summary and reports the gap.

## Follow a submission

Use `factory_events.py submissions collect --offline "$copy"` with the same `--itl` option.
Follow the **request** ID with `itl events --from ID --offline "$copy"`. Its input leads
to the check of the local count. Follow **CommitLanded** instead for the two receipts
the writer found in the accepted commit. The second submission, `already-present`,
was satisfied at that same commit. It created no landing or receipt deliveries.
Omit the name to see all attempts. Use `--json` for the trees and receipt digests.

In a trusted writer workspace, set `ITL_EVENT_CLI` for the ordinary commit command or
programmatic `Authority.request`. The writer records a new attempt before admission.
`itl run --events` also supplies the local invocation. Set `ITL_EVENT_INPUT` to declare
an earlier observation that informed this request. A repeat of the same attempt cannot
change the caller. On a recording error, keep the writer's answer and import the scan.
Only the live observation can retain the original declaration.

The view reports **no recorded disposition** until a writer scan includes an outcome.
Import collector receipts first for direct links in the history. A completed `notify` acknowledgment ties the exact job
and receipt digest to the accepted revision. If the first scan preceded notification,
a later `JobReceiptObserved` can connect the two without changing the original landing.
Review acceptance names its own submission and revision, including when an existing
commit satisfied the request. If the writer scan came first, an exact
notification can still identify a later imported receipt. The accepted
review lists the selected jobs and matches each by source commit and receipt
digest at this cutoff. A list of job names alone cannot establish the match.
The original inputs shown by `itl events --from` stay unchanged.

## Inspect a test cost estimate

Compare the last two commands in the walkthrough. The demo ran a single test of the
registered claim list. It imported the timing twice and recorded one `TestTimingObserved`.
It then used the writer's outstanding request as an input to a local estimate.
The inventory at `$lab/run/estimate.json` has the digest shown by `history`.
The cost reader takes one page at a time, keeps only cost observations
and prints the report after the complete revision has been checked.
The writer still has work to do. Only its own handler can publish the inventory.

To observe an estimate in this checkout with the same trusted binary, run

```sh
"$itl" run --events -- python3 lib/tools/test_costs.py estimate --path "$lab/costs.json"
python3 lib/tools/test_costs.py history --itl "$itl"
```

Each refresh has its own request. The result links to the immutable timing records
considered alongside the source analysis and historical baseline. Skips and unknown
durations provide no input. A timing can first appear during estimation even though
its test ran long ago. Use `--json` for the tested tree, attempt, profile and input IDs.
Repeat an estimate and its result still lists every timing it used. The
adapter reads existing timings in groups and sends only missing or differing
measurements for append. If a lookup fails, the journal checks the whole
group on append. A changed duration under an existing ID leaves the new
request without a result in history. The local inventory has already been written.
For more than 4,096 measurements, follow the result through `TimingInputs` groups
with `itl events --from ID`. The count still describes individual measurements.
Use `history --at HEAD` in the local checkout or with `--offline` to
include only measurements and estimates recorded by that revision.
Test names and repository-relative paths enter this private history. Logs, file errors,
the producer's free text and output paths stay outside it.

A request alone leaves the result unknown. Recording failures are diagnostic.
Check the inventory before requesting another estimate. Reimporting a timing
with the ordinary `observe` command uses the same native key.

## Follow the accepted review

Run the following commands in the checkout after the demo. Both read the snapshot.

```sh
python3 llm-dlc/tools/sync.py writer status --history "$copy" --itl "$itl" --consumer review-intake
python3 llm-dlc/tools/factory_events.py --itl "$itl" claims bytes --offline "$copy"
```

Follow the **parent** review ID with `"$itl" events --offline "$copy" --from ID`.
The inputs lead through the checker execution to its original receipt. The result leads
to `ViewPublished`. Follow that publication ID in turn to see all six reviewed sides,
the selected plan and the request that reached the review handler.

A registration and a collected receipt each made evidence available. One delivery requested
the review. The accepted review covered the other notification. Inspecting this snapshot
never schedules either delivery. A writer scan without a matching delivery acknowledgment
can still record the prepared command. Its original inputs stay fixed on a later import.

For `PrepareReview`, the [reader](tools/writer_events.py) needs a unique case and plan digest
to link a plan. A link to earlier evidence requires a completed review-intake acknowledgment
for the same command, source, case and generation. Any cited job must be in the selection.
A later `covered` delivery cannot establish which notification prompted the review.

## Check what reached a destination

In `releases`, read each generation in writer order. The scripted finding assessment
proposes holding off on filing. The guard separately clears one version for release and
leaves another pending. A selection names the public commit and the decisions it includes.
Only the destination receipt records what was delivered. In this rehearsal that is
one summary at `viewer/local`. The original writer, files and keys are unnecessary for replay.

Follow the event ID on the **generation** line above the delivery with
`"$itl" events --from ID --offline "$copy"`. It leads back through both the selected commit
and the finding assessment. Use `releases --json` to compare manifest digests. A partial
delivery can share a file with an approved version. Only an identical output manifest
earns an exact match. Later holds leave earlier receipts in the report.
The initial public boundary has an empty selection. A delivery immediately after a
checkpoint can refer back to the same selected commit. The report shows the checkpoint
and the earlier selection together.

For an isolated guard, call [`writer_events.disclosure`](tools/writer_events.py) with
the same group as the finding assessments and pass its returned links into `snapshot`.
The adapter checks the signed authorization against the guard's verifier on import.
A confirmation digest selects the precise assessment revision. Older declared links
remain labeled as such. A writer scan alone can report a delivery without its destination
detail. Neither the report nor a replay authorizes a new release.

## Import other sources

[Record or follow the indexed writer](writer-observation.md) to capture complete
scans without exporting intermediate files. Select the additional queue and
accepted-review checks only when those committed source objects are available.

For an existing writer copy, run `factory_events.py --itl "$itl" import-writer FOLDER` from a separate Git worktree
using the script's absolute path. Supply the [lab](../briefs/artifacts/getintheloop-events-north-star/lab/README.md)
format with ordered `events.json` and `deliveries.json` from the same cut.
Use trusted, complete scans of one writer. Save a private `itl snapshot` after import.
The adapter reads both files into memory. Each source event must still fit in one 1 MiB
payload. The importer splits large scans across journal writes. If the delivery list
and its inputs exceed one payload, the last observation selects pages of at most 256
source events each. Use the current reader for these snapshots.
When scans share pages, the reader checks each distinct page once per
replay. Each delivery must belong to a writer event on that page. Pages
must follow writer sequence order without overlap. A missing or mismatched
page stops the report for the affected scan.

If import stops early, some source events may already be visible. The writer progress
view keeps its previous complete scan until the final observation arrives. Repeat
`import-writer` on the same files to finish. Reading progress and importing a scan
never run the pending deliveries.

To inspect the inputs to the progress view without opening the other
application records in Python, run
`"$itl" events changes --stream --offline "$copy" --source writer-progress --source-prefix writer/`.
The [progress reader](tools/writer_events.py) uses this selection for both
the automatic refresh and offline status. Both wait for a complete read.
The refresh considers observations up to its trigger, even if more work
arrived before the handler started. The saved report includes viewer
invalidations using the [same rules](tools/viewer_invalidations.py) as
the live ledger reader. You can read them without the viewer exporter,
site policy or writer database. A landed change still awaits a checkpoint
before its Git evidence can become public.

The importer prints the ID of each completed scan, including on retry. You can import
an older scan after a newer one. Progress uses the highest writer sequence and requires
a single scan that covers every observed delivery and completion. It refuses incompatible
histories. Where only transient states or try counts differ, the last distinct observation
in the journal wins. The source gives no ordering between those observations.

To see exactly what was pending at a particular scan, use its printed ID or the ID beside
`DeliveriesObserved` in `factory_events.py show`. You can select one writer this way even
when the journal contains several.

```sh
python3 llm-dlc/tools/sync.py writer status --history "$copy" --itl "$itl" --cut "$id"
```

Import the job and Java evidence first to link a writer observation to the exact receipt
or accepted review bytes. Repeating a scan preserves its original inputs, including any gaps.
To try another retained comparison use `import-java ABSOLUTE_CASE_DIRECTORY` with a case in this checkout.
Try the revision directory under `verification/projects/fasterxml/jackson-core/1693` to see an open formal claim.
These adapters read existing records and never authorize a handler.

## Follow a retained merge through review

Start in this checkout after building the binary above. The following commands add to the private
demo history. They read the frozen provider responses, round records, setup receipts and review here.
They work without the original queue, a provider account or the agent's text.

```sh
factory="$PWD/llm-dlc/tools/factory_events.py"
case_dir=$(echo "$PWD"/verification/projects/apache/commons-text/770/*/assessments/packaged-caller-qualification)
in_demo_worktree() (
  cd "$lab/run/project" || exit 1
  export XDG_STATE_HOME="$lab/run/state"
  "$@"
)
in_demo_worktree python3 -I "$factory" --itl "$itl" import-java "$case_dir" --workflow --plan-only
registered=$(in_demo_worktree "$itl" impact --head)
in_demo_worktree python3 -I "$factory" --itl "$itl" claims accent-score-is-zero
job=20261212-002413-pr-commons-text-770-review-219cf136
in_demo_worktree python3 -I "$factory" --itl "$itl" import-java "$case_dir" --workflow --job "$job"
collected=$(in_demo_worktree "$itl" impact --head)
in_demo_worktree python3 -I "$factory" --itl "$itl" claims accent-score-is-zero
in_demo_worktree python3 -I "$factory" --itl "$itl" import-java "$case_dir" --workflow
in_demo_worktree python3 -I "$factory" --itl "$itl" import-java "$case_dir" --workflow
latest=$(in_demo_worktree "$itl" snapshot "$(mktemp -d)")
python3 -I "$factory" --itl "$itl" cases --offline "$latest"
python3 -I "$factory" --itl "$itl" claims accent-score-is-zero --offline "$latest"
python3 -I "$factory" --itl "$itl" claims accent-score-is-zero --offline "$latest" --at "$registered"
python3 -I "$factory" --itl "$itl" jobs "$job" --offline "$latest" --at "$collected"
python3 -I "$factory" --itl "$itl" turns --offline "$latest"
```

The helper selects the same state directory that the demo used. Changing directories alone can
open a separate journal. Keep the helper for any further writes in this lab. With a fresh demo,
the imports add 14, 8, 65 and then zero observations. The new snapshot includes the original agent turn.
The first view shows the prediction, selected PR and admission before setup. The second shows a collected caller attempt on
each side. The final view also includes the native JVM job and the review. Follow a reviewed side
with `"$itl" events --from ID --offline "$latest"` to see both jobs. In an older history reimport
adds the missing links as separate observations. Follow the **caller** ID there.

For histories from earlier imports, `import-java` and `import-job` preserve
the requests a collector cited at the time. A Java import also preserves
earlier setup, execution and review citations. These checks use
`events lookup` only after a [conflict](../engine/python/events.md#check-a-conflicting-import).
Use a current CLI. A different result under the same key still stops the
import. On exit 5, compare the incoming keys and use the printed
`itl events inspect ID` command in the same worktree to check for a prior
event. Two incoming rows can disagree even when neither was stored.
Earlier groups in a long import may already be present.

The first line from `cases` gives an assessment ID. Follow it with
`"$itl" events --from ID --offline "$latest"`.
Use `cases --json` for the requested and admitted settings, launch choices and individual sides.
The domain request for a fresh conversation resolved to a new session. The controller selected
Codex with high effort. A controller start alone says nothing about the provider receiving a prompt.

Follow the **merge link** ID with `"$itl" events --from ID --offline "$latest"`.
Its inputs include the original selection and the exact plan registration.
The last two `--at` commands revisit registration and collection. The job's
**matching revision** points back to that same link. A job identifies plan
bytes and can match several revision positions. Use the [round view](#follow-a-whole-merge-round)
to see all the recorded plans and executions for each member, including jobs
that returned no claim rows. A plan or execution alone gives no review verdict.

Use `--workflow` for an admitted merge comparison. Combine it with `--plan-only`
or `--job JOB` to inspect a new delegation without reading its review or launch
files. Omit `--workflow` if the merge inputs are unavailable. Repeating the import
with those inputs adds the missing links. A refused member cannot
establish admission even if its comparison remains on disk. A synchronous source handoff
links the existing owner's exact review and shows zero new starts. A missing launch input appears
as a gap. Restoring that input adds a new check without changing the controller's start. A mismatched pin stops the import.
The assessment groups the evidence in that cut and leaves previously imported facts unchanged.

To see the prepared inputs shared by the Java jobs, start with the same snapshot.
The caller names its resolver. Import that job from this checkout and open
both directions of the link in a new snapshot.

```sh
python3 -I "$factory" --itl "$itl" jobs "$job" --offline "$latest"
resolver=20261211-082237-resolve-62b8f72e4402-pr-770-at-each-pin
in_demo_worktree python3 -I "$factory" --itl "$itl" import-job "$resolver" --root "$PWD"
with_setup=$(in_demo_worktree "$itl" snapshot "$(mktemp -d)")
python3 -I "$factory" --itl "$itl" jobs "$job" --offline "$with_setup"
python3 -I "$factory" --itl "$itl" jobs "$resolver" --offline "$with_setup"
```

### Check the source coverage

After the Commons Text example, use the same worktree to import its discovery export.

```sh
source_dir="$PWD/verification/experiments/merge-intake-hardening/text"
in_demo_worktree python3 -I "$factory" --itl "$itl" import-discovery "$source_dir" \
  --digest 8fe65add0ced1eb131881fb31996a8eb15a11815dbe831cbffdfbae3f5bd0fce
latest=$(in_demo_worktree "$itl" snapshot "$(mktemp -d)")
python3 llm-dlc/tools/merge_discovery.py status 26426726 --history "$latest" --itl "$itl" \
  --start 2026-09-03T00:00:00Z --end 2026-09-05T00:00:00Z --as-of 2026-12-11T06:55:15Z --format md
```

The poll found two PRs in that interval. The independent search confirmed both.
Compare #770's event ID with the discovery ID from `cases`. Follow it using
`"$itl" events --from ID --offline "$latest"` to see the rereads and the
selection for review. Omit `--format md` for the roster, the coverage frontier,
unresolved pins, open reads and a map from native receipts to ITL IDs.

For your own trusted discovery commands, set an absolute `ITL_EVENT_CLI` in
the intended worktree. After a write the adapter records one bounded scan per
affected repository. It retains the comparison and pin blocker, omitting PR titles,
operator explanations, provider error text, policy configuration and the external
review catalog. Recover a missed observation by importing a verified export. The export cannot
identify the original caller. Import and historical status leave the source and
admission gate alone.

Long scans use [ordered batches](../engine/python/events.md#import-a-long-history).
You may see individual receipts before the status advances. Retry the same export
after an interruption. Only the final `DiscoveryObserved` marks a complete scan.
Its ID still identifies the full receipt order. New scans with at least 64 receipts
use linked pages of 64 plus the remaining IDs. The adapter checks the source
history on every scan. A matching page lets it skip sending that prefix to ITL.
Each individual receipt and its references must fit a 1 MiB payload.

The reader selects the longest recorded source history when the others are prefixes.
Use `--cut ID` with the printed discovery cut for an earlier status or when the
same repository has independent enrollments. Use `--as-of` for the source clock
within that cut. Without it, ages are computed at the time of the query.
Use `--at HEAD` to bound the ITL history, including decisions made after discovery.
The list below the table links each merge to its recorded selections and memberships.
The demo's scripted intake instead shows a declared input to `local-recheck`.
The brief view follows that declaration back to the merge.

### Follow a whole merge round

Rounds are [retired](retired.md#families-and-rounds). The records of the finished ones stay, and this reads them.
From the [same demo worktree](#follow-a-retained-merge-through-review), open a round
that includes work with no review. The only inputs are local copies of the registration,
discovery export, provider recordings and round records. A synchronous source handoff
also needs the existing owner's case files or their exact local publication commit.

```sh
parent=in-the-loop-continuous-merged-pr-verific
in_demo_worktree python3 -I "$factory" --itl "$itl" import-round "$parent" 1
in_demo_worktree python3 -I "$factory" --itl "$itl" import-round "$parent" 2
in_demo_worktree python3 -I "$factory" --itl "$itl" import-round in-the-loop-merge-intake-hardening-2 5
round_copy=$(in_demo_worktree "$itl" snapshot "$(mktemp -d)")
python3 -I "$factory" --itl "$itl" rounds "$parent" --offline "$round_copy"
python3 -I "$factory" --itl "$itl" rounds in-the-loop-merge-intake-hardening-2 5 --offline "$round_copy"
```

In round 1 the queue refused three entries, took two existing reviews as inputs and
admitted three cases. Two reported and one was blocked. Round 2 links the three
existing source reviews with zero new starts. Follow either selection for Jackson
Core #1807 to see the same discovery. Both decisions remain visible. In the last
command, the assessment link opens the exact Commons Text review imported earlier.
Use `"$itl" events --from ID --offline "$round_copy"` to inspect its inputs.

The importer also accepts a declaration alone or a partial set of memberships.
Run it again as records arrive. A missing seal leaves the outcome unknown. A
reported outcome alone supplies no Java verdict. The adapter checks the saved
plan and the seal, and trusts the supplied copy for provenance. It does not
verify Git ancestry. Use `--root CHECKOUT` to read a different trusted copy.
Each round must fit [one append](../engine/python/events.md).

If a linked source review has changed, `import-round` checks the comparison,
routing, admission, plan, handoff and review together at the commit named by
that membership. It uses local Git objects only. If both copies fail, restore
the named commit or the matching case files and repeat the import. No part
of that round is appended on failure. A separate `import-java --workflow`
always checks the case you supplied. To link its assessment, supply the
edition the membership selected.

### Check the runs behind a result

The membership line names the original entry. The result can name a generated
brief that took over the work. The ordinary round import shows the queue's
account of each run, including how many legs it took. To check this against
the factory's phase records, use the same worktree and a sealed round.

```sh
parent=in-the-loop-merge-intake-hardening-2
in_demo_worktree python3 -I "$factory" --itl "$itl" import-round "$parent" 2
in_demo_worktree python3 -I "$factory" --itl "$itl" rounds "$parent" 2
in_demo_worktree python3 -I "$factory" --itl "$itl" import-round "$parent" 2 --runs
checked=$(in_demo_worktree "$itl" snapshot "$(mktemp -d)")
python3 -I "$factory" --itl "$itl" rounds "$parent" 2 --offline "$checked"
```

For Jackson Core #1769, setup took three legs. The check adds links to
generation, setup and domain starts. Only generation and setup have a
recorded finish. A policy hold ended the case for that round. No phase
is restarted. The full results file identifies the work, and each
checked launch uses the exact generation, run, client, model and effort
decision. The command leaves out session IDs, prompt text, stop messages
and fork details. Missing assembly inputs prevent this additional check.
The ordinary round import still works without them.

### Record plans as you work

In a trusted checkout use `itl run --events` with the ordinary plan check or revision command.

```sh
itl run --events -- python3 llm-dlc/tools/project_plan.py check https://github.com/apache/commons-io/pull/879
python3 llm-dlc/tools/factory_events.py claims bytes
```

This check reads a local registration. It needs no provider or checker. Setting an absolute
`ITL_EVENT_CLI` alone records the plan without a wrapper invocation. A preview, a rejected
plan and a plain read have no effect. If the invocation or client selection belongs to
another worktree, the local registration can still be saved. The diagnostic tells you
when attribution is unconfirmed. Reimport with `--plan-only` to recover a registration.
The imported plan cannot recover an unobserved invocation.

A check can return questions and a first blocker together, with exit status zero.
For example, try the same two commands with
`https://github.com/spring-projects/spring-boot/pull/51173` and `claims offline-smoke`.
Look for **PlanCheckBlocked**. That check stopped before runtime, readback and
control validation. The plan's **registered blocker** points to a
`PlanBlockerRecorded` event. It contains the SHA-256 of the blocker text.
Read the reason in the matching local plan. An import can supply that reference
even for an older journal where both outcomes were called `PlanChecked`.
Neither a registration nor a check establishes that a checker ran.

Each check or applied revision records the registration position in force.
Under a recorded client the action also cites its selected context. Repeating
the same operation on that registration in the same context adds nothing.
A different client attempt has its own selection even within one wrapper.
With only an invocation, the action appears in `claims` without a client
attribution. In `turns --json` and `legs --json`, `planActions` lists completed
checks, stops and revisions with matching executions and judgments. The `jobs` list
contains only resolutions of submissions linked to the attempt.

For a merge case, the observer then checks the frozen selection and membership.
If those files are missing, the plan and caller stay recorded. Use
`import-java CASE --plan-only --workflow` in a complete checkout to restore
the link in that worktree's journal. The historical import never runs the check command.

Each plan digest groups its own claims, attempts and review editions. A later revision can return
to the same bytes. The output lists both revision numbers and keeps a single set of claims for
those bytes. A label of **after evidence** comes from the revision record. Use `--json` for the
recorded run, affected claims and earlier jobs. Workers identify plan bytes, so their results
cannot distinguish two revisions with identical contents. A checker's execution can have no
review yet. Only the Java review supplies the conclusion. A previous registration missing from
the checkout stays separate as `EarlierExecution` when the review identifies it as such.
Filtering by claim lists only jobs with a row for that claim.

An open side can reflect a limitation in the plan itself. A pending job or a missing
execution alone cannot explain that side. Earlier imports sometimes attached the
last such attempt in the review. The claims view labels this **unconfirmed attempt
link** and lists its event ID separately as `unconfirmedAttempt` in JSON. The
original inputs remain available through `itl events inspect`.

### Find who made a measurement

Use the helper from the retained merge example. The JUnit reviews reuse one job
from revision 1 of another assessment. The original assessment later reached revision
2. The two reviews keep their own identities and cite only the earlier execution.

```sh
folder=$(echo "$PWD"/verification/projects/junit-team/junit-framework/6261/*/assessments)
in_demo_worktree python3 -I "$factory" --itl "$itl" import-java "$folder/writer03-original-review"
in_demo_worktree python3 -I "$factory" --itl "$itl" import-java "$folder/writer03-checkpoint-recovery"
in_demo_worktree python3 -I "$factory" --itl "$itl" import-java "$folder/schedule-cover-1"
collections=$(echo "$PWD"/verification/projects/apache/commons-collections/701/*/assessments/commission05-first)
in_demo_worktree python3 -I "$factory" --itl "$itl" import-java "$collections"
latest=$(in_demo_worktree "$itl" snapshot "$(mktemp -d)")
python3 -I "$factory" --itl "$itl" claims T6.8 --offline "$latest"
python3 -I "$factory" --itl "$itl" claims Q1 --offline "$latest"
python3 -I "$factory" --itl "$itl" claims Q7 --offline "$latest"
```

For Commons Collections a second job used JVM observations from the first.
Follow **measured by** for Q1 and the **admission** ID for Q7. Both attempts
withheld Q7. Only the second supplied the cited decision. In older journals
reimport keeps the original broad links and adds these exact references separately.
The importer currently supports one retained job per review and one direct
measurement source. Keep the original case, collector outputs and copies together.

### Inspect every input to a finite claim

In the Q1 report above, open the **selectors** event. The two inputs for
orders 0 and 1 come from Q1 and Q2. Q3 supplies the independent control.
The parent and fix predictions differ, and each matched its observed property.
This judgment covers the registered selector range on that deployment.
Use `claims Q1 --json` for each selector, property and worker event ID.

To start from the job, open the two receipts in the same snapshot.

```sh
original=20261210-043223-pr-commons-collect-7-review-a8c4c210
consumer=20261210-043223-pr-commons-collect-7-review-98dc3401
python3 -I "$factory" --itl "$itl" jobs "$original" --offline "$latest"
python3 -I "$factory" --itl "$itl" jobs "$consumer" --offline "$latest"
```

The first job names the second under **measurements reused by**. The
second links back under **measured by**. Both point to the same reuse
event. Only the second job has the Q1 judgments. Each side lists two
selectors and its control. In `jobs JOB --json`, the judgment's
`population.selectors` lists worker IDs in selector order and
`population.controlEvent` identifies the independent control.

For a larger example, repeat with all 256 unsigned byte values.

```sh
codec=$(echo "$PWD"/verification/projects/apache/commons-codec/434/*/assessments/commission05-roundtrip)
in_demo_worktree python3 -I "$factory" --itl "$itl" import-java "$codec"
latest=$(in_demo_worktree "$itl" snapshot "$(mktemp -d)")
python3 -I "$factory" --itl "$itl" claims RT.5 --offline "$latest"
```

Follow either **selectors** ID with `"$itl" events --from ID --offline "$latest"`.
Reimporting an older journal adds that reference without changing the original
judgment or its inputs.

### Follow a claim through a reassessment

Two Guava 8921 assessments selected the same earlier review. Try them together
using the helper above. The first import needs the selected commit in local Git,
the original plan and handoff and the collected evidence. No checker runs.

```sh
base=$(echo "$PWD"/verification/projects/google/guava/8921/*-*)
in_demo_worktree python3 -I "$factory" --itl "$itl" import-java "$base/assessments/routing-1"
in_demo_worktree python3 -I "$factory" --itl "$itl" import-java "$base/assessments/cold-start-1"
reused=$(in_demo_worktree "$itl" snapshot "$(mktemp -d)")
python3 -I "$factory" --itl "$itl" claims bounded-chains --offline "$reused"
python3 -I "$factory" --itl "$itl" claims q1 --offline "$reused"
```

Follow each **reassessed** ID with `"$itl" events --from ID --offline "$reused"`.
The original JVM observations matched on both sides. The first assessment still
shows an unresolved formal parent. Only the second cites the later cold-start job
and its independent class lookup. Inspect **q1** for a fresh measurement with a
control. The JSON view lists `reassessments` separately from the original `reviews`.
Each side identifies its prior event and, when available, its job and receipt digest.
The adapter uses the review at the pinned commit even if a newer report is on disk.
Without that local history, `--plan-only` can still show the new registration.
Source-only dispositions, separate protocol models and additional inspections
outside the claim's judgment remain in the original review.

### Check a pair of caller histories

A review can also grade the registered prediction about the two histories together.
Try Avro 3726 using the helper above.

```sh
case_dir=$(echo "$PWD"/verification/projects/apache/avro/3726/*-*)
in_demo_worktree python3 -I "$factory" --itl "$itl" import-java "$case_dir"
paired=$(in_demo_worktree "$itl" snapshot "$(mktemp -d)")
python3 -I "$factory" --itl "$itl" claims q4 --offline "$paired"
```

The fix matched. The parent differed from its prediction, so the pair stayed open.
Follow the **enumerated pair** ID with `"$itl" events --from ID --offline "$paired"`.
Both finite observations come from the job selected for that pair. Another attempt
may supply the individual judgments. Use `claims --json` or `cases --json` to see
the receipt and change plan paths, digests and exact inputs under `pairs`.
The pair applies only to the enumerated histories. The original first-operation text
can contain readback values and stays in the review file. Imported assessments keep
their original inputs. Reimport can add a new observation with the pairs included.

### Follow a sealed capture

Use the helper above and the result event ID from `turns`. This example reads only the
demo's saved writer capture receipt and private copy of its redacted segments.

```sh
result=$(python3 -I "$factory" --itl "$itl" turns --json --offline "$copy" |
  python3 -c 'import json,sys; print(json.load(sys.stdin)[0]["result"]["event"])')
in_demo_worktree python3 -I "$factory" --itl "$itl" import-capture "$result" \
  --receipt "$lab/run/capture.json" --store "$lab/run/archive/trace-cuts"
python3 -I "$factory" --itl "$itl" turns --offline "$copy"
```

The demo already linked this version, so reimport adds zero. Follow the link ID with
`"$itl" events --from ID --offline "$copy"` to see both the attempt and the exact capture.
For another trusted copy, supply the saved JSON output of `sync.py writer capture` and
its matching private `trace-cuts` directory. The adapter checks the main stream ID
against the confirmed thread or conversation and verifies the whole sealed version.
The receipt identifies the stream by ID alone. Choose a copy from the intended
provider. ITL saves metadata only.
Subagent streams stay separate. A link declares which version you chose to associate.
The cut can cover more than one turn or stop before the last incomplete record.
Resuming the thread never automatically adds the link to a later turn.

If `import-capture` reports an **ITL history gap**, check the event ID on
stderr. An unrelated unreadable tool event leaves the selected result usable.
The result must itself cite the confirmed binding. A later binding or a
second outcome cannot change the completed attempt. If this check fails,
open `turns --json` and compare `result.event`, `binding` and `thread` with
the intended attempt and receipt. Leave an unbound result unlinked.
The Python function `factory_events.import_capture` remains strict unless
the caller supplies `on_gap`.

### Reopen the same decision at different times

Use the helper above. The first command reimports the saved demo receipt and should add zero.
The other two use local commits containing the same revision of a retained brief.

```sh
in_demo_worktree python3 -I "$factory" --itl "$itl" import-brief local-recheck --root "$lab/run/project" --receipt "$lab/run/admission.json"
in_demo_worktree python3 -I "$factory" --itl "$itl" import-brief maintenance-operations --rev 4315e70c7236f6e1894fc5647f1cdbd783e7da04
in_demo_worktree python3 -I "$factory" --itl "$itl" import-brief maintenance-operations --rev 90badea9c7e986cff45c24877a40d38ba50d4747
in_demo_worktree python3 -I "$factory" --itl "$itl" briefs maintenance-operations
```

The first commit shows the decision. The second also shows domain, review and final starts.
The historical journal does not supply the confirmation receipt. The report leaves that field empty.
Use `briefs --json` to see the starts in each cut and the settings actually recorded at launch.
`--rev` reads `briefs/accepted/NAME.md` and the per-file journal in a local Git commit.
A trusted `--receipt` supplies its own copy path. Both use the checkout containing the script
unless you supply `--root`. Neither reads live queue state or starts a run.

### Recover an earlier launch input

Where a case's handoff changed after launch, append `--history-rev FULL_COMMIT` to the
`import-java CASE --workflow` command. Choose a commit of the checkout containing this script.
The reader searches that commit and its local ancestors at the literal case path for the exact
handoff digest in the phase start. Fetching is disabled. The setup job receipts still need to be
present in the checkout. Without a match the recorded gap remains.

For example, try `verification/projects/fasterxml/jackson-core/1825/*/assessments/intake-07-serial-lifecycle`
with and without `--history-rev 46c5f4c68ce99cc65ae7ad93b8d60dc949d22f16` in a checkout
that has this commit. `cases` lists each observed cut separately. The start ID stays the same.
The new check points to the historical handoff and its three setup jobs. The later Java review
still refers to its own handoff.

## Which part did the work?

| Family | Authoritative input and ITL fact | Consumer and demonstrated boundary |
|---|---|---|
| Merge | Discovery command or verified export → MergeObserved, MergeReadFinished, DiscoveryObserved | Historical status computes coverage and links to the same observation as intake. The demo replays fixture responses. The retained wave uses saved provider reads. |
| Admission | Durable definition, committed decision and `intake_delivery` receipt → BriefDecisionRecorded, BriefAdmitted. Merge round records → RoundDeclared, membership decisions, RoundSealed | Historical intake and round views read ITL. The demo uses ordinary intake with a scripted reviewer and Git plumbing in place of the jj commit service. The retained rounds include refusals and existing reviews. |
| Agent | `writer_runs`, foreground invocation, `agent_client`, `claude_events` and `CaptureStore` → AgentLegBound, ContextSelected, ContextSupplied, ThreadBound, tool events, ClientAttempt, SessionCaptured, CaptureLinked | The legs and turns views follow a writer reservation through the scripted Codex, Claude Code or agy client’s submissions. The demo stands in for the detached controller. A saved receipt supplies a verified capture version. Original archival is stubbed. |
| Jobs | `batch.submit`, `pipeline.py` and collector → BatchSubmitted, JobSubmitted, JobResolved, JobAdmitted, JobCollected, ReceiptStored, JobInputsRecorded, ReadinessReported | Jobs, turns and legs link two requests to one receipt. A second build checks its exported output. The jobs view also links retained Java attempts to shared preparation bundles. |
| Registration and checks | `project_plan` check and revise, merge membership and collector outputs → ClaimRegistered, PlanRecorded, PlanBlockerRecorded, PlanChecked, PlanCheckBlocked, PlanRevisionApplied, RoundPlanLinked, ExecutionRecorded, CheckerExecuted or WorkerOutput | The turn identifies the registration it checked and any early stop. Claims, rounds and jobs connect a merge to registrations before setup and collected attempts before review. Commons IO 879 reuses one retained job for three claims. |
| Qualification | `project_review.verify_target`, `paired_claims`, `project_assessment` and the retained review → ClaimReviewed, CallerQualification, PairedClaimReviewed, ClaimReassessed | The claims, cases and jobs views separate sides, pairs and later judgments. The jobs view follows the cited worker rows into accepted review editions. No new prover runs. |
| Landing and review | Git, `Authority.request`, `Authority.admit`, receipt and projection handlers, `writer_reviews.accepted` → SubmissionRecorded, CommitLanded, SubmissionSatisfied, ViewPublished | The submissions view connects a live request with imported receipts and the accepted review. Ordinary intake and preparation run against the retained inputs. Local Git plumbing and a fixture evaluator replace the jj submission service. |
| Disclosure | `finding_decisions` and the rehearsal guard → FindingAssessed, DisclosureDecision, EvidenceDelivered | The releases view matches the synthetic assessment revision and exact output manifest to a local receipt. One item stays pending. No issue filing or human approval is inferred. |
| Projections | Writer observations, delivery state and cost tool → DeliveriesObserved, Requested, Completed, TestTimingObserved, CostEstimateRequested, CostsEstimated | Writer status, viewer invalidations and cost history rebuild without the source database. The local estimate leaves publication pending. No viewer is deployed. |

The opt-in path keeps scheduler policy, proof judgment, Git admission and disclosure authority with their original owners.
The historical status command no longer needs a checkout of the writer line, delivery leases or a reconstructed SQLite database.
A snapshot describes current delivery state at its cutoff. It cannot recover every earlier lease transition.
The optional writer reader catches up from the local index. Cross-worktree
reconciliation uses [separate verified cuts](evidence-coverage.md).
