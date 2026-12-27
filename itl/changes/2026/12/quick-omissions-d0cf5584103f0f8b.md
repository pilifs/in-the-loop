# Distinguish omitted test registrations from old timing names

The quick preview and run reports now separate unmatched timing names from registrations and identify filtered guards that exceed a hypothetical one-second ceiling. Selection and receipts stay unchanged.

- [tests.py](../../../../factory/commands/tests.py)
- [quick_tests.py](../../../../lib/tools/quick_tests.py)
- [test_costs.py](../../../../lib/tools/test_costs.py)
- [test_guard_evidence.py](../../../../lib/tools/test_guard_evidence.py)
- [test_quick_draw.py](../../../../lib/tools/test_quick_draw.py)
- [quick-omissions-results.md](../../../../llm-dlc/loops/quick-omissions-results.md)

```json
{
  "evidence": {
    "factory/commands/tests.py": "1761e2ec9ed4af5755d97ac288af0b1381e7ae055711fe61798fd9624e768d8a",
    "lib/tools/quick_tests.py": "1773897dd9d9bc3e7fd4fac21cab27d7bfe6bc760b6172ecd56812242ea44379",
    "lib/tools/test_costs.py": "405040ddcef4ccbb93d63355f7594c71ef460113852717bfd1bec526e59051ce",
    "lib/tools/test_guard_evidence.py": "ed5123e8bffc0873c08f6ecb8fb08cd4d39d9c6977036931b7d571a1d32de152",
    "lib/tools/test_quick_draw.py": "754bc4830223cf833a372892ee52287aee5d0143eec3b125930bcd876d99b752",
    "llm-dlc/loops/quick-omissions-results.md": "ca8aa6a0b5fca5186cb8652eeae9df5904d4db8e07ebfe057729cb68b58daa48"
  },
  "id": "quick-omissions",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The quick preview and run reports now separate unmatched timing names from registrations and identify filtered guards that exceed a hypothetical one-second ceiling. Selection and receipts stay unchanged.",
  "title": "Distinguish omitted test registrations from old timing names"
}
```
