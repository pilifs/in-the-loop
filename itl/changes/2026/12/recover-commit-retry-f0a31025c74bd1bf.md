# Finish interrupted landings before acknowledging commit retries

An explicit commit could return an accepted receipt while the journal still named the previous tip. The plain commit hook could return as soon as it saw the new line. Both paths now use the writer’s existing recovery check. A disposable repository test interrupts Git after moving the line alone and after moving the receipt as well.

- [test_writer_recovery.py](../../../../llm-dlc/tools/test_writer_recovery.py)
- [writer_commit.py](../../../../llm-dlc/tools/writer_commit.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_writer_recovery.py": "2c60dd07ee91ad4f85be93e0486adcb31aed60bd67358a9cf094f5b3b75c11e9",
    "llm-dlc/tools/writer_commit.py": "2c1494b2c32b0f2ecf43a3098c85de47a185a966306f7120b2261d546754d75a"
  },
  "id": "recover-commit-retry",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "An explicit commit could return an accepted receipt while the journal still named the previous tip. The plain commit hook could return as soon as it saw the new line. Both paths now use the writer’s existing recovery check. A disposable repository test interrupts Git after moving the line alone and after moving the receipt as well.",
  "title": "Finish interrupted landings before acknowledging commit retries"
}
```
