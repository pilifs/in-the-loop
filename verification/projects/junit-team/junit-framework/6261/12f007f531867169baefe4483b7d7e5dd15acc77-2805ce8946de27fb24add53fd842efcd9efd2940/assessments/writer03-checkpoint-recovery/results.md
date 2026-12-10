# JUnit #6261 · A creator requesting its own pending value

On parent `12f007f531867169baefe4483b7d7e5dd15acc77`, the creator’s nested `computeIfAbsent` waited on the unfinished task that the same thread was executing. On fix `2805ce8946de27fb24add53fd842efcd9efd2940`, the nested call threw `PreconditionViolationException` before it waited. The diagnostic identified the thread, namespace and key, and the same exception escaped the outer call. Neither fallback ran. A second thread could still wait for the first thread to publish the value and receive that exact object. The original JVM observed both directed return orders. [Published review](review.md) · [Caller observations](runs/20261208-181053-pr-junit-framework-6-review-e8fa692f/observations.json)

| Registered remaining defect | Parent observation | Fixed observation | Candidate |
| --- | --- | --- | --- |
| T6.7. A usable key throws a chosen exception from `toString()`. | Ordinary creation and lookup succeeded. The recursive compute waited on its own task. | Ordinary calls succeeded. Formatting the recursion diagnostic threw the key’s exception, which escaped both calls unchanged. | [RC-fea1677984](../../../../../../../review-candidates.md#rc-fea1677984) |
| T6.12. A creator calls `put(K, X)` on its own key. | The store already mapped K to X when the creator waited on the displaced task. | The put and outer compute threw the same precondition violation. A subsequent get returned X. | [RC-7648f054ed](../../../../../../../review-candidates.md#rc-7648f054ed) |
| T6.13. Two active creators each request the other’s key. | Each creator waited on the other’s unfinished task. | Both directed waits remained, and neither fallback ran. | [RC-d302482aec](../../../../../../../review-candidates.md#rc-d302482aec) |

The maintainer question is whether a rejected put should leave its replacement installed. The plan also preserves the two questions about what the schedule explorer can establish. The candidate register identifies each question separately. [Put semantics](../../../../../../../review-candidates.md#rc-e8af21bd4d) · [Self-wait coverage](../../../../../../../review-candidates.md#rc-af5280af52) · [Second-requester coverage](../../../../../../../review-candidates.md#rc-5f43e39821)

## First receipt and redelivery

The ordinary `project-publish` command reported this assessment twice from its normal collector view. It selected only the first attempt of `schedule-cover-1`, under registration revision 1. The successor’s 15 claims, domains, independent controls, falsifiers, role requirements and questions match that registration. All 13 finite claims matched on each revision. No new proof job was submitted. [Successor plan](plan.json) · [Original registration](../schedule-cover-1/plan-revisions/1.plan.json) · [Original grades](../schedule-cover-1/review-under-revision-1.json)

| Record | Identity |
| --- | --- |
| Historical registration at `e568ed1133eb9161a39d45a2aac6267186264858` | SHA-256 `9a1089e1097ec660370556acae5d79ac66ce4db752ea192c27a4d304c156fe2c` |
| Original job and execution attempt | `20261208-181053-pr-junit-framework-6-review-e8fa692f`, attempt `001.aa7bb8`, on `f4b726c123fcaa36498ec714fb12e3d6533206f6` |
| [Original collector receipt](../../../../../../../results/2026/12/08/20261208-181053-pr-junit-framework-6-review-e8fa692f/result.json) | SHA-256 `750b93a9578d7d368ab9fb8154ec7e088b36c024a7b8fec485875c26f46b8749` |
| [Delivered Markdown](review.md) | SHA-256 `9cb67618aca55421c1c00052571dbd380c3939dbbbf8f9e4be81a180d438b397` |
| [Delivered JSON](review.json) | SHA-256 `d750f392f6fc6d4a15169fddd7a395c103e473fecb8bcffdffd57786c17461cd` |

All 39 collected outputs matched the original paths under the case, byte counts and SHA-256s. The second delivery matched the first byte for byte across both review pages, the deployment record and all 39 outputs. The directory comparison also covered the 16 pre-existing input and assembly files. The disposable publisher recovered the receipt and preserved its delivered review when it refused a substituted receipt, a changed claim scope and a collector view predating publication. The watcher supplies the independent queue verdict after domain landing. [File manifest, grades and regression receipt](first-receipt-delivery.json)

## What the finite observations leave open

T6.8 asks about all registered single-actor schedules. T6.15 asks about all registered two-actor schedules, including a requester that actually waits and resumes. On both revisions the stock explorer stopped in run 0 at instruction 11 of `DirectMethodHandle$Holder.invokeSpecial`. Its call to `MethodHandle.linkToSpecial` had no registered effect. Each of the four side grades remains open. The optional controller-effect diagnostic has its own records. [T6.8 parent](runs/20261208-181053-pr-junit-framework-6-review-e8fa692f/schedule-cover/T6.8/parent/receipt.json) · [T6.8 fix](runs/20261208-181053-pr-junit-framework-6-review-e8fa692f/schedule-cover/T6.8/fix/receipt.json) · [T6.15 parent](runs/20261208-181053-pr-junit-framework-6-review-e8fa692f/schedule-cover/T6.15/parent/receipt.json) · [T6.15 fix](runs/20261208-181053-pr-junit-framework-6-review-e8fa692f/schedule-cover/T6.15/fix/receipt.json)

## Reused inputs

The case reused the `concurrency-transfer-10` setup for `t6-junit-6261`. Its input lock has SHA-256 `079be08ef99a7830188a49ccfe48578103e24d09663eaba392ce46ce48d12291`. The native tests passed 75 on the parent and 79 on the fix. The transplanted test class could not compile against the parent’s private composite key and ran zero tests. Compilation, observation and checking were admitted on Eclipse Adoptium JDK 25.0.5+8-LTS. The job used each side’s original engine, OpenTest4J 1.3.0 and the same side’s commons JAR in that order. The setup recorded manifest differences between builds of the two JUnit JARs and bound the engine class members separately. [Setup request](../../../../../../../setups/concurrency-transfer-10/request.json) · [Input lock](../../../../../../../setups/concurrency-transfer-10/input-lock.json) · [Setup record](../../../../../../../setups/concurrency-transfer-10/setup-record.json) · [Task receipt](../../../../../../../readiness/receipts/1a72b5b98efb6ae9ed827770d9b6693a2b4a57f0d5571018f35b096164268c3a.json) · [Ordered deployment](original-deployment.json)

The handoff, routing, schedule registration and both Java scenarios match the files at historical registration commit `e568ed1133eb9161a39d45a2aac6267186264858` and at the original job’s source commit. The public caller and debugger observer come from that same historical assessment. The successor reused their original measurements. The sealed round-1 assessment remains the record of the earlier queue refusal. [Historical caller](../schedule-cover-1/public/caller/PublicCaller.java) · [Historical observer](../schedule-cover-1/public/caller/PendingValueRequests.java) · [Schedule registration](schedule-cover.json) · [Setup handoff](handoff.json) · [Frozen routing](routing.json) · [Round-1 staged readback](../writer03-original-review/results.md)

## Staging inventory covers both recovery scripts

On the dedicated `writer03-two-pr-02` line, the first B order `99b639eea411dc7904c3f78808399835615ab226bd2f6d737cc4c837ab81ff26` verified the JUnit producer’s cut and held finalization for investigation of run `9177cd2de06e4597974bc48933bd824e`. The stock watcher dispatched the JUnit landing’s projections. Its `script-inventory` consumer completed event `85c9abc13c9948ef0a8af6c66ac858c941a48881e8cbcfa7a7ad66a9c4843abc` on its first try and returned the repair revision. The inventory grew from 298 to 300 scripts by adding the existing `recovery/readback.py` and `recovery/recover.py`. The Git comparison names only `verification/scripts.json` and `verification/scripts.md`. [Original staging interval](../writer03-original-review/staging/interval.json) · [Projection, checkpoint and gate receipts](staging-inventory-repair.json)

| Staging revision | Commit | Tree |
| --- | --- | --- |
| A, Pulsar landing and staging main | `9c8a67a403b44417da936e3c3db93d6ce9787933` | `975b3611675ef559cae2e85de1bef9d2ea410713` |
| B, JUnit landing | `f48f2e0caab94aa0a6d303f9d46f24860f9c35dd` | `50dd617e571f9095dec5133fb39c17e6bc18c508` |
| Inventory repair, direct child of B | `69c20ef2511f996eeb0f36d57e11fb77236d6eb1` | `b1dcb1cb03da39917afcf300ab30a535d4a18150` |

Both producer receipts were checked against their Git ancestors, session-bound commit digests and sealed manifests. The JUnit producer commit is `4255801ce0803842dd18169a97218c390b7c1967`, B’s second parent. B and the repair have the same recovered assessment tree, `7023b0877599ae562578157ca5dccb31f5491f06`. Its two review pages and all 39 original receipt members survived the repair. The staging checkpoint advanced `develop` from B to the repair under event `4427a1a1ef8bd05d4ca482f96a3eb57f5a2cb90bc36c825d40dd493425a291c1`. [Producer bindings and checkpoint digest](staging-inventory-repair.json)

A fresh checkout with private fixture state ran the full default suite on the repair. Run `acdd7d5e48234ee88291f638a165d03b` recorded a clean pass across 248 suite targets, with 3,895 tests executed and 25 skipped. All eight inventory tests passed. The tested jj snapshot was an empty child of the repair with the same tree at the start and end of the suite. The ordinary staging gate accepted that run for the repair commit. Its receipt has SHA-256 `fa5f89be9ef41605423d8c39b0661ae41ca148f2664a13e6ba1cb25424bfa8a4`. [Exact run, snapshot and covering gate](staging-inventory-repair.json)

## Stopping point

The successor published and redelivered the first review. The staging repair reached its checkpoint and covering gate. A final read found staging main and its annotated tag still at A, and the first B order and both of its delivery records intact. This reassessment made zero new staging releases. The watcher owns the independent queue checkpoint, and the parent owns any subsequent staging release decision.
