# Test a pre-alpha release with fresh agents on a clean machine

One command answers whether an agent that has never seen itl can set it up on a clean machine. It runs the install page word for word on Ubuntu 24.04, gives three fresh agents a request each and then checks what they left in the project. A report has every check and what the agents found unclear. Anyone may run it, agents included, when their work affects installing or setting up itl. Only the project owner authorizes changes to it.

- [Dockerfile](../../../../engine/release-test/Dockerfile)
- [projects.sh](../../../../engine/release-test/projects.sh)
- [release_test.py](../../../../engine/release-test/release_test.py)

```json
{
  "evidence": {
    "engine/release-test/Dockerfile": "113124ab4c7405d261f3bf029e1eded0175ddc0218b17770337373e772747956",
    "engine/release-test/projects.sh": "e9da199574750b3e5e7163fc37868186ca41637174e8e625751148620fa9dbae",
    "engine/release-test/release_test.py": "bfbb69207317a9bec8733355d7f638757bcb8bb03e576ca93c6e7906333d454c"
  },
  "id": "itl-release-test",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "One command answers whether an agent that has never seen itl can set it up on a clean machine. It runs the install page word for word on Ubuntu 24.04, gives three fresh agents a request each and then checks what they left in the project. A report has every check and what the agents found unclear. Anyone may run it, agents included, when their work affects installing or setting up itl. Only the project owner authorizes changes to it.",
  "title": "Test a pre-alpha release with fresh agents on a clean machine"
}
```
