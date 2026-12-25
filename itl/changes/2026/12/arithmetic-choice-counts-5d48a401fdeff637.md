# Keep a large input domain from looking empty

While counting combinations the checker multiplied past both search limits. With 175 boolean parameters and an int, a checked build stopped at each of the two multiplications. In a wrapping build the retained list size could become zero, ruling out a real failure. The checker now stops counting past each limit and the regression finds the failure at zero.

- [trials.rs](../../../../lib/src/bmc/bits/trials.rs)
- [one_by_one.rs](../../../../lib/src/bmc/one_by_one.rs)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/bits/trials.rs": "5b65a1f577da67cd1635ddae5d0b327ba74af21cd16b7d51153e7002485e55f4",
    "lib/src/bmc/one_by_one.rs": "4fd65e9530e442987fe9c67264a6db92a6d3c14333727ae81d83bfb213a02bd1"
  },
  "id": "arithmetic-choice-counts",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "While counting combinations the checker multiplied past both search limits. With 175 boolean parameters and an int, a checked build stopped at each of the two multiplications. In a wrapping build the retained list size could become zero, ruling out a real failure. The checker now stops counting past each limit and the regression finds the failure at zero.",
  "title": "Keep a large input domain from looking empty"
}
```
