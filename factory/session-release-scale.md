# Deliver a large approved version in the isolated rehearsal

The [staged exercise](../build/publication/sessions/session_release_scale.py) is inactive. Its caller supplies
invented records and local stand-ins. It has no promotion, public binding, network,
publication, withdrawal or cleanup operation. All receipts and counts are disposable.
The live handler is unchanged. Existing [release exercises](session-release.md) still
use the 16 MiB encoded and decoded limits and the 64 MiB base64 bridge.

## Repeat locally

Use the empty private environment in [the offline comparison](session-preflight.md#start-with-an-invented-comparison),
including the single timing file, two empty list checks, a private absolute `TMPDIR`
outside `/tmp`, local Git, Python and Node. Linux must expose the caller's own file
descriptors under `/proc/self/fd`. Use only the named examples. Do not pass a real
session, Git range, store, published object, permission, credential or URL.

```bash
session_store_check lib/tools/test_costs.py run --no-retry --dry-run factory/test_session_release_scale.py
# After checking the permitted quick selection
session_store_check lib/tools/test_costs.py run --no-retry factory/test_session_release_scale.py
session_store_check -m factory.session_release_scale_example small
session_store_check -m factory.session_release_scale_example encoded
session_store_check -m factory.session_release_scale_example decoded
session_store_check -m factory.session_release_scale_example byte-limit
session_store_check -m factory.session_release_scale_example aggregate
session_store_check -m factory.session_release_scale_example record-limit
session_store_check -m factory.session_release_scale_example records
session_store_check -c 'import os
os.execvp("node", ["node", "build/publication/sessions/session_release_worker.mjs", "--stage-controls"])'
```

The [example](../build/publication/sessions/session_release_scale_example.py) builds a disposable Git difference,
earlier log, current log and helper. It freezes the independent release selection,
creates a portable copy and exercises the supported Python entry
`rehearse(service, census, review)`. A `verified` answer describes only this local
delivery. An expected refusal is a successful negative control. Nothing advances
a release or records a public receipt.

## Evidence at each step

| Step | Evidence required | Example refusal |
|---|---|---|
| Eligibility | Exact Q105 release plan, independent canonical census, Git range, tested and scanned tip, live workspace decisions, holds, aliases and destination generation. ITL cuts also require the exact public permission. | Silent end, retained-only or unbound cut, shared withheld address, superseded target or pending removal |
| Coverage | Same pinned [Q158](session-pages.md) events, revisions, occurrences, primary links, release grants, pricing and metadata. Reconcile every page and object. | Absent frame, stale view or incorrect grant |
| Whole-session approval | One decision by the disclosure owner over the complete selected root with all public helpers and historical links. The Q158 decision and the Q105 approval for the exact encoded object are both required. | Incomplete review, omitted helper, exhausted byte or record budget |
| Historical lookup | The requested earlier revision must resolve through the original reader with its exact representation. Every earlier main version must also be a complete-record prefix of the checked current bytes. | Missing receipt, changed link or unsupported correction |
| Delivery | Independent private receipt, current render, target permission and deterministic Q105 encoding. Stage one anonymous file per exact address on the selected disposable origin. | Interrupted write, partial record, changed marker or unsupported encoding |
| Direct readback | Verify every gzip member, both digests and both lengths through a read-only descriptor. Drop all writers before serving. | Missing final segment, unexpected suffix or changed bytes |
| Service | The actual isolated [Worker export](../llm-dlc/infra/cdn/src/worker.js) must return correct HEAD, GET and two warm query aliases per object. Recheck authority before exposure, during streaming and after waiting. | Changed route, denied name, stale generation, failed read or mismatched response |

`eligibility(census, pin)` can explain a withheld member before a release plan exists.
It validates only that preliminary shape. The full operation repeats Q105 freeze and
uses the existing release decision logic behind a fence that refuses any request to
start cleanup. The `Review` supplies the original receipt, current independent pin
callback, full disclosure callback, exact grants, page metadata, pricing, revision and
byte budget. The reviewer must invalidate the selection on any change to authority.
A hash match, shared bytes, membership, an old URL or a portable coverage count
cannot replace any of these inputs. The [protected evidence rules](session-occurrences.md)
remain in force.

## What is bounded

- Use one complete session of up to 32 selected versions, one route and generation,
  no job obligations or corrected representations. A helper needs its own grant and
  scope. The selected earlier main versions require exact links. The census limit is
  16 MiB. Wider or mixed shapes stop this path.
- Approval still defaults to 4 MiB. The existing explicit ceiling is 64 MiB across the
  current root and helpers and 16,384 records. Existing 4 MiB release records, 128 links
  per lookup, 8,192 approved rows and links and 16 MiB metadata limits still apply.
  Q158 reconstructs one bounded complete approval. Q105 private restore and render may
  also materialize a whole version. The exercise does not offer streaming approval.
- Delivery accepts up to 64 MiB encoded and 64 MiB decoded per version and 128 MiB
  of staged files in total. Only the exact deterministic concatenated gzip
  representation is supported. The [bridge](../build/publication/sessions/session_release_worker.mjs) passes at
  most 64 KiB of control data and inherited read-only descriptors. No base64
  request or response payload crosses the bridge in this mode. The existing
  compressed destination writer and its decisions are independent.
- The [staged reader](../build/publication/sessions/session_release_stage.mjs) verifies the full object before
  returning a response. It streams gzip input in 64 KiB blocks and checks expansion
  against the promised length. The cache keeps a descriptor and per-block hashes.
  GET rereads each block, checking its identity and the current route before exposure.
  HEAD independently verifies both representations. A query shares the cache key.
  The child asks for renewed authority before each request, before responding and
  every MiB of a GET. A changed generation or denial fences stream pulls and delayed
  fills. An earlier response cannot be recalled.
- The bridge counts bytes while consuming the actual Response and rechecks its
  digest. Its output contains aggregate measurements only. It never returns log
  bytes to the parent. Once an invocation ends, its origin and cache disappear.
  The exercise cannot establish remote durability, distributed revocation or
  behavior of a deployed runtime.

## Measured boundaries

One isolated Linux run with Node 24 used these invented inputs. Compression sizes
are implementation dependent. Scratch below counts the staged representations,
separate from the portable file, the 155,648-byte Q158 index and private fixture
custody. Process high-water measurements include fixture setup. A child may inherit
the parent's high-water mark at launch. They are separate readings and cannot be
added to infer simultaneous resident use.

| Case | Root decoded bytes | Root gzip bytes | Approval bytes / records | Staged bytes | Python / Node peak KiB | Outcome |
|---|---:|---:|---:|---:|---:|---|
| Small | 163 | 102 | 259 / 3 | 204 | 35,608 / 60,180 | Original and staged bridges agree |
| Encoded | 30,421,731 | 23,054,435 | 30,421,827 / 466 | 23,054,537 | 176,712 / 176,712 | Replacement verified |
| Decoded | 17,825,827 | 18,430 | 17,825,923 / 19 | 18,532 | 107,028 / 107,028 | Legacy verified |
| Byte ceiling | 66,060,323 | 68,156 | 67,108,864 / 65 | 69,287 | 295,512 / 295,512 | Verified |
| Aggregate | 66,060,323 | 68,156 | 67,108,899 / 65 | 0 | 228,556 / absent | Covered, byte budget exceeded |
| Record ceiling | 786,371 | 802,771 | 786,467 / 16,384 | 802,873 | 45,660 / 64,512 | Verified |
| Records | 786,419 | 802,820 | 786,515 / 16,385 | 0 | 35,648 / absent | Covered, record budget exceeded |

The encoded case consumed 69,163,611 response bytes over nine GETs and three HEADs
using a 1,019-byte control message. Each positive case had six cold reads, six hits,
three verified addresses and one exact earlier link. A separate revoke at the
child's first response fence left three direct reads and zero served versions.

The 30 staged Worker checks include a lost segment, a changed gzip header, a
wrong decoded digest, unsupported input, late denial, delayed fill, warm queries,
a switch, a fresh-generation rollback and an interrupted stream. Both origins also
demonstrate direct absence and GET, HEAD and query absence. An object blocked
by policy may still exist privately. Denial alone proves no physical absence.

The 64 MiB encoded object ceiling, 128 MiB aggregate staging ceiling, maximum
control size and maximum number of versions were not exercised at full scale.
The original bridge limits were left intact. No larger approval was attempted
beyond the two expected refusals. See the [separate decision proposal](session-approval-proposal.md).
