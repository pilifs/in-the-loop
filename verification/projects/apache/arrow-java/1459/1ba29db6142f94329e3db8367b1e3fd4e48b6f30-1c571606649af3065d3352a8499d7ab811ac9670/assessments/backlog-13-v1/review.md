# Proof Workflow review

Read the child allocator at the failed Flight SQL statement handoff

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** One UTF-8 string and one signed long with a named 1 MiB child. The separate allocation-failure path is outside this caller.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `1ba29db6142f`.** The original JVM observation was `{"return": "child=binding parentIsRoot=true distinct=true before=0 atReturnOrThrow=49156 root=49156 closed=false value=java.lang.IllegalStateException:Statement closed:same=true afterStatement=49156 afterCleanup=0"}`.

**Landed revision `1c571606649a`.** The original JVM observation was `{"return": "child=binding parentIsRoot=true distinct=true before=0 atReturnOrThrow=0 root=0 closed=false value=java.lang.IllegalStateException:Statement closed:same=true afterStatement=0 afterCleanup=0"}`.

[Landed comparison](https://github.com/apache/arrow-java/compare/1ba29db6142f94329e3db8367b1e3fd4e48b6f30...1c571606649af3065d3352a8499d7ab811ac9670) · [Submitted PR](https://github.com/apache/arrow-java/pull/1459) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · handoff

The original rejection propagates on both sides. Only the fix releases the offered vectors before the catch.

Read the named child and its root at the exception, again after statement close, then release any retained parent allocation.

The parent previously left 49,156 bytes on the root. Here the first read is on the child, with the statement still open.

Falsifier — The child has already returned to baseline on the parent, still owns bytes on the fix, or a different exception occurs.

Alternative implementation — The child has already returned to baseline on the parent, still owns bytes on the fix, or a different exception occurs.

Distinguishing public observation — Read the named child and its root at the exception, again after statement close, then release any retained parent allocation.

Independent control — The accepting statement sees one row containing text and 42 and releases it on close.

Independent control — success

- **parent** · finite original JVM · matched. {"return": "child=binding parentIsRoot=true distinct=true before=0 atReturnOrThrow=49156 root=49156 closed=false value=java.lang.IllegalStateException:Statement closed:same=true afterStatement=49156 afterCleanup=0"} [Evidence](runs/20261213-144200-backlog-13-retained-1459-5768b7b7/observations.json)
- **fix** · finite original JVM · matched. {"return": "child=binding parentIsRoot=true distinct=true before=0 atReturnOrThrow=0 root=0 closed=false value=java.lang.IllegalStateException:Statement closed:same=true afterStatement=0 afterCleanup=0"} [Evidence](runs/20261213-144200-backlog-13-retained-1459-5768b7b7/observations.json)

### Control · success

The accepting statement sees one row containing text and 42 and releases it on close.

Use the identical two fields, allocator and binding call with a statement that accepts ownership.

A live transferred vector must be readable before close, and its bytes return to baseline after close.

Falsifier — Premature release, a wrong value, or bytes outstanding after close.

Alternative implementation — Premature release, a wrong value, or bytes outstanding after close.

Distinguishing public observation — Use the identical two fields, allocator and binding call with a statement that accepts ownership.

Independent control — The accepting statement sees one row containing text and 42 and releases it on close.

Independent control — success

- **parent** · finite original JVM · matched. {"return": "child=binding parentIsRoot=true distinct=true before=0 atReturnOrThrow=49156 root=49156 closed=false value=1:text:42 afterStatement=0 afterCleanup=0"} [Evidence](runs/20261213-144200-backlog-13-retained-1459-5768b7b7/observations.json)
- **fix** · finite original JVM · matched. {"return": "child=binding parentIsRoot=true distinct=true before=0 atReturnOrThrow=49156 root=49156 closed=false value=1:text:42 afterStatement=0 afterCleanup=0"} [Evidence](runs/20261213-144200-backlog-13-retained-1459-5768b7b7/observations.json)

## Preservation and coverage

Registered controls include success.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 34.8 minutes after submission.

[`20261213-144200-backlog-13-retained-1459-5768b7b7` job specification](../../../../../../../jobs/2026/12/13/20261213-144200-backlog-13-retained-1459-5768b7b7.json)

[Execution record and original classpath](runs/20261213-144200-backlog-13-retained-1459-5768b7b7/execution.json)

The earlier rejection measured root bytes after teardown. Record child bytes at the catch site before any close.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
