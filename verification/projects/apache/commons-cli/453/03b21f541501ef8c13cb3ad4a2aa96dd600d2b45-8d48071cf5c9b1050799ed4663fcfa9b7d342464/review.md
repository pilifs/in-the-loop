# Proof Workflow review

Javadoc: Fix the dead Builder pattern wiki link

**Source scope established.** Behavior on deployed artifacts remains unmeasured in this assessment.

| Changed subject | Consumer | Evidence |
|---|---|---|
| documentation | API readers | The complete Java sources have identical code after lexing comments. |

Changed documentation

```diff
- * <a href="https://c2.com/cgi-bin/wiki?BuilderPattern">https://c2.com/cgi-bin/wiki?BuilderPattern</a>.
+ * <a href="https://wiki.c2.com/?BuilderPattern">https://wiki.c2.com/?BuilderPattern</a>.
```

Parent `03b21f541501ef8c13cb3ad4a2aa96dd600d2b45` → landed `8d48071cf5c9b1050799ed4663fcfa9b7d342464`.

The complete pinned tree difference supports this disposition. The watcher admitted zero upstream builds and zero proof jobs.

[Pinned tree and blob evidence](routing.json) · [Source handoff](handoff.json) · [Registered scope](plan.json)
