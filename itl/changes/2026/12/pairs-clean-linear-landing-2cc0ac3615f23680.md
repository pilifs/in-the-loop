# Land clean pair work on a moving line without a merge commit

The writer preserves a direct fast-forward and otherwise checks each replayed change and the combined tree before admission. A receipt lets both editors finish against the reviewed revision. Conflicts stay with the watcher.

- [pair_replay.py](../../../../factory/landing/pair_replay.py)
- [mailbox.md](../../../../factory/mailbox.md)
- [dispatch_line.py](../../../../factory/services/dispatch_line.py)
- [pair_merges.py](../../../../factory/services/pair_merges.py)
- [test_pair_finish.py](../../../../factory/test_pair_finish.py)
- [test_writer_merges.py](../../../../llm-dlc/tools/test_writer_merges.py)

```json
{
  "evidence": {
    "factory/landing/pair_replay.py": "a9bb3ab62301498c615413e2ecb37bb761deed361703492ca82a4da12c6fcb64",
    "factory/mailbox.md": "59724f7b4889a86b0332fb3e554987c838bce82e53282a87f882b3d718d80c04",
    "factory/services/dispatch_line.py": "8d44a41e76a19607119db39eddbf4f04a05320e55d6ef4ab88ec6d10470f76ad",
    "factory/services/pair_merges.py": "66543ee96c5ac9d1433396e159dd69dfef35a3278218f252b7115a2b4e85e581",
    "factory/test_pair_finish.py": "70d59402132af39a4a45d9a78bfbd86c9cfc64ac53823fa699248f61b91d5d5b",
    "llm-dlc/tools/test_writer_merges.py": "5ac31866b0b50fb7130409cf9bd9437acbcccbdf64842d57100658a3ddb707d4"
  },
  "id": "pairs-clean-linear-landing",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The writer preserves a direct fast-forward and otherwise checks each replayed change and the combined tree before admission. A receipt lets both editors finish against the reviewed revision. Conflicts stay with the watcher.",
  "title": "Land clean pair work on a moving line without a merge commit"
}
```
