---
queue.kind: product
queue.setup: none
---
# Storage for the proof assembly line, across two drives

Move one project's routed work onto the mounted data drive. Preserve its storage keys and historical receipts, demonstrate rollback, and measure what each disk must retain. Run this as the fast-follow to [storage hardening](in-the-loop-storage-hardening-brief.md), once [current-drive storage](in-the-loop-proof-storage-current-drive-brief.md) and hardening have landed. Promotion-log throughput can consume the router's staging area after the move.

## 1. Verify the mounted drive and take the hardening handoff

On 9 December 2026 the 4 TB drive was already formatted as ext4 and mounted at `/srv/in-the-loop`. Its mounted filesystem UUID matched the UUID in `/etc/fstab`. The OS filesystem was 89% used and the mount root contained `lost+found`. Installation is complete. Begin with a read-only check of the mountpoint, filesystem type, configured UUID, available bytes and free inodes on both devices. Use `/srv/in-the-loop/proof-data` as the data root, creating it only after the mount check succeeds. If the mount is absent or has the wrong identity, hold affected work and report the observed mismatch. Rehearsal on a disposable root can still proceed.

Record the landed router revision and link both predecessors' results. Carry forward hardening's three passing receipts: Commons Lang concurrent readers, Commons Numbers cold recovery and Guava interrupted cleanup. Identify the exact input keys, independent outputs and lease behavior they established. If an exercise remains blocked, name the affected guarantee and resolve it before relying on it for cutover. Use those receipts as the one-drive baseline. Spend this run's proof work on behavior that can change across filesystems.

## 2. Cut over one project and demonstrate rollback

Use Spring Boot #51505 as the first consumer. Refresh the inventory of allocations, owners, active leases, legacy absolute paths, Git alternates and unknown references. Check staging headroom before copying. Ubuntu, Git/jj checkouts, the storage journal and the originals service's spool stay on the OS disk. Include retained workspace trace logs in the OS budget.

1. Drain writers and leases on the volume being copied and finish or recover any interrupted release. Copy the existing volume marker and all six router areas: `projects/`, `inputs/`, `work/`, `scratch/`, `staging/` and `recycle/`. Preserve hard links within the copy. The one-project scope applies to the writers switched on first. The router's copy verifier checks the **whole bound volume**.
2. Follow the landed `jobs/storage.md` procedure for `storage bind-copy --from OLD`. Verify the destination UUID, area digests, logical keys and historical lookups. Switch the pilot writer and prove a write through the superseded binding is fenced. Keep the old source available through rollback. Preserve access classes, private work and temporary directories, and holds on unknown readers. All writers take their existing locks and record their changes.
3. From a fresh checkout and empty pilot cache, restore T05.4 by its **original key** onto the new drive with legacy paths unavailable. Use the landed `verification/storage/current-drive/spring-input.json` and `spring-replay.json` as the reference. Run the registered caller offline. Match the parent's 31-byte diagnostic, exception chain and absent result file, and the fix's output digest. Follow a historical classpath and Git alternate through their verified mappings.
4. Demonstrate rollback with a disposable post-cutover write. Drain again, preserve and verify that write before switching back, then reopen its key and an older key. Record which binding can write after each switch. Finish with the pilot using the verified data drive.

## 3. Exercise two-disk failures with small fixtures

Use an isolated mount namespace or disposable filesystem for mount faults. Enable admission enforcement with small byte and inode allowances in the rehearsal configuration. Leave the live mounts serving their users. Drive the normal admission and storage paths with one small allocation and one waiting job.

| Condition | Required observation |
| --- | --- |
| OS disk short, data disk healthy, then the reverse | Exercise bytes and inodes independently. Existing reservations count on the device that owes them. The job names the constrained device, stays deferred below the applicable threshold and resumes once after recovery. |
| Data mount missing or replaced at the same path | The job waits before creating any directory. Check the underlying OS directory for **zero new files and zero payload bytes**. Restore the expected mount and observe admission. |
| A lease arrives after a cleanup plan | The stale plan leaves the allocation accessible to its reader. Independent writable attempts and access rules still hold on the new drive. |

Keep these controls deterministic. The real Spring restore supplies the end-to-end recovery evidence. Run substantial restores and proof work through jobs.

## 4. Hand over the timers and budget each disk

The current-drive pilot already has a daily report and a weekly bounded restore drill running as user timers tied to its checkout. Inventory their units, schedules, configuration and last successful receipts. Prepare the exact privileged steps for the user to perform at their terminal. Confirm the dedicated cleanup identity, its access to the recycle area and journal, and a stable checkout and configuration for the system service. Coordinate retirement of each pilot schedule with activation of its replacement. Verify one active schedule per duty, the actual executing identity, a successful report, a verified drill and the next scheduled times.

Keep production cleanup report-only. Exercise dry run, quarantine, undo, restart during release, grace expiry and purge under the service identity on **disposable allocations**. Verify the restored digest and distinguish bytes moved to recycle from blocks actually freed by purge. Leave archive custody with the originals service.

Publish a compact before/after for each device: allocated blocks and inodes, reserved and available headroom, peak and retained bytes per attempt, cold and warm setup time, archive transfer bytes, restore time and outstanding holds. Recommend separate floors and recovery targets, timer settings and conditions for enabling production cleanup. Give the number of observed release days alongside any recycle-size estimate. With too little history, give a provisional budget and the observation that would justify changing it. A hard per-job write ceiling requires a separate quota test. The user decides production purge, quotas and enforcement.

## Stopping point

One project runs on the new drive and its original key restores from an empty cache with the registered result. The wrong-mount and per-disk byte and inode tests pass, rollback preserves old and new keys, and the superseded writer is fenced. Link the command and receipt for each result, the hardening 3/3 baseline, and the measured budget for each disk.

Record the timer handover and disposable cleanup result separately. If a privileged step is pending, name the exact user action and distinguish completed migration evidence from outstanding service acceptance. The fast-follow ends at this pilot. Fleet-wide migration and production purge are subsequent operator decisions.
