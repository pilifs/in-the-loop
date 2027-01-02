# Rehearse a session release and withdrawal

Everything in this exercise is disposable. The only caller supplies [invented records](../build/publication/sessions/session_release_fixture.py).
There is no flag on the real checkpoint, promotion or unpublish commands. The real review,
disclosure, test, hold, writer, publication and human-only gates stay in force.
The exercise cannot promote a checkout, connect to an origin or change a route.

## Repeat the example

From the checkout with the existing Git, Python and Node executables on PATH, run the block in Bash.
Use a new scratch directory and check the empty list before beginning. The output of the exercise
contains counts only. Never substitute real evidence or destinations.

```bash
(
  set -eu
  umask 077
  D=$(mktemp -d "$HOME/.cache/in-the-loop/session-release-XXXXXXXX")
  mkdir -p "$D"/{tmp,state,data,config,cache,archive,store,lists,transfers}
  session_release_trial() {
    env -i PATH="/usr/bin:/bin:$(dirname "$(command -v node)")" LANG=C.UTF-8 \
      HOME="$D" TMPDIR="$D/tmp" XDG_CACHE_HOME="$D/cache" XDG_STATE_HOME="$D/state" \
      XDG_DATA_HOME="$D/data" XDG_CONFIG_HOME="$D/config" ITL_TRANSFERS_HOME="$D/transfers" \
      ITL_ORIGINALS_HOME="$D/archive" ITL_ORIGINALS_STORE="dir:$D/store" \
      ITL_ORIGINALS_CACHE="$D/lists" ITL_ORIGINALS_UPLOAD=manual python3 -B "$@"
  }
  test "$(session_release_trial llm-dlc/tools/artifacts.py list --offline --json)" = '[]'
  session_release_trial -m factory.session_release_fixture
  session_release_trial lib/tools/test_costs.py run factory/test_session_release.py
  session_release_trial lib/tools/replay.py run session-release
)
```

## Expected result

The three-commit difference contains a merge, a legacy log that needs a corrected representation,
a manifest-only child, two accepted boundaries of an ITL stream and a selected session without
a commit. One job requires its own original. A restricted helper, scratch work, an unrelated
session and the post-freeze append contribute no served bytes.

| Observation | Legacy addresses | Replacement addresses |
|---|---:|---:|
| Empty | 0 | 0 |
| After staging, before promotion | 5 | 0 |
| After promotion and after both lost replies are resolved | 5 | 5 |
| Withdraw the shorter prefix and its extension | 3 | 3 |
| Unpublish the child separately | 2 | 2 |

The unrelated neighbor shares the first record and remains readable. Both affected
prefixes have verified restricted snapshots. No cleanup remains pending in the clean scenario.

The fixture wrote five whole objects (249 gzip bytes) to the legacy stand-in and four
distinct members (183 bytes) to the replacement. The counts are specific to these small inputs and
the local gzip implementation. The replacement stores a member for each completed line,
then joins immutable members in the approved order for the historical URL. This avoids resending
a growing prefix. It adds per-record overhead, particularly for small records.

`work` reports payload writes (`putBytes`, `putParts`), compatibility assembly including
direct reads and independent comparison (`assembledBytes`, `directReads`), and Worker reads
and hits. In the mixed example the legacy side assembles 747 bytes over 23 reads. The replacement
assembles 1,494 bytes over 38 reads, including the second reconciliation at promotion. Its Worker
makes 10 reads for five HEAD and five GET requests. Five query aliases hit the cache.
The separate Worker exercise reports its own counts. These local operations measure no real
network, latency, request charge, eviction rate or deployed service.

## What closes each step

1. The [bare Git substitute](../build/publication/sessions/session_release_git.py) starts empty and has no transport.
   An ordinary checkpoint advances only its disposable develop ref. A separate person request
   pins the old main, tested develop and the complete ancestry difference. Every trailer, job,
   changed or referenced manifest, current pointer and child contributes. The three legacy
   layouts are recognized. A digestless trailer cannot close an obligation here.
2. [Freeze](../build/publication/sessions/session_release.py) verifies the independent census and target decisions
   against the pinned [event prefix](session-events.md), [accepted commit pins](session-commits.md)
   and [reader census](session-readers.md). The fixture produces the same accepted and satisfied
   associations using event replay in memory. It does not consult a live writer. A private
   candidate adds no obligations. A non-committer requires explicit selection. Later activity
   cannot extend the frozen inventory or replace a prefix on retry.
3. [Private custody](../build/publication/sessions/session_release_custody.py) requires the original and corrected
   representations, along with job originals. It checks whole receipts or restores a pinned
   [segmented capture](session-archive.md). The [redaction owner](session-redaction.md)
   applies a stricter policy to the already published example and independently checks the
   prior markers. The correction has its own address. A release needs an explicit approved
   object and, for ITL cuts, a public read request for the exact destination and generation.
4. [Delivery](../build/publication/sessions/session_release_delivery.py) records an attempted transfer separately
   from direct readback. The [parity comparison](session-parity.md) checks the entire served
   inventory against the plan, with a separate exact comparison of underlying parts. The
   selected Worker must serve the approved encoded bytes and decoded length and SHA-256.
   A staged copy has no public receipt. A bad reply, held session, unknown decision, incomplete
   review, missing workspace, stale test result or changed generation stops advancement.
   A waiting hold covers every session. Keep decisions cover their named sessions independently.
5. Recheck after waits and immediately before the final atomic update. A single local Git ref
   transaction verifies develop, leases main and creates an annotated tag on the exact tested
   revision without generating a release commit. After a lost PUT reply, read the selected
   object before retrying. After a lost Git reply, verify the exact tag bytes, peeled commit
   and main before doing anything else. Recovery acknowledges an earlier transaction. A
   fresh read still needs current authority and served evidence.
6. Withdrawal and unpublication are separate simulated human operations. First deny both
   names of a correction, plus every dependent longer cut. Track pending work through deletion,
   purge and a separate absence check at both destinations. After local eviction, verify the
   exact compressed representation from the private archive and independent restricted readback
   before claiming custody. Missing custody stays owed. An unpublication also stays absent and
   requires a person to resolve. A restored denial list needs the independent final count and
   digest, including withdrawals unknown to the local census. A partial restore blocks use.

## Worker and remaining checks

The [bridge](../build/publication/sessions/session_release_worker.mjs) loads the actual [Worker source](../llm-dlc/infra/cdn/src/worker.js)
and calls only its isolated `releaseTrial` export. The default handler never selects it.
Only the synthetic `release.invalid` request origin is admitted. The path remains
`raw-traces/UUID/SHA256.jsonl.gz`. No segment, descriptor or latest pointer is served.
The two origin bindings have separate read identities. GET and HEAD check both digests and
lengths. A redirect is never followed. A generation change discards the old cache.
Denial precedes lookup and fences pending reads and delayed insertions. A query shares
the original cache key. The bridge uses a fresh local cache per invocation. Its
`--exercise` path also tests a warm cache across selection, rollback, purge and delayed fill.
The Node decoder accepts concatenated members. Limits are 16 MiB per encoded or decoded
object, 4,096 requests and 64 MiB per bridge input and total base64 response bodies.

This is a serialized fixture with explicit test decisions and simulated principals.
It cannot authenticate a person, establish policy completeness, recover real credentials,
test live remote leases, verify the actual archive, recall prior downloads or prove distributed
cache revocation. Security review should examine independent selection and restricted custody,
denials and overlap through retries, exact representation checks, stale origin grants and
in-flight cache fills. Before any real use separately verify private review and disclosure
decisions, all historical aliases and withdrawals, leases and restore boundaries, provider
gzip support, origin isolation, cache invalidation and rollback on the actual infrastructure.
No activation, public origin, preview route, backfill or cleanup follows from this rehearsal.

## Review controls

On the first submission `ea5ffb30eab3`, the two added [withdrawal checks](test_session_release.py)
failed on the original implementation. The expanded Worker exercise also failed before selecting
a route. All three observations used invented addresses. The original handler remains unchanged.
The repair in `89ca3c5778e9` passed both withdrawal checks and all 33 Worker assertions.

- A revised address could leave its original and later extension reachable. Every ITL revision
  now shares the aliases of its root observation. Each of three names for the same observed
  boundary reaches all three names and the longer prefix. A denial of only the longer prefix
  still leaves the earlier boundary available.
- A withdrawal in a second workspace could leave the staged correction in place. An interrupted
  purge for an unrelated address could persist across promotion. The rehearsal now completes
  outstanding deletion, purge and absence checks before advancing, then takes a fresh authority
  snapshot. Recovering an already accepted Git transaction only acknowledges that outcome.
- Purge could fail before first selection or immediately after a failed selection.
  An absent cache now needs no operation and the address stays denied.
