# Keep later array writes and the type of each allocation

Two synthetic claims that failed on a JVM were verified on earlier builds. After a shared loop, a later write must change the name of the array contents. A new boolean array must retain its type even for a copy of zero elements. The corrected checker refuted both claims on the JVM inputs. The separate stream measurements remain historical.

- [heaps.rs](../../../../lib/src/bmc/loops/heaps.rs)
- [mod.rs](../../../../lib/src/bmc/mod.rs)
- [ties.rs](../../../../lib/src/bmc/ties.rs)
- [bytecode.rs](../../../../lib/src/classfile/bytecode.rs)
- [mod.rs](../../../../lib/src/interp/mod.rs)
- [claims.rs](../../../../lib/tests/claims.rs)
- [Lengths.java](../../../../lib/tests/fixtures/claims/claims/Lengths.java)
- [pairing.rs](../../../../lib/tests/pairing.rs)
- [proof-03-stateful-io-results.md](../../../../llm-dlc/loops/proof-03-stateful-io-results.md)
- [20261225-174439-test-stream-and-paired-proofs-after-corr-2593260745f3.json](../../../../verification/jobs/2026/12/25/20261225-174439-test-stream-and-paired-proofs-after-corr-2593260745f3.json)
- [20261225-174441-recheck-both-false-array-claims-against-2a67e05c0472.json](../../../../verification/jobs/2026/12/25/20261225-174441-recheck-both-false-array-claims-against-2a67e05c0472.json)
- [Previous change](../../2026/12/counters-that-move-together-51aa1bffb7ae4b02.md)

```json
{
  "brief": "proof-03-stateful-io",
  "evidence": {
    "lib/src/bmc/loops/heaps.rs": "49b1d6bfeace11a980ad3dc41ef7acde54ea304a542630aeb993e7c526817286",
    "lib/src/bmc/mod.rs": "a440876370c08b749e876abdca8868a4b6aa1d43eb24367638d11950b09f0462",
    "lib/src/bmc/ties.rs": "5e3cc3f20860be4aa26a934f3cebdd5f07356a0a5b72f4183c75521c9a338562",
    "lib/src/classfile/bytecode.rs": "cea2ad22a6dc62937bc342ae20cb1653e937f48b57500d6ae7cc71c5351ccbed",
    "lib/src/interp/mod.rs": "7681edd79182c1101dda585a4084e52cc511bb76c4661360d9788d239c451e73",
    "lib/tests/claims.rs": "6b65d01acb64e0c4ad330713867fd6c04165f6bcdf8d28adb8516f0b25ff2819",
    "lib/tests/fixtures/claims/claims/Lengths.java": "33963b8cdb74720608f33d144d881a30fe99520d67f08fad7a2e4089631d38ff",
    "lib/tests/pairing.rs": "763bba9503674cc340676cb0be200978036a8b06e0d33a075c532fd8d1c052f6",
    "llm-dlc/loops/proof-03-stateful-io-results.md": "5bb4c79b5d77e64770e057a779f2d2be1b224076b9cd63cc20837bb12aaafec4",
    "verification/jobs/2026/12/25/20261225-174439-test-stream-and-paired-proofs-after-corr-2593260745f3.json": "258fee3509223bc3386bc192b8fd1e1a1c708f871c34b83814b06e8c665e16e4",
    "verification/jobs/2026/12/25/20261225-174441-recheck-both-false-array-claims-against-2a67e05c0472.json": "d7ee1dcf45fd4323ff695454780d5b1d698c655546220f009b17ac66980f3908"
  },
  "id": "counters-that-move-together",
  "kind": "correction",
  "previous": "itl/changes/2026/12/counters-that-move-together-51aa1bffb7ae4b02.md",
  "schema": "itl-change/v1",
  "scope": "Two synthetic claims that failed on a JVM were verified on earlier builds. After a shared loop, a later write must change the name of the array contents. A new boolean array must retain its type even for a copy of zero elements. The corrected checker refuted both claims on the JVM inputs. The separate stream measurements remain historical.",
  "title": "Keep later array writes and the type of each allocation"
}
```
