# Decide code that only keeps the JVM's default charset

The review had refused every call for the default charset, which left 30 decided stream questions open. The checker now carries the default as an unknown reference and refuses only what depends on it. It takes at least 64 KiB of JVM memory for granted and says so. All 30 answers came back in tries. The 19 faults of the review and the final pass have records with their guards.

- [mod.rs](../../../../lib/src/bmc/mod.rs)
- [observed.rs](../../../../lib/src/bmc/observed.rs)
- [runtime.rs](../../../../lib/src/bmc/runtime.rs)
- [claims.rs](../../../../lib/tests/claims.rs)
- [Defaults.java](../../../../lib/tests/fixtures/claims/claims/Defaults.java)
- [Platform.java](../../../../lib/tests/fixtures/claims/claims/Platform.java)
- [proof-03-stateful-io-results.md](../../../../llm-dlc/loops/proof-03-stateful-io-results.md)
- [Previous change](../../2026/12/counters-that-move-together-37a7dc7f9817852f.md)

```json
{
  "brief": "proof-03-stateful-io",
  "evidence": {
    "lib/src/bmc/mod.rs": "a96998e403c62b5cde3b6b5c6ffe7df85182afbab837a4394ec96bfb119e7b54",
    "lib/src/bmc/observed.rs": "0781a6a072c0a23341954f57370c017b6dd3270ecb1c5927411be8df80c380c6",
    "lib/src/bmc/runtime.rs": "407fda30aca29048247017e94366aefaa4222f4a9ababcf03086674512d1dfbc",
    "lib/tests/claims.rs": "1b6f914d97c210f0ede2391b834a8b18b81c20c78915254e71cf40e36e42515e",
    "lib/tests/fixtures/claims/claims/Defaults.java": "16221e7923c1d5d7677bb5da9ac73df3c5a4b3679489f3804bf6570d78b59bbe",
    "lib/tests/fixtures/claims/claims/Platform.java": "588e115067ef0e867eee63e5a600b786d09dae16c318f50194d5acb4fe55e905",
    "llm-dlc/loops/proof-03-stateful-io-results.md": "1b76abb45c76d9fe2d3a5e274185f3aba1a93a47f75567b49fd825534c561027"
  },
  "id": "counters-that-move-together",
  "kind": "correction",
  "previous": "itl/changes/2026/12/counters-that-move-together-37a7dc7f9817852f.md",
  "schema": "itl-change/v1",
  "scope": "The review had refused every call for the default charset, which left 30 decided stream questions open. The checker now carries the default as an unknown reference and refuses only what depends on it. It takes at least 64 KiB of JVM memory for granted and says so. All 30 answers came back in tries. The 19 faults of the review and the final pass have records with their guards.",
  "title": "Decide code that only keeps the JVM's default charset"
}
```
