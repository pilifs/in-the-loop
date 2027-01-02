# Rehearse briefing requests

See [going live and going back](pair-briefing-rollout.md) for the separate
decisions, missing live controls and the order for withdrawing a trial.

This source runs on invented data only. It implements the [five v1 operations](contracts/pairs_briefing_v1/README.md#proposed-operations)
and uses the [synthetic register](pair-briefing.md). It requires Python 3.11+, jsonschema 4
and a local `itl` with Work support on PATH. No installation, port, viewer or real grant
is needed. Run it under a test client with private stdin and stdout pipes from the checkout root.

```sh
python3 -B -m factory.services.pair_briefing_rehearsal
```

The absolute path to [the launcher](../build/orchestration/pairs/pair_briefing_rehearsal.py) also works with
`python3 -B` from another directory. It accepts no arguments. Each start makes a fresh
private home under `~/.cache/in-the-loop/tmp`. It copies [the two proposed event kinds](../build/orchestration/pairs/pair-briefing-events.toml)
into a disposable repository there. Its temporary Work journal, SQLite register,
session authority and Unix sockets have no connection to an existing installation.
The board control uses the existing GET-only handler and an invented v2 example.
No board permit, listener, contract or database is changed.

## Drive the fixture

The first four lines are `NAME=value` in this order.

1. `PAIRS_V2_SOCKET`
2. `PAIRS_V2_SCOPE`
3. `PAIRS_BRIEFING_SOCKET`
4. `PAIRS_BRIEFING_SCOPE`

The sockets have separate private directories and scopes. Send one line at a time.
The answer is `ok`, `code` followed by the one-use proof, `published` with a version and a digest,
or `error invalid-control`.
Keep proofs, sessions and bodies inside the client. Never type a code request in a
recorded terminal. No HTTP operation can reach the controls. A pair argument is its
opaque subject ID in the latest document.

| Input | Effect inside this launch |
|---|---|
| `code`, `code read` | Create a pairing proof with refresh access or just read access. |
| `report PAIR`, `late PAIR` | Record a report immediately or just after the next evidence capture. |
| `replace PAIR` | Replace the worker, retire the previous words and change the roster revision. |
| `group` | Remove one fictional action and show a new pending prop. Only this scene control does that. |
| `advisor ready`, `advisor offline`, `advisor paused` | Accept reviews, report offline, or pause. A paused advisor is present (`ready`) with `canRefresh=false`. Pause cancels and refuses reviews while preserving permitted reads. |
| `advisor failing`, `advisor silent` | Return an empty answer or leave the interpreter silent until its lease ends. |
| `access down`, `access withheld`, `access open` | Simulate an outage, withdraw access including sessions, or allow access again. |
| `lose` | Drop the next accepted response. Recover in the list or retry the exact same ID and intent. |
| `rebuild` | Replay the same authorized projection, supersede outstanding work and start a fresh epoch with empty recent history. Paired tabs remain paired. |
| `revoke` | End all sessions and outstanding proofs, retire the request grant and start a fresh epoch. |
| `restart` | End the Briefing's process state and open it again on the same private files. Scope and epoch stay. Every tab needs a new code, because sessions are never on disk. A queued review goes on. A review that the advisor had already received ends as failed and is never delivered twice. |
| `briefing off`, `briefing on` | Remove only the Briefing's socket, or bring it back like `restart`. The board keeps serving on its own socket. Every other word is an error while it is off. |
| `published`, `published read` | Answer `published VERSION SHA256` for the document that a session with refresh or only read access gets now. The digest covers the document as compact ASCII JSON with sorted keys. An error while access is down or withheld. |
| `pace NUMBER` | Set the scripted delay in seconds up to 10, otherwise in milliseconds. Clamp the delay to 0.05 through 3 seconds. |

SIGINT, SIGTERM, SIGHUP or EOF ends the launcher and removes both sockets and the temporary home.
SIGKILL skips cleanup. Use a fresh launch after a forced stop.
Starting the launcher again creates a new installation. A stop during initial
setup requires a fresh launch. To exercise interrupted
work, the recovery checks instead reopen the same private home with a new broker.

## What the viewer can rely on

1. **Browser metadata.** The trusted rehearsal gateway checks same-origin browser
   metadata. The separate listener checks the fixed host, exact loopback Origin and
   `Pairs-Briefing: 1` for changes. The first valid proof pins the gateway's ephemeral
   origin for this launch. All operations after pairing require the session. This is
   sufficient for the invented trial. A real operator would need a separately trusted
   gateway and a preconfigured exact origin.
2. **Read-only sessions.** Their epoch is distinct, their list is always empty and
   submissions are refused. Polling never extends a session or advances an input.
3. **Logout.** It ends the tab's authority. An accepted review has its own short
   grant and continues. Pause cancels it. Revocation or a replaced binding ends it.

Use `revoke` to test loss of a session and `rebuild` to test a projection replay
within one session. The [joint rehearsal](../llm-dlc/loops/pairs-briefing-mat-11-results.md#source-to-page)
verified both cases and a restart on the same private files.
A read during or across a projection replay can get 503. Clear its answer,
retain the session and read again. An actual withdrawal ends the session.

A proof lasts at most 60 seconds. Sessions expire after two hours or 30 minutes
of inactivity, whichever comes first. Only a newly accepted review extends idle time.
The pools hold 32 proofs and 64 sessions. Each session allows 120 reads per minute.
The single operator can start up to 30 distinct reviews per minute and 256 in an
installation. Start a new fixture after 256 requests. The limit applies across
tabs and includes reviews of all subjects.
One read and one command can progress concurrently. A competing exchange in the
same lane can wait up to 250 ms within the 1.9 second socket budget. An overloaded
or lost command reply is uncertain. Check the list and reuse its ID.

## Follow a review

The [broker](../build/orchestration/pairs/pair_briefing_requests.py) binds the operator, exact parsed
intent, eligible seats, interpreter generation, grant and five-minute deadline before
issuing a command. The [journal adapter](../build/orchestration/pairs/pair_briefing_journal.py) reserves
one generation-checked slot together with `BriefingRequested`. A 202 follows durable
acceptance. The journal contains typed references and digests. The private ledger
keeps evidence outside Work. A retry resolves to the same request before checking the
slot. A different intent cannot reuse that ID.

The supervisor claims a 60-second lease, renews after 25 seconds when available
and checks progress independently of reads. A 15-second observation refreshes the
document with at most 60 seconds of validity. Recent status lists include the active
request and up to 20 records total. The reviewer sees one immutable packet and can
return one bounded, cited answer. Only [a script](../build/orchestration/pairs/rules/pair_briefing_script.py) plays
that role. The caller cannot pick an interpreter, supply a prompt or start a session.

The [source](../build/orchestration/pairs/pair_briefing_source.py) checks the original owners, linked
evidence and previous wording again before publication. A new report keeps its
warning. A successor never inherits another owner's text or credit. Only a cited
item whose complete dependency set was covered can be confirmed. Omissions keep
their marks. An invalid envelope fails the review. Refused wording fails just its
target. The register must contain the exact accepted batch before a receipt can
say it was published. `BriefingAnswered`, consumer settlement, the command answer
and slot release share one Work transaction.

After an interruption, replay the reservation or reconcile the registered batch.
If new evidence displaced an unpublished plan, recheck the stored answer. Never
call the interpreter twice. If its only delivery may have been spent and there is
no staged answer, end the request as failed. An older ledger or journal can leave
an orphan. Retire it under the original slot guard, rotate the epoch and refuse to
turn a missing record into a fresh request. An unverifiable slot remains unavailable.

## Limits

The separate interpreter interface protects against mistakes and misleading reports.
It cannot isolate a malicious program running under the same OS account. No user
identity, trusted installation, live costs, browser authorization or real advisor
session is established here. Real use requires separate decisions on all of them.
No command in this exercise sends work, signs, approves or alters a dispatch group.
See the [Factory measurements and limitations](../llm-dlc/loops/pairs-briefing-mat-10-results.md).
