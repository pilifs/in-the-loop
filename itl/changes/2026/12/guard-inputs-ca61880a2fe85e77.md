# Read the working test inventory once per guard comparison

Record checks share the first working inventory read within a comparison. They retain separate marker and pinned revision checks. Six synthetic records with eleven links used one working decode instead of six.

- [escapes.py](../../../../lib/tools/escapes.py)
- [guard_evidence.py](../../../../lib/tools/guard_evidence.py)
- [guard_links.py](../../../../lib/tools/guard_links.py)
- [test_guard_evidence.py](../../../../lib/tools/test_guard_evidence.py)
- [guard-inputs-results.md](../../../../llm-dlc/loops/guard-inputs-results.md)

```json
{
  "evidence": {
    "lib/tools/escapes.py": "5e54a5f6208797d37f08d556e95bf78a2bec7b27a38bed6c55fe64326f020678",
    "lib/tools/guard_evidence.py": "abaf0f00b7cdc185c427312e41a186a40b5b731b984fb792d0d353c266be1e6c",
    "lib/tools/guard_links.py": "f299e3b378c938e9d4c3f6cd2c5063b2f4e79a51c77783d33fd2e88db529bf30",
    "lib/tools/test_guard_evidence.py": "b829affc2289ce7f1f5637a859caa80455a1c268a1cfa5e0bd4611618a06e08f",
    "llm-dlc/loops/guard-inputs-results.md": "66a7f6b2be6861d57b94ec5061efb14c03afc057327daea322fe65031021f0c0"
  },
  "id": "guard-inputs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Record checks share the first working inventory read within a comparison. They retain separate marker and pinned revision checks. Six synthetic records with eleven links used one working decode instead of six.",
  "title": "Read the working test inventory once per guard comparison"
}
```
