# Collecting a signed instruction in the protected reader

See the [participant procedure](mailbox.md) for installed commands.
The examples here use only a **disposable bundle** for operator qualification.
Only the trusted program can present signed text. A notice, a peer observation,
a copied header or a checkout command supplies no authority.

## One conversation, no notice

For a trial with the existing invented identities, use the bundle in its
private trial folder. The participant supplies no name, sender or queue.

```sh
./dispatch inbox --available --json
./dispatch read --next
./dispatch read --next --recover
```

The probe checks tickets without recording reads. Collection uses the direct
reader for at most one instruction. The original attribution, delivery ID,
limits, verified pages and any landing confirmation remain together.
`--next` prefers unread work. If the first scan finds none and finishes,
it can recover a prior read. Use `--next --recover` to go straight to
unacknowledged reads, including after losing a reply. Check progress before
continuing. Use **one explicit** `./dispatch ack ID` for the displayed
delivery. A later notice refers to that same ID. `./dispatch read ID`
remains available for an explicit reread, including the acknowledgment time.

No mailbox operation contacts a client, retries a notice, joins a round,
runs a peer check or acknowledges on receipt. The original `inbox` and
`wait` still have their own treatment of prior reads. Keep the one
Antigravity background wait, its eight-hour limit and five-minute paste
grace. Foreground probes never touch either wait lock. Codex queue,
Claude relay, manual paste and the sender's landing wait remain independent.

## Adapting availability to the ordinary mailbox

For the [mailbox contract](contracts/pairs_mailbox_v1/README.md), use only
the protected reader's `inbox --available --json` result for
discovery. Keep its locators and continuation internal. For example, the
first locator for a pending delivery has `kind="delivery"`, `identity=ID`,
`version="unread"` and `state="unread"`. After reading, both last fields
are `"read"`. After acknowledgment it leaves discovery. An attempt, an
acceptance and an uncertain relay all still count as unread. A locator
never promises that the next read or the private pages will be available.

- Resolve and recheck the caller's binding in the receiving procedure.
  Map each verified locator to `Item(**item)` and preserve order. Pass the
  binding, opaque evidence, tuple of items and status to `Source`. No
  protected import of editable mailbox code is needed. Never use a client
  summary or the output of an ordinary checkout to present the body.
- Pages scan the exact session's indexed commands newest first, up to
  `--limit N` candidates per pass (default 16, range 1 to 64) plus one
  lookahead. Follow `more` using e.g. `inbox --available --cursor TOKEN`
  or `read --next --cursor TOKEN` in the same operation. A collection
  cursor continues its unread or recovery pass. For an explicit fresh
  recovery pass use `read --next --recover`. New arrivals above the
  position appear on a fresh scan. Cursors carry a native position and
  a binding comparison. They confer no rights and contain no instruction.
  A malformed or wrong-operation cursor is an argument error.
- `complete` covers this page. `partial` retains verified neighbors when
  another check fails or more pages remain. Keep `held` (unmet landing)
  and `gap` (uncertain evidence) across pages. Never disclose details of
  a blocked item. Drain more before waiting. Only conclude there is no
  available work after a complete fresh scan without items, gaps or holds.
  A single fresh page can say `empty=true`. A continuation cannot.
- `unavailable` and `ownership-changed` return exit 3. Discard stale
  continuations and resolve the current owner again. Missing, malformed,
  unsupported or late responses provide no evidence of emptiness.
  `--seconds N` on availability rejects results at or past a relative
  budget of 1 to 300 seconds. Omit it for a single untimed probe.
  An enclosing watch must enforce **its one monotonic deadline** across
  process startup, native calls and all pages. Use the remaining timeout
  on the subprocess. The checks inside the reader cannot interrupt
  a single blocking lookup. Never use collection for a watch.
- Collection adds `delivery` and `text` only for a verified result. Its
  locator describes the state at selection. Each use checks the native
  ticket, including current grant, intake where enabled, closing and line
  conditions. An observation spans several lookups. New facts can change
  the result before use. The original read receipt permits recovery only
  under the native previous-reader checks, including across a round change.
  A replacement owner inherits nothing. When presentation fails after a
  possible receipt, try recovery before inferring that a new read is due.

## Operator boundary

An administrator would need to review and replace the isolated bundle
under the same protection as the existing reader, with a compatible ITL,
independent public pin, activation and private stores. Verify the exact
reader in each supported client before adoption. Keep activation scope
and journal continuity for pending work. A new activation invalidates
old approvals. The mailbox adds no event format, receipt or permission.

Before the first new assignment, pin a recovery reader that understands
both editions. The [fixed history rehearsal](../llm-dlc/loops/pairs-adoption-results.md#fixed-approvals-and-the-return-point)
found that the previous reader rejects a new standing start and omits
the new test instructions on a blanket start. A successful reread by ID
alone cannot qualify a rollback. Once a new assignment is recorded,
keep that older reader out of service. Recover with the compatible build
or stay paused and repair forward. Compare the actual holds against the
fixed list, including unoffered starts in the active window. A disconnected
trial reader can see fewer holds. Discard transient cursors. Never restore
an old grant or replay a transport as part of rollback.

[Disposable tests](test_dispatch_mailbox.py) exercise the bundle, native
receipts, controlled races and [opt-in intake](planning-dispatch.md).
They assume trusted host isolation, a truthful session identity, the
existing verifier and journal, and a trustworthy clock and writer line.
They cannot establish live sandbox access or client behavior.

## Discovery after a change

The first review of `8eef839983422f8c07f3e297d86507e005fea259` found two
problems before integration. In a disposable trial, leaving an unread
delivery behind at a change of assignment made a healthy new mailbox
report `unavailable`. A new activation had the same effect even past
expiry because scope is checked first. A malformed cursor or one from
another operation incorrectly reported a change of ownership.

Three checks reproduced those results on the submitted implementation
and passed after the corrections. The new round can be empty, then show
only its current delivery. A role change removes that delivery too.
An earlier activation stays out before and after expiry. A group or
grant rejection that could also mean damaged evidence remains a gap
unless the dispatcher confirms the draft belongs to another activation.
Unknown failures still count as gaps. Incorrect cursors fail before
any attempt to read. A matching operation with a stale binding still
ends continuation.
