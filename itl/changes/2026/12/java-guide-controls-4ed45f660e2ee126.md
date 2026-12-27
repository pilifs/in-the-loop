# Correct the call histories in the Java example guides

The guides at 282648f60bb0 on develop counted every history in example 338 as a reset and described the empty container in 586 as the control. The driver and adapter agree on 12 histories without reset and 24 with reset. The JUnit control returns an empty stream. The challenge returns an empty container on its second call. The suite fails in both cases. The guides also explain how to recognize entries with no run.

- [README.md](../../../../README.md)
- [table.json](../../../../examples/338-commons-io-bom-reset/controls/table.json)
- [PublicCaller.java](../../../../examples/586-junit-dynamic-suite-leaves/caller/PublicCaller.java)
- [observations.json](../../../../examples/586-junit-dynamic-suite-leaves/observations.json)
- [README.md](../../../../examples/README.md)

```json
{
  "evidence": {
    "README.md": "5b2cd38d322f1897fa577abe06e91c1444708961a699edaa64b41e5c188ee9a0",
    "examples/338-commons-io-bom-reset/controls/table.json": "05d1d044deaa06657d4aa15c6aaf9352c5bf59316b3db72c945908dc8ae907f8",
    "examples/586-junit-dynamic-suite-leaves/caller/PublicCaller.java": "133ad12723957f276e31674292d06138847a8398210ad77d58ccfc764de03623",
    "examples/586-junit-dynamic-suite-leaves/observations.json": "da7b70eac58a516232f32dc88a60f82ae738b2d9369121aabd822189adc8b8d6",
    "examples/README.md": "806c4bc9732acb1f72505ffd597e14bc14da930f76fa65bc76e35d66cb74963a"
  },
  "id": "java-guide-controls",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The guides at 282648f60bb0 on develop counted every history in example 338 as a reset and described the empty container in 586 as the control. The driver and adapter agree on 12 histories without reset and 24 with reset. The JUnit control returns an empty stream. The challenge returns an empty container on its second call. The suite fails in both cases. The guides also explain how to recognize entries with no run.",
  "title": "Correct the call histories in the Java example guides"
}
```
