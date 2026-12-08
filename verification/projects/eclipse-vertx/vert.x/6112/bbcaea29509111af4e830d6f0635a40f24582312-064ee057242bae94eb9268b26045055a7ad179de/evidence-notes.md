# Vert.x #6112: evidence notes

Position `t5-vertx` of round 1 of the concurrency transfer campaign. Parent `bbcaea29509111af4e830d6f0635a40f24582312`,
landing `064ee057242bae94eb9268b26045055a7ad179de`. [Brief](pr-vert-x-6112-5bcd79abdd40-brief.md) ·
[Plan](plan.json) · [Case card](../../../../../experiments/concurrency-transfer-10/cards/t5-vertx-6112.md) ·
[Registration](../../../../../experiments/concurrency-transfer-10/registration.md)

## Where this case stands

Leg 1. Plan revision 1 is registered (23 claims, one maintainer question) and one job is queued:
`20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530`, batch `pr-vert-x-6112-5bcd79abdd40-proof`. Nothing is
published yet.

**Next action:** when the job is collected, run
`python3 llm-dlc/tools/brief_queue.py project-publish https://github.com/eclipse-vertx/vert.x/pull/6112 --revision 064ee057242bae94eb9268b26045055a7ad179de`,
write `first-attempt.json` from the job's records (shape: the Hadoop case's), fill *What was observed* below, write
`fork-story.md`, commit. No further job is planned.

## The change, as the two class files have it

`HybridJacksonPool.StripedLockFreePool` keeps one linked stack a stripe, its heads in an `AtomicReferenceArray`
(one head every 16 cells). `releasePooled` makes a new node for the recycler and installs it as head with a
compare-and-set; `acquirePooled` reads the head, reads its plain `next` field and installs that as head with a
compare-and-set. The pull request moves one statement, `newHead.next = next`, from after the release's
compare-and-set to before it, in the ordinary class and in the Java 21 class
(`io.vertx.core.json.jackson.v3`, under `META-INF/versions/21` of the same archive).

Bytecode indexes, the same in both bindings (listings: see *Raw listings*):

| Method | Step | Parent | Landing |
|---|---|---|---|
| `releasePooled(BufferRecycler)V`, 45 instructions | first head read, `AtomicReferenceArray.get` | 22 | 22 |
| | start of a loop round (the head to compare against is in the local `next`) | 30 | 30 |
| | store of the new node's level | 47 | 47 |
| | **store of the new node's link, `putfield Node.next`** | **70** | **53** |
| | compare-and-set, `AtomicReferenceArray.compareAndSet` | 61 | 67 |
| | the `ifeq` after it | 64 | 70 |
| | success branch (fall-through) | 67 | 73 |
| | failure branch, then the head read again (82) | 74 | 74 |
| `acquirePooled()BufferRecycler`, 38 instructions | stripe selection, `XorShiftThreadProbe.index()` | 4 | 4 |
| | head read | 13 | 13 |
| | empty head: a new recycler | 24 | 24 |
| | plain read of the head's link, `getfield Node.next` | 40 | 40 |
| | compare-and-set | 43 | 43 |
| | success branch: the removed node's link is cleared (51), its recycler returned (58) | 49 | 49 |
| | failure branch, then the head read again (64) | 59 | 59 |

On the parent a release that has published B over A has not yet written B's link. An acquire whose link read
(index 40) falls before that store (index 70) installs `null` as head: A is unreachable and never returned. The
loss is a lost pooled recycler (the next acquire allocates); no schedule found hands one recycler to two callers,
because a node is made fresh for every release and so a stale compare-and-set always fails.

## What each claim is checked by

All finite rows run on the original archives through `public/caller/` (three files, 911 lines):
[`PublicCaller.java`](public/caller/PublicCaller.java) (serial controls, occupancy, the singleton control),
[`Pools.java`](public/caller/Pools.java) (the two bindings behind one set of calls; reflection readers of the head
array, a node's recycler and link), [`DirectedPublication.java`](public/caller/DirectedPublication.java) (the
second JVM and the debugger that holds its actors).

| Claim | History (`args`) | What is read |
|---|---|---|
| T5.1, T5.12 (v3) | `acquire-inside-window` | racing acquire, chain, drain, and every stop |
| T5.2, T5.13 | `release-returns-first` | the same, the release returning first from the same stop |
| T5.3, T5.14 | `serial-release-then-acquire` | public calls only |
| T5.4, T5.15 | `serial-acquire-then-release` | public calls only |
| T5.5, T5.16 | `empty-stack` | T5.1's schedule with A kept checked out |
| T5.6, T5.17 | `stale-release-retries` | the release's failed compare-and-set, its retry, two drains |
| T5.18 | `stale-acquire-retries` | the acquire's failed compare-and-set and retry |
| T5.19 | `link-read-after-store` | the acquire held between head read and link read while the release returns |
| T5.20 | `singleton-acquire-inside-window` | T5.1's schedule through `HybridJacksonPool.getInstance()` on a virtual thread |
| T5.21 | `singleton-serial` | public calls only |
| T5.10, T5.22 (v3) | `three-stripes` | `size()`, `stackStats()`, the fourth stack's head, the drain |
| T5.11, T5.23 | `four-stripes` | the same on four stripes |
| T5.7, T5.8, T5.9 | none: the job's second step | what the frozen routes answer for the original class |

## The directed schedules

A directed history runs in a second JVM on the same class path. The first JVM attaches to it through JDWP on
127.0.0.1 and sets breakpoints for one thread each at bytecode indexes of the original methods; nothing is
rewritten. Before it sets a stop it reads the loaded methods' bytes and checks the opcodes at the registered indexes
(`invokevirtual`, `ifeq`, `putfield` at 61, 64, 70 or at 67, 70, 53; `new`, `getfield`, `invokevirtual`, `ifeq` at
24, 40, 43, 46) and decodes the two branch targets, so the pin is identified by what is loaded and a stop cannot
sit inside an instruction. All stops of both actors are installed in every history, so `schedule=` is the whole
path both took: for example `P@64[head=B,link=null]` says P stood at the `ifeq` after its compare-and-set with its
own node in the head cell and that node's link still unset. `head`, `expects` and `link` are read through the
debugger from the head array object, the actor's locals (`newHead`, `next`, `currentHead`, `index`) and the node's
fields, and named by comparing with the fixture's A and B.

The stop "immediately after the successful compare-and-set" is the `ifeq` that follows the call's return: the
comparison is done and no later instruction of the release has run. That it succeeded is seen twice: the head cell
holds P's own new node at the stop, and P's next stop is the fall-through branch (67 or 73), not 74.

## T5.7 to T5.9 and the frozen library

Probed on the setup's cached archives before the job (the job repeats it on its own rebuilt archives and keeps the
records). [`published_link_coverage.py`](public/adapter/published_link_coverage.py) gives the original class to the
frozen routes and supplies bindings only.

- **Compiled-interval route** (`frame_transfer.py`): steps 2 of the release's 45 instructions and 2 of the acquire's
  38 (the `astore` instructions). From each entry it first refuses index 0 (`aload_1`, `aload_0`).
- **First registered step of the release**: the head read, `AtomicReferenceArray.get` at index 22, refused:
  `jdk-summary`. The compare-and-set (61 / 67) is the same class.
- **First registered step of the acquire**: the stripe selection, a call into `XorShiftThreadProbe.index()` at
  index 4, refused: `operation`. Its head read (13) is `jdk-summary`.
- **The step the change moves**, `putfield Node.next` (70 / 53): refused, `operation`. The route's one store is a
  private local.
- **Monitor route**: neither entry admitted ("counter requires entry descriptor ()I").
- **Public-entry binding** (`exchange_entry.bind`): refuses the acquire at its first instruction.
- **Read-source route** (`field_order.py`), for T5.9: "register two distinct entries on one exact final direct
  Object receiver". First stop `memory`.

The same on the Java 21 class. 0 states, 0 transitions, no witness on either pin or binding: T5 is not a core
transfer in round 1, and the memory-model row is open. The parent's schedule of the card was run on the original
parent classes by the directed harness (T5.1), not obtained from a model.

## A shared limitation met before the job: a caller's class path with a rebuilt input

The receipt's runtime scope of `vertx-core` has 39 entries. Three of them, `vertx-codegen-api`, `-json` and
`-processor` at 5.1.0-SNAPSHOT, are the reconstruction of receipt `58d362942eea`, which the build read at its door
from the produced tree `6ad8b2673e7d`. The scope records them with no place in the bundle (`"bundle": null`), and
the bundle holds no such file. First failed operation: `jobs/classpath.py lay` on the 39-entry document, "the view
holds no vertx-codegen-api-5.1.0-SNAPSHOT.jar with the digest the receipt records (3009377e1063)":
[`limitations/caller-classpath-lay.txt`](limitations/caller-classpath-lay.txt). The job's worker looks in the same
two places (`project_worker.run_public`: the kept jars and `$ITL_READINESS_M2`), so the plan's route as frozen
(`module: vertx-core`, no runtime file) would have stopped there before any history ran.

What this case does: the class path is the receipt's scope **without** those three jars, each exception declared
with its reason ([`caller-classpath.json`](caller-classpath.json), 36 entries a side), written out in
`public/runtime.json` and pinned by the plan. The pool classes reference nothing of `vertx-codegen`, and all 40
observations ran on that class path. Not done: a change to the worker or to `classpath.py` so that an entry held at
the door can be laid; that is shared code.

## What was done before the job, in order

1. Read the brief, card, registration, fork record, plan, routing and handoff.
2. Took both pins' sources from the local mirror and the four pool classes from the setup's cached archives; their
   digests equal the brief's table. Disassembled them into files and read the two methods index by index.
3. Wrote the frozen-library adapter and probed it on the cached classes (above).
4. Found the class-path limitation; wrote the 36-entry document.
5. Wrote the caller and compiled it against each pin's laid class path. No history ran.
6. Registered plan revision 1 (2026-12-08T14:11:30Z, `afterEvidence: false`).
7. Harness check on the cached archives: 40 of 40 lines as registered, 15 s in all. Not evidence: the job's own
   rebuilt archives are.
8. Wrote the job step, queued the job.

## Reused, and from where

- From this session's Hadoop case (`verification/projects/apache/hadoop/8518/…/public/`, at this line's head): the
  debugger plumbing of `DirectedShortReturn.java` (launch, attach, event loop), the registration script's shape.
- From its Pulsar case (`verification/projects/apache/pulsar/25988/…/public/adapter/`): `frame_answer` and the shape
  of the coverage record and of the job step.
- From setup: both archives and the class path of receipt `456cc9f17411`; nothing was built here.
- No earlier Vert.x result, example or fixture exists.

## Predictions considered and not registered

- **One recycler handed to two callers on the parent.** Not predicted: a node is new for every release, so a stale
  compare-and-set in either method fails; the parent's defect is a loss only.
- **A defect in the landed acquire's `currentHead.next = null`.** It races with another acquire's plain read of the
  same link, but that acquire's compare-and-set expects a node that is no longer head and fails.
- **`size()` during the parent's window** (the head's `level` says 2 while one node is reachable): the parent's own
  defect seen through another call; nothing the landing keeps.
- **A stripe count above 2^26** makes the head array's length overflow. Far from the change and from any use.

## Open beside the claims

- The maintainer question in the plan: whether occupancy on a stripe count that is not a power of two is meant to
  include the last physical stacks (T5.10, T5.22).
- Whether the first stop of T5.7 is named by the release's first registered step (`jdk-summary`,
  `AtomicReferenceArray.get`, index 22) or by the first instruction the route refuses from entry (`operation`,
  index 0). The records keep both.
- T5.19 and T5.1 are sequentially consistent observations. On the parent the link store and the link read are a
  data race, so the Java memory model permits the loss in more executions than the debugger can stage.

## Raw listings

Kept outside the checkout until the job writes its own under `runs/JOB/published-link-coverage/`.

| File under `~/.cache/in-the-loop/t5-vertx-6112/` | SHA-256 | What it shows |
|---|---|---|
| `parent.v2.StripedLockFreePool.javap.txt` | `a9bbdf9fa22206b8ddbc71cac5fa4adb36a43708183c29bf17d270b044a8b0ed` | parent, ordinary class: link store at 70, after the compare-and-set at 61 |
| `fix.v2.StripedLockFreePool.javap.txt` | `2d43440983bb8dfcd43f0e87579258bc3abc12ff03b64b064f60a244a3d39e4a` | landing, ordinary class: link store at 53, before the compare-and-set at 67 |
| `parent.v3.StripedLockFreePool.javap.txt` | `5aea5234a1a724c8941fd650f8a625586b96f2e8fa7c2764df2711422ab0ecfa` | parent, Java 21 class: the same indexes |
| `fix.v3.StripedLockFreePool.javap.txt` | `ca634fcebe476b523f84c58f68e5c248da06872d92b962fd1f2497c1ccc9a536` | landing, Java 21 class: the same indexes |
