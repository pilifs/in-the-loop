# Withhold quick exclusions that contradict the same run

The handoff checks omission lists against attempts and choices from the same run. A correctly digested list could name a method that passed. The reader now shows the conflict, retains the recorded counts and keeps independently established results.

- [README.md](../../../../factory/README.md)
- [handoff_evidence.py](../../../../lib/tools/handoff_evidence.py)
- [named_tests.py](../../../../lib/tools/named_tests.py)
- [test_handoff_evidence.py](../../../../lib/tools/test_handoff_evidence.py)
- [pairs-adoption-results.md](../../../../llm-dlc/loops/pairs-adoption-results.md)
- [Previous change](../../2026/12/pairs-quick-evidence-2ad9187ae7e412ba.md)

```json
{
  "brief": "pairs-adoption",
  "evidence": {
    "factory/README.md": "2dee6c0c708d912e6891104fa7f71c0bbdc8a00077823710b272e85194d6c243",
    "lib/tools/handoff_evidence.py": "b57ea803062c86a4a6e60e6139291415aaeaf51b732a686b1dd01f06ecf1f72d",
    "lib/tools/named_tests.py": "f59c5edcf0733f41829c62f5285e65ba92dc5bfc1249d23915f3afe39c57e113",
    "lib/tools/test_handoff_evidence.py": "5fcf86c189857e9a958b105269281e1fe7d776c49f82d8241f8ed48cdd6eb4fb",
    "llm-dlc/loops/pairs-adoption-results.md": "6fd0f277e16921fb8fa044ac923e6cf3695af1c9ef0494a156d620b238b1e138"
  },
  "id": "pairs-quick-evidence",
  "kind": "correction",
  "previous": "itl/changes/2026/12/pairs-quick-evidence-2ad9187ae7e412ba.md",
  "schema": "itl-change/v1",
  "scope": "The handoff checks omission lists against attempts and choices from the same run. A correctly digested list could name a method that passed. The reader now shows the conflict, retains the recorded counts and keeps independently established results.",
  "title": "Withhold quick exclusions that contradict the same run"
}
```
