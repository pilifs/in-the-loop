# Clarify when a journal reader releases its lock and closes the file

Describe the shared lock ending at capture, verification over the captured extent, and detachment closing the file before output. Align the architecture guide, storage API notes and CLI comments with the bounded reader. No runtime code changed.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [events.rs](../../../../engine/cli/src/events.rs)
- [report.rs](../../../../engine/cli/src/report.rs)
- [README.md](../../../../engine/local/README.md)
- [lib.rs](../../../../engine/local/src/lib.rs)

```json
{
  "evidence": {
    "ARCHITECTURE.md": "2c30a53446bc87bcb9fd4c61d2b831fd06aa67ad91a86c5e3be477df6174fd41",
    "engine/cli/src/events.rs": "b44b0aef8d376526540b3e1b4112a06e2a1d07ee6ecb8d216ad17b234a55480b",
    "engine/cli/src/report.rs": "2f1e6d48afb4fcd3f978509b4f5fe7d9af803783a559669a434ae54102d8b5cb",
    "engine/local/README.md": "192ad0e120207953a4a152da30020b63f0315bd41aaa52d679b746c398e7b145",
    "engine/local/src/lib.rs": "920931a56757afc5eb0922ca88f0f3b8d9470c14861d2fee8c6800906b926722"
  },
  "id": "journal-reader-lifetime",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Describe the shared lock ending at capture, verification over the captured extent, and detachment closing the file before output. Align the architecture guide, storage API notes and CLI comments with the bounded reader. No runtime code changed.",
  "title": "Clarify when a journal reader releases its lock and closes the file"
}
```
