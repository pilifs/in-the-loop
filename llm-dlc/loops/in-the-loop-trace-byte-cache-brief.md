---
queue.kind: product
queue.setup: none
---
# Reuse verified workspace log bytes across redaction policies

Deliver this change before the [current-drive storage brief](in-the-loop-proof-storage-current-drive-brief.md). An ordinary checked commit should reuse evidence about the bytes in an unchanged workspace gzip file across redaction-policy changes. The active policy must still determine the findings for those bytes.

On 8 December 2026, the Commons Pool landing's watcher-decision commit took 897 seconds. It hashed 7,713 logs, reused 940 of 942 session verdicts and reported zero archive snapshot byte verifications. While building the key for a session verdict, the checker calls `sound_local` to establish whether the workspace copy agrees with the manifest. The shared `check-cache.json` holds one redaction fingerprint at a time. A writer using another fingerprint can displace the evidence needed for that lookup. A replay with two policies reproduced the extra hashing even when the first policy's verdict was reused. [Session checker](../tools/sync.py) · [Snapshot verifier](../tools/redactor.py)

## Write the failing regression first

Use one session, one line of made-up JSONL, its gzip file in a temporary checkout directory, and an independently held ordinary copy. The manifest names the real digest. Give policy B one literal to refuse in that line that policy A permits. Exercise the production `check_sessions` path with real hashing, scanning and cache persistence. Supply the repository view and archive locations through the existing service interfaces. Reopen the caches for each invocation, as separate commands would. [Existing in-process fixtures](../tools/test_performance.py) · [Invocation services](../tools/sync_interfaces.py)

| Invocation | Observable result |
| --- | --- |
| A, cold | The session passes. Observe the workspace bytes being verified and save the result. |
| B, same files | B reports the made-up literal in the unpublished log. It reads what it needs to scan, with zero payload reads for **byte identification**. Save as an ordinary check would. |
| A again, same files | A reuses its passing session verdict with zero payload reads for identification. On the incident code this step rehashes the file before reusing that verdict. |

Count calls or bytes at the actual gzip read and digest boundaries, forwarding to the real functions. Compare findings with independent full checks under A and B using separate cache state. The regression should catch both redundant work and a missing policy-B finding even if the performance counter itself is wrong.

## Implement the cache boundary

- Persist two facts under a byte-verifier format version: a verified file identity maps to the SHA-256 of its compressed bytes, and that digest maps to the verified uncompressed SHA-256 and length. Include device, inode, size, modification time and change time in the identity. Record evidence only for a stable read of the same file.
- Keep findings, session verdicts and metrics comparisons under their existing dependencies. In particular, `checks.fingerprint` contributes to the session verdict. An identity hit authorizes reuse of a byte calculation alone. Full audits bypass saved evidence. Upload still hashes the exact outgoing gzip bytes and applies the current withdrawal and redaction decisions. [Upload path](../tools/trace_uploader.py) · [Cache contracts](../specification.md#local-caches)
- Use a separate private cache file so older writers can finish safely. Reuse the locked merge and atomic replacement pattern. Import only compatible legacy compressed-digest records. Establish a fresh file identity where the old record omits the device. Handle missing or malformed records as cold misses.

## Cover the remaining behavior at the cheapest boundary

Reuse existing tests for full audits, atomic saves, same-size corruption and publication. Extend them where an assertion is missing.

- **File changes.** Two tiny files suffice to show that changing one causes only its identity to be reverified. A same-size corrupt replacement with the old mtime must be detected even beside a good archive copy. Use a controlled callback for a mid-read replacement. Removing a file must invalidate its claim to be available.
- **Competing saves.** Have two cache instances read the same starting state, save in a chosen order and reopen. Check that the next caller sees both verified files. Include a legacy writer saving last.
- **Audit and upload.** Observe a full check reading bytes despite a warm cache. Exercise the existing uploader with a stand-in transport and require a mismatching outgoing gzip to be refused before any PUT.

Keep new regressions in the unit tier, in one Python process with tiny files. Supply stand-ins for jj, the queue and remote storage. Operation counts make the defect visible with one snapshot and on a fast machine. Wall time belongs in rollout evidence. [Test tiers](../../lib/README.md#tests)

## Stopping point

The A → B → A regression fails on the incident behavior and passes on the fix. Full checks agree on findings, changed bytes are detected, mixed writers preserve verified work, and the affected tests pass. In the results page, give the fixture size, the command and the per-pass reads alongside the verdicts. Identify which existing tests cover the other cases.

Expose workspace byte-verification counts and bytes inflated for identification in `sync.py perf` alongside the archive counter. Report cold and warm costs from the next naturally occurring comparable checked commits when available. The small regression is the acceptance test. Snapshot segmentation, historical cleanup and queue scheduling belong to separate work.
