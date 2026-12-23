# Tell nobody of a shared event before it is on disk

A command that found an entry of a killed writer could confirm it without a sync, and a power cut could then take it away. It is synced first now. The same goes for the folders that a killed init or restore left. Writers no longer sync again what the last one had synced, which makes a write about 40 percent faster. A tool cuts the power at every moment of a command, also after killing one, and a short form of it is a test.

- [work.rs](../../../../engine/cli/tests/work.rs)
- [work.rs](../../../../engine/local/src/work.rs)
- [copies.rs](../../../../engine/local/src/work/copies.rs)
- [repository.rs](../../../../engine/local/src/work/repository.rs)
- [check_work.py](../../../../engine/python/check_work.py)
- [segments.rs](../../../../engine/src/journal/segments.rs)
- [power_cut.c](../../../../engine/tools/power_cut.c)
- [power_cut.py](../../../../engine/tools/power_cut.py)
- [README.md](../../../../engine/work/README.md)

```json
{
  "evidence": {
    "engine/cli/tests/work.rs": "01f597b7edee0b5bc623447953b8057e2b6b20667e841c87290128705adcc6d5",
    "engine/local/src/work.rs": "33993d5a43cc8a1ce807079cbe20d3759ed444a72027e21a370e6517484cfecf",
    "engine/local/src/work/copies.rs": "f251b63df8b8f7ccc3bcc96ee58db6b47e4238d9b679eff7351b7cb8bbd253a0",
    "engine/local/src/work/repository.rs": "e82501c11344898a072926e8bdb245ee9a6c2cace3111c9f82103034cfa4415e",
    "engine/python/check_work.py": "61aff8255fa9ee0685ab418c88b7d96ea2d98c619a2a6ff464558ef41991d0ec",
    "engine/src/journal/segments.rs": "289756c922d4e5c3d32306cb643d92c7e5fef0c5a5a9a6a7322546de4ec0d70e",
    "engine/tools/power_cut.c": "5bee8895add6411001cd29153f078172c83c1989dd28e7f1631de3ea7948c57d",
    "engine/tools/power_cut.py": "d22590acd47d8641d21e6c741327b432308afbb8e00c390e86fcf253559946ee",
    "engine/work/README.md": "2b68a8b356cc01a49dcd345695d44169c3ca87299d1dd341cfaed75430ea812f"
  },
  "id": "shared-work-synced",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A command that found an entry of a killed writer could confirm it without a sync, and a power cut could then take it away. It is synced first now. The same goes for the folders that a killed init or restore left. Writers no longer sync again what the last one had synced, which makes a write about 40 percent faster. A tool cuts the power at every moment of a command, also after killing one, and a short form of it is a test.",
  "title": "Tell nobody of a shared event before it is on disk"
}
```
