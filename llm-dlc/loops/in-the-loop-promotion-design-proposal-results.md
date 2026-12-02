# Promoting an already verified commit: results

The run of [`in-the-loop-promotion-design-proposal.md`](in-the-loop-promotion-design-proposal.md), started
2026-12-02 in the workspace `foundation-domain-streams`. This page says where the work stands, what was decided on
the way and why, and what the pilot measured. Nothing here moved `main`, pushed a tag or promoted: those stay the
user's (decision 1 of the brief).

## Where the work stands

| Part of the brief | State | Where |
| --- | --- | --- |
| Increment 1: checkpoint reads every message and every placed path | done | `checkpoint.py` (`messages`, `placements`), jj change `tlryqlqv` |
| Increment 1: a push that outlived its command is finished by the next | done, for a checkpoint and a promotion | `checkpoint.finish_interrupted`, `promote.acknowledge`, `tlryqlqv` |
| Increment 1: `adopt-logs` and landing return a checked answer a digest | done | `sync.adoption`, `landing.adopt_logs`, `xnpoptut` |
| Increment 1: a log found by its digest whatever became of its workspace | done | `artifacts.Archive.seal_log`, `log_from_archive`, `sync.seal_logs`, `xnpoptut` |
| Increment 1 and decision 4: one transfer budget, public and private | done | `transfers.py`, `artifacts.py` (`Budgeted`, `_claim`, `settle`), `sync.py` (`served`, `R2Client.put`) |
| Decision 5: no agent runs it; cases reach the watcher | done | `transfers.py attention`, `jobs/pipeline.py status`, `queue_keeping.transfer_cases` |
| Increment 2: the release inventory beside today's receipt, in shadow | done: built, dual-written, and compared with both landed promotions and the live cut | `promotion.py`, `sync.py promote --inventory`, bindings from `checkpoint.py`, publications from `sync.py upload` |
| Decision 3: the detection cache keyed by digest | done: one store for the machine, behind the scan cache and in place of a checkpoint's verdict file; what `check` made of each unpublished log is a fact with its time | `detections.py`, `sync.ScanCache`, `checkpoint.Verdicts`, `promotion.record_decisions` |
| Decision 3: redaction items 2 to 4 written up as a finding | done, with what the allow list shows; not built | [VF-100](../../verification/findings.md) |
| Increment 3: the new writer, against a stand-in remote and storage | done and tested there; no real promotion made | `promotion.py` (`sync.py release --rev REV`), `test_promotion.py` |
| Increment 3: readers of both writers' records, and rendering from recorded facts | done | `promotion.latest`, `published_urls`, `sync.with_publications`, `sync.py release show`, `release render` |
| Specification (Promotions), `ARCHITECTURE.md`, `CLAUDE.md`, operating notes for the new meaning of `main` | done, in the commit of the writer | |

**What is the user's now.** The first promotion with the new writer (`python3 llm-dlc/tools/sync.py release --rev REV`,
after its `--dry-run`); the three redaction changes of [VF-100](../../verification/findings.md); a ruleset on the
remote that forbids updating or deleting `promotion-alpha/*`; and the made-up records a test left in the archive
(*What went wrong on the way*).

## What was decided on the way, and why

- **The scheduler is a host service started on demand, not a step of the runner's loop** (decision 5 left the
  choice to the run). Transfers are due when no job is: a commit seals a transcript and the logs it names. The
  runner's loop is the user's to rework and takes no new duty meanwhile (operating notes, *Decisions of the user*).
  And the bound itself needs no process at all: the slots are file locks, which the kernel gives back when a
  holder dies. So the budget is code inside every caller, and the private queue is worked by the spool's one
  uploader, which a capture starts and which now stays while transfers wait out a retry
  (`artifacts.py upload --drain --stay`). A run's watcher starts it again when transfers are due and none is at
  work (`transfers.py attention --kick`, from `queue_keeping`).
- **A redacted log is one archive object named by the digest its commits use.** The store's key then follows from
  the `LLM-Trace` line alone, so `(session, full digest) → snapshot` is a direct read with no listing and no
  index to keep. The cost is a whole snapshot a commit; reusing sealed segments, as the proposal sketches, is not
  built (see *Not built*).
- **Only a log that is not published yet is sealed.** The first version sealed every log a synced session's
  manifest named, and its first commit queued 2,178 logs that were already public (52 GB of log content, about
  8 GB as stored) for a private upload nobody needed, with eight workers at once; 22 of those puts ended in
  connection resets. That uploader was stopped, the rule narrowed (a log with a URL is served from there), and the
  backlog left to the budgeted uploader, since nothing in the archive is deleted by an agent and an unverified
  original of a frozen session would block a promotion. It is the pilot's first real workload (below).
- **`adopt-logs` asks the store last on a machine that seals.** The brief's order is local custody, durable
  storage, then other workspaces. Where this machine has an archive journal, a log its spool lacks was not sealed
  here, so asking the store for each would cost a request a log for every log from before 2026-12-02. The spool is
  asked first, then the workspaces, then the store; a machine with no journal asks the store before the
  workspaces. Every copy is checked against its name whichever place gave it.
- **A large request leaves one slot of each kind to small ones.** With two writes, one large object at a time is
  in flight and a receipt never waits behind it. This halves the bulk rate at the pilot's settings, on purpose:
  it is what "a fair share for custody and small receipts" costs with locks and no queue to reorder.

## The inventory in shadow

`python3 llm-dlc/tools/sync.py promote --inventory --of PROMOTION` builds the new inventory for the range a landed
promotion covered and compares it with the inventory that promotion sealed. Read on 2026-12-02, about 3.5 s each:

| Promotion | Commits | Jobs | Traces | Originals then | Differences not accounted for |
| --- | --- | --- | --- | --- | --- |
| `20261127T164334Z-cad5e5ac5380` (`be470ab3` → `cad5e5ac`) | 612 the same | 320 the same | 877 the same, none ambiguous at 12 digits | 2,930 the same | 0 |
| `20261202T095850Z-6ddcb7a51026` (`692c455f` → `6ddcb7a5`) | 816 the same | 710 the same | 1,088 the same (1,064 public, 24 withdrawn), dispositions equal | all the same | 0 |

What differs is named and explained: originals sealed for the same sessions and jobs *after* each promotion (1,561
for the first), among them the trace logs this run's first sealing queued, which were still uploading and so show
as open. Neither promotion had a legacy gap: no job without an original, and no trace line without a digest. Every
commit's binding is `inferred` for both, as no checkpoint recorded one before this run, and every public trace is
`claimed` from its manifest's URL, as no publication receipt was kept; the inventory says so member by member.

The live cut (`472c73da` → `develop` at `d718adf6`, 5 commits): 8 trace lines naming 6 snapshots, all pending
publication, 1,687 originals verified, no default run covering the tree.

## The detection store

`detections.py` keeps what a scan found by the digest of what was scanned, the exposure it was scanned for, the
rules and the version of this machine's literals, for every workspace of the machine. It changes no decision: the
reviewed findings and the allow list are applied when an answer is read, as they were. What it changes is how often
bytes are read:

- A checkpoint kept its verdicts under a key that included every decision, so each approval emptied it (918
  approvals in a month). On this line's four commits, a checkpoint's dry run read 511 blobs the first time and none
  the second; an acceptance, and its withdrawal, change the answer for the one blob that holds the value and read
  nothing (`test_checkpoint.py`).
- `check` keeps in `scan-cache.json` only the logs it used, and the file is shared, so a log another workspace
  scanned was scanned again. The store answers for it, and a longer log of a session is scanned on from the longest
  earlier one whichever workspace scanned that (`test_detections.py`).
- A change of the rules, or of the literal set, finds none of the earlier results: nothing has to be invalidated,
  and nothing stale can authorize a publication, since a publication reads the detection under the rules in use and
  the decisions in force when it happens.

What the rules and the decisions in force make of a log that is not public yet (`eligible`, `needs-a-person`,
`refused`) is recorded as a fact with its time when the log is sealed, and again by `check` only when the state
changes. `promotion.decision_lag` reads from them how long a sealed log waited for its first decision.

## What went wrong on the way

- **Made-up records in this machine's private archive, from tests run by hand.** The test runner switches capture
  off for every test (`ITL_ORIGINALS_OFF`); a test file run directly does not, and until this run that was safe,
  because the one thing `sync.py` sealed was a transcript in a client's own session store. The two things this run
  added had no such condition. Running `test_performance.py` by hand while working on it sealed two made-up trace
  logs (session `s1`, 318 and 530 bytes) and 24 batches of made-up publication facts (61 KB together) into the
  real archive, ordinary class, and the uploader has since verified them in the store. Nothing private is in them, and nothing an agent
  may delete: they are listed by `python3 llm-dlc/tools/artifacts.py list --kind release-facts` and
  `--session s1`, for the user to remove or leave. The cause is closed at the source: a session's logs are sealed
  only when its transcript is a client's own, release facts only from the machine's own state folder or into an
  archive the caller named, and `test_performance.py` switches capture off itself.
- **The first sealing queued every published log** (above, under the decisions): 2,178 logs, about 8 GB as
  stored, which the budgeted uploader has since worked off.

## What an independent review of the writer found

Before the second cycle built anything, a reviewer with no part in writing the writer read `promotion.py` and what it
calls, with the contract and nothing else: an agent of the same model, given the code and the question, and no
summary of what the author thought of it. It found no way to move `main` wrongly, write over a tag or write
`develop`. It found these, each confirmed against the code, fixed, and now a test (`test_promotion.py`, *what an
independent review of the writer found*):

| Finding | What would have happened | Now |
| --- | --- | --- |
| A log withheld by a person was published by a release | `review withhold`, `delegate withhold` and `mask` wrote `withdrawn` into the workspace's manifest and nowhere else. A promotion reads the commit, never a working copy, so until that manifest change was itself in the promoted commit, the log was `pending` and was uploaded. The earlier writer had the same gap since it began building in a workspace of its own | Withholding records a publication fact for the machine. A promotion also takes a `withdrawn` mark in any workspace's manifest as a withdrawal and records it. The uploader refuses a log on record as withdrawn, whichever command asks |
| `unpublish` with no reason was undone by the readers | Only a withdrawal with a reason was recorded. The fact of the upload stayed the latest, so every reader of the manifest got the URL back, `upload` and `release render` wrote it down again, the log was never sent again, and a later receipt counted a log that returns 404 | It records `unpublished`; the latest fact stands, and the log is open in the inventory until published again or withdrawn |
| A withdrawal landed from another machine lost to this machine's fact of the upload | The inventory asked the `public` fact before the manifest's `withdrawn`: the receipt omitted the withdrawal | A withdrawal anywhere on record stands over a publication |
| Readers trusted any local `promotion-alpha/*` tag | The tag was made in this repository before the push. A push that failed left it behind, and `release show` and `release render` read it as a promotion that never happened; on the superseded path this machine kept reading its own unpushed receipt; a tag on a commit that was never `main` made every log of its range read as public | The tag is an object with no name here until the remote holds it. A tag counts as a record only on `main` or an earlier commit of it, with a receipt for that commit, an id of the writer's form and a base that is an earlier commit |
| The originals check passed when the archive could not be asked | With no journal, or one that could not be opened, nothing was found unverified because nothing was asked; sealing the inventory then started a journal, and `main` moved with a receipt that said "none recorded" | It blocks: only an inventory that was read says a range owes nothing |
| A push intent outlived a push that failed | If `main` later reached the commit by another route, the next command sent the stale tag alone, with the old base | The intent is dropped when the remote is seen to have taken nothing |
| A landed promotion was never acknowledged if `main` moved on before the rerun | "nothing to promote", and its receipt was never written or sealed | Acknowledged from the remote's tag |
| A second command wrote over the state of one at work | The lock was taken after the state was read and saved | The lock comes first; a state file that is another promotion's is refused |
| The lease alone allows a sideways move | Nothing reached it, since every path checked ancestry first, but the push itself did not ask | The push refuses a base that is not an earlier commit of the head |
| The receipt said `passed: true` under `--skip-tests` | A reader of the JSON alone was told the tests passed | `passed` is false, with the reason |
| About 560 withdrawn logs would overflow the tag | The range would be blocked for good after its logs were already public | The bound is on the record apart from that list; the whole message may be 4 MiB |

One more came out of testing the fixes: every upload pass of the private archive left its workers' journal
connections to the collector, because each was opened for its own thread and the pass's close was refused and the
refusal passed over (`artifacts._fan`). They are closed now.

What the review did not change: a log with a finding nobody has decided on (`needs-a-person`) is still published
with a warning, as it was by the earlier writer. Making it wait is the fourth item of VF-100, and a person's to decide.

## The new writer

`python3 llm-dlc/tools/sync.py release --rev REV` moves `origin`'s `main` forward to exactly `REV` and creates the
annotated tag `promotion-alpha/<commit>` on it, in one atomic push with a lease on each ref. The tag's message says
in words that it is an alpha release tag and carries the receipt (`itl-release-receipt/v1`). It was run only
against a bare repository on disk, a folder for the CDN and a folder for the private store (`test_promotion.py`,
14 tests of the writer). What each acceptance case of the brief came to there:

| Case | What the test shows |
| --- | --- |
| A warmed cut from a clean checkout | Asked from a fresh workspace with none of the range's files, with the producer's copies deleted: 0 logs uploaded, 0 scanned, 0 adopted into a workspace, 0 manifests rewritten, 0 commits made, 0 merges, no promotions' workspace made. `main` is the commit of `develop` itself. |
| A cut whose logs are still to publish | Each log goes out once from the bytes at hand, and from the archive by its digest when its workspace is gone (store only, spool removed), with no scan when `check` had read it under the same rules. The manifest on disk is unchanged, and every reader of it sees the URL on record. |
| A change of rules with an upload queued | A log judged eligible under the earlier literal set is read again under the new one and refused; nothing reaches the CDN, no publication is recorded, `main` stays. |
| A withdrawn fixture | Listed in the receipt by session and digest, never uploaded, given no address by any reader, from the facts and from the tag alone. |
| Killed after the remote took the update | The next command writes the acknowledgment from what the remote holds: the same promotion id, no second push, no second tag. |
| A remote that took `main` without the tag | The same command sends the tag alone. |
| A competing promotion | A push prepared against the earlier `main` changes neither ref (both or neither). The command, run again, works the range out from where `main` is and promotes the rest; the other promotion's commits are not lost. |
| Another machine's promotion of the same commit | Its tag is the record and is left as it is; this promotion marks itself superseded and never writes that its own push went out. |
| A newer `develop` commit | `develop` is not written: it is where its own checkpoints left it. A commit that is not on `develop`, and a line `main` is not an ancestor of, are refused. |
| The gate | No covering run: the default run is made on the commit's tree, a failure leaves `main`, and a log published before the failure is not published again. `--skip-tests REASON` is in the tag's message in words. |
| A receipt that may not be public | One holding a made-up credential, or over 64 KiB, is refused before any tag exists, here or on the remote. |
| The earlier writer afterwards | `sync.py promote` still promotes on top of a commit the new writer made `main`, and sends nothing again for a log the new writer published. `release show` reads each record from where its writer left it. |
| Rollback | No test: it is an ordinary commit that reverts, checkpointed and promoted. The writer has nothing to undo: it made no commit and merged nothing. |

On the real repository only the read-only parts ran. The dry run of the live cut (`472c73da` → `d718adf6`, 5
commits, 8 trace lines naming 6 snapshots) took 8 s, wrote nothing, and listed no blocker: 6 logs to publish, every
original verified, no default run covering the tree yet. `sync.py release show` reads the record of the real `main`
from the earlier writer's summary in its tree (promotion `20261202T095850Z`, 816 commits).

**Against the earlier writer.** No promotion was made with the new one, so there is no measured cut on the real
remote to set beside these. What the earlier writer's two receipts record, apart from the test run:

| Promotion | Commits | Build (adopt, sync, check, upload, record commit) | Scan | Pushes and return merge | Wall clock, start to end |
| --- | --- | --- | --- | --- | --- |
| `20261127T164334Z` | 612 | 1,863 s | 6 s | 14 s | 2 h 25 min |
| `20261202T095850Z` | 816 | 1,106 s | 5 s | 12 s | 1 h 24 min |

For a warmed cut the new writer has no build step. Its parts, measured on the same 816-commit range without
promoting: the inventory in 3.5 s (built twice), one sealed object of about 2 MB, and one push. That is an estimate
from parts, tens of seconds, and not a run; the first real promotion gives the number
(`sync.py release pilot`, *eligible cut to main*).

## The pilot

Settings: four requests in flight, two writes among them, for this host (`transfers.py status`). The first workload
was the backlog the first sealing queued, 2,178 published logs, together with the day's captures. Read with
`python3 llm-dlc/tools/transfers.py report` and `python3 llm-dlc/tools/sync.py release pilot` on 2026-12-02, the
day the budget went in:

| Measure | Value |
| --- | --- |
| Requests | 10,964: 5,879 reads of the ordinary store (7.5 GB; 874 answered that there was no such object), 5,051 puts (8.6 GB), 8 listings, 26 to the restricted store |
| Peak in flight | 4 requests, 2 writes: the budget, never more |
| Put latency | p50 0.3 s, p95 2.2 s; wait for a slot p95 3.2 s |
| Retries by cause | 42 puts failed in transport (39 connection resets, 3 TLS errors) of 5,051, under 1%; each was asked of the store first and retried with backoff. 804 objects needed a second attempt, 28 a third or more, the most seven. None reached the ceiling |
| Seal to verified custody | p50 3 s, p95 2,974 s over 13,343 objects: the p95 is the backlog waiting its turn behind two writes |
| Pending bytes by age | 0: nothing waits |
| Seal to redaction decision | Three stages of one day. The seven logs sealed before decisions were recorded show the age of the feature (p50 4,343 s), not a lag. The two commits made next recorded the decision in the check at the end of `sync.py commit`: 211 s and 212 s after the seal, which is the length of a commit on this repository's 599 sessions, and over the one-minute target. A log is now judged as it is sealed (`sync.judge_sealed`: the same scan, kept in the detection store for the check that follows): the first commit made that way sealed its log at 14:52:03 and judged it in the same second. One log is not a distribution; `sync.py release pilot` gives it as commits accumulate, and its figure over the whole day (1 of 9 within a minute) is these three stages together |
| Eligible cut to `main` | none measured: no promotion was made |
| Interventions by hand | 0. No case reached `transfers.py attention` |

Before the budget, the same backlog with eight workers of one caller had 22 connection resets and 2 HTTP 500s in
its first minutes. One correction came out of reading the report: it showed a peak of 3 writes at 5 moments. The
locks had not admitted a third. A request's time was taken a millisecond or two after its slot was given back, so
the next one's line overlapped it. The time is now taken before the slot is released, and the lines of that day are
read with that slack.

**Is a dedicated custody agent warranted?** Not on this evidence. In the pilot's first workload, 13,343 objects and
8.6 GB, nothing needed judgment: no integrity failure, no authorization failure, nothing stuck at the retry
ceiling, no public name served with other bytes, no intervention by hand. The cases that would need judgment are
data (`transfers.py attention --json`: kind, subject, since when, what would settle it), they show in
`pipeline.py status`, and a run's watcher is told once per set, so an agent could take the surface over without a
change. What would change the answer: attention cases that recur faster than a watcher's cycle, or a second host
writing to the same account, which nothing coordinates yet.

## Not built

- **A real promotion with the new writer.** It is the user's (decision 1). Until it is made the earlier writer
  stays, and nothing here retires it.
- **A rehearsal command** that would run the new writer on the real cut against a stand-in remote. The tests use a
  made-up repository; the real repository saw the dry run and the inventory only.
- **Protection of the release tags and of the writer.** The tag is made and pushed by whoever runs the command.
  Forbidding its update or deletion is a ruleset on the remote, the user's to add. A writer identity apart from the
  candidate, and a test receipt that a promoted change cannot write for itself, are not built: the default run's
  record is a file of this user's, and the commit's own runner writes it.
- **Publication before a promotion.** A log becomes public when a person promotes the commit that names it, as
  before; the bytes are staged privately when the commit is made. Publishing earlier under a policy is VF-100's
  second item.
- **A written backfill, and a watermark on the pages.** No binding was written for commits checkpointed before
  2026-12-02: the inventory infers a missing binding from the commit itself and marks it `inferred` (all five of the
  live cut's). And a rendered page does not yet say which promotion it was rendered for: the summary files that
  `release render` writes do, the session table and the overview do not.
- **Segment reuse for redacted logs.** Each commit's snapshot is sealed whole. Appending one turn still stores, and
  at a promotion publishes, every earlier turn again.
- **Pausing producers under disk pressure.** `transfers.py attention` reports a spool within twice its reserve; the
  runner does not hold admissions on it (VF-097 item 1 is the same gap for the runner's own disk).
- **A budget across hosts.** Nothing coordinates two hosts writing to one account.
- **Facts restored from the archive.** Each batch of bindings, publications and decisions is sealed as an ordinary
  occurrence, and a clone reads publications from the release tags; rebuilding a machine's `facts/` folder from
  the archive is not a command yet.
