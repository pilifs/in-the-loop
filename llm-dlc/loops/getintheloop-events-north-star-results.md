# Follow a change from an agent session to a review

[Walkthrough and migration table](../factory-events.md) · [Local sessions](../../engine/cli/README.md#reopen-a-session) · [Add an event](../../engine/python/events.md)

## Where the work stands

[`itl why HEAD --tools`](../../engine/cli/README.md#check-the-tools-behind-a-commit)
shows calls from all contributing invocations in one pass over the
application events. In the rounding exercise the two processes succeeded
and one recorded command failed. The combined report matched opening
the steps separately at both saved revisions. The three client demos
now use [`history.contributions(tools=True)`](../../engine/python/events.md#follow-a-commit-to-automatic-work)
to check the start and finish IDs against the factory turn. The default
commit view still opens without the application files.

[Confirm several steps](../../engine/cli/README.md#find-the-sessions-behind-a-change)
by repeating `--invocation` in one `itl link` command. In the rounding
example I linked the failing example and its fix across two sessions
at one journal revision. Reversing the order on retry returned both
original assertions. The previous CLI read the saved links and the same
19 events from the fix. An overlapping documentation session stayed
separate, as did the three events on the later release notes commit.
Each assertion can still be withdrawn independently.

[`itl events inputs ID`](../../engine/cli/README.md#follow-mixed-event-inputs)
and [`history.inputs(ident)`](../../engine/python/events.md#follow-mixed-event-inputs)
let a program distinguish application events from standard observations
before opening them. In each of the three client fixtures, four events
mixed both kinds of input. The demo opens the two application inputs of
the plan check together and identifies its invocation separately at the
same submission head. The CLI test follows a check citing both a step
and a session, two pick decisions and two later withdrawn assertions.
The original input order survives, including a repeated reference.

[The session list](../../engine/cli/README.md#find-a-session-in-a-program)
now shows earlier labels and process issues after a return. Use
`itl sessions --json` or `history.sessions()` to find the original step
and its session's linked commits without opening application payloads.
The factory demo starts from that index to find the submitting commit.
The Codex, agy and Claude fixtures each showed a session with no links
at submission and the exact commit later. The index counts overlapping
links once. Use `why` to check which steps a link actually covers.

An [append conflict](../../engine/python/events.md#check-a-conflicting-import)
now identifies the disputed occurrence. Both the job and Java importers
can preserve the original request citations on a collector receipt.
Previously the same receipt could pass `import-job` and block `import-java`.
I replayed earlier adapters for Commons IO 879, Commons Text 770 and
Commons Collections 701 with two simulated request citations per case.
The imports kept all 147 original observations and added 2, 5 and 17
respectively. Each checked 19 to 69 IDs with 550 unrelated events in
the journal. Repeating the imports added zero. A changed receipt time
still refused the whole group. The journal still verifies its index on
each lookup. Only the selected packs need decoding.
For a changed receipt or discovery record, the
[factory CLI](../tools/factory_events.py) now gives the inspection command
without printing either payload. In a disposable worktree all three
commands (`import-job`, `import-java`, `import-discovery`) exited 5 and
left the journal head unchanged.

A paused event trace could keep `itl run --once` from starting another
command. [Report readers](../../engine/local/README.md#storage-contract)
now release the directory lock before opening private attachments.
I paused a session trace, `show`, the reaction list, `replay` and a
historical commit trace during those reads. A fresh command and reaction
finished during each pause. All five reports resumed with their original
results. Journal verification still takes the shared lock.

[`itl events --session 1` and `itl events --commit HEAD`](../../engine/cli/README.md#record-a-domain-event)
follow application events from the most recent session or from all
active links on a commit. In the rounding example the fix commit led
to 19 events across two sessions, including the original failed check.
The later release notes had three events on their own commit. The
[factory walkthrough](../factory-events.md#follow-a-plan-check-from-a-commit)
follows the submitting session before the commit link exists. From the
linked commit, each of the three client fixtures showed one plan check,
two resolutions of the same job, one count check and an accepted review.
The collector receipt remains a separate input to the count check.
Use `itl events --from` on that check to see the receipt.

[Factory readers](../tools/factory_events.py) now request the sources
and kinds they use. On a saved 3,042-event journal, Python received
151 rows for intake, 32 for releases, 14 for the Codex capture check
and 1,214 for rounds. Five discovery exports used 76 to 170 rows each
and kept all 105 PRs and 27 membership links. These views matched full
replay. A changed claim kind now stops both round readers. A selection
from another repository cannot interrupt the roster by naming its enrollment.
The CLI still verifies every application pack through the
selected revision. Job, turn, leg, case, submission and claim reports
still read the full history to check cross-domain references.

The [event trace](../../engine/cli/README.md#record-a-domain-event) can
show selected sources and kinds while following all intermediate links.
In a 3,042-event factory copy the submitting invocation led to two
`JobResolved` records. The accepted review led back to six of the 758
`ClaimReviewed` records. Each trace kept the original input IDs.

A [waiting reader](../../engine/local/README.md#storage-contract) can now
open a commit between imports. Two concurrent importers previously kept
the first reaction query out until it timed out. All six reads now finished
during import. Both input sequences were complete. In the other direction,
four readers checked a 3,000-event history continuously while six appends
completed. Stopping a waiting reader or writer released its place.

Use [`itl events reactions --commit HEAD`](../../engine/cli/README.md#find-what-ran-automatically)
or [`history.reactions(commit="HEAD")`](../../engine/python/events.md#follow-a-commit-to-automatic-work)
to follow the work behind a commit in one read. The old example queried
each invocation separately. It could repeat a shared request and miss a
check that cited the assertion itself. The new reader found both kinds
once. Withdrawing a step link removed its own citation while an overlapping
whole-session link kept the step visible. The original event still linked
back to the commit. In the [factory demo](../factory-events.md#follow-a-plan-check-from-a-commit),
all three client fixtures showed no reaction at the pending review head,
then the completed progress refresh and backlog summary.

[`itl why`](../../engine/cli/README.md#find-the-sessions-behind-a-change)
now shows each process once when the same commit has a whole-session
assertion and a separate link to one of its steps. Three interleaved steps
used to appear as `start, return, start, middle`. They now appear as
`start, middle, return`. Across eight saved revisions the displayed steps
matched the original JSON, including after withdrawals in either order.

The [progress reader](../tools/writer_events.py) now checks a shared delivery
page once per replay. In 12 scans of 4,096 writer events and 12,288 deliveries,
that reduced 192 page checks to 27. Each saved scan matched SQLite. Importing
an older scan last kept the later settlements. The reader also refused
overlapping pages and deliveries attached to the wrong page, even with valid
page digests and matching totals.

Rebuilding [writer progress](../factory-events.md#import-other-sources)
used to stop at a missing `llm-dlc/site/policy.json`. With only the Python
tools and the ITL binary, the two demo stages now reproduce all 10 and 19
deliveries and the same viewer invalidations as the full checkout. The same
comparison matched all 3,644 deliveries for one consumer in a larger copy.
Neither replay needed the viewer exporter or access to Git.

[Source filters](../../engine/python/events.md#resume-a-projection) let a
projection keep its cursor while receiving just its own rows. With one group
per page in a 3,042-event factory copy, the writer received 30 rows and the
cost reader received three. The JSON streams took 112,000 and 12,836 bytes
respectively, compared with 3,146,573 for all sources. All 70 boundaries
matched. The CLI still checks each pack. The live progress handler and
offline status now share the same reader. The [walkthrough](../factory-events.md)
reproduced the two pending review deliveries and their later settlement.

For an [unfinished append](../../engine/python/events.md#limit-how-long-an-observer-waits),
the reader now shows the recovery command. On an unborn branch, it recovered
an absent or already written group exactly once and refused a torn frame.

[`itl events changes --stream`](../../engine/python/events.md#resume-a-projection)
and Python's `Events.pages` now serve a traversal from one verified journal.
A saved factory history with 3,042 events took one process to return all
70 groups individually. The pages matched the live journal and the previous
reader at eight demo stages and five resume points. A stalled pipe left
the writer lock available. A damaged pack stopped the stream after five
earlier events, and a cursor beyond the pack still worked.
[`test_costs.py history`](../factory-events.md#inspect-a-test-cost-estimate)
keeps only cost records as pages arrive and prints nothing on an incomplete read.

[A copy with only the journal and tip](../../engine/cli/README.md#read-an-older-copy-with-missing-attachments)
previously stopped `sessions`, `show` and `why`. The text views recovered
the file handoff, process exits and whole-session assertion offline.
Removing one withdrawal from a disposable store left its step out of
both active links and suggestions. The earlier head still showed the link,
and corrections to two independent assertions succeeded. Restoring the
file showed the withdrawal again. A changed payload still stopped the view.

The [Python client](../../engine/python/events.md#group-the-results-of-independent-handlers)
can group independent reaction outcomes. Counting and indexing 64 pages
took 17 journal appends in groups of 16, down from 194 with individual
outcomes. Both runs made 128 handler calls. In a separate mixed group,
four handlers failed and another recorder posted one result. Only the
five new successes started follow-ups. All 15 outcomes reopened offline.
The default still saves each outcome separately. A boolean version setting
can no longer replace an installed version 1 handler.

[Saving a snapshot](../../engine/local/README.md#private-copies) now leaves
the journal available for new recordings during the copy. Pausing a disposable
snapshot after its first attachment used to block a strict `itl run --events`
launch. The same command now ran and a second document edit triggered its
handler while the snapshot was paused. After removing the checkout and live
state, the copy reproduced the original head, 48 attachments and just the
first reaction.

[`itl show --tools --json`](../../engine/cli/README.md#read-recorded-tools-in-a-program)
and Python's `Events.tools` share the tool pairs and outcomes shown by
`itl show`. The [checklist](../../engine/python/events.md#build-a-check-from-one-recorded-turn)
now reads that report directly. With two calls finishing in reverse it
reused the old checklist without another entry. The live and saved tool
reports agreed at all eight demo stages for the Codex, agy and Claude Code
stand-ins. Codex and agy supplied client event links. Claude Code supplied
the observed stdout turn. The report leaves provider conversation IDs out.

The [agy reader](../../engine/cli/README.md#follow-the-tools-in-an-agy-turn)
can now follow a turn whose result supplies its conversation ID. In three
disposable streams, live capture and import each kept the correct tool
pair when the init had no ID, the stream started with a step, or a second
conversation reused the same step index after a named init. The last case
reported two skipped updates. Changing only a skipped line still prevented
a retry from replacing the original. Twelve inconsistent or incomplete
inputs left no declared turn and a visible gap on live capture.

The [exported Python reader](../../engine/python/events.md#record-an-application-event)
can keep using a snapshot after removal of the original checkout. One
client reproduced all eight reads at a saved revision after its disposable
worktree and live state were deleted, including the commit assertions and
the exact reaction outcome. A live read, append and emit still required
the original directory. No callback ran during replay.

[Client observation](../factory-events.md#follow-a-client-turn) now records
where it stopped when provider identities disagree. In disposable agy turns
with a conflicting result, 60, 70 and 130 tool calls previously left 0,
64 and 128 pairs. All three now retain every pair. A second Codex thread ID
likewise left the first thread and its tool visible. The clients still
reported success to their callers. ITL recorded no result for those turns.

The [Python client](../../engine/python/events.md#react-to-a-group-of-changes)
now copies each event as a producer yields it. In a disposable worktree,
reusing a row previously collapsed three imports into one. Reusing just
the payload sent the final value to every handler. The exported client
kept all three rows and delivered each page's value to both handlers in
sequence. A retry added nothing. The saved history showed six completed
requests at that point and nine after a fourth page used the new subscriptions.

The [controller and brief reports](../factory-events.md#follow-a-client-turn)
can now display independent records after a malformed observation. Adding
six rows to a disposable 3,042-event journal previously stopped `legs`,
`briefs` and `brief_queue.py intake show` with tracebacks. All three now
reproduce the earlier output offline and name the three rejected rows
relevant to each view. The job and turn reports stayed unchanged. Seven
projections matched their previous readers across 86 saved histories.

[A waiting writer](../../engine/local/README.md#storage-contract) now lets
current readers finish before admitting more. With four readers reopening
a 3,000-event journal, the previous build timed out on the first append.
The new build committed all six and every reader saw complete groups.
In a separate check, two readers that arrived after a waiting writer saw
its new event. A third reader pinned to the earlier head saw only the
original event. Killing a queued writer released its lock. The prior CLI
could still append and the private snapshot omitted the lock file.

[Optional observers](../factory-events.md#when-the-recorder-stops-responding)
now limit each ITL call to five seconds. In a disposable factory a recorder
saved a writer request, a direct job and a batch request, then withheld each
reply. Each command returned successfully with a warning and one request in
history. Reimporting the writer records preserved that count. With replies
lost after a document edit, reaction request or completion, no follow-up
handler ran. A stalled help check let each of the three client stand-ins
start once without observation. The next turn recorded normally.
The limit covers the observation subprocess. A turn can make several calls.

[Capture imports](../factory-events.md#follow-a-sealed-capture) now require
the selected result's own binding. In a disposable factory a later binding
previously let an unbound result claim a capture. That import now stops
without writing. A separate confirmed result imported two observations
despite a malformed tool event and added zero on repeat. With the Codex,
agy and Claude Code stand-ins, a late binding, a bad tool event and a
duplicate outcome each produced a warning. The session kept its original
result and the turns, jobs and legs reports matched offline at both cutoffs.

[`itl why HEAD --changed`](../../engine/cli/README.md#find-the-sessions-behind-a-change)
found the example and the fix in the three-session rounding exercise.
Neither the overlapping documentation session nor the later release notes
appeared on that commit. A merge with identical output bytes on both branches
suggested only the invocation on the side where the file changed. In a separate
checkout 301 names for the same bytes yielded one confirmation command.
The lookup needs local Git objects and recorded outputs. It writes no links.

[Concurrent readers](../../engine/local/README.md#storage-contract) can open
one history at different revisions. During the 3,042-event replay, a second
offline report used to time out behind a reader. Running both checks together
now reproduced all nine reports at the eight saved stages and the full head,
alongside inspection of 105 merge observations. The same six CLI reads
matched sequential output on both the live journal and its copy. An append
or recovery still needs exclusive access within the two-second wait.

[Launches across worktrees](../factory-events.md#when-the-command-works-in-a-different-checkout)
now preserve local observations. In two linked Git worktrees the previous
adapters showed zero turns and zero jobs after successful Codex and agy
stand-ins submitted work. The client worktree now shows both turns, their
plan checks and four requests for one job. A reused invocation ID attached
neither turn to the unrelated local commit. Four reports matched offline
after both worktrees were removed. The launcher and client journals remain
separate. Start the wrapper in the client worktree for commit attribution.

[Cost estimates](../factory-events.md#inspect-a-test-cost-estimate) reuse
exact timing events. In a disposable checkout with 4,097 fixture measurements,
four estimates previously sent 4,097, 4,097, 4,098 and 4,098 timing rows.
They now send 4,097, zero, one and zero. Each result kept its ordered inputs.
A conflicting duration left the fifth request without a result. A separate
18-row fixture exceeded the old batch byte limit. The adapter recorded it in
groups of eight, eight and two, and a repeat left the journal head unchanged.

The [factory reports](../factory-events.md#follow-a-client-turn) now keep
independent evidence visible when a supplemental link fails. Four extra
events in a disposable 220-event history previously stopped six reports.
With the changes, all 46 comparisons of offline text, JSON and filtered
output matched the clean cutoff. Warnings identified rejected records on
stderr. All six projections matched the previous reader across 70 clean
histories. The Python readers remain strict by default. Inconsistent
primary registrations or receipts can still stop a report.

[See all reactions](../../engine/cli/README.md#find-what-ran-automatically)
now opens just the session or invocation shown in the preview. In the
three-session rounding exercise the fix session reached seven of eleven
requests, including one shared with the documentation session. Each appeared
once. Following the link offline at the first commit showed only the two
original checks. An unselected candidate and a pick with no winner conferred
no link. The reader still scans the journal's application events.

[Reopen a pending review](../factory-events.md#reopen-a-pending-review)
from the same snapshot as its acceptance. The demo saves eight ITL heads.
At `review-pending`, writer status showed two outstanding review notifications,
cost history showed one timing and the checker had six outputs without
judgments. At `final`, both notifications had settled, the estimate was
visible and the review covered six judgments. The writer's cost refresh
remained pending. Reimport added zero events with each of the three client
stand-ins. All nine factory reports matched at each saved head after
extending the Codex history to 3,042 events. A reader can only reconstruct
writer progress where the application recorded a delivery scan.

The [client and job views](../factory-events.md#follow-a-client-turn) now
identify unreadable client and submission events while preserving independent
work. Adding six malformed observations to the agy demo previously stopped
all three views. Their text and JSON now match the earlier cutoff, with
six IDs on stderr. All 28 clean outputs across the three clients and the
3,041-event history matched byte for byte. The three views also matched
the previous reader across 66 saved histories. A first-format direct
submission with a null work ID matched only the exact specification
among two fixture receipts with the same job ID. Evidence checks can
still stop a report when a collector, controller or Java link is inconsistent.

The [round importer](../factory-events.md#follow-a-whole-merge-round) recovered
all three linked Jackson Core reviews from local publication commits in a
disposable copy. One review had changed, another case lacked its routing
decision and the third directory was absent. All 14 events matched the intact
round by ID and content. Reimport added zero. Without the commits, the importer
named the first missing edition and left the journal unchanged. The saved
round still rendered identically without the checkout or Git.

[Plan checks](../factory-events.md#record-plans-as-you-work) now distinguish a
declared blocker from a check that returned early. Two local invocations checked
the 26 retained blocked plans with 127 current claims. Reimport added zero.
The 230-event and 257-event views matched offline after removal of the
disposable checkout. An invocation from another worktree left the local
registration intact and the action unattributed.

Spring Boot 51173 illustrates the distinction. The retained setup withheld
the smoke test on both revisions because it needed external discovery.
Retry the measurement only with a local provider fixture that exercises the
same operation offline. This run reread the registration and performed no new proof.

With [optional recording](../factory-events.md#follow-a-client-turn), a busy
journal no longer stops a factory turn. In separate disposable controllers
the first cycle of each Codex, agy and Claude Code stand-in ran once while
the journal was locked. Each received no event references. Only the summary
appeared under the controller after the lock cleared. All three controllers
finished successfully. A client error still stopped the run. An unobserved
turn cannot be attributed later from the session alone.

The [local writer](../../engine/local/README.md#storage-contract) replays a clean
journal once per append. It still reads it a second time to verify every frame
under the file lock. A same-length substitution with a valid checksum on the
changed frame stopped the append. In a disposable worktree with 40,000 events,
alternating release builds for 11 single-event appends each gave median times
of 219 ms before and 169 ms after. Both readers agreed on all 40,022 events.
The timing includes process startup and disk sync on this machine.

This works for local use. Start with an ordinary checkout, reopen a session by its position, follow a declared handoff and link only the steps that contributed to a commit. The [adoption test](../../engine/cli/tests/adoption.rs) uses three sessions, an observed file transfer, a failed check, a passing check and two commits. Continuing the second session leaves the first commit's answer unchanged. Whole-session assertions retain their original meaning.

[`itl show INVOCATION`](../../engine/cli/README.md#reopen-a-session) opens
the linked step directly. In the rounding exercise its two check reactions
stayed visible while a later pick, a third reaction and the notes commit
appeared only in the full session. Following a declared file handoff
opens the exact step at either end. The session link remains available.
The reader still verifies the journal and reads the application packs to
find downstream reactions.

[`turns --commit`](../factory-events.md#follow-a-plan-check-from-a-commit)
opens the client attempts under an explicitly linked invocation. A disposable
session had four attempts under three wrappers. Withdrawing one step removed
its two attempts from the commit filter even while a broad session assertion
still covered them in `itl why`. Relinking that step and one other selected
three attempts. Five saved cutoffs matched offline with Git unavailable.

The [plan check walkthrough](../factory-events.md#follow-a-plan-check-from-a-commit)
starts at the invocation linked to a commit. The scripted client checked
three registered claims before submitting the count job twice. At submission
its turn showed no evidence. The next snapshot added the count receipt and a
separate retained Java execution. The final view linked all six judgments
to the accepted review. The Codex and agy demos each recorded 96 events and
Claude Code recorded 97. Reimport added zero in each. A wrapper alone can
identify an operation but cannot attribute it to a particular client attempt.

The factory demo follows the selected context to the submitting invocation.
With Git unavailable, the submission cutoff showed both requests and the
tool result. The final snapshot added the commit link, progress refresh
and backlog summary. The Codex, agy and Claude Code stand-ins
all exercised this route.

[Claude Code observation](../factory-events.md#follow-a-client-turn) uses
the foreground recorder’s tool events. The demo recorded 96 application
events and added zero on reimport. A separate disposable controller used
two reservations, one session and four invocations. The two jobs each
had one write and three reuses. The first reservation's snapshot still
showed only its own requests. A different session, changed stream bytes
and a declared import each left the binding unconfirmed. The loop needs
its temporary output to confirm a session, so an interruption before
confirmation can leave only the selection and downstream requests.

The [factory demonstration](../tools/event_demo.py) covers all nine families in one temporary checkout. The local agent adapter uses a scripted client. It makes two submissions for one job. The existing runner counts the three registered claims once. The original Java checker and controls are represented by retained Commons IO 879 receipts. One parent claim is refuted and its fix is established within the registered scope. The other two claims are established on both sides. An extra Jackson Core 1693 import shows a parent JVM counterexample and an open formal result on both sides. There was no new proof attempt.

In the rounding example, reopening the producer now shows the receiving session, the declared
file match and the outcome. Opening the receiver shows the way back. The commit log lists the
two sessions once each. Its three linked invocations appear in start order even when linked
in reverse. A later release note that explicitly uses the fix leaves the earlier commit view
unchanged. The same navigation works on a snapshot made before this display change.

The session and commit views now follow a handoff through the original winner of
`itl pick`. A late success did not change the selected session in the offline test.

An application can cite the pick as a pipeline input. In a disposable checkout,
earliest and listed order chose different invocations from the same two candidates.
Both choices triggered one handler each across two deliveries. Each selected
session showed its own choice and a shared result. The two direct invocation
traces stayed empty. An unresolved pick assigned nothing to any session.
The session view reuses the verified journal for choice replay. With Git
unavailable, the 2,770 and 2,778 event snapshots without pick inputs produced
byte-identical session, event and replay reports before and after this change.

Removing a disposable branch's old tip left its recorded assertions readable by full
ID, with a warning. File lookup still required the original Git object.

Snapshot navigation now includes the directory in the suggested commands and omits advice
to edit the live journal. A paused pipe previously held the recording lock for all three
of `events`, `events --json` and `replay`. With the same 62-event history and a 4 KiB pipe,
the lock was free after the first byte in all three cases. Reports buffer the rendered
output in memory until verification finishes.

A session now links directly to the first three application events that reference
each step. The demonstration previews the context choice, plan check and
first submission. The turn report shows both submissions.
[`itl events inspect ID`](../../engine/cli/README.md#record-a-domain-event) opens the
chosen data and its direct inputs. Samples from snapshots with 370 and 2,553 events
matched the corresponding full replay rows. In the adoption test, damage to a
different pack stopped full replay while the selected result remained readable.
Inspection of the damaged event failed.

With [`run --file-names`](../../engine/cli/README.md#reopen-a-session) the
two sides of a handoff can also show the names used for the same bytes.
The local example showed both copies of one input and a handoff through a
pick. Directory names, file contents, a failed output and names from an
invocation without the flag stayed out of the snapshot. A separate check
kept a Unicode name after an input whose name was outside UTF-8.

The combined demonstration with 15 Java comparisons, five pinned discovery
exports and the word-count example recorded 2,770 events. Seven factory reports
agreed live and offline. Writer progress and the cost view stayed unchanged.
Each of the 105 in-window PRs opened its original receipt by ITL event ID.

## Check an automatic result

The [Python example](../../engine/python/events.md#run-a-step-after-a-successful-handler)
connects a word count to a reading time. Only a fresh completion on the
configured branch can request the next step. In a three-step test a failed
branch left its child unrequested while its sibling finished. A separate
write of the expected result started no further work.

The factory demo now uses the same interface. Both scripted clients recorded
95 events. The follow-up checked the actual progress file against the refresh
receipt and reported 11 outstanding deliveries across six consumers, matching
the writer. Reimport added zero events. After adding 15 Java comparisons,
five discovery exports and an unrelated word count, all eight factory
reports matched live and offline across 2,808 events. An interruption
between completion and the next request still requires application recovery.

[`itl events reactions`](../../engine/cli/README.md#find-what-ran-automatically)
found the progress refresh and word count in both 2,806-event histories.
Starting at the agent invocation selected just the refresh. The session
preview linked to its completion. With Git unavailable, each trigger showed
no request at first, an unknown outcome after the request, then the same
completion as the Python reader. The command checks every application pack.
Use `history.reaction` for a known trigger and handler when only those records
should be opened.

[Read one reaction](../../engine/python/events.md#check-a-reaction-without-running-it)
using the input ID and handler name. The word-count example previously accepted
a completion even if the event in the request slot was unrelated. The shared
reader now rejects that history. It distinguishes an absent request from one
whose outcome is unknown. The factory example checked the refresh against
the rendered file and then reopened its outcome with the file absent.

A paused handler on a version 2 event left one request in the first snapshot.
The next snapshot added the completion. Reading the first snapshot again
still showed the unknown outcome. In the rounding exercise the same fix
event emitted twice triggered one passing check. The earlier session showed
the failed check from a scripted Codex stream.

Receipt recovery in an empty journal added two observations. A repeat with
an unrelated damaged pack added zero. Damage to the selected admission
blocked recovery and left the head unchanged. The intake test now requires
the adapter to request only the admission ID.

One set lookup recovered all 2,770 events of a saved history in journal order
from a reversed list of IDs with Git unavailable. Selecting the three word-count
events took a median 0.084 seconds against 0.322 seconds for tracing the edition
through that history in four local debug reads each. Both returned the same
three events. Lookup still checks the journal on every call. Only the selected
packs need to be decoded.

## Reopen a tool call

[`itl run --tools`](../../engine/cli/README.md#record-tools-while-a-command-runs)
now records one Codex, Claude Code or agy JSON turn while passing the original
output on to the caller. The session distinguishes observed stdout from a
declared import and from a factory client binding. This works in a new
Git repository before its first commit. The wrapper cannot identify a
provider account from stdout.

The rounding exercise used a Claude stand-in with this option and the
Python reactions enabled. The first check failed, the fix passed and the
later notes stayed out of the first commit. Six Codex modes and seven
agy comparisons exercised successful, failed and interrupted work.
The relay recorded 4,092 tool observations and a named output with the exit
in one group. The same bytes added zero on import. A larger turn left just
the capture failure beside the process and file evidence. The output still
reached the caller.

A paused reader exposed a wait after termination. The relay now watches
signals while waiting for space. The adoption test covers both a child
killed by SIGTERM and one handling it and exiting with code 143. In a
separate check a full diagnostic pipe left the committed exit readable.
Both isolated factory demos recorded 95 events each and added zero on
reimport. All eight factory reports agreed with bounded replay at six
revisions of a 2,808-event history.

The [Claude Code example](../../engine/cli/README.md#follow-the-tools-in-a-claude-code-turn)
uses an explicit import of one print-mode stream. In a disposable checkout
a scripted client wrote a failing rounding example. A second session fixed
it and a subscribed check passed once. Offline replay still showed the
first failure and excluded a later release note from the first commit.

In a separate test, one message with 2,047 tool calls and one with the
results in reverse order preserved every pair. Reimport added zero.
Twelve concurrent three-format trials each kept one declared edition per
invocation. Subagent activity stays outside the top-level tool list.
The factory continues to launch Claude directly. No live client was used.

[The standalone example](../../engine/cli/README.md#follow-the-tools-in-a-codex-turn)
pipes a single turn into the importer. A completed turn showed a failed command
separately from its wrapper's exit. Reimporting the same bytes added nothing.
A changed edition, an invalid line, two turns or a failed launch left the head
unchanged. A second invocation in the same session had no terminal record and
remained unknown. Overlapping item IDs left the starts and finish unmatched.
The adoption check searched the snapshot for the fixture's private strings.

The factory demo now checks the session's tool link against the factory turn
reader with Git unavailable. The same view opened the earlier 2,770-event
snapshot without a new import. Only the explicit import reads standard input.
It accepts one bounded edition per invocation. A mistaken association requires
care when interpreting that history. It does not change contribution links.

The [agy example](../../engine/cli/README.md#follow-the-tools-in-an-agy-turn)
uses the same bounded input and session view. Nine agy and six Codex stand-in
modes exercised successful, failed and incomplete streams. A denied command
remained visible under a provider-reported success. Neither importer could
replace the other's recording. In each format 4,094 observations paired
into 2,047 tools and a repeat added zero. The agy rounding example preserved
both file handoffs and the earlier commit after the session continued.

## Check discovery before admission

The [discovery walkthrough](../factory-events.md#check-the-source-coverage) uses
the ordinary status reader on an ITL snapshot. A fresh demo recorded 79 events.
A second reconciliation with the same inputs added zero. The scripted reviewer
selected the fixture comparison while discovery itself stayed in shadow mode.

Five pinned exports contributed 201 source records including 148 merge observations.
Offline replay agreed with the saved coverage, roster digests, revision pairs and
dispositions for all 105 in-window PRs, including three unresolved Databind pins.
The submitted patch did not match the candidate rebased range. Reconsider those
pins when a complete landed aggregate identifies the original change.
Two Jackson Core enrollments required separate cut IDs. Commons Text 770 already
had a workflow observation. Its source ID stayed unchanged through the backfill
and all five imports added zero on a second pass in reverse order.

The [discovery adapter](../tools/discovery_events.py) now imports longer
histories through [ordered batches](../../engine/python/events.md#import-a-long-history).
Extending the Commons Text export with 2,050 quiet polls from a local replay
produced 4,112 native receipts. Importing twice added 4,177 events then zero
with #770 already recorded. The next poll sent 19 rows including retries
from the unfinished page. The final snapshot reproduced all 4,116 native IDs,
two earlier cuts and the round 5 membership without Git or the source database.
The adapter still reads and checks the full source journal on each scan.

## Follow a round before a review exists

The [round walkthrough](../factory-events.md#follow-a-whole-merge-round) reopens
the original declarations and their pinned provider reads. Recalculating three
historical plans with today's settings changed the requested model. The adapter
keeps the recorded choices. Across seven rounds, 19 members received new
delegations, three linked existing source handoffs, two requested earlier
reviews and three were refused.

The ordinary round inventory and its offline ITL reconstruction agreed. The
seals recorded 16 reports, two observations, five blocked cases, three refusals
and one policy hold. All 27 memberships opened from their exact discovery records.
Importing the rounds again in reverse order added zero events. A changed review
digest prevented a match to the earlier assessment. The importer reads trusted
copies and leaves Git ancestry checks to the project view. No cases were run.

The [run check](../factory-events.md#check-the-runs-behind-a-result) found a
different result entry from the original admission for 18 members. It matched
52 reported runs to their launches, with 50 recorded finishes. Jackson Core
1769 stopped under policy. Jackson Core 1775 had a blocked landing in the
seal. Its separate Java review left the original disposition intact. Adding
the run checks to the mixed snapshot preserved the earlier 2,872 events.
All 176 work, check, start and finish links opened offline.

An earlier JSON-java 1083 assessment (`fragment-spelling`) illustrates why
checking a launch is useful on its own. Its generation ran, but the plan
reader rejected the independent control references for `root`. Revisit
qualification only with a registration that names valid control or
preservation claims. The later assessment has its own membership.

The [registration walkthrough](../factory-events.md#follow-a-retained-merge-through-review)
now follows a claim back to the merge before setup and follows the collected
job to the same admission before review. In seven retained rounds, 18 new
delegations supplied 42 plan revisions and 314 claim registrations. Three
cases had no setup handoff. The 30 execution records included three with
zero rows. JSON-java 1078 used two plan revisions across three jobs in the
recovered assessment. Its original assessment kept its own six claims.

Replaying all four stages from the final 1,616-event snapshot reproduced
the earlier observations. Reimporting the plans, jobs and rounds in reverse
added zero. The 17 complete assessments included three existing source
handoffs. Those still require the original review. In the separate mixed
demo, all nine factory reports matched live and offline at 3,039 events.
The application can recover a missing merge link from retained inputs.
It cannot reconstruct a caller whose action was never recorded.

## Return to a recorded stage

[Reopen a session and its commit at the same revision](../../engine/cli/README.md#reopen-the-same-moment).
In the demo, the submission view shows the tool outcome before the commit
link or receipt existed. The link appears in the execution view. In the
rounding test, an earlier view still showed the two contributing sessions
after more work and a withdrawal. The current view kept the correction.
An earlier reaction view showed the request without its later completion.
The reader checked the entire journal even for an earlier view. Damage
to a later payload left that view readable. Trailing journal bytes stopped it.

[Reopen a claim](../factory-events.md#watch-a-claim-change) from one saved snapshot.
The registration had three claims, then the execution showed six worker rows, then
the review added six judgments. The demo now advances its local view from the last
verified journal group. Each of seven reports reproduced both the 71-event demo
and its later 949-event history from one copy with Git unavailable.
Reading the 878 additional events took ten pages at two groups per page.
An append between pages appeared only on the next read. An older snapshot,
another worktree and a reversed range all refused the mismatched revisions.
Each page still verifies the journal. Only the selected payloads are read.

## What changed

The same private journal holds standard sessions, invocation links and typed application references. Rust checks occurrence identities, retries and prior inputs. The application provides the versioned payload and execution policy. A trusted Python subscription turns a fresh event into a recorded request and outcome. Only a new live event can start a handler. Reading or importing history has no execution authority.

The writer's historical status command reads a saved ITL cut without a writer database. A live refresh, a rebuild and the original writer agreed on consumer progress and viewer invalidations. A separate synthetic finding produced one local delivery and one pending decision. Reimporting the writer cut added nothing. The [word-count example](../../engine/python/word_count.py) recorded one request and one completion across two calls on identical bytes.

The [batch example](../../engine/python/events.md#react-to-a-group-of-changes) uses
`emit_many`. In a larger local check, submitting each of 257 pages twice invoked
257 callbacks. All 772 events matched offline. A failing subscriber previously
prevented the next one from running. The adoption test now reads both outcomes
and checks that a subscription added during dispatch waits for the next call.

The same test now covers nested objects with duplicate names and Python keys
that would turn into the same JSON string. Both batches were rejected before
dispatch. A library-specific field name that previously converted an object to
a number now survives replay literally. An oversized callback result produced
one failure and two independent completions. A conflicting outcome stopped dispatch.

## Follow a result from the session

`itl run --events` supplies the child with a recorded invocation ID. `itl show` links to `itl events --from ID` and the events link back to the session. The factory uses the same traversal. A snapshot also supports `sessions`, `show` and `why` without the checkout.

The [job view](../factory-events.md#follow-a-job) now reads the ordinary collector's events. In the demonstration, both submission attempts match the same execution and the application checks the count before using it. A separate disposable direct submission and its resubmission each matched their own result. The writer links accepted conclusions by case and exact review bytes. The first collector demonstration recorded 56 events and rebuilt the same job and writer views offline.

The standalone imports added 58 observations for Jackson, three for the local receipt and eight for the companion writer example. Each second import added zero. The Jackson formal blocker remains the checker's missing support for `java.nio.file.Files.createTempFile`. Retry only when the checker models that operation faithfully or the registered scope has a justified replacement. The historical JVM counterexample remains independent.

## Follow one job's inputs back to another

The [second local build](../factory-events.md#follow-a-result-into-another-job)
requests the count from its original collection commit after the writer has moved on.
The selection view names that receipt before execution. The runner later confirmed
export and the comparison passed. Replay showed both directions without Git.
The demo recorded 93 application events. A repeat import added zero.
Eight factory reports agreed with replay at six points in the extended history,
which included 15 Java comparisons and 2,806 events.

Across 1,353 retained collector records, 780 jobs reported 782 prepared bundles.
The resolver summaries matched 757 of them. Another 25 matched only after checking
the outputs of 12 resolvers with empty summaries. The original summaries stayed
visible. One bundle served 28 jobs. Reimport added zero events. The same links
appeared offline after earlier Java imports changed the order of six consumer lists.
The [Commons Text walkthrough](../factory-events.md#follow-a-retained-merge-through-review)
shows three jobs sharing a bundle after one resolver import.

Five of these jobs initially failed the batch work check. Their retries kept the
previous registration while adding a source revision. Import now checks both job
files, the retry's source commit and the batch transition. The old request cannot
match that result on registered work alone. No scheduler rule changed.

## Follow a reviewed plan

The [intake reader](../factory-events.md#reopen-a-reviewed-plan) uses the same events for a
confirmed admission and a retained decision. The new demo writes 61 observations. It runs the
ordinary reservation, commit readback and completion code in a disposable queue. Retrying the
same preview returns the existing admission. Reloading the receipt adds zero. The client uses
the model and effort recorded in ITL. A scripted reviewer and local Git plumbing stand in for
the person and the jj commit service.

At `5f7be4af7069fb3aa609ebc7c66c63a5753bc41d`, the importer read all 19 accepted definitions,
12 matching phase starts across nine definitions and 19 history snapshots. Reverse reimport
added zero. The live and offline reports matched byte for byte. No completion receipts were
supplied for these historical decisions. The [two-cut example](../factory-events.md#reopen-the-same-decision-at-different-times)
shows how to distinguish a reviewed setting from the choice at launch.

## Follow the writer reservation to a client attempt

[Open the launch twice](../factory-events.md#follow-a-controller-launch) to see
the same reservation before context selection and after the controller ended.
The demo now records 87 events and reimports the writer scan without additions.
The agent turn retains both its claim selection and the writer’s controller
binding. The binding reaches the exact brief admission. The demo process
supplies the controller and never takes a host capacity slot.

A separate disposable checkout exercised the controller and loop script with
the repository's Codex stand-in. Two reservations continued one factory session
and one provider thread. Each recorded a cycle and a summary under distinct
local invocations. The second binding referenced the first exit. The first
snapshot still showed only two turns. The final snapshot showed four, with Git
unavailable. Importing the full writer scan preserved the controller view,
matched native delivery progress and added zero on repeat. An incompatible
session or an already recorded exit prevents reusing a binding for a new turn.
A reservation alone cannot recover the missing client observations.

## Follow a checker result into a review

Run the [job walkthrough](../factory-events.md#follow-the-checker-into-the-accepted-review)
on either client demo. At the execution cutoff Commons IO 879 had six
worker rows and no judgment. The final view connected all six judgments
to the accepted review. The other job on the same landing counted claims
and had no such link. The earlier demonstration with job names alone
still shows the six judgments and leaves receipt selection unknown.

In the combined 3,039-event snapshot the jobs view followed 22 Java
executions and 766 worker rows. Jackson Core 1825 used six pairs from one
job and individual side judgments from another. Two JUnit 6261 assessments
reused one execution with 30 rows. The reader matched each judgment to
the correct assessment. Unit checks covered both import orders, a different
receipt for the same job and a different review of the same case.

These are read-time matches. A writer scan imported first can gain selected
receipts and matching judgments in the reports. Its original event inputs
stay fixed. A job without a cited output can still appear in a review
manifest. Pending attempts and earlier execution gaps remain in the claims
history without an invented worker association.

## Follow a job in either direction

The [controller walkthrough](../factory-events.md#follow-a-controller-launch)
shows a write and reuse before collection, then the same two attempts linked
to one passed execution. The jobs view opens the matching turn and controller
by their recorded inputs. The retained Java job still has no recorded requester.
Both directions worked offline in the 87-event demo and after expansion to
2,778 events. The earlier submission view still had no matching receipt.

Direct reuse used to report the stored file's run as the requester. Tests
now keep the second run separate and leave an absent requester unknown.
Two retries from the same batch job produced different jobs. Only the first
advanced the map. Each direct retry needed its own specification to match.

## Watch the client dispatch a turn

The [turn view](../factory-events.md#follow-a-client-turn) replaces the demonstration's prompt
and binding reconstruction with observations from the ordinary Codex adapter. The updated demo
recorded 60 application events. The offline turn view shows two submissions, a completed command
and one sealed capture. The two earlier demo snapshots still show their original bindings.

Four scripted attempts under one invocation produced two successes on one thread, a refused
mismatched resume and an incomplete turn despite exit zero. No prompt or reply text entered
the observations. The provider is still a local stand-in.

[Run the factory with agy](../factory-events.md#follow-a-client-turn) using
`event_demo.py --client agy`. Both client stand-ins completed the same flow
with 93 events each and zero additions on repeat import. The agy turn linked
the approved settings, a verified capture and both requests for one job.
The session showed the tool status without extracting an exit from command
output. One test recovered from a tool denial. Another ended in a client
error despite a zero process exit.

Five scripted streams left 533 observations. A result that first identified
the conversation and one that agreed with initialization each retained
65 paired tools. A different conversation's tools were ignored after binding.
Two conflicting streams left the 64 pairs already flushed without a linked
result. The original client returned success in all five cases.

In a separate disposable loop, two agy reservations continued one conversation.
Four text turns submitted eight requests for two jobs. The snapshot at the
first exit showed four requests. On the extended 2,806-event journal, eight
factory views matched at six cutoffs without Git. Claude Code still runs
directly from the loop. Its turns lack these client observations.

The [capture importer](../factory-events.md#follow-a-sealed-capture) now uses the provider
thread from the ordinary writer capture receipt. The earlier example used the factory UUID.
The new demo recorded 62 observations, including a verified three-line cut and its declared
link. Reimport added zero. Four older demo histories still display their original captures.
A synthetic test associated the same version with two resumed attempts independently and
rejected an unbound attempt, a different thread and a damaged segment.

## A retained merge and its assessment

[Reopen Commons Text 770](../factory-events.md#follow-a-retained-merge-through-review) to see the selected merge,
round membership, three controller launches and 18 reviewed sides. Adding the workflow to the 54 existing
Java observations wrote 22 more, preserved the original 54 and wrote zero on repeat. The offline case
report matched the live journal byte for byte. Three refused Jackson memberships were excluded in a
separate check of retained comparisons. The corresponding source handoffs linked their existing reviews with zero new starts.
In one disposable journal, 17 admitted assessments yielded 1,263 observations and 232 sides.
Reimport in reverse case order added zero. Jackson Core 1825 lacked the original launch handoff in
the current case files. [Local history lookup](../factory-events.md#recover-an-earlier-launch-input)
found the matching bytes at `46c5f4c68ce99cc65ae7ad93b8d60dc949d22f16` and verified the three
setup receipts. The earlier cut continues to show the gap.
A controller launch provides no evidence of model use.

The demonstration uses a private state directory. The walkthrough sets it for each follow-up
command in the kept worktree. A fresh demo plus Commons Text produced 136 events. Adding Jackson
Core 1825 with its launch handoff yielded 230. Both retained imports added zero on repeat, and
the offline turn and writer views stayed byte-for-byte identical to the original ones.

## From a registered claim to both checker jobs

The [claims view](../factory-events.md#follow-a-retained-merge-through-review) reads a successful
generation check before setup, individual collected attempts before review and the reviewed sides
afterward. The demo ran the ordinary plan check on a local copy with no handoff or review.
It counted the three recorded claims and observed six executions before importing the six judgments.
A disposable amendment test returned to earlier plan bytes and kept all three revision positions.

With early merge links enabled, Commons Text 770 adds 14 registration and admission facts,
eight more for one collected job and 65 more for the remaining workflow. Repeating it adds zero.
The original 199-event combined history kept every record unchanged when import added nine
missing observations.
All 17 admitted merge assessments still opened. The three refused memberships remained excluded.

Six retained reviews include a later caller target. Previously each formal result pointed only
to its earlier JVM job. All twelve sides now lead to both jobs, with five refuted, five established
and two unresolved. The six imports added 377 events, then zero in reverse order. The offline
claims report matched without Git. No new proof was attempted.

The first recorded stop on the Jackson Core 1772 fix was the missing JDK 21 implementation of
`Preconditions.outOfBoundsCheckFromIndexSize`. The Guava 8921 parent stopped at the JDK 17
three-argument `Class.forName`. Retry each only after the checker supports the corresponding
operation faithfully or the registered scope justifies a replacement. The JVM results remain separate.

## A review of two caller histories

The [pair walkthrough](../factory-events.md#check-a-pair-of-caller-histories) follows
Avro 3726 from its reviewed prediction to both original JVM observations. Import added
41 events and then zero. Across 124 retained reviews, the reader recovered 608 judgments
about enumerated pairs. The reviewer established 602, refuted two and left four open.
Nineteen pairs cited a different job from the individual sides. The combined journal
held 5,410 events. Reverse import added zero. The claims and three merge assessments
matched offline with Git unavailable. In a separate older 134-event journal, reimport
preserved all originals and added 12 pairs and one new assessment.

These are historical results. No checker ran. The first blocker for Avro 3726 q4,
Jackson Core 1838 q4 and Jackson Databind 6462 q2 and q3 was a parent observation
that contradicted the registered prediction. Revisit only with evidence explaining
the difference and a justified registration or correction to the caller environment.

## Follow a reassessment to its original work

The [reassessment walkthrough](../factory-events.md#follow-a-claim-through-a-reassessment)
uses two Guava 8921 reviews. Both selected the same earlier JVM and caller jobs.
Only the later cold-start review also cited the new target and independent lookup.
Its established result left the earlier unresolved parent intact. The Tika 3543
assessment used the review at its selected commit even though the file had changed.

All 11 retained behavioral reassessments imported into a 569-event journal. The
72 judgments included 53 established and 19 open. Of 144 original side references,
104 cited finite observations, four cited native readbacks and 36 had no receipt.
Seven fresh jobs supplied 36 additional measurements. Every judgment traced to
both original sides offline. The claims and jobs reports matched their live views
without Git. Reverse import added zero. No proof ran.

Registration and import now use the same rule for assigning each claim to a subject.
An altered Tika registration moved the registry claim to the detector's subject and
updated the report to agree. Import refused it. In the combined 588-event journal,
the current and historical Tika reviews coexisted. Each of the three reassessed
claims still selected only the pinned edition.

Ten general questions lacked coverage beyond finite histories. Revisit them with
evidence covering the registered domains. Both Kafka 24425 assessments lacked
callback evidence for four questions. A new attempt needs notification ownership,
partition changes, exceptional retry state and the session generation of each
lease. The remaining open parent was Guava 8921's earlier class lookup described
above. Separate protocol models and inspections outside the recorded claim
judgment still require opening the retained review.

## Follow the original job through reuse

The [reuse example](../factory-events.md#find-who-made-a-measurement) imported three
JUnit 6261 assessments in both orders. Each journal contained two executions and
90 reviewed sides. All 60 sides of the two retained reviews reached only the first
job. The current review reached the second. Reverse reimport added zero. The original
schedule checks for T6.8 and T6.15 on both sides stopped at the unmodeled native
effect of `MethodHandle.linkToSpecial`. Revisit them with a validated model of that
effect. The adapter only checked existing records.

In Commons Collections 701, 12 worker rows used one earlier JVM measurement.
Q7 and Q8 were withheld because setup lacked a passed `attached-test-jar` task or
a valid mapping. A new attempt needs that readiness evidence. The four decisions
now link to the selected job. With the two withheld Tika 3543 sides, reimporting
an older journal preserved 111 records and added seven links, then zero.
Tika required JDK 17.0.10+7 and had 17.0.21+9. Retry when the exact registered
checker environment is prepared.
The finite reader agreed with all 3,151 cited sides across 244 retained reviews.
The paired and reassessment checks still found 608 pairs and 72 reassessments.

The [job view](../factory-events.md#inspect-every-input-to-a-finite-claim) also
follows that reuse in either direction. Importing the consuming job first
recorded its source receipt. The original worker rows arrived later. At all
three cutoffs, including the final review, only the consuming job acquired
judgments. The four aggregate sides matched the selector order and control
in the claims view.

The [finite claim example](../factory-events.md#inspect-every-input-to-a-finite-claim)
follows both selectors for Commons Collections 701 and all 256 for Commons Codec
434, plus each control. Previously the review trace named only the aggregate
worker row. The four new events linked the original 1,686 records without
replacing any. A second import added zero. A substituted control receipt
from another job was refused even though that job reported the same outcome.

## From review intake to an accepted file

The [submissions view](../factory-events.md#follow-a-submission) follows the writer's
first durable request through admission. The demo previously assigned inputs by label
after the work finished. It now observes all four requests before admission. The count
check is a declared input. The two landed receipts come from the writer's acknowledgment
and the existing collector history. The satisfied request at the same revision has none.
Only the review submission leads to the accepted review. Reopening the earlier snapshot
also showed both receipts through the later observations. Reimporting its scan added zero.

The [review walkthrough](../factory-events.md#follow-the-accepted-review) runs the ordinary
review intake, input freeze, preparation and acceptance handlers on retained Commons IO 879
outputs. A new local review differs in bytes from the historical report. Its accepted digest
selects exactly six reviewed sides. Review intake settled both notifications. One requested
the review and the other was covered. Only the request became an input to `PrepareReview`.

The new demonstration recorded 68 events and added zero on repeat import. The local commit
service still uses Git plumbing and a fixture evaluator. A missing delivery acknowledgment
leaves a gap in an imported command. Import preserves that original selection on retries.

## From assessment to local delivery

The [release view](../factory-events.md#check-what-reached-a-destination) follows the precise
finding proposal revision into the guard's independent disclosure decision. The demonstration
reopened the guard after signing ended and reimported the same receipts without adding events.
The selected summary matched the delivered manifest. A second item remained pending.
Five earlier histories still showed their declared links. A synthetic check distinguished a
partial delivery from the full output, retained both after a later hold and rejected an
altered selection and an invalid authorization signature.

An isolated guard also delivered from its empty initial selection, after projection and
after a simulated checkpoint. The last two deliveries matched the same selected version.
Reopening the guard added zero to the 16 observations. No remote was used.

The combined walkthrough recorded 199 application events after adding Commons Text 770,
the word-count reaction and Jackson Core 1693 to the local demo. Repeating the imports
added zero. With Git unavailable, the earlier turn, admission, release and writer progress
reports stayed identical. The word-count reaction completed once across two calls.

## Timing evidence and an estimate

The [cost walkthrough](../factory-events.md#inspect-a-test-cost-estimate) now uses a real
unittest of the registered claim list in place of an empty cost fixture. Redelivery
kept one measurement. Its local estimate followed the outstanding projection request
without clearing it. The full demo recorded 71 application events and added zero on
reimport. Two estimates of this checkout each matched the inventory byte for byte.
The two requests and results shared 29 timing observations. The offline and live
cost reports were byte-identical without Git on the replay path.
The large-input check preserved all 30,000 synthetic references in order across eight
groups. A separate CLI check recorded 4,097 timing fixtures and followed every one
from the saved estimate without reopening the source records.

## Evidence and limits

[Selecting a writer scan](../factory-events.md#import-other-sources) keeps an older
backfill from hiding a newer event or reopening completed deliveries. In an offline
check the 4,100-event scan still agreed with the local writer after importing a
2,000-event scan and another 4,100-event scan with all 14,576 deliveries pending.
The latter was a synthetic earlier state. Each remained independently readable by ID.
If only transient states differ the reader must still rely on arrival order.

The [writer importer](../factory-events.md#import-other-sources) previously exceeded the
1 MiB payload limit on a 2,000-event scan and the group limit on 4,100 events.
A disposable SQLite writer with 4,100 events and 14,576 deliveries now produced
17 delivery pages. Both scans imported twice with zero additions on each retry.
The offline status command agreed with the native consumer progress and viewer
invalidations with Git unavailable. A separate live refresh ran once. Changing one
delivery added one page and a new selection. A simulated interruption between
writes left the previous progress view intact. The importer still holds the
source scan in memory.

In the [session walkthrough](../../engine/cli/README.md#reopen-a-session), `itl why HEAD --file expected.txt`
can lead to a first link. The adoption check found both steps that had matching outputs
after the working file changed. The unrelated session, a later step and a withdrawn
assertion stayed out of the suggestions. Looking up the file left the journal head unchanged.
The lookup uses local Git. The saved snapshot still shows confirmed links on its own.

The first integration test run caught an unrecognized runner fingerprint. The new fingerprint covers the optional observer in the submission commands. The admission and timeout code and the workload implementations stayed unchanged. The rerun passed all 3,212 tests in 192 selected suites. Tests also exercise unconfirmed intake, inline prompt exclusion, outstanding deliveries before later completions and an open side awaiting evidence.

A nested payload accepted at the JSON depth limit once made its entire pack unreadable. The reader now decodes each entry separately and reopened the failing history unchanged. Tests cover that boundary and reject wide Python integers before a handler sees them. A focused traversal excludes siblings even when they share an input or contribute to the same downstream view.

One local timing check appended 256 small events into a fresh store three times with each debug binary. Median wall time fell from 1.152 seconds with 256 payload files to 0.061 seconds with one. Retries in reverse order added nothing. Each pack is checked against its commitment on read. This measures one local command and filesystem. Every process still verifies the journal. Long-lived services, large imports and independent worktrees need separate capacity planning.

The ordinary scheduler, Java reviewer and release guard keep their authority. The integration uses a fixture provider, a disposable queue and Git admission fixture, a private worker, historical proof outputs and an ephemeral local destination. The observer can miss a submission if interrupted after publication. The projection can be rebuilt from recorded facts. Recovery of an unknown external outcome still belongs to the effect owner. There was no operational queue migration, provider call, upstream filing or release.
