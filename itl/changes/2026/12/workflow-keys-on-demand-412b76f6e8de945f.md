# Compute a step's edge keys when an edge asks for them

The workflow projection (engine/standard/src/workflow.rs) computed two SHA-256 keys and two table entries for every completed step, whether or not any step declares an input, and built two ordered sets a group. Completions now wait in a list with the output each had when committed, and their keys are computed when the first edge after them is looked up. A journal whose steps declare no inputs is read 5 to 12% faster (itl inference at 32,000 steps: 334 to 301 ms); journals with declared inputs are unchanged. Same bytes from 333 commands on nine generated journals.

- [workflow.rs](../../../../engine/standard/src/workflow.rs)
- [observations.rs](../../../../engine/standard/tests/observations.rs)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "engine/standard/src/workflow.rs": "08455115ab471b73fa8aa0f0df52c7ff26b647119860958b0643149a297be51f",
    "engine/standard/tests/observations.rs": "58ff4a2c89e9c8ea4cc57f51bc23d65c4e859bcae18d002a87c3dbbb8d58d460",
    "llm-dlc/loops/events-review-refactor-results.md": "a00829fb4a269950f80abfc80cf04dc42d709c5b98348b3fa587a0494d77e3ca"
  },
  "id": "workflow-keys-on-demand",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The workflow projection (engine/standard/src/workflow.rs) computed two SHA-256 keys and two table entries for every completed step, whether or not any step declares an input, and built two ordered sets a group. Completions now wait in a list with the output each had when committed, and their keys are computed when the first edge after them is looked up. A journal whose steps declare no inputs is read 5 to 12% faster (itl inference at 32,000 steps: 334 to 301 ms); journals with declared inputs are unchanged. Same bytes from 333 commands on nine generated journals.",
  "title": "Compute a step's edge keys when an edge asks for them"
}
```
