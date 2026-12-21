# Read forecast age only from a private regular snapshot

Use the same private file checks for cold maintenance health, refresh and inspection. An invalid observation time, unreadable file or malformed header leaves the age unknown.

- [test_writer_upcoming.py](../../../../llm-dlc/tools/test_writer_upcoming.py)
- [writer_upcoming.py](../../../../llm-dlc/tools/writer_upcoming.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_writer_upcoming.py": "38a1f4b55bb9817aeb793484d62613e1011e3558d977c1c2dd82531b3ba4ae81",
    "llm-dlc/tools/writer_upcoming.py": "4b10770814b30d9bd248bfa881426df01e40a7d2b07d3ca8480c4ab585f4a4b4"
  },
  "id": "boot-forecast-cache",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Use the same private file checks for cold maintenance health, refresh and inspection. An invalid observation time, unreadable file or malformed header leaves the age unknown.",
  "title": "Read forecast age only from a private regular snapshot"
}
```
