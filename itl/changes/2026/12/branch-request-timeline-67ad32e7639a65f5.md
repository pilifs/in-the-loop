# Recover outstanding effects at every verified journal position

Stream binary copies through the journal verifier, check each independent head and retain a sparse timeline of requests on each branch. The example listed the original effects at all 113 cuts in 46.8 ms. A separate check compared 605,777 request observations across 2,048 simulated trees.

- [README.md](../../../../engine/README.md)
- [timeline.rs](../../../../engine/examples/timeline.rs)
- [journal.rs](../../../../engine/src/journal.rs)
- [pending.rs](../../../../engine/src/journal/pending.rs)
- [timeline.rs](../../../../engine/src/journal/timeline.rs)
- [series.rs](../../../../engine/src/series.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/README.md": "b08c5b43995f66c669dc7ab672b7f54ef706163ac0063d2022a6a86c45b45f3d",
    "engine/examples/timeline.rs": "550ae6004afe6063ec59a26a427f30414e229b66a72aa155bf6511337ce2bc71",
    "engine/src/journal.rs": "67926d1d3e5c05d91a7a7e01859a7fa83349f4a4b0b9c6483921a9205d14bded",
    "engine/src/journal/pending.rs": "a7841d652e35ff5161e3c6c4998bcb0454257649648dbbf576a203be8c67d5cd",
    "engine/src/journal/timeline.rs": "cb3f7039f21122882962cd5df31e68ecf36c77910661e94550ef12b97b21edeb",
    "engine/src/series.rs": "1f54225f6db2d9513fe1deec8e99823332287d34443355806154f797c6344e48",
    "lib/tests/event_engine.rs": "d779534a38fb82a15a866111cea68faa76272decbb305e55c9c8a2af71fa3c07",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "31f76ced62b58395dac01523ec202df6c02f2b5a91786603400a08fa5686202f"
  },
  "id": "branch-request-timeline",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Stream binary copies through the journal verifier, check each independent head and retain a sparse timeline of requests on each branch. The example listed the original effects at all 113 cuts in 46.8 ms. A separate check compared 605,777 request observations across 2,048 simulated trees.",
  "title": "Recover outstanding effects at every verified journal position"
}
```
