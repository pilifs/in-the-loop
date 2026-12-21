# Check published JVM observations while editing runner source

Require unchanged job and step requests on the checked observation paths, including the worker behind a reused measurement. Follow linked requests in the offline source review.

- [claims.py](../../../../llm-dlc/tools/loop_review/claims.py)
- [impact.md](../../../../llm-dlc/tools/loop_review/impact.md)
- [impact.py](../../../../llm-dlc/tools/loop_review/impact.py)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "llm-dlc/tools/loop_review/claims.py": "4f81260648da1ce6276371ef043d94671f628908f349afa527acaa14c1298ebc",
    "llm-dlc/tools/loop_review/impact.md": "2f81f368642b301f508275b0e712624731664917b217cb37b687e29c5fe88241",
    "llm-dlc/tools/loop_review/impact.py": "6ce372ecae7a3c122bfe2b2a131694e3f01c128602cc74920bda765f9899069a"
  },
  "id": "loop-review-checkout-claims",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Require unchanged job and step requests on the checked observation paths, including the worker behind a reused measurement. Follow linked requests in the offline source review.",
  "title": "Check published JVM observations while editing runner source"
}
```
