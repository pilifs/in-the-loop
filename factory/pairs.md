# Interactive pairs

The [pairs skill](../.claude/skills/pairs/SKILL.md) lets existing interactive sessions share feedback through [ITL work](../engine/work/README.md). The owner decides when to read it and whether it applies. The skill never types into another pane, wakes a client or gives operational authority. Managed runs keep their [review and landing procedure](../.claude/skills/orchestrate-run/review.md).

## Enable the shared journal

Use the same local user, Git common directory and ITL state home across checkouts. The operator checks `itl version` and `itl work status` from the integration checkout. For a new repository initialize the shared journal once with `itl work init`. If an existing journal cannot be found, check the repository identity and state home before doing anything else. Never initialize a substitute or use the dark run's journal.

After the [event declarations](../.itl/events/pairs.toml) land, run `itl work kinds check`. Review the differences and run `itl work kinds update` there to install reviewed kinds. Check again. For an older workspace without this command, first check that it is idle, clean and integrated. Follow the [existing workspace procedure](../llm-dlc/operating-notes.md#a-fresh-jj-workspace) for status and recovery, then start an empty change on the exact landed line in that folder. Use the same landed client code in each workspace. Neither checking the roster nor joining installs kinds or hooks.

The user chooses the participants. Give each editor an existing private jj workspace to keep. Follow the [workspace procedure](../llm-dlc/operating-notes.md#a-fresh-jj-workspace) once if none exists. Keep all prior workspaces intact. Inspect the roster with `python3 factory pairs`.

## Check the current work update

For your own obligations check the current assignment and
[`python3 factory pairs mailbox`](mailbox.md) on join, return or a missed notice.
Use `python3 factory pairs mailbox --wait 300` in the foreground while assigned to watch.
Only the installed reader can present signed work. Keep [peer-only checks](pair-receive.md)
for recovery. Use the following named updates when inspecting other rounds.

```sh
python3 factory pairs updates
python3 factory pairs updates Cedar
python3 factory pairs updates Cedar --wait 120
python3 factory pairs updates Cedar --also Oak Elm --wait 120
python3 factory pairs updates --full
python3 factory pairs updates Cedar --json
python3 factory pairs -- updates   # roster entry for a participant literally named updates
```

The updates view shows one current message per open worker or reviewer round. Give the exact, case-sensitive seat name to narrow the list. Each row names the seats still open. One partner closing leaves the other partner's row in place, even if the worker has already started another round. Support roles have no row of their own. A blocker from any active participant appears with the round. Checks and blockers come first, then inclusion, matching reviews, other handoffs and ordinary progress. The short answer counts any hidden rows at the end.

A review can match the phase, base and revision while the handoff remains outside the line. A review from another base covers a different range. Only writer evidence establishes inclusion, including through a different merge. A blocker or an open review can remain after inclusion. A request to recheck ownership or inclusion withholds the success message. A newer handoff or resumed work supersedes the old one. Check the full range with `--full` or `--json` before relying on a short revision. An unchecked base or an incomplete handoff still needs a check even when the writer can place the revision on or outside the line. A replaced base, equal endpoints, contradictory evidence or uncertain ownership still withhold a success message.

When a new worker takes over the same round, an earlier worker’s handoff can appear beside current progress. JSON keeps it under `earlierHandoff`. Its location says nothing about the new work. A new handoff supersedes it, and resuming that new work cannot bring the old handoff back.

Use `--wait` with a named selection for up to 300 seconds. It reads immediately and about every 15 seconds, including a final read at timeout. Source reads take additional time. It ends on a changed update, inclusion, a blocker, uncertainty, loss of assignment or timeout. Each read checks the writer again even at the same ITL sequence. Equivalent reports and unrelated line movement stay quiet. A moving read gets one retry. Observations taking a minute or longer are discarded. A timeout means only that no qualifying change was observed. Changes between reads can go unseen.

Use `--also` for more exact editor names, up to eight distinct names and 32 entries counting repeats. Repeats count once in the answer. Every poll
uses one shared observation. Two partners in the same round share a row. A change by an unselected
partner can still affect that row. The first observation fixes the assignments being watched. If
one seat leaves, check the remaining partner's update separately from the lost assignment.
The wait never transfers to a new round because a name was reused.

For several names, `--json` gives the original and current seat details in `scope`, plus
`unresolved` names that need another look. A missing assignment, a change of owner and
an unreadable source have separate labels. Read all rounds' `reasons` and `seatChanges` for
simultaneous changes. The single `wait` value gives the first applicable reason in order
of evidence problems, missing assignments, blockers, inclusion, other changes and timeout.
Without `--wait` the command reads once. No background process or saved position remains.

Read the UTC observation and message even on exit 0, which includes a quiet timeout or an empty selection. Exit 2 means invalid arguments. Exit 3 means evidence needs checking. An unreadable journal gives no answer about open work. In JSON, `updates` is then null. A verified empty selection is an empty list. Compare `material` only for the same assignment and repository. For independent verification use `python3 factory change show REVISION`.

The board never delivers advice, wakes a client or grants authority. The usual Factory call accounting applies. If the user's existing instruction says to continue after inclusion, return to “Everybody” and your own section once you verify the revision. If told to wait for the user, keep waiting.

## Read the advisor’s overview

The [private web projection](../build/observability/README.md#observe-pairs) shares the desk rules. It omits the
timeline and uses approved names with neutral fallbacks. Its limit of eight recent closures does not limit open work.
The [operator runbook](../build/observability/pairs.md) covers serving and refusal.

Anyone in the checkout can ask. The desk never joins, watches windows, opens private notes or reports, delivers advice, moves workspaces or runs a landing preview. Normal Factory call accounting still applies.

```sh
python3 factory pairs desk
python3 factory pairs desk --full
python3 factory pairs desk --json
python3 factory pairs -- desk     # the participant literally named desk
```

Read **Needs you** as a suggestion to verify. A declared stop followed by several held checkpoint items for one owner gives one return check. A later start can leave a partial batch. Check the remaining offers until the items leave holding. Decisions on released advice and any outstanding review are separate. A stop says nothing about client health. Never wake a client from this view.

**Working** shows the latest reported work. A review matches only an observed worker handoff with the same phase, full base and revision, from the current assignments. Resuming work retires the old handoff. Listed reviewers may be only part of the required set. **Ready to land** stays unestablished. Verify verdicts, series checks, current preview, holds and user authorization through the existing [handoff procedure](#review-and-handoff).

A pending workspace move stays in the evidence from the first reading. The desk suggests checking it after one minute, the observation interval used in the trial. An absent or backwards timestamp cannot suppress the check. A checked move clears it. This rule uses the time recorded on the intent and the current observation, with no timer or state between calls.

When a handoff reports its base as its head, the desk shows `no-change`. Review can continue on that scope. Even if an earlier round landed the base, this handoff supplies no new candidate to verify or clean up.

If a handoff base descends from history the writer has replaced, the worker needs to coordinate a move and refresh both reports. A base on an earlier private part remains valid unless it contains replaced history. The desk never performs the move. Receipt disagreement on a closed round stays in its history without reopening the round or making current coverage partial. Missing live writer evidence still needs a check.

**Coming up** shows three rows and counts the remaining rows after grouping. Unassigned checks come first. A shared row takes the highest priority of its members. Within a priority, moves and cleanup precede ordinary checks because a new writer change can affect an older handoff. The remaining checks use the newest evidence first. Repeating an equivalent report does not advance it. Reviews already under way and routine inbox work come last. **Needs you** already covers return checks. Use `--full` to see the rest and each owner's evidence.

Owners returning after integration share one reminder. Moves off replaced history, a missing writer, and verification waiting for a paused writer each get a single row for all affected rounds. When the user has announced a landing hold outside the writer, use `python3 factory pairs desk --landing-hold` to show it for this read only. It never sets or clears a hold. The desk cannot infer a private decision from silence. In JSON, `comingUp.rows` carries the ordered groups and their original action subjects, and `comingUp.hidden` counts rows outside the short view.

A direct acceptance can admit a merge commit. A satisfied request found the revision already included. Indirect inclusion has ancestry evidence without a direct receipt. Each owner's close is separate. A closed roster cannot prove a landing. **Watcher questions** need the owning queue, outside this view.

Use `--full` for reasons, expiry, event IDs and history. Keep each `--json` answer private.

### Compare saved desk answers

Save each reading in a new owner-only file outside the checkout. For example, in a private directory,
set `umask 077` before redirecting output. With the two files already saved, compare them in reading order.

```sh
python3 factory pairs changes before.json after.json
python3 factory pairs changes before.json after.json --full
```

This reads only the two files. Normal call accounting still applies. Use regular files you own,
up to 16 MiB each, with no access for others. A symlink, malformed answer, incompatible policy
or different known repository stops the comparison with exit 2.

The short answer counts unchanged open checks and leads with changes and gaps. Use `--full` or
`--json` for every subject, version, group membership and both sets of positions. A group can
gain and lose members at the same count. A matching review can end a check while both seats
remain open. Only an explicit close in consistent forward history counts as a new closure.
Missing coverage leaves disappeared checks unverified. Exit 3 means partial evidence or
uncertain work order, including a lower sequence or another head at the same sequence.
Changes are relative to the supplied order. The two files alone cannot establish writer
ancestry, a current landing, or permission to act. For a manual comparison, follow these steps.

- Check the response `schema`, `policy` and `cut.repository` first. The work head and sequence and the writer line and journal are independent pins. `observedAt` is the read time in Unix milliseconds.
- Compare `coverage` and the `subject` and `material` fields on rounds and actions. A stable subject groups a concern. A changed material version warrants another look. Pure clock changes and unrelated commits leave versions alone. Check assignment and owner generation before acting.
- Read each seat's progress, last boundary, earliest release counts, inbox size and cleanup separately. Use `history` for the sequence behind a recommendation. The desk saves no cursor or private text. Keep any captures private.

Exit 3 means coverage is partial. Check the listed gaps and retry at a safe boundary. A moving journal gets one retry. Recheck writer evidence with `python3 factory change show REVISION`. A missing source cannot clear an earlier concern. If an owner disagrees or the desk is unavailable, disregard that suggestion and continue with the existing roster, manual checks and writer. No installation or rollback operation is needed.

## Assign a stream to a pair

For campaigns and ad hoc work, look at everything still open before each round.
A design decision or a foundation that other pairs need can justify a separate round.
Once the direction is clear, **bundle the remaining small items by stream, one pair per stream**.
Before sending a small item alone, ask what prevents the pair from finishing the next related
item in the same delivery. A separate plan row, commit or rehearsal is no reason to stop.

1. **Group by outcome.** Keep the pair that knows the work where possible. Give it one short
   assignment with the goal, ordered items, dependencies, required checks and where to stop.
   Keep item IDs for tracking. Split where another owner, a required intermediate landing,
   a separate permission or a change of direction intervenes. Keep independent work moving.
2. **Prepare the next round while this one finishes.** The actions advisor resolves file
   overlaps, agrees on landing order with the watcher and arranges authorized closes.
   Schedule the next bundle as early as the permission allows. Use [landing conditions](#wait-for-a-landing-before-offering-a-notice)
   where applicable. Check the current owners, review, landing and availability before the next start.
   Close both seats before either one gets the next start, and leave no note for a seat that is
   about to stop. A late note or a partner who has moved on holds up the close.
3. **Bundle before freezing.** For a [standing list](#sign-a-standing-work-list), give the
   bundle one queue number. Keep existing signed entries, sources and limits intact.
   For personal approval put one message per pair in [one numbered group](#approve-a-numbered-group)
   where possible. State the decisions plainly. Keep watcher requests and other direct
   decisions under **Yours**. Group approval cannot settle those. A decision that is stated
   in the message itself counts once the user approves that message personally.

For example, a single assignment can cover two folder moves.

> Move the definition code first, then the intake code. Rehearse each move on its parent,
> check that both import paths load the same module and keep each move in a separate commit.
> Hand off the series together for one review and landing. Leave the live inbox where it is
> until the user decides to switch.

For an ad hoc command fix, include the related help text and stale examples in the same assignment.

Use the [worker and reviewer procedure](../.claude/skills/pairs/pair.md#first-slice)
for the whole delivery. Preserve frozen terms, holds and all required checks, including
launcher kill checks. Only the authorized watcher can land the reviewed revision.

## Start a round

For new assignments use the [quick-test decision table](../llm-dlc/operating-notes.md#a-commit-runs-the-quick-tests-and-the-replays)
and the [participant mailbox](mailbox.md). Generated starts name the guarded procedure.
Earlier frozen packets keep their exact terms on reread. Never replace a held or incompatible
packet with a new send. A new start must pass the existing checks on its own terms.

Load `/pairs worker WORKER` in Claude or `$pairs reviewer REVIEWER` in Codex, or read the skill directly. Use the team name and round to identify the current piece of work. Example commands for three different sessions follow. Each runs from its own assigned checkout.

```sh
python3 factory pairs join WORKER worker TOOLS cleanup-1
python3 factory pairs join REVIEWER reviewer TOOLS cleanup-1
python3 factory pairs join ADVICE actions DESK shift-1
```

Use short, non-sensitive names. The role can also be `advisor`, `log` or `watcher`. The client session identifies the caller. Window numbers, pane titles and inferred idle state have no authority. To replace a stopped session with the user's authorization, read `python3 factory pairs NAME --json` and repeat that assignment's join from its original checkout with `--replace ASSIGNMENT`. The old session loses access. Never retry a content-filter stop or switch clients on your own.

## Reuse the same workspace

From each editor's assigned workspace run `python3 factory pairs sync` before starting a fresh slice, after integration and before switching domains. Work in small slices and use the normal `sync.py commit` procedure. The helper selects the [canonical writer line](../llm-dlc/specification.md#local-commit-writer). A repository without a writer uses the default workspace's sole parent. Nothing moves the publication branch.

- A clean, integrated working copy advances with a new empty change in the same folder. Busy managed workspaces, other owners, merge parents, conflicts, unlanded work and uncommitted edits stop ordinary catch-up. Even when the parent is current, check for edits before switching domains.
- Only after all processes using the files have stopped, use `pairs sync --draft` to rebase just the unnamed, unpublished working change over unrelated trunk edits. Check the new parent, `jj diff` and the affected tests. For overlap, preserve the work and reconcile separately. Follow [stale workspace recovery](../llm-dlc/operating-notes.md#a-workspace-that-goes-stale) on a stale checkout.
- To review or adopt a partner's latest reported revision, use `pairs sync --partner NAME --rev FULL_SHA`. Read the diff first. A private parent must be an ancestor of the proposed revision. A clean reviewer may also leave a worker revision when the journal confirms it followed that exact parent and the reviewer added no commit. This covers a worker replacing or splitting a proposal. If the two lines diverged, agree on one integrator and follow the [merge rules](../llm-dlc/operating-notes.md#merging-lines-that-both-committed). Do not rewrite a prepared candidate.
- After an interrupted move, use `pairs sync` again. It checks the saved intent against the actual working copy before allowing more changes. Inspect any mismatch. Never repeat the underlying jj operation blindly.
- After integration, finish outstanding checks, deal with the inbox, then `pairs close`. Start the next round with the same logical name and same workspace. There is no automatic pruning, reassignment or bypass for a stranded candidate. While either partner has the round open, the [clean-up report](../build/landing/prune_workspaces.py) keeps the workspaces of both. Between two rounds nothing does, so start the next one before anybody cleans up.

ITL records both directions of the ownership claim together. The enrolled session and folder opt in to checks on writer-backed `sync.py commit`, including `factory change commit`. Private markers beside the local ITL repository identity select which callers to check. A person at their own terminal retains control. An unrelated checkout and caller need no journal access to commit. This is a guard on participating tools. It cannot stop arbitrary shell edits or an older client. The caller must check for active jobs and background tools before a move.

## Request integration

The [watcher mailbox](mailbox.md#watcher-merge-requests) derives a merge
request from matching final reports. Review is the default. Use `--clear`
only for an unconditional final review of the worker's current handoff.
Only the operator can enable automatic fast-forwards and clean replay for the
assigned watcher. Continue to use the reviewed revision after a replay.
`python3 factory change show REVISION` reports the admitted ID as `landedAs`.
Integration and both participants' finish checks remain separate.

## Finish your own landed assignment

Use this shortcut only when you have already been told to finish and nothing is using your
workspace. Keep your final `handoff` or `reviewed` status. Both editors finish separately.
With the assignment ID and the full handed-off Git revision from `python3 factory pairs NAME`,
inspect the prerequisites or finish directly.

```sh
python3 factory pairs finish "$assignment" "$revision"
python3 factory pairs finish "$assignment" "$revision" --apply
```

The first form is read-only. The second uses the ordinary clean sync and closes just that
assignment. It checks both final reports for the same phase and range, including a partner's
report immediately before closure, and checks writer inclusion and follow-up work separately.
A matching report grants no approval. A report-only handoff, a campaign, uncertain evidence
or work requiring judgment stays on the manual path.
Send the close as soon as review and inclusion permit. No fixed delay is needed.
The ledger cursor must match the observed writer journal before zero outstanding
pair follow-ups can be confirmed. The check covers the incoming commit and the receipt's admitted commit, which can
be a merge. For indirect inclusion there is no receipt, so only the incoming commit is checked.

Exit 3 identifies an unmet check. For example, if your stop is missing, finish your own
`pairs mailbox stop --id ID --full` at the actual stopping point and decide the advice.
The shortcut never takes those steps for you. It leaves drafts alone. After an interruption,
inspect the same IDs. A recorded close settles that assignment even if the seat has been
reused. A pending clean move is reconciled before another move can start. If the sync
succeeded and closure stopped, the workspace stays at its new parent. Ordinary
`pairs sync` and `pairs close` remain available.

## Exchange advice

Write a short note in a private file outside the checkout. Use plain UTF-8 up to 32 KiB. Keep secrets, raw panes and restricted case material out. The permanent journal holds typed facts, references and digests. Private text lives under `$XDG_STATE_HOME/in-the-loop/pairs` (default `~/.local/state/in-the-loop/pairs`). Local processes under the same account can read this state.

```sh
python3 factory pairs leave WORKER timing NOTE_FILE --at stop
python3 factory pairs mailbox checkpoint --id first-commit
python3 factory pairs mailbox stop --id end-of-slice
python3 factory pairs decide ADVICE_ID already-handled --rev FULL_SHA
```

The first command runs in the sender's session. The rest run in the recipient's. All answers also support `--json`. Follow the [mailbox table](mailbox.md#participant-procedure) at real breaks. Waits never release advice. Choose a shorter wait if the client's timeout would interrupt it. Between workers and reviewers of one round checkpoint delivery is the default, so a reviewer can also hand over to the next one. A related pair may request `handoff` for a dependency. Other input waits for `stop`, including advisors' notes. A completed stop includes earlier classes. Use `mailbox start --id ID` only at the next authorized return after a stop. A pause, compaction, timer or client failure releases nothing. No agent is launched to drain advice.

A boundary freezes a journal sequence. Newer items wait. A stable `--id` reuses the cutoff on retry. Repeating an identical note is idempotent. Reusing a topic with different content replaces your open suggestion. Use another topic for independent work. `pairs withdraw ADVICE_ID` retires your outstanding suggestion. Matching copies in a digest retain their own IDs. Decide each ID. A missing or changed note is reported as unavailable.

Use discretion. Choose `adopt`, `adapt`, `already-handled`, `stale`, `duplicate` or `decline`. A short reason can go in `--reason FILE`. Check conditions again before acting, especially when a setup had to be idle. A decision never runs the suggestion.

To reconsider later, use `pairs decide ADVICE_ID defer --until stop --reason FILE` and
name the trigger. Use `--until handoff` only if the original delivery terms allow it.
Keep the **successor ID** and earliest eligible break from the receipt (`successor`
and `earliest` in JSON). Decide that new ID when the mailbox offers it. After a lost
reply check ownership and progress before retrying the exact original decision with
the same reason and terms. A changed boundary is refused. The link remains the same
even after a withdrawal, replacement or later decision. It cannot establish what is
currently open.

`pairs NAME` shows recent dispositions and the participant's latest progress report. Beside it, `stopped` gives the time of a declared stop until its owner checks again or reports work. Notes for a stopped partner wait until the user returns to it.

## Review and handoff

Follow the [worker and reviewer procedure](../.claude/skills/pairs/pair.md) from join through closure.
Agree who checks the final series. Give feedback before reporting reviewed.
Keep the question, decision owner and next check with a waiting or blocked report.

Use `pairs status working PHASE --rev FULL_SHA` at a checkpoint. The first `pairs sync` of a round reports `working` for you. Record testing, waiting, blocked or incomplete work using the corresponding state. The reviewer uses `pairs status reviewed PHASE --base BASE --rev FULL_SHA --report FILE`. The worker uses the same form with `handoff`. Keep reports short with links to evidence. Include dispositions, limits and the final series check. Review the uncovered delta after a later change.

For a historical range, [`itl why REV --collaboration`](../engine/cli/README.md#see-who-reviewed-a-change)
shows which exact revisions had a reviewer report and what changed afterwards. It reads the shared journal
without releasing advice. A completed report stays tied to its original Git objects across a line move.

Use the [advisor's readiness checks](../.claude/skills/pairs/desk.md#overview-on-demand). See `python3 factory change preview REV` and `python3 factory change show REV` for the current integration evidence. An ITL handoff alone cannot prove readiness. Only the existing authorized watcher handles the landing.

## What survives a retry

The [queue](../build/orchestration/pairs/pairs.py) hands an item to a holding consumer. At a qualifying boundary, one ITL transaction checks assignment and topic versions, records an offer, takes the exact item and settles the held copy. Only the recipient's inbox gets that offer. Decisions settle the offered copy in the same request that records the decision. Deferrals create a new held item. No lease runs while somebody thinks. If the journal is unavailable, inspect the roster and inbox before retrying. Use the same IDs and content.

The [workspace helper](../build/orchestration/pairs/pair_moves.py) locks the assigned checkout across a move and records the intended snapshot and destination before touching jj. A move receipt follows inspection. The same local lock protects a participant's commit. A changed session or assignment cannot take over another session's pending note by choosing its name.

## Rehearse a signed message

Try `python3 factory dispatch demo` for a fictional 16-seat round. For your own review, type
`python3 -m factory.services.dispatch_terminal rehearse` in a personal terminal. Both use a fresh
Git folder, a disposable ITL journal and a temporary signing process. No live clients are contacted.
The sender is **Rehearsal operator**. Never give this rehearsal your key or real work.

For a different fictional packet, save `python3 factory dispatch example --json` to a private file
and edit it. Use only the example seats. Pass the filename with `--packet FILE` to the terminal rehearsal.
The fictional actions advisor submits the file. The terminal rechecks it after signing, so a change
during review stops the batch. The stored reader copy no longer depends on that path.

Choose a section such as `#2`, an individual such as `Elm-R`, or both to exclude them.
Press Enter to keep the message or provide a private UTF-8 replacement file. Check the selected
seats, routes, expiry, shared text and per-group text. Confirm once by typing `approve N` with
the displayed count. Any other reply cancels. You can cancel outstanding delivery before the
fictional recipients read. Exiting removes the disposable repository and signer.

`python3 factory dispatch --help` lists the commands for a running rehearsal. The fixture supplies
`ITL_DISPATCH_TRIAL` to its own children. A child uses its own client session to read and acknowledge.
Without a trial these commands refuse. They never open the default journal. A delivery receipt
confers no authority to land, push, publish or grant permission.

For the Claude relay the actions advisor can wait for its own draft with
`python3 factory dispatch wait --draft DRAFT --seconds 28800`, then use `python3 factory dispatch relay BATCH`.
The fixture resolves the registered session ID in a synthetic client listing. A missing or ambiguous name
leaves the notice waiting. The relay receives a name and a neutral reference once. After a positive client
answer it records `python3 factory dispatch relayed DELIVERY accepted`. If unsure it records `unknown`.
Neither answer means the recipient read the message. Avoid sending again.

### The signing boundary

The default walkthrough runs a separate temporary signer. For a terminal trial with a disposable,
password-protected Ed25519 key you created, add `--test-key /absolute/path/to/test-key` to
`python3 -m factory.services.dispatch_terminal rehearse`. Use a fresh test key, never a personal or production
key. The terminal reads its `.pub` companion and passes the exact manifest on standard input to
[OpenSSH](https://man.openbsd.org/ssh-keygen.1) with `-Y sign`. Only OpenSSH opens the private key
and asks for the password. No agent or askpass environment is passed to it. Ctrl-C cancels. Expiry is
checked again after signing. A signature over the test namespace never proves operator approval.

A signer takes bytes and returns a detached signature. The user can replace that step with a hardware
signer that produces the same signature format. Verification uses a fixed principal and namespace
and the exact public key. The production key is deliberately absent. The user must choose an independently
protected public pin and trusted installation before enabling real dispatch. A caller-supplied key,
session label, environment or journal entry cannot install one.

### What a receipt means

Only the intended root conversation may read a message. The first read requires the selected assignment,
the current owner, both session bindings and no workspace move. After closing a round, a session with
a read receipt may return while it still owns that seat and the message is valid. Replaced sessions,
changed instructions before approval, expired approvals and cancelled deliveries stop the operation.

A batch can only carry ordinary messages. The reviewer sees this restriction and the signature covers it.
The draft check flags common direct requests for privileged actions. Text matching cannot establish intent.
No consumer may treat any message or acknowledgment as permission to land, push, publish or change access.
The dispatcher exposes no such operation. A notice grants nothing, even when the client renders it as user input.

An attempt with an uncertain outcome stays unknown. Check the recipient's read and acknowledgment
before doing anything else. Stopping the dispatcher leaves the rest of ITL work running. Restarting
does not retry a notice. Cancelling a batch stops future reads and leaves observed receipts visible.

### Check the rehearsal result

For the unedited example expect eight Codex acceptances, seven Claude acceptances and one paste line.
The first summary has 15 accepted, one offered and zero acknowledged. The final summary has 16
acknowledged after the fictional readers run. A receipt means the recipient acknowledged the message.
It says nothing about whether the task started.

For a shorter exercise exclude `#2 #3 #4 #5 #6 #7 Willow-W`. The terminal should show Birch-W,
Birch-R and Willow-R, flag the incomplete Willow group and ask for `approve 3`. The Birch reader
gets the shared text and its own section. It never needs to reopen the file that supplied the draft.
Try cancelling before collection to see the difference between offering a notice and retrieving the message.

Keep real delivery off. A real rollout requires separate authorization, a trusted installation of the reader,
an independently pinned public key, a rule the clients actually load and a way for sandboxed clients to
use the reader. The actions advisor needs an active assignment. A simulated acceptance cannot settle
whether a particular client can read in its current environment.

## Use the separately installed dispatcher

The checkout has no switch for live delivery. The [bundle builder](../build/orchestration/pairs/dispatch_bundle.py)
writes one executable with isolated Python imports. An administrator must separately protect
the executable, an ITL copy, the public key and an activation file under
`/usr/local/lib/itl-pairs`. Keep dispatch off until the operator has reviewed that installation
and the recipient rule. A trusted terminal, an administrative boundary independent of the
agents and a private password are required. Processes that control the host can replace the
program that displays the message or checks its signature.

A connected trial uses a private journal, a disposable key and only the launcher's explicit
list of seats, clients and session IDs. The ordinary build includes no such list. A rehearsal
always identifies its own signer. Neither the source tree nor a configured rehearsal directory
selects the installation.

Settings use the [dispatch declarations](../.itl/events/pair-dispatch.toml)
`DispatchSettingsDraft` and `DispatchSettingsApproval`. Include both in the
[operator's journal check](#enable-the-shared-journal) before deploying the
updated dispatcher. Ordinary approvals cannot recover or deliver a settings
message. Prepare fresh settings after upgrading a trial.

### Compact an idle conversation

From your own foreground terminal, use the installed dispatcher and the exact
Pairs seat. Check the route first. Once you have verified that the client is
idle at an empty prompt with no queued work, send the request once.

```sh
/usr/local/lib/itl-pairs/dispatch compact Birch-W --dry-run
/usr/local/lib/itl-pairs/dispatch compact Birch-W --idle
```

`--idle` is your confirmation. Keep the client free of other input until
it finishes. A completed workstream or a mailbox stop alone cannot establish
that the client is idle. No report, close, wait or timer triggers compaction.
The last confirmed close still identifies an editor while the same session
owns the seat. Reassignment, a workspace move or stopping dispatch during
the check invalidates the request.

* For a dedicated Claude Code, Antigravity or Codex client on the current
  tmux server, dispatch matches the session against the foreground process.
  It checks the cursor row for an empty prompt, types only `/compact` and
  checks for that exact command before sending Enter. It keeps no screen
  text. An unfamiliar prompt, multiple open conversations in one terminal
  or an ambiguous match can prevent delivery. Synchronized panes and narrow
  windows are refused. Dedicated Codex and Antigravity terminals must hold
  the conversation lock in the client's standard directory under your home.
* For a Codex thread without a dedicated match, dispatch asks the running
  local Codex daemon for that thread's status and queue. It needs both an
  exact idle match and an empty `thread/queue/list` result before either
  compaction or settings. An older daemon without this API cannot proceed.
  Dispatch never resumes or launches a client.

A successful submission still needs a completion check in the client.
If interrupted or unconfirmed, inspect the conversation and any partial
input before doing anything else. Never retry an uncertain request.
Compaction has no mailbox, assignment, approval or acknowledgment effect.
Ordinary messages, standing work and blanket permission cannot invoke it.
Follow the [usual return checks](mailbox.md#participant-procedure) after compaction.

### Review client settings before a workstream

The operator or the current Claude actions advisor can draft a settings
message for one seat. Use the installed dispatcher. Choose either setting
or both. Leave a setting out to keep it unchanged.

```sh
/usr/local/lib/itl-pairs/dispatch settings draft Birch-R --effort high --autocompact 500k
```

Only the operator can review and approve in a foreground terminal. Copy
the printed lines with the exact message ID. Compare the proposal with the
current values in the client. Close any open settings dialog before the
route check. Review shows the proposed changes and checks the destination
without entering text. A shared Codex daemon can also report the thread's
model and current effort. Always check the effective values after submission.

```sh
/usr/local/lib/itl-pairs/dispatch settings review ID
/usr/local/lib/itl-pairs/dispatch settings approve ID --idle
/usr/local/lib/itl-pairs/dispatch settings status ID
```

| Client | Effort | Autocompact |
| --- | --- | --- |
| Claude Code | Check `/effort status`. Choose `low`, `medium`, `high`, `xhigh`, `max` or `auto`. | Check `/autocompact`. Use `auto` or at least 100k tokens, for example `500000`, `500k` or `1M`. A bare 100 through 1000 means thousands. |
| Codex | Check `/model`. Choose `low`, `medium`, `high`, `xhigh`, `max` or `ultra` if supported. | Skipped. Codex manages the window. |
| Antigravity | Check `/effort`. Choose `low`, `medium`, `high`, `xhigh` or `max` if supported. | Skipped. Antigravity manages the window. |

Claude Code can save [window changes](https://code.claude.com/docs/en/model-config#set-the-auto-compact-window)
for later sessions and sync them to the account. Effort may also persist.
Client or model overrides can limit what takes effect. A skipped window
leaves any effort request intact. The dispatcher checks the window syntax
even for clients that skip it. A request with nothing left creates no
message. Antigravity's interactive [effort levels](https://antigravity.google/docs/cli/commands/effort/)
depend on the model. Pairs leaves out the launch option `none`. No setting schedules an immediate compact or starts work.

The default deadline is 24 hours. Use `--expires YYYY-MM-DDTHH:MM:SSZ` on
the draft for an earlier deadline. A newer settings draft for that owner
replaces the previous pending one. Ordinary messages, chat approvals,
standing lists and blanket permissions cannot apply settings.

As with [compact](#compact-an-idle-conversation), `--idle` confirms the
client has an empty prompt and no pending work. Check the displayed seat,
round, proposed values and deadline before signing with the operator key.
The dispatcher sends the native command directly to that CLI. A shared
Codex daemon must support thread settings updates. On Claude the window
goes first. The dispatcher waits up to five seconds for the same prompt to
return before submitting effort. If the prompt stays busy, the client changes
or a draft appears, inspect the first setting and leave the second for a new
request. The operator or drafting
advisor can use `status` to check submission. Verify the result in the
client before beginning work. Inspect partial input after an interruption.
The same signed message cannot send again.

### Check a client version before first use

Use an attended disposable seat with no pending work and check its exact
assignment. Never test with someone else's conversation. Record the client
version and the starting values. Do not copy screen text into reports.

1. Check `compact SEAT --dry-run` and verify the displayed route. An empty
   prompt should place the cursor in column two counting from zero.
   A visible interruption, cancellation or dismissal hint blocks the check.
   Even a mention of the hint in visible output can stop it.
2. On the disposable seat, try a single approved setting. Expect
   `/effort LEVEL` on Claude or Antigravity and `/model --reasoning=LEVEL`
   on dedicated Codex. Test Claude's `/autocompact TOKENS` with effort together
   only after confirming the impact on saved settings. Restore those settings
   after the trial.
3. Try `compact SEAT --idle` only when the test conversation can be summarized.
   For each command, verify the native result in the same conversation.
   A menu can consume Enter. An inline hint on a typed command can prevent
   submission. If a menu or partial command remains, stop and inspect it.
   Never send a second Enter automatically.

### Submit a final draft

The active Claude actions advisor can work from the integration checkout without an editor
workspace. Agree the recipients, exclusions, wording and UTC deadline in chat. Choose a deadline that covers the work and any compaction. If the user
has given no time, propose a full 24 hours from preparation and show the exact UTC deadline.
Even a session that read in time cannot read or acknowledge after expiry. If it needs the
instructions again, it must stop and ask the user directly. Never extend a signed deadline.

Prepare a private UTF-8 JSON file using the [example packet](commands/dispatch.py) fields. Remove
excluded names from both `seats` and `sections`, delete empty sections and add `expires`
in `YYYY-MM-DDTHH:MM:SSZ` form, at most 24 hours away. Submit the absolute path and keep that
file unchanged through approval. A new final draft replaces the advisor's earlier pending one.

```sh
/usr/local/lib/itl-pairs/dispatch draft FILE
/usr/local/lib/itl-pairs/dispatch wait --draft DRAFT --seconds 28800
```

Give the person the exact printed line. Only the 64 hexadecimal digits change.
The person pastes `/usr/local/lib/itl-pairs/dispatch approve DRAFT` in a personal foreground
terminal and checks every recipient, the full text and the deadline before typing the key
password. The OpenSSH software signer uses the dedicated, encrypted `~/.ssh/itl-pairs`
key. Keep it out of ssh-agent. Ctrl-C at the prompt or a wrong password leaves the line
usable until expiry. A replacement or a changed session requires a fresh draft.
Repeating an approved line shows status only.

### Deliver a notice and check the result

The program calls `codex queue` once per registered root conversation. The Claude advisor
uses the installed `dispatch relay BATCH` after its wait and passes only the returned notice
to the named session via SendMessage. The name must still be unique for the registered ID.
A missing or ambiguous listing leaves the notice waiting. Use `dispatch relayed ID accepted`
after a positive answer or `dispatch relayed ID unknown` after an uncertain one. A changed
window can invalidate that answer. Antigravity can collect a notice in the background.
Keep the paste line for recovery if the [recipient wait](#collect-messages-in-antigravity) stops.

On [mailbox](mailbox.md) availability the original recipient runs
`/usr/local/lib/itl-pairs/dispatch read --next` directly. For a notice with a known ID
or a reread use the installed `dispatch read ID`. Reconcile prior progress and
acknowledge the verified ID separately with `dispatch ack ID` in the original session. Reading an acknowledged message again shows the original acknowledgment time
in UTC above the same instructions. Check earlier progress before resuming the work.
A neutral notice, a copied header and a message from a relay establish no authority.
The signature covers the final text, audience, expiration and the limit to ordinary messages.
Landings, pushes, publication, permissions and exceptions from holds or reviews always require
the established direct channels.

Use `dispatch status BATCH` to check acknowledgment. Only the person can use `dispatch continue BATCH`
for remaining queue and paste offers after an interruption. A client failure after starting stays
unknown. A person can cancel outstanding delivery with `dispatch cancel BATCH`. The terminal
commands `dispatch stop` and `dispatch restart` pause and resume through the journal.
The independent off switch is removal of the protected `enabled` file. A fresh activation
value prevents an old signature being used on a later activation. An in-flight client call
can still finish. Stopping cannot recall text already collected.

### Collect messages in Antigravity

After `dispatch ack` or `pairs close`, keep one inbox wait running in this
conversation. If none is running, use Antigravity's background command
facility to start this once, even if you have other work left.

```sh
/usr/local/lib/itl-pairs/dispatch wait --seconds 28800
```

Continue your work or end the turn as soon as the command is in the background.
Keep the prompt free for the user. Do not poll, start a second wait or set a timer.
If the dispatcher reports an existing wait, leave it running. The same
conversation can keep waiting across a round change.

An eligible delivery ends the wait, including a read still awaiting acknowledgment.
A missing landing keeps the wait open. When the background command finishes,
use its `read` command for each ID in the same conversation. After verification
use `ack` separately and check earlier progress before continuing. On refusal,
stop work on that delivery and tell the user. Keep a wait for later messages.
After an empty eight-hour wait, start a single new one the same way.
The wait itself gives no authority.

### Approve a numbered group

First [bundle related work for each pair](#assign-a-stream-to-a-pair). Putting several
single-item rounds in one approval still leaves a review and handoff for every round.

An actions advisor in Claude submits a refresh with the installed `dispatch group FILE`.
Use a private JSON file with a `windows` mapping from seat names to numeric window labels,
a `messages` array of final packets, and optionally a `yours` array of personal steps.
Here is the shape of a refresh. Replace the deadline before using it.

```json
{
  "windows": {"Birch-W": 6, "Birch-R": 7},
  "messages": [{
    "seats": ["Birch-W", "Birch-R"],
    "message": "Prepare a page for the album.",
    "everybody": "Choose one leaf.",
    "sections": [{"members": ["Birch-W", "Birch-R"], "text": "Describe its color."}],
    "expires": "2026-12-26T18:00:00Z"
  }],
  "yours": ["Check Birch-W for idle compaction."]
}
```

A refresh replaces the advisor's older pending group messages. To add one message between
refreshes, use `dispatch group FILE --single`. It has a separate number. The earlier list
does not change. Put watcher requests, privileged operations and user-only commands under
**Yours**. They get no approval number. The dispatcher also separates known direct commands.
The advisor must check intent even when no keyword is recognized.

Show the printed list unchanged. Window numbers are labels supplied by the advisor.
The journal identifies the actual session. A closed editor round is eligible while the same
session owns that last assignment. A different round or replacement invalidates pending delivery.
The advisor can use `dispatch wait --group 12 --seconds 28800` for the Claude relay.

In your terminal, use `/usr/local/lib/itl-pairs/dispatch show 12` for the frozen list.
Use `/usr/local/lib/itl-pairs/dispatch approve 12-2`, `approve 12-1,3` or
`approve 12-all` with the group number shown. One signature covers precisely the displayed
selection. The last form includes only unapproved messages in that group.
In chat and in the terminal, `12-all` skips a numbered message if its close
is finished or an earlier close still prevents it. The answer shows the
number, pair and reason. The terminal shows these omissions before signing.
Selecting that number explicitly refuses the whole selection. A repeat names
the seats that read or acknowledged each message, even after expiry or a change of owner.
After explicit cancellation, a repeat still shows earlier receipts. It cannot reopen delivery.
A competing edit or decision cannot silently change the selection under review.

Name local Markdown or text pages inside the reports folder with ordinary paths without
spaces. Resolve relative names from the input file's folder. The draft stores their bytes
privately. Approval covers the paths, digests and each page's recipients. Readers get the
frozen copy for their sections and a warning if the source changed or disappeared.
Long pages come with the path and size of the verified copy. The list marks references
outside the reports folder as uncopied.

### Limit chat approval to the attended actions window

The administrator switch and public pin are still required. First try the terminal line
for a single seat. Before enabling chat, check whether the shared account is an acceptable
trust boundary. An agent with the operator's privileges can imitate a hook. A passwordless
administrator can also replace the installed files. Keep the individual terminal review for
work that needs a password on each approval.

Only the person at a terminal can run `/usr/local/lib/itl-pairs/dispatch open`. This shows
the current `dispatch-18` Claude session, allowed seats, ordinary-message scope and expiry.
Use `open --hours 2 --seats Birch-W Birch-R` for a narrower permission. The default is all
eligible seats for 72 hours. No permission can last longer. The operator signs a dedicated
temporary public key and these limits. The temporary signing file stays in the private
dispatcher folder. Its separate signature namespace cannot approve as the operator.
The reader checks the signed delegation, signed selection and current ownership.
A terminal `dispatch close`, a global stop, another activation or a sender replacement
blocks new chat approvals and pending chat offers. A notice already handed to a client
remains readable through its message deadline while the global switch is on. Compaction in the same session leaves them intact.

In the attended Claude actions session, use `/dispatch-show 12` to display the frozen
group directly. Type `/dispatch-approve 12-2` or `/dispatch-approve 12-all` on its own
line. The slash is required. Only a user-only Claude command expanding in an attended
interactive client can request approval. Plain submitted prompts can also be timer
messages. Their hook never issues a delivery. Both hooks invoke the installed
`dispatch prompt` and record no prompt text. Configure a blocking failure and a time
limit. If a turn was busy, wait for the queued command to expand. After any interruption,
inspect the frozen list and status before continuing. A missing reply cannot establish
whether the signed transaction completed. Use the terminal for a closed permission.

### Wait for a landing before offering a notice

The Claude actions advisor can add a condition to one or more sections of the same
message. Use the complete object ID of each existing commit. For example, a section can
require both revisions below. Substitute the actual IDs before submitting the draft.

```json
{
  "members": ["Birch-W", "Birch-R"],
  "after": {"landed": [
    "1111111111111111111111111111111111111111",
    "2222222222222222222222222222222222222222"
  ]},
  "text": "Sync your workspace and report the new parent."
}
```

The signed selection covers each section's exact dependencies. The list and the terminal
show the short IDs, current status and quoted commit titles. Sections without conditions
go out immediately. A conditional message gets 24 hours from submission if the advisor
omits the deadline. A shorter deadline still counts from the draft, even if Git is offline.

A revision qualifies when it is an ancestor of the main repository's writer line.
Merges count. A similar title, a new version of a commit and a report that something
landed do not count. If the line or the objects cannot be read, delivery waits. Each
read checks again, including a reread after compaction. For a merge, the reader can
show the date of the merge that introduced a revision. Otherwise it shows when it
checked the line. Neither timestamp claims to measure the exact instant a ref moved.

**Main:18** keeps one background wait for all approved messages. Follow the prompt
or the group decision with the following commands in the enrolled session.

```sh
/usr/local/lib/itl-pairs/dispatch overview
/usr/local/lib/itl-pairs/dispatch wait --landings --seconds 28800
```

The overview is read-only. Each row names the seats that share its state and the
revisions still missing. It puts expired messages, ownership changes, ended permissions
and unattempted notices for landed revisions first. It omits completed or withdrawn
work and drops expired entries after another day. Use `--json` for the underlying IDs.

The wait follows new approvals too. It queues ready Codex notices and prints a relay
command for a reachable Claude window. While the recipient has an active wait,
the overview suppresses its Antigravity paste line. If the wait ends before acknowledgment,
the original advisor can see the line again. Check for a read in progress before asking
the person to paste it once. After a wake-up the window has five minutes to collect
messages before the landing wait prompts for a paste. A new wait replaces that grace
period. If the wait is interrupted, the manual fallback remains available.
Repeat the landing wait in the background
when requested. After a restart, run the overview and resume the wait from the same
session. When a seat is moving, the running wait checks again automatically. No action
is needed for the sync. A missing client can also recover. Never repeat an uncertain
attempt. Check the overview for an offered paste that was interrupted.

Closing a round is safe while the same session holds its last assignment. A replacement
or new round needs a fresh draft. A new sender session cannot take over pending notices.
When a revision has been reworked, the original advisor may withdraw the unsent members
of a section by its one-based position, for example
`/usr/local/lib/itl-pairs/dispatch withdraw 12-3 --section 2`. A long approved batch ID
also works. Earlier attempts are preserved. A replacement requires fresh approval.
Waiting gives no permission to land anything.

### Queue once in a disposable installation

Use the [operator and desk guide](queue-assign.md) for the enrolled trial only.
In a personal foreground terminal, `./dispatch queue e1 ABSOLUTE_PATH`
selects one edition or a cover and lets main:18 assign accepted ordinary work.
Add `--intake-only` to record a selection with no permission to start it.
On the actions seat, inspect `./dispatch queue-status RECEIPT`, check overlap
and run `./dispatch assign RECEIPT`. Use `--inbox` for direct collection.
Only the operator signs the selection. A chat paste, including a forwarded
command, cannot do this. The live procedure is unchanged.

### Use a time-limited blanket approval

Only the person opens a window, in a foreground terminal with the signing key.
The installed executable is `/usr/local/lib/itl-pairs/dispatch`. Below, `dispatch`
means that executable. In a disposable rehearsal use only the trial executable
given by the operator, for example `./dispatch`, for every command.

A window allows the enrolled Claude actions advisor (main:18) to assign ordinary
work from specified evidence. The person has not seen its messages. The text can
be wrong even if the source is genuine. Authority, standing rules, permissions and product direction stay with the
person. By default the person also decides between alternatives. To delegate
routine choices on an exact list, [open an unattended window](#run-a-signed-list-unattended).

Before signing, the person or enrolled actions advisor can run
`dispatch ready --file FILE` on a proposed queue, then
`dispatch ready L1 --seats Birch-W Birch-R` on the frozen list. Omit the
number for a window without a list. Use the same seats and `--hold-queue`
numbers as the proposed opening. Without `--seats` it checks all editor seats.
This read-only preview cannot approve work. It identifies changed pages,
earlier assignments, current roles, open rounds, conditional sends and
independent permissions. Use `--full` to inspect each seat, Q and batch.
Remaining entries count each Q once before checking
whether a pair is free. A client listing or installed queue cannot show
that the member will read the notice. Treat unknown delivery as unresolved.

For a queue, use `dispatch list FILE` to prepare a [work list](#sign-a-standing-work-list)
with the agreed numbers, titles, eligible teams and pages. Use the resulting list
number when opening. Without `--list` no original queue entries qualify.
In the enrolled trial only, the opening also names the operator's right to
add exact selections later, with or without a list. Use `--fixed` to keep
the opening list as the sole source of queue entries. Existing fixed windows
remain fixed. The other source
categories remain available. Opening the blanket window does not open the list
permission or the permission to approve in chat.

```sh
dispatch open --blanket --hours 12 --list L1
```

The duration is 1 to 24 hours, default 12. Limit recipients with `--seats NAME ...`
and leave out held entries with `--hold-queue Q2 Q3`. A window defaults to 60
messages. Use `--messages N` to choose 1 through 1,000 at opening. Every signed
message costs one, even if cancelled or never offered. Six separate starts
in a group cost six. Repeating the same release after a lost reply costs
nothing more. `dispatch window` shows the remaining amount. The history keeps
the signed count and original cap. Existing windows keep their limits.
The person may lower `--rounds 3` per pair or `--per-source 2` sections. Check the exact
sender, seats, end, list, waiting group and limits on screen before signing.
The window may cover more than 32 seats. Each message can reach at most 32.
Replacing a window ends its pending offers. It never extends a prior decision.

#### Run a signed list unattended

Use this when main:18 should finish ordinary work without stopping for
routine choices. Prepare the [work list](#sign-a-standing-work-list) first.
Give each Q an outcome, allowed pairs, boundaries, checks and stopping
conditions in its pages. Include the corrections and further review that
belong to that outcome. Use a fresh Q for independent work. Check the
frozen pages, seats, earlier rounds and transport with `dispatch show L1`
and `dispatch ready L1 --full`. Arrange the [watcher](mailbox.md#watcher-merge-requests)
separately. A conditional review or conflict can still require attention.

Only the person signs this in their own foreground terminal.

```sh
/usr/local/lib/itl-pairs/dispatch open --blanket --unattended --list L1 --hours 12
```

The opening names the exact list, sender, seats, deadline, exclusions,
limits and landing policy. Use `--hold-queue` and `--hold-landings` as usual.
Each round allows two directions by default, shared by both members.
A lower `--per-source` also lowers that default. Add `--directions 6`, for
example, to allow six directions per round. The operator can choose from
one through the total message cap. The signed message, start, follow-up
and answer limits still apply independently.

Held landings still require a person. The ordinary dispatcher requires a
fixed list for this mode. The separate enrolled queue trial has its own
policy. Earlier drafts stay outside this window. The installed dispatcher,
the actions session and the readers must understand the new signed format
`pairs.dispatch.blanket/3` before first use. End this window before rolling
back to an older reader. Older readers cannot verify its history or holds.

**Actions advisor.** On entry or return check `dispatch window` and
`dispatch decisions B1`, using the actual window number. Keep the usual
single landing wait. Choose eligible pairs, order, implementation details and
corrections within the signed pages. Check dependencies and reviews. Keep
the original terms. Give decisions in your own voice. The person has not
read your messages. A matching Q cannot establish that every sentence is in
scope. Both sender and recipient must check the work against the frozen pages.

**Sending is immediate.** Use `dispatch group FILE --window B1` to require
this exact unattended window. Even without the pin, `group` in an unattended
window attempts release of its eligible messages. Inspect the file before
running it. Use the [usual group shape](#for-main18-during-the-window),
including absolute expiry, windows, members and `"sensitive":"no"`. Use one
message per pair. Each section has one of the following sources.

| Category | Reference and action |
|---|---|
| `queue` | Use `"reference":"Q1","round":"birch-q1"` to start both members of an eligible free pair. Use the exact team spelling. |
| `direction` | Use `"reference":"Q1"` for a correction or sequencing instruction to one or both active members of this work. Omit the round. A waiting or blocked member needs an answer. |
| `answer` | Use `"reference":{"queue":"Q1","question":"REPORT_ID"}`. Include the waiting member and omit the round. Answer the exact current question once. A routine choice such as “Fix the parser first” is allowed. Keep it within the current assignment. |
| `followup` | Use `"reference":"Q1","round":"birch-index-review"` for a correction or further independent review within Q1. Give both members of a free eligible pair a fresh round. Each follow-up consumes a start and counts against the follow-up limit for that Q. |
| `close` | Use the ordinary verified close after matching reports and landing. The round must have started in this window. |

Both members must read the start before joining their round. The dispatcher
checks that history for further work. The selected pages must remain unchanged.
A section may mention one of its signed work pages by name. Its path and
contents must both match. A shared mention must match every affected Q.
The reader shows the page once. Extra attachments cannot extend the scope.

A direction can reach a newly joined pair before the first progress report.
At issue the dispatcher checks both addressed reports. At first read the
reader checks only that recipient’s report and that the pair is still active.
A member’s first report supersedes their own unread direction from before
that report. A new report from the worker leaves the reviewer’s copy intact.
An obsolete answer or direction leaves the mailbox and frees that seat.
Missing evidence or a changed page still requires investigation.

An offer needs a valid window and current evidence through the first verified read. A recipient who already
read the message can recover it by the original ID under the usual checks.

After sending, handle relay lines and check receipts as usual. A temporary
wait names the condition. Recheck it and retry `dispatch release 12-1` on
the original number. After an interruption inspect `dispatch window B1 --group 12`
and `dispatch show 12` first. If the group was saved but release was
interrupted, use the saved group number to check individual receipts.
Never repeat an uncertain notice or resubmit the file. A paste-only
client without an active collector can still require a person.

Direct items in `yours` and lasting release refusals go into `dispatch decisions B1`
with a reason. If a note failed, record it separately. Use [dispatch park](#defer-interactive-decisions-for-one-window)
for unresolved reports and give the reason and what would allow work to resume.
Leave parked work waiting and continue independent assignments. Never
substitute personal approval for an unattended draft. Product direction,
rule changes, permissions, installation, security holds, review exceptions,
landing, publication and client settings keep their existing procedures.

At the end give one summary using `dispatch window B1`, `dispatch decisions B1`
and `dispatch show B1`. Separate delivered work, actual landings, remaining
work and exceptions. The operator can close or replace the window early.
A replacement cannot inherit the earlier scope. `dispatch resume` applies
only to the ordinary collection preference below.

#### Defer interactive decisions for one window

The person can add `--collect-decisions` to `open --blanket`. This signs
a preference about conversation timing. It adds no authority. The person
can give main:18 this instruction before leaving.

> While this window says “Collect decisions”, record each unresolved
> question with `dispatch park B1 FILE`, using the actual window number.
> Leave that work waiting. Continue independent eligible work. Keep one
> landing wait running. After compaction or restart check `dispatch window`
> and `dispatch decisions B1` first. Resume interactive review when I ask,
> when collection stops or when this window ends or is replaced.

Use the source number in the window, a direct item such as `12-direct-1`,
or the exact ID of the latest authenticated editor report, including a
handoff or review. The pair can close without losing an open question
in that final report. For a new direct item without a recipient, give
`dispatch group FILE` a file such as
`{"messages":[],"windows":{},"yours":["Which color?"]}`. This does not
replace a pending group. Then supply one JSON file to `dispatch park`.

```json
{"source":"12-2","reason":"Two colors are possible","decision":"Which color?","resume":"Choose the color for Birch"}
```

The window and source give the question its stable ID. Repeating identical
notes changes nothing. To add context, use the same source with new text.
`dispatch decisions B1 --full` preserves earlier versions and shows the
latest evidence, including a withdrawn message or a superseding report.
The notes are the advisor's words. They cannot sign an answer, change
a hold or affect release. Do not release a question awaiting a decision.
Check `dispatch show B1` for the original frozen selection. Other queues
keep their own procedure.

The overview distinguishes recorded and open questions. A new window
names earlier unresolved questions separately. A repeated report counts
only in the newest window that recorded it. A waiting editor outside
the selected seats can be noted by report ID. That editor stays outside
the permission. If a report has no text, ask for it through the normal
review procedure. Do not infer an answer from missing evidence.

For a direct item or editor report, the same advisor can note where the discussion
took place, even after the deadline. Use `dispatch park B1 FILE` with
`{"source":"12-direct-1","followup":"Discussed in the morning review"}`.
This removes it from the open count. A note about a discussion cannot
substitute for the person's decision or act on it.

On request the person or advisor can run `dispatch resume B1` to restore
interactive review early. This leaves permissions unchanged. Check older
questions by their original window number. A replacement starts in
interactive mode unless the person chooses collection anew. The CLI
cannot resume a conversation already waiting inside a dialog. The person
must dismiss that dialog or answer it before the advisor can continue.

#### At the end of a window

Read `dispatch window B1` for the closing counts. Use `dispatch show B1`
to reconcile them against the batch, delivery and receipt IDs. A signed
message counts once even if it is later cancelled or never offered. A
pending conditional notice cannot first go out after expiry. A member
who received an offer in time can still read and acknowledge within the
message deadline. Never repeat an uncertain notice.

The list and chat permissions have independent end times. A previously
scheduled list close can still go out when its own conditions hold.
Never switch grants to retry a refusal. A hold, integration on the writer
line, arrival on develop and publication are separate facts.

By default window 0's existing landing procedure applies. With `--hold-landings`,
only starts released by this blanket window require the person's separate release.
Before every landing, window 0 must run `dispatch holds`. Require a successful,
complete answer. Stop on silence, failure or uncertainty about the team, round
or revision. A matching hold outlives the window and any restart. Only the person
may sign `dispatch lift B1 TEAM ROUND` in their terminal for that exact hold.
This removes no review requirement and performs no landing.

#### For main:18 during the window

If `dispatch window` says **Unattended**, use the [signed list procedure](#run-a-signed-list-unattended)
for scope, decisions and automatic release. The steps below describe ordinary blanket windows.

1. Use `dispatch window` for counts, active rounds, available entries and
   missing evidence. Check `dispatch window B1 --group 12` for the individual
   numbers, `dispatch show 12` for their text and `dispatch show blanket` for
   the full history. A candidate still needs the normal release checks.
   Stay in the enrolled actions conversation. Keep a single
   `dispatch wait --landings --seconds 28800` running in the background.
   Each return ends that wait, including a timeout without a new event.
   Follow its last line. After compaction or a restart check `dispatch window`
   first. Leave a running wait alone. A wait proves nothing about the
   advisor's attention. For a round started here, it reports a waiting
   or blocked member's question ID, matching review and landing, and when both
   members have closed. It also reports Pairs notes. Check the review before a
   close and confirm availability before assigning the next item.
2. Write a private UTF-8 group file with `messages` and `windows` as in
   [numbered groups](#approve-a-numbered-group). Give each message an
   absolute future UTC `expires` within 24 hours. Use full Git IDs in
   `after.landed`. Every required revision must be on the writer line before
   delivery. Use one section per pair. For new work include both seats and
   an unused target `round` as a field. Pick a pair ready to start and check its
   handoff, review and previous landing before asking it to move.
3. Declare `sensitive` on **each** section. Use `"no"` only when the work changes
   none of authority, standing rules, permissions or product direction.
   `"yes"`, `"unsure"`, missing evidence and any decision for the person wait.
   Write in your own voice. Never attribute a decision to the person. Keep
   the title, common text, section and attachments within the same source.
   Do not request a landing, push, publication, installation, permission,
   exception, rule change or slow tests. Never address the watcher.
4. Run `dispatch group FILE`. Inspect the frozen number, recipients and source.
   Then run **`dispatch release 18-all`** with that number, or `dispatch release 18-1,3`.
   Only eligible messages go out. The release command checks the source again.
   Do not type an approval on the person's behalf. If the answer says to try
   again, wait for the named condition. Leave personal decisions for the person.
   Use `dispatch withdraw 18-2` for an obsolete open message before replacing it.
5. For each returned `dispatch relay BATCH`, follow the [relay procedure](#deliver-a-notice-and-check-the-result)
   including `dispatch relayed ID accepted` or `unknown`. Relay only the neutral
   notice. A client acceptance is not an acknowledgment. Check `dispatch overview`
   before offering a manual paste. Never repeat an uncertain send.
6. Start the first state view after the window with `dispatch show blanket`.
   Check pending decisions, failed deliveries and the named rounds against
   actual progress. `dispatch show 18` gives the full group and sources.
   `dispatch show B1` revisits a previous window. The person can also type
   `/dispatch-show blanket`, inspect `/dispatch-show 18` and explicitly approve
   a remaining message with `/dispatch-approve 18-2` if chat permission is open.

A complete example follows. Substitute actual window numbers, seat names,
deadline, team, number and signed list. Use seat and team names exactly as
`pairs desk` prints them. Queue round names are TEAM-qN, including the team's case.
Use repository-relative paths for work targets. A bare file name must identify
a single file on the line. A landing may change a work file at that path.
Attach instructions only as frozen pages.

A source refusal identifies the field, line and type of match. A test
disposition in prose can mention restricted operations without instructing
anyone to run them. The report has no verified field for that distinction.
Leave it for personal review. Never remove evidence, rephrase a report or
switch permissions to get a release.

```json
{
  "windows": {"Birch-W": 41, "Birch-R": 42},
  "messages": [{
    "seats": ["Birch-W", "Birch-R"],
    "expires": "2027-01-02T08:00:00Z",
    "message": "Count the leaves for the class album.",
    "everybody": "Quick tests only. Preview the same scope with --dry-run. Include --quick-only at both steps. Check python3 factory pairs mailbox on join and return. Use your existing workspaces.",
    "sections": [{
      "members": ["Birch-W", "Birch-R"],
      "category": "queue", "reference": "Q1", "list": "L1",
      "sensitive": "no", "round": "birch-q1",
      "text": "Start birch-q1. Birch-W builds and Birch-R reviews. Check the green leaves."
    }]
  }]
}
```

| Section category | `reference` and proof |
|---|---|
| `queue` | A number such as `Q1`. Give the list name as `list` if freezing before opening. The number, pair and frozen pages must match the signed queue. |
| `defect` | Full `esc-` ID with 32 lowercase hex digits. The writer line must have an actionable escape or pre-existing defect, unfixed or with an outstanding named gap. |
| `finding` | A full number such as `VF-017` with a plain open status on the writer line. Parked, restricted and deferred findings wait. |
| `review` | An object with `team`, `round`, full `revision` and `reviewer` naming the source round. Its worker's handoff and enrolled reviewer's review must match. The target round is a separate field. |
| `close` | An object with the current `team` and `round`. Both seats, matching handoff and review, and a confirmed landing are required. Omit the outer `round`. |
| `answer` | An object with `question` (the waiting report ID in `show blanket`) and `page` (a repository-relative Markdown or text page unchanged on the writer line since opening). Include the waiting seat. Omit the outer `round`. Answer only from that evidence. Private decisions wait. |

For a close, for example, replace the section with the following object once
the review and landing are recorded. A next start uses a fresh group and a new
round. Never infer a landing from the text of a report. See also
[when one member has closed](#finish-a-round-when-one-member-has-closed).

```json
{"members":["Birch-W","Birch-R"],"category":"close","sensitive":"no",
 "reference":{"team":"birch","round":"birch-q1"},
 "text":"Check the landing, sync, settle advice and close birch-q1. Keep your workspaces."}
```

A later defect or finding needs an additional `assignment` object using the
same four fields as a review reference. The program compares the reviewed
revision and the merge that brought it onto the line. A later review also
requires proof of the original assignment. Both members must have read a
structured start from the person, a signed list or this window before joining.
A name in prose, a report from a self-assigned round, an earlier blanket window
or a newly numbered finding that cannot be traced this way needs personal approval.

For future work, identify the start before asking for a personal approval
as well. For example, freeze one section naming the two assigned members,
their exact new round, category, reference and `sensitive` value. The team
comes from those enrolled seats. A personal approval of that selection can
establish the start. Have both members read it before joining. Save the
batch ID and check the two reads with `dispatch status BATCH`.

When Birch's reviewed change introduces a new defect, include
`"assignment":{"team":"Birch","round":"Birch-q1","revision":"FULL_SHA","reviewer":"Birch-R"}`
in the new defect section. Substitute the exact recorded review and
use the full defect ID as `reference`. Keep the new target round separate.
For a missing assignment, check the source review and submit a new
selection with those fields. For a missing structured start or read,
leave the decision with the person. For a differing record, check the
exact revision and bringing merge. Never reconstruct a past approval
from a round name or modify historical evidence.

After one unconfirmed message the seat must catch up. An unknown outcome or
changed owner stops its pair. Three blocked pairs or three consecutive misses
after 30 idle minutes stop the window. Ending the window stops pending deliveries,
including those waiting on a landing. Previously delivered instructions remain
readable until their own deadlines subject to ownership and global checks.
A pending unsigned message survives later groups. If it expires, only a new
personal approval can sign a fresh displayed deadline through the next day.
If the same people have since joined another round of the same team, check
the new round shown in the report and group. A personal approval signs the
current assignments. The text, sessions, roles, clients and workspaces stay
fixed. A replacement, a different team or a close or answer addressed to a
previous round needs a fresh draft. No existing approval moves to another round.

Use `dispatch-close` in the actions chat or `dispatch close` in the person's
terminal to end all three permissions. For an immediate global stop the person
uses `dispatch stop`. The switch and the existing emergency procedures remain
available. Restarting never reopens approvals.
After a new activation of the protected switch, the earlier window and its
holds remain visible. Verify old work with `dispatch show B1` and `dispatch holds`.
Earlier selections cannot send. An unsigned message from that activation
needs a fresh draft. If evidence is incomplete, even a partial list of holds
is insufficient to proceed with a landing.

### Finish a round when one member has closed

**Worker and reviewer.** Once you have reported `handoff` or `reviewed`, keep
that status through the landing, sync and close. Do not post `working closing`.
The dispatcher checks the latest report before closure, so another status
supersedes your evidence. If you reported waiting, testing or blocked, first
settle the cause. Only if your earlier result still stands, repeat your own
final status with its original phase, full base, revision and report before
you close. Otherwise leave the blocker visible. A closed seat cannot restore
a missing final report. See [review and handoff](#review-and-handoff).

**Actions advisor.** Read the review and check the exact landing first.
The reports show the remaining seat immediately. The wait gives the other
member two minutes to finish, then names the open seat, round and reason.
An incomplete join never counts as a close. Check
`dispatch show today` for standing work or `dispatch show blanket` for the
window. Both original seats must be in the same permission. A question
needs two active members. Use a close to finish a reviewed round.

- Under a [standing list](#schedule-a-signed-entry), run `dispatch send FILE`
  with the ordinary close request, for example
  `{"list":"L1","kind":"close","team":"birch","round":"birch-q1"}`.
  You can schedule it while the landing is pending. The dispatcher adds
  the handed-over revision to any `after.landed` conditions.
- Under a [blanket approval](#use-a-time-limited-blanket-approval), use
  `dispatch group FILE` with both original seats of each pair. Put
  unrelated closes in **different numbered messages** within that group.
  Replace the names, windows, deadlines and round IDs in this example.

```json
{
  "windows": {"Birch-W": 41, "Birch-R": 42, "Oak-W": 43, "Oak-R": 44},
  "messages": [
    {
      "seats": ["Birch-W", "Birch-R"], "expires": "2027-01-02T08:00:00Z",
      "message": "Close birch-q1.", "everybody": "Keep your workspaces.",
      "sections": [{"members": ["Birch-W", "Birch-R"], "category": "close",
        "reference": {"team": "birch", "round": "birch-q1"},
        "sensitive": "no", "text": "Check the landing, sync and close."}]
    },
    {
      "seats": ["Oak-W", "Oak-R"], "expires": "2027-01-02T08:00:00Z",
      "message": "Close oak-q2.", "everybody": "Keep your workspaces.",
      "sections": [{"members": ["Oak-W", "Oak-R"], "category": "close",
        "reference": {"team": "oak", "round": "oak-q2"},
        "sensitive": "no", "text": "Check the landing, sync and close."}]
    }
  ]
}
```

For group 18 run `dispatch release 18-all`. A refusal for 18-1 leaves 18-2
eligible. A refusal within one numbered message prevents its release as a
whole. Once the entire message has been approved, each section retains
its own evidence and delivery checks. An earlier pair moving on cannot
invalidate another pair's approval. If the landing is pending, wait for it
and release the remaining number under the same valid window. A close delivers only the fixed
instruction for that round. Keep attachments and new work out of it.

**Who gets the notice.** Both seats remain in the signed decision. Only
the original members still open can receive a new close. With both closed
there is nothing to send. Each member checks the landing, syncs, settles
advice and closes their own assignment. Every start needs separate authority.

A new report, even with the same revision, invalidates a scheduled close.
The wait flags a stuck close once and names the withdrawal command when
the single section is still untouched.
If the review still matches, inspect the old batch with `dispatch status BATCH`.
Only if no notice has been attempted can you withdraw the whole untouched
section and schedule a fresh close. Use `dispatch withdraw BATCH --section 1`
for a standing close or `dispatch withdraw 18-1 --section 1` for a numbered
close. Never repeat a possibly delivered notice. If the remaining member
has moved or the review has been superseded, stop automatic delivery and
leave the decision with the person. An ordinary personal close does not
remove a hold or waive review.

A personal approval can replace a pending automatic close only while
every earlier delivery for that pair is untouched or withdrawn. A pair that already
finished gets no further notice and does not block a separate pair in the
same personal message. After the person signs a new standing list, the
old list's unread notices cease to work. A fresh request under the new
list can replace a known accepted or offered close from the earlier list.
Once the **message itself** has expired unread, any fresh close needs its
own valid approval and the usual receipt checks. A grant can end before a
notice expires. An unresolved attempt, unknown result or actual read still
prevents a second close. If a member read the close and needs a reminder,
the person can approve an ordinary message without a category.

### Sign a standing work list

Choose the [scope of each assignment](#assign-a-stream-to-a-pair) before numbering the list.
The enrolled actions advisor can prepare a list with `dispatch list FILE`. Each queue
number such as `Q24` appears once. Pages are local Markdown or text files under the
reports folder, relative to the list file or absolute. Use team names for `pairs` or
the string `"any"` for every eligible pair at the time the list is frozen.

```json
{"entries":[{"queue":"Q24","title":"Tests with fixed inputs","pages":["tests.md"],"pairs":["birch"]}]}
```

The person checks the entries and page digests with `/dispatch-show L1` in
the actions window. Use `dispatch show L1` in the terminal for the complete frozen pages. Only the person's own foreground terminal
can run `/usr/local/lib/itl-pairs/dispatch open --standing L1`. Check every entry,
the session and pairs, then enter the key password. The default is 24 hours.
Use `--hours N` for 1 to 72. A new list needs a fresh signature. Signing ends the
previous standing permission. It leaves ordinary chat approval independent.

Type `dispatch-close` alone in the actions window or run `dispatch close` in the
terminal to end all three permissions. The chat line can only close. It works through
the existing prompt submission hook. The global stop and replacement of the
actions session also disable standing work. An ordinary `dispatch open` never
authorizes scheduling.

### Schedule a signed entry

The person registers the reviewed `DispatchStandingApproval` declaration before this
feature is used. See [setup](#enable-the-shared-journal) for how to check the journal. A standing
grant permits scheduling only. An inaccurate report could cause the advisor to choose
the wrong time or pair. The signed list bounds the work and recipients. The account
itself must still be trusted. In particular, passwordless administrator access can
replace even a protected reader.

The enrolled actions session runs `/usr/local/lib/itl-pairs/dispatch send FILE`.
Use one JSON object per file. Each example below is a separate request.

```json
{"list":"L1","kind":"start","team":"birch","queue":"Q24","note":"Elm works in the same file."}
```

```json
{"list":"L1","kind":"ask","team":"birch","seat":"Birch-W","round":"birch-q24","question":"Does your change touch queue_state.py?"}
```

```json
{"list":"L1","kind":"close","team":"birch","round":"birch-q24"}
```

- The start names the round from the team and queue number, here `birch-q24`.
  The previous round must have closed or have a matching worker handoff and review
  on the line. Before a close, read the review report. The state `reviewed`
  records that the review finished and can still accompany a negative verdict.
  The close uses the pair's own handoff. The advisor cannot supply
  replacement instructions or a different revision. A [one-sided close](#finish-a-round-when-one-member-has-closed)
  keeps both assignments but only reaches the member still open. The reader separates a short
  file overlap note from the work the person signed.
- Each request may also include `"after":{"landed":["FULL_COMMIT_ID"]}`. The
  [same landing checks](#wait-for-a-landing-before-offering-a-notice) apply to every
  revision, including the one the pair handed over. A new handoff invalidates a wait
  for the old one. If the same sessions take another round, obsolete unread
  notices lapse and release the seats. An untouched entry can go to another
  eligible pair. An offered but unread entry stays reserved until a new signature.
  A read keeps the work assigned. A changed session owner stops automatic sending.
  Check `dispatch overview` before issuing another request.
- Ask one seat about the current round. Use one short informational question.
  The recipient can reply with `pairs leave` as shown by the reader. An answer
  becomes available to the actions advisor at its next Pairs stop.
- An unlisted number, changed page or unapproved pair produces a separate ordinary
  group. Check the reason and pages before approving. With no work description,
  the group tells recipients to wait for one. A missing file needs a usable page
  first. Keep other work in normal groups and reserved operations outside dispatch.

Keep one `dispatch wait --landings --seconds 28800` running in the background.
Follow any paste or relay instructions and restart the wait when requested. It
also reports new handoffs, reviews, round closures and incoming answer notes.
`dispatch show today` and `/dispatch-show today` show the past 24 hours. Include
that list in each state view. After two minutes the wait reminds the sender once
about an unreported Claude relay. Do not resend. Record acceptance only if the
client confirmed it. An uncertain outcome or ten minutes without a result
stops automatic sending. Check the daily view before any further action.

One pair message uses one of 40 places in a rolling day, including work waiting
for a landing. Only one unconfirmed notice can be out for a seat. Unknown outcomes,
a changed recipient or three successive overdue messages halt automatic sending.
Only time at a declared Pairs stop or after a close counts toward the 30 minutes.
A busy turn and a paste still waiting for the user contribute nothing. A stale
working report can hide a stalled recipient. Inspect long waits in the daily view.
A fresh terminal signature is needed to resume after an automatic stop.

An expired grant leaves delivered work readable through its own 24-hour deadline.
Explicit closure or replacement ends unread standing notices. Work that nobody
read can be scheduled again under a new signature. Inspect partial or uncertain
deliveries individually. The reader still verifies the session, message expiry,
stop switch and any landing on every read.
