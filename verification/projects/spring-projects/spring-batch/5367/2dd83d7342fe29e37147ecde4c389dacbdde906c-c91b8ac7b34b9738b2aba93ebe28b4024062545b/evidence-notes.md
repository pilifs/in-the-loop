# ExitStatus drops its exception when changing the code or extending a description

Both original builds of Spring Batch #5367 lose a caller-visible failure on two copy operations. The two method contracts preserve the other properties of the status. The exception is observable through `getExitException()`.

## Minimal reproduction

Run the two expressions on fresh objects to keep earlier calls from affecting the answer. The checked caller uses the selectors `replace` and `append` in [PublicCaller.java](public/caller/PublicCaller.java).

```java
import org.springframework.batch.core.ExitStatus;

class CopyFailure {
    public static void main(String[] args) {
        Exception e = new Exception("first");
        ExitStatus b = new ExitStatus("FAILED", "d", e);
        ExitStatus changed = b.replaceExitCode("STOPPED");
        System.out.println(changed.getExitException() == e);
        System.out.println(b.getExitException() == e);

        ExitStatus other = new ExitStatus("FAILED", "d", e);
        ExitStatus extended = other.addExitDescription("detail");
        System.out.println(extended.getExitException() == e);
        System.out.println(other.getExitException() == e);
    }
}
```

The contract implies four true comparisons. The [original observations](runs/20261215-000136-spring-04-batch-obse-j02-29565841/observations.json) give the following results on both sides.

| Candidate | Call | Returned code | Returned description | Returned exception | Source exception |
|---|---|---|---|---|---|
| J02.5 · `RC-352996179f` | Replace the code | STOPPED | d | null | Same e |
| J02.6 · `RC-5481539ce2` | Append text | FAILED | d; detail | null | Same e |

The object kept by the caller stays intact in both cases. The loss happens when constructing the new value. On the [parent](https://github.com/spring-projects/spring-batch/blob/2dd83d7342fe29e37147ecde4c389dacbdde906c/spring-batch-core/src/main/java/org/springframework/batch/core/ExitStatus.java#L252-L285) and [landing](https://github.com/spring-projects/spring-batch/blob/c91b8ac7b34b9738b2aba93ebe28b4024062545b/spring-batch-core/src/main/java/org/springframework/batch/core/ExitStatus.java#L256-L289), both methods construct a status from only the code and description. A regression test can check reference identity on the returned status and original after each operation.

## What the merge repaired

J02.3 checks the null identity on a separate pair. J02.2 shows that a failure remains visible when the status carrying it is the receiver and the other operand has the same description and no failure. J02.4 combines the same originally clear receiver first with e and then with a distinct f. Only the parent changes the old result from e to f. On the landing the original stays clear, the first result retains e and the second has f.

[Registration](plan.json) · [Review](review.md) · [Runtime and classpath](runs/20261215-000136-spring-04-batch-obse-j02-29565841/runtime.json)

The sample configuration, other severity combinations and later releases are outside this evidence.
