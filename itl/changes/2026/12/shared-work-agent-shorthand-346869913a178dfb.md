# Require an explicit request to name the current agent

While ITL_HOOKS was off, a positional array and an agent with a null ID both triggered a session lookup. Check the original by field before accepting the shorthand. A malformed request is refused before it can put a session ID in the shared journal. Explicit identities and event actors keep their usual rules.

- [work.rs](../../../../engine/cli/src/work.rs)
- [check_work.py](../../../../engine/python/check_work.py)
- [README.md](../../../../engine/work/README.md)
- [request.rs](../../../../engine/work/src/request.rs)

```json
{
  "evidence": {
    "engine/cli/src/work.rs": "72ff4939069e63a8f7dbb7b6b7432a46c958f447e2ddfbae5eda9293890147d4",
    "engine/python/check_work.py": "161df8dbb5151eb30ac2610017f75bd4f440a2d9dae5949c831125f45ebabe41",
    "engine/work/README.md": "2847478bbc5d61cc955c1258a1d6969f92c90fd2bb4ee4470296be8f128737d4",
    "engine/work/src/request.rs": "795c8caa3387216473ccfde1210de9c3f5cddc2438e7a75f848f847969a76990"
  },
  "id": "shared-work-agent-shorthand",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "While ITL_HOOKS was off, a positional array and an agent with a null ID both triggered a session lookup. Check the original by field before accepting the shorthand. A malformed request is refused before it can put a session ID in the shared journal. Explicit identities and event actors keep their usual rules.",
  "title": "Require an explicit request to name the current agent"
}
```
