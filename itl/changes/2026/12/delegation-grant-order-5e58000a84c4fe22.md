# Order delegation changes across checkouts

Grant writers on one machine share a lock. A confirmation cannot overwrite a grant changed during the prompt. Switching off remains available from a second checkout while a person decides.

- [specification.md](../../../../llm-dlc/specification.md)
- [delegation.py](../../../../llm-dlc/tools/delegation.py)
- [test_delegation.py](../../../../llm-dlc/tools/test_delegation.py)

```json
{
  "evidence": {
    "llm-dlc/specification.md": "23b0b2f88427053ae7c6526238d2f975f783ad9d9dde64a4689b8b54555e9deb",
    "llm-dlc/tools/delegation.py": "73978f78d2c055c1ca053336160d9f0758c5c14f4b056e1b32637be34ff08d74",
    "llm-dlc/tools/test_delegation.py": "472becc36bff77d1b77bb3752d657012fadd02acb5ff5d392e4afe6b9fc0fe27"
  },
  "id": "delegation-grant-order",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Grant writers on one machine share a lock. A confirmation cannot overwrite a grant changed during the prompt. Switching off remains available from a second checkout while a person decides.",
  "title": "Order delegation changes across checkouts"
}
```
