# Keep journal recovery within the evidence of one write

Recovery refuses an oversized blank tail before allocating memory or truncating the file. A copy keeps its journal ID when ownership is unreadable or ambiguous. The power cut control needs a report of actual loss, and the recorder reads a file mode only where one is supplied.

- [work.rs](../../../../engine/cli/tests/work.rs)
- [repository.rs](../../../../engine/local/src/work/repository.rs)
- [check_work.py](../../../../engine/python/check_work.py)
- [segments.rs](../../../../engine/src/journal/segments.rs)
- [event_engine.rs](../../../../engine/tests/event_engine.rs)
- [power_cut.c](../../../../engine/tools/power_cut.c)

```json
{
  "evidence": {
    "engine/cli/tests/work.rs": "52f1c280b0ca1a9163f0f3e3ff5f4cd1807ba578a6bd82309460b53fe982d613",
    "engine/local/src/work/repository.rs": "ed01493727c7a0455ae0da920aa70ebf0a10a9b67ea7a3d7f580c0a3ed72f283",
    "engine/python/check_work.py": "79dac745a4be92954820b492825ba89f633e280fa51cb0226363e69b62e45e57",
    "engine/src/journal/segments.rs": "2323499da1215dd8ac8306de428083053a043f18da5c662494690d45274a5a44",
    "engine/tests/event_engine.rs": "a1f06de943214c2a83783413ba93e5231f6b5317f4531947c138b036dfd0b17b",
    "engine/tools/power_cut.c": "e5c6d2ae55120b988e1bf2d4b65a5179c91be4e1e5a5a32a7476235d558cefe0"
  },
  "id": "shared-work-recovery-limits",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Recovery refuses an oversized blank tail before allocating memory or truncating the file. A copy keeps its journal ID when ownership is unreadable or ambiguous. The power cut control needs a report of actual loss, and the recorder reads a file mode only where one is supplied.",
  "title": "Keep journal recovery within the evidence of one write"
}
```
