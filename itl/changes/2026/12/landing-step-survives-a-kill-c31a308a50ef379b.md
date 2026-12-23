# Finish a landing step that was cut off

A hard kill in the middle of a landing could block every later one until a person repaired the refs. The writer now saves each step first, and the next one settles it.

- [commit_writer.py](../../../../llm-dlc/tools/commit_writer.py)
- [test_writer_recovery.py](../../../../llm-dlc/tools/test_writer_recovery.py)
- [findings.md](../../../../verification/findings.md)

```json
{
  "evidence": {
    "llm-dlc/tools/commit_writer.py": "1c14c3c05dabc65531f4956250b00447c1ab50fdffc35f1581a6086d55ef479d",
    "llm-dlc/tools/test_writer_recovery.py": "c35bac8faa11e01866b3a3ed90c557fb399fdaf56ba61ab2e6303028f08e1d4d",
    "verification/findings.md": "f560e7ed0fc480f5e4de9ad9c5b6350a29b3123357feddb4f6139d74620b6bf2"
  },
  "id": "landing-step-survives-a-kill",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A hard kill in the middle of a landing could block every later one until a person repaired the refs. The writer now saves each step first, and the next one settles it.",
  "title": "Finish a landing step that was cut off"
}
```
