# Check a runner edit against the reviewed proposal

A reviewed warning or budget rule becomes a candidate Python edit. The offline reader compares the implementation on the recorded inputs, generated boundaries and linked inbox notifications while keeping the runner defaults unchanged.

- [runner_time.py](../../../../jobs/runner_time.py)
- [getintheloop-north-star-results.md](../../../../llm-dlc/loops/getintheloop-north-star-results.md)
- [implementation.md](../../../../llm-dlc/tools/loop_review/implementation.md)
- [implementation.py](../../../../llm-dlc/tools/loop_review/implementation.py)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "jobs/runner_time.py": "84901d6e725bc3d620c2f3b41c333072965251ae0d339c5ac07e09bdc4563aa9",
    "llm-dlc/loops/getintheloop-north-star-results.md": "bb71c07924f48dec9bcf48bb1456f18296431ec456595a863bcd7c4ebc80eb7a",
    "llm-dlc/tools/loop_review/implementation.md": "9da322b35385f7c780524087a69513de99a99578181202c34cd084ce3253ea9d",
    "llm-dlc/tools/loop_review/implementation.py": "5a05f32281642cb8d719393209fa4081387152769b7b9557975ec6feee990cb0"
  },
  "id": "compare-runner-implementation",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A reviewed warning or budget rule becomes a candidate Python edit. The offline reader compares the implementation on the recorded inputs, generated boundaries and linked inbox notifications while keeping the runner defaults unchanged.",
  "title": "Check a runner edit against the reviewed proposal"
}
```
