---
queue.kind: product
queue.setup: none
---
# Publish promotion logs in parallel within the host’s budgets

## Outcome

Make the log-publishing phase of `sync.py release` fast enough to use the proof VM’s 6 Gbps connection, which is live (the user, 2026-12-07). Prepare several logs concurrently, keep the network supplied, and leave capacity for proof jobs, checkpoints and private archive receipts. For every input, publish exactly the bytes the serial writer would publish or give the same refusal. An interrupted release must continue from its verified work. [Release contract][spec] · [Current publisher][publisher]

The incident was promotion `20261205T144558Z-0d3841859eb3`. The operator’s 38-minute sample reported 256 of 1,258 logs uploaded, 5.55 GB sent, 152 logs re-sealed, about one CPU core in use on a 30-CPU machine, and a median transfer-slot wait of zero. Extrapolating that sample gives about 27 GB and 187 minutes. The upload-only lower bounds for that volume are about 73 minutes at 50 Mbps and 36 seconds at 6 Gbps. The actual publication also prepares the bytes, makes requests and reads the result back from the CDN. Treat the incident totals as estimates and the suspected costs as profiling questions.

## 0. The order of work, and its gates

Added at the user's word (2026-12-07), after a review of how complex `llm-dlc`'s code has become. These come before sections 1 to 4 and bind them.

- **Equivalence comes first, and gates everything after it.** Build the comparison with the serial writer, the *Serial equivalence* row of the acceptance table, before any change to the publishing path. Run it on every later commit, and land no performance change it has not passed. On the real record, add one named control: the 24 logs withheld under VF-088. The 2026-12-02 promotion (`472c73da`) records all 24 in its manifests. In a rehearsal over a range that holds them, the candidate writer must withhold each one exactly as the serial writer does. Report which source each withdrawal came from: the promoted tree's manifest, a recorded fact, or `promotion.withheld_here`'s inference. None may be queued for upload or written to the stand-in CDN. Separately, `e61d882b/50a460f7fcb9` stays public, as VF-088 decided (`88fa62a4`, closed in `0eb5f996`). Any differing disposition stops the work and is reported to the user before any live release. [VF-088][vf088]
- **Take the re-reading out of the release before building anything parallel.** Do section 4's first item first: re-read sealed, unpublished logs after each stamp of the rules, or at checkpoint time. Then profile again. In the incident, 956 of 1,258 logs were re-read during publication. Parallelise only the stages still bound after that, and say in the results page what the re-reading change gained on its own.
- **Keep the new code out of `sync.py`.** The parallel publisher is a module of its own, with a narrow interface: the frozen commit and the pending set go in, and verified publications and their facts come out. `sync.py` and `promotion.py` change only where they call it. Write no new function longer than about 100 lines. `sync.py` is still the largest and most-changed file in `llm-dlc` (about 4,800 lines since trace publishing and the uploader moved out of it on 2026-12-07), and this work must not make it larger.
- **Build on the modules the refactors extracted, and bind them explicitly.** Served-log fetching and digest verification live in [`served_logs.py`][served-logs], the batched Git object reader in [`git_objects.py`][git-objects], and manifests and upload receipts in [`trace_store.py`][trace-store]. Since 2026-12-07 the uploader is no longer in `sync.py`: [`trace_uploader.py`][trace-uploader] owns the CDN transport (immutable writes with read-back verification, withdrawals, the R2 credentials and the cache-purge token, and the transfer budget every request goes through), and [`trace_publisher.py`][trace-publisher] renders session summaries, indexes and run records and applies the publication gate. The links into `sync.py` further down are pinned to the incident's release (`0d384185`): `Uploader.upload`, `put_log`, `upload_jobs` and `served` are now in `trace_uploader.py`. The parallel publisher calls these modules. Where it needs more, such as a streaming check of the full served body or reads paged across workers, extend them rather than writing a second implementation, and move nothing back into `sync.py`. Give the publisher its dependencies the way every trace command now takes them: the `Services` record of [`sync_interfaces.py`][interfaces] (repository, local state, traces, decisions, operations), never the `sync` module itself.
- **Stage under the storage brief's data root.** `in-the-loop-proof-storage-current-drive` runs before this brief and lands a data root with a `staging/` area and its budgets. Put staged files and any spool there, through its router, and count them against its budget. Make no staging place of this brief's own.

## 1. Establish a repeatable baseline and fix the unit of progress

The serialized section in `Uploader.upload` includes the snapshot, scan and optional re-seal. The existing process pool helps cold scans and redaction. `Rules.resealed` walks lines in the calling process. On the network side, with the default budget of four requests and two writes, a PUT larger than 1 MiB can use only one of the write slots. The other is available for small writes. Profile these constraints separately. [Upload path][upload] · [Process pool][pool] · [Re-sealing][reseal] · [Transfer admission][admit]

Fix a counting error before timing the change. One verified re-sealed log produces a `resealed` fact for the original and a `public` fact for its replacement. An isolated one-log check of `publish_pending` returned `published=2` for one completed upload. The rehearsal compares that number with the files served. Keep both facts. Count requested logs, distinct verified public objects, objects already present, actual PUTs, re-seals and facts separately. Preserve those units across a resume and label earlier receipts with their original meaning. [Writer counters][counters] · [Rehearsal check][observe]

Run the serial and candidate writers on the same reproducible pending set, decisions, source bytes and initial caches. Include representative compressed and expanded sizes, a large outlier, shared prefixes, already-served logs, unchanged logs and logs requiring re-sealing. Exercise warm caches, cold caches and full audit. The historical integration rehearsal uses `--base 472c73dab0c1 --rev 0d3841859eb3`. It copies current publication facts, so a later rehearsal may have little left to publish. Use a deterministic synthetic corpus in isolated state for the repeatable load comparison. The directory CDN also bypasses network admission. Use a budgeted transport stand-in for concurrency and latency tests. Keep seeding and the default test gate outside the reported publishing interval. [Rehearsal setup][rehearse] · [Directory transport][put]

Measure lock wait and hold time, parent and worker CPU, snapshot reads, decompression and hashing, scan hits and misses, re-sealing, post-transform checks, compression, staging, PUTs, served GETs and fact handling. Record queue depth, aggregate peak memory, staging bytes and **newly published and verified compressed MB per wall-clock second**, with prepared MB/s reported separately. Attribute the reported 44.6 GB of `rchar` before optimizing for disk. It counts bytes returned by read-like calls. Compare physical reads, IPC and repeated reads of the publication facts, which the current withdrawal check reads and sorts. If that lookup dominates, preserve live withdrawal visibility while reducing the rereads. Profiles and reports contain counts, timings and digests. [Publication lookup][lookup] · [Earlier profiling work][perf] · [Linux I/O counter definitions][io]

## 2. Bound CPU work by both processors and bytes

Use one process pool for preparation. Cap workers by the publisher’s CPU affinity and quota, with room for active proof jobs. Admit work against a separate aggregate memory allowance. A 250 MB expanded log can coexist with its compressed input, decoded lines and Python objects, transformed output, scan caches and transfer buffers. Measure peak memory for the entire process tree across size classes. Reserve conservatively per item against host and container headroom, bound the count and bytes of completed work waiting for the network, and keep the runner’s memory floor available. Give an oversized item a bounded streaming or single-worker path when it fits. Report the required headroom when it cannot fit. [Existing CPU pool][pool] · [Runner capacity][capacity]

Dispatch immutable input files to workers. Return a verified staged-file reference and small results so hundreds of MB do not cross a Python process queue. Keep files private and bind the bytes checked to the bytes handed to the sender. Workers use the loaded scanner and literal fingerprint and the allow-list and review decisions of the frozen commit. The coordinator owns cache writes, private marker records, archive custody, network admission and publication facts. Preserve the serial fallback on a worker failure or fingerprint mismatch. Use one CPU budget across file preparation and cold scans so workers cannot each start another full pool. [Frozen decisions][decisions] · [Scanner identity][fingerprint]

Use the profile to choose per-line optimizations. Two candidates are computing the approved-marker lookup once per decision set and preserving a line’s original bytes when it provably needs no work. The rules examine decoded JSON strings, including keys, and normalize terminal color codes for review matching. A shortcut must send ambiguous input through the ordinary decoder. Exercise escaped strings, nested keys, Unicode, color codes, malformed lines and exact newline handling. Preserve the fallback that leaves approved values marked when restoring them would create a leak, then checks the final bytes again. [Rule semantics][reseal] · [Existing controls][tests]

## 3. Keep one transfer budget and verify the full served response

Tune the existing host-wide request and write limits. Give promotion a configurable ceiling **within** that budget and retain room for a small receipt or session upload while large logs are in flight. Measure the large-object reservation alongside `LLM_TRACES_UPLOAD_JOBS`, `LLM_TRACES_PUT_JOBS` and the active backend. On the fast-link profile, raise concurrency only while verified throughput improves and competing work keeps making progress. Preserve retry delays and the fallback transport’s conservative write concurrency. A second independent budget would recreate the competing uploaders the shared limiter was introduced to coordinate. [Host budget and rationale][transfers] · [Uploader limits][limits]

Stream the complete gzip response from the **served URL**, decompress and hash its entire content. This can reduce peak memory and overlap verification with work on the next log. A HEAD, origin checksum or sampled range cannot establish the receipt’s claim about the bytes the CDN served. Recheck withdrawal of both the named and replacement digests at the last point before a PUT starts, including after waiting for a host slot. Preserve create-if-absent semantics and the existing handling of a withdrawal during an in-flight request. Record each verified publication immediately. A missing, truncated or mismatching response must withhold the public fact. [Current served-body check][served] · [Publication and withdrawal][publisher]

## 4. Three adjacent fixes the same release showed

Added at the user's word (2026-12-05), from the advisor's notes on this promotion:

- **Re-read logs after a rules change, not at promotion time** (done first: see section 0). In this release, 956 of the 1,258 logs to publish had not been read under the rules in force, because the redact-by-default rules changed after they were sealed. The promotion read each one as it published. Read sealed, unpublished logs again in the background after each stamp of the rules, or at checkpoint time, so that a promotion finds them already read. This is the writer's own principle, "prepared before, not during", and it removes that work from the publishing phase instead of only spreading it over more cores.
- **Let the release and checkpoints take turns by themselves.** Checkpoints already queue behind each other through the machine's lock (`checkpoint.py`), but the release writer takes no lock. For this release a person asked the watcher to hold checkpoints by hand. Because the queue's `next` lands, checkpoints and dispatches together, that stalled a delegated round for about an hour. Have the release take the same lock around its push, so a checkpoint waits for the push alone, and landings and dispatch go on during publication. This is one case of VF-121 in `verification/findings.md`.
- **Say how long a live release will take.** The rehearsal measured about 23 minutes publishing to a folder. The live release took roughly 1.5 to 2 hours. Have the dry run or the rehearsal estimate the live duration from the transfer log's recent rates and the bytes to send. When a rehearsal is cut off after its writer has finished, its record should say so, not "not run".

## Acceptance and rollout

| Exercise | Evidence to deliver |
| --- | --- |
| Serial equivalence | Compare each input’s disposition, exact re-sealed bytes and SHA-256, deterministic gzip output, marker counts and original-to-public mapping. Include warm/full audit, a changed decision, marker-only fallback and a refusal. An edit above the rules stamp also passes `sync.py stamp --equivalent`. |
| Crash and contention | Interrupt before a PUT, after the store accepts it, and after served verification. Resume with the same frozen commit. Test a withdrawal while queued, worker failure, an existing object with different bytes, a truncated CDN response and a concurrent small archive receipt. Verify the correct facts, intact objects, bounded memory/staging, and both host limits across processes. |
| Preparation throughput | On identical input, compare 1, 2, 4, 8 and, where headroom permits, 16 workers. A proposed target is at least 3× single-worker preparation throughput at eight available CPUs on the CPU-bound mix. Record the first limiting stage and the worker count beyond which more cores cease to help. |
| Fast-link result | The proposed end-to-end target is **27 GB of new compressed logs uploaded and verified in ten minutes or less**, about 45 MB/s. Compare with the measured transport ceiling for the same object sizes, concurrent traffic and full readback. Show whether the network or provider is limiting progress. The 6 Gbps link is live (the user, 2026-12-07). Measure its transport ceiling for the same object sizes before tuning anything, and validate the target on it. The end-to-end figure on real logs comes from the next promotion the user authorizes. |

Deliver the implementation, focused regression tests and one results page with commands, input distribution, before/after measurements and recommended host settings. Run substantial benchmarks as jobs on isolated stand-ins. Update `ARCHITECTURE.md` if responsibilities move. Production tuning belongs to the operator after the measurements are available.

[spec]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/specification.md#promotions
[publisher]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/tools/promotion.py#L769
[upload]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/tools/sync.py#L2734
[pool]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/tools/redactor.py#L199
[reseal]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/tools/redaction_rules.py#L667
[admit]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/tools/transfers.py#L251
[counters]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/tools/promotion.py#L827
[observe]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/tools/rehearsal.py#L308
[rehearse]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/tools/rehearsal.py#L183
[put]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/tools/sync.py#L2596
[lookup]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/tools/promotion.py#L292
[perf]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/performance.md
[io]: https://man7.org/linux/man-pages/man5/proc_pid_io.5.html
[capacity]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/jobs/assembly_capacity.py
[decisions]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/tools/promotion.py#L796
[fingerprint]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/tools/detections.py#L65
[tests]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/tools/test_performance.py#L2242
[transfers]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/tools/transfers.py
[limits]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/tools/sync.py#L2498
[served]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/tools/sync.py#L2449
[vf088]: ../../verification/vf-088/README.md
[served-logs]: ../tools/served_logs.py
[git-objects]: ../tools/git_objects.py
[trace-store]: ../tools/trace_store.py
[interfaces]: ../tools/sync_interfaces.py
[trace-uploader]: ../tools/trace_uploader.py
[trace-publisher]: ../tools/trace_publisher.py
