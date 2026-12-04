# Proof Workflow review

Defer the legacy stack-trace lookup until its public API is used

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `0934bda08fa7`.** The original JVM observation was `{"return": "root=true@1|lazy=false@0"}`.

**Landed revision `9d7e29c251d8`.** The original JVM observation was `{"return": "root=true@0|lazy=false@1"}`.

[Landed comparison](https://github.com/google/guava/compare/0934bda08fa75a2d3bfb30ba721904b436dd82d3...9d7e29c251d8ad9ae0401a5b21f795409661c99c) · [Submitted PR](https://github.com/google/guava/pull/8921) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both return R by identity then false. Parent lookup counts per call are [1,0]. Landed counts are [0,1].

Call G then L, without prior initialization On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader.

On the parent the outer class initializes before G runs. On landed only L requires the holder. Both cache the unsuccessful lookup.

Falsifier — A lookup during landed G, no lookup during landed L, a different trace on parent, or different public values.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/receipts/efddfbbdb89779e59e3eae5efe0b658c802313c38ddf621a77f6ff7de7c10661.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "root=true@1|lazy=false@0"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/observations.json)
- **fix** · finite original JVM · matched. {"return": "root=true@0|lazy=false@1"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/observations.json)

### Variation · q2

Both return false then R. Both have lookup counts [1,0].

Reverse only the calls to L then G On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader.

Calling L first needs the legacy service on either implementation. Reading the root cause afterward never retries the initialized helper.

Falsifier — A second lookup during G, no lookup during initial L, or an incorrect return.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/receipts/9bcd23bb472e4f8780b4fa7372254531b65b02fa691f2ba946c70f2e293edd0c.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "lazy=false@1|root=true@0"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/observations.json)
- **fix** · finite original JVM · matched. {"return": "lazy=false@1|root=true@0"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/observations.json)

### Control · q3

Both return the very same exception.

Call getRootCause on an exception with no cause On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader.

The terminal throwable in a one-element causal chain is its root.

Falsifier — A new exception object, a wrapper or null.

Independent control — Independent expected readback: The terminal throwable in a one-element causal chain is its root.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/receipts/1a29c3b1ec899019189540025856d2bba5e65ff0f2ffcc6bb0ace978cecb4c04.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "same=true"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/observations.json)
- **fix** · finite original JVM · matched. {"return": "same=true"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/observations.json)

### Challenge · q4

On this JDK both pins return [A,B] for the first list and [B,A] for the second. The first list still reads [A,B]. Its set(0,B) throws UnsupportedOperationException.

Set a throwable’s stack trace to two distinct synthetic frames [A,B]. Take lazyStackTrace(t), replace the throwable’s trace with [B,A], then take another list. On OpenJDK 17.0.10+7 with a fresh non-bootstrap defining loader.

The JDK 17 fallback takes a fresh array through getStackTrace and returns an unmodifiable view over that snapshot. Distinct synthetic frames make ordering and aliasing observable.

Falsifier — The first snapshot changes, either sequence is reordered, or the returned list accepts modification.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/receipts/8b43e5b42f448f8403aa6a907a7f1cba34945c8026b356672a8af34fde36de0f.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "A,B|B,A|A,B|UnsupportedOperationException"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/observations.json)
- **fix** · finite original JVM · matched. {"return": "A,B|B,A|A,B|UnsupportedOperationException"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/observations.json)

### Additional formal obligation · bounded-chains

The public root-cause API returns the identical terminal throwable for bounded acyclic chains.

Fresh OpenJDK 17.0.10+7. One terminal Exception and zero through eight enclosing Exception objects.

The fixture retains the terminal object before creating its enclosing objects. Each constructor adds one link.

Falsifier — A different object returned at any admitted chain length.

Independent control — q3

- **parent** · finite original JVM · matched on every replayed input. 9 direct predicate readbacks. The strict native target is **unresolved** under `links >= 0 && links <= 8` on 17.0.10+7. [Qualified target receipt](runs/20261201-180000-java-pr-intake-2026-guava-8921-99e9fe3b/receipts/bounded-chains-parent/20261201T195449Z-2ddfcd83/result.json) First unresolved operation — the tool's own checker met 1 gap, a construct it does not implement as the JVM does, and refused it (--gaps strict): jdk-static-method:java.lang.Class.forName(Ljava/lang/String;ZLjava/lang/ClassLoader;)Ljava/lang/Class;@jdk-17.0.10 (java.lang.Class.forName(java.lang.String, boolean, java.lang.ClassLoader) at com.google.common.base.Throwables.getJla:489). It has no approximation under --gaps assume, since its value could only be made up: only a contract closes it (--gaps advised). [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/native-parent.json)
- **fix** · finite original JVM · matched on every replayed input. 9 direct predicate readbacks. The strict native target is **established** under `links >= 0 && links <= 8` on 17.0.10+7. [Qualified target receipt](runs/20261201-180000-java-pr-intake-2026-guava-8921-99e9fe3b/receipts/bounded-chains-fix/20261201T195452Z-067a8559/result.json) [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/native-fix.json)

### Narrower obligation · q5

The original terminal object is returned at all nine lengths, on both revisions.

One fresh OpenJDK 17.0.10+7 JVM. In order, construct fresh acyclic Exception chains with 0 through 8 links and compare the root by object identity.

The previously registered bounded predicate retains the terminal independently of the traversal. This history exhausts the nine declared lengths in a single JVM. The strict attempt has a separate fresh JVM per length.

Falsifier — A false identity result, an omitted length or a different traversal result after startup.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/receipts/6b5e403d6c6fff9ca0fe425c5d4adb85a4025f7618f6b15229c8db654722b3b3.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "0=true,1=true,2=true,3=true,4=true,5=true,6=true,7=true,8=true"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/observations.json)
- **fix** · finite original JVM · matched. {"return": "0=true,1=true,2=true,3=true,4=true,5=true,6=true,7=true,8=true"} [Evidence](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/observations.json)

### Formal obligation · general

Defer the legacy stack-trace lookup until its public API is used

All supported public inputs, configurations and operation histories at this entry.

The existing ThrowablesTest covers root-cause identity, lazy-mode availability, frame order and immutability. The two changed files are production copies. Identical public return values for G and L alone cannot reveal when reflection happened. Counts are source-derived predictions. The PR’s startup cost and shrinker benefits were not measured.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

7 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 49.7 minutes after submission.

Attempt `20261201-180000-java-pr-intake-2026-guava-8921-b45128db` used an earlier registration. [Original execution](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/execution.json)

[Change-plan attempt 20261201-180000-java-pr-intake-2026-guava-8921-b45128db](runs/20261201-180000-java-pr-intake-2026-guava-8921-b45128db/change-plan/result.json)

[`20261201-180000-java-pr-intake-2026-guava-8921-b45128db` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-guava-8921-b45128db.json)

[Change-plan attempt 20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b](runs/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b/change-plan/result.json)

[`20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-guava-8921-3ca7f82b.json)

Earlier stop in `20261201-180000-java-pr-intake-2026-guava-8921-0aba2d51`. step 1 (Qualify both registered root-cause obligations) exited 1, expected 0

[`20261201-180000-java-pr-intake-2026-guava-8921-0aba2d51` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-guava-8921-0aba2d51.json)

Earlier stop in `20261201-180000-java-pr-intake-2026-guava-8921-b4136479`. qualify bounded-chains-parent with its fresh-JVM identity controls and strict checker: unsupported: prepare (example-targets-runtime): revision parent is failed, not artifacts-ready

[First failed operation](runs/20261201-180000-java-pr-intake-2026-guava-8921-b4136479/first-stop.json)

[`20261201-180000-java-pr-intake-2026-guava-8921-b4136479` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-guava-8921-b4136479.json)

Earlier stop in `20261201-180000-java-pr-intake-2026-guava-8921-4dbca553`. qualify bounded-chains-parent with its fresh-JVM identity controls and strict checker: a declared ordered class does not have multiple dependency providers

[First failed operation](runs/20261201-180000-java-pr-intake-2026-guava-8921-4dbca553/first-stop.json)

[`20261201-180000-java-pr-intake-2026-guava-8921-4dbca553` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-guava-8921-4dbca553.json)

Earlier stop in `20261201-180000-java-pr-intake-2026-guava-8921-9b29f008`. qualify bounded-chains-parent with its fresh-JVM identity controls and strict checker: unsupported: ingest (example-targets-workflow): the receipt doesn't pass check_result: /home/filip/code/in-the-loop/verification/.state/attempts/20261201-180000-java-pr-intake-2026-guava-8921-9b29f008/001-611126/work/verification/projects/google/guava/8921/0934bda08fa75a2d3bfb30ba721904b436dd82d3-9d7e29c251d8ad9ae0401a5b21f795409661c99c/public/receipts/bounded-chains-parent/.20261201T195053Z-83b1dec9.913esd_q/result.json: 'pr-guava-8921-fd76eebe95e8' does not match '^\\d{3}$'

[First failed operation](runs/20261201-180000-java-pr-intake-2026-guava-8921-9b29f008/first-stop.json)

[`20261201-180000-java-pr-intake-2026-guava-8921-9b29f008` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-guava-8921-9b29f008.json)

[`20261201-180000-java-pr-intake-2026-guava-8921-99e9fe3b` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-guava-8921-99e9fe3b.json)

The supplemental build uses the same revision pair as the [original input lock](../../../../../setups/java-pr-intake-2026-11-30/input-lock.json). [Original setup record](../../../../../setups/java-pr-intake-2026-11-30/setup-record.json)

[Execution record and original classpath](runs/20261201-180000-java-pr-intake-2026-guava-8921-99e9fe3b/execution.json)

The first native attempt checked the previously registered bounded chain predicate. The parent stopped at the bootstrap class lookup. The landed checker returned a verified candidate. Question q5 separately registers an ordered, exhaustive JVM history for the bounded predicate. The strict raw receipts and the broader API obligation are retained.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
