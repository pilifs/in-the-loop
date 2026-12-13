# Flight SQL parameter ownership at the catch site

The [caller](public/caller/PublicCaller.java) reads the named 1 MiB child `binding` as its first action in the catch block. The root is its distinct parent. Both statements propagate the same exception object that rejected the two parameters. Neither statement has closed at that point.

| Statement | Before | At return or throw, child and root | Child after statement close | After caller cleanup |
| --- | ---: | ---: | ---: | ---: |
| Reject on parent | 0 | 49,156 | 49,156 | 0 |
| Reject on fix | 0 | 0 | 0 | 0 |
| Accept on either side | 0 | 49,156 | 0 | 0 |

The accepting statement saw one row with `text` and signed long 42. Cleanup of the parent's rejected vectors follows both readings. The [earlier observations](../../evidence-notes.md) at other boundaries remain separate. This history says nothing about failure while allocating a vector.

The [eight-archive inventories](handoff.json) and [69-entry paths](runs/20261213-144200-backlog-13-retained-1459-5768b7b7/runtime.json) are for the original pins on JDK 21.0.13+9. The [four observations](runs/20261213-144200-backlog-13-retained-1459-5768b7b7/observations.json) identify the binding class supplied by Flight SQL JDBC Core on each side.
