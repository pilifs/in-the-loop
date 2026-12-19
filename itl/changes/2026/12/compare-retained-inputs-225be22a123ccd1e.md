# Check retained inputs when a case gains another record

A new direct dependency can hide an edit under an old one. Roster scans now separate added, removed and reordered starts and check paths through the retained IDs. The lockfiles show both a new dependency and a change under stacker. All 950 jury pitches gained two readings and retained two unchanged. A full case walk still checks paths through either set.

- [README.md](../../../../engine/cli/README.md)
- [inference.md](../../../../engine/python/inference.md)
- [itl_catalog.py](../../../../engine/python/itl_catalog.py)
- [itl_inference.py](../../../../engine/python/itl_inference.py)
- [test_catalog.py](../../../../engine/python/test_catalog.py)
- [test_inference.py](../../../../engine/python/test_inference.py)
- [getintheloop-questions-north-star-results.md](../../../../llm-dlc/loops/getintheloop-questions-north-star-results.md)

```json
{
  "brief": "getintheloop-questions-north-star",
  "evidence": {
    "engine/cli/README.md": "45d20622e69a174ef4546bdf6c9fd8e5288cfa041bf728bf5e9ce5294e21281f",
    "engine/python/inference.md": "eab657c4004791ccab2c4fa74289e59b21571f7edf13954f86bb149034dff3b5",
    "engine/python/itl_catalog.py": "cefd39e8a000b45e9bf855eaceb5e6c7211b3ccdfe56bd086fe7cd598e2a9c1f",
    "engine/python/itl_inference.py": "237d1be7afc032a25ab98e2e5fe70fa5c9070d8db3cd5a5af02f74823d34400f",
    "engine/python/test_catalog.py": "ccfdfd2fa326bc227d5e2983d1aeb5d8c86637cad49135fcd526a918fc9950f5",
    "engine/python/test_inference.py": "d27adee5024df2ebae28b11ddc2f630346645cdb60978ff9cc9093bebb9b3b28",
    "llm-dlc/loops/getintheloop-questions-north-star-results.md": "a2b8b771e07013dccf3c33f66abe6964e77ef1e519e373ba835ac5228aa441f1"
  },
  "id": "compare-retained-inputs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A new direct dependency can hide an edit under an old one. Roster scans now separate added, removed and reordered starts and check paths through the retained IDs. The lockfiles show both a new dependency and a change under stacker. All 950 jury pitches gained two readings and retained two unchanged. A full case walk still checks paths through either set.",
  "title": "Check retained inputs when a case gains another record"
}
```
