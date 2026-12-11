# Proof Workflow review

Reject an invalid source slice before changing the accumulated bytes.

**Primary intent — the change was observed as predicted, on the parent and on the merge.** qualify the checker candidate violation independently

| Subject | Registered method |
|---|---|
| documentation | pinned-source |
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Setup conditions**

- `landed-tests`: an unreleased input is a reconstruction: jackson-bom at 204a5f43292d (3.3.0-SNAPSHOT), rebuilt from the input's own repository at the revision chosen by the rule (the last commit of the input's own repository, on the branch named, at or before the commit time of the case's fix, whose root POM states the version the case asks for), and laid as the tree 0dc36e0de6b1 (receipt dab9ccad2008). [Setup receipt](../../../../../readiness/receipts/a610eaca6311d4996f73fea41c3485317bd6274eba4bbacd5c37cb1a634da508.json)

**Plan in force: revision 2** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`proof-line-10c6853f62e1dd5ce5`), 2026-12-11T10:04:31Z: Bind the prepared classpaths and register preservation of any single prefix byte under a rejected overlong write. Why: The eight registered histories observe fixed byte strings. A separate strict predicate tests the same public failure with a symbolic prefix, with independent JVM readbacks and the valid offset control. Changes: check, environment, observation, question. [Record](plan-revisions/1.json)
- Revision 2, by the domain phase (`proof-line-10c6853f62e1dd5ce5`), 2026-12-11T10:04:46Z: Record the resolved launch order and bind the prefix predicate through the strict route. Why: The deployment selector applies to finite caller rows. The separate checker reads the pins classpath directly. Both orders come from the root-module runtime receipt. Changes: check, observation. [Record](plan-revisions/2.json)

**Parent `8059e7453b3b`.** The original JVM observation was `{"return": "bounds/2/Ab"}`.

**Landed revision `7dafcba852a8`.** The original JVM observation was `{"return": "bounds/1/A"}`.

[Landed comparison](https://github.com/fasterxml/jackson-core/compare/8059e7453b3bb578ac48d3ea7e20d786fce2294e...7dafcba852a8d331cb9dc51dd644a05189fb06da) · [Submitted PR](https://github.com/fasterxml/jackson-core/pull/1772) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

bounds/2/Ab → bounds/1/A

Call write(src, 0, 3).

The source has two bytes. The first block has one free slot. The parent copies b there before the next copy fails. The landed contract requires rejection before appending anything.

Falsifier — Any parent readback other than bounds/2/Ab or landed readback other than bounds/1/A.

Alternative implementation — Validate each chunk only when it is copied.

Distinguishing public observation — Read the designated call outcome, size and full ordered content as specified in the public scenario. Expected bounds/2/Ab → bounds/1/A.

Independent control — Q3. Call write(src, 1, 1).

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "bounds/2/Ab"} [Evidence](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds/1/A"} [Evidence](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/observations.json)

### Variation · q2

bounds/2/Ac → bounds/1/A

Reverse only the source order to cb and repeat Q1.

The first source byte is now c. Rejection of the whole slice must be independent of byte values.

Falsifier — Any parent readback other than bounds/2/Ac or landed readback other than bounds/1/A.

Alternative implementation — Append the first available source byte before rejecting the rest.

Distinguishing public observation — Read the designated call outcome, size and full ordered content as specified in the public scenario. Expected bounds/2/Ac → bounds/1/A.

Independent control — Q3. Call write(src, 1, 1).

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "bounds/2/Ac"} [Evidence](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds/1/A"} [Evidence](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/observations.json)

### Control · q3

ok/2/Ac → ok/2/Ac

Call write(src, 1, 1).

The half-open slice selects only c and fits the last free slot.

Falsifier — Any parent readback other than ok/2/Ac or landed readback other than ok/2/Ac.

Alternative implementation — Ignore the offset and append b.

Distinguishing public observation — Read the designated call outcome, size and full ordered content as specified in the public scenario. Expected ok/2/Ac → ok/2/Ac.

Independent control — Q4. Call the whole-array overload write(src).

Remaining central question — Does rejection of an invalid cross-block slice preserve previously written content (Q1)?

Independent control — q4

- **parent** · finite original JVM · matched. {"return": "ok/2/Ac"} [Evidence](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/observations.json)
- **fix** · finite original JVM · matched. {"return": "ok/2/Ac"} [Evidence](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/observations.json)

### Control · q4

ok/3/Abc → ok/3/Abc

Call the whole-array overload write(src).

Writing the entire array must append b then c across the block boundary.

Falsifier — Any parent readback other than ok/3/Abc or landed readback other than ok/3/Abc.

Alternative implementation — Drop the first byte in the new block.

Distinguishing public observation — Read the designated call outcome, size and full ordered content as specified in the public scenario. Expected ok/3/Abc → ok/3/Abc.

Independent control — Q3. Call write(src, 1, 1).

Remaining central question — Does rejection of an invalid cross-block slice preserve previously written content (Q1)?

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "ok/3/Abc"} [Evidence](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/observations.json)
- **fix** · finite original JVM · matched. {"return": "ok/3/Abc"} [Evidence](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/observations.json)

### Challenge · q5

bounds/3/AbZ → bounds/2/AZ

Repeat Q1. After catching the exception, call write(int) with ASCII Z before readback.

A usable builder appends Z immediately after the content retained at failure.

Falsifier — Any parent readback other than bounds/3/AbZ or landed readback other than bounds/2/AZ.

Alternative implementation — Clear the preexisting prefix or leave the cursor past a byte of rejected data.

Distinguishing public observation — Read the designated call outcome, size and full ordered content as specified in the public scenario. Expected bounds/3/AbZ → bounds/2/AZ.

Independent control — Q3. Call write(src, 1, 1).

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "bounds/3/AbZ"} [Evidence](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds/2/AZ"} [Evidence](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/observations.json)

### Challenge · q6

ok/1/A → bounds/1/A

Call write(src, 0, -1).

Negative length names no slice. The parent skips the copy and exits. The landed method documents a bounds exception.

Falsifier — Any parent readback other than ok/1/A or landed readback other than bounds/1/A.

Alternative implementation — Treat every nonpositive length as a successful empty write.

Distinguishing public observation — Read the designated call outcome, size and full ordered content as specified in the public scenario. Expected ok/1/A → bounds/1/A.

Independent control — Q3. Call write(src, 1, 1).

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "ok/1/A"} [Evidence](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds/1/A"} [Evidence](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/observations.json)

### Challenge · q7

ok/1/A → bounds/1/A

Call write(src, 3, 0).

An empty slice may start at the exclusive end (2), but 3 lies beyond it.

Falsifier — Any parent readback other than ok/1/A or landed readback other than bounds/1/A.

Alternative implementation — Short-circuit zero length without validating the offset.

Distinguishing public observation — Read the designated call outcome, size and full ordered content as specified in the public scenario. Expected ok/1/A → bounds/1/A.

Independent control — Q3. Call write(src, 1, 1).

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "ok/1/A"} [Evidence](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds/1/A"} [Evidence](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/observations.json)

### Control · q8

ok/1/A → ok/1/A

Call write(src, 2, 0).

The empty slice at the exclusive end is valid and preserves the prefix.

Falsifier — Any parent readback other than ok/1/A or landed readback other than ok/1/A.

Alternative implementation — Reject all offsets equal to the source length.

Distinguishing public observation — Read the designated call outcome, size and full ordered content as specified in the public scenario. Expected ok/1/A → ok/1/A.

Independent control — Q3. Call write(src, 1, 1).

Remaining central question — Does rejection of an invalid cross-block slice preserve previously written content (Q1)?

Independent control — q3

- **parent** · finite original JVM · matched. {"return": "ok/1/A"} [Evidence](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/observations.json)
- **fix** · finite original JVM · matched. {"return": "ok/1/A"} [Evidence](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/observations.json)

### Challenge · overlong-preserves-any-prefix-byte

An overlong slice throws a bounds exception and leaves size one with exactly the original prefix byte. The parent violates this property and the landed change establishes it.

Fresh ByteArrayBuilder(2), one prefix byte supplied by write(int), 0 through 255 inclusive, source bc, write(src, 0, 3).

The first block has one free byte. Chunkwise copying can fill it before the invalid source range is detected. Whole-slice validation rejects before touching it.

Falsifier — Any normal return, other exception, changed size or changed full content on the landed revision, or retention of exactly the original prefix on the parent.

Alternative implementation — Validate after copying the first byte or reset the builder after a failed copy.

Distinguishing public observation — Compare the exception family, size, array length and saved byte for each permitted prefix. Independent JVM samples use 0, 65, 128 and 255.

Independent control — Q3 appends only the selected byte to the prefix and returns normally on both revisions.

Independent control — q3

- **parent** · finite original JVM · refuted by original JVM. 4 direct predicate readbacks. Violating input(s) 0, 65, 128, 255. The strict checker remains open at `qualify the checker candidate violation independently`. [Evidence](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/native-parent.json)
- **fix** · finite original JVM · matched on every replayed input. 4 direct predicate readbacks. The strict checker remains open at `the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-static-method:jdk.internal.util.Preconditions.outOfBoundsCheckFromIndexSize(Ljava/util/function/BiFunction;III)Ljava/lang/RuntimeException;@jdk-21.0.13 (jdk.internal.util.Preconditions.outOfBoundsCheckFromIndexSize(java.util.function.BiFunction, int, int, int) at jdk.internal.util.Preconditions.checkFromIndexSize:397). It has no approximation under --gaps assume, since its value could only be made up: only a contract closes it (--gaps advised)`. [Evidence](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/native-fix.json)

## Preservation and coverage

Registered controls include q3, q4, q8.

The finite observations recorded 0 unexpected differences.

Direct JVM counterexamples refuted the proposed property overlong-preserves-any-prefix-byte.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 143.7 minutes after submission.

[`20261211-074556-pr-jackson-core-1772-review-21d976b9` job specification](../../../../../jobs/2026/12/11/20261211-074556-pr-jackson-core-1772-review-21d976b9.json)

[Execution record and original classpath](runs/20261211-074556-pr-jackson-core-1772-review-21d976b9/execution.json)

Use verification/setups/pr-jackson-core-1775-0c856beed399/setup-record.json for snapshot-parent preparation precedent. No matching runtime receipt identified.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
