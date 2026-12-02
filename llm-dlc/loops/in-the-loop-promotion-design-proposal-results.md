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
| Increment 2: the release inventory beside today's receipt, in shadow | done: built, dual-written, and compared with both landed promotions and the live cut | `release.py`, `sync.py promote --inventory`, bindings from `checkpoint.py`, publications from `sync.py upload` |
| Decision 3: the detection cache keyed by digest | done: one store for the machine, behind the scan cache and in place of a checkpoint's verdict file; what `check` made of each unpublished log is a fact with its time | `detections.py`, `sync.ScanCache`, `checkpoint.Verdicts`, `release.record_decisions` |
| Decision 3: redaction items 2 to 4 written up as a finding | done, with what the allow list shows; not built | [VF-100](../../verification/findings.md) |
| Increment 3: the new writer, against a stand-in remote and storage | not started | |
| Specification (Promotions), `ARCHITECTURE.md`, `CLAUDE.md`, operating notes for the new meaning of `main` | not started; the parts above are documented where they landed | |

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

`check` now records what it made of each log that is not public yet (`eligible`, `needs-a-person`, `refused`) as a
fact with its time, once, and again only when the state changes. `release.decision_lag` reads from them how long a
sealed log waited for its first decision.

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

## The pilot

Settings: four requests in flight, two writes among them, for this host (`transfers.py status`).

Measurements are read with `python3 llm-dlc/tools/transfers.py report`; the numbers of the first workload go here
when it has run.

## Not built

- **Segment reuse for redacted logs.** Each commit's snapshot is sealed whole. Appending one turn still stores,
  and at a promotion publishes, every earlier turn again.
- **Pausing producers under disk pressure.** `transfers.py attention` reports a spool within twice its reserve; the
  runner does not hold admissions on it (VF-097 item 1 is the same gap for the runner's own disk).
- **A budget across hosts.** Nothing coordinates two hosts writing to one account.
