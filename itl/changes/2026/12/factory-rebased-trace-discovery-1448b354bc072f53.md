# Recognize verified trace cuts after a private rebase

A private check can locate the original preparation of the same jj change when the complete manifest delta is identical. The existing segment verification and redaction rules still apply.

- [writer_checks.py](../../../../llm-dlc/tools/writer_checks.py)

```json
{
  "evidence": {
    "llm-dlc/tools/writer_checks.py": "d6714abf417b73cc3ec987b9552e5101401481427d9879963c8e85fc9d06c92d"
  },
  "id": "factory-rebased-trace-discovery",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A private check can locate the original preparation of the same jj change when the complete manifest delta is identical. The existing segment verification and redaction rules still apply.",
  "title": "Recognize verified trace cuts after a private rebase"
}
```
