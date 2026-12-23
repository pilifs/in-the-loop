# Git records every request to land a commit, and how it ended

The record starts with the first landing after this change. It has no free text, and requests of older tools that never landed are missing from it.

- [specification.md](../../../../llm-dlc/specification.md)
- [landing_record.py](../../../../llm-dlc/tools/landing_record.py)
- [test_landing_record.py](../../../../llm-dlc/tools/test_landing_record.py)

```json
{
  "evidence": {
    "llm-dlc/specification.md": "36afcd2a483bf6d85c5971beb5d76209e0aa30ee42d5354a18c77824cfeb7321",
    "llm-dlc/tools/landing_record.py": "9cb1b6db7ef1c179e760cf1105cd0401a38fa807e1e54ce82bb819293368a3af",
    "llm-dlc/tools/test_landing_record.py": "18f5a277244095c158935c19c760aa17e69ed8c6545491d32706611d2557ff64"
  },
  "id": "landing-record",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The record starts with the first landing after this change. It has no free text, and requests of older tools that never landed are missing from it.",
  "title": "Git records every request to land a commit, and how it ended"
}
```
