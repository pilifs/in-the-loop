# Share work between checkouts

`itl work` keeps events, work and commands in one journal that every checkout of a repository uses.
What a session did still goes to its [worktree's own journal](../local/README.md). Put something here when another checkout has to act on it.

[Interactive pairs](../../../factory/pairs.md) use the shared journal for assignments, review handoffs and advice.
The sender queues a note and the recipient chooses the break at which it can arrive.
The Python writer remains authoritative for landing commits.

## Use it

```sh
itl work init
itl work kinds update
itl work --help
```

The help lists every command, change and exit code. From Python, export the [client](../python/itl_work.py) with `itl python --work DIRECTORY`.

```python
from itl_work import Work, claim, record, service, settle

me = service("review-worker")
work = Work(by=me)
work.apply(record("report-7", "ReportReady", 1, "report/7", {"file": "r7.json", "run": "run-7"},
                  actor=me, inputs=["run-7-ended"], consumers=["review"]))
held = work.one(claim("review", seconds=300))
for item in held["work"]:
    review(item["event"]["data"], previous=item["previous"])
    work.apply(settle("review", item["event"]["id"], held["claim"], "done"))
```

- An **event** is saved once and handed to **consumers**. Each consumer's copy is separate work.
- A **command** is an event that expects an answer. The latest one issued for an **item** is selected, and its generation counts up. Pass the generation you saw as `expect`, and only one of two competing callers succeeds.
- **Keys** such as `run` or `commit` are how an event is found later. Its kind says which facts they are.
  The journal also indexes `kind`, `item`, `actor` for the ID of whoever did it, and `input` for the events it is based on. A grouped claim takes all due work for that consumer that shares the first due event's value for the chosen key.
  Lists accept one value per key. For example, `--kind Note` and `--key kind=Run` conflict.
  Put all options before `--` to look up an event or item prefix that starts with two dashes, as in `itl work show -- --help` or `itl work list --items -- --no-data`.

How long to wait before a retry, which errors are temporary and who may activate work are decisions for the caller.

**With many requests** start one program for all of them. Each still gets an answer of its own, and others can write in between:

```python
with work.writer() as writer:
    for row in rows:
        writer.apply(record(row["id"], "Row", 1, "import", row["facts"], actor=me, inputs=[]))
```

This keeps `itl work apply --stream` open, which reads a request from each line. Programs that write at the same moment share their waits for the disk,
so 32 of them take about as long as two would.

## Ask about one moment

Two commands can see two different moments. `itl work ask` answers several questions about one:

```python
told = work.ask({"item": "run/7"}, {"list": {"consumer": "upload", "open": True, "data": False}}, {"value": "polling"})
run, uploads, polling = told["answers"]
```

`head` and `seq` say which moment it was, for the [checks](#decide-on-what-you-read) of a decision. `itl work ask --help` lists the questions.
A list can start with the newest event, take several states or everything `open`, and leave out what the events say. `show`, `list` and `status` ask one question each.

## Decide on what you read

Others can write between your reading and your request. Say what your decision rests on, and it is refused if that moved.
Then read again and decide anew.

| Check | Refused with | If |
|---|---|---|
| `{"item": "run/7", "generation": 3}` | `generationMoved` | another command was selected for the item. 0 says that there was none |
| `{"name": "polling", "generation": 2}` | `generationMoved` | the value was set again |
| `{"command": "c-1", "state": ["recorded"]}` | `stateMoved` | the command is in another state |
| `{"event": "e-1", "consumer": "upload", "state": ["retry"], "try": 2}` | `stateMoved` | the consumer's work is in another state, or at another try if you give one |
| `{"keys": {"commit": "4c1d…"}, "after": 120}` | `newerEvent` | an event with all these keys came after number 120, such as `seq` in the answers |

```python
work.apply(check(item="run/7", generation=run["generation"]), record("d-1", "RunEnded", 1, "run/7", actor=me, inputs=["e-1"]))
```

A check records nothing and leaves everybody else free to go on. Put it before the changes that rely on it, since each change sees the ones before it.
What no event could ever match is refused, since such a check would always hold: a key that nobody declared for that kind, a value that its type does not allow, such as a short commit ID, or a number that no event has yet.
The same goes for lists, where it would look like an answer.

For a decision that rests on everything, pass `head` as `expect`. Any other write then stops it.
While three programs wrote without a break, such a decision never got through in ten seconds. With a check it did at the first try.

## What every event says

| Part | Meaning |
|---|---|
| `id` | A name the recorder makes from what happened. A second attempt then finds the first |
| `kind`, `version` | Which [declaration](#say-what-an-event-may-hold) it follows |
| `item` | What it is about, such as `report/7` |
| `actor` | Who did it: an agent, a service, a person or `{"kind": "unknown"}` |
| `inputs` | The events it is based on, always given. Only a kind for something from outside may have none. One in another journal is `{"in": JOURNAL, "id": EVENT}`. `--key input=EVENT` finds both by the ID, so look at `inputs` if the journal matters |
| `occurred` | When it happened, if the source says so. `itl` never guesses it from the time of recording |
| `data` | The declared facts |

A second event with the same ID has to have the same kind, version, item, inputs and data. Another time or actor does not make it a different event, and the first ones stay.

Each request also says who asks. `itl` recognizes an agent by the client that runs the command, and a person by the terminal.
Everyone else gives `--by service:NAME`, `person` or `unknown`. `itl work show EVENT` prints this under `recorded`, with the time and the version of `itl` that wrote it.
With `ITL_HOOKS=off`, `itl` names nobody by itself and refuses a request that does not say who asks. An agent then gives `--by agent`, or a program `by=AGENT`, and `itl` still finds the client and the session ID.
In a request for `apply` that is `"by": {"kind": "agent"}` and nothing else. With one more field, even `null`, it is refused, since a program that looked for an ID and found none would get the name of whoever started it. An event still needs its own full `actor`.
Queue runs, the job runner and sessions that somebody leaves out all have that switch. An agent can have started the runner, and its jobs must not get that agent's name by accident, since it could never be removed.
`call` there is the event that starts the agent's tool call or the `itl run` around the command. That event is in the journal of some checkout.
It is missing if the client gives its commands no ID, as Claude Code does.

## Say what an event may hold

The journal refuses an event of a kind it does not know, or with a fact that its kind does not have. Nothing else in that request is recorded either.
Kinds are declared in `.itl/events/AREA.toml`, one table for each, and reviewed like code:

```toml
schema = "itl-events/v1"

[ReportReady]
version = 1
role = "outcome"
says = "A report can be reviewed"
facts = { file = "path", run = "name" }
optional = { failed = { list = "name" } }
keys = { run = "run" }
```

| Entry | Meaning |
|---|---|
| `role` | `input` for something from outside, `decision` for what somebody decided, `outcome` for what came of it. Only an `input` may have no inputs |
| `says` | One sentence for a reader. It can be reworded |
| `facts`, `optional` | The facts an event must have, and those it may have, each with its type |
| `keys` | Names for lookups, and the fact each one is. `--key run=run-7` finds the event above |
| `latest = true` | An event of this kind becomes the latest of its item, as in `itl work show --item`, unless an earlier one has a higher `generation`. All such kinds count together |

| Type | A value |
|---|---|
| `name` | Up to 1,024 ASCII characters without spaces |
| `path` | A file within some folder. Its name has no spaces, so a program whose files have some writes `%20` |
| `git`, `digest` | A Git object ID, a SHA-256 |
| `time` | `2026-12-23T03:33:20.125Z` |
| `number`, `flag` | A whole number, true or false |
| `event` | The ID of an event |
| `["done", "failed"]` | One of these words |
| `{ list = TYPE }`, `{ map = ["name", TYPE] }` | Several values. A map goes from a `name`, `path`, `git` or `digest` |
| `{ facts = {...}, optional = {...} }` | A group of facts |
| `{ elsewhere = "error-text" }` | `{"in": PLACE, "id": NAME}` for something that is kept in another place |

**No type takes free text.** What is recorded here can never be removed. Keep an error message or an answer where it can still be redacted, and say where with `elsewhere`.
Only a `path` can have letters of any language, so a sentence in one that uses no spaces would pass as a file name.

Neither these files nor their folders can be symbolic links, since what they name is not reviewed with the checkout.
The journal keeps a copy of each version, and the copy counts. Checkouts can have different files.

```sh
itl work kinds check     # Compare this checkout's files with the journal. Exits with 1 if the journal lacks something
itl work kinds update    # Copy what is new into the journal
```

Run `update` once a change has landed, and only there, since an older checkout would put older words back. A version in the journal never changes. For other facts, raise `version`, and older events keep theirs.
There is no other way to declare a kind. `check` also names those that the journal has and no file here does.

## What a caller can rely on

- All changes of a request happen together, or none do.
- After exit 7 or a timeout, repeat the request with the same ID. It takes effect once. The Python client repeats it by itself.
  The client also retries incomplete replies and replies for a different request. If the outcome remains unknown, send `Unrecorded.request` again with `work.send`.
- A repeat is never refused. It returns the head, event numbers and generations of the first time. A caller who passes one on as `expect` is refused if anything came in between.
  Three things are told as they are now instead: the work a claim still holds, a command's state and whether work is paused.
  A claim or a renewal that holds nothing any more then has an empty list. So look at `work` or `events` before you go on.
- A repeat needs the same ID and the same changes. Somebody else can send it, from a newer program and with another time or actor in its events.
  Whoever repeats a step reads again first, so what it expects or checks can differ too.
- A request that changed nothing leaves no entry, so a repeat is decided anew. A claim can then find work.
- A refused request records nothing. A message says what is wrong and where, but not what a caller passed by mistake, since that could be anything.
- A worker whose time ran out cannot finish the work without a new claim. The CLI checks the time after waiting for the lock and loading the journal.
  Anybody can then claim the work, `cover` it or make it due with `retry`. It is still shown as `leased` until somebody does, and `until` says how long the lease ran.
- Work claimed before a pause can be given back or retried, but not finished as done.
- A clock that steps back by up to five minutes is held. One further behind is believed.

## On disk

The Git folder that all worktrees share holds a random ID in `itl/repository`.
The journal is in `$XDG_STATE_HOME/itl/repositories/ID`, or the same path under `~/.local/state`.

| Path | Content |
|---|---|
| `events` | The only truth: an entry for each request, one after the other |
| `ends` | How far `events` counts, in two slots that take turns |
| `pack-*` | The older part of `events`, once somebody has [compressed](#compress-the-older-part) it. The rest then goes on in a file like `events-65536` |
| `rows-3/` | Tables, a log and a list of both, for fast lookups. Made again from the journal if they are damaged or missing. Another version of `itl` can have rows with another number |
| `waiting/` | The requests of programs that wait. Whoever gets the lock writes for all of them |
| `home` | The Git folder this journal belongs to, by its path, its inode and when it was made. It lets a moved repository in and keeps a copied one out |
| `writer.lock`, `upkeep.lock` | Who is next, and who is compressing. Never delete them |

This is the [second format of a checkout's history](../local/README.md#the-second-format), without payloads. The [same code](../local/src/past.rs) keeps both.
Each write waits for the disk once. All programs that wait at that moment [share this](../local/README.md#many-programs-that-write-at-once).

Nobody is told of an entry before it is confirmed. If a writer was killed or a sync failed, whoever comes next writes the entry again and syncs it. Linux reports a failed sync only once, and then takes the data for saved.
Folders that a killed `init` or `restore` left are synced in the same way.
If entries follow the end that the slots show, even two intact slots can be behind a confirmed write. When recovery cannot finish, a reader reports the interruption. A command with write access can finish recovery. All else can be read without write access.
A command checks the last entry, what follows its rows and everything that it reads. `itl work audit` and `backup` check all of it.
Damage to the journal is never repaired, and `itl` stops instead of leaving out what it cannot read. Restore a backup, which starts paused.
`itl work init` finds the journal again if the ID gets lost. If a new repository took the place of the one that had it, a person or an agent has to say whether it goes on with the same journal.
It also asks after a move if the file system did not say when the Git folder was made. `init --separate` changes nothing if it cannot tell whose the present journal is, or if several belong to this repository.
With another state folder, as in a sandbox, `itl` says which one it looked in. Never start an empty journal there, since every checkout would then lose the real one.
The ID is not secret. Events can be, so keep the journal and its backups private.

### Compress the older part

`itl work pack` compresses the entries, and others can go on meanwhile. It adds [packs](../local/README.md#compressed-parts) beside `events` and changes no answer.
`itl work pack --free` then also deletes the files whose content is in a pack. It reads and compares them once more before that. Nothing is compressed by itself.

### From an older `itl`

An older `itl` kept the journal in the folder `journal`. The present one refuses to use that and says so, and `itl work upgrade` moves it.
The entries, their heads and all answers stay the same. **No older `itl` can use the journal after that**, and there is no command for the way back. So first update every program that uses it.
The old files stay in `journal-1`, and nothing reads them any more. Backups of the older format can still be checked and restored.

## Change it

[The rules](src/rules.rs) decide what a request changes, without files or a clock.
[The store](../local/src/work.rs) saves the result, and [the command](../cli/src/work.rs) reads and prints JSON.
Checkouts can have different versions of `itl`, so two numbers say what they share:

- **Rows** are made from the journal in whatever way is fast. Raise `ROWS` in the store when that changes. Each version then has a folder of its own, and an older one goes on beside it.
  If both write, each goes on from where its own rows end. Folders that no installed version uses can be deleted.
  Only the same version decides a request for another program that waits. All others do that themselves once they have the lock.
- **Entries** in [the model](src/model.rs) are there for good. An older `itl` skips a field that it does not know, and refuses only to record events whose types it cannot check. So types and fields that only inform can be added at any time.
  It stops at a new kind of change. For anything else that it must not miss, raise `FORMAT` in the model and set `needs` in each entry that has it. Older versions stop at the first of these and say so.

```sh
cargo test --manifest-path core/engine/Cargo.toml --locked -p itl-work -p itl-local
cargo test --manifest-path core/engine/Cargo.toml --locked -p itl --test work
```

The first compares random requests with the [writer's ledger](ledger_oracle.py) and stops the store at every write. The one wanted difference is work whose lease ran out, which the ledger leaves to its last worker.
Set `LEDGER_CASES` for more of them. The second also [cuts the power](../tools/power_cut.py) at every moment of two writes. Seven longer checks run on their own with a release build.

```sh
cargo build --release --locked --manifest-path core/engine/Cargo.toml -p itl
cargo build --release --locked --manifest-path core/engine/Cargo.toml -p itl-local --example work_load
python3 core/engine/tools/work_probe.py race core/engine/target/release/itl
python3 core/engine/tools/work_probe.py decide core/engine/target/release/itl
python3 core/engine/tools/work_probe.py time core/engine/target/release/itl core/engine/target/release/examples/work_load
python3 core/engine/tools/crowd.py core/engine/target/release/itl 8 32 --format shared --kill 30 --pack
python3 core/engine/tools/power_cut.py core/engine/target/release/itl --kills --fails
python3 core/engine/tools/power_cut.py core/engine/target/release/itl --kills --fails --leave --tries 1
python3 core/engine/work/ledger_load.py core/engine/target/release/itl .git/itl-writer-v1/events.sqlite
```

The sixth takes ten to fifteen minutes, and without the two options some seconds. Run it after a change to what is written or synced.
`--fails` lets each sync of a file fail in turn, but none of a folder. After that the command runs again, and with `--leave`
the next one comes at once instead. Whoever writes next is often another program, so run both.
Run the last in the main checkout. It loads a copy of the real ledger and compares the events, commands, deliveries, selections and consumer progress.
Landings go in with the kinds of [their area](../../../.itl/events/landings.toml), and the ledger's own records are made from them again.
For lookups by run, commit or command it checks the first 60 distinct values and the 60 most frequent, counting each value once. It reports counts without printing event content.

## Not covered

- No entry is ever deleted.
- One machine and one user. The folder must support file locks, atomic renames and syncs.
- Killed processes are tested. A power cut is only simulated, with a command killed after each of its changes, or each regular file sync failing once, and any part of what was not synced gone.
  The last full run, in both ways, killed commands 1,004 times and let 246 syncs fail. No confirmed entry was missing on any of the 263,256 disks. On 60 of them an interrupted `init`, `upgrade` or `restore` had to run again first, as the error said.
  This relies on the disk keeping what it has synced.
  After a cut, the last write can be cut short or have zeros in place of what was not saved, on ext4 too. `itl` removes such a write, and its request can be sent again. Anything else that does not fit counts as damage, and a backup has to be restored.
- A request holds at most 8 MiB and 4,096 changes, and makes at most 15 MiB to record.
- Moving the canonical line and recording that move are still two steps.
