# Check every loop exit and keep JVM observations distinct

The checker now follows the exit of a covered branch and refuses loop summaries that could miss a later write. Base64 needs current bytes. Default charset and usable heap size are no longer assumed. The generated equivalence harness distinguishes signed zeros and the length diagnostic reads a satisfying model. The independent cases and their controls passed on the corrected checker. Ten CPIO questions reopened at a default charset lookup.

- [Charset.java](../../../../lib/models/java/nio/charset/Charset.java)
- [bytes.rs](../../../../lib/src/bmc/bytes.rs)
- [linear.rs](../../../../lib/src/bmc/linear.rs)
- [loops.rs](../../../../lib/src/bmc/loops.rs)
- [mod.rs](../../../../lib/src/bmc/mod.rs)
- [runtime.rs](../../../../lib/src/bmc/runtime.rs)
- [mod.rs](../../../../lib/src/harness/mod.rs)
- [claims.rs](../../../../lib/tests/claims.rs)
- [loop_countermodels.rs](../../../../lib/tests/loop_countermodels.rs)
- [pairing.rs](../../../../lib/tests/pairing.rs)
- [proof-03-stateful-io-results.md](../../../../llm-dlc/loops/proof-03-stateful-io-results.md)
- [20261225-181943-build-the-baseline-checker-for-the-ten-v-42c573eb5015.json](../../../../verification/jobs/2026/12/25/20261225-181943-build-the-baseline-checker-for-the-ten-v-42c573eb5015.json)
- [20261225-185432-test-stream-and-floating-array-regressio-bfa26e7335b7.json](../../../../verification/jobs/2026/12/25/20261225-185432-test-stream-and-floating-array-regressio-bfa26e7335b7.json)
- [20261225-185434-confirm-all-ten-cases-on-the-final-strea-36442fac09f9.json](../../../../verification/jobs/2026/12/25/20261225-185434-confirm-all-ten-cases-on-the-final-strea-36442fac09f9.json)
- [Previous change](../../2026/12/counters-that-move-together-f8761d633158b533.md)

```json
{
  "brief": "proof-03-stateful-io",
  "evidence": {
    "lib/models/java/nio/charset/Charset.java": "8ac22fa65590cb9de9fcf7920212c3c5b79994dca2be070e901c9032dbbad42b",
    "lib/src/bmc/bytes.rs": "9d4c93d6848b0b78b190e82350a0c30efd8aa1a90c9ad28f82dcfecf6b627a05",
    "lib/src/bmc/linear.rs": "f71f4e65c70a636a76705a7c127363d2db0a84a1a2e7044dd083a91601d14610",
    "lib/src/bmc/loops.rs": "e9b5be0f6fbde3a9ebe31a3c99188723305b3564b59c2053a7a82f43a7c2c17b",
    "lib/src/bmc/mod.rs": "89fa07cb5ab1121033b7ee9576c85410ca996d2a68cb5297d30a99f6dfc8089a",
    "lib/src/bmc/runtime.rs": "97ab83e3e3137cbe36c8a2fd34575a9f33aead772b03d3c83cf6ca4c70933318",
    "lib/src/harness/mod.rs": "6ee0c18c6b77d13e563931bf0297e4c2eab396d6df618650c9f9a84bfe1bbedd",
    "lib/tests/claims.rs": "fc323feb6b081a0a991b6f1b849ca5a9f4f20ea29c4d5934ad1681ae9c549740",
    "lib/tests/loop_countermodels.rs": "be14ecfff5c39c610d4aaceb21222c79b8406299ece87d35d51f5c11687db46e",
    "lib/tests/pairing.rs": "ad392b9bebf3afaef27febf9364430a2c2513628f005faf5897c0ee277d9d00c",
    "llm-dlc/loops/proof-03-stateful-io-results.md": "286e596160114471611eea8429276d7264735f096e29ff7533ee35ae8b0b41b2",
    "verification/jobs/2026/12/25/20261225-181943-build-the-baseline-checker-for-the-ten-v-42c573eb5015.json": "f01ee458c2606eb5e112e65bf85796c4ed9fc04854b10ffa2efdd49f816824c6",
    "verification/jobs/2026/12/25/20261225-185432-test-stream-and-floating-array-regressio-bfa26e7335b7.json": "f18e1dab85d24f1c5d52e7bef0fe1c2cf3df4e174ee9acb022932b37635ae8cd",
    "verification/jobs/2026/12/25/20261225-185434-confirm-all-ten-cases-on-the-final-strea-36442fac09f9.json": "b0ede521e1487f28df3eb24ee96beca6e9d7f90129738dc8b2bd9cc7bfa5d7fb"
  },
  "id": "counters-that-move-together",
  "kind": "correction",
  "previous": "itl/changes/2026/12/counters-that-move-together-f8761d633158b533.md",
  "schema": "itl-change/v1",
  "scope": "The checker now follows the exit of a covered branch and refuses loop summaries that could miss a later write. Base64 needs current bytes. Default charset and usable heap size are no longer assumed. The generated equivalence harness distinguishes signed zeros and the length diagnostic reads a satisfying model. The independent cases and their controls passed on the corrected checker. Ten CPIO questions reopened at a default charset lookup.",
  "title": "Check every loop exit and keep JVM observations distinct"
}
```
