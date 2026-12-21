# Withhold attribution when a submission cites a rejected start

A malformed attempt could erase a disagreement between two turns and let the later submission claim the write. Track rejected inputs across the read boundary, preserve independently verified results and keep disputed returns out of write counts. Leave submissions without those references usable.

- [evidence_match.py](../../../../llm-dlc/tools/evidence_match.py)
- [test_evidence_match.py](../../../../llm-dlc/tools/test_evidence_match.py)

```json
{
  "evidence": {
    "llm-dlc/tools/evidence_match.py": "ea00744365e75b5f51b695bc78353c0d470c215bd43004e0551a47d2e6d4f51f",
    "llm-dlc/tools/test_evidence_match.py": "a212c1bc690a8c945d8e58120a0e7b713ed6392d3c1f53fe7ab4653c1409124b"
  },
  "id": "boot-u11-disputed",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A malformed attempt could erase a disagreement between two turns and let the later submission claim the write. Track rejected inputs across the read boundary, preserve independently verified results and keep disputed returns out of write counts. Leave submissions without those references usable.",
  "title": "Withhold attribution when a submission cites a rejected start"
}
```
