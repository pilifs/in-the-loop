# Prepare an ordinary brief before its turn

Use this for independent setup such as pinning a project, fetching inputs and checking a build.
If the brief needs a change that an earlier brief has yet to land, leave early setup off.
The watcher runs the usual setup agent in a private workspace. The foreground brief keeps
its turn. The future brief stays queued, with its original domain session and review settings.

## Try one brief

1. Check that the [Viewer](tools/viewer_export/) understands the preparation fields and the
   current runner reports format level 9 or later with no stale code in
   `python3 jobs/pipeline.py view`. Let an older runner hand over before starting the pilot.
2. Inspect `python3 llm-dlc/tools/brief_queue.py preparation`. The initial limits are
   one active future brief and two future briefs in progress or ready. To preview a change,
   run `python3 llm-dlc/tools/brief_queue.py preparation --concurrency 1 --ahead 2 --preview`.
   Omit `--preview` to save the limits. Neither command starts work.
3. Choose one fully written brief with setup enabled. Use `/update-brief NAME` to review
   `earlySetup=yes` and confirm the preview. The command behind it is
   `python3 llm-dlc/tools/brief_queue.py intake update NAME --set earlySetup=yes --reason "Independent setup"`.
   For a legacy entry use `python3 llm-dlc/tools/brief_queue.py set NAME earlySetup=yes`.
   New [intake](../briefs/README.md) supports the same choice. The default is **no** for
   each brief. Only apply a rolling selection when the user has authorized the criteria.
4. Leave the watcher on its normal `next`, `watch` or `single_run.py wait` cycle. Each look
   can start one eligible preparation in queue order. Review the separate run shown in
   `preparation` or `intake show NAME`. The watcher follows the usual
   [setup procedure](../.claude/skills/orchestrate-run/setup.md).
5. When a setup needs to read its job results, continue **that run** with
   `python3 llm-dlc/tools/single_run.py start RUN`. When satisfied, use
   `python3 llm-dlc/tools/brief_queue.py next --finished RUN` with the exact preparation
   run name. This records a ready handoff. Repeating the same verdict is safe.
   Only the foreground queue step can land the private head, deliver its notes and
   proceed to domain work.

## Reading shared collections

The foreground watcher can start the verification runner and collect results for
several briefs at once. Its runner record lists the selected jobs and, when the
run names are available, an `owners` map from job IDs to submitting runs. A
collection by the shared verification keeper can include jobs of another run.
The receipt's producer or submitting run identifies who should receive it.

When a watcher accepts a setup handoff, its receipt pins the attempts it
reviewed. A later watcher collection pass can clear a successful setup notice
from the private mailbox when the roster still matches, the job belongs to
that run, generation and batch, and the canonical receipt confirms the same
successful attempt with no attention or conflicts. An absent receipt, a
changed attempt, a blocked or cancelled preparation, or a failed job leaves
mail available to its owner. Service passes cannot consume this mail.

After a collection is admitted and its staged files released, the keeper can
clear the advisory collection marker under the collector lock. Every job in
the marker must belong to that admission and its local receipt must match
both the admitted tree and the current line. If the evidence is incomplete,
the next collection checks the marker again. Status and preflight reads leave
it alone.

## Limits and priority

A reservation, a running setup, a setup waiting for jobs and a stopped setup waiting for
the watcher's decision each count as one active future brief. A ready handoff occupies
only the ahead limit. The foreground has its own turn and leaves this window. Reducing
a limit lets existing work finish. The [machine's limits](operating-notes.md#the-machines-budget-that-sessions-and-jobs-share)
on sessions, CPUs, memory and spool still apply, with one session kept for the brief whose turn it is. Raising
concurrency to two also needs space for two setups under those limits.

Check `python3 llm-dlc/tools/brief_queue.py machine` before relying on advance work. If it shows
`"limits": null`, the setup agent can start, but the runner defers its background jobs until a budget
is configured or the brief takes its turn. The job view reports `early setup awaits the shared machine budget`.

Each brief has one setup owner. Its jobs can run together within the
[runner's reserves](../jobs/README.md). Foreground jobs get first access to free capacity.
Already running jobs finish normally. A shared readiness resolution needed by foreground
work can still run for that consumer. An existing active job can therefore affect latency.
The job view's `earlySetup` counts and deferral reasons help distinguish these cases.

Early setup skips a brief whose intake is pending, one that is set aside, one whose setup is disabled or already
done, and every brief behind one with `holdAfter=yes`. None starts while a hold is planned. A global queue hold applies
unless the operator authorizes one preparation below.

## One preparation under a hold

To let a setup that is **under way** finish under a hold, name it with the hold or afterwards.

```sh
python3 llm-dlc/tools/brief_queue.py hold --after RUNNING_BRIEF --finish-setup NAME --reason TEXT
python3 llm-dlc/tools/brief_queue.py hold --finish-setup NAME
```

The second form adds it to the hold or the plan there is, and holds the queue now if there is neither. The setup keeps
its permit until it is ready, whatever happens to the hold, to `holdAfter`, to the pause of advance setup or to its
brief's turn. It ends with `preparation --revoke-held`, with `--skip NAME`, or when the setup's inputs change.

To **start** a setup while the foreground must remain stopped, preview one future, enabled setup.

```sh
python3 llm-dlc/tools/brief_queue.py preparation --allow-held NAME --preview
python3 llm-dlc/tools/brief_queue.py preparation --allow-held NAME
python3 llm-dlc/tools/brief_queue.py preparation --revoke-held
```

The second command grants one generation an exception to the current queue
hold, preparation pause and earlier `holdAfter` boundaries. The third withdraws
it. Configuration never launches an agent, but the permit can immediately
make that owner's queued jobs runnable. A normal watcher poll can reserve
a fresh setup. An existing stopped worker still needs an explicit continuation.
A changed hold, replacement, withdrawal, pause, resume or
handoff invalidates the exception. Capacity limits and budget checks remain in force. Running jobs
can finish. The foreground hold and ordinary landing rules stay intact.

## Control and recovery

Use `python3 llm-dlc/tools/brief_queue.py preparation` with these options.

| Option | Effect |
| --- | --- |
| `--pause` or `--resume` | Stop or resume new early admissions. The foreground continues. Existing processes can finish. |
| `--retry NAME` | After resolving a blocker, reopen a stopped controller for continuation or make a stale or cancelled attempt eligible for a fresh reservation. |
| `--skip NAME --reason TEXT` | Discard a stopped or ready handoff and let ordinary setup run when due. Preserve its history and the brief's setting. |
| `--preview` | Inspect the proposed policy and selection without saving or launching. |

Changing the brief to `earlySetup=no` revokes its early job permit. Work already executing
may need to finish before a new attempt. A failed job-queue read keeps the preparation active
with its permit and slot intact and retries on the next poll instead of blocking it.

The same holds while the run's own state (`watch.json`) is there but can't be read. The preparation keeps its state,
its reservation and its permit, `attention` names the file, and the first poll that can read it goes on. Until then
`--skip`, `--retry` and the handoff are refused. For a new early setup, any run with such a state counts as one at work.
The queue never changes the file. If it stays damaged, the user decides about it. Once it is gone, the
preparation counts as one without a controller.

A reservation belongs to the leg that it was made for. While the writer has a newer launch open than the leg that the run's state
shows, no poll, acceptance, skip, hold, move, removal or landing gives it back, and `--finished` isn't accepted. The preparation keeps its state and
`attention` says that the next leg is being started. If nobody starts one, `single_run.py stop RUN` cancels the launch and
frees the reservation.

If the state is gone or has changed between the check at the brief's turn and the handoff, `next` names the file and
adopts nothing. The preparation stays ready, and the next `next` checks it from the start.

An interrupted reservation with no confirmed
controller requires inspection. Reconcile an ambiguous launch with the writer before retrying.
Never launch a replacement by hand. A blocked handoff waits for the watcher when it reaches
the front. A stale or cancelled handoff falls back to ordinary setup once drained.

The queue checks the brief body, setup settings and prompt, attachments, routing
and referenced profile files. Queue moves and domain-only edits can reuse the handoff.
Acceptance and reuse check the controller, clean private head, completed setup page,
job attempts and readiness bundles in contributed setup records. A changed receipt blocks
reuse. Recheck project-specific assumptions when judging the setup, especially any
dependency on unfinished work in another brief.

The queue journal records preparation state changes. The Viewer separates setup time before
the turn, remaining setup wait and handoff delay. Time before a turn measures overlap.
It cannot by itself establish how much faster the proof ran. Cancelled and stale work keeps
its recorded cost, with missing cost reports handled by the normal reservation rules.

## Recording managed work

Run the following in the integration checkout. Choose an absolute trusted ITL
executable outside a mutable build directory. Configuration tests a synthetic
launch in disposable storage and pins the executable digest. It starts no agent.

```sh
python3 llm-dlc/tools/managed_recording.py configure --itl "$ITL" \
  --preparation NAME --keeper --attempts --required
python3 llm-dlc/tools/managed_recording.py status --worker /absolute/path/to/worker
python3 llm-dlc/tools/managed_recording.py disable
```

`--preparation` selects a brief's early setup or an exact preparation run.
`--brief` selects all managed phases of the named entry. Repeat either option
or use `--all` for all managed controllers. `--keeper` separately enables
repository-wide keeper collection, resolution and new runner processes.
An already running service keeps its environment. `--attempts` also creates
a private submission roster. `--journal-write` explicitly requests the
[temporary journal grant](factory-events.md) for eligible sandboxed clients.

The settings live outside the repository under the operator's private
`~/.local/share/in-the-loop/managed-recording` directory, keyed by the
integration path. A saved policy replaces ambient recording selection for
managed launches. Disablement suppresses inherited settings. Without a policy,
the existing environment opt-in still works. The watcher, queue next, wait
and direct continuation use the same controller. `--required` gates the
launch on compatibility and a confirmed controller binding. After dispatch,
observer failures never retry client work. Optional mode records missing
capabilities where possible and warns on stderr.

## Reopen a retired workspace

The controller registers the leg binding, stream identity, generation,
binary digest and starting position. At exit it takes a private snapshot and
replays it before recording its head. A snapshot failure preserves the launch
record. Retry the seal before retiring the worker. Replacement, cancellation
and pruning check registered evidence again.

```sh
python3 llm-dlc/tools/recording_archive.py list
python3 llm-dlc/tools/recording_archive.py seal BINDING
python3 llm-dlc/tools/recording_archive.py export --brief NAME --itl "$ITL" --out "$CUT"
python3 llm-dlc/tools/evidence_coverage.py report --manifest "$CUT/manifest.json" --itl "$ITL" --out "$REPORT"
```

Use new private output directories outside repositories. Add `--integration`
to export if the collector journal is available. Copies contain complete
private streams, including unrelated work. Keep them private. Worker cuts are
selected by explicit controller identity. The roster covers recorded time
windows and never establishes a complete count by itself. A worker without a
registered launch cannot gain historical turns from this process.

## Upgrade a stopped worker

Withdraw its permit before upgrading. Check that the private workspace is clean,
its last launch is complete and no jobs are running or waiting for collection.
Use the integration checkout with the current factory installed.

```sh
python3 llm-dlc/tools/brief_queue.py preparation --upgrade NAME --preview
python3 llm-dlc/tools/brief_queue.py preparation --upgrade NAME --confirm DIGEST
```

Review the previous head, integration line, changed files, job count and
missing capabilities. A local merge is prepared in disposable scratch.
Competing edits to setup files, private factory changes, a changed owner,
a changed head or a different launch prevent selection. A private receipt
records the recovery revision before the checkout moves. The original
workspace, controller session and job identities remain unchanged. Only
setup records contributed by the worker count toward its handoff.

To restore the previous revision, preview `--rollback-upgrade NAME` and
repeat that operation with its own `--confirm DIGEST`. Recovery requires
the exact upgrade head and no intervening leg. If interrupted, inspect the
current parent and the recovery receipt before choosing either operation.
The controller stays stopped. Neither operation clears job failures,
admits work, issues a permit or starts a client.

## A documented consumer limitation

A setup agent can record that some requested inputs were withheld while
other cases are usable. The operator or watcher can explicitly accept that
narrower scope for handoff. Preview the exact job IDs and evidence.

```sh
python3 llm-dlc/tools/brief_queue.py preparation --acknowledge-withheld NAME --preview
python3 llm-dlc/tools/brief_queue.py preparation --acknowledge-withheld NAME \
  --job ID --reason "Explain the missing input and its effect on domain work" --confirm DIGEST
```

Repeat `--job` for all selected jobs, including in the preview for a subset.
To remove a decision use `--revoke-withheld NAME --job ID --preview`, then
repeat with a reason and the new confirmation digest. The command runs no
setup or proof. Never acknowledge a missing input that the intended work
requires. Resolve it through normal setup instead.

Only a blocked, never-executed, unsuperseded task with one failed consumer
readiness dependency qualifies. Its own committed setup record must describe
the withheld task. The integration line must contain the same operation and
a failed resolver receipt with an explicit matching withheld verdict. Changes
to the job, record, receipt or generation invalidate the decision. All other
holds and outstanding jobs still count. The watcher must continue the worker
to inspect later results before accepting its setup. The original blocked
jobs and setup limitations remain visible after handoff.
