# Review of the events run, and what `itl` costs to use

This page belongs to the run `events-review-refactor`. It reviews the commits of the
[events north star](../../briefs/accepted/getintheloop-events-north-star.md) run as they finish, and records the
refactors and optimisations made beside it in code that had already landed. The events run's workspace was never
used: its commits were read by revision, and exported to a scratch folder to be built and run there.

## Where the work stands

- **Reviewed:** events-run cycles 1 and 2, the nine commits `e27e3e78c2a1` to `059fd2a43e24`. Fourteen findings
  follow, six of them reproduced on a build of that tree. Cycle 3 was under way; its one commit so far
  (`3e9647ddf95f`) was read only where it touches the same files.
- **Measured:** what every `itl` command pays as the journal grows, and where the time goes.
- **Optimised, in landed code the events run does not touch:** `itl questions`, `itl ask` and `itl init` start in
  about a third of the time; reading a journal of 200,000 records takes 17% less and appending to it 14% less.
- **Left as findings:** every change that needs a file the events run has edited.

## Stopping point

The work has no natural end while the events run goes on: each of its finished cycles is owed a review. It is at a
resting point when every finished events cycle has findings here, each refactor taken is committed with the tests of
what it changed passing, and the list under [Next](#next) says what the following cycle takes. That is true now for
cycles 1 and 2. Not part of this run: editing any file the events run's commits change, the operational writer,
the live queue, promotions.

## Findings on the events run

Line numbers are those of `059fd2a43e24`, the end of cycle 2. *Reproduced* means the scenario was run against a
release build of the exported tree, in a disposable repository with its own state folder. Severity is for the
brief's own goals: **high** blocks a stated aim, **medium** fails in ordinary use at factory scale, **low** is a
weakness to fix when the file is next open.

| # | Severity | Finding | Commit | Where |
|---|---|---|---|---|
| E1 | high | Every append replays the whole journal twice, every read once | `b322e8c42055` (and the store before it) | `engine/cli/src/events.rs:97`, `engine/local/src/lib.rs` `indexed`, `append_with_head` |
| E2 | medium | One missing or undecodable payload fails every reader | `e27e3e78c2a1`, `7de376eb17bb` | `engine/local/src/payload.rs:14`, `engine/cli/src/sessions.rs:35`, `engine/cli/src/events.rs:13,60` |
| E3 | medium | A snapshot syncs every payload while it holds the live lock | `e27e3e78c2a1` | `engine/local/src/snapshot.rs:55-76` |
| E4 | medium | A reaction handler that returns nothing leaves a request with no outcome | `b322e8c42055` | `engine/python/itl_events.py:86-97` |
| E5 | medium | The writer and Java imports are one batch, and a cut cites every event | `ffce69a68dbe` | `llm-dlc/tools/factory_events.py:40-45`, `llm-dlc/tools/writer_events.py:122` |
| E6 | medium | An open claim side cites the review's last blocked attempt, whichever claim it served | `ffce69a68dbe` | `llm-dlc/tools/factory_events.py:232-233` |
| E7 | low | `itl replay` lists every application event; `log`, `why` and `compare` list every other extension | `b322e8c42055` | `engine/cli/src/report.rs:9-15,50` |
| E8 | low | `itl show` and `itl why` verify the journal again and decode every payload | `e27e3e78c2a1`, `7db874792ecc` | `engine/cli/src/sessions.rs:35,104,128` |
| E9 | low | A compatibility path for this run's own first demo, chosen by the text of an error | `059fd2a43e24` | `jobs/job_events.py:128-163` |
| E10 | low | The live queue's submit and collect code now hosts the observer | `ef4ec47eb902` | `jobs/pipeline.py:5439-5458,6323-6331,6610-6624`, `jobs/batch.py:307-314,408-415`, `llm-dlc/tools/loop_review/capacity_versions.py:188` |
| E11 | low | The private progress view is created readable, then restricted | `ffce69a68dbe` | `llm-dlc/tools/writer_events.py:229-234` |
| E12 | low | `itl` is found through `PATH` unless a caller says otherwise | `b322e8c42055`, `ef4ec47eb902` | `engine/python/itl_events.py:35`, `llm-dlc/tools/factory_events.py:282`, `llm-dlc/tools/sync_commands/writer.py:266` |
| E13 | low | The job view stops at the first row it does not expect | `ef4ec47eb902` | `jobs/job_events.py:187-199` |
| E14 | low | `JobCollected` carries the time the job finished | `ffce69a68dbe` | `jobs/job_events.py:104-107` |

### E1. Every append replays the whole journal twice, every read once (high)

`itl events append` opens the store with `Store::writer`, which verifies and decodes every frame and builds the
standard view, and `Store::append_with_head` then calls `Journal::resume`, which verifies every frame again before it
writes one. A read verifies once. Nothing is kept between two commands. The events run's results page says as much
("Every process still verifies the journal"); what it adds is a client that multiplies it: `Events.emit`
(`engine/python/itl_events.py:74-98`) is one process and one append for the event, and two more for each handler.

*Reproduced.* Release build of the events tree, events of about 240 bytes, one disposable repository:

| Records in the journal | One-event `events append` | `itl run -- true` | `itl events --json` | `itl log` |
|---:|---:|---:|---:|---:|
| 0 | 68 ms | — | — | — |
| 4,001 | 65 ms | 121 ms | 24 ms | 17 ms |
| 12,003 | 129 ms | 256 ms | 73 ms | 49 ms |
| 20,005 | 150 ms | 272 ms | 101 ms | 56 ms |

The fixed part is seven `fsync` calls for each append (the payload file, the journal when the writer reopens it,
the intent, its folder, the frame, the cleared intent, its folder). The growing part is the replay. In a benchmark of the
same code in memory, 200,000 records (59 MB) take 430 ms to verify, 90 ms to project, so 0.52 s for each read and
0.95 s for each append; hashing is 36% of a verification, decoding 33%, canonical re-encoding 17%.

*Failing scenario.* A producer that emits one event for each job step, with one reaction installed, on a journal of
200,000 records: three appends, so about 3 s for each event, and the cost of importing N events one at a time grows
with N². `writer_events.refresh` (`llm-dlc/tools/writer_events.py:222-236`) adds a full `history.read()` to every
emitted cut. The first north star's targets were a local start under one second and a million transitions a second.

*Suggested fix.* In order of value:
1. Verify once for each append. `Store::writer_with_history` has just verified these bytes under the lock it still
   holds; give the engine a way to open the writer on that verified history (or, at the least, to check only the
   hash chain to the pinned head, which is 36% of the cost) instead of a second full scan.
2. Keep a private checkpoint beside `tip`: the view at a head, rebuilt whenever it does not verify, so that a
   command reads the frames since the checkpoint and not the whole file. The engine's snapshot module already
   has the codec for a state at a boundary.
3. Let `Events.emit` record the request and the outcome of a reaction in one append when the handler is quick, and
   give `itl events` a way to read from an offset so that a projection reads what is new.

### E2. One missing or undecodable payload fails every reader (medium)

Labels, step links and application events live in side files named by their digest. `load`
(`engine/local/src/payload.rs:12-21`) fails when a file is absent, and `Details::read`
(`engine/cli/src/sessions.rs:30-53`) and `unpack` (`engine/cli/src/events.rs:60-77`) pass that failure to the whole
command.

*Reproduced.* One `itl run --label "first step" -- true`, then the one `data-…` file moved aside: `itl log`,
`itl sessions`, `itl show`, `itl replay` and `itl why HEAD` each print `itl: missing extension payload` and exit 2.
`itl withdraw` and `itl link --invocation` read the same details first, so a whole-session assertion can no
longer be withdrawn either. Moving the file back restores all of them.

*Reproduced, the compatibility case.* `itl snapshot` from the binary before this run copies `events` and `tip` and
knows nothing of payloads. Taken of a store that has one label, its copy cannot be opened by the new binary at all:
`itl replay DIRECTORY` and `itl sessions --offline DIRECTORY` exit 2 with the same message.

*By reading.* `Event` is `deny_unknown_fields` (`events.rs:13`) and a pack has no format marker of its own. The day
a later version adds one field to the envelope, every earlier binary fails to decode the pack, and with it every
command above, for the whole journal. The standard's own rule for an extension is the opposite: keep the reference
visible when the reader that understands it is absent.

*Suggested fix.* A reader reports a detail it cannot load as a gap on that record and goes on (the journal frame is
still verified); a pack names its format so that an unknown one is skipped as a whole and said; the envelope
tolerates fields it does not know.

### E3. A snapshot syncs every payload while it holds the live lock (medium)

Before this run a snapshot held the live folder's lock for one file copy and released it "before syncing and
verifying the private files", as its comment still says. It now builds the whole view under the lock
(`snapshot.rs:55`) and, still under it, writes each payload with `payload::save`, which syncs each file
(`snapshot.rs:69-76`, `payload.rs:33`). A recording waits two seconds for the lock and then gives up.

*Reproduced.* 1,800 runs with `--label`, then `itl snapshot` with two recordings started beside it: the snapshot took
8.4 s; `itl run --events -- true` exited 2 with `skipped launch for --events (lock acquisition failed because the
operation would block)`, and a plain `itl run -- true` ran its program but lost the recording (`capture gap`). With
700 labels the snapshot took 1.6 s and both recordings waited and succeeded: the threshold on this machine is near
900 payload files, lower on a slower disk.

*Suggested fix.* Under the lock, copy bytes only (or link them: the files are immutable and named by digest); sync
and verify after the lock is released, as the journal copy does. Packing details as application events are packed
would also take the count of files down by orders of magnitude (E8).

### E4. A reaction handler that returns nothing leaves a request with no outcome (medium)

`emit` records `Requested`, calls the handler, and records `Completed` with whatever the handler returned as the
event's `data` (`itl_events.py:97`). The journal accepts only a JSON object there.

*Reproduced.* `history.subscribe("docs", "Edition", "notify", lambda row, token: sent.append(token))`, then one
`emit`: the handler runs, the append of `Completed` fails with `invalid type: null, expected a map`, and `emit` raises
`ValueError` after the side effect. The journal holds `Edition` and `Requested` and no outcome. A second `emit` of the
same event returns normally and runs nothing, by design, so the request stays open for good.

*Suggested fix.* Take `None` as an empty result and refuse any other non-object before the handler is called or
record it as `Failed` with the reason; if recording `Failed` itself fails, raise the handler's error, not the
recorder's (`itl_events.py:94-96` hides it today).

### E5. The writer and Java imports are one batch, and a cut cites every event (medium)

`Group.flush` sends every row it holds in one `events append` (`factory_events.py:40-45`); the collector's import
is the only one that sends 512 at a time (`job_events.py:151`). `writer_events.snapshot` ends with one
`DeliveriesObserved` whose inputs are every event of the scan (`writer_events.py:122`).

*Reproduced.* A synthetic writer scan through `writer_events.snapshot` and `Group.flush`: 3,000 events import; 9,000
fail with `at most 4095 application events per group`; 30,000 with `event batch exceeds 8 MiB`. Splitting the batch
would not be enough: a cut with about 29,000 inputs is larger than the 1 MiB an event may be, and each later cut
names every earlier event again, so storage grows with the square of the history. This repository has 9,561 refs
under `refs/itl/` today; the status command that "reads a saved ITL cut without a writer database" has been shown on
demonstration cuts (eight observations in the companion example, 56 in the whole demonstration).

*Suggested fix.* Send a group in pieces (its rows are already in dependency order), and let a cut cite the previous
cut and the events since, with `progress` folding the cuts, or cite the scan by its `through` and a digest.

### E6. An open claim side cites the review's last blocked attempt (medium)

In `Java.collect`, a reviewed side with no matching worker output takes `blockers[-1]` as its input
(`factory_events.py:232-233`): the last attempt of the whole review that was pending or had no execution, whatever
claim that attempt was to serve.

*Failing scenario.* A review with two attempts, job A pending for claim 1 and job B collected without an
execution for claim 2, and both claims open. The history says claim 1 is open because of B. Followed from claim 1
with `itl events --from`, a reader arrives at the wrong job, and a rule that asks "which claims does this blocker
hold up" counts one it does not.

*Suggested fix.* Cite a blocker only when the plan's rows tie that attempt to the claim and side; otherwise record the
side with no input and say in its data that the reason is not recorded.

### E7 to E14, briefly

- **E7.** `report::replay` ends by printing every application event (`report.rs:50`). *Reproduced:* 20,017 lines and
  1.48 MB on the journal of 20,005 events, where the useful answer is one count and the problems. The same shape
  was there before for every other extension: `issues` prints one `extension at N ID` line a record. The events
  run silenced its own two topics (`report.rs:9-15`); `itl log`, `itl compare` and `itl replay` still print a line
  for each declared dependency, which every `itl run --uses` writes. And a binary from before this run, which
  knows neither new topic, prints 1.77 MB from each of `itl log`, `itl why`, `itl compare` and `itl replay` on that
  journal: it stays correct and stops being readable. *Fix:* one line with counts by topic, or by source and kind;
  the listing stays with `itl events` and `itl impact`.
- **E8.** `itl show` and `itl why` call `store.history()` for the workflow (`sessions.rs:104`), a second full
  verification, and `events::uses` (`sessions.rs:128`), which loads and decodes every application pack to count
  references to one session. `Details::read` opens one file for each label and link (`sessions.rs:35`). *Fix:* build
  the workflow from the history the store verified at open; pack details; count uses from the journal's own records.
- **E9.** `_keep_request_inputs` exists for journals written by this run's cycle 1 demo, which no release ever
  wrote. It is entered when the CLI's error contains the words `conflicting occurrence` and reads the whole history
  again. *Fix:* drop it, or make it a migration someone runs once; a conflict should come back as data, not prose.
- **E10.** No breach of the brief's boundary was found: with `ITL_EVENT_CLI` unset the edited paths read as
  behaviour-preserving (the early return of `cmd_submit` moved outside the lock; `collect_locked` takes a list), and
  the observer writes only private ITL state. Three things for whoever lands it. The variable is inherited, so
  `itl run --events -- AGENT` switches the observer on for every `pipeline.py submit` and `collect` in that
  process tree, each then paying E1's cost after its locks are released. The three hooks catch `ImportError`,
  `OSError` and `ValueError` only, so a record of an unexpected shape (`KeyError`, `TypeError`) fails a submission
  whose map is already written (`batch.py:408-415`): catch everything at a telemetry boundary. And the runner's
  fingerprint changed, with a new entry in `capacity_versions.py:188` that says "no admission or clock changes": true
  by reading, and worth a replay before the next capacity review trusts it.
- **E11.** `refresh` opens the view's temporary file with the default mode and restricts it afterwards. *Fix:* create
  it with mode `0o600`.
- **E12.** `Events()` runs `itl` from `PATH` by default; `Events.launched` and `job_events.destination` require an
  absolute path, and `catalog.rs` says never to search `PATH` for a second `itl`. *Fix:* one rule.
- **E13.** `progress` raises on the first unexpected row (`parent, = row["inputs"]`, `data["returned"]`), so one
  foreign event under `jobs/direct` breaks `factory_events.py jobs` for every job, where its docstring promises
  gaps. *Fix:* collect them as gaps.
- **E14.** The event named `JobCollected` has `occurred` set to the job's finish time, and `ReceiptStored` carries the
  collection time. *Fix:* name the first for what its time means.

## What `itl` costs, measured

| Path | Before | After | How |
|---|---:|---:|---|
| `itl questions list`, `inspect`, `--help`; `itl ask --help` | 130 to 159 ms | 50 to 55 ms | [The build compiles the embedded catalog](#the-build-compiles-the-embedded-catalog) |
| Project a 200,000-record history into the standard view | 85 to 96 ms | 43 to 52 ms | [Lookup tables hashed, IDs without allocation](#lookup-tables-hashed-ids-without-allocation) |
| SHA-256 of the journal's 59 MB | 153 ms, 383 MB/s | 127 ms, 464 MB/s | [Rounds unrolled](#sha-256-with-its-rounds-unrolled) |
| Verify a 200,000-record journal (`recover`) | 424 to 431 ms | 375 to 383 ms | both |
| One read at 200,000 records (verify, decode, project) | 515 to 518 ms | 421 to 434 ms | both |
| One append at 200,000 records (two scans and a projection) | 939 to 950 ms | 796 to 817 ms | both; the second scan is E1 |

Machine: AMD EPYC 9V74, release builds, best of five in memory for the journal rows, three runs each for the
commands. The journal benchmark is a scratch crate outside the checkout; the two tests added to the repository
are named under the headings below.

### The build compiles the embedded catalog

`itl questions`, `itl ask` and `itl init` run a Python interpreter on six embedded sources, about 10,600 lines, and
compiled all of them at every start: 90 of each command's 150 ms. `engine/cli/build.rs` now compiles them once, at
build time, with the builder's `python3`, and the launcher in `engine/cli/src/catalog.rs` takes a module's code
only when the interpreter is the very build that made it (its version string and bytecode magic) and the code's
recorded source digest equals the digest of the embedded source it is about to stand for. Any other interpreter,
and a build made without Python, compiles at start as before. Nothing is written at run time, the sources still
cross the pipe for their digests, and the `implementation` an answer records is unchanged. The binary grows from 4.6
to 5.7 MB.

The test `catalog::tests::the_build_compiled_each_embedded_module_for_this_interpreter` guards the cost and not a
behaviour: it fails when the build's code would not be taken (wrong interpreter tag, a missing module, a digest that
differs), which is the way this optimisation would silently stop working, and checks that both paths print the same
bytes. It asserts no timing; it prints both (46 ms and 109 ms in the debug build).

### Lookup tables hashed, IDs without allocation

The standard view kept every record in an ordered map that is only ever looked up by ID, and the set of accepted IDs
likewise; both are hash tables now (`engine/standard/src/view.rs`). An `Id` was decoded through an owned `String`
and encoded through `format!`; both directions now work on a 32-byte stack buffer
(`engine/standard/src/model.rs`), with the same text, the same errors and the same `Display`. Iteration order was
never observable for either table.

### SHA-256 with its rounds unrolled

Every frame, payload and fingerprint goes through the engine's own SHA-256 (`engine/src/digest/sha256.rs`), which
was 36% of a verification. Its compression function now keeps a rolling window of sixteen schedule words in place of
the table of 64 and runs eight rounds at a time with the working words renamed instead of moved: 464 MB/s where it
was 383, in safe Rust and with no dependency. The engine had no test of its digests against anything but
themselves, and a digest that only agrees with itself would orphan every journal written before; the one test
added checks published digests at each padding boundary and over a million bytes.

What these do not reach is the shape of the cost. A verification is hashing (now 33%), JSON decoding (35%) and
canonical re-encoding (15%) of every byte ever written, and the journal's format fixes the last two. Two proposals
follow from that, neither applied:

- **Hardware SHA-256.** The CPU's SHA instructions would give about four times the 464 MB/s and take a quarter off
  every verification. They need `unsafe` or a dependency, and the engine forbids the first and has none of the
  second. A decision for a person.
- **The store, not the codec.** E1's fixes are worth more than any constant factor: one scan for each append is 45%
  off every recording at any size, and a checkpoint takes the cost from the size of the history to the size of what
  is new. Both are in `engine/local/src/lib.rs`, which the events run edits.

## The `itl questions` command line

A first pass over the verbs and flags is under way and is not in this commit. This section is written when it is
committed.

## Next

1. Review events-run cycle 3 and whatever follows, starting after `059fd2a43e24`.
2. Continue with the `itl questions` command line, then the remaining stdlib imports at the catalog's start (about
   29 ms of the 50 that are left: `json`, `tempfile`, `subprocess`, `argparse`'s colour support).
3. When the events run has ended and its line has landed: E1's two store changes, with the benchmark, as the first
   refactor that may touch `engine/local`.

## Reproduce

```sh
# the startup guard, with both timings printed
cd engine && cargo test --locked -p itl --bin itl -- --nocapture catalog
# the tests of what changed
cd engine && cargo test --workspace --locked
cd engine/python && python3 -m unittest -q test_catalog test_questions test_support test_inference
```

The findings were reproduced with `git archive 3e9647ddf95f engine jobs llm-dlc/tools | tar -x` into a scratch
folder, `cargo build --release -p itl` there with a target folder of its own, and a new `git init` repository with
`XDG_STATE_HOME` set to a folder made for the purpose.
