# Recheck a loop when an entry condition weakens

A loop iteration checked under a stronger relation cannot justify exits under a weaker one. The checker now compares the statements themselves and keeps paths apart if joining them would hide a live object from the loop. A JVM broke eight boundary claims and the reviewed checker proved none of them. The registered stream measurements describe earlier builds.

- [loops.rs](../../../../lib/src/bmc/loops.rs)
- [heaps.rs](../../../../lib/src/bmc/loops/heaps.rs)
- [stated.rs](../../../../lib/src/bmc/loops/stated.rs)
- [mod.rs](../../../../lib/src/bmc/mod.rs)
- [Limits.java](../../../../lib/tests/fixtures/loop-countermodels/lo/Limits.java)
- [loop_countermodels.rs](../../../../lib/tests/loop_countermodels.rs)
- [proof-03-stateful-io-results.md](../../../../llm-dlc/loops/proof-03-stateful-io-results.md)
- [Previous change](../../2026/12/counters-that-move-together-18ef75b6729bffba.md)

```json
{
  "brief": "proof-03-stateful-io",
  "evidence": {
    "lib/src/bmc/loops.rs": "427d993bf9ed2a378263c56fde15847343e65615745e0f7ce9b4a0fc167930da",
    "lib/src/bmc/loops/heaps.rs": "de65fffa7dc72a3efee325e111d97bb94a0af32f552e959414f9b472dbbb2bb2",
    "lib/src/bmc/loops/stated.rs": "4a54d731345b719bed6ffa235c0b88c2be3d06708b4aec1d9296e02be5d6e113",
    "lib/src/bmc/mod.rs": "985d6ec3922791ecafd6bd643001974b89fac1d73556cc5e6fdf954a1d676f62",
    "lib/tests/fixtures/loop-countermodels/lo/Limits.java": "e5ea08dc31041e7ed90d65d28c3b865be23a2660684c732d78b705fcee2ad852",
    "lib/tests/loop_countermodels.rs": "1d81bd030447cc9ec73dbaf064f1479bf6ec64891d9b7b4167df175aa412e0b8",
    "llm-dlc/loops/proof-03-stateful-io-results.md": "08958dafa1f8253444c1dfa10d84f1a23823ad595664feb552b7754a523486ca"
  },
  "id": "counters-that-move-together",
  "kind": "correction",
  "previous": "itl/changes/2026/12/counters-that-move-together-18ef75b6729bffba.md",
  "schema": "itl-change/v1",
  "scope": "A loop iteration checked under a stronger relation cannot justify exits under a weaker one. The checker now compares the statements themselves and keeps paths apart if joining them would hide a live object from the loop. A JVM broke eight boundary claims and the reviewed checker proved none of them. The registered stream measurements describe earlier builds.",
  "title": "Recheck a loop when an entry condition weakens"
}
```
