# Qualify a session cut before use

[Stream](../build/publication/sessions/session_redaction.py) is a private, in-memory rehearsal of the
[session event contract](session-events.md). Nothing connects it to a live collector,
journal, writer, archive or exporter. The existing capture, full audit and final export
checks remain in force. Use only invented data as in the [tests](test_session_redaction.py).

## Supply the protected inputs

One trusted owner serializes a stream. Construct `Stream(repo, session, stream,
current=..., permitted=...)` with opaque handles. Give each child its own stream.
Keep the object, raw bytes, parser state, aliases and [record cache](../build/publication/sessions/session_records.py)
in the owner's protected memory. Never serialize them or include them in logs.

- `current()` must read a complete, coherent `State(policy, withdrawn, published)` for
  this stream from the authority each time. Supply frozen sets of exact cut IDs or
  rendered digests, including historical publications and all applicable closures,
  withdrawals and denied aliases. Never substitute an empty set for missing evidence.
  An unknown cut ID stops the stream. Resolve legacy names in protected custody first.
- `Policy(scope, edition, literals, user, marker, approved, reviewed)` binds a scope and
  a fresh decision edition to the actual effective inputs. Both names are independent
  opaque handles. Change edition on each decision, including rollback. Supply the
  scanner's complete ordered tuple of literal rules, user string, marker key bytes,
  frozen set of approved review pairs and frozen set of effective reviewed IDs. Only
  the authorized decision reader can establish these facts. A proposal confers nothing.
  Pin `normalizer` and `scanner` from the current authority's loaded code. A worker
  must compare its own loaded versions with those pins, including after a restart.
- `permitted(seal, scope, purpose)` must return exactly `True` for the requested
  occurrence and operation at read time. Resolve the exact binding, access class,
  purpose, target and current decision in the caller. No permission is inherited
  from a predecessor, digest, sibling, marker, clean scan or correction.
- Use separate callbacks for each stream. They execute under the stream lock.
  Keep the snapshot and final effect fenced by the owner. A callback returning
  a stale snapshot cannot establish current authority. A race after the last
  check remains the effect owner's responsibility.

## Capture and consume

1. Freeze a source under the collector's consistency rules. Use `capture(policy,
   source, raw)` on a mutable file and at a commit boundary. Supply one stable
   private source identity and immutable bytes. This compares **all** prior bytes,
   including the pending tail. Replacement, truncation and interior edits start a
   new generation and parse from byte zero. A new observation gets a distinct
   source alias for its immutable boundary. Only identical normalized records
   in a matching domain can share detection work.
2. For an owner-held immutable prefix only, `append(policy, after, data)` accepts
   the exact previous `position` and a bytes suffix. The owner must attest continuity.
   It cannot detect an edit to a file elsewhere. A stale position refuses. Retry
   with the entire frozen observation to distinguish a duplicate from a second
   occurrence of the same record.
3. An unfinished UTF-8 sequence, JSON line or Codex response stays private. `pending`
   counts the bytes. The answer is `None` before the first safe boundary, otherwise
   a `Seal`. Repeating a boundary under the same policy returns the same seal.
   Missing parser state, ambiguous response identity or provider lookahead requires
   a full provider pass. Bad complete records refuse the observation. A later
   response can revise the new view without rewriting a single earlier boundary.
4. `correct(policy)` returns one result per original boundary in order. A `Seal`
   keeps the exact original or names it in `revises`. `Withheld` identifies a
   refused original and supplies no usable bytes. Withdrawal of an original,
   rendition or candidate blocks its use. For a published occurrence a changed
   candidate must also be obtainable by redacting the already public bytes
   without restoration. Otherwise the correction is withheld. Its original stays
   immutable. A later cut has its own policy and permission under
   [VF-114](../verification/findings.md#vf-114-putting-an-approved-value-back-into-a-log-that-is-already-published-declined-not-built).
5. Save the exact seal and stable time and actor for `seal.events(occurred=...,
   actor=...)`. It builds `CutObserved` and `CutSealed`, or a `CutRevised` for
   the same boundary. Save each event once with the expected journal head and
   recover by its ID. Keep the original commit pin. A matching digest alone
   cannot identify an occurrence. A revision never advances the stream head.
6. Call `read(policy, seal, purpose=...)` at each use. The private bytes must match
   the exact length, digest, bound policy and permissions. A missing or damaged
   cut, unsupported worker, missing permission, changed snapshot or unresolved
   detector result stops use. A snapshot change during a correction aborts the
   batch. Discard an answer after a wait and check again. Independently check
   disclosure, current authority and withdrawal immediately before delivery.

The process owns the only reusable state. A restarted consumer can ask the surviving
owner again. After loss of the owner, a fresh instance refuses old IDs and append
positions. It cannot resume an existing journal by starting at generation one.
Stop at the pinned head. The future recovery owner must reconcile the exact protected
source boundaries, alias and policy mappings and journal facts, then reproduce the
pinned lengths and digests with a cold pass before continuing. Missing material stays
a gap. Durable recovery and registration of event kinds are outside this rehearsal.

## Work and fallback

Each variant records all approval questions actually reached during marking,
including overlapping matches and later passes. A change to an answer rerenders
the record. A different literal set, user, marker key or scope discards the variant
table. A worker with mismatched loaded code or changed files refuses, requiring a
fresh current worker. A missing variant always runs the rules and checks the output.
Re-evaluate detector observations against today's decisions on every variant lookup.
These dependencies rely on the current rules consulting `_approved` for all marking
decisions. Recheck that assumption before adopting different rules.

A shared immutable record chain keeps a running digest per prefix. A correction
checks each distinct old prefix once and starts hashing the new suffix at its
first changed record. A fork produced by provider replay can require another
chain. `work` separates compared source bytes, normalized records, redactions,
output scans and scanned bytes, new hash bytes, verified bytes and forced replays.
Reading a whole cut necessarily assembles and verifies its bytes. `full=True`
or `LLM_TRACES_FULL=1` bypasses the cursor and variant cache and audits each
selected boundary independently. Keep final export validation independent.

The [guards](../llm-dlc/regressions/strategies/session-redaction.json) cover
synthetic withdrawal histories, fresh full-provider comparisons, independent
[parity](session-parity.md) projections and stale workers. The measurements count
work inside this process. They establish no claim about a live store or publisher.
