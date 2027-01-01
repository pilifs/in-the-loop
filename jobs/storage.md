# Proof storage on the runner

The machine configuration selects a dedicated data folder and a separate private journal. On an unconfigured runner existing jobs use their original stores. Bind an empty pilot folder before directing a runner to it. A missing binding or a different inode at the configured path holds admission.

```toml
[runner]
data_root = "~/.local/share/in-the-loop/proof-data"
storage_journal = "~/.local/state/in-the-loop/proof-storage"
storage_purge = false
```

```sh
python3 jobs/pipeline.py storage init
python3 jobs/pipeline.py storage scratch --owner my-run --case T05 --purpose "Retain the failed caller for review"
python3 jobs/pipeline.py storage explain --project github.com/spring-projects/spring-boot --pr 51505
python3 jobs/pipeline.py storage explain --job JOB
python3 jobs/pipeline.py storage explain --key KEY
```

The copies of a run’s scratch are such a folder too, with the run as its owner ([scratch_copy.py](../factory/briefs/scratch_copy.py)). Review and release it only once the run has landed and the user agrees.

Scratch output includes the private writable directory and allocation ID. Keep the ID at handoff. The worker's checkout determines its access scope. Project lookup joins Git references to the journal by key and counts the matching local trees by inode. Its occupancy includes exclusive blocks and blocks with hard links outside the selection. The query counts the readiness symlink itself and leaves its target to the allocation that owns it. The public reference names the digest and file totals. The machine journal tracks paths, holders and deadlines. [Storage classes](../build/jobs/storage-policy.json)

Inspect the report with `python3 jobs/pipeline.py storage plan`. Record the producer's disposition with `storage review ID --disposition TEXT`. Release a reviewed allocation with `storage release ID --generation GENERATION`. A lease taken since the plan holds it. Use `storage undo ID` during the fourteen-day grace period. An occupied destination keeps both copies. Quarantine stays on the same filesystem and frees zero blocks. Purge requires the machine setting and a fresh eligibility check.

The watcher can run the daily report directly. The supplied user timer catches up after a missed day. The service reads the checkout named by the timer instance and writes the report to the user journal. [Service](systemd/proof-storage-report@.service) · [Timer](systemd/proof-storage-report@.timer)

A setup request can omit `sources[].mirror` for an HTTPS forge project. The pin job chooses the canonical mirror under the volume. The path in a routed operation is a logical name the runner binds inside the consumer's namespace. Use `storage project-rename OLD NEW` to attach another forge name to the same project. All resolution jobs (routed and unrouted) acquire download capacity only on an outside fetch miss and release it as soon as the active fetch phase ends, before offline verification runs. The batch view reports `downloadWaitSeconds` separately.

Use `storage restore KEY` to materialize a published ordinary reference. During grace, the command verifies and recalls the existing generation. After purge, it publishes a new generation under the original key. A plan naming the old generation stays fenced. A ready local generation can serve a reader while its archive transfer runs. An unavailable remote receipt leaves the generation pinned. A missing journal holds release. `storage reconcile` checks the volume’s private inventory copy and running attempts, fences previous holders and requires renewed review. `storage recover-leases` consults the recorded runner attempts.

The report lists private review groups, allocated blocks and inodes. It takes a snapshot of the journal and measures files after releasing the lock so jobs can continue. Allocations can change during measurement. Release and purge check the generation and holds again under lock. A routed job keeps its export until the collector and scratch reviewer permit release. Shared inodes count once in the combined total. An unlinked byte estimate and a measured filesystem free-space change answer different questions when another job is writing.

The current-drive pilot units are user templates. The instance is the escaped absolute checkout path. The daily unit reads the plan and the weekly unit opens a different ordinary input archive, verifies its manifest and reads a bounded member into an empty cache. The pilot configuration keeps purge disabled. [Pilot settings](../verification/storage/current-drive/pilot.toml) · [Restore drill](systemd/proof-storage-drill@.timer)

A same-volume rename preserves the inode binding. For a copied volume, point the data-root setting at the copy and run `storage bind-copy --from OLD` during a drain. Add `--copy` to copy missing files under the journal writer lock with rsync. The verifier checks the old binding, leases, unfinished transitions, every area's contents, permissions, ownership, extended attributes (including access and default ACLs), link text and hard-link relationships across areas. It checks the access metadata of the root and marker as well. It returns the area digests and both binding identities. Retain the source for rollback. To switch back, run the same command with the earlier configuration and the currently bound root as `--from`. A divergent existing file holds the switch for review. Configure `storage_mount` and `storage_uuid` together to require the expected filesystem before creating or opening a volume. [Spring pilot configuration](../verification/storage/two-drives/pilot.toml)

A routed readiness receipt keeps its full task record and detached entry lists behind the metadata digest; failed ordinary receipts also keep a sanitized one-line `why` diagnostic. The normal resolver publishes an ordinary bundle reference under `verification/storage/references/ordinary/` after remote verification. `storage explain --key KEY` shows local availability and the next action. The job runner restores both metadata and payload before handing a cold bundle to its consumer.

A routed worker keeps its private filesystem view when its step uses host networking. The generated pin, released-input and resolution commands invoke the runner's installed producer code with the checked arguments. An ordinary job command runs in its assigned view. The resolver checks declared paths before giving them to a task, and the private journal and other access classes stay outside that view. Host-account administration remains with the operator.

For a routed runner, `disk_floor`, `disk_recover`, `disk_inode_floor`, `disk_inode_recover` and `disk_job_inodes` describe its data volume. Set `disk_os_floor`, `disk_os_recover`, `disk_os_inode_floor`, `disk_os_inode_recover`, `disk_os_job_bytes` and `disk_os_job_inodes` for the runner state disk. OS byte floors inherit the existing byte settings unless supplied. The job's declared disk reservation belongs to data. Collection reserves space on the checkout device. When both roles share a filesystem their demands add and the larger floors apply. The admission log identifies the device and its outstanding reservations. Each routed attempt records sampled peak and ending bytes by device. `disk_mode = "report"` records the decisions for estimating headroom.

The [operator's release rehearsal](README.md#rehearsing-a-release) runs the installed tool with the
selected commit IDs. The runner creates an empty output tree and reserves scratch space on the data
volume. Ordinary job steps retain their isolated view.

### System timer handover

From the operator’s login terminal in this repository, run `bash jobs/systemd/handover-proof-storage.sh REV` with the approved service revision. The installer checks the mounted UUID, deploys a pinned root-owned source tree and explicit OS journal configuration, creates `itl-proof-cleanup`, and grants it read access to the binding, inventory and recycle directory. Its disposable exercise writes only to its own data-drive folder and OS state. The ordinary archive reader prepares the report and bounded sample as the existing account. The cleanup service verifies the allocation generations or independently hashes the sampled bytes against the registered archive manifest. Its receipts name both identities. [Installer](systemd/handover-proof-storage.sh) · [Verification and crash exercise](storage_service.py)

The installer runs the disposable exercise, then proves each replacement before changing its schedule. It disables the matching user timer, activates the daily or weekly system timer and prints its next time. If activation fails it restores the user timer. The original service keeps archive custody. Production operations stay report-only. After a future binding or journal replacement, reapply the read ACLs and rerun the service checks.

### Repository copies in finished job folders

Every job unpacks the whole repository, about 3.8 GB in 105,000 files, and its folder stays in `work` until somebody reviews and releases it. On 23 December 2026 these copies were 91% of 739 job folders. Only 8.8 GB in them was not in Git byte for byte. Use this temporary tool on idle exports until itl changes how jobs get their files.

```sh
python3 jobs/job_copies_until_itl.py               # what can go, from the records alone
python3 jobs/job_copies_until_itl.py trim 3        # the three oldest folders, without the number all of them
python3 jobs/job_copies_until_itl.py restore JOB   # recover the files trimmed from this job
```

The estimate samples Git trees. Trimming checks the allocation, the attempt’s review list and the archive receipts, then skips edited files, links, prepared inputs and paths named in tracked records. It checks the local `origin/develop` history and never fetches. Logs and captured originals stay in place. Trim and restore lock the work and live review allocations under the storage writer lock. They release the writer lock before walking files. A new lease, release, competing editor or volume switch waits for a later attempt. A stopped editor drops its locks. Keep programs outside the journal out of the selected folders.

While pushes are on hold, a commit can be on the writer's line (`refs/itl/writer/v1/line`) and not on GitHub yet. Manual trim needs a copy off this machine. Its folders wait until the [daily backup](../llm-dlc/operating-notes.md#the-daily-backup-of-itls-journals) holds the commit and the private archive has given that backup back unchanged. If the local copy of the backup is missing or differs from the archived bytes, they wait too. The estimate names folders that rely on this backup, including interrupted trims. The [local recovery option](#recover-an-unlanded-source-locally) has its own report.

The backups stay on this machine's two disks while a result waits for a person or stays private, and for as long as the writer retains replaced history. Until that ends the archive gets no newer backup, so manual trim waits for a push. Another run of the backup doesn't help. At other times `systemctl --user start itl-backup` makes one at once.

A landing only moves the line forward. But a part of the line that isn't on GitHub yet can be replaced to take out a private result. The writer then keeps the old commits under `refs/itl/writer/v1/retained/`. A folder trimmed before still comes back from the exact commit in its note. Manual trim leaves a folder from a replaced commit whole.

If this repository's Git objects are lost before the next push, take a fresh clone from GitHub and `writer/refs.bundle` from the newest good backup. `git fetch FILE 'refs/itl/writer/v1/*:refs/recovery/writer/*'` brings back every commit that the backup has, the replaced ones too. If `git cat-file -e COMMIT` then fails for the `source` in a folder's note, try an older backup. Otherwise restore works as usual. Never push these refs: the replaced commits still have what was taken out. Leave the writer's own refs alone: a restore of the writer refuses to start where they exist.

Keep `repository-copy.json` beside `work`. It names the source commit and records which regular files to leave alone. After an interruption repeat the same command. Restore checks the Git bytes before installing each missing file. If a different file occupies the path, restore leaves it intact and reports the conflict. Resolve it before retrying. A successful restore protects the folder from later trims. It can run while other folders are being trimmed.

#### Moving trimmed folders

Switch automatic cleanup off before the first copy, then finish interrupted trims or restore those attempts. A file trimmed after it was copied stays in the copy and holds the switch. The command names such attempts before it copies or hashes anything. Completed v2 and v3 trims can stay small. During the drained `storage bind-copy` described above, the [copy verifier](storage_copy.py) checks both complete inventories, the current work directory for each trim and any local bundle it needs. It leaves the note bytes unchanged. In the allocation transaction it records the verified destination root and work directory, volume, attempt, generation, source and digest of the note. The receipt counts them under `trimmedExports`. Keep the journal and backup records. Moving a folder by hand cannot establish a new binding.

If the switch stops after the journal commit, both roots may refuse normal work. Keep both volumes idle and retry the original command with the same paths. It compares them again and checks the committed destination before publishing the binding. The destination receives its inventory backup before it becomes active. To rehearse rollback, switch back **before** writing on the copy. Restoring a sample on the new volume changes it and a later rollback can require reconciliation. Do that check on disposable volumes first.

The Linux proof drive supports unnamed temporary files. Restore writes each blob to one and links it at its final path only after checking the bytes. If the drive lacks that support the command stops and leaves the note available for retry. The note says `restored` only once the drive holds the files. If the machine goes down during a restore, the newest files can be empty and the next restore stops at them. Remove those empty files and repeat it.

The journal still lists a trimmed folder as live. Restore a failed job’s repository before requesting `storage release`, which compares the folder with the sealed record. [Tool and its rules](job_copies_until_itl.py)

#### Automatic cleanup

The default is off. The operator sets `repository_copies` in the machine's existing `[runner]` section. The watching runner rereads that setting on its polls. A tracked setting cannot enable it. One-shot runners, machines without a bound volume and runners with `keep_workdirs = "always"` do no automatic cleanup.

| Setting | Action |
|---|---|
| `off` | Stop the worker. Keep all notes for retry or restore. |
| `report` | Count eligible and held attempts without touching exports. |
| `published` | Trim only sources reachable from local `origin/develop`. |
| `protected` | Also allow backed-up commits on the current writer line while publication is pending. Refuse while history is private or uncertain. |
| `local-bundle` | Use the published route for pushed sources. Also trim unpublished sources after [local recovery](#recover-an-unlanded-source-locally) succeeds. |

The [worker](repository_cleanup.py) looks for completed collections on startup and about once a minute. It runs separately at low priority. Each pass selects up to three eligible attempts, shares one search for paths named in tracked records and hashes every file considered for removal with four readers. A failed attempt waits five minutes before retry. An absent, unreadable or unknown mode means off. Disabling cleanup or changing runner code stops the old worker. A stopped pass can leave an interrupted note, readable by the existing restore command.

Along with the manual checks, the automatic path requires the matching committed result on the writer line (or committed parent without a writer). The receipt has to identify this attempt, generation and the digest of its staged result. A later rerun cannot release an earlier attempt. A pending archive transfer leaves the folder for another pass. Failed work also needs a verified work-directory original. Declared outputs and prepared result inputs stay. Review, quarantine and purge rules still apply.

```sh
python3 jobs/repository_cleanup.py report
python3 jobs/repository_cleanup.py report ATTEMPT
python3 jobs/repository_cleanup.py trim ATTEMPT GENERATION
python3 jobs/job_copies_until_itl.py restore ATTEMPT
```

Use the attempt ID from the job result. The targeted report gives its current generation when live. Report mode shows the published baseline and never starts a source backup. A targeted trim requires an enabled trimming mode and repeats the eligibility checks. A report inspects the records only. A reference search, file check or changed lease can still stop removal. The storage journal directory holds the latest watch pass in `repository-cleanup.json` and passes with trims or errors in `repository-cleanup.jsonl`. Byte counts estimate the file blocks removed by that pass. Check the filesystem for actual free space. The original job receipt keeps its measurements from execution.

#### Private sources before publication

The [protected source check](repository_source.py) never creates a bundle, pins a commit, seals anything for transfer or starts an uploader. In `protected`, only a commit reachable from the current writer line and covered by the newest remotely verified daily backup can qualify before a push. Two local copies alone do not qualify. With the line already pushed, `protected` adds nothing to `published`.

Keep `protected` off while journal backups are local only. A pending or private result, a paused or missing writer, retained or excluded history, or a failed privacy check refuses the whole protected pass. This includes a previously verified backup. The normal `published` check does not need an unpublished backup. An empty report can simply mean the remaining jobs have not landed and reached `origin/develop`.

The tool checks the archive receipt and compares the local backup's SHA-256 before trusting the bundled writer tip. It checks again under the work and review locks before writing the note. A hash is reused within one pass only while file identity, size and change times still match. A change of eligible source, backup receipt or mode stops that attempt. The note keeps the original commit and, for a backed-up source, the daily receipt, digest and tip. Restore always reads that exact commit with Git object replacements disabled. If the line was replaced, use the retained history or the recovery instructions above. Never substitute the successor's tree.

#### Recover an unlanded source locally

**Leave this off unless the operator accepts recovery on one drive.** A [depth-one bundle](repository_bundle.py) keeps the exact source commit and its whole tree, including files shared with published commits. It omits earlier commits. The bundle alone can recover this version even after the checkout disappears. Losing the proof volume can lose both copies. The writer, daily backup, original capture and publication rules stay unchanged.

1. Start with `python3 jobs/repository_cleanup.py report --local-bundle`. Append an attempt ID to check a single generation. This preview works while off and writes no bundle. `needBundle` counts eligible attempts that require this route. Plain `report` still counts only the published baseline. Both reports show the total bundle count and bytes. `unreferenced` counts bundles with no outstanding note, including notes in quarantine. An uncertain inventory gives a null count. Treat this as an estimate, never as permission to delete.
2. Rehearse on disposable data first. Only the operator sets `repository_copies = "local-bundle"` in the existing machine file. This permits real removals. Pushed sources follow the published route. Other sources need the exact commit locally, a matching admitted receipt and all the ordinary checks above. No landing, backup transfer or change of writer refs is required.
3. Leave room above the configured byte and inode floors for the bundle, an independent import and a written trial. A new 4 GB source with 110,000 files needs about 13 GB above the byte floor to start. Below this threshold the worker cannot free space from that source. It restores every regular file in disposable space and compares bytes, size, executable bit and timestamp. Only then does it retain the bundle and its SHA-256 receipt. Attempts share one bundle per commit. Every reuse imports the pack in another empty repository, recomputes object IDs and checks connectivity and the complete regular-file list. No reader has an alternate object store, replacements or access to a transport.
4. Under the allocation locks the worker checks the digest and eligibility again. A v3 `repository-copy.json` binds the bundle digest, source, size, kept paths and file and directory permissions to the attempt and work directory. Files and directories with unusual permissions stay in place. The worker writes the note durably before the first removal. A stopped trim needs this same mode to resume, even after a push. Otherwise restore it.
5. Set the machine setting to `"off"` and let the editor stop. Run `python3 jobs/job_copies_until_itl.py restore ATTEMPT` from a checkout containing this tool. It uses only the recorded bundle for a v3 note and refuses a missing or damaged copy. Leave the note, remaining files and bundle together for recovery. Allow space for both the temporary pack and the restored files.

A normal worker stop removes temporary trial data. After a hard kill, `abandonedTrials` in either report shows the number and allocated file bytes of idle temporary directories. Reports leave these alone. The next authorized trimming pass, even with no eligible jobs, removes idle trials under lock and lists their count in `removedTrials`. An active recovery keeps its trial lock.

Keep `work/.repository-bundles/v1/COMMIT/` on the bound proof volume private. Directories use mode 0700 and the bundle and receipt use 0600. The store is outside job allocations and all archive and upload paths. A volume switch carries it in the verified work inventory. An older checkout's `storage reconcile` can report this store as unknown. Run reconciliation from the newer checkout to clear that hold. Keep both volumes private after a switch. Account for these copies too when removing private history. No automatic bundle pruning occurs. Retain a bundle while any interrupted or completed trim depends on it, including in quarantine and on a rollback volume. Publication alone does not release it.

For manual inspection use a private empty directory on the proof volume. Set `data` to the bound proof root, `source` to the exact 40-digit commit in the note and `digest` to its `localBundle.sha256`. Mark the source shallow before importing. A header check alone cannot prove recovery. Never push or add the result to the writer.

```sh
(
  set -eu
  umask 077
  bundle="$data/work/.repository-bundles/v1/$source/source.bundle"
  test "$(sha256sum < "$bundle" | cut -d' ' -f1)" = "$digest"
  reader=$(mktemp -d "$data/recovery.XXXXXXXX")
  offline_git() {
    env -i PATH=/usr/bin:/bin GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null \
      GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL= git --no-replace-objects -C "$reader" "$@"
  }
  offline_git init -q --bare --template=
  printf '%s\n' "$source" > "$reader/shallow"
  test "$(offline_git bundle unbundle "$bundle")" = "$source refs/heads/source"
  offline_git fsck --full --strict --no-reflogs "$source"
  offline_git rev-parse "$source^{tree}"
  printf 'Private recovery directory %s\n' "$reader"
)
```

#### Check recovery on a disposable volume

Run `python3 verification/storage/cleanup_trial.py` for a small synthetic export. Add `--crash` to stop the editor between removals and restore directly from the interrupted note. Both trials use their own machine settings, Git history, storage journal and archive stand-ins. They exercise reporting, trimming, switching off and restoring while off. The independent inventory covers every path, file type, permission mode and link target, plus regular file modification times, sizes and contents. A full-size drill needs a queue job, `--full` and an explicit output path.

Add `--local-bundle` to either small trial for an unlanded source. It takes the original repository away, clears cached trees and changes the file creation mask before restore.

#### Measure a proof beside cleanup

The [queue manifest](../verification/storage/cleanup-impact.manifest.json) is a prepared request. From a line containing this change, validate it with `python3 jobs/pipeline.py submit --manifest verification/storage/cleanup-impact.manifest.json --dry-run --json`. Submit it only in an agreed pause after proof-03 with no other jobs running. Keep automatic cleanup off for the comparison. The job gets Java and TLC through the verification workload. Both the disposable volume and fresh proof directories live in its writable export. It needs neither a nested mount nor filesystem cloning.

Each [measurement](../verification/storage/cleanup_impact.py) unpacks a fresh synthetic export of 10,000 files (380 MB), runs the [quorum crash model](../examples/apps/quorum/spec/TwoPhaseCommitCrash.cfg) with one TLC worker and fingerprints the exported data. The smaller export lets several samples fit into a single trim. Their fingerprints must agree. One warm-up precedes three controls, repeated proofs beside one low-priority cleanup of 107,000 synthetic files, then three controls. Each proof must finish with the expected verdict and 3,448 distinct states. The job fails if no proof fits entirely inside the pass or if the restored inventory differs.

In `verification/storage/cleanup-impact.json`, compare `proof.summary.concurrentSeconds` with `baselineSeconds` and inspect `beforeSeconds` and `afterSeconds` for drift. These are medians for the complete sample. The `phases` table separates unpack, TLC and fingerprint times. A positive `deltaPercent` means the proof took longer. Partial overlaps remain in the raw samples. The two processes share one job budget. The result covers this proof step under that load. It does not measure admission, collection or a production queue's throughput.

#### Time the work before and after a job finishes

Run `python3 verification/storage/export_trial.py` for small passing and failing fixtures. Use `--status passed` or `--status failed` for just one. Save JSON with `--output NEW_FILE`. The [measurement](../verification/storage/export_trial.py) uses a disposable Git repository, a pinned result from a second commit, the runner's output collector, a local archive with no uploader, and a separate review journal. Queue `--full` as a measurement job with an explicit output. It creates 107,000 data files and needs space for about 4 GB per unpack, plus the fixture and working files.

The runner sets `finishedAt` before sealing, fingerprinting, stopping disk sampling, recording scratch review and measuring retained bytes. The fixture times these phases separately. `stopSampler` includes `lastDiskScan`. Their difference estimates the wait for the background sampler. CPU and Linux I/O counters include overlapping activity in the process. The sampler starts on the prepared export in this fixture. The runner starts it before preparation. `visibleBlocksBytes` counts the work and run trees seen by a reader. Shared storage can consume fewer physical blocks. The local fixture excludes upload, admission and collection waits.

#### Compare ways to share a source

Run `python3 verification/storage/shared_export_trial.py --slots 4` for a disposable comparison. Use `--slots 9` to allow more concurrent bases. Each pair uses one commit. The [cache controls](../verification/storage/test_shared_export_trial.py) fill both capacities, keep readers active during eviction and interrupt a build. The [prototype](../verification/storage/export_cache.py) lives for one comparison process. Losing the process discards the cache. No runner imports it.

The [comparison](../verification/storage/shared_export_trial.py) exercises a passing and a failing job together. A barrier holds each until both have written the same output path with distinct contents. It compares each job's outputs, local archive inventories, fingerprint, scratch review and complete final tree to a private unpack. It retains changed files, links, empty folders, declared outputs and a record of deletions. After removing the disposable views and shared base it restores from Git and checks both trees again.

Use `--backend overlay` or `--backend reflink` to compare just one method with unpacking. The default tries both. For a small trial on another mounted filesystem, `--scratch DIR` creates a temporary directory under an existing directory outside a checkout. A missing overlay facility or failed explicit clone is reported as unavailable. Check each layout's `state`. A successful command can still have unmeasured methods. Save results with `--output NEW_FILE`.

`pairSeconds` covers preparation through detachment and disposal of the two writable views. It includes the extra comparison scans. Restore and the final verification of the base are timed separately or outside the pair. Count `sharedTree` once and `privateTree` per attempt. These are allocated file blocks and inode counts. Distinct inodes can share extents on a cloning filesystem, so these numbers cannot measure unique physical space on it. `retainedBytes` covers the portable changes and deletion record separately. The fixture makes no claim about production leases or throughput.

A full comparison needs space for two parallel 4 GB exports, the fixture and recovery, and an explicit output. Queued comparisons stay inside their own job export. `--full` stops at once if neither method works. With a proof drive the runner starts every ordinary step in its own sandbox, and the overlay's sandbox can't start inside that one. A queued job can therefore compare a clone on a filesystem that supports it. Measuring the overlay at full size needs the runner to set it up for the step.
