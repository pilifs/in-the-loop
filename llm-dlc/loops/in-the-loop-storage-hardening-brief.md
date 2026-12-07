---
queue.kind: product
queue.setup: none
---

# Hardening · Three storage replays on the current drive

Run this check after its parent capability has landed: [`in-the-loop-proof-storage-current-drive`][storage] (storage on the current drive). Replay three PRs whose proof outcomes are already known. The most informative result is whether the **second attempt** can use what the first left behind.

Split by the user (2026-12-07), and named as a hardening brief, from `in-the-loop-storage-and-merge-intake-fast-follow.md`. Its other half, the merge-intake replay, is `in-the-loop-merge-intake-hardening-brief.md` and runs after the continuous merged-PR verification brief.

| Run | Entry point | Ownership |
| --- | --- | --- |
| After storage on the current drive | Run the three registered callers through the ordinary job runner and its landed storage router. | The parent owns all three replays. Use ordinary jobs for overlap and retries. No case forks or separate setup/planning round. |

The parent brief ran on Fable high, `2dca147d`. Record the actual product revision used for this run. The proof comparisons below have their own upstream pins. [Storage brief][storage] · [Proof Workflow][workflow]

## Three storage replays

Use a disposable namespace on the existing disk, the machine's configured data root and real job receipts. Start from the original caller, classpath order, revision pair and JDK in each linked review. The proofs are small in scope. Reusing their prepared artifacts keeps this a test of the storage machinery even when a cold upstream build would be expensive.

| Case | Known proof outcome | What the live run must demonstrate |
| --- | --- | --- |
| **S1 · Concurrent readers.** [Apache Commons Lang #1635](https://github.com/apache/commons-lang/pull/1635) | For the three registered precision selectors, `NumberUtils.createNumber` returns the required `BigDecimal` on the fix. Selector 0 refutes the parent. The separate preservation caller passes on both revisions. [Original review][lang] | Start the precision and preservation jobs together on the same pinned JARs. Show a real interval of overlap, one immutable input allocation per eligible key, and distinct writable work and temporary directories. Each job must produce a separately attributable receipt that a fresh reader can resolve. |
| **S2 · Recovery by key.** [Apache Commons Numbers #225](https://github.com/apache/commons-numbers/pull/225) | For all eight `k = 55…62`, `DD.ofSum(-1.0, 2^-k).longValue()` gave −1 on the parent and 0 on the fix. The strict result was parent refuted, fix established. [Original review][numbers] | Archive the pilot allocation using configured private storage and record successful digest verification. From a fresh workspace and empty pilot cache, restore by logical key with the producer's paths unavailable. Verify the ordered artifact hashes, then rerun the caller offline. Reconcile all eight outputs and the strict conclusions with the baseline. |
| **S3 · Interrupted attempt and cleanup.** [Guava #8921](https://github.com/google/guava/pull/8921) | On Temurin 17.0.10+7, `Throwables.getRootCause` returned the independently retained terminal object through 0–8 wrappers on both revisions. The fix has a strict proof. The parent stopped at bootstrap class lookup. The review also retains an earlier failed preparation. [Original review][guava] | Interrupt one disposable attempt after allocation, let the ordinary retry finish, and resolve both records independently. During an active lease, request a cleanup plan and verify the live allocation stays protected. After release, quarantine a pilot allocation and undo by ID. Verify the digest and verdicts after undo. Preserve the failed-attempt record and any still-open parent obligation. |

Run the operator's project-usage query before and after each exercise. Record shared and exclusive allocation, actual blocks reclaimed, and the keys and attempts that explain the difference. Moving an allocation into same-filesystem recycle frees zero payload blocks. Leave the production cleanup timer in report-only mode. If a dependency such as remote archive verification fails, retain the first failure and score that exercise as blocked until a separate retry demonstrates recovery.

## Stopping point

Publish one short report.

- **Storage passes at 3/3 demonstrated exercises.** Link fresh attempts, storage receipts, project-usage snapshots and proof results. Show any disagreement with the historical baseline and whether it came from changed inputs, the checker or storage.
- Separate newly executed work from reused evidence, and first-pass outcomes from repairs. Keep a missing proof or failed machinery check visible in the final tally.

[storage]: https://github.com/pilifs/in-the-loop/blob/574ba9cd8bbb89b4d755ab51246877a35a29daeb/llm-dlc/loops/in-the-loop-proof-storage-current-drive-brief.md
[workflow]: https://github.com/pilifs/in-the-loop/blob/574ba9cd8bbb89b4d755ab51246877a35a29daeb/llm-dlc/project-proof.md
[lang]: https://github.com/pilifs/in-the-loop/blob/574ba9cd8bbb89b4d755ab51246877a35a29daeb/verification/projects/apache/commons-lang/1635/1dd7cb14c233140a8e76ba5441b6360a239a98dc-5904c573ffacaa5d8836ffc2b346f400c8901ed1/review.md
[numbers]: https://github.com/pilifs/in-the-loop/blob/574ba9cd8bbb89b4d755ab51246877a35a29daeb/verification/projects/apache/commons-numbers/225/b839749b5cbba8960925774ad5574e4fea3ce75b-1e98cfad5931f9a024d9ad34e1a2face9c43146c/review.md
[guava]: https://github.com/pilifs/in-the-loop/blob/574ba9cd8bbb89b4d755ab51246877a35a29daeb/verification/projects/google/guava/8921/0934bda08fa75a2d3bfb30ba721904b436dd82d3-9d7e29c251d8ad9ae0401a5b21f795409661c99c/review.md
