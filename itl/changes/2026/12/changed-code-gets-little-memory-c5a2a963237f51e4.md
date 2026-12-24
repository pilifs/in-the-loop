# Give code that is changed on purpose at most 2 GB of memory

replay.py break changes code on purpose and runs saved cases and tests against it. Such code can grow without end. It had a time limit but none for memory, and twelve tests run at once. Now this process and each one it starts may use 2 GB, and an answer that runs out of memory counts as a noticed change. A stricter limit stays.

- [README.md](../../../../lib/README.md)
- [replay.py](../../../../lib/tools/replay.py)
- [test_replay.py](../../../../lib/tools/test_replay.py)

```json
{
  "evidence": {
    "lib/README.md": "cead821b78dd15eaf556f8f8f5b84633520c5df0690cb6d66ae857df365edb44",
    "lib/tools/replay.py": "6f66c686bf60236cf5740ed47699de71b71f1a8a124977a6d6d9cbbc701a79af",
    "lib/tools/test_replay.py": "d271fded43179a769d00b34ffdeb85eda301e2fed975cf8e61c0b40120e2f076"
  },
  "id": "changed-code-gets-little-memory",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "replay.py break changes code on purpose and runs saved cases and tests against it. Such code can grow without end. It had a time limit but none for memory, and twelve tests run at once. Now this process and each one it starts may use 2 GB, and an answer that runs out of memory counts as a noticed change. A stricter limit stays.",
  "title": "Give code that is changed on purpose at most 2 GB of memory"
}
```
