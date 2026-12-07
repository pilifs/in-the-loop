---
queue.kind: product
queue.setup: none
---
# Storage for the proof assembly line, on the current drive

**Part one of two.** The user split [`in-the-loop-proof-storage-lifecycle-brief.md`](in-the-loop-proof-storage-lifecycle-brief.md) (2026-12-05) in two:
- **This brief** builds the storage router, the durable map, recovery by key and reversible cleanup on the machine's one disk as it is today.
- **[`in-the-loop-proof-storage-two-drives-brief.md`](in-the-loop-proof-storage-two-drives-brief.md)** follows it once a second, 4 TB drive is attached. It moves the data root onto that drive, adds the tests that need two disks, and scales the implementation across both.

Build everything here so that the second brief changes where the data root is, not how storage works. Moving the root must be a configuration change that preserves every key and receipt.

## Outcome

A setup agent names the upstream project, revisions and task. The runner finds or prepares the inputs, gives each attempt a private place to write, and returns a receipt another worker can use from a fresh checkout. An operator can ask what a project occupies, what is safe to release tonight, and how to undo that release. These should be ordinary setup and job operations before the machine takes on a continuous feed of merged PRs. [Continuous PR workflow][continuous]

## Why this is worth doing now

- At `develop` revision `0d3841859eb3`, 38 setup requests under `verification/setups/*/request.json` contained 118 GitHub source entries for 49 projects. Five projects had two distinct mirror paths after path normalization. For Spring Framework, one request names `git-mirrors/spring-framework.git` and another names `git-mirrors/spring-projects/spring-framework.git`. Both are valid under today’s setup schema. The agent is being asked to make a machine decision every time it writes a request. [Setup schema][setup] · [First Spring request][spring-flat] · [Second Spring request][spring-nested]
- On 5 December 2026 the VM had one 1.4 TiB ext4 root filesystem, about 601 GiB available, and a memory-backed `/tmp`. Its 239 locally ready receipts listed 48.98 GiB of files and 9.97 GiB of distinct content by SHA-256. I checked the three digests with the most repeated bytes. Their 39 listed files existed as 39 distinct inodes with one hard link each, occupying 3.78 GiB for 0.32 GiB of distinct listed content. The wider figures measure logical duplication. Physical savings depend on how each file is stored and who still uses it. [Readiness store and receipt format][readiness]
- An earlier cleanup broke 1,025 classpath entries because a prepared input lived under a session’s scratch directory. VF-098 records 70.4 GiB of readiness scratch and a Spring proof whose failed approach taught the next caller what to observe. VF-099 already calls for restore by key and disk budgeting through collection. Deliver those findings through their existing owners. The runner already measures disk, supports a report-only floor, and has attempt-specific collection and prune rules. [Findings VF-058, VF-098 and VF-099][findings] · [Attempt lifecycle][attempts] · [Runner disk policy][pipeline-config]

## 1. Give every producer and reader one storage router

Put one **data root** in machine configuration. For now it is a dedicated folder on the existing disk: outside every checkout, outside `/tmp` (which is memory) and outside `~/.config/in-the-loop/`. Lay it out exactly as the drive will be laid out, so that the second brief moves the root and changes nothing else. Keep Ubuntu, the Git/jj checkouts and small control records where they are. Verify the configured root before allocating or reclaiming. A missing or substituted root holds the affected work with a reason. Rehearse on a disposable root first.

| Under the data root | Who writes it and what it is for |
| --- | --- |
| `projects/<forge>/<owner>/<repo>/` | The pin job maintains the canonical mirror under a per-project lock. A project view indexes PR, exact parent and landed pins, assessment and task. Multiple PRs can refer to one input. Give other work a run or job identity. |
| `inputs/` | The resolver publishes immutable, verified inputs for reuse across authorized projects. Index bundles by readiness operation and files by digest within their access class. Toolchains, build distributions, dependency artifacts and pinned source snapshots belong here. |
| `work/<job>/<attempt>/` | The runner allocates independent writable build, test, proof and retry directories. It supplies `TMPDIR` and the task’s declared views. Preserve the resolver’s existing round-to-round scratch lifetime. |
| `scratch/<run-or-session>/<allocation>/` | Generate, setup and domain agents can keep a probe, failing harness or working notes, with an owner, purpose and related case. The watcher can find them at handoff. |
| `staging/` and `recycle/` | The storage service owns incomplete transfers, restores and locally recoverable releases. Account for both areas on the drive. |

Extend `jobs/setup.py`, `jobs/readiness.py` and `jobs/pipeline.py` over a common Python resolver. Make normal submission allocate, lease and release directories automatically. Link one router page from the repository instructions, `jobs/README.md` and `/run-setup`. Show how an agent requests scratch, resolves an input and opens a previous receipt. A proposed read-only lookup is `python3 jobs/pipeline.py storage explain --project github.com/spring-projects/spring-framework --pr 37234`, also addressable by job or artifact key. It returns owner, references, access, local availability, archive status and the next permitted action. [Setup skill][skill] · [Worker views and project hints][worker]

Scope names to the forge and owner, retain project identity across renames, and bind reuse to exact pins, task definition, toolchain, declared reads and access. One writer stages and verifies a shared input before publishing it atomically. Readers lease that generation. Recover an abandoned lease against the runner’s attempt record and reject writes from the old holder. Writable builds get private copies or isolated views. Scope both discovery and reads to the worker’s access, including blind comparisons. Mount only declared inputs into the job sandbox. [Readiness and job isolation][jobs]

Preserve the setup behavior introduced in `yyxwuskykszl` when moving inputs. Each revision uses its Maven wrapper when present, wrapperless cases use numeric version order, the root build contributes its JDK requirement, and a failed step keeps its named diagnostic. Replay transfer-10 before and after migrating the inputs.

Use transfer-10 to exercise these storage decisions:

- Give a resolution with all dependencies held and digest-verified a local path through admission. If it encounters a cache miss that needs the network, acquire shared download capacity before fetching. Show time waiting for that capacity separately in the batch view.
- Map a project to the repositories that supply its inputs. For Vert.x, surface both `eclipse-vertx` and `vert-x3` at expansion with the applicable source approval. Discovering a mapping may propose a source; only the existing approval mechanism grants it.
- Give rebuilt inputs their own manifest kind. Record each source repository, exact commit, build recipe, output digest and the historical artifact it substitutes for. Carry that qualification into the setup record and the domain evidence. Replay the Vert.x parent using the recorded source commits.
- Store signing keys by fingerprint and source, and Maven and JDK distributions by exact release, platform and digest. Demonstrate recovery on an empty cache with the project's retained KEYS material, Maven 3.9.16 and JDK 26. Verifying the restored bytes preserves the original signature coverage and tool pins.

## 2. Put the durable map in Git and the machine inventory beside the runner

Commit a small versioned storage policy describing each class, its owner, key format, allowed writers, archive requirement and release conditions. Have the normal producer add an immutable reference to its existing setup, case or job receipt for each durable artifact group. Record the logical role and key, producing revision/job/attempt, input or output digest, file count, bytes, access class and a safe reference to its private manifest or archive receipt. Project indexes can be rendered from those records. Per-case records let two agents land work independently.

The private manifest lists members, relative paths, types, modes, lengths and digests. Absolute host paths, transient leases, credentials, signed URLs and restricted member names belong outside the published tree. Keep current volume bindings, local paths, leases, review holds and recycle deadlines in a durable machine journal. A fresh host must be able to resolve a published ordinary key from Git and the private archive. If the live journal is lost, reconcile it with receipts, allocations and active jobs before releasing anything. The 196 MB XTable readiness receipt is a concrete reason to keep long inventories behind a digest. [Receipt slimming][slimming] · [Private archive manifests][archive]

## 3. Make valuable inputs recoverable by key

Archive the full set of inputs needed to replay a selected proof. Include reachable source at both pins, toolchain and build distribution, dependencies, declared external reads, generated harnesses and the detached entry lists their receipts reference. Capture the parts of a mutable mirror needed for those pins. An upstream URL supplies provenance. The archive receipt supplies recovery if the upstream artifact disappears. Keep replaceable compiler intermediates in the attempt and retain unique outputs through the collector. An unexplained file enters scratch review.

Use the existing private archive’s content addressing, access classes, transfer budget, retries and verified readback. A locally ready bundle can serve a job while its upload is pending. Mark its key recoverable off-machine once every required member and the manifest have a verified receipt. A timeout, partial upload, missing object or digest mismatch keeps the only local copy pinned and identifies the blocker. Restore into staging, verify, then publish the complete generation before the job’s network-isolated stage. Apply the archive’s access and withdrawal checks to every lookup and restore. [Archive custody and access][archive] · [Transfer budget][transfers]

Account for the uploader’s local footprint as well. Its existing originals spool retains sealed bytes indefinitely. Budget its growth on the OS disk for the pilot. For new bulk replay inputs, let the uploader read an immutable allocation pinned through remote verification, with bounded temporary space for encoding. Measure retained bytes after upload and after local release. Sending another copy to object storage helps capacity once the local working copy can actually be released. The originals service retains authority over its spool and remote objects. [Originals service][artifacts]

## 4. Make recurring cleanup reversible and capacity measurable

Run a daily, restartable systemd timer against registered roots, initially in report-only mode. Each plan names the allocation and generation, owner, reason, exclusive bytes that could eventually be freed, outstanding references and earliest purge date. Pin active readers and writers, queued or parked work that needs a local path, uncollected attempts, unverified originals and unreviewed scratch. Use the runner’s existing eligibility checks for attempt workdirs. Before a passed export is released, hand any reviewable harness or unexplained output to scratch review. The producer records what failed, what worked and what an adjacent case could reuse. The watcher can review generated files as a group, promote the smallest useful probe or note to a project hint, example, test or finding, and record the disposition. Keep unknown owners or references held. [Scratch-review finding][findings] · [Attempt lifecycle][attempts] · [Ubuntu timer behavior][timer]

Give cleanup a recycle directory of its own on the same filesystem as the data root, owned by the storage service. (Its own operating-system account comes with the second brief.) Journal the release, recheck the generation and leases under lock, atomically rename it and record a restore deadline. Restore by allocation ID, verify the contents, and preserve both generations if the destination is occupied. Recover a crash on either side of the rename. After a proposed 14-day grace period, a separately enabled purge rechecks holds and archive receipts. A disposable intermediate needs its producer’s disposition. Durable material needs verified off-machine recovery. Confine cleanup to its registered allocations, skipping links out of the root and nested mounts. Freedesktop Trash records original path and deletion time, and desktop users and tools can empty it independently. A service-owned bin gives the watcher control over the recovery window. [Freedesktop Trash specification][trash]

A same-drive recycle move frees zero blocks. Report live, pinned, quarantined, eligible-for-purge and actually freed bytes, counting shared files once. Budget each filesystem’s available bytes and inodes against unused reservations and the incremental peak of restoring, unpacking, building, sealing and collecting. Treat the current 64/96 GiB floor and recovery target as calibration points. Size the bin from observed daily releases across the grace window. On exhaustion, defer new work and report what holds space. A hard per-job ceiling requires a write quota and a test that exceeds the reservation. [Disk accounting][disk] · [Current admission rules][pipeline-config]

## Rollout and acceptance

1. **Inventory before moving anything.** Report legacy paths, owners, readers and unknowns. Start new allocations behind the router. Pilot one project by copying and verifying, switching new writers, and keeping the old source for rollback. Today a host path can contribute to a readiness key. Keep historical keys and receipts readable through verified mappings, including absolute classpaths and Git alternates. For new requests, moving the mount must preserve identity and changing an input digest must change it. Let old producers drain before cutover. The operator chooses the production mount and timer settings in the second brief. Here the timer runs in report-only mode, as the user, or as a command the watcher runs.
2. **Demonstrate reuse under load.** Run two PRs of one project concurrently, a retry, a same-named fork and a non-PR job. Show one preparation for identical inputs, independent writable outputs and correct access for each reader. Race a cleanup plan against a new lease. On a disposable root, exhaust its headroom, and observe deferral and resumption above its recovery target. Point the root at a missing folder and show that jobs wait, with a reason, without writing anywhere else.
3. **Demonstrate recovery.** In a fresh checkout with an empty cache and legacy directories unavailable, restore Spring Boot #51505’s T05.4 proof by key. Reproduce the parent’s 31-byte diagnostic, exception chain and absent output file in one invocation, and the fixed revision’s expected output digest. Exercise a missing or corrupted object, an interrupted upload, a lost local index and a restore collision. Schedule a small rotating restore drill once the pilot passes. [Registered T05.4 observation][t05]
4. **Demonstrate a full cleanup cycle.** Review one successful proof and one failed or retried proof. Have a different case find the retained lesson by symptom. On test allocations, demonstrate dry run, quarantine, undo, grace expiry and purge, including restart during release. Publish a compact before/after with allocated blocks and inodes, peak and retained bytes per attempt, cold versus warm setup time, archive bytes transferred, restore time, and every item still held. Leave automatic production cleanup and disk enforcement off. The second brief decides them from this report and its own.

## Ownership

- **Every new writer records and takes its turn.** That covers allocation, lease, release, restore and the cleanup run: each records its change and serialises with every other writer, as VF-121 in `verification/findings.md` asks, from the start. Queue and serialise rather than refuse.
- **Nothing here needs root.** Formatting or mounting a drive, a service account and a system timer belong to the second brief, and the user does them.
- Deliver VF-098 and VF-099 through their existing owners, as above.

[continuous]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/loops/in-the-loop-continuous-merged-pr-verification-brief.md
[setup]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/jobs/setup.py
[spring-flat]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/verification/setups/java-pr-fast-follow/request.json
[spring-nested]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/verification/setups/java-pr-proof-transfer-20/request.json
[readiness]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/jobs/readiness.py
[findings]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/verification/findings.md
[attempts]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/jobs/attempts.py
[pipeline-config]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/verification/pipeline.toml
[mount]: https://manpages.ubuntu.com/manpages/resolute/man8/mount.8.html
[skill]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/.claude/skills/run-setup/SKILL.md
[worker]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/project-proof.md
[jobs]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/jobs/README.md
[slimming]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/operating-notes.md#a-receipt-too-large-to-commit-is-slimmed-before-a-line-that-holds-it-lands
[archive]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/specification.md#original-outputs
[transfers]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/tools/transfers.py
[artifacts]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/llm-dlc/tools/artifacts.py
[timer]: https://manpages.ubuntu.com/manpages/resolute/man5/systemd.timer.5.html
[trash]: https://specifications.freedesktop.org/trash/latest/
[disk]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/jobs/disk.py
[t05]: https://github.com/pilifs/in-the-loop/blob/0d3841859eb3006ba5cfcc419cef72cd103da09f/verification/merged-pr-links/t01-t10/t05-effects/comparison.json
