## What I set out to do, the approach I took, and what worked

T4 in round 2: what the schedule explorer establishes on "two concurrent requests to Hadoop's shared zero array
each get enough bytes, and the larger capacity is kept". It establishes it: the landing is covered, and the
explorer itself found and re-ran the parent's shrink and its short return. One leg, one job, no proposal.

- One job, one step: the first review's eleven caller histories unchanged, then one exploration a claim and side.
- Probed every scenario on the setup's cached archives before registering, then rehearsed the step's schedule
  part in a scratch copy and gave its rows to the publisher's own `project_schedule_cover.qualify`: the job's
  code had run once before it was queued, and publishing went through at the first try.
- The brief asks that the evidence itself be controlled. Three registered controls do that without a further
  claim: the checker with the actors' labels swapped, the checker on records with one order removed, and an
  observer that calls the helper again before reading the capacity.

## Major snags

- **The assessment had no `handoff.json`**, unlike the two reassessments before it. Solved:
  `brief_queue.py project-setup URL --revision SHA --assessment schedule-cover-1` writes it (2.6 MiB, over jj's
  limit for a new file; `sync.py commit` takes it). 5 minutes. Change `rkwsxvnpqzpr`, search `project-setup.out`.
- **The plan's asset named the sealed first review's folder**, as in the Pulsar case. Solved the same way:
  revision 1 moves it to the assessment's `public/`, with byte-for-byte copies. 5 minutes. Change
  `rkwsxvnpqzpr`, search `r1-public.sha`.
- **The job's result was recorded on another line** (`view` said `recorded-elsewhere`, with the commit). Solved:
  `project-publish` reads it from that commit and lays the run folder into the working copy (39 files, checked
  against the commit). Waiting ten minutes in the leg for the job and its collect saved a leg. This leg's
  second commit, search `recorded-elsewhere`.

## What to reuse

- `public/scenario/LargerCacheKeptByTwoRequests.java`: static state under study, initialized in `setup()` by a
  reflective read and not warmed; `ranWhole` stayed empty.
- `public/adapter/review_larger_zero_buffer_schedules.py`: `store_check` and `monitor_order_check` (what each run
  did, from its record), `directed_history` (one given schedule, run twice by the explorer's controller),
  `swapped_labels`, `dropped_order` and `repairing_read` (the three controls).
- `~/.cache/in-the-loop/t4-hadoop-8518-sc1/tools/`: `probe.py`, `adapter_check.py` (ends with the publisher's
  `qualify` on each row), `register.py`, `queue.py`, `repaired_attempt.py`.

## What I would tell the next fork, and open questions

- A run record's event has `a` (actor), `at`, `op`, `note` (`blocked`, `entered`) and a footprint `fp`:
  `["s", FIELD, "r"|"w"]` for a static, `["m", ID, "acq"|"rel"|"try"|"re"]` for a monitor. Read stores and
  lock order from those; don't print records to learn it.
- A complete search runs each observation's first schedule a second time itself: no replay workaround needed.
- The search's representatives need not include the history a card describes (here: the waiter blocked before
  the owner calls). Register that one as a directed run of the controller, and say it is no cover.
- Open: whether round 2 counts the controls and the directed history; the memory-model row; every schedule of
  the public `encode` calls, which nobody registered.
