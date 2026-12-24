# Leave the commit maker unknown when a record is damaged

The writer used to discard malformed sessions before checking if a change had a single maker. A surviving session could then appear to be the only one. The trace reader now treats an unreadable change ID or a damaged session for the requested change as unknown. Temporary files cover both orders, duplicate records and distinct makers.

- [writer_trace.py](../../../../factory/landing/writer_trace.py)
- [specification.md](../../../../llm-dlc/specification.md)
- [test_writer_cutover.py](../../../../llm-dlc/tools/test_writer_cutover.py)

```json
{
  "evidence": {
    "factory/landing/writer_trace.py": "f8a9f74ce9b6d8c8270ca0be9b19037c039aadfc9b1dcb098696043a5855310d",
    "llm-dlc/specification.md": "cab2cc88d3d140641dd92f469fdb4a6d1542a891c19ebfe822b64b1467f231ee",
    "llm-dlc/tools/test_writer_cutover.py": "1777ecd84a4913d78f2747992db8ef2dc010fa8afbfe8f18720e58ee07ce1e44"
  },
  "id": "trace-maker-record",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The writer used to discard malformed sessions before checking if a change had a single maker. A surviving session could then appear to be the only one. The trace reader now treats an unreadable change ID or a damaged session for the requested change as unknown. Temporary files cover both orders, duplicate records and distinct makers.",
  "title": "Leave the commit maker unknown when a record is damaged"
}
```
