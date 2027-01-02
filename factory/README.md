# factory

The one command for agents in this repository. It answers questions about briefs, runs, jobs and commits, and does the everyday work.

```sh
python3 factory                    # commands and groups by what they do
python3 factory --full             # include every command in each group
python3 factory now                # what is running, what waits, and what needs somebody
python3 factory job show ID        # one job
python3 factory finding show 92    # opens VF-092, including after it closes
python3 factory change explain PATH  # where new work belongs
python3 factory change callers PATH  # who still uses an entry point
python3 factory guide PATH --interface  # supported calls and their owning guide
python3 factory scripts              # named checks and parallel groups
python3 factory scripts run quick    # tests and replays since local origin/develop
python3 factory tools lint           # check lint tools for drift
python3 factory tools plugin         # compare plugin requirements, pins and local tools
python3 factory tools plugin harness.codex --operation plan --pins-only
python3 factory tools sync lint testing --dry-run  # preview both groups together
python3 factory tools upgrade --help  # preview a release and its readiness request
python3 factory tools rollback --help # preview a previous pin
python3 factory tools show rustc     # local version, development pin and installer
python3 factory lint --changed       # Ruff, TOML and affected Cargo workspaces
python3 factory change check         # what would stop a commit
python3 factory change commit -m "Summary line" -m "What changed, why, and how it was verified."
python3 factory job show --help    # one command explained
```

Type it from the top of a checkout. Every workspace runs its own version. The CLI uses the standard library.
See [script targets](scripts.md) for the parallel checkpoint checks and the separate publication step.
`change check` includes Ruff for changed Python files and Clippy for changed Rust sources.
See [development tools and source lint](lint.md) for the other linters and the root
[toolchain manifest](../toolchains.toml).

`python3 factory now --json` includes the queue, runs, open jobs, runner, drain, source requests, latest change, results held for a person,
what could be told to other projects, what is wrong with the daily backup, which decisions could not save what they looked at, and the last pass of the [dark run](#the-dark-run).
A stopped run that also appears in the queue asks for help once in the text answer.
Use `python3 llm-dlc/tools/sync.py writer upcoming` for the integration service's private forecast and its freshness.

For one `factory now` report, workspaces with the same Git tree for `verification/jobs` share a file listing.
Once every job path in the first tree has supplied a job, only added paths can supply another.
Git lists those additions in batches. An incomplete first tree or uncertain diff falls back to full listings.
The report checks each head in order for the source commit, any brief landings and any unreadable jobs.
It checks full commit IDs in batches and uses the same snapshot of result locations for job dependencies.
Collected jobs retain their place in the successor chain so a later pass can still clear an open failure.
The report reads independent health, backup and upstream information while it evaluates jobs.
It checks waiting holds after the job read and revisits upstream results if disclosure changed.
The runner, keeper and dark comparisons continue to read their own inputs.

`python3 factory change show REVISION` reads the same Git history as the writer. For a commit on the writer line,
an unreadable or missing follow-up ledger returns 3. Only a successful lookup can report no follow-up work.
Agent sessions see the same follow-up scope as `pairs finish`. The operator view retains all
deliveries, including the integration service's background statistics and any failures there.

[Compare native archive objects and the two release origins](session-store-parity.md) in a disposable fixture.

For an offline [session-log comparison](session-parity.md), supply frozen inventories and an independent release plan.
The baseline works before the receiving store exists.
To look up a commit or rebuild approved pages from a private copy, follow
[Read a pinned session history offline](session-readers.md).
[Rehearse a session release and withdrawal on disposable stores](session-release.md).
[Rehearse session migration, recovery and rollback](session-cutover.md) before considering any ownership change.

Use `python3 factory redaction list` for waiting and kept holds, or add `--all` for cleared decisions.
`python3 factory redaction show H7` explains one number, including sessions another hold still covers.
`python3 factory redaction impact` compares the writer line with local tracking refs and saves counts.
Use `--rev REV` for one Git revision without replacing those counts. In a protected rehearsal only `public`
or its exact authorized revision is available. Impact returns 1 for a hold in range and 3 for an unavailable
comparison. [Check the range before a push](../llm-dlc/finding-confirmation.md#before-the-next-push).

For a local inventory run `python3 llm-dlc/tools/sync.py review refresh` in the workspace of interest.
The user runs the first refresh. `python3 factory redaction list --all --state masked` includes reviewed
markers. Filter the inventory with `--kind`, `--state`, `--due` and `--limit`. Holds stay visible.
`python3 factory redaction show R12` also accepts a unique marker ID. It reports the last observation,
policy at refresh and known delivery separately. [Scope and recovery](../llm-dlc/loops/itl-redaction-implementation-brief-results.md).

For personal review reminders use `python3 llm-dlc/tools/sync.py review snooze R12 R31 --until 2027-01-08`
with a future UTC date. The same command accepts `seen R12`, `reopen R12` and `undo A17`. Inspect the whole
preview before confirming. The action number opens a way back even after a restart. `retry A17` checks a
receipt without repeating the action. A stale item stops the group. Errors and holds stay visible.
An older workspace's unchecked warnings have a separate count. Find them with `list --all --state check`.
Hold decisions have their own [private preview and history](../llm-dlc/finding-confirmation.md#before-the-next-push).

For evidence about who ran a commit command, use [`itl why REV --origins`](../engine/cli/README.md#find-the-command-that-made-a-commit).
The writer asks the installed `itl events origin` once, before preparing the selected files. This can flush one batch of
queued hook events through the caller's own tool start. If the command is unavailable, too old or takes more than two
seconds, the commit proceeds with a gap. A lookup never retries the operation. Older receipts and existing recording
preferences remain in force. A managed Codex command can identify its live attempt in the launch checkout
through its selection, delivery and thread binding. Workspace landings record which incoming commit and
resolutions were selected, including when the writer had to make a merge.

After releasing the writer lock, [the landing relay](../build/landing/landing_relay.py) copies one page of declared
landing facts into an existing shared journal with the matching [kinds](../.itl/events/landings.toml).
It leaves setup to the operator. Each event uses `landing-record/` followed by its Git record ID.
The same guarded request updates `feed/landing-record/v1`. Maintenance retries interrupted pages and
advances longer backlogs. Each pass takes up to 64 records, 4 MiB of bodies and two seconds of command time.
No delivery requests follow from these copies. Process metadata, operation receipts and integration details
stay private to the writer. `ITL_LANDING_RELAY=off` disables this relay in that process.
[The v2 reader](../engine/cli/README.md#pin-and-replay-a-commit-report) can read the writer directly
even when the relay has stopped. The dark journal stays separate.

## Recorded job actions

Use the [operational store](../build/observability/README.md) to see recorded problems and the observations each clear resolved.
Run `python3 factory store status` to check coverage. After an explicit `store init` and `store ingest`,
`python3 factory store actions --open` lists outstanding observations. `store changes --follow` streams their history.
`python3 factory store result JOB --history` shows the canonical job and receipt at each admission that changed them.
Use `store compare` to check the saved cut and `store rebuild` for a verified replacement or an action-only store upgrade.
For [local job observations](../build/observability/README.md#open-jobs-in-this-checkout), add `--local` to `store ingest`,
then ask `python3 factory store open` or `python3 factory store open JOB`. Check the observation time before using it.
The store has no role in admission or scheduling. Use `job show` for live work in progress.

To try the [briefing preview](../build/observability/README.md#compare-the-factory-briefing), run
`python3 factory store ingest --briefing`, then `python3 factory store compare --briefing`.
`python3 factory store now` requires a verified observation. The ordinary `python3 factory now`
continues to read its live providers and does not depend on the store.

## Interactive pairs

The [planning selection rehearsal](planning-selection.md) separates an operator's
reviewed transfer from desk acceptance, execution copies and dispatch. Its receipts,
inventory and verifier work only in a disposable journal.
The [joint dispatch rehearsal](planning-dispatch.md) follows those same receipts
through lists, signatures, offers, participant reads, joins and campaign allocation.
It has no installed reader or real delivery route.

The [campaign membership fixture](campaigns.md) reserves invented teams across
rounds in a disposable ITL journal and gives a campaign [a private head](campaigns.md#work-on-a-private-head)
in a disposable repository. It includes the common queue, sender and writer example for isolated tests.

[The campaign rehearsal](../build/orchestration/campaigns/campaign_rehearsal/README.md) has the scenarios, the small repositories and the judge
for several pairs that return one reviewed change. No scenario has run and nothing in it is live.

Use [the synthetic briefing rehearsal](pair-briefing.md) to maintain invented
advisor records and read their projection with `python3 factory pairs briefing`.
This terminal exercise is separate from the live board and grants no new access.

The [optional pairs observation](../build/observability/README.md#observe-pairs) has a separate access policy.
`python3 factory store pairs` checks a published version without running the desk.

After [operator approval](../build/observability/pairs.md#before-any-live-use), the optional
[user service template](../build/orchestration/pairs/itl-pairs@.service) can supervise the sole follower and
the listener separately. Install the template and its [launcher](../build/orchestration/pairs/pairs_unit.py)
from one landed revision, and replace the launcher by [these steps](../build/observability/pairs.md#replace-the-installed-launcher). The launcher runs from `~/.local/lib/itl/pairs_unit.py`, reads
code from the writer line and leaves data and permission checks with the integrated checkout.
Use `systemctl --user status itl-pairs@follower.service itl-pairs@listener.service` to check
both processes. Substitute `start` or `stop` for `status` to control them. Stop any previous
ingester first and preserve its declared sources. A code change can cause a restart while
the checkout catches up. A restart grants no access. Only a new observation refreshes the board.
See [refusal and recovery](../build/observability/pairs.md#check-refuse-and-recover) for a board check.

Run `python3 factory pairs` to see interactive assignments and `python3 factory pairs --help` to list the group’s commands. The [pairs skill and commands](pairs.md) coordinate reviews, deliver advice at a recipient’s stopping point and keep one jj workspace per agent across domains.

Use [`python3 factory pairs updates`](pairs.md#check-the-current-work-update) for one message per open editor round. Add an exact seat name to check that assignment and optionally wait for a change.

For your own assignment use [`python3 factory pairs mailbox`](mailbox.md)
on join, return and at real breaks. Signed work stays with the direct installed reader.

Use [`python3 factory pairs desk`](pairs.md#read-the-advisors-overview) for outstanding checks, reported review coverage, writer evidence and each participant’s cleanup. It reads metadata without joining a round or delivering advice.

The [collector of outstanding revisions](watcher-collector.md) lists what pairs have handed over and the line doesn't have. It is switched off and has only seen invented pairs.

The [ordinary watcher gate](watcher-gates.md) is an isolated exercise for one reviewed revision.
It has no live reader or effect on the writer.

## What every command keeps to

- **A short answer shows up to 15 lines** followed by any continuation notice and suggested command. `--full` prints all lines and `--json` gives the data. Guide sections, findings and answers passed through from older tools are shown in full.
- **It names the next useful command** where there is one.
- **The exit code always means the same:**

| Code | Meaning |
|---:|---|
| 0 | Answered, or done |
| 1 | The answer is no, or it failed |
| 2 | The command doesn't know these words |
| 3 | Not now: something else has to happen first |
| 4 | Only a person may do this |
| 130 | Ctrl-C ended a command that keeps answering |

- **What only a person may do is listed, with the line to type, and never run from here.** The tools behind those lines check for a person themselves.
- **The call log** in `~/.local/state/in-the-loop/factory/` records the command name, client, duration, exit code and answer length. It omits arguments and answers. Help, unknown commands and the store group skip this log so a cold check creates nothing.

The older commands keep working. `python3 factory COMMAND --help` says which ones a command answers for.
When a command runs an older tool, its full output goes to a separate local file under `~/.cache/in-the-loop/factory/`.
This output can include arguments and answers. The cache keeps the latest 200 logs before each call and protects active logs until they are read.
The two directories follow `XDG_STATE_HOME` and `XDG_CACHE_HOME` when set.

Keep the receipt from `python3 factory change commit --json`. A prepared revision still awaits admission.
If the workspace cannot refresh or list the remaining edits, the receipt includes `left: null` and a
`leftProblem` explanation. Inspect the workspace before continuing. If a command ends without a
readable receipt, check the writer's history before retrying.

`python3 factory test run` and `python3 factory change check` stop the quick tests before launch if lost or damaged
timings could expand the selection. The answer estimates how many known methods lack usable timings in the affected
Python files. The first two `Timing gap` lines show affected methods or incomplete discovery.
Use the original log, `--full` or the `quickStop` lines in `--json` (`tests.quickStop` for
`change check`) for the rest. No draw or filter count exists at that point.
Follow the [isolated recovery and preview steps](../lib/README.md#how-changed-tests-are-selected)
with an already permitted timing file. If none is available, report the block and ask for direction.

For a declared pair, use `python3 factory test strategy slow-test-restructure --full` to
find the case ID and the dependency each fixture replaces. Preview from the repository root.

```sh
python3 factory test run --case slow-test-restructure/submission-dates --mode both --dry-run
python3 factory test run --strategy slow-test-restructure --mode fixture --dry-run --full
```

Choose `fixture`, `real` or `both`. Omit `--dry-run` to execute within the assignment.
A focused run starts only those methods. A missing or skipped member fails the request.
A preview warns if the agent limit would stop the launch. For a single case, guards linked
to the same defect in other cases are shown as deferred. A failed run keeps its ID and
member outcomes in the short answer. Use `--full` or its saved log for the traceback.
See [focused checks](../lib/README.md#run-a-fixture-or-its-real-check) for coverage and
the `fixtureSelection` field of `--json`. Keep the changed check and its replays.

An unresolved comparison of a slow method also stops the quick run. Check the file and parent or `--from`
revision named in the answer, then repeat the [same preview](../lib/README.md#how-changed-tests-are-selected).

Quick-only assignments require `--quick-only` for the [preview](../lib/README.md#how-changed-tests-are-selected) and launch. Use
`python3 factory test run FILE --quick-only` or `python3 factory change check --from BASE --quick-only`
to check the actual Python selection before launch. An edit or draw can still retain a slow method.
A refusal stops the whole test workload. The short answer names up to three methods.
Use `--full` or `--json` on the original call for all of them. The JSON fields are
`quickStop` and `tests.quickStop` respectively. When the selector finished, the same answer includes
`refusedSelection` or `tests.refusedSelection`. Check its request, ordered draw and filter counts.
A drawn tier skip can appear beside the conflict. A missing draw is unknown. An empty list means the
selector drew nothing. No tests or bundled replays ran. Read the saved log named in a shortened refusal
before it rotates. Never rerun for the missing names. Add `--no-slow-exceptions` alongside
`--quick-only` at both steps if all slower methods are excluded. Independent checks keep their own results.

For a broad check, carry the same `--python-jobs N` from preview to either Factory command.
It limits concurrent Python test workers. Replays, Rust and the other checks have separate costs.
For an explicitly Python-only change or series include `--only python` at both steps.
The usual replay selection still applies. Check reached Rust targets separately within the assignment.
The short answer marks this restriction and `change check` leaves the commit hint out.
The JSON records explicit limits in `requestedPythonJobs` and `requestedOnly`
(under `tests` for `change check`), including on refusal. These are what you requested.

**Selected for remeasurement** lists the exact `file.py::Class.test_method` names drawn for this invocation.
Selection alone says nothing about execution. A case can skip, fail, pass on retry or never start.
The same names appear in `--json` under `selectedForRemeasurement` for `test run` and
`tests.selectedForRemeasurement` for `change check`. An empty list records no selections. A missing field
leaves the draw unknown. A preview or another invocation can draw different cases.

Use `python3 factory test` to list the test commands. To [follow first-attempt Python failures](../lib/README.md#recover-from-a-failed-check)
across two saved runs, use `python3 factory test failures ORIGINAL LATER`. It reads the exact cases and
retries, including failures that a passing file summary can hide. It never starts work or clears an investigation.
To [see what a second quick run added](../lib/README.md#recover-from-a-failed-check), also when everything passed, use
`python3 factory test added FIRST SECOND`. It reads every Python attempt of both runs.

For [session reader changes](../session-restructure.md#check-live-capture-evidence), run
`python3 factory test sessions s1-claude s1-codex` on the capture host. It compares the same local
redacted cuts and hook reports each time. It also checks a split read of each Claude cut
against a clean read. Preview another pair with `test sessions --rev REV`
and [save a new reference](../session-restructure.md#add-a-reference) with `test pin-session NAME REV`.
Run `python3 lib/tools/replay.py run session-tools` anywhere for the synthetic cases.

`python3 factory test add FILE ...` accepts repository-relative paths to Python test files and Rust files containing
tests in `lib` or `engine`. It updates the whole register from the working tree with `test_costs.py estimate --reuse`,
then tags only the files you named. The estimate can reuse cached analysis of unchanged files. It reads timings
and tier decisions afresh. To rebuild the register from scratch, run `python3 lib/tools/test_costs.py estimate`.
Check the diff after tagging. `python3 factory change check` runs the independent register lint for changed tests
and for Rust sources that can contain tests.

Before editing or adding a file, use `python3 factory change explain PATH` for
[deprecation and visibility rules](deprecation.md), including inherited rules and supported replacements.
Use `python3 factory change callers PATH --json` to plan a migration. The writer checks the final candidate.

`python3 factory test escapes PATH` includes this advice and finds [recorded defects](../llm-dlc/regressions/README.md), lessons,
guard selectors and gaps. Use an ID, VF or exact test selector instead of PATH, or `--search TEXT` for symptoms
and invariants. `--changed [--from REV]` reads the diff. `--patterns` flags two independent escapes with
the same invariant and missed check. Additional sightings count separately.
These views distinguish links that resolve from guards demonstrated against the original fault.
To [find a related failure in another component](../llm-dlc/regressions/README.md#find-a-related-failure),
try `python3 factory test escapes --changed --related "empty home runner"`.
Replace the words with a record ID or VF to use its metadata. Exact matches and follow-ups come first.
Suggestions never run guards or change which tests are selected.
Use `python3 factory test escapes --needs-work` to [reconcile open reports](../llm-dlc/regressions/README.md#reconcile-at-handoff).
`change check` shows the guard comparison beside the test verdict. If related records name guards
and the runner supplied no comparison, it says **Guard comparison missing**. An empty list with no
guards to check needs no warning. Link health alone cannot establish execution. Use `--full` for
the changed IDs and exceptions or `--json` for the per-selector results when supplied. A refused replay
keeps `refused` beside its record and selector. The [guard results](../lib/README.md#tests) also
distinguish missing evidence and a failed tree coverage check. These advisories preserve the check's exit code.
`python3 factory test strategy PATH` joins [reviewed claims](../llm-dlc/regressions/README.md#choose-a-strategy)
with saved cases, test sources and tiers. Use a path, behavior ID, VF or exact selector. Add `--full` to
see the remaining checks and unreviewed scope. `python3 factory test guards --run RUN_ID --escape VF-150` checks actual execution from one
private receipt. Use `--guard replay:setups:made-up/vf-150` to ask only about its saved case.
Missing or partial evidence returns 1 for the requested scope. This query starts no tests or jobs.
To compare several records with that run, use `python3 factory test compare ID ID --run RUN_ID --rev COMMIT`.
Give the exact `esc-` IDs. The [comparison](../llm-dlc/regressions/README.md#reconcile-at-handoff) shows
current obligations beside each guard's past demonstration and result in this run. It never closes a record.
To ask one run about Python tests that no record links, name them:
`python3 factory test named FILE.py::Class.test ... --run RUN_ID --rev COMMIT`. The test files here have to be those of the commit.
A test whose folder has [moved](../restructure.md#folder-map) since then is read at its earlier place. Give it either path. Its bytes, its tier and its
packages up to the folder that moved have to be the same, and it has to be registered once in that commit. `test guards` and `test handoff` do the same.
It uses the same checks as `test guards` and tells a first pass, a pass on retry, a failure, a skip and an absent case or
file apart. Anything else is `unknown` with what is missing, and only a first pass of every test returns 0. A test that passed
in an attempt in which another test of its file failed is `unknown` too. It is the evidence of somebody else's run and replaces no review.

With `--json`, `tree` belongs to the requested revision. `invocation` gives the receipt scope, tested and ending trees,
verification and coverage. Keep `uncreditedAttempts` separate from `attempts`. For example, a pass on a different,
uncovered tree still shows what happened there. A missing attempt keeps its `slot` if the receipt has a valid reference.
The run ID and slot identify the private attempt record without printing its path.

For a quick-only assignment check `invocation.quickRequest` against the saved preview and the
assignment. `policy` distinguishes `ordinary`, `quick-only` and `no-slow-exceptions`. The last
includes the check on all three automatic suites. Compare `scopeSha256` to catch a change of files
or targets even if the counts agree. Earlier requests can identify the policy without this digest.
Check `bases`, `only`, `rustTestFilter` and [timing inputs](../lib/README.md#how-changed-tests-are-selected)
separately. A missing or invalid request leaves the policy unknown even when the method passed.
Compare `invocation.pythonJobs` with the preview's Python worker limit. This value comes
from the run receipt and can be null, including for an empty selection. It says nothing
about actual concurrency or peak memory.

For [recorded quick choices](../lib/README.md#how-changed-tests-are-selected), read each method's `selection`.
`filtered` means the quick filter excluded it, even when the whole file disappeared. `drawn` means remeasurement.
`included` gives another reason, such as an edit or an unconditional file. `other tier` identifies a method
outside the quick profile. A recorded draw or filter still stands on its own for such a method. `unknown` names the gap.
`invocation.drawCount` counts the entire draw. A missing count leaves the draw unknown.
Check `invocation.drawGap` before relying on the order. If a name disagrees with an identifiable
method choice, the handoff withholds the ordered list. Each conflicting choice stays unknown.
Without an ordered list the registered choice can still identify a drawn method.
Selection establishes neither launch nor permission. Use the attempts for execution and the assignment for permission.

For a private handoff, set `run` to the 32 hex digits from a test run or change check and
`revision` to the Git commit being reviewed. One call reads the saved evidence without launching work.

```sh
python3 factory test handoff "$run" --rev "$revision" \
    --test build/checks/test_named_tests.py::Named.test_an_unrelated_registration_without_a_file_cannot_hide_a_named_attempt \
    --escape esc-0cee3c29961447d497b095b835ba5653
```

Give up to six run IDs before `--rev` in the order you want to see them. Repeats count once.
Both filters are optional and take lists of exact Python selectors or record IDs, up to 32 in total.
The first line repeats the request with the resolved commit. After initial failures the short report
shows requested methods and guards ahead of unrelated skips. Add `--full` for every exception,
attempt slot and filtered name or `--json` for the structured report. Exit 0 means the reader
produced the report. If the register is unreadable, named results stay unknown. The receipt can
still show the scope, trees and saved replays.

For a new quick run, `quickOmissions` in the test answer (`tests.quickOmissions` in a change check)
counts registrations and uncertain timing names after the draw. The handoff expands those groups into
selectors and gives the recorded draw in order. Duplicate registrations remain separate from other
ambiguous names. If the attachment is missing or inconsistent, the handoff returns
`quickOmissions: null`. Read `filterGap` for the reason. `recordedOmissionCounts` preserves
the receipt's category counts when present and valid. Counts alone identify no method.
Even a list with the right digest must agree with observed attempts and with the saved
per-method choices and tiers wherever the registration key still matches. An inconsistency
withholds the list, including a claim of zero names. A changed register cannot reclassify
an old name. The named reader uses the receipt and attempts independently of the list.
A legacy total counts timing names alone. Check guard links separately from distinct filtered guards. Use the
[named-test recipe](../verification/experiments/tokens-review-test-claims/README.md#check-one-claim)
for credit on one exact method.

Keep the numbered runs separate. Counts describe observations on the tested tree. Credit for a named
test requires the reader's evidence on the requested revision. A later pass leaves the initial failure
in the report. Several file runs cannot establish a series check. A missing selection stays unknown.
Recorded guard notices belong to that invocation. Use `--escape` to check current guard definitions
against the requested revision. Python counts exclude other targets. Replay exceptions identify the
zero-based entry and digest in the saved receipt. Check incomplete evidence before drawing conclusions.

`python3 factory change check` uses the same changed paths to show related lessons, open gaps and the quick
run ID. Broken [guard references](../llm-dlc/regressions/README.md#link-a-guard) fail the metadata check.
Ordinary replay differences and slower tests left out of the quick selection remain advisory.

`python3 factory test escapes VF-150` also shows the defect found after the worker's final handoff, its exact tests,
the original and fixed outcomes and the remaining field check. It asks the current lock reader about the
[saved pin](../replays/setups/made-up-vf-150.json) and both controls. Only a match returns zero here.
Missing `jsonschema` leaves this check unverified. Ordinary [replay](../lib/README.md#replays) differences still warn.

`python3 factory memory-limit` shows [the limit](../llm-dlc/operating-notes.md#the-kill-order-when-memory-runs-out)
at the last recorded start for each enrolled agent and checks the client's scope now. A Python program seen there
with the conversation's mark runs outside this particular limit. An empty check cannot prove that every launch got it.
The short answer flags incomplete checks above the rows. Use `--full` for each row.

In `--json`, `last` describes a recorded start. Read each agent's `withoutNow` together with `scopeCheck`.
Only a `complete` check can give zero. With `incomplete`, an entry could not be read and its owner is
unknown. A positive count is then a minimum. Without a visible match the count is `null`, as it is for
an `unreadable` scope or `noClient` (no check).

Only a person switches the limit on or off.
The part that runs at the start of a script is [python_limit_start.py](../build/orchestration/clients/python_limit_start.py), installed as a copy.
Try a change to it with `python3 -B -m factory.services.rehearse_python_limit`, which uses stand-ins and a home folder of its own.
An agent with the limit can measure its own scripts, and nobody else's: `python3 -m factory.services.python_limit_measure MINUTES`.

`python3 factory job wait ID ...` waits for admitted receipts for the exact jobs named.
`python3 factory job wait --batch NAME` waits for the batch to settle. Exit 0 can include blocked, invalid or
superseded rows and local results still awaiting collection. Check each job's status before using its outputs.

## What a decision looked at

The [session-cut rehearsal](session-events.md) has its own disposable journal and event kinds.
It can reconstruct a commit's exact pins without changing the landing comparison.
The [commit rehearsal](session-commits.md) binds these cuts outside Git and recovers the writer's outcome.
The [occurrence comparison](session-occurrences.md) checks retained cuts, children and silent ends.
The [session redaction rehearsal](session-redaction.md) checks how those cuts can share
record scans while keeping corrections, withdrawals and permissions separate.

The runner, the brief queue and the run loop keep what a decision rested on together with its answer, so that anyone can ask the same
question again later. A dark run of ITL is compared with these rows. **Nothing decides from them.** They are private to this machine:
one file a month, `itl-decisions-YYYY-MM.jsonl`, in `.jj/repo`, which every workspace shares. The daily backup includes them.

| Decision | Written by | Anything else about it |
|---|---|---|
| `jobs/start` | the runner, when the answer for a job is new. One row for the whole queue, with the commits that it was read from | `jobs/admission_look.py` decides again from the row |
| `keeper/act` | the keeper of jobs whenever it has something to do, refusals included, with the commits that it was read from | `replays/keeper` |
| `storage/release`, `storage/purge` | `pipeline.py storage` | |
| `sources/lists` | the runner, once for each version of the lists | the receipt names the version under `resolvedBy` |
| `queue/next`, `queue/wake` | each step of the queue, and each wake-up | holds, order and settings are in the queue's own log, in the same save |
| `runs/start`, `runs/early` | each start of an agent and of an early setup, refusals included | what stays in Git or in the writer's ledger is named by its ID |
| `runs/go-on`, `runs/command` | the watcher's verdicts, and `stop` and `cycles` | the report is in the run's private folder as `assessment-N.json`. A restart keeps the files of the leg before as `leg-N.*` |

What a job's output replaced is in the job's own result, under `collected.before`.

- **Keep the rule and its reading apart** when you change one of these: read first, decide from what was read, and save exactly that.
- **A row never stops or delays anything.** If one can't be saved, `python3 factory now` says so for two days.
- **Every runner test decides its passes again** from the rows (`Repo.close` in `verification/test_pipeline.py`): once with the runner's
  rules, and once as itl does it, which finds the queue itself (`build/observability/dark_jobs.py`). It fails when the runner looks at something
  new that the row lacks.

## Interface and dependencies

Factory owns [the command table](../build/commands/run.py). Give a command name and the inputs in its help.
Use `python3 factory change explain build/libs/headings.py` for the area's rules, or see [the command tests](test_run.py).
Python's standard library reads the declarations. Answers are text or `--json` with an exit code.
Check the command's kind and help before acting. Factory keeps [a record of the call](calls.py).

### Find a supported call

Use a checkout path or quote the command name. Start with any command's `--help`, `change explain PATH`
or `scripts TARGET`. Each points to the same lookup. These examples only read declarations.

```sh
python3 factory guide 'change explain' --interface
python3 factory guide build/libs/headings.py --interface
python3 factory guide llm-dlc/tools/doc_links.py --interface
python3 factory guide 'scripts guides' --interface
python3 factory guide projects/pelican-swarm-benchmark/runs/pelican_runs.py --interface --json
```

The [lookup](../build/commands/interfaces.py) uses command help, [script plans](scripts.md), the nearest maintained
README with an **Interface and dependencies** section, and literal Python `__all__` declarations in mapped
areas as well as `core/`, `projects/` and `planning/`. For Python modules up to 1 MB in those areas and the
legacy forwarder folders (`llm-dlc/tools/`, `engine/`, `loops/`), **About** quotes
the first line of the module's docstring. An old entry point such as `llm-dlc/tools/sync.py` or `engine/python/itl.py` names the
current file there. Ask about that path next. A computed export list stays unknown. Discovery never imports the subject.
Use the command name without arguments. For a named check use `scripts NAME` or `scripts run NAME`.
Direct file checks can also be found through the path in their [action](../build/checks/script_targets.py).

Only a [registered](../.itl/plugins.toml) component manifest or a Python module beside it named in its
public calls gets provider details. Project bindings come from the catalog. Availability and permission stay
unknown. No provider loads and no tool is probed. Use `--full` for longer answers and `--json` for declarations.
This describes the working files. Keep using `change explain PATH` for restrictions and
`change callers PATH` for observed uses and gaps. A name or an example in a guide grants no access.

## Add a command

The [runner](../build/commands/run.py), [loader](../build/commands/areas.py),
[words](../build/commands/words.py) and [call recorder](../build/commands/calls.py) live in
`build.commands`. The old imports in `factory` share those modules. Loading the package alone
registers no command, so the standalone dispatcher can select its own adapters.

Both `python3 factory` and `python3 build` use the [same entry point](../build/__main__.py).
Keep using `python3 factory` in examples and in recorded commands.
Import each new adapter in the [catalogue](../build/commands/catalog.py) and give it its place
in `ADAPTERS`. This keeps help in order even when someone imports a command early.

A command is a function in [build/commands](../build/commands/). Its name, its first line of text and its parameters are the help.

```python
@command("job show", replaces=["pipeline.py status ID"])
def show(job, *more):
    """State, reason and result of a job. With several, a line for each."""
```

- **Decide nothing here.** Load the area with `areas.load("pipeline")`, ask one function of it, and turn its data into lines with a function that tests can call. A tool that only prints is asked with `areas.tool`. Add its words to `test_older_tools.py`, which checks that the tool knows them.
- **Say what kind it is.** `ASK` changes nothing and is the default. `CHANGE`, `START` and `PERSON` are the others (`run.py`).
- **Refuse in words** with `Refused("why", next="job list")`. The next command is named without `python3 factory`, which `run.py` adds.
- **Load an area only inside the function,** so that `python3 factory --help` stays quick.
  For code in a package use its full name, as in `areas.load("factory.briefs.brief_queue")`.

## The areas behind the commands

Each area answers for one part of the work. **It may use the areas above it in this table, never one below.** So it can be read, tested and changed without the rest, and a program loads only what it needs.

The [area map](../build/libs/area_map.py) gives each folder its area. A folder below one of them has the same, except below the folders in `ALONE`.
Those wait for the moves of the split folders, or hold folders of several areas. There a new folder needs an entry of its own.

**Before you put Python code into a new folder, add the folder with its area to `FOLDERS` in the [area map](../build/libs/area_map.py), in the same commit.**
The check before every landing refuses a production file in a folder without an owner, and a change that takes the owner away from a file.
It covers the folders `factory/`, `build/`, `jobs/`, `lib/tools/`, `llm-dlc/tools/`, `planning/briefs/` and `planning/intake/`. A module placed directly in `llm-dlc/tools/`
gets its area by name in `AREAS`. Tests, test support, files in generated or hidden folders and files in other languages are not asked for an owner. Every other rule still holds for them.
To see it before a commit, run `python3 factory change check`.

`jobs/fixtures/` and `build/checks/fixtures/` hold test support and have no area. Production code may not use a module there.
The [border check](borders.py) reports every import, literal path and literal module name, also at the place where these files will move.
It can't see a path put together at run time, or a caller outside the sources it reads.

| Area | Answers for |
|---|---|
| base | Small helpers for everyone: who asks, refusals, the writer's names in Git, locks |
| publish | Session logs, redaction, the archive, releases |
| clients | Claude Code, Codex and Antigravity, plus [OpenCode and Pi offline workers and trials](../build/orchestration/clients/README.md) |
| landing | Commits and the line |
| jobs | Jobs, setup and the storage for proof data |
| proof | Plans, evidence, reviews and findings |
| briefs | Briefs, their order, and runs |
| tests | Choosing and running tests |
| viewer | The export to the viewer |
| recording | What is recorded for ITL |
| commands | These commands, the older ones and the maintenance service |

- **A folder here is an area:** `landing/` and `briefs/`. The clients are in [build/orchestration/clients](../build/orchestration/clients/README.md). The older command lines are in `older/`, which shrinks as
  `commands/` takes over, and the maintenance service, the [daily backup](../llm-dlc/operating-notes.md#the-daily-backup-of-itls-journals) and the [dark run](#the-dark-run) are in `services/`. Jobs are in `jobs/` and tests in `lib/tools/`.
- **`rules/` says what follows from what happened,** one file for each area. A rule is asked about an event with a reader for the
  files of a revision, and answers. It writes nothing. So the code that acts and the replays ask the same rule.
- **The other areas still lie in `llm-dlc/tools`:** publish, proof, viewer, recording and the older helpers of the base.
  The [area map](../build/libs/area_map.py) says which area each file there belongs to. Give a new one its area.
- **The old names keep working.** Where a guide, hook, job or pinned file still uses the name of a file that has moved, a short
  file under that name starts or imports the moved one. New code uses the new place: `from build.orchestration.clients import agent_client`.
  That works from the root of the checkout without any setup: the package itself knows where the older tools lie.
- **The tests are still in `llm-dlc/tools`,** as `test_NAME.py`. Many of them cover several areas.
- **A new link the wrong way fails `test_borders.py`.** Pass in what you need, or move a small helper to `build/libs/`. The links that were there before are listed at the end of `borders.py`. That list only gets shorter.
- **One question, one place.** What only a person may do asks `base/person.py`. An error meant for whoever asked is a `Problem` from `base/problem.py`, and every entry point prints it without a traceback.
- **A program that watches its own code** lists it: the job runner in `CODE_PARTS` (`jobs/pipeline.py`), the brief queue in `OWN_CODE` (`briefs/brief_queue.py`). Put a new folder on both lists, or they keep running old code. The maintenance service watches all of `factory/` already.
- **A check that walks through `llm-dlc/tools` or compares files there** has to look here too. A short file under an old name would pass such a check for the code that moved.
- **A copy of a few tools needs this folder too.** Tests that build a small checkout call `copies.bring`.
- **A new action gets a row in [actions.md](actions.md),** the list of everything that changes something here and of what `itl` records about it.
  `python3 factory parity show` counts it.

### Python and Rust boundaries

[Border tests](test_borders.py) run as a whole in the quick selection. For a focused check,
preview with `python3 lib/tools/test_costs.py run factory/test_borders.py --dry-run`, then run
the same command without `--dry-run`.

- The [Python reader](borders.py) walks production modules under the source roots in
  [the area map](../build/libs/area_map.py), including nested namespace packages and package initializers.
  A private package inherits the nearest named area. A new top-level area under `factory/` or
  `build/` needs an explicit owner. The check names unassigned modules and compares owners with
  the [pinned reader](../build/libs/deprecation.py). Bare imports under `lib/tools` and `jobs` keep the same
  names under `build/checks` and `build/jobs`. The check follows chains of declared forwarders
  to the final owner and rejects cycles and conflicting destinations. It skips generated directories,
  tests other than the test runner and archived verification data.
- The [direct caller check](../build/libs/operation_callers.py) looks inside those modules. Only
  `sync_commands.commit.run` calls `writer_commit.commit` in production. Both branches belong to
  that one caller. Only `hook_commit.run` calls `after_plain_commit`. `sync_commands.writer.submit`
  has five callers, which are both of those writer operations, `writer_workspace.land` and
  `land_candidate`, and the command's own `run`. Only `brief_intake._cli` calls
  `intake_delivery.apply` and `finish`. Their private steps also have named callers. Disposable
  exercises are listed by definition and operation, campaign admission among them while it runs only in
  its workshop. They cannot stand in for a missing production caller. A listed exercise whose file no longer
  makes the call is an error.
  A permitted import gives no other function permission to call an operation.

  Run `python3 -c 'from factory import borders; print(borders.callers())'` for the two lists.
  Errors include missing owners and unexpected direct calls through imports, aliases and old
  module names. Gaps include shadowed bindings, computed attributes on a known module and
  operations passed as values. The border test asks for review of either list. An old name that only
  hands out the real module through `sys.modules` is neither. Resuming an attempt and generated
  outputs reach `Authority.admit` without `submit`, and no check of names can see a method's callers. A module
  assigned directly is visible, but one passed through an argument, return value, default
  or container can escape detection. Re-exports, computed imports and runtime dispatch can
  also hide calls. The walk excludes `loops/`, `examples/tools/`, `engine/python/`,
  `projects/` and `verification/experiments/`. Keep the writer and intake checks at the point of action.
- The [Rust reader](rust_borders.py) expects one location for each workspace in the
  [layout table](../build/libs/layout.py). When moving the checker, remove `lib/Cargo.toml`.
  A second manifest stops the check even if it only lists the moved crate as a workspace member.
  A directory link at the old location adds no manifest of its own.
  It uses `cargo metadata --format-version 1 --no-deps --locked --offline` without compiling
  or running build scripts. Each call has 30 seconds. A launch failure, timeout or malformed
  response records a problem for that workspace and leaves the other check running.
  The reader checks member identities, local dependency directions,
  direct feature requests, default features and declared feature definitions. It includes renamed,
  optional, build, development and platform-specific dependencies. Keep the
  [minimal engine](../engine/guide.md) free of mandatory external packages.
  Review the boundary definitions when adding a member, a local dependency or a feature.
  This inspects declarations. A downstream build still needs to check the resolved graph.

Run `python3 lib/tools/replay.py run build-boundaries` for the [small decision cases](../replays/build-boundaries/)
without starting Cargo.

#### Rehearse the base move

Run `python3 factory/services/rehearse_move.py factory/base --rev REV --json` on a trusted local revision.
The [rehearsal](../build/commands/rehearse_move.py) creates two temporary source trees, keeps the rules at
`factory/deprecations/` and tries the proposed `build/libs/` package. On the moving commit, it exports that commit
and its first parent instead of generating a move. Both isolated checkers must refuse a private
import and accept the repair. The new checker must judge the change following the move too.
It compares the old and new module names in both orders, tries a public and a private import at admission,
and checks that both service lists include the two root entry points. An unrelated `build` package competes
with the local sources in fresh interpreters started from the tool paths or a [small test copy](copies.py).

The [pipeline fixture](../verification/test_pipeline.py) copies only the base helpers.
At `db896971bf74` the priority hold command failed there because the forwards had no targets.
Use `copies.base_sources` to carry their package without copying adjacent build outputs.

Import checks alone miss readers of source bytes. At the first handoff, editing either implementation
behind a forward at `18a45ff7eceb` left the [snapshot resume digest](../llm-dlc/tools/viewer_snapshot/snapshot_inventory.py)
unchanged. The [snapshot check](../llm-dlc/tools/test_viewer_snapshot.py) varies each reader in memory
while keeping its forward unchanged. At `db896971bf74` each edit changed the digest and the
unchanged control kept it.
The [tests](test_build_bootstrap.py) also exercise an occupied destination and missing or linked files.

Exit 1 reports a failed check. Exit 2 means the rehearsal could not finish. Inspect `byHand` even on success.
This rehearsal starts no live service and exercises no installed program.

For every folder under `factory/` the rehearsal also asks the [readers around the Pairs services](../build/commands/rehearse_engine_host.py)
with the moved code. The loader has to copy the package whole, an edit or a missing part has to restart the follower, the dispatcher
bundle has to start, and an offline worker has to find its files with nothing else in its folder. The [tests](test_service_places.py)
cover the same readers on small trees.

#### Rehearse one place of a split folder

Run `python3 factory/services/rehearse_move.py factory/rules:build/landing/rules --rev REV` for the files that one place of a split
folder gets. The [table](../build/libs/layout.py) names them one by one. For a folder that moves whole give just its name.
`factory:PLACE` stands for the files that lie directly in `factory/`, without the folders below it.
Use the parent to try the move, or the moving commit to compare it with its parent.

An old name that forwards helps an import only. So for every folder under `factory/` the rehearsal also asks
[what an import doesn't show](../build/commands/rehearse_readers.py):

- whether the queue, the job runner, the writer service and the Pairs follower still watch the files they watched
- whether the lists that judge a changed path, such as those of a landing, say the same about the old and the new path
- whether `python3 -m OLD.NAME` and a start by the old path still start the module. A plain forward does nothing there and exits zero.
  A program that is started by its path alone also keeps its first line and its mode
- whether the recording check, the viewer's snapshot and a kept client plan find the code and the declarations
- whether the small checkouts of the tests get the moved code, and its programs as programs

It also names [who still takes a moved file by its old path](../build/commands/rehearse_consumers.py): a module that stays and reads a declaration
beside itself, and a command in a guide's shell block or a shell script that copies, compares or shows the file. Starting a Python file by its old
name is fine. Before the move this is work to do by hand. On the moving commit it has to be empty.

It names [who loads a moved module by its file](../build/commands/rehearse_loaders.py), with `spec_from_file_location`, `SourceFileLoader`,
`run_path` or `exec` of its text. The old name leads an import and a start to the real module, but such a caller keeps the small file with
the old name. Afterwards it has to take the module from `sys.modules`, look up the new place with `forward`, or name the new place.
The question works out a path from its parts within one file. It doesn't see a path that comes from the environment or from another file,
and lists those places. Tests, records and finished experiments are left out.

It names every [test strategy](../llm-dlc/regressions/README.md#choose-a-strategy) that gives a rule or a test in a moved file by its
old path. The checker of the line judges a landing, and it doesn't know the new place yet. A record of a defect keeps the path it had. If it
names a moved test, the line needs the new place in its tables before the test moves. Before a handoff also read the full answer of
`python3 factory change preview REV --json`. Its `guardAdvice` is the verdict of the line's checker.

It lists the tests that have a moved file or module as text, as `known["factory.bundle"]` does. No import leads such a name to the new
place. Some tests try an old path on purpose, so look at each. The quick rule leaves some of these files out. Name them in the handoff.

It compares the text in quotes of every moved module too. A module can write such a text somewhere or run it in another program,
as the [bundle list](dispatch_bundle.py) of the dispatcher does. Only the names of moved files may change in it. A trial move stops at
anything else. On the moving commit the rehearsal names the file and the line, because a person can have changed it on purpose.

It doesn't read programs installed outside the checkout, a command that copies a whole folder, or a path that is put together from parts.

It doesn't run the programs that use the moved files either. So run the quick tests of every tool in two disposable clones, one before
and one after the trial move, and compare them file by file. A test that reads a moved file as text by its old name can still pass,
because it finds the forward. Look for those separately.

#### Rehearse the moves to projects

Run `python3 factory/services/rehearse_move.py loops/pelican-swarm-benchmark --rev REV`, or the same with `loops/discovery`. The
[rehearsal](../build/commands/rehearse_projects.py) tries the move on a revision before it, and compares the moving commit with its parent or
`--before BASE`. It imports the old folder in both orders, compares commands, scripted decisions and source pins, and lets each layout
read a report that the other one saved. It calls no model and starts no test.

Run `python3 factory/services/rehearse_move.py projects/java-proof-workflow/workloads --rev REV` for the commit that moved the Java side of `jobs/`, with
`--before BASE` for a later one. The [rehearsal](../build/commands/rehearse_workloads.py) computes the key of every task of the committed setups on both sides.
They must agree, or a prepared task would be made again. It fetches nothing and submits no job.

Run `python3 factory/services/rehearse_move.py jobs --rev REV` for the commit that moved the runner to `build/jobs/`. This
[rehearsal](../build/commands/rehearse_runner.py) lets a stand-in runner live through the landing in a repository of its own, with made-up jobs, and takes the move back again.
It takes about a minute and touches no real queue, runner or store.

#### Rehearse the command move

Run `python3 factory/services/rehearse_move.py factory/commands --rev REV --json` with the prepared
parent or the actual move. In [disposable copies](../build/commands/rehearse_commands.py) each adapter
loads first in turn. Both launchers must keep the original help order, exit status and call records.
A stand-in supplies the same quick selection and replay result. A streaming command receives
an interrupt and, on a separate start, a kill signal. The standalone dispatcher keeps its own table.

#### Rehearse the rule move

Run `python3 factory/services/rehearse_move.py factory/deprecations --rev REV --json` with
the parent or the moving commit. The [comparison](../build/commands/rehearse_rules.py) checks that
[one rules folder](../build/checks/deprecations/) holds the same files and decisions. It uses
identical caller edits to compare findings, gaps and the number of callers checked. A second
copy must stop admission. Test the next public repair with both isolated checkers.

#### Rehearse the checks move

Run `python3 factory/services/rehearse_move.py lib/tools --rev REV`. It leaves a launcher under each old name, as the
[rules for the move](../restructure.md#one-name-for-each-build-module) ask, and starts real interpreters in the copies. Each old and new
spelling of a module is imported first once, beside another package called `build`. The help of every launcher must stay the same.
A program and its child each get one [recorder](../build/checks/test_uses/sitecustomize.py), and a stand-in for `itl` is asked once.
The [questions](../build/commands/rehearse_checks.py) start no test. So run one test through its preview after the real move.

At `00d7fa38974b` launcher help passed but five files failed twice in the integrated quick run.
The older layout tool imported the package instead of `example_build`, the guide check read below
`build/` instead of `lib/`, and three tests imported shared fixtures by bare names. Try the moved
tests as `build.checks.NAME` with the root and `lib/tools` on the import path. Use qualified imports
for test fixtures and check data paths separately.

At `c6300ce2e7b4`, the benchmark guests imported a forward without the process accounting helper.
The blind callers mount the same implementation bytes at the frozen guest path. New organic
exports include the forward and its target. Older inventories keep their own path lists.

For the moving commit the rehearsal compares its tree with the parent. The last line names files to check by hand. Then run `python3 lib/tools/test_costs.py estimate`. A test keeps its recorded times and exceptions under its new path.

#### Rehearse the planning moves

Three commands, one for each move. None of them moves anything in the checkout.

```sh
python3 factory/services/rehearse_move.py planning/briefs --rev REV
python3 factory/services/rehearse_move.py planning/intake --rev REV
python3 factory/services/rehearse_move.py briefs --rev REV
```

The first two move the files of `factory/briefs` that the [table](base/layout.py) sends there, each with the questions of any folder under
`factory/`. They end with what the moved code still uses of the queue and the clients. Give the moving commit itself to compare it with
its first parent.

The third tries the [cutover of the data](../build/commands/rehearse_planning.py) on a made-up checkout with made-up drafts. Give it the commit that
changes the watched inbox and the folder of new definitions. That commit and its first parent take turns as they would at the cutover and on the way back. It checks the
private drafts in Git, manual and automatic drafts, stale previews, one decision for each approved revision, and whether maintenance and the queue
restart in both directions. It stops before it overwrites a draft of the same name. Only the delivery's own commit is replaced, by a plain one. The
[tests](test_rehearse_planning.py) run the same steps in one process.

#### Rehearse the engine move

Run `python3 factory/services/rehearse_move.py engine --rev REV --json` from the
checkout containing the readers you want to exercise. Give it the pre-move revision
to try an unedited move or the moving commit itself to compare it with its first
parent. The [engine rehearsal](../build/commands/rehearse_engine.py) reads committed files.
It keeps ignored build and Python cache files at the old location in scratch.
It requires regular files for compatibility routes. A directory link cannot
replace a directory containing those outputs.

The result names the input revisions, the checks on each side and edits to inspect
by hand under the two engine paths. Exit 1 means at least one check failed.
Exit 2 means the rehearsal could not be completed. Compare the two Cargo workspace
descriptions after removing the location difference. Check the current test
runner's crate list against Cargo, the crate boundaries, lockfile, Python client
sources, paths visible to Git, literal Rust includes and sparse installation routes.
The downstream consumer uses offline Cargo metadata with default features disabled.
Its only dependencies should be `itl-engine` and `itl-sha`.

The [host's readers](../build/commands/rehearse_engine_host.py) are asked before and after the move as well, each in a fresh
process with the revision's own code. The old Python names must load the moved clients once, also for a caller without
the checkout on its import path. The Pairs services and the dispatcher bundle must carry the code, an edit of it must
restart the follower, and a worker must still be able to record. Before the moving commit exists the rehearsal writes
the old names itself. That commit should leave the same text. The full run takes seconds. It starts no service and
reads no store. To exercise the listener and follower on an invented journal, run
`python3 -m factory.test_pairs_viewer --capture` from a disposable checkout of the moved tree.

The workspace part is a source rehearsal. It neither compiles the selected code nor runs the release
fixture. It recognizes ordinary quoted includes in Rust source, checked against
the workspace and repository event declarations, and the current literal release
commands. Review generated paths, dynamic imports, public links and
the contents of any forwarders separately. [C1](../restructure.md#core) also needs
a scratch CLI build, a comparison with installed exports and a compiled downstream
consumer. Keep the installed programs in place.

#### Rechecking Cargo workspace selection

On `e9aa5b65a11e`, a simulated Cargo timeout or missing executable interrupted the suite.
The [regression tests](test_borders.py) failed in run `33c8f2fda8864934b1f96e043e021cf7`
and passed in `dcfe81ede4f440ab8c2ae9a7b9614a97`. Those tests also allowed a forwarding
workspace because they only ran Cargo from the new location.

To check that assumption, put the moved package in `projects/java-proof-workflow/jvmcontract`
and list it as the sole member of a workspace in `lib/Cargo.toml`. Run the offline metadata
command above from each directory. Cargo succeeds in the package and exits 101 in `lib/`
because the member lies outside the workspace root. The [move plan](../restructure.md#paths-with-continuing-obligations)
therefore leaves no manifest behind. The revised guard failed with the forwarding exception in
run `23d357cdb90342ef876fa97beb0cb134` and passed without it in `db9636c381534926a528f15e8f3767c5`.

#### Rechecking a nested move

When a package already has old launchers, compare all resolved import edges before and after a
simulated move. At `fa2586e74028`, moving `factory/landing` in a disposable copy dropped two
links from the graph. The flat names `commit_writer` and `writer_workspace` still pointed to
the previous package. The new [nested forwarding test](test_borders.py) reproduced the lost
edge in `4e0c30802eb14ef786e1756055d115af`. It passed in `8f60fb68d1434494b5e0247f81570e3b`
and the simulation preserved both links. This comparison checks static ownership only.

## The dark run

`itl` is meant to take over what the older side does after a landing. In the dark run it already decides which pages to make again,
which reviews to request and from which inputs, which request a landed review answers, which job results somebody has to look at, which
session logs the private archive has to have, and which number a new finding gets. **It records that and acts on nothing,** until a person
[hands work over](#handing-work-over).

`python3 factory dark show` says how often both sides agree, where they differ and what is still missing before `itl` may take over.
`python3 factory now` mentions the dark run only where it is set up, and asks for a person only if it stopped or if nobody has explained a difference.

- **Every minute** `itl-dark-run.timer` starts one pass of [`dark_run.py`](../build/observability/dark_run.py). It copies what is new in Git into a journal
  of its own, asks the rules in `rules/` about each landing and compares their answers with the ledger. A case whose files aren't
  complete yet waits, and is asked about again with the next landing that has something for it.
- **Every path through the rules was seen,** in a real case or a made-up one. `python3 lib/tools/replay.py break landings` changes the rules on
  purpose and lists what no case notices: page sizes, a lookup that is skipped, and words about rows of the job queue, which never land.
- **Requests for reviews** come from the same rule and files as on the older side, so they have the same names. A refused result is asked
  about again with whatever lands for its case next. The older side gives up on it after 20 tries.
- **If a difference is right, say why** with `python3 factory dark explain PART ID --why TEXT`. The reason goes into `replays/PART/known.json`,
  which has to be committed, and holds for exactly this difference.
- **What it does is compared too,** not only what it decides: the logs with those that the archive confirmed, and the numbers with those
  on the main line. Generated pages are left out until it's decided whether they stay in Git.
- **The rules run in a box** made by `bwrap`, with [`dark_box.py`](../build/observability/dark_box.py): no network, no other process, no home folder, no ledger. They can write to the journal and nowhere else.
- **It stops at what it doesn't know,** such as a new kind of entry or a rule that fails, and tries again with the next pass.
- **A live landing** happened after this journal started and got its decision within an hour, from landed code that includes
  the latest change to the rules. To count briefs, the comparison looks up the run and leg in the completed controller
  commands. Setup and domain work for one brief count once. A leg without a unique match adds no brief.
- **Give each test or rehearsal its own `XDG_STATE_HOME`.** The dark run records which checkout owns its folder in `repository`,
  beside the journal. That protects the journal even if the status file is lost.
- **Its journal can go at any time.** Delete `~/.local/state/in-the-loop/dark-run/journal`, and the next passes fill a new one from Git in
  about a minute. The live landings of condition 2 then count from zero again. The next pass does that by
  itself once `FORM` in `dark_box.py` was raised. That's needed if a rule says something new about landings that were already decided,
  or if a kind in `.itl/events` changed without a new version. Without it, the comparison shows the old answers as differences.
- **Switch it on** from the default checkout, and off with `systemctl --user disable --now itl-dark-run.timer`.

  ```sh
  cp build/observability/itl-dark-run.* ~/.config/systemd/user/ && systemctl --user daemon-reload
  systemctl --user enable --now itl-dark-run.timer
  ```

### The job queue

Jobs are a second part of the same pass ([`dark_queue.py`](../build/observability/dark_queue.py)). After each look that the runner had at its queue, `itl`
says which jobs start, on which commit and in which order, and where every other job stands. For the keeper of jobs it says which results
somebody has to collect, for which jobs a runner is needed, and which builds nobody makes yet. **It does nothing of that itself.**
`python3 factory dark show jobs` compares both with what the runner and the keeper did.

- **`itl` gets what they saw, and never what they made of it:** the commits, permits, limits, free memory and disk, results that lie on this
  machine, what the store of receipts said about a build. That's in the rows `jobs/start` and `keeper/act` [above](#what-a-decision-looked-at).
  The queue itself, its order and what each job waits for, `itl` finds in Git ([`dark_jobs.py`](../build/observability/dark_jobs.py)). The answers in a row
  stay outside the box.
- **A cancelled job can still have a claim.** The runner drops the job from its running list before releasing the claim.
  It saves the claim IDs it saw when scanning the queue. A job claimed at that scan stays out of that queue even if
  the worker releases it before the pass is saved. Only a later scan can put the cancelled job back.
- **The keeper can see results outside the queue.** A visible or retained Git head may hold a result even when no
  workspace supplying jobs has it. The keeper then skips the build check. It saves the job ID and the exact commit
  that held the result. The comparison checks each receipt separately. If one is missing, damaged, for another job
  or has an unknown status, the comparison skips just that receipt. The missing build check stays `unread`.
  Older looks still lack that evidence. Other jobs and later looks get no results from that commit by implication.
- **What came of a start is compared too.** `itl` follows each start to the end of its attempt, which it learns from the next look that the
  runner saves. So it knows at every look which jobs should be at work, and the runner's own list has to say the same. After a difference
  that list counts, so one cause shows up only once.
- **Folder, journal and count are its own,** in `~/.local/state/in-the-loop/dark-run-jobs`. So a change to the rules for jobs doesn't start the
  count for landings again, and trouble in one part doesn't stop the other. `FORM` in `dark_queue.py` does the same as in `dark_box.py`.
- **The rules that both sides share** are in `scheduling.py`, `brief_source.py`, `setup_permits.py` and `admission_look.py` in `jobs/`. A mistake there shows up
  on neither side, so made-up cases have to find it. A change there starts the live count again. How a job file is read and checked is
  shared as well, in `pipeline.py`, and doesn't start it again, since that file changes for many other reasons.
- **`unread`** means that nobody looked at something that decides. For example, `itl` has a job in its queue that the runner never asked about.
  That's a difference, and never an agreement.
- **A local readiness check** can overlap the resolver finishing. The keeper may still see its claim when it asks the store, even
  though the queue lists the result as finished. A local check that returned nothing waits for that resolver. A storage error that
  returned `waiting` without naming a resolver leaves a request to resolve. A missing or mismatched observation stays visible as
  `unread` on that look alone. It asks for no work.
- **Published runner notices** (`scheduling.json` from the local or another workspace's runner) are captured when the job view reads
  them, including absence, read errors and PIDs, without free-text reasons or paths. The shadow checks PID, job digest, source commit
  and runner code version independently before applying a notice. Missing or unavailable notice capture stays visible as `unread`
  (`runner-notices`) and never silently agrees.
- **A look whose commits are gone** can't be decided any more. It's counted as explained, and the next one goes on.
- **Looks are decided together,** at the latest ten minutes after the first of them, because reading the queue takes seconds. Until then
  they're shown as waiting. A batch reuses committed results only for consecutive looks at the same ordered revisions.
  It also keeps up to 8,192 parsed job files with at most 24 MiB of source JSON, keyed by Git blob ID. Each look checks
  types, eligibility, sources, priorities, claims, held results and runner notices again. If a listed blob cannot be read
  or its contents differ from its ID, the comparison stops before recording an answer. A malformed file can still
  give way to a valid version from a later commit.
- **The keeper saves only looks that found something to do.** Each saved look includes all proposals for that view. If the keeper missed a
  task and proposed nothing, the comparison can detect the omission only if the task is still due at a later saved look.
- **To see what a look rested on,** find its ID with `dark show jobs --json`. It's the SHA-256 of the row's line in `itl-decisions-YYYY-MM.jsonl`.

### Handing work over

Both sides decide what has to happen after a landing, and both look whether it has. Only one of them does it. A person can give two kinds of
work to `itl`: `uploads` of session logs to the private archive, and `numbers` for new findings.

```sh
python3 llm-dlc/tools/sync.py writer hand-over uploads --to itl
python3 llm-dlc/tools/sync.py writer hand-over --to older
```

- **`itl` gets work only while its dark run is ready:** no difference without an explanation, nothing still open, and enough live landings and
  briefs. The command says what is missing. That alone doesn't decide it: the user approves each area first.
- **The older side can always have it back,** also if `itl` or its journal is broken. The second line above does that for everything.
  Do it before you switch the dark run off, and after you restored the writer on a machine without one. Otherwise nobody does this work,
  and `python3 factory now` asks for a person.
- **Whoever takes over looks first** ([`effects.py`](../build/observability/effects.py)). So nothing is lost or done twice, and what a person has withdrawn
  isn't sent again.
- **The writer's control file in Git says who acts,** beside whether the writer is paused. While it is paused, nobody does. The change waits
  until nobody is in the middle of such work. A checkout from before 24 December 2026 drops the note when it pauses the writer. Then
  the older side does everything again.
- **What keeps failing holds nothing else up.** After the third try `python3 factory now` asks for a person.
- **Its journal says who did it.** A piece that `itl` never tried was already done when it looked.
- **It was practised** by [`test_hand_over.py`](test_hand_over.py) with the real writer on a stand-in repository: over, stopped right after an
  upload, back with work still open, and with a restored and a lost journal.
