# Check the clocks before ranking any review attempt

Reject results collected before finish, impossible known starts and ranks that differ from the pinned timestamps. A missing start still permits comparing full lists.

- [review_order.py](../../../../engine/python/review_order.py)
- [test_review_order.py](../../../../engine/python/test_review_order.py)

```json
{
  "brief": "getintheloop-causal-graph-north-star",
  "evidence": {
    "engine/python/review_order.py": "7be28c4b171a6c420cae73ad238aae4082100acf651fe5b1797ddfc234e05fd2",
    "engine/python/test_review_order.py": "819c785a3d2b956f1adc49a1219c6187db87de0b1102ec037534a24310a8be80"
  },
  "id": "attempt-time-order",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Reject results collected before finish, impossible known starts and ranks that differ from the pinned timestamps. A missing start still permits comparing full lists.",
  "title": "Check the clocks before ranking any review attempt"
}
```
