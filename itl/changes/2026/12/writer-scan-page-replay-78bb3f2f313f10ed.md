# Check shared writer pages once when rebuilding progress

Replay tracks complete delivery scans in one traversal, verifies each page against its own writer events and rejects overlaps. A saved cutoff or live refresh keeps the same settlement rules.

- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)
- [writer_events.py](../../../../llm-dlc/tools/writer_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "llm-dlc/tools/test_factory_events.py": "52f2a3c363b564b26389c64275f29a6031d94cd0fd544fafd253c68c5d5586e3",
    "llm-dlc/tools/writer_events.py": "9f63c68664686cbc41d8c77be3eca14e789d3e920dd9189fabc8fc780fd98c15"
  },
  "id": "writer-scan-page-replay",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Replay tracks complete delivery scans in one traversal, verifies each page against its own writer events and rejects overlaps. A saved cutoff or live refresh keeps the same settlement rules.",
  "title": "Check shared writer pages once when rebuilding progress"
}
```
