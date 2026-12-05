---
queue.kind: product
queue.setup: none
---
# Storage for the proof assembly line, across two drives

**Part two of two.** The user split [`in-the-loop-proof-storage-lifecycle-brief.md`](in-the-loop-proof-storage-lifecycle-brief.md) (2026-12-05) in two. [`in-the-loop-proof-storage-current-drive-brief.md`](in-the-loop-proof-storage-current-drive-brief.md) came first: it built the storage router, the durable map, recovery by key and reversible cleanup on the machine's one disk, under a configured data root. This brief runs once the proposed 4 TB drive is attached. It moves the data root onto that drive, runs the tests that need two disks, and scales the implementation across both. Start from what part one landed and its results page: what it built, measured and left open. Then improve on it where it fell short.

## Before this brief starts: the user's steps

These need root, so the user does them, at their terminal. The run prepares the exact commands and checks the result. It never runs `sudo` itself.
- Attach the drive.
- Format it as one ext4 data filesystem, and mount it at `/srv/in-the-loop` by filesystem UUID (an `/etc/fstab` entry).
- Create the cleanup service's own account, and give it the data root's recycle area.
- Enable the system timer, when the run asks for it.

If the drive is not mounted when the run starts, the run says so in its first reply, does what needs no drive (rehearsals on a disposable root, the plan for the move, the commands for the user), and stops there.

## 1. The data filesystem

Mount the proposed 4 TB drive as one dedicated ext4 data filesystem at `/srv/in-the-loop`, identified by filesystem UUID in machine configuration. Keep Ubuntu, the Git/jj checkouts and small control records on the existing disk. The new drive provides about 3.64 TiB before formatting and reserves. A single filesystem lets a bursty build use free capacity across classes and lets cleanup move an allocation into recovery by atomic rename. Verify the expected mount before allocating or reclaiming. A missing or substituted mount holds the affected work with a reason. Rehearse on a disposable root before installing the drive. [Ubuntu mount documentation][mount]

| On the data drive | Who writes it and what it is for |
| --- | --- |
| `projects/<forge>/<owner>/<repo>/` | The pin job maintains the canonical mirror under a per-project lock. A project view indexes PR, exact parent and landed pins, assessment and task. Multiple PRs can refer to one input. Give other work a run or job identity. |
| `inputs/` | The resolver publishes immutable, verified inputs for reuse across authorized projects. Index bundles by readiness operation and files by digest within their access class. Toolchains, build distributions, dependency artifacts and pinned source snapshots belong here. |
| `work/<job>/<attempt>/` | The runner allocates independent writable build, test, proof and retry directories. It supplies `TMPDIR` and the task’s declared views. Preserve the resolver’s existing round-to-round scratch lifetime. |
| `scratch/<run-or-session>/<allocation>/` | Generate, setup and domain agents can keep a probe, failing harness or working notes, with an owner, purpose and related case. The watcher can find them at handoff. |
| `staging/` and `recycle/` | The storage service owns incomplete transfers, restores and locally recoverable releases. Account for both areas on the drive. |


The layout is the one part one built under its data root. Moving the root must preserve every key and receipt, and a changed input digest must still change its key.

## 2. Move onto the drive without breaking what exists

- **Inventory first.** Take part one's report of legacy paths, owners, readers and unknowns, and bring it up to date.
- **Pilot one project.** Copy and verify it, switch new writers, and keep the old source for rollback. Let old producers drain before cutover.
- **Keep history readable.** Historical keys and receipts stay readable through verified mappings, including absolute classpaths and Git alternates.
- **What stays on the existing disk:** Ubuntu, the Git/jj checkouts, small control records, and the originals spool where the originals service keeps it. Budget what stays on each disk.

## 3. The tests that need two disks

1. **Reuse under load, across disks.** Run two PRs of one project concurrently, a retry, a same-named fork and a non-PR job, on the drive. Show one preparation for identical inputs, independent writable outputs and correct access for each reader. Race a cleanup plan against a new lease.
2. **Headroom and a missing mount.** In a rehearsal, exhaust headroom on each disk in turn, and observe deferral and resumption above its recovery target. Then remove the data mount, and show that jobs wait without writing onto `/`.
3. **Recovery.** Restore Spring Boot #51505's T05.4 proof by key onto the drive, from a fresh checkout with an empty cache. Schedule the small rotating restore drill.
4. **Cleanup by the service.** Run cleanup under its own account and the system timer: dry run, quarantine, undo, grace expiry and purge on test allocations, including restart during release. Measure the recycle area from observed daily releases.

## 4. Decide production settings from measurements

Publish a compact before/after, with allocated blocks and inodes per disk, peak and retained bytes per attempt, cold versus warm setup time, archive bytes transferred, restore time, and every item still held. Compare it with part one's report. From the two, recommend:
- the production mount and timer settings;
- when to enable automatic production cleanup;
- whether to enforce disk limits (a hard per-job ceiling needs a write quota, and a test that exceeds its reservation);
- the floor and recovery target for each disk.

These are the user's to choose: the run recommends, the user decides.

## Ownership

- Every writer records its change and takes its turn with the others, as VF-121 in `verification/findings.md` asks.
- The user does every root step listed above.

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
