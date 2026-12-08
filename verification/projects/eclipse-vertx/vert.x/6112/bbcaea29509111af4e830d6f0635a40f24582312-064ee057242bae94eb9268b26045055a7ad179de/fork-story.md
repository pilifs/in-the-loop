# Fork story: Vert.x #6112 (`t5-vertx`)

## What I set out to do, the approach I took, and what worked

T5, Vert.x #6112, in one leg: caller histories on both original vertx-core archives, in both pool bindings, and the
coverage and memory-model claims (T5.7 to T5.9) given to the frozen library as it is. One plan revision before any
history ran, then one job, which ran and was collected within the leg. Numbers: `evidence-notes.md`,
`first-attempt.json`.

- One job, one step, as in the three earlier cases; the frozen routes' first stop comes back as `open` rows.
- Both actors are held at bytecode indexes of the original release and acquire through the debugger, with every
  stop of both installed, so each line ends with the whole path both took and what was read at each stop
  (`schedule=P@64[head=B,link=null];…`). The harness checks the opcodes at those indexes in the loaded methods
  before it sets a stop, which also tells the pins apart.
- Reading the two methods index by index before writing anything gave the rows the brief lacks: the acquire's own
  failed compare-and-set (T5.18), the link read placed after the release's return (T5.19), and the shipped
  singleton on a virtual thread (T5.20, T5.21). T5.8's finite half became measured rows on the Java 21 class.
- The harness check after registration returned 40 of 40 lines on its first run: no harness correction.

## Major snags

- **The receipt's runtime scope names three jars that are in no bundle** (a rebuilt input held at the build's door:
  `"bundle": null`). `jobs/classpath.py lay` refuses, and the worker's `run_public` looks in the same places, so the
  frozen route (`module: vertx-core`, no runtime file) would have stopped the job before any history. Solved for this
  case by leaving them out with `--without GROUP:ARTIFACT --why TEXT` (the pool classes reference nothing of them).
  For shared code there is a proposal under `proposals/`, tried on the lookup alone. 40 minutes. Search
  `classpath-36.json`; receipt `limitations/caller-classpath-lay.txt`.
- **The setup's view under `readiness/work/KEY16-*/view-1/m2` is dangling links** once staging is cleared: lay from
  `~/.cache/in-the-loop/readiness/bundles/RECEIPT_KEY/m2`. 10 minutes. Search `lay exit 1`.
- **The frozen plan's `questions` were mostly the work's own**, and each plan question reaches the register as a
  maintainer question. Withdrew three in revision 1, each answered by a row. 5 minutes. Search `non-power-of-two`.

## What to reuse

- `public/caller/DirectedPublication.java`: `Session` (stops by thread filter, `to`, `still`, `end`, a schedule
  trace), `Sites` (stops checked against `Method.bytecodes()`, branch targets decoded), reading locals, a JDK
  object's private array and an argument's field at a stop, and a flag set in the second JVM (`virtualAcquire`) for
  an actor the debugger does not hold (a virtual thread).
- `public/caller/Pools.java`: two bindings of one class behind one interface, one of them from
  `META-INF/versions/21`; `Names` for identities.
- `public/adapter/published_link_coverage.py` (`step_name`, two bindings from one archive) and
  `review_published_link.py`, the job step.

## What I would tell the next fork, and open questions

- Lay the receipt's class path before writing a caller: it shows in a second whether a job can.
- Install every stop for both actors and print the whole path. It costs nothing, and no gate had to be corrected.
- Register both providers when a claim measures a second class of the same archive, and load both in every history.
- Read the plan's `questions` before the first revision: only a question for the maintainers belongs there.
- Open: whether the first stop is the release's first registered step (`jdk-summary`, index 22) or the first
  instruction refused from entry (`operation`, index 0); whether a staged replay of the card's parent schedule
  counts as the parent witness when the route produced none; the maintainer question on occupancy (T5.10, T5.22).
