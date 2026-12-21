# Choose a local invocation ID before launching a command

The optional one-use ID gates local launch on a new journaled start. A recovered reservation blocks a repeat even if the child never launched. Completion stays with the original start and stream.

- [README.md](../../../../engine/cli/README.md)
- [capture.rs](../../../../engine/cli/src/capture.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "brief": "getintheloop-causal-graph-north-star",
  "evidence": {
    "engine/cli/README.md": "f66e6d9942435c37301f1a60c93f01a5bd0b2ccd9765185805778fe40c567847",
    "engine/cli/src/capture.rs": "62d9b68d66dda73d628ce3151b2572a771d000edbbb058850fe0526eedeaac2f",
    "engine/cli/tests/adoption.rs": "0b8e984656f3b111d85e6064f45bb13aff918e0e27a6b58e259fc7c5c75b5267"
  },
  "id": "reserve-local-invocation",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The optional one-use ID gates local launch on a new journaled start. A recovered reservation blocks a repeat even if the child never launched. Completion stays with the original start and stream.",
  "title": "Choose a local invocation ID before launching a command"
}
```
