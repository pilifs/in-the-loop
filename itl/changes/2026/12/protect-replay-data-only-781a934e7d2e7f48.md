# Limit replay protection to the recorded JSON data

The previous numbering fix protected a whole directory, so code citations there stopped receiving numbers. Keep the restored case unchanged and apply the narrower rule from 9528a01189c1. Check both a saved mapping and a code citation in the same folder.

- [finding_numbers.py](../../../../factory/landing/finding_numbers.py)
- [operating-notes.md](../../../../llm-dlc/operating-notes.md)
- [specification.md](../../../../llm-dlc/specification.md)
- [test_finding_numbers.py](../../../../llm-dlc/tools/test_finding_numbers.py)

```json
{
  "evidence": {
    "factory/landing/finding_numbers.py": "a5fd8328ecffd61216fdbb590e19ac94e523c82244c77d78cdca3d086cec974a",
    "llm-dlc/operating-notes.md": "1fb0dfdcf3b5f12b78c99c236cfdc2a60dd972c6460db8c45f66fa871c7d4a5d",
    "llm-dlc/specification.md": "aab681e180e56acbf4f24bf0a29bd7f19e5b0f0734bc7997db88e653b1a4d40c",
    "llm-dlc/tools/test_finding_numbers.py": "7eaf46ecfa3d9ade99c3e28819dd2dff392991f2f780fbf1dfa40ed87b6d76eb"
  },
  "id": "protect-replay-data-only",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The previous numbering fix protected a whole directory, so code citations there stopped receiving numbers. Keep the restored case unchanged and apply the narrower rule from 9528a01189c1. Check both a saved mapping and a code citation in the same folder.",
  "title": "Limit replay protection to the recorded JSON data"
}
```
