# Proof Workflow review

Check occurrence totals after iterator removal in both backed-view orders, and whether a primed reader notices each writer. Inspect the attached test classifier separately when its original archives are identified.

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `Q6` · On both revisions a second occurrence iterator removes one of three copies of "k". With size() and getCount("k") both 2, the primed reader.next() returns "k". The same read after direct remove("k", 1) throws ConcurrentModificationException at the same 2/2 state (Q5). Both revisions returned `k/2/2/k`. [Claim](#remaining-defect--q6) · [Evidence](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/observations.json) · candidate [`RC-1ffbfb12a7`](../../../../../../../review-candidates.md#rc-1ffbfb12a7)

## Finite original-JVM domains

**Q1** · `order >= 0 && order <= 1`

- Parent — 2 selectors observed. The property on the complete guard was False. [JVM receipt](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/observations.json)
- Fix — 2 selectors observed. The property on the complete guard was True. [JVM receipt](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/observations.json)

**Primary intent — `Q1`: the change was observed as predicted, on the parent and on the merge; `Q7`: open on both revisions.** A size-only implementation can satisfy the volume checks. Q4 additionally demands invalidation of a reader with a buffered duplicate.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| published-test-tooling | artifact-check |

[Pinned source and consumers](routing.json)

**Withheld at admission**

- `Q7` · compile: the requested task has no passed readiness receipt: the plan names `attached-test-jar`, and the setup has no passed task of that name and records no mapping for it (its tasks: `landed-tests` at `tests-run`). Add the task, map it to one that meets the role (`jobs/setup.py map`), or revise the plan to name the task that was prepared (`project_plan.py revise`). [Admission decision](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/execution.json)
- `Q8` · compile: the requested task has no passed readiness receipt: the plan names `attached-test-jar`, and the setup has no passed task of that name and records no mapping for it (its tasks: `landed-tests` at `tests-run`). Add the task, map it to one that meets the role (`jobs/setup.py map`), or revise the plan to name the task that was prepared (`project_plan.py revise`). [Admission decision](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/execution.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`pr-commons-collect-701-3c0a3c64defd-brief`), 2026-12-10T05:19:11Z: Bind Q1 through Q6 to the separately compiled caller and original provider class members. Register both view-order selectors with their Q3 control and state the Q6 reader call beside Q5. Why: The generated plan fixed the predictions and histories. The two compiles and the per-pin inventory checks now identify the exact bytes on which the first job must observe them. Changes: check, control, prediction, question. [Record](plan-revisions/1.json)

**Parent `a70ffd614602`.** Observed all 2 selectors on the registered deployment.

**Landed revision `e218502f9f82`.** Observed all 2 selectors on the registered deployment.

[Landed comparison](https://github.com/apache/commons-collections/compare/a70ffd614602fa07d2429d76f77abcd1816d0be9...e218502f9f82237404bbce8e8ba5f81ffb467198) · [Submitted PR](https://github.com/apache/commons-collections/pull/701) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · Q1

Removing red through the unique view, then blue through the entry view, leaves the exact surviving occurrences at both checkpoints. The parent lacks size and array consistency.

Add red × 3 then blue × 2 to HashMultiSet. Remove the named groups in red, blue order, using uniqueSet then entrySet. Read size, red count, blue count, isEmpty and the whole toArray after each removal.

The backed views remove one group. The independent occurrence ledger goes from (3,2) to (0,2) to (0,0). Size is the sum and the array enumerates each occurrence.

Falsifier — Either fix snapshot differs, or the parent already has the two consistent snapshots. Other values also refute the exact side prediction.

Alternative implementation — Delete the key but forget the cached total, or charge one occurrence per removed key.

Distinguishing public observation — Read both complete ordered snapshots. After the first removal exactly two blue elements remain, and the final array must be empty.

Independent control — On a fresh identically seeded multiset call remove("red",3) then remove("blue",2). Read the same two snapshots on each revision (Q3).

Independent control — Q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/change-plan/receipts/3174474bfe796423c996600410587ac082ffcd42002bc4bde99ecdc48fd81bf2.json) · [Change plan](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/change-plan/result.json)

- **parent** · complete finite original JVM · matched. [Evidence](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/observations.json)
- **fix** · complete finite original JVM · matched. [Evidence](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/observations.json)

### Variation · Q2

The same accounting holds when the two view types exchange places. The parent lacks it in this order too.

Repeat Q1 changing only the view order to entrySet then uniqueSet. Keep the receiver, red then blue targets, multiplicities, and readback points fixed.

The two backed views expose the same groups with the same multiplicities.

Falsifier — A correct final state with a stale intermediate total, any other fix tuple, or a parent tuple different from the registered one.

Alternative implementation — Repair only the unique-key iterator, letting its companion delete the entry without updating the total.

Distinguishing public observation — Removing red via entrySet must already give size 2 and [blue, blue] before uniqueSet removes blue. Read the final snapshot as well.

Independent control — On a fresh identically seeded multiset call remove("red",3) then remove("blue",2). Read the same two snapshots on each revision (Q3).

Independent control — Q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/change-plan/receipts/be71dcd18e03ab0937bb24e564e09dad6c2e5204826f2496468cfc3bc55a9011.json) · [Change plan](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "5/0/2/false/[blue, blue, null, null, null] -> 5/0/0/true/[null, null, null, null, null]"} [Evidence](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/observations.json)
- **fix** · finite original JVM · matched. {"return": "2/0/2/false/[blue, blue] -> 0/0/0/true/[]"} [Evidence](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/observations.json)

### Control · Q3

Explicit removal through the owner gives both consistent snapshots on each revision.

Use the Q1 seed. Call remove("red",3), snapshot, remove("blue",2), snapshot.

The two counts were inserted by the caller. The count-removal API removes up to the requested multiplicity.

Falsifier — Either revision produces a snapshot other than the predicted survivor then empty state.

Alternative implementation — Treat a counted direct removal as a single removal or clear the other key.

Distinguishing public observation — Read both counts, total, emptiness and the entire array at each checkpoint.

Independent control — Q5 primes one reader on k × 3 and removes one k through the owner. Both sides must report size and count 2 and reject the reader's next().

Remaining central question — Does the iterator removal path agree with the direct counted-removal history at both checkpoints?

Independent control — Q5

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/change-plan/receipts/9307e959db04186cc2ceaef43fdd6ea49cf5de39563a7537096faa70025f4591.json) · [Change plan](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "2/0/2/false/[blue, blue] -> 0/0/0/true/[]"} [Evidence](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/observations.json)
- **fix** · finite original JVM · matched. {"return": "2/0/2/false/[blue, blue] -> 0/0/0/true/[]"} [Evidence](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/observations.json)

### Challenge · Q4

A primed occurrence iterator detects entry-view removal on its next read. The parent can return a buffered copy of the deleted element.

Seed k × 3. Advance an ordinary reader once. A fresh entrySet iterator advances and removes k. Read size and getCount(k), then call reader.next().

MultiSet.iterator() documents fail-fast traversal. A second buffered occurrence distinguishes the multiset's own modification tracking from backing-map detection.

Falsifier — The landed reader returns k after removal, either state differs, or the parent already rejects the primed read.

Alternative implementation — Repair size and the occurrence array but leave the saved occurrence iterator's modification version unchanged.

Distinguishing public observation — Read the first k, total, count, then the returned value or the exact exception type from the old reader.

Independent control — Q5 primes one reader on k × 3 and removes one k through the owner. Both sides must report size and count 2 and reject the reader's next().

Independent control — Q5

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/change-plan/receipts/dc5649f26f7e67b7a96514baecdf5d0d0ae496aa95305c27cff1ced0fb1a0ad5.json) · [Change plan](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "k/3/0/k"} [Evidence](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/observations.json)
- **fix** · finite original JVM · matched. {"return": "k/0/0/java.util.ConcurrentModificationException"} [Evidence](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/observations.json)

### Control · Q5

A direct one-copy decrement invalidates a previously primed occurrence reader on both revisions.

Seed k × 3 and prime reader.next(). Call owner.remove("k",1), read size and count, then reader.next().

The documented fail-fast reader and the counted-removal API jointly predict rejection with two occurrences left. The pinned testMultiSetIteratorFail also exercises owner removal.

Falsifier — A returned k, a different exception, or state other than 2/2 on either side.

Alternative implementation — Invalidate only when the backing key disappears.

Distinguishing public observation — Keep the key present with count 2 and read the exact exception from the pre-existing reader.

Independent control — Q3 removes three red and two blue occurrences directly on a separate receiver and checks the exact surviving and empty snapshots on both pins.

Remaining central question — Does every writer that changes multiplicity invalidate an already primed, distinct reader?

Independent control — Q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/change-plan/receipts/59b5f8f1f354c327e560ed64c6d280cde5c50a752d98f63e4cc573f5e10886e6.json) · [Change plan](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "k/2/2/java.util.ConcurrentModificationException"} [Evidence](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/observations.json)
- **fix** · finite original JVM · matched. {"return": "k/2/2/java.util.ConcurrentModificationException"} [Evidence](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/observations.json)

### Remaining defect · Q6

On both revisions a second occurrence iterator removes one of three copies of "k". With size() and getCount("k") both 2, the primed reader.next() returns "k". The same read after direct remove("k", 1) throws ConcurrentModificationException at the same 2/2 state (Q5).

Repeat Q5, using a separate ordinary iterator's next() and remove() as the one-copy writer. Both iterators are used on the same thread.

MultiSet.iterator() promises fail-fast traversal. The direct decrement in Q5 leaves the identical owner state. In the pinned occurrence writer, decrementing the count and total leaves the saved modification version intact.

Falsifier — Either reader rejects the stale read, or the two histories do not leave the same 2/2 owner state.

Alternative implementation — All supported one-copy removals update the version watched by other occurrence iterators.

Distinguishing public observation — Read the reader's first k, then size and count 2, then whether its next returns k or throws ConcurrentModificationException.

Independent control — Q5 primes one reader on k × 3 and removes one k through the owner. Both sides must report size and count 2 and reject the reader's next().

Independent control — Q5

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/change-plan/receipts/d4d1888e647f92ffe49296b401a177a5fd83200cd829e9f45e6a8bcd31a2ba46.json) · [Change plan](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "k/2/2/k"} [Evidence](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/observations.json)
- **fix** · finite original JVM · matched. {"return": "k/2/2/k"} [Evidence](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/observations.json)

### Intent · Q7

An attached test archive exposes the new view-removal regression to a downstream test inventory reader only on the landed side.

Open the original tests classifier on each pin. In its AbstractMultiSetTest.class read the declared package-private, nonstatic, zero-argument void method testMultiSetViewIteratorRemoveKeepsSizeConsistent and its Jupiter Test annotation.

The root POM binds test-jar. The source adds that annotated method to the common test superclass only on the fix.

Falsifier — A missing archive or unreadable member withholds the result. Any parent declaration of the named zero-argument void method refutes absence. Missing or incorrect signature, visibility, instance status or Jupiter marker on the fix refutes the landed prediction.

Alternative implementation — Publish the old test class under the unchanged member name, or omit the Jupiter annotation.

Distinguishing public observation — Require an identifiable, readable class member on both sides. Report absent only for a missing method in that member; report annotated only for a matching signature and runtime-visible marker.

Independent control — Read the pre-existing Jupiter testMultiSetIteratorRemoveProtectsInvariants() in the very same original classifier (Q8).

Independent control — Q8

- **parent** · open · withheld at admission. compile: the requested task has no passed readiness receipt: the plan names `attached-test-jar`, and the setup has no passed task of that name and records no mapping for it (its tasks: `landed-tests` at `tests-run`). Add the task, map it to one that meets the role (`jobs/setup.py map`), or revise the plan to name the task that was prepared (`project_plan.py revise`) [Admission decision](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/execution.json)
- **fix** · open · withheld at admission. compile: the requested task has no passed readiness receipt: the plan names `attached-test-jar`, and the setup has no passed task of that name and records no mapping for it (its tasks: `landed-tests` at `tests-run`). Add the task, map it to one that meets the role (`jobs/setup.py map`), or revise the plan to name the task that was prepared (`project_plan.py revise`) [Admission decision](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/execution.json)

### Control · Q8

The pre-existing occurrence-removal regression remains available in the attached test class on both pins.

Read testMultiSetIteratorRemoveProtectsInvariants() from the same archive member and check its declaration and Jupiter Test annotation.

Both pinned superclass sources already declare this package-private instance test.

Falsifier — The original class member is readable but either declaration has the wrong signature, access, instance status or Jupiter annotation, or the two marker results were not read independently.

Alternative implementation — Lose the existing regression while shipping a newly compiled superclass.

Distinguishing public observation — Read both named declarations and their annotations. Return protects=annotated/fail=annotated only when both match, preserving an independent result for the sentinel.

Independent control — In each original member also resolve the unchanged testMultiSetIteratorFail()V with its Jupiter annotation as a second positive sentinel.

Remaining central question — Does the classifier contain the new annotated regression as well, and what would an actual downstream Jupiter run execute?

Independent control — Q8

- **parent** · open · withheld at admission. compile: the requested task has no passed readiness receipt: the plan names `attached-test-jar`, and the setup has no passed task of that name and records no mapping for it (its tasks: `landed-tests` at `tests-run`). Add the task, map it to one that meets the role (`jobs/setup.py map`), or revise the plan to name the task that was prepared (`project_plan.py revise`) [Admission decision](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/execution.json)
- **fix** · open · withheld at admission. compile: the requested task has no passed readiness receipt: the plan names `attached-test-jar`, and the setup has no passed task of that name and records no mapping for it (its tasks: `landed-tests` at `tests-run`). Add the task, map it to one that meets the role (`jobs/setup.py map`), or revise the plan to name the task that was prepared (`project_plan.py revise`) [Admission decision](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/execution.json)

## Preservation and coverage

Registered controls include Q3, Q5, Q8.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 52.1 minutes after submission.

[`20261210-043223-pr-commons-collect-7-review-a8c4c210` job specification](../../../../../../../jobs/2026/12/10/20261210-043223-pr-commons-collect-7-review-a8c4c210.json)

Attempt `20261210-043223-pr-commons-collect-7-review-98dc3401` ran no JVM history again: its observations are those of `20261210-043223-pr-commons-collect-7-review-a8c4c210`, taken by digest under the same measurement key (`9308199c7b6b`).

[Change-plan attempt 20261210-043223-pr-commons-collect-7-review-98dc3401](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/change-plan/result.json)

[`20261210-043223-pr-commons-collect-7-review-98dc3401` job specification](../../../../../../../jobs/2026/12/10/20261210-043223-pr-commons-collect-7-review-98dc3401.json)

[Execution record and original classpath](runs/20261210-043223-pr-commons-collect-7-review-98dc3401/execution.json)

The family setup supplies the exact two product JARs and Codec order. The earlier-work lookup names no same-pair review or shared fixture. The unrelated #692 count/size fixture and #731 classifier setup provide procedural precedents only.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
