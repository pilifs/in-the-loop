# Proof Workflow review

Spring Data Elasticsearch #3206 · Direct (I)Z predicate replay, independent control and selectors batch

[Previous assessment](../selector-controls/review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Read the constructed model at build time. Distinguish rejected builds from failures in any getter. No script store, transport or execution. Commons 4.1.0-20260609.081930-180 from setup. No server execution or later revision is covered.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `e31b66768bcd`.** The original JVM observation was `{"return": "build threw java.lang.IllegalArgumentException, cause=null"}`.

**Landed revision `69746441e134`.** The original JVM observation was `{"return": "[doc-7, inc, null, null]"}`.

[Landed comparison](https://github.com/spring-projects/spring-data-elasticsearch/compare/e31b66768bcd01ebbafd32e9f64b7cd33dbdda7f...69746441e1341434d0a795b568ff205c25f652f1) · [Submitted PR](https://github.com/spring-projects/spring-data-elasticsearch/pull/3206) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · D07.1

`IllegalArgumentException` → `[doc-7,inc,null,null]`.

Stored name `inc` only. Commons 4.1.0-20260609.081930-180 from setup.

A stored action needs a stable identifier, with no inline source or document.

Falsifier — The merge rejects the action or stores the name in the source slot.

Alternative implementation — The merge rejects the action or stores the name in the source slot.

Distinguishing public observation — Stored name `inc` only. `IllegalArgumentException` → `[doc-7,inc,null,null]`.

Independent control — D07.3 · Omit the name as well, leaving only the id. An identifier alone specifies no update action.

Independent control — D07.3

- **parent** · finite original JVM · matched. {"return": "build threw java.lang.IllegalArgumentException, cause=null"} [Evidence](runs/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7/observations.json)
- **fix** · finite original JVM · matched. {"return": "[doc-7, inc, null, null]"} [Evidence](runs/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7/observations.json)

### Variation · D07.2

`IllegalArgumentException` → `[doc-7,decrement,null,null]`.

Change only the stored name to `decrement`. Commons 4.1.0-20260609.081930-180 from setup.

Stored references distinguish names exactly.

Falsifier — The merged result keeps the first name or loses the document identifier.

Alternative implementation — The merged result keeps the first name or loses the document identifier.

Distinguishing public observation — Change only the stored name to `decrement`. `IllegalArgumentException` → `[doc-7,decrement,null,null]`.

Independent control — D07.3 · Omit the name as well, leaving only the id. An identifier alone specifies no update action.

Independent control — D07.3

- **parent** · finite original JVM · matched. {"return": "build threw java.lang.IllegalArgumentException, cause=null"} [Evidence](runs/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7/observations.json)
- **fix** · finite original JVM · matched. {"return": "[doc-7, decrement, null, null]"} [Evidence](runs/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7/observations.json)

### Control · D07.3

Both throw `IllegalArgumentException` at build time. Message wording may differ.

Omit the name as well, leaving only the id. Commons 4.1.0-20260609.081930-180 from setup.

An identifier alone specifies no update action.

Falsifier — Either revision constructs an actionless update.

Alternative implementation — Either revision constructs an actionless update.

Distinguishing public observation — Omit the name as well, leaving only the id. Both throw `IllegalArgumentException` at build time. Message wording may differ.

Independent control — D07.3 · Omit the name as well, leaving only the id. An identifier alone specifies no update action.

Independent control — D07.3

- **parent** · finite original JVM · matched. {"return": "build threw java.lang.IllegalArgumentException, cause=null"} [Evidence](runs/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7/observations.json)
- **fix** · finite original JVM · matched. {"return": "build threw java.lang.IllegalArgumentException, cause=null"} [Evidence](runs/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7/observations.json)

### Challenge · D07.4

`IllegalArgumentException` → the intent tuple, nested name `inc`, and exactly one `step` value of integer 2.

Keep `inc` and add `withParams(Map.of("step",2))`. Read `getScriptData().scriptName()` and `getParams()` as well. Commons 4.1.0-20260609.081930-180 from setup.

A named, parameterized action must carry both the reference and its arguments.

Falsifier — Construction succeeds but the nested name or argument is lost.

Alternative implementation — Construction succeeds but the nested name or argument is lost.

Distinguishing public observation — Keep `inc` and add `withParams(Map.of("step",2))`. Read `getScriptData().scriptName()` and `getParams()` as well. `IllegalArgumentException` → the intent tuple, nested name `inc`, and exactly one `step` value of integer 2.

Independent control — D07.3 · Omit the name as well, leaving only the id. An identifier alone specifies no update action.

Independent control — D07.3

- **parent** · finite original JVM · matched. {"return": "build threw java.lang.IllegalArgumentException, cause=null"} [Evidence](runs/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7/observations.json)
- **fix** · finite original JVM · matched. {"return": "[doc-7, inc, null, null], nested=inc, size=1, step=2, integer=true"} [Evidence](runs/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7/observations.json)

### Formal obligation · D07.law

The builder must reject an id alone and preserve the id and either stored name without inline source or a document.

Choice 0 supplies only doc-7. Choices 1 and 2 add inc and decrement respectively. Expect [true,false,false] on the parent and [true,true,true] on the landing. Strict native check at unwind 32 and maximum array length 96. Commons 4.1.0-20260609.081930-180 from setup.

An id selects a document and a name supplies the action. Neither inline source nor a body is needed for that reference.

Falsifier — Any admitted selector returning false refutes the property on that revision.

Alternative implementation — Accepting the guard allows an actionless update or loses the stored name.

Distinguishing public observation — Choice 0 supplies only doc-7. Choices 1 and 2 add inc and decrement respectively. Expect [true,false,false] on the parent and [true,true,true] on the landing.

Independent control — D07.3 · An identifier alone specifies no update action.

Independent control — D07.3

- **parent** · qualified counterexample · refuted. Assumption `choice >= 0 && choice <= 2`, assertion `result`, bounds `{"unwind": 32, "maxArrayLength": 96}`. Original JAR SHA-256 `9f79c99b76ed4c3df6c7baff8f59b39334e95ef2202fe47ffacde1872272b58e`. 3 direct predicate readbacks. Violating input(s) 1, 2. All 3 registered selector(s) observed on fresh original JVMs; property false at 1, 2. Native checker grade `original JVM refutation` (`selectors` batch, false-control witness `0`). Independent control `ScriptControl` (`property`) agreed on all 3 selector(s). [Direct replay](runs/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7/replay-parent.json) · [Independent control](runs/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7/control-parent.json) · [Native batch](runs/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7/native-parent.json) [Evidence](runs/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7/formal-parent.json)
- **fix** · formal proof · established. Assumption `choice >= 0 && choice <= 2`, assertion `result`, bounds `{"unwind": 32, "maxArrayLength": 96}`. Original JAR SHA-256 `bdd499762bd6da365d6d24a981e0c5baaae436a0873a9bd877b4466c31409d75`. 3 direct predicate readbacks. All 3 registered selector(s) observed on fresh original JVMs; property held at each selector. Native checker grade `qualified bounded proof` (`selectors` batch, false-control witness `0`). Independent control `ScriptControl` (`property`) agreed on all 3 selector(s). [Direct replay](runs/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7/replay-fix.json) · [Independent control](runs/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7/control-fix.json) · [Native batch](runs/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7/native-fix.json) [Evidence](runs/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7/formal-fix.json)

## Preservation and coverage

Registered controls include D07.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 47.9 minutes after submission.

[`20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7` job specification](../../../../../../../jobs/2026/12/21/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7/fresh-builds.json)

- fix spring-data-elasticsearch-6.1.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.
- parent spring-data-elasticsearch-6.1.0-SNAPSHOT.jar: Identical member names and contents despite different archive hashes. Bound to setup's archive at the level of its entries.

[Execution record and original classpath](runs/20261221-034000-boolean-predicates-w-d07-selectors-f01a7ed7/execution.json)

Second consumer on frozen Priority 1 shared code: replaces StoredAction.main(String[]) and verification/experiments/spring-05-data/execute.py with direct jvmcontract replay, preregistered ScriptControl.java (ffed9f8d2ed5), and selectors native batch.

[Job states, qualified conclusions and reproduction details](review.json)
