# Two-pair pilot · decision sheet 1

**Keep campaigns off.** This package can check evidence for review. It cannot select a parent, approve a grant, enroll a journal, send a message or authorize a landing. Use the [Q113 operator guide](../campaign_rehearsal/operator-guide.md) for the rehearsal procedure.

The [manifest](pilot-evidence-v1.json) pins the reviewed inputs to `4d7a12d621713d407b60c1e1db45afe6036fe56a`. For each component it lists the files, their combined build digest, the protocol and available earlier owner reports. Installed software versions and operator decisions are **unknown**. No real participants are selected. Run the [offline check](../campaign_pilot.py) from the checkout root with an explicit evaluation time in UTC seconds.

```sh
python3 -m factory.campaign_pilot build/orchestration/campaigns/campaign-pilot/incomplete.json --at 1798380000
```

Expect exit 1 and a reason for each missing source. Exit 0 means only that the supplied packet is internally consistent. See [evidence format and controls](evidence.md).

## The earlier recording

The pilot uses [Q149’s exact copy of the earlier Q113 recording](../campaign_evidence/records/the-return.json). It names no scenario, has four stand-ins and no Q112 version. [Q112](../../../../factory/campaign-admission.md) is now present in source. The [Q113 reader](../campaign_rehearsal/evidence.py) still has no Q112 file inventory. Earlier results cannot fill this gap.

At `7b1752cbba84` on develop, the rehearsal had replaced its recording. The pilot correctly refused the changed bytes, so its test could no longer confirm the four stand-ins. The Q149 copy matches the original at `4d7a12d62171` byte for byte and keeps the reviewed digest unchanged.

## Decide in order

Each row is a prerequisite for a future exercise. Stop at a missing or stale result. Until the final decision, keep every substitute in a disposable copy. The names in parentheses match the manifest.

| Owner and substitute at this pin | Required connection and observable check | Boundary on reversal |
| --- | --- | --- |
| ITL Work and CAM-01 (`registry`, `protection`). [Temporary journal](../campaign_fixture.py) with separate v1 declarations | Protect the real journal, enroll compatible readers and writers of the pinned event kinds together, and test rollback on a copy. Check journal and dispatch stop generations and the three protections at one cut. | Stop effects before changing registry readers. Preserve the event history, identities and reservations. |
| [Q119](../../../../factory/planning-selection.md) and [Q120](../../../../factory/planning-dispatch.md) (`selection`, `routes`). Invented intake, manager lookup and charter | Require the operator's exact member, copy, one parent Q, readiness claim and verified manager session. Reconcile legacy work, holds and every supported route. Q120's `Gate.parent` compares `frozen` to the page SHA-256. CAM-04 compares it to a commitment over the required map. Owners must bind both to one approved edition. | Disable new intake and retain the accepted mapping and Q. No reuse, fallback route or guessed parent. |
| [Pairs](../../../../factory/pairs.md#use-the-separately-installed-dispatcher), CAM-02 and Q150 (`software`, `preview`, `grant`). Trial operator, signer, clock and transport | Review exact ITL, operator, sender and reader builds. The current bundle lacks the campaign path. Require a compatible protected bundle at every seat, an incompatible-reader refusal, current manager tenure, grant sequence, limits and earliest end. | Stop offers and first reads. Retain every pending batch and read. Restore ordinary software only after reconciliation. |
| [Q145 and CAM-01](../../../../factory/campaigns.md#take-in-a-pair-that-has-done-ordinary-work), [Q146](../../../../factory/campaign-dispatch.md#commissioned-queue-and-local-integration-evidence) (`ordinary`, `delivery`, `review`, `release`). Fixture seats and simulated notices | Verify ordinary closures and both assignments before reservation. Link each owner read to the same item. Connect both reports to the current CAM-05 review, acceptance and next start. Prove unrelated delivery and explicit handback. | Keep both seats reserved until settlements, both closes and release. Stop on changed ownership. |
| [CAM-03](../../../../factory/campaigns.md#work-on-a-private-head), [CAM-04](../../../../factory/campaign-queue.md), [CAM-05](../../../../factory/campaign-integration.md) (`isolation`, `outcomes`, `pause`, `correction`). Fixture queue and private workspace | Connect the actual branch and queue to the full edition and named checks. Demonstrate private-only moves, pause between decision and effect, and fresh review after the line changes. Fence pending work and return on grant loss. | Keep the last passing head, trials, holds and unresolved effects. Invalidate the old freeze and checks. |
| Q147 and Q148 (`retention`, `restore`). [Test-only retention reader](../../../landing/prune_workspaces.py) and [writer backup](../../../landing/service/writer_recovery.py) | Demonstrate retention and cold restore of the same private head, workspaces, grants, vault, queue and writer attempts. The writer's ref inventory alone does not establish recovery of `refs/itl/campaign/v1/`. | Keep the prior backup and exact private refs. Do not prune or resume from an incomplete copy. |
| Session capture and Q112 (`capture`, `exclusion`, `combined`). Trial without capture and disposable writer | Verify the current trace manifest, bindings, redaction, withdrawals and custody across the merge and cold restore. [Session cuts](../../../../factory/session-commits.md) remain isolated. Prove every ordinary route excludes private work and the writer accepts just one reviewed combined return. | Settle the original attempt. Accepted history stays. |
| [Q113](../campaign_rehearsal/README.md), Q149 and test owner (`rehearsal`, `independent`, `suite`) | Run all eleven scenarios and the ordinary comparison on one integrated pin. Require independent record readback, including refusals and the actual writer receipts. Account for every omission and Filip's separate slower-suite decision. | Retain failed runs and prior decisions. Replace evidence when a build, base, check or scope changes. |

## Proposed exercise, still unselected

Select a new edition for one disposable example only. One pair renders a status in plain text, the other renders JSON. Require `plain`, `json` and `whole` at the exact combined revision. A third, ordinary pair independently changes the sample's default label from State to Status. The JSON field stays `state`. No production files or Lean work belong to this objective.

1. **Start observation.** Record one accepted parent, both teams' releases from ordinary work, four distinct owners, the private head, the manager and independent reviewer. Confirm the current protections and separate grant before offering anything. Verify both reads per pair. Proposed limits are six work messages, four closes, two exchanges, two starts per pair and zero discoveries.
2. **Interrupt once.** Lose a reply after recording an offer. Pause, retain reservations and reconcile the exact batch before resuming. Confirm no duplicate starts, branch moves or writer actions while paused. The unrelated ordinary delivery must still proceed.
3. **Change the base.** Confirm the ordinary landing. Require a new trial and a failing plain check only. After settling the obsolete return as refused or never sent, reopen only the original text pair's task. Obtain both fresh reports, private acceptance, whole checks, a new freeze and independent positive review.
4. **Finish once.** Confirm the writer record under both submission and parent, its exact base and candidate, zero integrity errors and ancestry. Check each contribution points to that one landing. Settle outstanding work, close both rounds, explicitly release both pairs and confirm ordinary ownership before retiring the integration workspace.

## Stop or reverse

Use the earliest outer stop or grant deadline, with no grace period. Recheck sooner if evidence expires. A pause, hold, revocation, changed ownership, failed protection or uncertain effect stops progress immediately. Keep the private head and the evidence. Never infer settlement from elapsed time or a moving line.

| Writer observation | Safe next decision |
| --- | --- |
| Before sending | Pause and have the writer confirm the attempt cannot still land. A settled refusal or confirmed never-sent result permits abandonment. |
| Reply uncertain or receipt names disagree | Reconcile the same submission, freeze, base and candidate under the writer locks. Do not resubmit as new, reopen, abandon or release. |
| Accepted, even after a lost reply | Preserve the receipt and history. Close against that receipt. Reversal requires a separately reviewed ordinary change. |

**Reserved for Filip.** Select the exact parent and readiness evidence, decide the integrated slower checks and any omissions, approve compatible installation, registration and recipient instructions separately, then decide the bounded pilot and its grant. A manager or owner change, renewal, continuation after expiry, an answer on Filip's behalf or delegation across sessions requires a new decision. No broader rollout, publication or Lean commission follows.

**Proposed recipient instruction, inactive.** Treat a notice as a pointer. Have the approved reader verify the campaign, parent edition, task, attempt, role, original session and current grant. The displayed instruction is the manager's scoped assignment. It carries no decision from Filip. Stop on ambiguity, expiry or a changed binding. Confirm receipt separately. A reread starts no work twice.
