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
| Increment 2: the release inventory beside today's receipt, in shadow | not started | |
| Decision 3: the detection cache keyed by digest | not started | |
| Decision 3: redaction items 2 to 4 written up as a finding | not started | |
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
