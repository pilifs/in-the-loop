# Separate the installed and empty starts in the Jackson Core #1825 feature

The December 14 copy in 16983aa3a22d assigned all 12,264 orders to an installed pool. In the repaired code the checker found one typed callback entry in each of 12,012 orders with a pool. The check stops before the callback body runs. With no pool, both callers returned silently in all 252 orders. What the next two borrowers receive after overlapping returns to the deque remains open. A test against Q13 and Q14 rejected both original descriptions. With the old summary alone restored, only the summary failed.

- [copy.json](../../../../llm-dlc/site/copy.json)
- [test_viewer_coverage.py](../../../../llm-dlc/tools/test_viewer_coverage.py)
- [review.json](../../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-6/review.json)
- [review.md](../../../../verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-6/review.md)

```json
{
  "evidence": {
    "llm-dlc/site/copy.json": "de25527ed1c83f87db3739e301077cea1d443bbd20367c592f01ccdef95bfc06",
    "llm-dlc/tools/test_viewer_coverage.py": "af1d4f37f6166e345ee10027c5a3e33c8b81369459465f6c2ed76ad138334dc8",
    "verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-6/review.json": "c2aefa02f52c919786069a65dd14f79f025cd3f9fd932944ed61b975b7ad2785",
    "verification/projects/fasterxml/jackson-core/1825/a32eb36d3241d012afadad84e6dc083d2a92549f-c89e614a44f956ca870b391eadf5072185860074/assessments/pool-link-coverage-6/review.md": "6e5fa3a927c48e77eb5d28d0901f38f4047ae03c6be0e6f94a54b5107c270c7b"
  },
  "id": "jackson-recycler-feature",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The December 14 copy in 16983aa3a22d assigned all 12,264 orders to an installed pool. In the repaired code the checker found one typed callback entry in each of 12,012 orders with a pool. The check stops before the callback body runs. With no pool, both callers returned silently in all 252 orders. What the next two borrowers receive after overlapping returns to the deque remains open. A test against Q13 and Q14 rejected both original descriptions. With the old summary alone restored, only the summary failed.",
  "title": "Separate the installed and empty starts in the Jackson Core #1825 feature"
}
```
