# Disposable session migration results

## Existing reader example

On 27 December 2026 the first Q106 reader comparison called
`factory.session_occurrence_fixture.exercise()` on an invented checkout under
the experiment limit. At `b34164ec7b4ecda67bf80b96908a186002114393` the call to
`Scene.archive` reached the plain Q101 planner and failed with
`AttributeError` because `ArchiveSource` has no `seek`. Both the fixture and
the protected source were already on the integrated base `1681d44ac4453fc9862e5108ab64692f17c11cfd`.
This is an outstanding compatibility issue in the existing example. It confers no
release or transfer authority. The Q106 consumer exercises the grant-bound writer
separately. Keep the old example out of switch evidence until its own check passes.

## Decision for each stage

**Stop all production changes.** The [repeatable exercise](../../factory/session-cutover.md)
ran in 18.047 seconds on one shared host. Each simulated approval, store, account,
journal and input was disposable. Its only enabled path is the explicit
[fixture command](../../factory/session_cutover_trial.py).

| Change | Disposable result | Evidence still needed before any live decision |
|---|---|---|
| Capture | Go for the invented provider set | Approved coverage since the last rule change, provider continuity and recorder confirmation |
| Private transfer | Go for the persistent local stand-in | Hosted conditional writes, isolation, readback, budget, lease and recovery evidence |
| Readers | Go for exact supported pins, pause incomplete ones | Resolve the existing example above, check all historical links and unsupported permissions |
| Commits | Go at the restored accepted tip | Independent live comparison, recovery keeper and compatible consumer population |
| Serving | Go for the authorized synthetic set, refuse drift | Destination and withdrawal evidence, Security review, separate serving approval |
| Retirement | Report only | Verified backup authority, complete references, settled work, recorder and helper decisions, separate per-object approval |

## Input comparison

The [projection](../../factory/services/session_cutover.py) imports metadata into a private
SQLite database. It holds no copied log bodies. The caller pins the legacy export and
its source positions, Git range, policies, five location generations, journal identity
and ordered prefix externally. It checks earlier rows on every resumed batch and the
whole imported projection before access. Only an append to the same journal can extend
that range. A changed export needs another frozen comparison.

The old four-store audit of the invented export took 4.60 ms. It identified 13
occurrences in 10 sessions, 3 bindings, 4 manifest-only occurrences and one withdrawal
found only in manifests. Eleven versions were verifiable, one excluded and one absent.
The last remains locator evidence. There were 3 public, 5 pending, 2 withdrawn,
1 unpublished, 1 withheld and 1 resealed dispositions. The import preserved original
receipts, source rows and protections separately from native events.

| Imported area | Rows |
|---|---:|
| Protections including manifest restrictions | 10 |
| Source catalog including repeated evidence | 15 |
| Original store receipts | 18 |
| Native events | 36 |

The bounded run took 381.53 ms including checking retained evidence and catching up.
After seven rows the lag was 63. Nine events arrived before the final fence. Twelve
batches finished with zero lag. The largest batch held 4,064 encoded metadata bytes.
The SQLite projection occupied 57,344 bytes. The trial uses at most 32 rows per batch,
64 KiB per row, 16 MiB of materialized metadata and the short v1 replay bound. SQLite
and filesystem overhead are additional. Resume rechecks the prior rows and may be
quadratic across many batches. Production-sized and wide-preparation histories need
qualification. This receiver refuses unsupported evidence.

The [independent comparison](../../factory/session_cutover_inventory.py) resumed an
ITL continuation and a physical inventory walk separately. It compared four captures,
four bindings and four archive decisions with the separate schedule and object
observations. All four versions, 13 objects, 3 distinct parts, 4 receipts and 2 pointers
verified. The native writer used 15 PUT, 25 GET and 25 HEAD including a lost reply.
The shadow added zero origin calls. An omitted observation produced a difference,
a lagging or incomplete sample received no credit and a changed rule started at zero.
The incident script exercised a corrected receipt, failed attempt, open and refused
preparation, an input gap and refusal of the now stale view.

| Provider | Main observations | Child observations | Other inputs | Live credit |
|---|---:|---:|---|---:|
| Claude Code | 3 | 3 | Private tool output | 0 |
| Codex | 3 | 0 | Private helper | 0 |
| Antigravity | 3 | 3 | Independent provider census | 0 |
| Pi | 0 | 0 | 3 private checkpoints | 0 |
| OpenCode | 0 | 0 | 3 private checkpoints | 0 |

Initial co-activity, a silent append and resumed activity produced 15 unadmitted
occurrences and no delivery requests. Offline checkpoint projectors and validators are
stand-ins. The independent reader comparison recovered five memberships, restored
58 approved bytes, kept four pending tail bytes, refused four unsupported requests,
and preserved the earlier binding under correction. The mixed release with unresolved
obligations stayed paused. The independent fixture counts are deliberately separate.
No live provider or effect observations were collected.

## Recovery at the first event-only tip

The [owner experiment](../../factory/session_cutover_owner.py) uses the disposable
Git writer and ITL journal, Q174 snapshot and restore, Q175 protected source and
Q176 adapter against a different process over a local Unix socket. SIGKILL stops the
fixture writer on each side of the pointer change. The service restarts from its
directory. The old authority becomes inaccessible to the new owner, which starts in
an empty directory at the same absolute path. The policy and trusted keeper name
survive independently in the fixture driver.

| Kill point | Durable moves before recovery | Snapshot file bytes | Peak sampled coexistence bytes | Recovered bytes | Receipts |
|---|---:|---:|---:|---:|---:|
| Before pointer | 1 | 230922 | 1066109 | 139 | 1 |
| After pointer | 2 | 230923 | 1066350 | 139 | 1 |

Each run accepted only the authored file. No generated session material appeared
in the change. Each rejected a second live owner, a damaged index, a damaged journal
copy, a missing backup, a wrong keeper digest and a stale stream write after takeover.
The restored authority refused effects until establishment. The same pending request
completed from the remote inventory without a producer. Repeating it emitted no
effect. The accepted Git tip, binding and independent original rendering matched.

Both trials counted 35 GET, 16 HEAD, 19 PUT and one LIST including store preparation,
condition controls, claims and a refused stale PUT. Each included exactly one PUT
of a payload, one of an inventory and one of a receipt. Coexistence is the largest
sum of apparent local file lengths sampled at interruption, before discarding restore
staging and after readback. It includes the offline original host, service directory,
keeper and recovering host where present. It excludes memory and unobserved transient
allocations. Q174's recovery snapshot is a complete copy. The metadata migration
itself creates no second payload corpus. A denied off-host copy remains unverified.

## Serving and rollback

The [serving rehearsal](../../factory/session_cutover_release.py) exercised 12
private owner changes. It moved forward, back to a compatible implementation and
forward again at the unchanged accepted tip. Interrupted updates and repeated
acknowledgments advanced each epoch once. The old Worker remained selected through
the private exercise. A separate frozen historical selection powered disconnected
staging. A hold and unknown eligibility both blocked the first write.

One late unpublication interrupted purge. A new authorized publication and a
withdrawal after switching created drift. Rollback failed first with cleanup pending
and again after purge while the old origin lacked the new object. Only a new intent
after reconciliation and fresh readback allowed rollback. A split retry destination
was refused. The two denials survived backup and restore. One restricted snapshot
remained preserved. There were zero unresolved removals at the end.

| Serving origin | Part writes | Bytes written | Direct reads | Worker reads | Warm hits | Final objects / bytes |
|---|---:|---:|---:|---:|---:|---:|
| Legacy | 4 | 183 | 81 | 14 | 7 | 2 / 115 |
| Candidate | 4 | 183 | 73 | 10 | 5 | 2 / 115 |

The separate two-binding Worker checks covered 18 approved and 43 denied address
observations with HEAD, GET and a warm query. The isolated Worker exercise passed 33
checks including delayed fills. A separate mixed Git release with five approved members,
three exclusions and one job reconciled both lost replies, preserved two restricted
copies, then left two addresses on each origin with no pending removal.

## Retention and cost

The [retirement pass](../../factory/session_cutover_retirement.py) counted physical
links and exercised one compatibility reader with both formats. On four tiny versions
the page and gzip stand-ins wrote 90 payload bytes in 0.67 ms including readback.
The native directory trial took 234.24 ms including fixture setup, event preparation,
conditional writes and verification. It stored 11,913 bytes including metadata,
using 15 PUT, 24 GET and 25 HEAD. Separate pin collection used 15 GET and 5 HEAD.
Both cold readers together took 3.11 ms with 35 GET and 10 HEAD on the new side.
The fixture rejected a borrowed receipt and denied a native request even with
identical legacy bytes available. These different operations on small invented inputs
cannot predict relative production latency, throughput or price.

| Independent destination | Verified versions | Objects | Receipts | Physical payload and metadata bytes |
|---|---:|---:|---:|---:|
| Restricted originals | 1 | 1 | 1 | 33 |
| Ordinary originals | 1 | 1 | 1 | 22 |
| Private sessions | 4 | 13 | 4 | 11913 |
| Old release origin | 2 served | 2 | 2 | 66 |
| Candidate release origin | 2 staged | 2 | 2 | 44 |

The old archive, rendered pages, spool, retained version and checkout link had
90, 4, 6, 24 and 1 apparent bytes respectively. Eleven names covered nine distinct
files. Counting allocated blocks once per device and inode gave 36,864 bytes. The
new directory added 53,248 bytes, for 90,112 bytes together. Shared physical extents
across different inodes are outside that count. Stopping both routine writers added
zero writes. After eviction of a disposable cache all versions still restored, and
reactivation wrote a new version. No archive object was physically retired.

## Outstanding limits

Independent cases use distinct invented populations. The combined controller checks
their results as prerequisite evidence. It cannot attest to one complete real corpus.
The switch ledger and approvals model a serialized operator. They cannot fence a
deployed service. The serving exercise keeps store generations distinct from its
binding epoch and uses fresh, disconnected Worker calls. Distributed purge, surviving
former hosts, wider journals, real credentials, native offline readers, actual producer
retention, live policy selection, copy capacity and destination isolation remain open.
The Q172 example above remains unresolved. Keep all live operations with their
existing owners and both fallback mechanisms in place.
