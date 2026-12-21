# Check how waiting for a pending result would change a decision

The local CLI and Python compare the original choice with a later boundary on its recorded candidates. The comparison holds completion order fixed and leaves an unobserved boundary unresolved.

- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [README.md](../../../../engine/python/README.md)
- [check_queries.py](../../../../engine/python/check_queries.py)
- [selection.rs](../../../../engine/src/selection.rs)

```json
{
  "brief": "getintheloop-causal-graph-north-star",
  "evidence": {
    "engine/cli/tests/adoption.rs": "6ea24a270e43fd60ae5afce7397cd8a166d69b0b32e2e48046471c66b17d54fe",
    "engine/python/README.md": "a5008dcf308bd597589213fec1d543ed9fa52fee312857b777891beea2e31938",
    "engine/python/check_queries.py": "b0d046108fbc4e588de3e87ede4b203616a49a04cb5fcb9044ca7140f5ba83cd",
    "engine/src/selection.rs": "95b65a2441f3fcc23ea17aa6968159d29dfe48ed32e6d7e0263924481bb8351d"
  },
  "id": "consequence-arrivals",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The local CLI and Python compare the original choice with a later boundary on its recorded candidates. The comparison holds completion order fixed and leaves an unobserved boundary unresolved.",
  "title": "Check how waiting for a pending result would change a decision"
}
```
