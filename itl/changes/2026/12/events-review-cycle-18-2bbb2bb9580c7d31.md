# Review of events-run cycle 18: a Claude stream's verdicts, and one declared stream by each build's list

Events-run cycle 18 (ce9257f01658, 7c955c108dfd): a declared Claude Code stream and itl show INVOCATION. E48, low, reproduced: a Claude result has a verdict only where the row carries is_error, which the client writes for commands alone, and an agent call without the background flag, the client's default, is shown as an ordinary call. E49, low, reproduced: cycle 17's build adds a Codex stream to an invocation that holds a Claude one. Earlier streams read the same bytes from both builds; both demos pass; the merged engine passes its 265 tests.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "de24a6e950ae4e3bde03c60b5c0cfd5ea102e13c1bc18841830720e16a2555ec"
  },
  "id": "events-review-cycle-18",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "Events-run cycle 18 (ce9257f01658, 7c955c108dfd): a declared Claude Code stream and itl show INVOCATION. E48, low, reproduced: a Claude result has a verdict only where the row carries is_error, which the client writes for commands alone, and an agent call without the background flag, the client's default, is shown as an ordinary call. E49, low, reproduced: cycle 17's build adds a Codex stream to an invocation that holds a Claude one. Earlier streams read the same bytes from both builds; both demos pass; the merged engine passes its 265 tests.",
  "title": "Review of events-run cycle 18: a Claude stream's verdicts, and one declared stream by each build's list"
}
```
