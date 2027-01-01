# Session cuts in ITL · version 1

[Factory's declarations](../build/publication/sessions/session-events.toml) live outside the shared kinds directory.
The [reader](../build/publication/sessions/session_events.py) interprets one repository at a time. The
[rehearsal](../build/publication/sessions/session_journal.py) creates a fresh repository and journal and discards them
on exit. Nothing calls it from capture, commit, publication or maintenance.

## Try the contract

From the checkout root with an existing `itl` on PATH, this example uses the
[invented fixtures](test_session_events.py). The environment passed to Git and ITL has a fresh
home, configuration, state, cache, archive, list cache, transfer folder and directory store.
There is no endpoint, credential or existing journal argument. Keep the scratch directory
under the host cache.

```python
from factory.services import session_journal
from factory.test_session_events import REPO, REVISION, association, relocated, turn, ref

with session_journal.rehearsal(REPO) as journal:
    seen = journal.append(*association())
    pinned = journal.append(*seen.view.joins(), expect=seen.head)
    required = pinned.view.required(REVISION)
    later = journal.append(*turn(7, 11, 2, previous=ref(2)), expect=pinned.head)
    assert later.view.required(REVISION) == required
    assert later.view.heads[ref(11)] == ref(8)
    assert [p["cut"] for p in required["pins"]] == [ref(2), ref(4)]

with session_journal.rehearsal(REPO) as journal:
    prefix = journal.append(*relocated())
    pending, = prefix.view.effects()
    assert pending["state"] == "requested"
    assert prefix.view.verification(pending["target"]) is None
    with session_journal.rehearsal(REPO) as copy:
        assert copy.restore(prefix.export(), prefix.digest()).digest() == prefix.digest()
```

## What a producer supplies

`session_events.event(kind, operation, repo=..., occurred=..., actor=..., **facts)` returns
one ITL event. Allocate a stable operation ID once, before the first write. It doubles as the
event ID. A request ID identifies an operation through retries. Each attempt and receipt has its
own ID. Save the IDs for recovery. Supply UTC time with milliseconds, plus an ITL actor with its
basis or an explicit unknown actor. The journal separately records the writer and recording time.
The ordered input list is derived from event references and sorted as ITL sorts it.

Every `name` in these declarations is a 32-character lowercase hexadecimal opaque handle.
Use independently allocated, authorized aliases. The fixture numbers are stand-ins. Never
encode a private identifier, message, local path, object key, bucket, credential or digest of
a guessable secret in one. Use a separate protected mapping for attribution, source continuity,
decisions and routing. A syntactically valid handle cannot establish that a producer allocated
it safely. Only approved rendered bytes or the protected representation of restricted bytes
may contribute a shared length and SHA-256. Never send plaintext fingerprints of raw secrets.
No reason field accepts free text.

| Event | Required interpretation |
|---|---|
| `CutObserved` | A private collector attests to a safe complete-record end offset in one immutable input. Name session, stream, source handle, generation and preceding sealed occurrence. |
| `CutGap` | A missing, incomplete or unreadable observation blocks sealing it. A later observation may recover this or the next generation. |
| `CutSealed` | Its ID is the cut identity. Pin the observation, normalization and redaction versions, effective decision snapshot, uncompressed rendered length and digest. Equal content does not merge identities. |
| `CutRevised` | A new occurrence for the same input boundary under a new policy or corrected rendering. It changes neither head nor earlier commit pins. No permissions transfer. |
| `CutBindingPrepared` | Name the revision, stable change handle, attempt and exact pins. Each pin names an activity, author candidates and basis. A child points to its parent cut in this preparation. |
| `CutGitObserved` | Project an independently verified Git outcome, with the same repository, attempt and candidate revision. Success requires the landing descriptor and resulting line. Refusal has neither. |
| `CutBindingAccepted` | Join a preparation and successful Git fact. Only this transition binds a revision. |
| `CutPermission` | Record a decision, its private authority reference, accepted binding and exact target. A denial leaves the effect held. |
| `CutEffectRequested` | Name the current allowed decision and descriptor. This alone establishes no attempt. |
| `CutEffectAttempted` | Report refusal, failure or performance. A retry cites the previous attempt. Performance still needs readback. |
| `CutReceipt` | Supply the exact request, performed attempt, frozen target and observed result. Only a verified readback of those bytes at that destination satisfies the operation. |
| `CutCorrected` | Invalidate a receipt without erasing it. A new attempt and verification are needed. |
| `CutWithdrawn` | Close this cut and access class across destinations, even before a first grant. This is terminal in v1. Repeat the withdrawal for each class affected by a wider hold. |

## Read and recover

- **Commit consumer.** Map the Git writer's accepted or satisfied outcome to the saved
  preparation via an immutable attempt alias. Keep the required candidate revision separate
  from the resulting line. Refusal cannot become acceptance by observing the current tip.
  Either input may arrive first. After a crash, read one prefix and call `view.joins()` for
  missing joins. Equivalent attempts prefer acceptance over satisfaction, then the stable
  attempt ID. Conflicting pins stop recovery. A later observation never supplies a missing
  preparation. For a merge that needs several commits, enumerate those revisions from Git
  and ask `required(revision)` for each. Use `cut(pin["cut"])` to resolve the original facts.
- **Archive and release consumers.** The target pins the cut, access, purpose, permission
  generation, descriptor, representation, encoding, expected length and digest, opaque
  destination, environment, store generation and receipt format. A descriptor belongs to
  one grant. A change of store or environment requires a fresh grant and descriptor even
  when the configured name and all bytes are identical. Resolve physical settings only from
  the protected snapshot for this target. A legacy receipt can be projected as `legacy-v1`
  only for its original known obligation. Missing route or verification evidence stays open.
  A verified receipt is a report by the trusted verifier. This reader cannot prove the
  physical read occurred.
- **Authorization consumer.** `status(cut, access, purpose)` answers for the current scope.
  Raw and ordinary archives use `archive` with protected and rendered representations
  respectively. An unrouted public `candidate` and a public `read` use separate permissions.
  Ask `verification(target)` for the current receipt ID. Never infer it from a matching
  digest, request, candidate or an older permission. `effects()` lists only outstanding
  requests with their states. A performed attempt awaits verification. Check authority
  again at delivery. These events confer no authority themselves.
- **Reader.** `replay(repo, events)` has no external effects. `journal.read()` uses one
  `work ask` to pin `head` and `seq`. A batch checks its prerequisites before the atomic
  write and uses that head as a fence. On conflict reread and reconsider, even when another
  stream won. Exact repeats leave one transition. The adapter checks time and actor too,
  which ITL otherwise ignores on retry. A missing prerequisite, malformed envelope,
  unsupported version or incomplete page stops dependent work. Keep no partial verdict.

## Backup and limits

Keep the independently pinned repository identity, head, sequence, form, reviewed declarations
and reader version, the complete [ITL journal](../engine/work/README.md#on-disk) including
older packed parts and the Git outcomes. Keep protected source objects, cut bytes and boundaries,
alias mappings, policy and authorization evidence, immutable destination descriptors and
receipts in their own protected custody. Losing those bytes leaves a gap even if a digest survives.
Never place this material in a public report. A live backup needs the owning service's consistent
snapshot procedure. The fixture only copies a quiescent, unpacked prefix, excluding derived indexes.

`prefix.export()` is a canonical logical backup of the session events, up to 1,024 events,
16 KiB per event and 32 elements per list. Pin its digest independently. Restoring to an empty
fixture preserves the logical answer and creates fresh ITL recording metadata and a new head.
It is not a replacement for the original audit journal. The [opt-in continuation](session-continuation.md)
rehearses larger histories in a separate disposable repository. Append a boundary and predecessor reference, never the old log.

### Fixture recovery

The first handoff `a338b7d2deb0` was outside the line at `e9aa9fbb9ffe` when review
found that restoration depended on the shell's file creation mask. The test passed under
`0077` and failed under `0022` in runs `4ca727349ad74747a76a9b8e108960e0` and
`45d339e1120f4eec8aa6850007f6e785`. ITL requires owner-only state. The fixture now creates
each new directory with mode `0700` and each new file with mode `0600`. Preserve this
boundary at creation, including intermediate directories, for any future restore procedure.
Run `101b2a6fd80b42fe939afc7517692f59` passed the restore guard on `f15dbda756cb`
with the same `0022` mask that exposed the failure.

## Compatibility

The landing comparison still loads only `landings.toml` and `dark-run.toml`. Its form,
rules and live count are independent of session form 1 and its sequence. Legacy
`SessionCaptured`, `CaptureLinked`, `LogsNeeded` and `LogsArchived` remain in their current
readers. None alone supplies an exact permission or receipt. This rehearsal does not migrate
legacy records, verify storage, update the live kinds or change the canonical writer.
