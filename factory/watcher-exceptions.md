# Watcher exceptions · local rehearsal

A watcher returning to a decision needs the exact revision, what stopped it, who can
act and what evidence would settle it. The [private book](../build/landing/watcher_exceptions.py)
retains those facts separately from the notice. There is no live caller, delivery channel,
agent launch, polling loop or admission command. The existing
[watcher procedure](../llm-dlc/operating-notes.md#ad-hoc-work-on-a-writer-line) stays in effect.

## Recover the open list

Give the authorized watcher a dedicated private directory outside the checkout. Pass an
absolute path. Create the history once with `Book(directory, create=True)` in a new fixture.
For recovery, use the existing directory and the ordinary opener.

```python
from factory.landing.watcher_exceptions import Book

book = Book(directory)
questions = book.outstanding()
unseen = book.outstanding(notices=True)
```

A missing or unreadable history leaves recovery incomplete. Never initialize over it.
Keep the database and SQLite recovery files together. The local account and its
owner-only directory are the access boundary. Do not give a consumer of notices access
to the book, writer or private evidence.

- `book.get(issue)` gives the latest record, including after settlement.
  `book.history(issue)` gives each change in order. Keep the returned `token` for the next update.
- `book.seen(item["id"], item["notice"])` acknowledges that exact notice. It changes
  neither the open list nor the record's disposition. Pending reads repeat the same ID
  until acknowledgment. If another decision supersedes an unseen notice, only the latest
  is actionable. Earlier observations remain in history. No timeout clears a question.
- The notice contains only opaque local IDs and fixed codes for kind, reason, owner,
  next step and clearing evidence. A reader opens the private record to get paths and
  evidence pointers. Never pass a report, instructions, diff, diagnostic or case data
  through a notice.

## Record the decision that is missing

Use `book.report(observation, kind, subject, reason=reason, previous=token)`. On the
first observation omit `previous`. Pass one stable digest as `subject` for each distinct
question, such as a check or reviewer. Two failed checks on one revision stay independent.
A retry with identical facts is idempotent. A conflicting update requires reading the latest
record again. The watcher obtains observations from trusted readers. A candidate cannot
supply its own evidence.

| Private field | Meaning |
|---|---|
| `version`, `repository` | Integer 1 and the mapped 32-hex repository identity |
| `assignment`, `reviewers`, `handoff` | Worker PairAssigned event, complete sorted reviewer assignment IDs and worker PairHandoff event. Missing worker or handoff permits diagnosis only. |
| `scope` | `factory.base.refs.key` of the object with `team`, `round`, `phase`, full `base` and `edition` digest or null |
| `revision`, `expectedLine` | Full candidate and separately observed writer tip |
| `evidence` | Digest of the specific decision evidence, including the operative verdict or failure. Keep unrelated polling data out. |
| `id`, `token`, `notice` | Stable question, exact local version and notice for the last material change |

The identity binds the repository, worker assignment, scope, revision, kind and subject.
A change to just the observed tip remains in history without another notice. A changed
verdict, relevant evidence, reviewer roster, repair or next step gets a fresh notice.
The local disposition describes the exception. It confers no approval or landing right.

| Kind | Next owner and evidence |
|---|---|
| `authored` | Watcher rechecks the conflict after independent work. A clean result goes back to the gates. |
| `generated`, `check` | Pair diagnoses the input or failed check. Require verified regeneration or a passing check. |
| `trace` | Watcher reconciles protected inputs through the existing custody procedure. |
| `review` | Reviewer decides this exact scope. Only a current clear verdict can complete the review step. |
| `hold`, `policy`, `release` | Filip through the existing authoritative procedure. This rehearsal cannot release these stops. |
| `unknown-effect` | Watcher reconciles the original operation first. For a writer outcome use `key("land-candidate/" + revision)` as subject. Other effects remain open. |

For an ordinary check, review, generated input or trace gap, `book.recheck(id, token, read)`
requires an independent trusted reader. Its answer binds `id`, `token`, the exact `result`
named in `clears` and an evidence digest. A return to checking permits a new issue on new
evidence, never replay of the previous failure. An accepted or satisfied result is final.
A suggestion, elapsed deadline or model answer is never clearing evidence.

Pass the complete outstanding list, repository and verified revision-to-parents graph to
`deferred`. The result maps excluded revisions to all their open causes. It propagates to
descendants even when the input is out of order. Unrelated work continues through its own
gates. A checkout retained for later edits after proven admission still needs attention.

## Recover an authored conflict

[Inspection and preparation](../build/landing/service/watcher_repair.py) have separate entry points.
`inspect(book, id)` reads only the local record. The existing `--prepare-on-conflict`
option can admit a clean candidate. Never use it for inspection or preparation alone.

1. After independent work, the authorized watcher calls `prepare(book, id, token, authority, refresh)`.
   Use the integration authority and a trusted refresh function that independently reads
   the current scope, verdict, gates and effect state. The rehearsal supplies those answers.
   The callback receives the pinned member with a current `expectedLine`. Return matching
   facts, `control` equal to the digest of the writer mode, `effect` equal to `none` and
   either `blocked` with `reason` set to `authored` or `eligible` with `clean`.
   Policy, custody and other blockers must be recorded separately. They cannot open a repair.
2. A previous writer receipt must match the submission, repository and current ancestry.
   An unanswered request, uncertainty or unreadable history requires reconciliation.
   Missing evidence never permits replacement. The preparation path makes no attempt.
3. The writer checks the merge in scratch. If clean, the watcher returns the revision
   to normal eligibility checks. For an authored conflict only, recheck the fence before
   calling the existing pinned workspace helper. The first parent is the observed line
   and the second is the handed-off revision. Use the recorded workspace name in the
   integration repository. Never recreate a missing checkout over possible edits.
4. The private summary includes up to 24 paths per group with counts, the two sides'
   abbreviated commit IDs, settled inputs and pending generated tasks. Trace paths stay
   private to the existing writer. Reopen the actual workspace for a complete inspection.
   Keep both parents and any edits when the tip moves. A generator can need the source
   repaired first. Never resolve that by editing generated results.
5. The watcher commits the entire repair through the existing procedure. Re-enter
   preparation to observe the committed resolution. `for_runner(book, id, token, authority)`
   checks for later edits, attempts, receipts and line movement and returns a proposal for
   verification of the delta, appropriate review and fresh gates. It cannot submit anything.
   The existing writer alone handles retirement after a receipt and a clean workspace.
   Registrations, ignored files and later edits remain in place.

## Reproduce offline

```sh
python3 lib/tools/experiment.py -- python3 -B -m factory.watcher_exception_fixture
```

The [fixture](../build/landing/service/watcher_exception_fixture.py) redirects its home, configuration, journal, stores,
archive list cache and scratch. It uses a disposable jj repository with no remote, real pinned
workspace preparation, a simulated moving tip and gate, and an invented prior receipt
read from the disposable Git store. It refuses any attempt to enter admission or retirement.
The [record checks](test_watcher_exceptions.py) cover restart and stale evidence. A
[small replay](../replays/watcher-exceptions/made-up-conflict.json) checks dependency exclusion.
The live collector, gates, runner, authorization, checkpoint reconciliation and private
storage location remain separate integration work. No dark-run declaration or counter changes.
