# Decide on what was read while others keep writing

A request to the shared journal can name the one thing its decision rests on: an item's or a value's generation, the state of a command or of a consumer's work, or that no newer event has certain keys. It is refused if that moved, and other writers no longer stop it. A misspelled key or kind is refused, because such a check would always hold.

- [check_work.py](../../../../engine/python/check_work.py)
- [work_probe.py](../../../../engine/tools/work_probe.py)
- [request.rs](../../../../engine/work/src/request.rs)
- [rules.rs](../../../../engine/work/src/rules.rs)
- [view.rs](../../../../engine/work/src/view.rs)
- [rules.rs](../../../../engine/work/tests/rules.rs)

```json
{
  "evidence": {
    "engine/python/check_work.py": "2704cb68b6dbbf8e26bd048e1518d2ef1fe1c443321340c55bcc476205f20cfd",
    "engine/tools/work_probe.py": "6134c2b6f197a537320c4bfd5fe118607b27151d7a95f8d3c59ce8a486dcb837",
    "engine/work/src/request.rs": "1ae70aaeaa00ac4f43c409645e295fe00cb7a5b971c3dbf0c89432e697e98745",
    "engine/work/src/rules.rs": "03c53d743518900c2b56800d4a1734b6624eb7e394677e2878b28adee7e14932",
    "engine/work/src/view.rs": "213369d1e5f369fc93774c522409f56379d15ebb06d783103877b49d86606e42",
    "engine/work/tests/rules.rs": "5efa7ab8758407f99d260e02ea243a5d8c7cc3dc7602864a27a87e43b63424ff"
  },
  "id": "shared-work-checks",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A request to the shared journal can name the one thing its decision rests on: an item's or a value's generation, the state of a command or of a consumer's work, or that no newer event has certain keys. It is refused if that moved, and other writers no longer stop it. A misspelled key or kind is refused, because such a check would always hold.",
  "title": "Decide on what was read while others keep writing"
}
```
