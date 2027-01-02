# Reopen a session owner in a fresh process

The [owner facility](../build/publication/sessions/session_owner.py) continues the [commit rehearsal's](session-commits.md) capture
after the process that held it is gone, and takes a snapshot of it while capture goes on. It is off: no command,
setting, hook or live journal selects it. Only the [tests](test_session_owner.py) and their
[made-up processes](../build/publication/sessions/session_owner_fixture.py) call it, in a scratch folder that holds every home, state, store and
cache of parent and child. The existing `Captures` and `Commits` are used as they are.

## What a fresh process may rely on

Three durable records, and nothing a former process held in memory.

| Record | Holds | Its own fence |
|---|---|---|
| The ITL journal | the shared `Cut…` facts | compare-and-set on the head; an exact repeat under the same ID leaves one event |
| The Git writer | requests, receipts, the line | the writer's lock; one attempt is answered once |
| Private custody | `custody.sqlite`, both segment stores, the originals | the owner generation, described below |

The **recovery boundary** names a position in each at one moment under the owner's fence:
`{form, repo, generation, journal: {seq, digest}, git: {journal, line}, policy: [edition, …]}`.
Everything through it must come back byte for byte. Everything after it is recovered by a verified catch-up or
named as not recovered. Effects stay paused until the three agree and the process holds the generation.

## Create, reopen, restore

- `create(top, repo, current, policies=…)` refuses a place that holds any protected state (`not-empty`).
- `reopen(…)` never creates a table, a journal or a database. It checks, in this order: the process's mask and
  owner-only files without links (`unprotected-process`, `unprotected-state`), the owner's row against the
  caller's repository and workspace (`wrong-owner`) and the schema (`wrong-custody`, `missing-custody`), the
  journal (`missing-journal`, `journal-behind`, and `wrong-journal` for one that is as long as custody saw it
  but holds other events), and the policy editions of the journal's cuts and of custody against the history
  the caller keeps by itself (`policy-history`). Only then it takes the next generation.
- `restore(chain, top, …)` wants an empty place and the name of each snapshot from its keeper. Where the boundary
  names Git's refs, a checkout must not be there (`not-empty`), the snapshot must hold Git's objects, and the
  restored refs must be at the boundary or ahead of it (`git-behind`). It ends in `reopen`. A restore that stops
  takes away what it made, so the place is as empty as it was.

A reopened or restored owner is **paused**. `inspect()` reads only. `establish()` compares custody with the
journal, verifies every sealed cut, rebuilds the running hash of each original from the stored chain and only then
lets effects go on. Until then `reconcile`, `flush`, `book`, `authorize` and `verify(materialize=True)` raise
`Paused`.

| `establish` refuses with | Meaning | An operator |
|---|---|---|
| `journal-behind` | custody marked events as sent that the journal lacks, or the journal is shorter than custody saw it | restores the right journal. Nothing refills it from custody |
| `journal-conflict` | an unsent event's ID is in the journal with another content | stops and looks: two histories have met |
| `journal-ahead` | the journal has cuts or preparations this custody never held | restores the next increment, or accepts each by its ID (`accept_after`) |
| `missing-cut` | a sealed cut no longer restores from the segment store, or custody lost or changed the row of a cut it put into the journal | restores a snapshot, or accepts each by its ID (`accept_missing`) |
| `missing-alias` | a sealed cut or a preparation names an alias custody lost | restores a snapshot |
| `damaged-preparation` | a preparation is not what its identity says, or pins a cut custody no longer holds | restores a snapshot. The report names the Git revision |

`establish` is all or nothing. It asks the generation and the lease before its first write, and an owner that
stops halfway is as paused as it was.

Two cases are kept apart. An **unavailable new append** (the journal or Git can't be written now) loses nothing:
the outbox keeps the events and their IDs. A **missing old cut** is named, never returned and never authorized
again, whatever the policy is by then.

What `establish` repairs by itself, because nothing new is decided by it:

- An event that reached the journal without its acknowledgment is marked as sent. A waiting one is sent under its ID.
- A Git outcome in the journal for an attempt custody had requested is taken back under its original identity
  (`adopted`), so a landing acknowledged after a snapshot's boundary is not observed a second time.

`Commits.recover()` runs after that, unchanged. It can register a preparation that was already durable. It never
admits one. An attempt Git refused stays refused. A waiting intent under a superseded policy is not sent.

## The fence

- **Generation.** `owner.generation` only grows. Every connection of an owner carries triggers that compare it
  inside each write's own transaction, so a former owner fails in the database (`Fenced`), not only in Python.
  `guard()` asks the same before the journal, before each Git request and admission, and before bytes leave.
  Every entry of the commit adapter from `owner.book(…)` and the retry of owed originals ask it first, so
  neither writes a row for an owner that is paused, passed or out of its lease.
  The plain `Captures` has the same method and it asks nothing, so a reader of protected bytes calls
  `owner.guard()` when it opens and before each block without knowing which owner it has.
  The adapter's fence asks once more inside the writer's lock. An admission that is stopped there is a refusal
  of the writer, and the next owner asks again on purpose (`submit_prepared(…, replaces=…)`).
- **Lease.** A lock file per generation shows a live holder: a dead process cannot keep it, and `reopen` beside a
  live one is `Held`. A holder that stands still is passed with `takeover=True`, or without it once its lease
  has run out, where a `term` was given. Working renews the lease. A holder whose lease ran out stops by itself
  (`Stale`), whether or not anybody has taken over.
- A former owner can still deliver rows custody already holds, since the journal and Git take them by ID. It
  delivers what the next owner would, and the ID makes it one.

## Snapshot and catch-up

1. `checkpoint(folder)`, under the fence and briefly: flush, read the journal's position and Git's two refs, take
   `custody.sqlite` with SQLite's online backup. This is the boundary.
2. Without the fence: `itl work backup` for the journal, each stream of the segment stores under its own shared
   lock with its index through SQLite's backup, and `git bundle --all`. If a writer of a stream was killed in the
   middle of a write, its rollback is finished first, as every reader of the store does. Capture goes on. What it adds meanwhile is
   after the boundary.
3. Every sealed cut of the copied custody must restore from the copied store. Then the manifest lists each file
   with length and SHA-256. Its own SHA-256 is the snapshot's name. Keep the name where the copy can't change it.
4. `checkpoint(folder, previous=(folder, name))` names its predecessor and must continue it (`broken-chain`).
   Every snapshot is whole, and the one that names a predecessor is checked like any other. `restore` takes a
   chain, oldest first, checks each name and each link, and restores the last. It stops at a wrong name, a broken
   link or a changed file before it writes anything.
5. A snapshot whose maker died has no manifest, so no name.

Restart after a crash, in a fresh process: `reopen`, `establish`, `owner.book(authority, services)`, `recover()`,
then capture. After the loss of the host: `restore` with the kept names, then the same.

## What the landing showed

The reviewed revision `2569749ff14a` was built on `999e9a14bf00`. Meanwhile `6014871287a4` had landed: since then
`Commits.archive_source` returns a [source that is read in pieces](../build/publication/sessions/session_archive_source.py) and closed,
no longer one buffer. Joined on the line at `2bce0bf86045`, the test of a waiting transfer failed, also on the
retry, because it still asked the result for all its bytes at once. The other 30 tests passed there. Only the
test was out of date: the new source asks `owner.guard()` when it opens and around every read, and a reopened
owner answers. The test now reads the pieces through `reader(subject)`, and it opens a source, lets a later owner
take over and shows that the next read is refused (`esc-84ee34e0cbbe4a0691d7adaba866a59b`).

## Limits and what stays open

- The disposable owner and short histories of [session form 1](session-events.md) only. `position` and `extends`
  read the whole prefix. A continuation format can replace both; a position must be verifiable against the journal
  alone. ITL's `restore` gives the journal a new head, so a position is compared by its digest.
- **A later snapshot costs as much as the first.** The originals are rows of `custody.sqlite` and the rendered
  segments are rows of each stream's index, and both databases are copied whole. Leaving out the files a
  predecessor holds unchanged was built and measured on a made-up session of 449 KB in ten cuts: the base wrote
  1,189 KB, and the next one after one more line wrote 1,190 KB and left out 6 KB. So it was taken out again.
  Peak scratch is the size of the copy, here 2.7 times the source. `restore` also stages the journal's backup and
  the Git bundle once.
- A restore continues from the snapshot's generation. A process of the lost host is taken to be gone with its
  lock files.
- After `accept_after`, a stream whose head in the journal is ahead of custody is not captured again
  (`stream-ahead`), and no capture runs while its source is among the inputs. The journal would refuse the new
  cut, and its events would keep every later flush from passing. The other streams go on once that source is
  gone. The acceptance is not stored: each `establish` asks for it by name. Repairing such a stream is a
  migration and not built here.
- ITL starts a restored journal paused for claims. Nothing here activates it.
- Two checks have no test of their own: `restore` holds the journal against the boundary once more after `reopen`
  held it against custody, and `reopen` refuses when another process already holds the lock file of the next generation.
- The archive service is a stand-in in these tests: its journal facts are written by hand and nothing is sent.
  A kill around a real transfer needs a store that outlives the process.
- Restoring to another place, migration, switching and rollback are not this facility's. Nothing here is live.
