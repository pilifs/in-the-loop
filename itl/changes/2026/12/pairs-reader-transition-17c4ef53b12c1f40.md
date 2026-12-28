# Check the Pairs sources and recovery copy against one inventory

Compare local source and client inputs with a selected Git revision and retain a digest of the executable copies. A checked rehearsal refuses different inputs before launch and withholds the result on observed drift.

- [qualify.py](../../../../verification/experiments/pairs-adoption/qualify.py)
- [reader_pins.py](../../../../verification/experiments/pairs-adoption/reader_pins.py)
- [test_reader_pins.py](../../../../verification/experiments/pairs-adoption/test_reader_pins.py)
- [Previous change](../../2026/12/pairs-reader-transition-15ac8b7952d9790b.md)

```json
{
  "brief": "pairs-adoption",
  "evidence": {
    "verification/experiments/pairs-adoption/qualify.py": "fdafa041d38277f42fb12eea66fbcc99aa10077aa88a6700119286f5e70f8e86",
    "verification/experiments/pairs-adoption/reader_pins.py": "bb576f78d404d718339d7ff7ab67284088d4645ad38ca06301527e85796bedc2",
    "verification/experiments/pairs-adoption/test_reader_pins.py": "c42fe0ea543f057e33b51a6f27e73da72c7e2af2e23e8a06b4ffe8e7db926c41"
  },
  "id": "pairs-reader-transition",
  "kind": "capability",
  "previous": "itl/changes/2026/12/pairs-reader-transition-15ac8b7952d9790b.md",
  "schema": "itl-change/v1",
  "scope": "Compare local source and client inputs with a selected Git revision and retain a digest of the executable copies. A checked rehearsal refuses different inputs before launch and withholds the result on observed drift.",
  "title": "Check the Pairs sources and recovery copy against one inventory"
}
```
