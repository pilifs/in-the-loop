> **Retired (2026-12-07, change `npoznkpt`):** this page names `sync.py promote`, which is no longer in the repository. See [`llm-dlc/retired.md#The earlier promotion writer`](../retired.md#The earlier promotion writer) for what replaced it and the last commit that has it.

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
| Second cycle: the writer rehearsed on the repository's own commits, from a clean clone, against stand-ins | done: the 817 commits of the last promotion and the live cut, nothing real written | `rehearsal.py` (`sync.py release rehearse`), `test_rehearsal.py`, *The rehearsals* below |
| Second cycle: two independent reviews of the writer, the second of the fixes to the first | done: eleven defects and then eight smaller ones, each fixed and a test | *What an independent review of the writer found* |
| Second cycle: an older cut that owes nothing is offered when a later one is blocked | done | `promotion.unblocked_cut`, in the review view |
| Second cycle: a rendered view says which promotion it knew of | done for the overview | `sync.promotion_watermark` |
| Third cycle: three independent reviews of what the run added beside the writer (the detection store; the checkpoint, sealing and adoption; the transfer budget and the rehearsal's isolation) | done: 40 defects reported, about a third of them older than the run; 28 fixed in full and 4 in part, with tests; 8 left, each with its reason | *What three more reviews found*, [VF-101](../../verification/findings.md) |
| Third cycle: the remote is asked whether it takes `main` and the tag in one update, before anything is published | done; `origin` announces it | `promotion.one_update`, in the dry run and the promotion |
| Third cycle: a session's subagent logs are published with it | done: found from a rehearsal's output, not by a review; the writer's expected set had been the trace lines alone | `promotion.inventory` (`subagent-log` members), the receipt's `subagent_logs` |
| Third cycle: the facts sealed in the archive are read back | done: `sync.py release facts`, and `--restore` for a machine that lost its own | `promotion.restore_facts` |
| Fourth cycle: what the third cycle's reviews had left open and the brief itself asks for (VF-101 items 1, 2, 3, 5 and 7) | done: a promotion publishes under the decisions the promoted commit holds; the private uploader keeps its place, a caller's deadline and its lease honest under a backlog; three more kinds of case reach the watcher | *The fourth cycle*; `sync.Redactor(at=)`, `artifacts.Archive.drain`, `settle`, `_renew`, `transfers.attention` |
| Fourth cycle: two independent reviews of the third cycle's changes, read from a frozen copy | done: 17 defects reported, 12 of them reproduced; 15 fixed with tests, 2 left with three smaller notes | *The fourth cycle*, [VF-101](../../verification/findings.md) item 11 |
| Fourth cycle: a session's current log is published with it, and the expected set is a function of Git alone | done: found by a reviewer; 3 such logs on this line, 1 on `develop`'s tip, would have been left unpublished | `promotion.inventory` (`session-log` members), `changed_manifests` |

**What is the user's now.** The first promotion with the new writer: `python3 llm-dlc/tools/sync.py release rehearse
--rev REV` first, then `release --rev REV --dry-run`, then `release --rev REV`. The remote announces that it takes
`main` and the tag in one update (the dry run asked it on 2026-12-02); that it does is shown by that promotion.
Then: a ruleset on the remote that forbids updating or deleting `promotion-alpha/*`; the three redaction changes of
[VF-100](../../verification/findings.md); what is left of [VF-101](../../verification/findings.md) (its first item, whose
redaction decisions a promotion reads, the run settled in its fourth cycle in the way the earlier writer did it, and
the user can reverse that); the allow-list proposal `ebd90916` (an alphabet a reviewer's scratch
script used, flagged as a long token in this session's log); and the made-up records a test left in the archive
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

- **A promotion publishes under the redaction decisions the promoted commit holds** (fourth cycle). The third
  cycle's review found that the new writer read the allow list and the reviewed findings from the working copy of
  whichever checkout it was asked from, and the run left the choice to the user. No answer came, and leaving it
  meant leaving a behaviour nobody had chosen: the earlier writer read them from its candidate workspace, on the
  promoted commit. The run took that reading. It cannot waive more than the earlier writer did, it makes the
  tagged commit hold the decisions its logs were published under, and it makes "reads no working copy" true. What
  it costs: a decision taken after the commit counts only once it is committed, checkpointed and that commit is
  promoted, which the dry run says in so many words. The other readings (`develop`'s tip, or both) are one
  argument away, and VF-101 says where.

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
- **The made-up records show in a measure.** The two logs of the made-up session counted as sealed and "not judged
  yet" in the seal-to-decision figure, for good. The measure now counts a sealed log when it was judged or when it
  is a log of a session the checkout has. The first form of that fix counted only sessions whose id is a UUID,
  was committed after its own test file alone had been run, and left `test_workspaces.py` failing for one commit
  (its made-up session is not a UUID): the next run of the changed tests caught it.

- **A fix that was taken back.** A reviewer found that the fallback uploader (`wrangler`, used only where no R2 token is
  configured) writes over an object where the S3 path only creates. Asking the CDN first and refusing made an
  existing test fail: it relies on the replacement to mend a put the CDN then served wrongly. The change was
  removed and the finding left for a person (VF-101).
- **A reviewer's scratch script tripped the redaction check.** An alphabet of 57 letters and digits it passed to
  `random.choice`, to build made-up tokens, is in this session's log and is flagged as a long token. It is proposed
  for the allow list (`ebd90916`), for the user to approve.
- **Seen on the way, and not this run's:** `~/.config/jj/repos/` holds 8,870 folders, one for every scratch repository
  a test or a rehearsal gave a `--repo` setting (jj keeps those outside the repository). A rehearsal now removes
  its own; the tests' are untouched.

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

**A second reviewer read the fixes**, again with the contract and the diff and no account of what the author
thought of them, and walked every combination of local state, remote `main` and remote tag through the rewritten
command. It found each combination handled rightly but one, no way to move `main` wrongly or acknowledge a
promotion that did not happen, the tag made by `git mktag` sound (it tried it in a scratch repository), and eight
smaller defects. Each is fixed and a test:

| Finding | Now |
| --- | --- |
| A log withheld while its upload was under way still went out, since the uploader read the withdrawals once; and a take-down with no reason after a withdrawal made the log publishable again, since only the latest fact counted | The uploader asks again just before each put; a withdrawal stands over whatever is recorded after it; and a promotion that finds a log withdrawn during its upload says so, with the command that takes it down |
| The earlier cut offered could be a commit of a line merged in from before the base, which `release` refuses, or could still owe an original that belongs to no commit | The cut holds the base, and none is offered when an open original cannot be placed |
| A push given up as unanswered that landed afterwards was never acknowledged: "nothing to promote", and no receipt | A state whose tag object is the remote's tag is this promotion's, and is finished |
| After a lost answer this repository's view of the remote's `main` stayed at the base, so its own tag was not read as a record until a fetch | The acknowledgment sets it to what was observed |
| Every `check`, dry run and rehearsal rewrote the record of a person's redaction decisions (to cache that the files were in order), with no lock: a decision recorded in between was lost | The cache is a file of its own; only a person's command writes the record |
| A fact appended after a line a kill had cut short was read as part of the fragment and dropped | It starts on a line of its own |
| The dry run counted a log taken off the CDN as a blocker, and the promotion published it again | It blocks: a promotion does not put back what a person took down |
| A `withdrawn` mark from before facts were recorded stayed a mark when the log was withheld again | Withholding it again records the fact. No such mark on this machine names an unpublished log: of 25, 24 are in `main`'s tree and one is of a log already public |

The unnamed tag object is also held under a ref of its own until the remote has it, so that no `git gc` between a
try and its retry prunes it.

## What three more reviews found

The two reviews above read the writer. The third cycle had three more reviewers, again with the code, the contract
and no account of what the author thought, read everything else the run had added that decides what is published
or pushed. Each reproduced what it found in scratch repositories, and nothing of theirs touched the checkout, the
remote or the real storage. They reported 40 defects. About a third were in the code before this run and were
found because the run's changes sat on them. What mattered most, and what it is now:

| Where | Finding | Now |
| --- | --- | --- |
| Rehearsal | The folder that stands in for the CDN was taken by any command whose state folder was not `~/.local/state`, with no rehearsal named: the variables of a kept rehearsal, left in a shell, made a real `sync.py upload` record a log as public that was in a folder, and a real `release` promote with its logs there | Taken only as its rehearsal sets it, all of it (the rehearsal named, and its own marked folder holding the stand-in and the state folder), and refused any other way; `upload` refuses under it; the writer refuses a checkout that is not its rehearsal's clone |
| Rehearsal | In a rehearsal kept with `--keep`, only the remote of the clone was a stand-in: `sync.py release` run there from an ordinary shell reached the real CDN and wrote this machine's state folder, and the writer's own message said "the same command continues it" | The clone is marked, and no `sync.py` command runs in it outside its rehearsal; the message says to ask again with `release rehearse` |
| Archive | `ITL_ORIGINALS_STORE=dir:` beside this machine's own journal had the uploader put sealed objects in a folder and record them as verified in the store | Taken only with an archive named beside it |
| Checkpoint | A conflicted commit was pushed when jj could not answer which commits hold a conflict (a commit git held and jj had not imported): no answer read as none. Older than the run | Refused when jj cannot answer, and read from the paths jj writes a conflicted commit with |
| Checkpoint | Only `%B` of a commit was read: text after a NUL in a message, and a credential in an author's name, went out unread. Older than the run | The commit object is read whole, header and message |
| Checkpoint | A gzip blob with a wrong check sum was scanned in its compressed form alone, though `zcat` prints all of it; an unread gzip was "carried" by any other unread gzip at its path. Older than the run | Read up to the byte that is wrong; unread content is carried only by the very same bytes |
| Checkpoint | A blob git gave half of (git killed mid-answer) was judged clean, pushed, and its verdict kept for every later checkpoint | The checkpoint stops; nothing is judged or kept from a part |
| Checkpoint | A push whose outcome could not be learned had its intent removed, and an interrupted checkpoint was finished only if the very same commit was asked for again: a push that landed had no receipt, no bindings, and a commit jj still counted as rewritable | The intent stays, and the next checkpoint finishes it whichever commit it names; one checkpoint at a time on a machine; a dry run finishes nothing |
| Sealing | A log the rules in use refuse was sealed into the class any agent reads, and uploaded, before it was judged; one log that could not be sealed ended the sealing of every log after it, at each commit | Judged first, and a refused log is not sealed there; an unsealable log is passed over |
| Adoption | A manifest key that was a path (`../../other-session/logs/...`) had that sound log set aside as damaged; a broken deflate stream stopped the command, and a landing with it; no answer from jj read as "every trace line is bound" | A key that is no digest touches no file; a damaged file is set aside, an unreadable one left; no answer is said |
| Detection store | A command that had loaded the rules, and saw the rule files edited under it, filed what the old rules found under the new rules' key, for every later command and workspace | Results are kept under the rules the process loaded; every cache keyed by the redactor's fingerprint likewise |
| Detection store | `LLM_TRACES_FULL=1` was not honoured by `release`, `checkpoint` or the judging of a sealed log; `forget --scope git-blob` dropped nothing and said it had; a key file that could not be read once was replaced, orphaning every result; equal-length host names or addresses gave the literal set two versions | Each fixed |
| Budget | A read that failed before its body was closed kept its request slot for the life of the process: four of them stopped every transfer on the host | The body is closed whatever fails |
| Budget | A journal that could not be opened, and a status that could not ask, read as "0 cases"; a 403 was measured as a failure to retry; a purge and a wrangler delete took no slot | Each is a case, or measured as it ended, or admitted |

Also from these reviews: the dry run's view now names the logs to publish that held a finding nobody had decided
on when last read (published with a warning, as before), and counts as blocking those the rules would still
change, which until then surfaced only while the promotion was publishing.

**The writer would not have published subagent logs.** This came from checking the fixes, not from a review. The
final rehearsal of the live cut named no log with an undecided finding, though the commit's own check warned of
one. The log was a subagent's. A session's manifest lists its subagents' logs and no trace line names them;
`sync.py upload`, and so the earlier writer, published them with the session, and the new writer's expected set
was the trace lines alone. Both shadow comparisons agreed because the earlier inventory left them out too while
its upload step published them. Of 63 subagent logs in the tree, 58 are public and 5, this session's, would have
stayed unpublished after the first promotion with the new writer. The inventory now expects them (those of every
session the range carries a trace line of, and any other that is on record nowhere as public or withdrawn), the
promotion publishes them, the receipt lists them, and a clone reads them from the tag. On the real `develop` the
dry run counts 7 of them in the live cut, all public already; the inventory reads every manifest in the commit's
tree for it, which made that dry run 9.2 s where it was 7.6 s.

The tests chosen from each of the cycle's changes passed before its commit: 39 of 39 files, 89 of 89, and 20 of 20.
The cycle added 25 tests and extended 6 (the commit of the reviews' fixes says 23 new where it added 22).

What was not fixed is in [VF-101](../../verification/findings.md), each with what would trigger it: which
commit's redaction decisions a promotion reads (it reads the asking checkout's, a design question for the user);
the spool's uploader under a backlog (it sleeps while holding its place, `settle` uploads the whole backlog before
it answers); the cases `attention` cannot see; the wrangler fallback, which writes over an object where the S3
path only creates (an existing test relies on it, so a change made here was taken back); and smaller ones.

## The fourth cycle

**What was left open, and built.** Five items of VF-101 were things the brief itself asks for, or that the run
could settle without a decision:

- *Whose decisions a promotion reads* (above). A test shows a decision that is only in the asking checkout waiving
  nothing, and one in the promoted commit applying when the asking checkout has lost it.
- *The private uploader under a backlog.* The brief: "a promotion can give its outstanding receipt IDs priority and
  wait for them", and "lease only as work starts". A staying uploader slept up to 300 s holding the uploader's
  place; a promotion that waited for three occurrences uploaded every object that was due before it answered
  (reproduced by the reviewer: a 2 s deadline returned after 13 s and 120 unrelated occurrences); a lease ran from
  the claim, so a wait for a slot longer than the lease had two workers send one object; four large reads took
  every slot. Each is fixed: the place is given back for each sleep and one process stays, a settling caller works
  what it asked for and starts nothing after its deadline, the lease's clock starts when the put is admitted and a
  claim lost in the wait sends nothing, and a read says its size.
- *Cases the watcher could not see.* A receipt still failing an hour after its objects were verified (nothing
  retried it until the next seal; the staying uploader now does, every five minutes), eight attempts on one object
  that each ended with their worker, and a slot one process has held for an hour.
- *The host's own budget* is set in `budget.json` alone, and *a rehearsal removes what a killed one left*.

**What two more reviews found.** As after the second cycle, the changes of the third were read by reviewers with no
part in them and no account of what the author thought: one the writer and the rehearsal, one the checkpoint,
sealing, the detection store and the budget, each from a frozen copy of the code while the work above went on.
They reported 17 defects and reproduced 12 in scratch repositories. Fifteen are fixed, each with a test:

| Where | Finding | Now |
| --- | --- | --- |
| Writer | A session's current log, which its manifest names and no trace line does, was never published, though the earlier writer published it: every other machine's `check` then reports a log that is neither stored nor uploaded. The third cycle had found the same gap for subagents' logs and not looked for this one | Expected, of kind `session-log`, and published with its session |
| Writer | A subagent's log of a session with no trace line in the range was published and then left out of the sealed inventory and the receipt: whether it was a member was asked of a fact the promotion itself wrote. Reproduced: three logs published, a receipt of two | The expected set is a function of Git alone: the trace lines' snapshots, and the subagents' and current logs listed by the manifests of the range's sessions (those a trace line names, and those whose manifest the range changed) |
| Writer | A withdrawal recorded only in an earlier promotion's tag, or in a fact since lost, did not keep a later promotion from publishing the log | The inventory reads the tags' withdrawn lists, for logs no trace line names too |
| Writer | `release facts --restore` skipped batches this machine had sealed and the store had not verified, wrote what it found when a batch was unreadable, and exited 0: a log could read as public without the take-down that followed | It adds everything the archive holds or nothing, and says which |
| Writer and `sync.py` | A kept rehearsal's state folder, left set alone in a shell, was taken by a real promotion: it read the rehearsal's records of logs as public, found nothing to publish and moved `main` (reproduced on stand-ins). Every other command read the same records, and a session's next sync would have written those addresses into its manifest | A rehearsal's state folder is used by that rehearsal's clone alone: every command elsewhere refuses, a hook does nothing, and the writer asks for the name, the state folder and the clone together |
| Writer | One manifest that is no JSON object, of any session in the tree, ended every dry run and promotion with a traceback | Named, and a blocker for a session of the range |
| Writer | The dry run took the last line recorded of a log, whichever rules wrote it; the earlier cut it offered could itself be blocked; its wording said a commit "names" a log only a manifest lists | It reads what was recorded under the rules in use; no cut is offered for a log no commit names; the wording follows the kind |
| Checkpoint | The verdicts kept from the earlier reading (a damaged gzip scanned in its compressed form) were still answers: the policy version had not changed. Reproduced: a made-up token in such a file, judged clean before, was pushed | Version 5 |
| Checkpoint | A file placed among the trace files that git failed to size was judged by its path alone, and pushed. Older than the run | No answer stops the checkpoint |
| Checkpoint | After a push whose answer was lost, the published commit stayed one jj would rewrite, also after the receipt was written later: git moves its view of the remote only on an answer | The view is set to what the remote was seen to hold |
| Checkpoint | An outage that pushed nothing left a record that a later checkpoint turned into a receipt of a push that never happened; a push given up on as unanswered was called failed | Dropped when a later push publishes the commit; unknown, not failed |
| Checkpoint | A gzip member after zero padding was not opened, though the repository's own reader opens it. Older than the run | Opened |
| Checkpoint | The new lock between checkpoints waited without a word and without bound | It says that it waits, and gives up after 15 minutes |
| Sealing | A log that could not be judged at that moment could still be sealed where any agent reads | Only a judged log is sealed |

Left, in VF-101 item 11: facts restored from several machines are ordered by each machine's own clock; the remote
is asked about the atomic update with prompts switched off, which misleads someone who types HTTPS credentials;
and three notes (a checkpoint still applies the asking checkout's decisions, the machine's own archive is known by
its default path, the session table of `llm-dlc/README.md` carries no watermark).

One addition came from reading the brief again: "a submitted source change must not be able to mint its own green
receipt". That is not built (*Not built*), and cannot be while the commit's own runner makes the default run. What
the person deciding can be given is the fact: the dry run now names the tools that judge a promotion when the range
being promoted changes one. For the 817 commits it names five (the test runner, its record, the cost tiers, the
checkpoint and the redaction rules).

**Verified.** The tests chosen from each of the cycle's three changes passed before its commit: 40 of 41 files and
then the forty-first after its stand-in for jj was given jj's own words, 40 of 40, and 42 of 42. The cycle added 13
tests and extended 9 (the commit of the reviews' fixes says 12 new and 6 extended, where it added 7 and extended 8:
the second miscount of this kind in the run); reverting a fix made its test fail for the six fixes this was tried on. Both cuts were
rehearsed on the last commit of code:

| Rehearsed cut | Commits | Logs accounted for | To publish, published / read by the scanner | Eligible cut to `main` |
| --- | --- | --- | --- | --- |
| `692c455f` → `472c73da` | 817 | 1,633: the 1,088 snapshots, 55 subagents' logs and 490 current logs; 1,609 public and 24 withdrawn | 0, 0 / 0 | 11.3 s |
| `472c73da` → this line's tip | 27 | 527: 489 public | 38, 38 / 0 | 13.5 s |

The dry run of `develop`'s tip against the real remote (5 commits) now counts 7 logs to upload where the third
cycle's counted 6: the seventh is a session's current log. The real remote was read afterwards: `main` at
`472c73da`, `develop` at `d718adf6`, no `promotion-alpha/` tag; no rehearsal left a folder, a ref or a state file.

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

On the real repository and its real remote only the read-only parts ran. The dry run of the live cut (`472c73da` →
`d718adf6`, 5 commits, 8 trace lines naming 6 snapshots) takes 7 s, writes nothing, and lists no blocker: 6 logs to
publish, every original verified, no default run covering the tree yet. `sync.py release show` reads the record of
the real `main` from the earlier writer's summary in its tree (promotion `20261202T095850Z`, 816 commits).

### The rehearsals

`python3 llm-dlc/tools/sync.py release rehearse --rev REV [--base REV]` runs the whole promotion on the repository's
own commits with a stand-in for everything it writes to: a bare repository for the remote, a clean clone of it on
the commit the asking checkout is on (no log, no cache, no other workspace), a state folder with a copy of this
machine's facts, decision records and detection store, a copy of the archive's journal with a folder for its store,
and a folder for the CDN. That clone's own `sync.py release` runs to its end, and the rehearsal then checks from
outside the writer what the stand-ins hold. Two were run on 2026-12-02 with the finished code:

| Rehearsed cut | Commits | Logs to publish | Published / read by the scanner | Adopted, rewritten, committed, merged back | Eligible cut to `main` | Of which |
| --- | --- | --- | --- | --- | --- | --- |
| `692c455f` → `472c73da`: what the earlier writer promoted that morning, with its record commit | 817 (49 merges, 2,400 trace lines, 1,088 snapshots, 710 jobs) | 0: 1,064 public and 24 withdrawn on record | 0 / 0 | 0, 0, 0, 0 | 11.0 s | the review view and the range's listing 8 s, inventory 1.0 s, originals 0.8 s (6,904 verified, 10 recorded as absent), sealing the inventory 0.5 s, the push 0.6 s. Covered by a real passed default run (112 of 112) |
| `472c73da` → this line's tip: the live cut | 16 | 17 | 17 / 0 | 0, 0, 0, 0 | 12.6 s | publishing 3.1 s, the view with the lookup of a covering run (none yet) 8 s, the rest under 2 s. Every log came to the clean clone from the stand-in archive by its digest |

Both were run once more on the code as the cycle left it, after the second review's fixes and with the test suite
running beside them on the same machine: 12.3 s for the 817 commits, and 15.7 s for the live cut, by then 18
commits with 19 logs to publish, none read by the scanner. The tests chosen from all of the cycle's commits passed
on that code, 44 of 44 files.

The third cycle rehearsed both again after its first change to the writer (the question to the remote, asked of the
stand-in in a rehearsal): 11.0 s for the 817 commits, and 12.5 s for the live cut, by then 21 commits with 22 logs to
publish and none read by the scanner. The dry run of the live cut against the real remote (7.6 s) says in its view
that `origin` takes `main` and the tag in one update. The public upload path, which no real request had gone through
since the budget went in, was exercised read-only: one log read through the CDN and two signed requests to the
public bucket (a HEAD of an object and of a name that is not there), each admitted and measured, each as expected.

And once more on the cycle's last commit, after the reviews' fixes and with subagent logs in the expected set: 11.0 s
for the 817 commits, whose view now counts 15 subagent logs, all public already; and 13.2 s for the live cut, by then
23 commits with 29 logs to publish (24 snapshots and this session's 5 subagent logs), none read by the scanner. Its
view names the one log that holds a finding nobody has decided on, and its result says that the commit is not
promotable until a checkpoint has put it on `develop`. Twelve rehearsals were made in all that day, each listed by
`sync.py release pilot`; none left a tag, a ref, a folder or a state file behind, and the remote was read after
each pair: `main` at `472c73da`, `develop` at `d718adf6`, no `promotion-alpha/` tag.

For each: the stand-in's `main` is the commit itself, its tag is on the commit and carries the receipt, its
`develop` was not written, every log in the stand-in CDN holds the content of its name, and this repository has no
tag of it. The real remote was read before and after: `main` at `472c73da`, `develop` at `d718adf6`, no
`promotion-alpha/` tag. This is the brief's acceptance case for increment 3, a warmed cut from a clean checkout
with trusted receipts present and zero workspace adoptions, manifest rewrites, historical log-body uploads or
rescans, and return merges, on the real commits and against stand-ins.

What the rehearsals found, each fixed before the numbers above:

- The first rehearsal of the 817 commits took 43 s. Thirty-two of them were the range being listed five times
  (the listing counts every changed line of every commit, 7 s) and the covering run being looked up twice. Each is
  asked once now.
- The first rehearsal of the live cut read 10 of its 16 logs with the scanner again. Their results were in this
  checkout's `scan-cache.json` from before there was a detection store; `check` answers from that file first and
  so never gave them to the store, and a promotion from another checkout would not have found them. A checkout's
  cache now gives the store what it answers from its own file. The next rehearsal read none.
- The clean clone was more lenient than the repository about redaction decisions: jj took the stand-in's default
  branch for `trunk()`, so every decision on `develop` counted as published. Found by removing the seeded decision
  record and seeing the rehearsal still pass; the clone now takes the repository's `trunk()` and immutable
  settings, and blocks where the promotion would.

What a rehearsal does not show: time on the network. Its puts and reads go to folders. The real promotion of the
live cut adds, for each log to publish, one CDN read that finds nothing, one put (p50 0.3 s, p95 2.2 s in the
pilot) and one read back of the log, two writes at a time; and for the promotion itself one sealed object, three
or four reads of the remote and one push. And whether the real remote takes the two refs in one update is seen
only by promoting: a remote that does not announce atomic updates makes `git push --atomic` fail before anything
is sent, `main` stays, and the command says so; one that took them apart is sent the tag alone by the same command
(tested).

**Against the earlier writer.** No promotion was made with the new one on the real remote. What the earlier
writer's two receipts record, apart from the test run:

| Promotion | Commits | Build (adopt, sync, check, upload, record commit) | Scan | Pushes and return merge | Wall clock, start to end |
| --- | --- | --- | --- | --- | --- |
| `20261127T164334Z` | 612 | 1,863 s | 6 s | 14 s | 2 h 25 min |
| `20261202T095850Z` | 816 | 1,106 s | 5 s | 12 s | 1 h 24 min |

The same range, rehearsed with the new writer from a clean clone: 11 s from the command to `main` on the stand-in,
against 1,123 s of build, scan and pushes, and no test run in either figure. The input is the same commits; the
difference in conditions is that the earlier promotion uploaded what was still to publish (it is in the 1,106 s)
and the rehearsal found those logs already public, which is what "warmed" means, and that the rehearsal's remote
and store are folders. The live cut, with 17 logs still to publish, took 12.6 s plus the network time above.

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
| Seal to verified custody | p50 2 s, p95 2,733 s over 24,143 objects by the end of the day (p50 3 s, p95 2,974 s over 13,343 when first read): the p95 is the backlog waiting its turn behind two writes |
| Pending bytes by age | 0: nothing waits |
| Seal to redaction decision | Three stages of one day. The seven logs sealed before decisions were recorded show the age of the feature (p50 4,343 s), not a lag. The two commits made next recorded the decision in the check at the end of `sync.py commit`: 211 s and 212 s after the seal, which is the length of a commit on this repository's 599 sessions, and over the one-minute target. A log is now judged as it is sealed (`sync.judge_sealed`: the same scan, kept in the detection store for the check that follows): the first commit made that way sealed its log at 14:52:03 and judged it in the same second. By the end of the day six logs had been sealed that way, each judged 0 or 1 s after its seal: six of six inside the one-minute target, on a healthy host and with small logs. `sync.py release pilot` gives the figure as commits accumulate; over the whole day it reads 6 of 14 within a minute, which is these three stages together |
| Eligible cut to `main` | none on the real remote: no promotion was made. Rehearsed on stand-ins, apart from tests: 11.0 s for the 817 commits of the last promotion (warmed), 12.6 s for the live cut with 17 logs to publish (*The rehearsals*). `sync.py release pilot` lists the rehearsed cuts apart from the promoted ones |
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
change. By the end of the day the figures were 11,099 requests, 43 failed in transport and retried, and still no
case and no intervention (11,636 requests after the fourth cycle, the same 43, seal to verified custody p50 2 s and
p95 2,733 s over 23,937 objects, nothing pending; 41 logs sealed that day, 33 of them judged within a minute of
their seal, the other 8 from before a log was judged as it is sealed); and the two rehearsed promotions needed none, which is as far as "interventions per
release" can be read before a release is made. What would change the answer: attention cases that recur faster
than a watcher's cycle, or a second host writing to the same account, which nothing coordinates yet.

## Not built

- **A real promotion with the new writer.** It is the user's (decision 1). Until it is made the earlier writer
  stays, and nothing here retires it.
- **The atomic update against the real remote.** Tested against a bare repository on disk and rehearsed there on
  the real commits. The real remote was asked and announces that it takes several refs in one update; that it does
  is shown by the first promotion.
- **Protection of the release tags and of the writer.** The tag is made and pushed by whoever runs the command.
  Forbidding its update or deletion is a ruleset on the remote, the user's to add. A writer identity apart from the
  candidate, and a test receipt that a promoted change cannot write for itself, are not built: the default run's
  record is a file of this user's, and the commit's own runner writes it.
- **Publication before a promotion.** A log becomes public when a person promotes the commit that names it, as
  before; the bytes are staged privately when the commit is made. Publishing earlier under a policy is VF-100's
  second item.
- **A written backfill.** No binding was written for commits checkpointed before 2026-12-02: the inventory infers
  a missing binding from the commit itself and marks it `inferred` (all of the live cut's). The overview now says
  which promotion was on record when it was rendered; the session table in `llm-dlc/README.md` does not.
- **Making a log with an undecided finding wait.** A log `check` leaves for a person to judge is published with a
  warning, as the earlier writer published it. That is the fourth item of VF-100.
- **Segment reuse for redacted logs.** Each commit's snapshot is sealed whole. Appending one turn still stores, and
  at a promotion publishes, every earlier turn again.
- **Pausing producers under disk pressure.** `transfers.py attention` reports a spool within twice its reserve; the
  runner does not hold admissions on it (VF-097 item 1 is the same gap for the runner's own disk).
- **A budget across hosts.** Nothing coordinates two hosts writing to one account.
- **Facts from another machine, taken by the writer itself.** `sync.py release facts --restore` reads the sealed
  batches back for a machine that lost its own or takes over, by hand. A promotion does not ask the archive on its
  own for a withdrawal recorded on another machine: one host makes the promotions today.
- **What [VF-101](../../verification/findings.md) lists**: what is left of the third cycle's review findings after
  the fourth (the wrangler fallback, what a checkpoint does not open, the detection store's rows, a log that stays
  in the ordinary class, the canary's requests outside the budget) and the two the fourth cycle's reviews left.
- **A watermark in the session table of `llm-dlc/README.md`.** The overview says which promotion it was rendered
  at; the table does not, since `check` compares it with what the manifests give, and a clone that has not fetched
  would render another row.
