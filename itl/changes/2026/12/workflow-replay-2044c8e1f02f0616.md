# Reuse workflow projections across journal prefixes

Share standard view positions and ordered records, decode canonical inventory rows once, compute edge keys when needed and capture both requested prefixes during a single workflow replay.

- [itl_inference.py](../../../../engine/python/itl_inference.py)
- [test_inference.py](../../../../engine/python/test_inference.py)
- [README.md](../../../../engine/standard/README.md)
- [model.rs](../../../../engine/standard/src/model.rs)
- [view.rs](../../../../engine/standard/src/view.rs)
- [workflow.rs](../../../../engine/standard/src/workflow.rs)
- [pick.rs](../../../../engine/standard/src/workflow/pick.rs)
- [observations.rs](../../../../engine/standard/tests/observations.rs)

```json
{
  "evidence": {
    "engine/python/itl_inference.py": "963610a90c67509879bfca65a2099f11b98996a1903bfb51e116727acd1b4436",
    "engine/python/test_inference.py": "4c54a1d20070e44b0e1d86fc9e22ac36fbd0d56908ea792fb81c4b77fdf23b9b",
    "engine/standard/README.md": "1946a310933c3831b876b91ef306bbff3bf6cb0c2a3f60b313b8f9391a0f90a1",
    "engine/standard/src/model.rs": "cc02630c66ad63e6aadca74ee847b8ead2caef95bbced5c98e489159f79bc5af",
    "engine/standard/src/view.rs": "56de97ce447a0a9515477f95cd202ae7268d0af5ba0f57f721172f96b9d2eff1",
    "engine/standard/src/workflow.rs": "f5da3ce87be36b7321cd5bdecc0d72252b86d9a5fae0536ee315b1db48eb11c3",
    "engine/standard/src/workflow/pick.rs": "5b061d4ab43285bb9683d1eaa64b26d36d6af438f8e0a88339dabf1cc86f2801",
    "engine/standard/tests/observations.rs": "d2d691bf05dc496271f65230b4f678c74424245b4add37aac0b699c4d658e561"
  },
  "id": "workflow-replay",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Share standard view positions and ordered records, decode canonical inventory rows once, compute edge keys when needed and capture both requested prefixes during a single workflow replay.",
  "title": "Reuse workflow projections across journal prefixes"
}
```
