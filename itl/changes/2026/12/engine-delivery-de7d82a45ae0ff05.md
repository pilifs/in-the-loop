# Reconcile a partial delivery against committed requests

The Rust delivery rule checks the complete ordered plan, releases requests only for the next eligible group and distinguishes visible outputs from acknowledgements. The inbox reader applies it to v1 journals.

- [delivery.rs](../../../../engine/src/delivery.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [outbox.py](../../../../llm-dlc/tools/loop_review/outbox.py)
- [test_loop_engine.py](../../../../llm-dlc/tools/test_loop_engine.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/src/delivery.rs": "d5ed8664f59cef6e3055233c0ac6722376a278eda9e2aa8487dfe4b68fb7cc10",
    "lib/tests/event_engine.rs": "695200a519a2a8340643a24a75a60c12ac4f823f2129e414ed928e614b585713",
    "llm-dlc/tools/loop_review/outbox.py": "71c2185c4f9c200320368fabbea8b972ed0935e31ed75b5105bd9aa3e2dc67f7",
    "llm-dlc/tools/test_loop_engine.py": "2b864e3846c872d2ae3b587044849bfb22312ee57e2d7b9887d20dc906aa9dde"
  },
  "id": "engine-delivery",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Rust delivery rule checks the complete ordered plan, releases requests only for the next eligible group and distinguishes visible outputs from acknowledgements. The inbox reader applies it to v1 journals.",
  "title": "Reconcile a partial delivery against committed requests"
}
```
