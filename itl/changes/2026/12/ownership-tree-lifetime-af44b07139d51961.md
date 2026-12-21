# Check both ownership rules while each Python file is in memory

The architecture checks can share a parse without retaining the entire tool tree. Check both policies on each file and keep only the reader set and violation locations for separate assertions. This bounds the memory needed for broad documentation reviews.

- [test_architecture.py](../../../../llm-dlc/tools/test_architecture.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_architecture.py": "f83486250d00639ffcfe91989772afe1896b89ff9261d54d74daea9c7c6f7581"
  },
  "id": "ownership-tree-lifetime",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The architecture checks can share a parse without retaining the entire tool tree. Check both policies on each file and keep only the reader set and violation locations for separate assertions. This bounds the memory needed for broad documentation reviews.",
  "title": "Check both ownership rules while each Python file is in memory"
}
```
