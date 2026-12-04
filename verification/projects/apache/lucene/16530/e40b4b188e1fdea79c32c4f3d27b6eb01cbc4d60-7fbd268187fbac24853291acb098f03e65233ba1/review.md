# Proof Workflow review

Route directory copies through the destination wrapper's public output hook

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `e40b4b188e1f`.** The original JVM observation was `{"return": "[]|11|22"}`.

**Landed revision `7fbd268187fb`.** The original JVM observation was `{"return": "[x, y]|11|22"}`.

[Landed comparison](https://github.com/apache/lucene/compare/e40b4b188e1fdea79c32c4f3d27b6eb01cbc4d60...7fbd268187fbac24853291acb098f03e65233ba1) · [Submitted PR](https://github.com/apache/lucene/pull/16530) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent hook trace [], landed [x,y]. Both copies contain x=[11], y=[22].

Copy a→x then b→y

The wrapper owns per-file bookkeeping. The original forwarding path bypasses its createOutput override.

Falsifier — Bytes arrive but the landed hook misses a name, repeats one or sees the wrong order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d/change-plan/receipts/5aa5bad6a9c1d59ae9872e3f583e67c042dc711c7c01eaf65621e505641a2d70.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[]|11|22"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d/observations.json)
- **fix** · finite original JVM · matched. {"return": "[x, y]|11|22"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d/observations.json)

### Variation · q2

Parent [], landed [y,x]. Destination payloads on both remain x=[11], y=[22].

Reverse only the order of the two copy calls

Each call has a distinct destination and must consult the wrapper synchronously.

Falsifier — The trace stays [x,y] or names are attached to the wrong bytes.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d/change-plan/receipts/c03dcbe72edf5b3137c541dccfc7220bbfdea808a84d7f0ab033b4332a5ce293.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[]|11|22"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d/observations.json)
- **fix** · finite original JVM · matched. {"return": "[y, x]|11|22"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d/observations.json)

### Control · q3

Both log [x] and read back [11].

Create x directly with wrapper.createOutput and write byte 11

Direct output dispatch establishes the hook and independent reader work without copyFrom.

Falsifier — Missing hook or incorrect source-independent byte.

Independent control — Independent expected readback: Direct output dispatch establishes the hook and independent reader work without copyFrom.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d/change-plan/receipts/0f9f6e55729241415bb59df3edfaea3947252554c91a78fe86f0317a7b38e232.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[x]|11"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d/observations.json)
- **fix** · finite original JVM · matched. {"return": "[x]|11"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d/observations.json)

### Challenge · q4

Parent bypasses the hook and x reads [11]. Landed propagates E, records [x] and leaves the underlying directory empty. Source a still reads [11] on both.

Make the wrapper's createOutput throw a designated IOException E for the fresh x before allocation; call just copyFrom(a,x)

A wrapper veto must stop the file creation. listAll and source readback test cleanup separately from exception type.

Falsifier — The caller sees E but x exists, the original file changes, or the parent consults the hook.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d/change-plan/receipts/8302e248ee12620ba6da3e60777d901ce36741e1a2c758fa43e91b4de0aabce3.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "false|[]|[x]|11|11"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|[x]|[]|11"} [Evidence](runs/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d/observations.json)

### Formal obligation · general

Route directory copies through the destination wrapper's public output hook

All supported public inputs, configurations and operation histories at this entry.

TestFilterDirectory uses an in-memory copy, a recording wrapper and independent IndexInput. The migration notes also document the abstract method on Directory. Existence of the copied file alone would pass the old delegation path.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 43.9 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-lucene-16530-c9db178d](runs/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-lucene-16530-c9db178d` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-lucene-16530-c9db178d/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
