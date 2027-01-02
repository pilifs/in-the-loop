# Which session versions can each store recover?

The [offline observer](../build/publication/sessions/session_store_parity.py) checks the actual directory written by the
[segmented writer](session-archive.md). It keeps the [older comparison](session-parity.md) and
checks the two [rehearsal origins](session-release.md) separately. Nothing loads it during a commit,
transfer, release or recovery. A match cannot grant a read, authorize deletion or approve a switch.

## Repeat the small comparison

Use the existing checkout, Python and Node with only made-up data. From the checkout root in Bash
create a new private scratch directory. Only the test timing file comes from the host cache.
Inspect the selection before running a test. Stop if the preview includes slower checks or lacks
the required timing evidence.

```bash
umask 077
D=$(mktemp -d "$HOME/.cache/in-the-loop/session-store-XXXXXXXX")
mkdir -p "$D"/{tmp,config,state,data,cache/in-the-loop,archive,lists,store,transfers,work}
cp "$HOME/.cache/in-the-loop/python-case-seconds.json" "$D/cache/in-the-loop/"
session_store_check() {
  env -i PATH="/usr/bin:/bin:$(dirname "$(command -v node)"):$(dirname "$(command -v jj)")" \
    LANG=C.UTF-8 HOME="$D" TMPDIR="$D/tmp" XDG_CONFIG_HOME="$D/config" \
    XDG_STATE_HOME="$D/state" XDG_DATA_HOME="$D/data" XDG_CACHE_HOME="$D/cache" \
    ITL_ORIGINALS_HOME="$D/archive" ITL_ORIGINALS_CACHE="$D/lists" \
    ITL_ORIGINALS_STORE="dir:$D/store" ITL_ORIGINALS_UPLOAD=manual \
    ITL_DEFAULT_CHECKOUT="$D/work" ITL_TRANSFERS_HOME="$D/transfers" python3 -B "$@"
}
session_store_check llm-dlc/tools/artifacts.py list --offline --json
session_store_check lib/tools/test_costs.py run factory/test_session_store_parity.py factory/test_session_parity.py --dry-run
```

Require an empty list and a quick selection. The established Q99 suite supplies timing
coverage when this new file has none yet. Then use the same shell.

```bash
session_store_check lib/tools/test_costs.py run factory/test_session_store_parity.py factory/test_session_parity.py
session_store_check -m factory.session_store_fixture > "$D/result.json"
```

The [example](../build/publication/sessions/session_store_fixture.py) generates a private plan before the first transfer,
loses a PUT acknowledgment, checks two short stream histories and resumes after three objects.
It emits one JSON report, `session-store-parity/v1`. Inspect each destination's status.

| Destination | Expected versions | Evidence in the example |
|---|---:|---|
| `private` | 1 | Restricted whole original, separate scope |
| `archive` | 1 | Ordinary whole original, one unrelated job explicitly excluded |
| `sessions` | 4 | 13 native objects, comprising 3 parts, 4 cuts, 4 receipts and 2 current pointers |
| `legacy` | 2 | 2 directly verified objects and 2 served addresses |
| `replacement` | 2 | 2 staged addresses with 2 shared members and no evidence of service |

The first stream holds A, then A+B, then C in a rewritten generation. A second stream has its
own authorization for A. Three physical part reads suffice. The [cross-check](test_session_store_parity.py)
also restores all four independently through the existing Q101 reader. The observer never uses those
restores to populate an inventory. Removing A loses three recoveries. A stale current pointer
breaks the physical comparison even when all four versions are recoverable by request.

## Inputs for the cutover rehearsal

Keep the protected inputs out of logs and repositories. Freeze the full Git base, revision and
binding range, event prefix, workspace decisions, closure results and five location generations
under one owner-selected cutoff. The caller is responsible for a complete, independently authorized
selection, including the mapping of local boundaries to that cutoff. The fixture uses invented
Git IDs and the [session event contract](session-events.md) in memory.

- Supply a [History](../build/publication/sessions/session_store_plan.py) containing the repository alias, range,
  cutoff, event head, canonical prefix, exact sessions location and three independent lists.
  List only the revisions requiring native bindings in `commits`. Every one must have a
  complete accepted association. Keep the separate mapping of other revisions to their
  obligations with the owner. Keep `history.pin()` outside the candidate. A `Version` supplies the cut, request, expected
  ITL receipt, protected new bytes and optional parent request. Order parents before children.
  Use a full independent source for a rewrite. Do not derive the inputs from a store listing,
  current pointer, resolver, descriptor or receipt found in the candidate.
- Supply one `Protection` per request including the input classification and both digest closure
  decisions. Supply one `Pointer` per expected head with the request, pointer generation and
  writer lease epoch from the independent transfer schedule. Several transfers can share one
  move. A source rotation can advance the pointer without extending a prefix. Historical
  backfills and corrections do not displace a later head.
- Give `Directory(origin, origin.reader)` only the Q101 disposable origin. The reader enumerates
  the flat bucket independently, including temporary files, and rejects nonregular or linked
  inputs. Supply a fresh Q101 authority callback for every page. A digest closure in either
  archive applies to each matching name. An occurrence withdrawal only denies that grant.
  Reuse of a part alone proves neither custody nor access for any other request.
- The observer reconstructs canonical cut and receipt bytes from the event facts and planned
  deltas. It verifies the full ordered digest at every cut, including the parent state, and
  compares every required physical part and descriptor byte for byte. This covers predecessor,
  offsets, encoding, length, generation, receipt identity and the exact location. It checks the
  pointer separately against the scheduled move, canonical shape and simulated conditional
  version. The nonce is fresh from the writer. The observer cannot prove its randomness.
- For ordinary and restricted originals use [original](../build/publication/sessions/session_other_stores.py) with
  separate Q99 whole-object inventories, trusted occurrence maps and separately observed
  generations. Use `unrelated={}` only for a confirmed session-only scope. For mixed stores
  give the independent job key to size and digest mapping. All supplied pages and the final
  count must reconcile before excluding those keys. The observer never needs unrelated payloads.
  Q99 now checks shared keys by physical size, digest, generation, access and encoding while
  retaining every occurrence's ordered whole-byte check.
- For each public origin use `public` with its pinned generation, the same independent tuple
  of approved Q105 members and exact protected bodies. The Q105 comparison checks the actual
  address map, parts and receipts. Readback must be direct from that origin. Only the selected
  route can count as served and needs its own Worker evidence. A staged match gives no public
  authority. Do not use the current public listing as the eligible set.

## Bounded progress and result

The following calls use the [observer](../build/publication/sessions/session_store_parity.py). The owner retains
the checkpoint document in protected state and the digest separately. Never accept a resume
pin supplied by the store. No object bytes are in the checkpoint.

```python
from factory.services.session_store_parity import Comparison, report

reader = Comparison(history, pin, directory, current)
result = reader.advance(3)
if result["status"] == "progress":
    saved = reader.checkpoint()
    reader = Comparison(history, pin, directory, current,
                        resume=saved.document, resume_pin=saved.pin)
    result = reader.report()
while not result["progress"]["done"]:
    result = reader.advance()
destinations["sessions"] = result
summary = report(history.cutoff, destinations)
```

`compare` is the one-call form. The private `reader.outcomes` maps requests to exact
results. Each one-call checker accepts a private `outcomes` dictionary for request or
occurrence results. Only the aggregate report belongs outside this protected caller.

The report lists `logical`, `physical`, `gaps`, `differences` and `status` separately per
destination. `progress` is provisional. `incomplete` means evidence is missing or changed.
`differs` records disagreement including denied versions. `verified` requires the expected
population and all its checks. Read both gaps and differences even on an incomplete input.
An unknown listing cannot establish an object's absence. Separate logical counts preserve
successful exact reads even when a neighboring occurrence, pointer or public origin fails.

The local observer admits up to 8,192 objects, 64 MiB of planned deltas, the bounded ITL
prefix and 1–256 objects per step. It keeps expected bytes and metadata privately in memory.
At each step it checks the bounded directory listing and the current decisions again. Resume
requires the same scope, source pin, file identities, sizes, timestamps and pointer versions.
Changing one invalidates progress. Start again from a newly pinned observation.

This exercise establishes local behavior on a quiescent directory. The original stores and
public approvals are stand-ins. It does not verify live source coverage, a cloud listing's
cursor and conditional version semantics, service identities, network transfer, policy
freshness across machines or cutover. A transport or inventory format without equivalent
evidence must remain incomplete. No host journal kinds, dark-run comparison or live counters
change.

## Review controls

At `6a434552d968` three [controls](test_session_store_parity.py) failed on invented inputs.
All three passed on the repair in `73fc72cee954`.

- A successful Git observation missing its preparation and a selected preparation missing
  its outcome could both leave a verified result. Check both directions of the join, even
  when a different attempt already bound the same revision.
- A checkpoint before an empty directory's first page could not resume. Reading that page
  must produce the same missing-object counts as a fresh comparison, including four missing
  receipts in the example.
- Invalidating an earlier verification gave the same reason as waiting for a first receipt.
  A corrected proof now yields `stale-receipt`. An unconfirmed transfer still yields
  `pending-verification`.
