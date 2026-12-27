# Coordinate concurrent first reads after a refused receipt

Retry a conflicting first read in turn with every original ticket guard. A failed Git ancestry probe leaves the delivery pending with an unavailable evidence diagnostic.

- [dispatch-load.md](../../../../factory/dispatch-load.md)
- [dispatch_delivery.py](../../../../factory/services/dispatch_delivery.py)
- [dispatch_line.py](../../../../factory/services/dispatch_line.py)
- [dispatch_recipient.py](../../../../factory/services/dispatch_recipient.py)
- [test_dispatch_load.py](../../../../factory/test_dispatch_load.py)

```json
{
  "evidence": {
    "factory/dispatch-load.md": "6ac3f1f1aa733da2ad54c2c003c33a49ea2c4c30862e0b617fd1eeb097183796",
    "factory/services/dispatch_delivery.py": "0b1d931d3a0697ef199134f1a50115db78a03c93144176f4e84f88522761128a",
    "factory/services/dispatch_line.py": "6761362d4c4400d0166509bbb13c0b7041f02e7b6d33a12d31d819a4757a7adf",
    "factory/services/dispatch_recipient.py": "bc5b96448e1dc88c362a3cb7720603f4425efcffb5968491e343d591eca7493b",
    "factory/test_dispatch_load.py": "5372aabe4128eff1be45cc4ceca49323cbcb6216465fc48b6e7a7fbfdbbf37ef"
  },
  "id": "dispatch-load",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Retry a conflicting first read in turn with every original ticket guard. A failed Git ancestry probe leaves the delivery pending with an unavailable evidence diagnostic.",
  "title": "Coordinate concurrent first reads after a refused receipt"
}
```
