# Record every refused landing, its words and what led to a request

A landing that is refused before its request exists is now on record, in both ways to land. The words of a refusal stay in a private file that the record names. Requests of the maintenance service name the landing that led to them, and a pause names who paused the writer.

- [landing_record.py](../../../../factory/landing/landing_record.py)
- [writer_workspace.py](../../../../factory/landing/writer_workspace.py)
- [test_landing_record.py](../../../../llm-dlc/tools/test_landing_record.py)

```json
{
  "evidence": {
    "factory/landing/landing_record.py": "2de839744e0dfa3e3485e8809dde19210836f05d5deddcdf8cadeabc56f84dc5",
    "factory/landing/writer_workspace.py": "8bdc5b005e82a27bf51571f752624a9bb9a0715f70eb937597dbed6ba3c4fe31",
    "llm-dlc/tools/test_landing_record.py": "61c3c4d5c7afba94355ae76bace2f43070d5ca7698b1033240bb41443971c288"
  },
  "id": "landing-record-refusals-and-causes",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A landing that is refused before its request exists is now on record, in both ways to land. The words of a refusal stay in a private file that the record names. Requests of the maintenance service name the landing that led to them, and a pause names who paused the writer.",
  "title": "Record every refused landing, its words and what led to a request"
}
```
