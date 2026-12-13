---
format: durable-brief/v1
briefId: in-the-loop-proof-storage-two-drives
revision: 2
definitionSha256: 9554f8f3c804e17920e75cf005e5516f39a5b474eb54bdf9095fb86cbb0ea82c
predecessor: null
recordKind: shareable-result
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

<!-- durable-brief:definition:start -->
<details>
<summary>Durable brief specification (durable-brief/v1 · immutable definition)</summary>

```json
{
  "dependencies": {
    "familyParks": [
      {
        "at": "2026-12-09T08:07:25Z",
        "family": "in-the-loop-proof-storage-two-drives",
        "historical": true,
        "reason": "The user's word (2026-12-09 ~08:05Z): two-drives (revised) is the fast follower of storage-hardening, in the same Codex Astra max session abaf5e8b, so it waits until storage-hardening has landed.",
        "until": {
          "landed": "in-the-loop-storage-hardening"
        }
      }
    ]
  },
  "identity": {
    "briefId": "in-the-loop-proof-storage-two-drives",
    "family": {
      "key": "in-the-loop-proof-storage-two-drives"
    },
    "intent": "product",
    "lineage": {
      "copyPath": "llm-dlc/loops/in-the-loop-proof-storage-two-drives-brief.md",
      "kind": "legacy-import",
      "sourceDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "sourcePath": "[WITHHELD:host-path]",
      "sourceRevision": 2
    },
    "predecessor": null,
    "queueName": "in-the-loop-proof-storage-two-drives",
    "revision": 2
  },
  "members": {},
  "prompts": {
    "domain": {
      "continue": "",
      "continueInline": false,
      "first": "",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief"
      ],
      "templateName": "aspirational-product",
      "templatePath": "llm-dlc/loops/domain-prompt-aspirational-product.md",
      "templateSha256": "e86aca12b336281e47a37c5adc9fa11758e36fc5bc0355e029b6fd7eebad8229",
      "withheld": true
    },
    "review": {
      "continue": "",
      "continueInline": false,
      "first": "",
      "firstInline": false,
      "inlineContinue": "",
      "inlineFirst": "",
      "placeholders": [
        "brief",
        "base",
        "head",
        "commits",
        "domain_run",
        "section"
      ],
      "templateName": "review-agent",
      "templatePath": "llm-dlc/loops/review-agent-template.md",
      "templateSha256": "4d125a455e51c5d4f2b6060c615d0b8892d27cb3ccef7330b13c186abd4d5426",
      "withheld": true
    }
  },
  "recordKind": "shareable-result",
  "runtimeRules": {
    "hostAuthority": [
      "capacity",
      "sourceGrants",
      "credentials",
      "liveBudgets",
      "queueHolds"
    ],
    "phases": {
      "domain": {
        "enabled": true,
        "handover": {
          "bindingPoint": "phase-start",
          "rule": "compact",
          "threshold": "450k"
        },
        "session": {
          "bindingPoint": "admission",
          "rule": "fixed",
          "scope": {
            "client": "codex",
            "kind": "product"
          },
          "value": "[WITHHELD:host-session]"
        }
      },
      "generate": {
        "enabled": false,
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "generateClient": "codex",
            "generateKind": "pull-requests"
          },
          "value": "previous"
        }
      },
      "review": {
        "enabled": true,
        "handover": {
          "bindingPoint": "review-start",
          "rule": "compact",
          "threshold": "450k"
        },
        "profile": {
          "bindingPoint": "review-start",
          "rule": "explicit"
        },
        "session": {
          "bindingPoint": "phase-start",
          "rule": "previous",
          "scope": {
            "reviewClient": "agy"
          },
          "value": "previous"
        }
      },
      "setup": {
        "enabled": false,
        "session": {
          "bindingPoint": "phase-start",
          "rule": "new",
          "scope": {
            "client": "claude"
          },
          "value": "new"
        }
      }
    }
  },
  "schema": "durable-brief/v1",
  "settings": {
    "defaultsSnapshot": {
      "kindsFile": "llm-dlc/loops/brief-kinds.json",
      "kindsSha256": "4f94725c16b51519abb505686aa8eb008d7ec67434b64e648050d15fcb77d721"
    },
    "execution": {
      "aimsToUnblock": [],
      "cycles": "0",
      "holdAfter": "no",
      "kind": "product",
      "memory": "20G",
      "placement": {
        "other": null,
        "position": "end"
      },
      "workspace": "foundation-domain-streams"
    },
    "launchArgs": {},
    "origins": {
      "aimsToUnblock": "built-in",
      "client": "entry",
      "continue": "built-in",
      "cycles": "built-in",
      "effort": "entry",
      "first": "built-in",
      "generate": "built-in",
      "generateClient": "built-in",
      "generateCompactAt": "built-in",
      "generateEffort": "built-in",
      "generateKind": "built-in",
      "generateSession": "built-in",
      "generatedBrief": "built-in",
      "handover": "kind product",
      "handoverCompactAt": "kind product",
      "holdAfter": "built-in",
      "kind": "entry",
      "memory": "built-in",
      "model": "entry",
      "prompt": "kind product",
      "proofMode": "kind product",
      "review": "opposing family (kind product)",
      "reviewClient": "opposing family (kind product)",
      "reviewCompactAt": "kind product",
      "reviewContinue": "built-in",
      "reviewCycles": "kind product",
      "reviewEffort": "opposing family (kind product)",
      "reviewFirst": "built-in",
      "reviewHandover": "kind product",
      "reviewSession": "kind product",
      "session": "entry",
      "setup": "entry",
      "setupContinue": "built-in",
      "setupEffort": "kind product",
      "setupFirst": "built-in",
      "workspace": "built-in"
    },
    "phases": {
      "domain": {
        "client": "codex",
        "effort": "max",
        "enabled": true,
        "handover": "compact",
        "handoverCompactAt": "450k",
        "model": "gpt-6.2-astra",
        "prompt": "aspirational-product",
        "proofMode": "single-parent",
        "session": "[WITHHELD:host-session]"
      },
      "generate": {
        "client": "codex",
        "compactAt": "600k",
        "effort": "ultra",
        "enabled": false,
        "generatedBrief": "next",
        "kind": "pull-requests",
        "model": "none",
        "session": "previous"
      },
      "review": {
        "client": "agy",
        "compactAt": "450k",
        "cycles": "1",
        "effort": "xhigh",
        "enabled": true,
        "handover": "compact",
        "model": "gemini-4-neon",
        "raw": {
          "client": "auto",
          "effort": "auto",
          "model": "auto"
        },
        "session": "previous"
      },
      "setup": {
        "client": "claude",
        "effort": "high",
        "enabled": false,
        "model": "none"
      }
    },
    "requestedEnvelope": {
      "cycles": 0,
      "memory": "20G",
      "reviewCycles": 1
    }
  },
  "wholeBrief": {},
  "withheld": [
    {
      "field": "identity.lineage.sourcePath",
      "label": "withheld:host-path",
      "reason": "author home directory path withheld from shareable copy"
    },
    {
      "field": "prompts.domain",
      "label": "withheld:executable-only",
      "reason": "executable prompt text withheld from shareable results copy"
    },
    {
      "field": "prompts.review",
      "label": "withheld:executable-only",
      "reason": "executable prompt text withheld from shareable results copy"
    },
    {
      "field": "settings.phases.domain.session",
      "label": "withheld:executable-only",
      "reason": "host-specific provider session ID withheld from shareable results copy"
    },
    {
      "field": "runtimeRules.phases.domain.session.value",
      "label": "withheld:executable-only",
      "reason": "host-specific provider session ID withheld from shareable results copy"
    },
    {
      "field": "runtimeBindings.domain.resolvedSession.bindingFile",
      "label": "withheld:local-trace",
      "reason": "local session binding path withheld from shareable results copy"
    },
    {
      "field": "delivery.runtimeBindings[2].launchReceipt.path",
      "label": "withheld:local-trace",
      "reason": "host-local session binding or transcript path withheld from shareable export"
    },
    {
      "field": "delivery.changelog.jq-aca3edb3821d9e.session",
      "label": "withheld:executable-only",
      "reason": "historical host session ID withheld from shareable copy"
    },
    {
      "field": "delivery.changelog.jq-95c15249eb491b.session",
      "label": "withheld:executable-only",
      "reason": "historical host session ID withheld from shareable copy"
    },
    {
      "field": "delivery.changelog.jq-1b112a1ba5296d.session",
      "label": "withheld:executable-only",
      "reason": "historical host session ID withheld from shareable copy"
    },
    {
      "field": "delivery.runs[0].receipts[0]",
      "label": "withheld:host-path",
      "reason": "host home directory path withheld from shareable export"
    },
    {
      "field": "delivery.runs[0].receipts[1]",
      "label": "withheld:local-trace",
      "reason": "host-local session binding or transcript path withheld from shareable export"
    },
    {
      "field": "delivery.runs[0].receipts[2]",
      "label": "withheld:local-trace",
      "reason": "host-local session binding or transcript path withheld from shareable export"
    }
  ]
}
```
</details>
<!-- durable-brief:definition:end -->

<!-- durable-brief:delivery:start -->
## Durable Brief Record

- **Brief ID:** `in-the-loop-proof-storage-two-drives` · **Revision:** `2` · **Record kind:** `shareable-result`
- **Definition SHA-256:** `9554f8f3c804e17920e75cf005e5516f39a5b474eb54bdf9095fb86cbb0ea82c`

### Runs and Results

**Status:** `completed-with-caveats` · **Publication:** `shareable-copy` · **Result revision:** `qpynomvo`

Spring Boot #51505 ran on the mounted ext4 data drive. The pilot finished bound to `/srv/in-the-loop/proof-data`. Ubuntu, the host Git/jj checkouts, runner state, storage journal, archived originals spool and retained workspace logs stayed on the OS disk. The mounted and fstab UUIDs both read `ec939b2e-3289-4f32-90ad-2db84899bffc`. The run started at `443c14e576ce` with the landed router correction `d069c68fee77` and hardening already merged. The real switches ran `f29bf4234fe5`, and the cold Spring proof ran `db79d843d2c9`.

**Scope:** llm-dlc/loops/in-the-loop-proof-storage-two-drives-brief.md

**Caveats and open items:**
- Outer jobs: 8 passing, 5 earlier failed attempts (see verification/storage/two-drives/jobs.json)
- Open service-account/timer handover at brief completion: install dedicated service account and system timers via `bash jobs/systemd/handover-proof-storage.sh 4b524250ce92` (see verification/storage/two-drives/service.json)

| Phase | Attempt | Kind | Status | Model / Effort | Session | Usage | Revision |
|---|---|---|---|---|---|---|---|
| domain | 1 | original | established | codex / gpt-6.2-astra (max) | `[WITHHELD:host-session]` | $41.29 | `qpynomvo` |

| Item | Kind | Status | Revision | Receipt / Note |
|---|---|---|---|---|
| 20261209-092509-inventory-both-devices-before-the-spring-8a30b6f92155 | outer-job | passed | `63ed35ad4e19` | verification/results/2026/12/09/20261209-092509-inventory-both-devices-before-the-spring-8a30b6f92155/result.json |
| 20261209-092959-switch-the-spring-pilot-and-prove-its-wh-e27f3b44ad2e | outer-job | passed | `f29bf4234fe5` | verification/results/2026/12/09/20261209-092959-switch-the-spring-pilot-and-prove-its-wh-e27f3b44ad2e/result.json |
| 20261209-093303-recover-the-original-spring-t05-4-key-on-5503bf64938f | outer-job | failed | `f29bf4234fe5` | verification/results/2026/12/09/20261209-093303-recover-the-original-spring-t05-4-key-on-5503bf64938f/result.json |
| 20261209-094005-hold-and-resume-the-ordinary-queue-for-e-0f9313ddbf2a | outer-job | failed | `11dab2ef1d88` | verification/results/2026/12/09/20261209-094005-hold-and-resume-the-ordinary-queue-for-e-0f9313ddbf2a/result.json |
| 20261209-094540-recover-the-original-spring-t05-4-key-on | outer-job | passed | `db79d843d2c9` | verification/results/2026/12/09/20261209-094540-recover-the-original-spring-t05-4-key-on/result.json |
| 20261209-094732-verify-mounted-pilot-timers-and-rehearse-08f572797d17 | outer-job | failed | `ecde50180365` | verification/results/2026/12/09/20261209-094732-verify-mounted-pilot-timers-and-rehearse-08f572797d17/result.json |
| 20261209-094747-hold-and-resume-the-ordinary-queue-for-e | outer-job | passed | `aef903413361` | verification/results/2026/12/09/20261209-094747-hold-and-resume-the-ordinary-queue-for-e/result.json |
| 20261209-095332-account-for-the-mounted-spring-project-a-c22db379ea41 | outer-job | passed | `ed43449750cf` | verification/results/2026/12/09/20261209-095332-account-for-the-mounted-spring-project-a-c22db379ea41/result.json |
| 20261209-095347-verify-mounted-pilot-timers-and-rehearse | outer-job | passed | `ed43449750cf` | verification/results/2026/12/09/20261209-095347-verify-mounted-pilot-timers-and-rehearse/result.json |
| 20261209-095619-verify-acls-and-hard-links-across-a-phys-05cceb202759 | outer-job | passed | `a4a4bf1a6fed` | verification/results/2026/12/09/20261209-095619-verify-acls-and-hard-links-across-a-phys-05cceb202759/result.json |
| 20261209-100255-check-the-actual-fstab-guard-without-exp-cd171d4cddef | outer-job | failed | `ec7588d03098` | verification/results/2026/12/09/20261209-100255-check-the-actual-fstab-guard-without-exp-cd171d4cddef/result.json |
| 20261209-100520-check-the-actual-fstab-guard-without-exp | outer-job | failed | `326f37a2072a` | verification/results/2026/12/09/20261209-100520-check-the-actual-fstab-guard-without-exp/result.json |
| 20261209-100826-check-the-actual-fstab-guard-without-exp | outer-job | passed | `4b524250ce92` | verification/results/2026/12/09/20261209-100826-check-the-actual-fstab-guard-without-exp/result.json |

**Evidence links:**
- [in-the-loop-proof-storage-two-drives-brief-results.md](llm-dlc/loops/in-the-loop-proof-storage-two-drives-brief-results.md) (`sha256:3a94afddd551`)
- [Inventory](verification/storage/two-drives/before.json) (`sha256:4d3bc9376deb`)
- [Commands, job IDs and immutable receipts](verification/storage/two-drives/jobs.json) (`sha256:46bdae0ff374`)
- [Current-drive results](llm-dlc/loops/in-the-loop-proof-storage-current-drive-brief-results.md) (`sha256:3c738c098329`)
- [Hardening 3/3](llm-dlc/loops/in-the-loop-storage-hardening-brief-results.md) (`sha256:3245a27b7c95`)
- [Per-attempt output digests](verification/storage/hardening/reader.json) (`sha256:bbacf58d2b40`)
- [Three switches, area hashes and writer identities](verification/storage/two-drives/migration.json) (`sha256:7176334596d8`)
- [Fresh observations, bindings and trees](verification/storage/two-drives/spring.json) (`sha256:1c9a17409102`)
- [Original comparison](verification/storage/current-drive/spring-replay.json) (`sha256:ffac110d6ad4`)
- [Decision events, reservations and attempts](verification/storage/two-drives/faults.json) (`sha256:80f7050ce7a5`)
- [Actual ext4 access-control check](verification/storage/two-drives/permissions.json) (`sha256:3799dbf368a7`)
- [Real mount identities and attempts](verification/storage/two-drives/physical-mounts.json) (`sha256:025fdb44d925`)
- [Per-device reservation receipts](verification/storage/two-drives/device-reservations.json) (`sha256:e00835d1ba01`)
- [Mounted workers, historical readings and holds](verification/storage/two-drives/after.json) (`sha256:5aeaf442fee4`)
- [Schedules, UIDs, archive and cleanup receipts](verification/storage/two-drives/service.json) (`sha256:9e2ac258c4c3`)
- [Handover instructions](jobs/storage.md) (`sha256:b101ab8b16a0`)
- [Installer](jobs/systemd/handover-proof-storage.sh) (`sha256:6203a1cc9bec`)

### Runtime Bindings

| Phase | State | Rule | Binding Point | Session / Target | Receipt |
|---|---|---|---|---|---|
| generate | inactive | disabled | admission | `—` | — |
| setup | inactive | disabled | admission | `—` | — |
| domain | completed | [WITHHELD:host-session] | phase-start | `[WITHHELD:host-session]` | [WITHHELD:local-trace] |
| review | deferred | previous | phase-start | `previous` | — |

### Durable Changelog

| Timestamp (UTC) | Rev | Kind | Actor | Affected | Reason |
|---|---|---|---|---|---|
| 2026-12-05T15:46:14Z | — → 1 | created | Filip Stankovic | body, frontmatter | Stage the proof storage briefs, split in two by the user, for the queue |
| 2026-12-05T16:05:55Z | 1 → 1 | created | Claude Code session [WITHHELD:host-session] | settings.client, settings.effort, settings.kind, settings.model, settings.session, settings.setup | add (in-the-loop-proof-storage-two-drives) |
| 2026-12-06T08:33:23Z | 1 → 1 | settings-change | Claude Code session [WITHHELD:host-session] | move | move (in-the-loop-proof-storage-two-drives) |
| 2026-12-07T13:21:23Z | 1 → 1 | settings-change | Claude Code session [WITHHELD:host-session] | settings.client, settings.effort, settings.model, settings.session | set (in-the-loop-proof-storage-two-drives) |
| 2026-12-09T08:06:00Z | 1 → 1 | settings-change | Claude Code session [WITHHELD:host-session] | settings.client, settings.effort, settings.model, settings.session | set (in-the-loop-proof-storage-two-drives) |
| 2026-12-09T08:06:45Z | 1 → 1 | settings-change | Claude Code session [WITHHELD:host-session] | move | move (in-the-loop-proof-storage-two-drives) |
| 2026-12-09T08:07:25Z | 1 → 1 | round-policy-change | Claude Code session [WITHHELD:host-session] | family-parked | The user's word (2026-12-09 ~08:05Z): two-drives (revised) is the fast follower of storage-hardening, in the same Codex Astra max session ab… |
| 2026-12-09T08:08:36Z | 1 → 2 | source-amendment | Filip Stankovic | body, frontmatter | Take the revised two-drives brief and make it storage-hardening's fast follower |
| 2026-12-09T09:22:18Z | 2 → 2 | settings-change | Claude Code session [WITHHELD:host-session] | family-unparked | family-unparked |
| 2026-12-09T09:22:27.524215+00:00 | 2 → 2 | settings-change | queue | transition | transition (in-the-loop-proof-storage-two-drives) |
| 2026-12-09T09:22:27Z | 2 → 2 | result-recorded | Claude Code session [WITHHELD:host-session] | start | start (in-the-loop-proof-storage-two-drives) |
| 2026-12-09T10:30:49.688687+00:00 | 2 → 2 | settings-change | queue | transition | transition (in-the-loop-proof-storage-two-drives) |
| 2026-12-09T10:31:13.899768+00:00 | 2 → 2 | settings-change | queue | transition | transition (in-the-loop-proof-storage-two-drives) |
| 2026-12-09T10:31:13Z | 2 → 2 | result-recorded | Claude Code session [WITHHELD:host-session] | done | done (in-the-loop-proof-storage-two-drives) |
| 2026-12-13T02:55:36Z | — → 2 | legacy-import | brief_records.py reconstruct | definition, body | Reconstructed durable record from repository and queue history |

### Withheld Fields (Publication / Privacy Policy)

- `identity.lineage.sourcePath` — `withheld:host-path`: author home directory path withheld from shareable copy
- `prompts.domain` — `withheld:executable-only`: executable prompt text withheld from shareable results copy
- `prompts.review` — `withheld:executable-only`: executable prompt text withheld from shareable results copy
- `settings.phases.domain.session` — `withheld:executable-only`: host-specific provider session ID withheld from shareable results copy
- `runtimeRules.phases.domain.session.value` — `withheld:executable-only`: host-specific provider session ID withheld from shareable results copy
- `runtimeBindings.domain.resolvedSession.bindingFile` — `withheld:local-trace`: local session binding path withheld from shareable results copy
- `delivery.runtimeBindings[2].launchReceipt.path` — `withheld:local-trace`: host-local session binding or transcript path withheld from shareable export
- `delivery.changelog.jq-aca3edb3821d9e.session` — `withheld:executable-only`: historical host session ID withheld from shareable copy
- `delivery.changelog.jq-95c15249eb491b.session` — `withheld:executable-only`: historical host session ID withheld from shareable copy
- `delivery.changelog.jq-1b112a1ba5296d.session` — `withheld:executable-only`: historical host session ID withheld from shareable copy
- `delivery.runs[0].receipts[0]` — `withheld:host-path`: host home directory path withheld from shareable export
- `delivery.runs[0].receipts[1]` — `withheld:local-trace`: host-local session binding or transcript path withheld from shareable export
- `delivery.runs[0].receipts[2]` — `withheld:local-trace`: host-local session binding or transcript path withheld from shareable export

<details>
<summary>Machine-readable runtime bindings, changelog and results (durable-brief-delivery/v1)</summary>

```json
{
  "annotations": [],
  "appliedEvents": {
    "bind-7d176b4ba218eb": {
      "at": "2026-12-09T09:22:28Z",
      "causalOrder": [
        "2026-12-09T09:22:28Z",
        "bind-7d176b4ba218eb"
      ],
      "kind": "runtime-binding"
    },
    "ev-5e6f17fb096cd4c4": {
      "at": "2026-12-13T02:55:36Z",
      "kind": "legacy-import"
    },
    "git-a6eaa2d85b6ba4e4": {
      "at": "2026-12-09T08:08:36Z",
      "causalOrder": [
        "2026-12-09T08:08:36Z",
        "0-git-0002",
        "a6eaa2d85b6b"
      ],
      "kind": "changelog"
    },
    "git-aa7653c83eeffc1f": {
      "at": "2026-12-05T15:46:14Z",
      "causalOrder": [
        "2026-12-05T15:46:14Z",
        "0-git-0001",
        "aa7653c83eef"
      ],
      "kind": "changelog"
    },
    "jq-0f3a456b833b3a": {
      "at": "2026-12-09T09:22:27.524215+00:00",
      "causalOrder": [
        "2026-12-09T09:22:27.524215+00:00",
        "1-jq-0008",
        "jq-0f3a456b833b3a"
      ],
      "kind": "changelog"
    },
    "jq-1b112a1ba5296d": {
      "at": "2026-12-09T08:06:00Z",
      "causalOrder": [
        "2026-12-09T08:06:00Z",
        "1-jq-0004",
        "jq-1b112a1ba5296d"
      ],
      "kind": "changelog"
    },
    "jq-4fb83a764531aa": {
      "at": "2026-12-06T08:33:23Z",
      "causalOrder": [
        "2026-12-06T08:33:23Z",
        "1-jq-0002",
        "jq-4fb83a764531aa"
      ],
      "kind": "changelog"
    },
    "jq-83cb79b36b577d": {
      "at": "2026-12-09T09:22:27Z",
      "causalOrder": [
        "2026-12-09T09:22:27Z",
        "1-jq-0009",
        "jq-83cb79b36b577d"
      ],
      "kind": "changelog"
    },
    "jq-95c15249eb491b": {
      "at": "2026-12-07T13:21:23Z",
      "causalOrder": [
        "2026-12-07T13:21:23Z",
        "1-jq-0003",
        "jq-95c15249eb491b"
      ],
      "kind": "changelog"
    },
    "jq-9953eddff1578e": {
      "at": "2026-12-09T10:31:13Z",
      "causalOrder": [
        "2026-12-09T10:31:13Z",
        "1-jq-0012",
        "jq-9953eddff1578e"
      ],
      "kind": "changelog"
    },
    "jq-a1d78bbce26128": {
      "at": "2026-12-09T09:22:18Z",
      "causalOrder": [
        "2026-12-09T09:22:18Z",
        "1-jq-0007",
        "jq-a1d78bbce26128"
      ],
      "kind": "changelog"
    },
    "jq-aca3edb3821d9e": {
      "at": "2026-12-05T16:05:55Z",
      "causalOrder": [
        "2026-12-05T16:05:55Z",
        "1-jq-0001",
        "jq-aca3edb3821d9e"
      ],
      "kind": "changelog"
    },
    "jq-be34d4508e57e5": {
      "at": "2026-12-09T08:06:45Z",
      "causalOrder": [
        "2026-12-09T08:06:45Z",
        "1-jq-0005",
        "jq-be34d4508e57e5"
      ],
      "kind": "changelog"
    },
    "jq-beb08f5aef843f": {
      "at": "2026-12-09T10:31:13.899768+00:00",
      "causalOrder": [
        "2026-12-09T10:31:13.899768+00:00",
        "1-jq-0011",
        "jq-beb08f5aef843f"
      ],
      "kind": "changelog"
    },
    "jq-de0559d38055a5": {
      "at": "2026-12-09T08:07:25Z",
      "causalOrder": [
        "2026-12-09T08:07:25Z",
        "1-jq-0006",
        "jq-de0559d38055a5"
      ],
      "kind": "changelog"
    },
    "jq-f9deed336f1c46": {
      "at": "2026-12-09T10:30:49.688687+00:00",
      "causalOrder": [
        "2026-12-09T10:30:49.688687+00:00",
        "1-jq-0010",
        "jq-f9deed336f1c46"
      ],
      "kind": "changelog"
    },
    "res-in-the-loop-proof-storage-two-drives-33b7da09a5c0": {
      "at": "2026-12-09T10:31:13Z",
      "causalOrder": [
        "2026-12-09T10:31:13Z",
        "res-in-the-loop-proof-storage-two-drives-33b7da09a5c0"
      ],
      "kind": "result-recorded"
    },
    "run-d036f8cc98044f": {
      "at": "2026-12-09T09:22:27Z",
      "causalOrder": [
        "2026-12-09T09:22:27Z",
        "run-d036f8cc98044f"
      ],
      "kind": "run-recorded"
    }
  },
  "briefId": "in-the-loop-proof-storage-two-drives",
  "changelog": [
    {
      "actor": "Filip Stankovic",
      "affected": [
        "body",
        "frontmatter"
      ],
      "at": "2026-12-05T15:46:14Z",
      "causalOrder": [
        "2026-12-05T15:46:14Z",
        "0-git-0001",
        "aa7653c83eef"
      ],
      "changes": [],
      "eventId": "git-aa7653c83eeffc1f",
      "eventRef": "aa7653c83eeffc1f25641af6756fa49f36e02371",
      "kind": "created",
      "newDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "newRevision": 1,
      "priorDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "priorRevision": null,
      "reason": "Stage the proof storage briefs, split in two by the user, for the queue"
    },
    {
      "actor": "Claude Code session [WITHHELD:host-session]",
      "affected": [
        "settings.client",
        "settings.effort",
        "settings.kind",
        "settings.model",
        "settings.session",
        "settings.setup"
      ],
      "at": "2026-12-05T16:05:55Z",
      "causalOrder": [
        "2026-12-05T16:05:55Z",
        "1-jq-0001",
        "jq-aca3edb3821d9e"
      ],
      "changes": [
        {
          "after": "claude",
          "before": null,
          "field": "client"
        },
        {
          "after": "high",
          "before": null,
          "field": "effort"
        },
        {
          "after": "product",
          "before": null,
          "field": "kind"
        },
        {
          "after": "claude-fable-5-2",
          "before": null,
          "field": "model"
        },
        {
          "after": "[WITHHELD:host-session]",
          "before": null,
          "field": "session"
        },
        {
          "after": "none",
          "before": null,
          "field": "setup"
        }
      ],
      "eventId": "jq-aca3edb3821d9e",
      "eventRef": "queue-journal:add:2026-12-05T16:05:55Z",
      "kind": "created",
      "newDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "newRevision": 1,
      "priorDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "priorRevision": 1,
      "reason": "add (in-the-loop-proof-storage-two-drives)"
    },
    {
      "actor": "Claude Code session [WITHHELD:host-session]",
      "affected": [
        "move"
      ],
      "at": "2026-12-06T08:33:23Z",
      "causalOrder": [
        "2026-12-06T08:33:23Z",
        "1-jq-0002",
        "jq-4fb83a764531aa"
      ],
      "changes": [],
      "eventId": "jq-4fb83a764531aa",
      "eventRef": "queue-journal:move:2026-12-06T08:33:23Z",
      "kind": "settings-change",
      "newDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "newRevision": 1,
      "priorDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "priorRevision": 1,
      "reason": "move (in-the-loop-proof-storage-two-drives)"
    },
    {
      "actor": "Claude Code session [WITHHELD:host-session]",
      "affected": [
        "settings.client",
        "settings.effort",
        "settings.model",
        "settings.session"
      ],
      "at": "2026-12-07T13:21:23Z",
      "causalOrder": [
        "2026-12-07T13:21:23Z",
        "1-jq-0003",
        "jq-95c15249eb491b"
      ],
      "changes": [
        {
          "after": "claude",
          "before": "claude",
          "field": "client"
        },
        {
          "after": "xhigh",
          "before": "high",
          "field": "effort"
        },
        {
          "after": "claude-opus-5-5",
          "before": "claude-fable-5-2",
          "field": "model"
        },
        {
          "after": "previous",
          "before": "[WITHHELD:host-session]",
          "field": "session"
        }
      ],
      "eventId": "jq-95c15249eb491b",
      "eventRef": "queue-journal:set:2026-12-07T13:21:23Z",
      "kind": "settings-change",
      "newDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "newRevision": 1,
      "priorDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "priorRevision": 1,
      "reason": "set (in-the-loop-proof-storage-two-drives)"
    },
    {
      "actor": "Claude Code session [WITHHELD:host-session]",
      "affected": [
        "settings.client",
        "settings.effort",
        "settings.model",
        "settings.session"
      ],
      "at": "2026-12-09T08:06:00Z",
      "causalOrder": [
        "2026-12-09T08:06:00Z",
        "1-jq-0004",
        "jq-1b112a1ba5296d"
      ],
      "changes": [
        {
          "after": "codex",
          "before": "claude",
          "field": "client"
        },
        {
          "after": "max",
          "before": "xhigh",
          "field": "effort"
        },
        {
          "after": "gpt-6.2-astra",
          "before": "claude-opus-5-5",
          "field": "model"
        },
        {
          "after": "[WITHHELD:host-session]",
          "before": "previous",
          "field": "session"
        }
      ],
      "eventId": "jq-1b112a1ba5296d",
      "eventRef": "queue-journal:set:2026-12-09T08:06:00Z",
      "kind": "settings-change",
      "newDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "newRevision": 1,
      "priorDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "priorRevision": 1,
      "reason": "set (in-the-loop-proof-storage-two-drives)"
    },
    {
      "actor": "Claude Code session [WITHHELD:host-session]",
      "affected": [
        "move"
      ],
      "at": "2026-12-09T08:06:45Z",
      "causalOrder": [
        "2026-12-09T08:06:45Z",
        "1-jq-0005",
        "jq-be34d4508e57e5"
      ],
      "changes": [],
      "eventId": "jq-be34d4508e57e5",
      "eventRef": "queue-journal:move:2026-12-09T08:06:45Z",
      "kind": "settings-change",
      "newDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "newRevision": 1,
      "priorDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "priorRevision": 1,
      "reason": "move (in-the-loop-proof-storage-two-drives)"
    },
    {
      "actor": "Claude Code session [WITHHELD:host-session]",
      "affected": [
        "family-parked"
      ],
      "at": "2026-12-09T08:07:25Z",
      "causalOrder": [
        "2026-12-09T08:07:25Z",
        "1-jq-0006",
        "jq-de0559d38055a5"
      ],
      "changes": [],
      "eventId": "jq-de0559d38055a5",
      "eventRef": "queue-journal:family-parked:2026-12-09T08:07:25Z",
      "kind": "round-policy-change",
      "newDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "newRevision": 1,
      "priorDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "priorRevision": 1,
      "reason": "The user's word (2026-12-09 ~08:05Z): two-drives (revised) is the fast follower of storage-hardening, in the same Codex Astra max session abaf5e8b, so it waits until storage-hardening has landed."
    },
    {
      "actor": "Filip Stankovic",
      "affected": [
        "body",
        "frontmatter"
      ],
      "at": "2026-12-09T08:08:36Z",
      "causalOrder": [
        "2026-12-09T08:08:36Z",
        "0-git-0002",
        "a6eaa2d85b6b"
      ],
      "changes": [],
      "eventId": "git-a6eaa2d85b6ba4e4",
      "eventRef": "a6eaa2d85b6ba4e4c3027de3ee170438b2edd6fc",
      "kind": "source-amendment",
      "newDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "newRevision": 2,
      "priorDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "priorRevision": 1,
      "reason": "Take the revised two-drives brief and make it storage-hardening's fast follower"
    },
    {
      "actor": "Claude Code session [WITHHELD:host-session]",
      "affected": [
        "family-unparked"
      ],
      "at": "2026-12-09T09:22:18Z",
      "causalOrder": [
        "2026-12-09T09:22:18Z",
        "1-jq-0007",
        "jq-a1d78bbce26128"
      ],
      "changes": [],
      "eventId": "jq-a1d78bbce26128",
      "eventRef": "queue-journal:family-unparked:2026-12-09T09:22:18Z",
      "kind": "settings-change",
      "newDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "newRevision": 2,
      "priorDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "priorRevision": 2,
      "reason": "family-unparked"
    },
    {
      "actor": "queue",
      "affected": [
        "transition"
      ],
      "at": "2026-12-09T09:22:27.524215+00:00",
      "causalOrder": [
        "2026-12-09T09:22:27.524215+00:00",
        "1-jq-0008",
        "jq-0f3a456b833b3a"
      ],
      "changes": [],
      "eventId": "jq-0f3a456b833b3a",
      "eventRef": "d3cdcbde36b44a14b82f4531aa3172e1/0",
      "kind": "settings-change",
      "newDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "newRevision": 2,
      "priorDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "priorRevision": 2,
      "reason": "transition (in-the-loop-proof-storage-two-drives)"
    },
    {
      "actor": "Claude Code session [WITHHELD:host-session]",
      "affected": [
        "start"
      ],
      "at": "2026-12-09T09:22:27Z",
      "causalOrder": [
        "2026-12-09T09:22:27Z",
        "1-jq-0009",
        "jq-83cb79b36b577d"
      ],
      "changes": [],
      "eventId": "jq-83cb79b36b577d",
      "eventRef": "queue-journal:start:2026-12-09T09:22:27Z",
      "kind": "result-recorded",
      "newDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "newRevision": 2,
      "priorDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "priorRevision": 2,
      "reason": "start (in-the-loop-proof-storage-two-drives)"
    },
    {
      "actor": "queue",
      "affected": [
        "transition"
      ],
      "at": "2026-12-09T10:30:49.688687+00:00",
      "causalOrder": [
        "2026-12-09T10:30:49.688687+00:00",
        "1-jq-0010",
        "jq-f9deed336f1c46"
      ],
      "changes": [],
      "eventId": "jq-f9deed336f1c46",
      "eventRef": "354d227b47e046d583aac60466c659df/0",
      "kind": "settings-change",
      "newDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "newRevision": 2,
      "priorDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "priorRevision": 2,
      "reason": "transition (in-the-loop-proof-storage-two-drives)"
    },
    {
      "actor": "queue",
      "affected": [
        "transition"
      ],
      "at": "2026-12-09T10:31:13.899768+00:00",
      "causalOrder": [
        "2026-12-09T10:31:13.899768+00:00",
        "1-jq-0011",
        "jq-beb08f5aef843f"
      ],
      "changes": [],
      "eventId": "jq-beb08f5aef843f",
      "eventRef": "0615315d350049988ccaf607e1bf6a1f/0",
      "kind": "settings-change",
      "newDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "newRevision": 2,
      "priorDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "priorRevision": 2,
      "reason": "transition (in-the-loop-proof-storage-two-drives)"
    },
    {
      "actor": "Claude Code session [WITHHELD:host-session]",
      "affected": [
        "done"
      ],
      "at": "2026-12-09T10:31:13Z",
      "causalOrder": [
        "2026-12-09T10:31:13Z",
        "1-jq-0012",
        "jq-9953eddff1578e"
      ],
      "changes": [],
      "eventId": "jq-9953eddff1578e",
      "eventRef": "queue-journal:done:2026-12-09T10:31:13Z",
      "kind": "result-recorded",
      "newDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "newRevision": 2,
      "priorDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "priorRevision": 2,
      "reason": "done (in-the-loop-proof-storage-two-drives)"
    },
    {
      "actor": "brief_records.py reconstruct",
      "affected": [
        "definition",
        "body"
      ],
      "at": "2026-12-13T02:55:36Z",
      "causalOrder": [
        "2026-12-13T02:55:36Z",
        "9-import"
      ],
      "changes": [],
      "eventId": "ev-5e6f17fb096cd4c4",
      "eventRef": "llm-dlc/loops/in-the-loop-proof-storage-two-drives-brief.md",
      "kind": "legacy-import",
      "newDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "newRevision": 2,
      "priorDefinitionSha256": null,
      "priorRevision": null,
      "reason": "Reconstructed durable record from repository and queue history"
    }
  ],
  "definitionSha256": "9554f8f3c804e17920e75cf005e5516f39a5b474eb54bdf9095fb86cbb0ea82c",
  "results": {
    "bootstrapRecovered": false,
    "caveats": [
      "Outer jobs: 8 passing, 5 earlier failed attempts (see verification/storage/two-drives/jobs.json)",
      "Open service-account/timer handover at brief completion: install dedicated service account and system timers via `bash jobs/systemd/handover-proof-storage.sh 4b524250ce92` (see verification/storage/two-drives/service.json)"
    ],
    "consumedDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
    "consumedRevision": 2,
    "evidenceLinks": [
      {
        "approved": true,
        "label": "in-the-loop-proof-storage-two-drives-brief-results.md",
        "path": "llm-dlc/loops/in-the-loop-proof-storage-two-drives-brief-results.md",
        "sha256": "3a94afddd551ba4109530375e05e12057500dfe413b5a8165b0229035d9db5da"
      },
      {
        "approved": true,
        "label": "Inventory",
        "path": "verification/storage/two-drives/before.json",
        "sha256": "4d3bc9376deb4426555e8e6a97367f30187afdc5ba64df06de2bcc9274174a8b"
      },
      {
        "approved": true,
        "label": "Commands, job IDs and immutable receipts",
        "path": "verification/storage/two-drives/jobs.json",
        "sha256": "46bdae0ff374ac22ed1eefa9562b66508010727196ea55ec740433c1374d587f"
      },
      {
        "approved": true,
        "label": "Current-drive results",
        "path": "llm-dlc/loops/in-the-loop-proof-storage-current-drive-brief-results.md",
        "sha256": "3c738c098329a9b471a731089b6ff554916a6cbc49d683ae273d0bd5592869da"
      },
      {
        "approved": true,
        "label": "Hardening 3/3",
        "path": "llm-dlc/loops/in-the-loop-storage-hardening-brief-results.md",
        "sha256": "3245a27b7c95812d4c7ab88077fb3558ab60b401dec063107cbf604ae0562474"
      },
      {
        "approved": true,
        "label": "Per-attempt output digests",
        "path": "verification/storage/hardening/reader.json",
        "sha256": "bbacf58d2b40d9c958e75b0136ab36ecfe4860a14fe55136fb66761b3767bf19"
      },
      {
        "approved": true,
        "label": "Three switches, area hashes and writer identities",
        "path": "verification/storage/two-drives/migration.json",
        "sha256": "7176334596d8fcc97110c17f634e024bcbe3d2c0c10b9a9e34f24aadc347d04f"
      },
      {
        "approved": true,
        "label": "Fresh observations, bindings and trees",
        "path": "verification/storage/two-drives/spring.json",
        "sha256": "1c9a1740910298e9b062ad2711924eddb64b63cbee9d374b0a742d8e402e3f15"
      },
      {
        "approved": true,
        "label": "Original comparison",
        "path": "verification/storage/current-drive/spring-replay.json",
        "sha256": "ffac110d6ad4378100fb0b439a8f43c6863f87b239c06563be1c9319e8b7910e"
      },
      {
        "approved": true,
        "label": "Decision events, reservations and attempts",
        "path": "verification/storage/two-drives/faults.json",
        "sha256": "80f7050ce7a550fe33aa001e3c6e1cd3e6e7a77d77f0d10f77b85ccaa3dd01b5"
      },
      {
        "approved": true,
        "label": "Actual ext4 access-control check",
        "path": "verification/storage/two-drives/permissions.json",
        "sha256": "3799dbf368a76e5d5eb9d273a1ecc77e1ea900ab0da7e9746c668d5a95b50ac6"
      },
      {
        "approved": true,
        "label": "Real mount identities and attempts",
        "path": "verification/storage/two-drives/physical-mounts.json",
        "sha256": "025fdb44d925805a5466542f4d5908fc2e9ce05dc4a66cfe4ffe16e62f90996b"
      },
      {
        "approved": true,
        "label": "Per-device reservation receipts",
        "path": "verification/storage/two-drives/device-reservations.json",
        "sha256": "e00835d1ba010bbfd210348a3b614ca04fc402b3af0bbb87be43b33274cd8272"
      },
      {
        "approved": true,
        "label": "Mounted workers, historical readings and holds",
        "path": "verification/storage/two-drives/after.json",
        "sha256": "5aeaf442fee46db88fed9bbe67ce19a5b6818eb196bf6dbcc06de3599f95ba7f"
      },
      {
        "approved": true,
        "label": "Schedules, UIDs, archive and cleanup receipts",
        "path": "verification/storage/two-drives/service.json",
        "sha256": "9e2ac258c4c34b8d973fc8bdc1b4f65eba2d49d3fd95fbf6f7273702c1be351f"
      },
      {
        "approved": true,
        "label": "Handover instructions",
        "path": "jobs/storage.md",
        "sha256": "b101ab8b16a00dd16ed8c8fb7073dbdbd735bbaab3f7b54f551e132bc549b66a"
      },
      {
        "approved": true,
        "label": "Installer",
        "path": "jobs/systemd/handover-proof-storage.sh",
        "sha256": "6203a1cc9bec077f26ac1e56682d4dc84701907bc0b7c83b02eaadac184a34e8"
      }
    ],
    "items": [
      {
        "digest": "462c7186935fdfe3e43ef56453a186adca0510cf534ff81719f10c4f828ab1c1",
        "id": "20261209-092509-inventory-both-devices-before-the-spring-8a30b6f92155",
        "kind": "outer-job",
        "note": "python3 verification/storage/two-drives/inventory.py -> verification/storage/two-drives/before.json",
        "receiptPath": "verification/results/2026/12/09/20261209-092509-inventory-both-devices-before-the-spring-8a30b6f92155/result.json",
        "revision": "63ed35ad4e198d5731fde7d2eabff4b15cc37197",
        "status": "passed"
      },
      {
        "digest": "45ec78c20ce49a47646e993d8ab4d831ed1182ea9d371c15a264f6f66da6b8aa",
        "id": "20261209-092959-switch-the-spring-pilot-and-prove-its-wh-e27f3b44ad2e",
        "kind": "outer-job",
        "note": "python3 verification/storage/two-drives/migrate.py -> verification/storage/two-drives/migration.json",
        "receiptPath": "verification/results/2026/12/09/20261209-092959-switch-the-spring-pilot-and-prove-its-wh-e27f3b44ad2e/result.json",
        "revision": "f29bf4234fe5c6daa0b6a32b1294771aefc1bd49",
        "status": "passed"
      },
      {
        "digest": "a2c4223a6e1e1b3fd6d7f358f8d08a6cdd1fd849c498962d94e36c5939019014",
        "id": "20261209-093303-recover-the-original-spring-t05-4-key-on-5503bf64938f",
        "kind": "outer-job",
        "note": "python3 verification/storage/two-drives/spring.py",
        "receiptPath": "verification/results/2026/12/09/20261209-093303-recover-the-original-spring-t05-4-key-on-5503bf64938f/result.json",
        "revision": "f29bf4234fe5c6daa0b6a32b1294771aefc1bd49",
        "status": "failed"
      },
      {
        "digest": "848e6e116c4377ed3c7b28c8ab358116652a9bc629c0051510b96052c1dd763e",
        "id": "20261209-094005-hold-and-resume-the-ordinary-queue-for-e-0f9313ddbf2a",
        "kind": "outer-job",
        "note": "python3 verification/storage/two-drives/faults.py",
        "receiptPath": "verification/results/2026/12/09/20261209-094005-hold-and-resume-the-ordinary-queue-for-e-0f9313ddbf2a/result.json",
        "revision": "11dab2ef1d8831cbaedca81bd024de1e95ae8ee0",
        "status": "failed"
      },
      {
        "digest": "cb02b8b878b7b7429e9d276ec2418fa3daf40ee665e347f0b294df5d0b99a8cd",
        "id": "20261209-094540-recover-the-original-spring-t05-4-key-on",
        "kind": "outer-job",
        "note": "python3 verification/storage/two-drives/spring.py -> verification/storage/two-drives/spring.json",
        "receiptPath": "verification/results/2026/12/09/20261209-094540-recover-the-original-spring-t05-4-key-on/result.json",
        "revision": "db79d843d2c939ed0d68a43bc9403a53e0cf5dff",
        "status": "passed"
      },
      {
        "digest": "602742b57aebf9ef96f0eb5a62d28687f74fe1e1c80ccabbd61b2cdd7e31da77",
        "id": "20261209-094732-verify-mounted-pilot-timers-and-rehearse-08f572797d17",
        "kind": "outer-job",
        "note": "python3 verification/storage/two-drives/service.py",
        "receiptPath": "verification/results/2026/12/09/20261209-094732-verify-mounted-pilot-timers-and-rehearse-08f572797d17/result.json",
        "revision": "ecde50180365828d8ee8e056b44b47aa9f1021a2",
        "status": "failed"
      },
      {
        "digest": "a616e06bf9229c1568f55569018881f74a9f9d1a48c1942fc698578d9176da9b",
        "id": "20261209-094747-hold-and-resume-the-ordinary-queue-for-e",
        "kind": "outer-job",
        "note": "python3 verification/storage/two-drives/faults.py -> verification/storage/two-drives/faults.json",
        "receiptPath": "verification/results/2026/12/09/20261209-094747-hold-and-resume-the-ordinary-queue-for-e/result.json",
        "revision": "aef903413361ac4978513d434c9dcb9e1485b8b5",
        "status": "passed"
      },
      {
        "digest": "b9c1bd018d718d6283d439a9bf4d3cb9d0b3d35c69963a00fb1b5a375d5a9893",
        "id": "20261209-095332-account-for-the-mounted-spring-project-a-c22db379ea41",
        "kind": "outer-job",
        "note": "python3 verification/storage/two-drives/inventory.py after -> verification/storage/two-drives/after.json",
        "receiptPath": "verification/results/2026/12/09/20261209-095332-account-for-the-mounted-spring-project-a-c22db379ea41/result.json",
        "revision": "ed43449750cf9ba1620f21b86327e778e7cd3359",
        "status": "passed"
      },
      {
        "digest": "3e45ea82083e6d764cbd05ca11028984517bf01b63db43269fc71ed40107af7c",
        "id": "20261209-095347-verify-mounted-pilot-timers-and-rehearse",
        "kind": "outer-job",
        "note": "python3 verification/storage/two-drives/service.py -> verification/storage/two-drives/service.json",
        "receiptPath": "verification/results/2026/12/09/20261209-095347-verify-mounted-pilot-timers-and-rehearse/result.json",
        "revision": "ed43449750cf9ba1620f21b86327e778e7cd3359",
        "status": "passed"
      },
      {
        "digest": "708122434a85d03d75207b9c0e7cf7b79fdf6e9cfe9eaac828a95f879997a002",
        "id": "20261209-095619-verify-acls-and-hard-links-across-a-phys-05cceb202759",
        "kind": "outer-job",
        "note": "python3 verification/storage/two-drives/service.py permissions -> verification/storage/two-drives/permissions.json",
        "receiptPath": "verification/results/2026/12/09/20261209-095619-verify-acls-and-hard-links-across-a-phys-05cceb202759/result.json",
        "revision": "a4a4bf1a6fedcb504a25e2c63e8ca5d71009e7d1",
        "status": "passed"
      },
      {
        "digest": "2cd8c2e62b7e6d03b71bdc6f21072f5aeef039a9629c5d78e42a529659027a09",
        "id": "20261209-100255-check-the-actual-fstab-guard-without-exp-cd171d4cddef",
        "kind": "outer-job",
        "note": "python3 verification/storage/two-drives/faults.py physical",
        "receiptPath": "verification/results/2026/12/09/20261209-100255-check-the-actual-fstab-guard-without-exp-cd171d4cddef/result.json",
        "revision": "ec7588d030986a9ad8ed9d4af7f7cd8b86198721",
        "status": "failed"
      },
      {
        "digest": "db9421a2ee058cfbba3f6f90613e31aa40ee8808963cff356a53727d52e3d52f",
        "id": "20261209-100520-check-the-actual-fstab-guard-without-exp",
        "kind": "outer-job",
        "note": "python3 verification/storage/two-drives/faults.py physical",
        "receiptPath": "verification/results/2026/12/09/20261209-100520-check-the-actual-fstab-guard-without-exp/result.json",
        "revision": "326f37a2072abd9cca36197f0baa5d4b9cd19203",
        "status": "failed"
      },
      {
        "digest": "9ddb36b3a1bc5585c4c344f0657ab044586fa777e220b9fcc93505f0c7e39afc",
        "id": "20261209-100826-check-the-actual-fstab-guard-without-exp",
        "kind": "outer-job",
        "note": "python3 verification/storage/two-drives/faults.py physical -> verification/storage/two-drives/physical-mounts.json, verification/storage/two-drives/device-reservations.json",
        "receiptPath": "verification/results/2026/12/09/20261209-100826-check-the-actual-fstab-guard-without-exp/result.json",
        "revision": "4b524250ce92b10aca7fbd2160c5ffe5326dc559",
        "status": "passed"
      }
    ],
    "publicationState": "shareable-copy",
    "resultRevision": "qpynomvo",
    "scope": "llm-dlc/loops/in-the-loop-proof-storage-two-drives-brief.md",
    "sourceDefinitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
    "sourceRevision": 2,
    "status": "completed-with-caveats",
    "summary": "Spring Boot #51505 ran on the mounted ext4 data drive. The pilot finished bound to `/srv/in-the-loop/proof-data`. Ubuntu, the host Git/jj checkouts, runner state, storage journal, archived originals spool and retained workspace logs stayed on the OS disk. The mounted and fstab UUIDs both read `ec939b2e-3289-4f32-90ad-2db84899bffc`. The run started at `443c14e576ce` with the landed router correction `d069c68fee77` and hardening already merged. The real switches ran `f29bf4234fe5`, and the cold Spring proof ran `db79d843d2c9`."
  },
  "runs": [
    {
      "at": "2026-12-09T09:22:27Z",
      "attempt": 1,
      "attemptKind": "original",
      "baseRevision": "wsulwpwwmmyqxwpnvtqnvlvlvomrmzty",
      "briefRevision": 2,
      "causalOrder": [
        "2026-12-09T09:22:27Z",
        "run-d036f8cc98044f"
      ],
      "client": "codex",
      "definitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "effort": "max",
      "endedAt": "2026-12-09T10:28:21Z",
      "eventId": "run-d036f8cc98044f",
      "exitStatus": 0,
      "landedRevision": "qpynomvo",
      "model": "gpt-6.2-astra",
      "phase": "domain",
      "receipts": [
        "[WITHHELD:host-path]",
        "[WITHHELD:local-trace]",
        "[WITHHELD:local-trace]"
      ],
      "runId": "in-the-loop-proof-storage-two-drives",
      "session": "[WITHHELD:host-session]",
      "startedAt": "2026-12-09T09:22:27Z",
      "status": "established",
      "usage": {
        "source": "single-in-the-loop-proof-storage-two-drives/turns.jsonl",
        "unknownTurns": 0,
        "usd": 41.2903
      },
      "workspace": "foundation-domain-streams"
    }
  ],
  "runtimeBindings": [
    {
      "bindingPoint": "admission",
      "phase": "generate",
      "selectionRule": "disabled",
      "state": "inactive"
    },
    {
      "bindingPoint": "admission",
      "phase": "setup",
      "selectionRule": "disabled",
      "state": "inactive"
    },
    {
      "at": "2026-12-09T09:22:28Z",
      "attempt": 1,
      "baseRevision": "wsulwpwwmmyqxwpnvtqnvlvlvomrmzty",
      "bindingPoint": "phase-start",
      "causalOrder": [
        "2026-12-09T09:22:28Z",
        "bind-7d176b4ba218eb"
      ],
      "client": "codex",
      "definitionSha256": "33b7da09a5c0854b515a9e2bab35f295e6f98910ee681af29ce5c0f16bcccd10",
      "effort": "max",
      "eventId": "bind-7d176b4ba218eb",
      "handover": {
        "basis": "the usage of its last model call",
        "contextTokens": 57942,
        "did": "nothing",
        "session": "[WITHHELD:host-session]",
        "setting": "compact",
        "threshold": 450000,
        "why": "57,942 tokens of context, under the 450,000 of handoverCompactAt"
      },
      "hostAdmission": {
        "admitted": {
          "cycles": null,
          "memory": "20G"
        },
        "decision": "admitted",
        "requested": {
          "cycles": null,
          "memory": null
        }
      },
      "landedRevision": "qpynomvo",
      "launchReceipt": {
        "at": "2026-12-09T09:22:28Z",
        "client": null,
        "effort": "max",
        "file": "006-20261209T092228Z-1889775.given.json",
        "model": "gpt-6.2-astra",
        "path": "[WITHHELD:local-trace]",
        "workspace": null
      },
      "model": "gpt-6.2-astra",
      "phase": "domain",
      "providerModel": "gpt-6.2-astra",
      "requestedSession": "[WITHHELD:host-session]",
      "resolvedSession": {
        "availableOnHost": true,
        "bindingFile": "[WITHHELD:local-trace]",
        "client": "codex",
        "parent": {
          "client": "claude",
          "session": "[WITHHELD:host-session]"
        },
        "session": "[WITHHELD:host-session]",
        "threadOrConversationId": "[WITHHELD:host-session]"
      },
      "revision": 2,
      "run": "in-the-loop-proof-storage-two-drives",
      "selectionRule": "[WITHHELD:host-session]",
      "state": "completed",
      "workspace": "foundation-domain-streams"
    },
    {
      "bindingPoint": "phase-start",
      "client": "agy",
      "effort": "xhigh",
      "model": "gemini-4-neon",
      "phase": "review",
      "requestedSession": "previous",
      "selectionRule": "previous",
      "state": "deferred"
    }
  ],
  "schema": "durable-brief-delivery/v1"
}
```
</details>
<!-- durable-brief:delivery:end -->
