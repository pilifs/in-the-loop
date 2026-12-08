# Vert.x #6112: evidence notes

Position `t5-vertx` of round 1 of the concurrency transfer campaign. Parent `bbcaea29509111af4e830d6f0635a40f24582312`,
landing `064ee057242bae94eb9268b26045055a7ad179de`. [Brief](pr-vert-x-6112-5bcd79abdd40-brief.md) ·
[Plan](plan.json) · [Case card](../../../../../experiments/concurrency-transfer-10/cards/t5-vertx-6112.md) ·
[Registration](../../../../../experiments/concurrency-transfer-10/registration.md)

## Where this case stands

Final for round 1, in one leg. Plan revision 1 (23 claims, one maintainer question) was registered before any
history ran. One job, `20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530`, passed, and the [review](review.md) is published from it.

- **Finite rows:** 40 of 40 original-JVM observations (20 histories on each pin) came back as registered.
- **T5.7, T5.8, T5.9:** open on both revisions at the frozen library's first stop; 0 states, 0 transitions. T5 is
  not a core transfer in round 1, and the memory-model row is open.
- **Registered defects:** T5.10 and T5.22 observed the same on both revisions.
- **No further leg is asked for.** The campaign's row is [`first-attempt.json`](first-attempt.json).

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
observations ran on that class path. A change to the worker is kept as a proposal, not applied:
[`proposals/79bb703be830…/`](proposals/79bb703be83096d6d4a1b025620b05647616612b3cd41fc32e4ece03626a3d38/proposal.json),
on base `746b2621b9d7`. It makes `project_worker.run_public` look for an entry that is in neither the kept jars nor
the bundle in the trees the task's operation holds at its door (`door.held`), by the registered digest. **Admits:**
a class path entry the receipt's scope records with no place in the bundle. **Control:** a file of that name with
another digest, or in no held tree, is refused with the same message as before. **Tried:** the lookup alone, on
this case's operation and produced tree (each of the three jars found by its digest, a wrong digest refused). Not
tried in a job, and `jobs/classpath.py lay` is not changed by it.

## What was done before the job, in order

1. Read the brief, card, registration, fork record, plan, routing and handoff.
2. Took both pins' sources from the local mirror and the four pool classes from the setup's cached archives; their
   digests equal the brief's table. Disassembled them into files and read the two methods index by index.
3. Wrote the frozen-library adapter and probed it on the cached classes (above).
4. Found the class-path limitation; wrote the 36-entry document.
5. Wrote the caller and compiled it against each pin's laid class path. No history ran.
6. Registered plan revision 1 (2026-12-08T14:11:30Z, `afterEvidence: false`).
7. Harness check on the cached archives: 40 of 40 lines as registered, 15 s in all. Not evidence: the job's own
   rebuilt archives are. No harness correction was needed.
8. Wrote the job step, queued the job, committed (jj change `pnmpytzlovyx`). The job started 40 s after the commit
   announced it and was collected within the leg.
9. Published the review from the collected result (it is on another head; the publisher laid its outputs here by
   digest), wrote `first-attempt.json`, the proposal and the fork story.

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

## What was observed

Job `20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530`: passed. Step 57.1 s, elapsed 70.0 s, preparation 12.8 s, CPU 109.6 s, peak memory 1,145,815,040 bytes.
Written 14:13:56Z, announced by the commit 14:15:52Z, started 14:16:32Z, finished 14:17:42Z (2026-12-08). Source
commit `746b2621b9d7c02ab34667c87ab8355e9b9ce0c4`. Its receipt is
`verification/assembly/attempts/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530.001.1c6bb4/receipt.json` (SHA-256
`cf76bece92a726bb5b38631b10c7005e1e6e6771d90c030fefa2923e0c0f6b3f`), in the collecting commit `73232592ef9c`. The job
rebuilt both archives with the bytes the setup recorded (parent `7ed38a615b67…`, landing `9928b26cdfc9…`).
[Observations](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/observations.json) · [First stops](runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/first-stop.json)

| Claim | Parent | Landing |
|---|---|---|
| T5.1 acquire inside the window | `acquire=B`, `chain=[]`, `drain=fresh`; held at 64 with `head=B,link=null` | `acquire=B`, `chain=[A]`, `drain=A`; held at 70 with `head=B,link=A` |
| T5.2 release returns first | `acquire=B`, `chain=[A]`, `drain=A` | the same |
| T5.3, T5.4 serial | B then A; A then B | the same |
| T5.5 empty stack | `acquire=B`, `chain=[]`, `drain=fresh` | the same |
| T5.6 stale release | `acquire=A`, `chain=[B]`, `drain=B`, `extra=fresh`; first compare-and-set failed (74), second succeeded | the same; at the failed stop the unpublished node's link was the stale A, rewritten on the retry |
| T5.12 to T5.17 (Java 21 class) | as T5.1 to T5.6 | as T5.1 to T5.6 |
| T5.18 stale acquire | first compare-and-set failed (59), then B; `chain=[A]`, `drain=A` | the same |
| T5.19 link read after the store | link read `null` at Q's first look, `A` after P returned; `acquire=B`, `chain=[A]`, `drain=A` | link `A` both times; the same result |
| T5.20 singleton, virtual thread | `acquire=B`, `chain=[]`, `drain=fresh` | `acquire=B`, `chain=[A]`, `drain=A` |
| T5.21 singleton, serial | B then A | the same |
| T5.10, T5.22 three stripes | `size=0`, `stats=[0,0,0]`, `fourth-stripe=R`, `drain=R` | the same |
| T5.11, T5.23 four stripes | `size=1`, `stats=[0,0,0,1]`, `fourth-stripe=R`, `drain=R` | the same |
| T5.7, T5.8 | open: `jdk-summary`, `AtomicReferenceArray.get` at index 22 of the release | the same |
| T5.9 | open: `memory`, the read-source route does not admit the class | the same |

The frozen routes' records in the job equal the probe's: 2 of 45 and 2 of 38 instructions stepped, on both pins
and both bindings. The job checked the seven frozen files it loads that the baseline lists against the baseline's
digests: all equal.

**The frozen check at the job's source.** `git diff --stat 4df18de2034a… 746b2621b9d7… -- lib/src lib/python
examples/tools/targets` is not empty: `examples/tools/targets/test_workflow.py` and `lib/src/jbmc.rs` differ, through
`aaad2f75cf` and `9a6b7089c4` on the line, not this case. This attempt loads neither. The six publishers are
unchanged. Whether the attempt counts as frozen is the parent's to say, as in the Pulsar and Hadoop cases.

**Case-local effort.** Adapter: two files, 359 lines. Observer: three files, 911 lines. Shared files changed: none
(one proposal). Legs: 1. Harness corrections: 0.

## Raw listings

| File | SHA-256 | What it shows |
|---|---|---|
| `runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/published-link-coverage/parent.ordinary.javap.txt` | `6992b2a76017cf8956be13469fc23135efa78af7533cbd4db14e468bc482950a` | parent, ordinary class: link store at 70, after the compare-and-set at 61 |
| `runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/published-link-coverage/fix.ordinary.javap.txt` | `a81e1e9513671f3343970b3a1050d65e1ff4ce8ba48c644bdfb32ff7d3953142` | landing, ordinary class: link store at 53, before the compare-and-set at 67 |
| `runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/published-link-coverage/parent.v3.javap.txt` | `adb6ee167fbc715befee47a216f7f39a7e67967d1f9b981d52da32fbf8798126` | parent, Java 21 class: the same indexes |
| `runs/20261207-224001-pr-vert-x-6112-5bcd7-review-435a1530/published-link-coverage/fix.v3.javap.txt` | `99f9a25989b89aa7223199c9cf17e835502f2a9e7e9896010f7b6ec765095f05` | landing, Java 21 class: the same indexes |

The listings read before the job, with line tables, are outside the checkout under
`~/.cache/in-the-loop/t5-vertx-6112/` (`parent.v2…`, `fix.v2…`, `parent.v3…`, `fix.v3.StripedLockFreePool.javap.txt`).
