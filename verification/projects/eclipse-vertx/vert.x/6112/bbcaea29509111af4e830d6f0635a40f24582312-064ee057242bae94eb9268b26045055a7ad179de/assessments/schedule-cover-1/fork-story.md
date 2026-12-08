## What I set out to do, the approach I took, and what worked

T5 in round 2, the case that drove the repair: what the schedule explorer establishes on "a release and an acquire
on one stripe keep both recyclers", on the ordinary pool class and on its Java 21 twin. It establishes it on both:
the landing is covered, and the explorer itself found and re-ran the parent's loss. One leg, one job, no proposal.

- One job, one step: the first review's twenty caller histories unchanged, then one exploration a claim and side.
- One scenario file a claim (two bindings, occupied and empty stack), written from the driver `PoolLink.java`.
- Probed each scenario on the setup's cached archives, then rehearsed the step's schedule part in a scratch copy
  and gave its rows to the publisher's `project_schedule_cover.qualify`, before registering and queuing. The job's
  code had run once before it was queued, and publishing went through at the first try.
- Beside the rows, a registered reading of every run's record (link store, publication, link read) says why each
  parent run loses or keeps A, and gives the memory-model row its access sites. That row stays open.

## Major snags

- **The plan's asset named the sealed first review's folder**, as in the two cases before. Revision 1 moves it to
  the assessment's `public/`, with byte-for-byte copies. 5 minutes. Change `uwoxmuppskqt`, search `r1-public.sha`.
- **Object numbers in run records are per run.** The step's link-order check first counted head arrays across runs
  and reported two. Found in the rehearsal and fixed before registering. 5 minutes. Change `uwoxmuppskqt`, search
  `headArraysTouchedInOneRun`.
- **The review's headline quotes the first open row.** The publisher puts that row's blocker text after "Primary
  intent", and mine (T5.9, parent) reads poorly alone. Not solved: the text is the job's. Seen after publishing,
  this leg's second commit, search `Primary intent`.

## What to reuse

- `public/scenario/BothRecyclersKeptByReleaseAndAcquire.java`: warm-up on a throwaway pool that also hands over the
  node's fields, a loaded-class check, an observation that names an actor that did not return.
- `public/scenario/NextAcquiresReturnTheKeptRecycler.java`: an observer control that calls the claim's own scenario.
- `public/adapter/review_recycler_stack_schedules.py`: `link_order_check` (store, publication and read of one
  field, per run, from the record), `bound_members` (class members held to the plan's digests, no second provider).
- `~/.cache/in-the-loop/t5-vertx-6112-sc1/tools/`: the probe, rehearsal, registration and record helpers.

## What I would tell the next fork, and open questions

- A footprint is `["f", OBJECT, FIELD, MODE]` for a field and `["u", OBJECT, UNSAFE_METHOD, MODE, "array"]` for a
  compare-and-set or volatile read of an array; the caller's instruction is the actor's last event in its own class.
- `witness(..., only=...)` filters by class prefix alone: add `java.lang.invoke.VarHandleReferences$Array` to see
  the compare-and-set.
- Word an open row's blocker so that it stands alone: it may head the review.
- Open: the memory-model row (T5.9); whether the controls count; more actors, calls or stripes.
