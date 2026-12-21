# Review a signed exchange while its records arrive

One exchange rule orders live requests and verified answers. A review can resume from an authenticated prefix and withholds its final judgment until EOF.

- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [exchange.rs](../../../../engine/src/exchange.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [proposal.py](../../../../llm-dlc/tools/loop_review/proposal.py)
- [witness.py](../../../../llm-dlc/tools/loop_review/witness.py)
- [test_loop_exchange.py](../../../../llm-dlc/tools/test_loop_exchange.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/lib.rs": "cc881a977b9f24a248e877c6d6bc9f7a217b4377d97b05edfdfc05628d0afb1d",
    "engine/review_benchmark.py": "2cf9f86adf89fc04736e20c7d2ae11e670a7d545fe1477845340426ddb76af20",
    "engine/src/exchange.rs": "ec2b5fadeb1c6ba3c8306ab98c03a9e71e9079fde1cc576479c07ee7c26c7772",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "f531ac47344e65c1721cf24c53128f3885d5d0cca9521f80bc3446efdbc17b8d",
    "llm-dlc/tools/loop_review/proposal.py": "3503489cb6f108b6f3e146afa0c9147a34b653f12d48338d0135e296f6db1970",
    "llm-dlc/tools/loop_review/witness.py": "174f54c73271dcdb39f4c2a4ed252d80f5b20def8072f7354e6d183f86359730",
    "llm-dlc/tools/test_loop_exchange.py": "cfffb67619ea2fd4af97a9a11da7d43fa4c38ed798bf20291439441773ebac71"
  },
  "id": "follow-signed-exchanges",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "One exchange rule orders live requests and verified answers. A review can resume from an authenticated prefix and withholds its final judgment until EOF.",
  "title": "Review a signed exchange while its records arrive"
}
```
