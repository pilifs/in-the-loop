# Suggest a setup check only for the commit where it ran

Setup could recommend linking an old check to a new HEAD, or name an invocation whose missing private detail would prevent linking. A suggestion now requires a passing check that started at the current commit after setup and has complete details. Existing assertions still count when the branch advances.

- [init.rs](../../../../engine/cli/src/init.rs)
- [sessions.rs](../../../../engine/cli/src/sessions.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "evidence": {
    "engine/cli/src/init.rs": "a244a9d28eee8ee9978be6949059f7958013f6dc69057dd56e3126077699086f",
    "engine/cli/src/sessions.rs": "e4ac5ee822764ef91e938e91170857168c447a8f7443a5a17a5c94dd4262c53c",
    "engine/cli/tests/adoption.rs": "c52acec3df3c478f078c1d3f6ca38d38aa1ca0e66bb9481ba07d0ef839657bfa"
  },
  "id": "itl-setup-check-selection",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Setup could recommend linking an old check to a new HEAD, or name an invocation whose missing private detail would prevent linking. A suggestion now requires a passing check that started at the current commit after setup and has complete details. Existing assertions still count when the branch advances.",
  "title": "Suggest a setup check only for the commit where it ran"
}
```
