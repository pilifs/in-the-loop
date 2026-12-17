# Retract downstream counts when competing evidence arrives

An in-memory comparison follows a fixed inventory across new events and late joins. A second source removes the original contribution on every alternative. Synthetic histories check agreement with fresh joins.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [README.md](../../../../engine/README.md)
- [attribution.rs](../../../../engine/examples/attribution.rs)
- [bindings.rs](../../../../engine/src/bindings.rs)
- [alternatives.rs](../../../../engine/src/causal/alternatives.rs)
- [attributed.rs](../../../../engine/src/causal/attributed.rs)
- [dependencies.rs](../../../../engine/src/dependencies.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "ARCHITECTURE.md": "5fb21aa306ac83948ab304b2b26399b5fea96af0d77813e717eb06c6358d7472",
    "engine/README.md": "5078e0919621a055723812e8b4000ac9d574108b9c6fd9ff983145d387afa45f",
    "engine/examples/attribution.rs": "f25a621739335d4680b83ce5ac4f80054f92c651cec601700d2e93c13939903c",
    "engine/src/bindings.rs": "9d94d89e39335706a09c0c27a4111d05df1f0e5d802e592777d580db209d97e4",
    "engine/src/causal/alternatives.rs": "51e88296c04cd208fe557a6953dfa7c4051e57a11eee07f356e8ba3e4912ccd8",
    "engine/src/causal/attributed.rs": "e31945f92d09d6136c1e2dd3a8eb087366d5aa7a6f377ca237b1c884edd4ba4a",
    "engine/src/dependencies.rs": "cd54ec82380c74b8d3aa5268eeff9484ca1b1b4aff494148c3248000c58ec57d",
    "lib/tests/event_engine.rs": "8ef121173e72ff0bcfcde8856a3527c27b00cbb0fb75bc89d684e75eec42b3bd",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "acfb2332c86738d4c665b8d9426dc3c25f92fae98b9599713a41330514b40def"
  },
  "id": "engine-retract-ambiguous-references",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "An in-memory comparison follows a fixed inventory across new events and late joins. A second source removes the original contribution on every alternative. Synthetic histories check agreement with fresh joins.",
  "title": "Retract downstream counts when competing evidence arrives"
}
```
