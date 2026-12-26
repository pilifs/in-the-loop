# Replay the Java observations and identify arithmetic answers

The interpreter now respects signed zero, NaN and boolean hashes, boxed narrowing and the query's equals method during list searches. It refuses array overloads with unsupported arguments and structural changes during a search. Native proofs identify answers from linear arithmetic. The ten independent Java cases and their controls repeated on the corrected checker.

- [bits.rs](../../../../lib/src/bmc/bits.rs)
- [linear.rs](../../../../lib/src/bmc/linear.rs)
- [mod.rs](../../../../lib/src/bmc/mod.rs)
- [natives.rs](../../../../lib/src/interp/natives.rs)
- [claims.rs](../../../../lib/tests/claims.rs)
- [ListSearch.java](../../../../lib/tests/fixtures/claims/claims/ListSearch.java)
- [ReplayChecks.java](../../../../lib/tests/fixtures/claims/claims/ReplayChecks.java)
- [proof-03-stateful-io-results.md](../../../../llm-dlc/loops/proof-03-stateful-io-results.md)
- [measure.py](../../../../verification/experiments/proof-03-stateful-io/measure.py)
- [test_stateful_io.py](../../../../verification/experiments/proof-03-stateful-io/test_stateful_io.py)
- [20261225-192626-check-ten-java-cases-and-the-exact-loop-2815a5304bdb.json](../../../../verification/jobs/2026/12/25/20261225-192626-check-ten-java-cases-and-the-exact-loop-2815a5304bdb.json)
- [20261225-194501-check-the-interpreter-against-java-and-r-fb2e1f03f5cf.json](../../../../verification/jobs/2026/12/25/20261225-194501-check-the-interpreter-against-java-and-r-fb2e1f03f5cf.json)
- [20261225-194503-repeat-the-ten-java-cases-with-the-repla-860c14b9898a.json](../../../../verification/jobs/2026/12/25/20261225-194503-repeat-the-ten-java-cases-with-the-repla-860c14b9898a.json)
- [Previous change](../../2026/12/counters-that-move-together-9ca54255307e2ee7.md)

```json
{
  "brief": "proof-03-stateful-io",
  "evidence": {
    "lib/src/bmc/bits.rs": "a582d066d509a479476fedc017d21cb01397d0386d05d4869764fc46d61c06f5",
    "lib/src/bmc/linear.rs": "b0e10509df094bef0491fbe89cfd1b0da5b567a6fd8659856b1c4ed957061973",
    "lib/src/bmc/mod.rs": "4f41d415b9f829660412e208e389520ecea9d5954e2e2c6f47c6777664853df0",
    "lib/src/interp/natives.rs": "a7134e6be8830d5715ac41c5b7ba6faf7f01d2fd801baf708219fefff66c423c",
    "lib/tests/claims.rs": "4309b1c454c1ed05943dbee60c8227f5810358111966c8d7a77f6a56d2f386c6",
    "lib/tests/fixtures/claims/claims/ListSearch.java": "bf04bdcf6f4c493ea28e4ad8c0dd23586d8b39cb462065042fae9893bda02390",
    "lib/tests/fixtures/claims/claims/ReplayChecks.java": "8cf983f2c129e9b7e1e83aa4fb010e90ded3a69aa08c87c2c709e50ef58665f1",
    "llm-dlc/loops/proof-03-stateful-io-results.md": "5874f728c5d8462e4be0e61d326fc8e0a416feeec8c48dd31ff8a6e8ab81340a",
    "verification/experiments/proof-03-stateful-io/measure.py": "416026a0a1f21c30be1c7f69ab870f56fb1b89cb32d3cce97c0d1c68e1c7ddaf",
    "verification/experiments/proof-03-stateful-io/test_stateful_io.py": "08636c9e2833b2ce26b5606d24732a9b5372db6729f80060090b25d21023f957",
    "verification/jobs/2026/12/25/20261225-192626-check-ten-java-cases-and-the-exact-loop-2815a5304bdb.json": "37612e1fe585b4dea26336e4558795d0ace3ba33cf6ac89952664b65178bad64",
    "verification/jobs/2026/12/25/20261225-194501-check-the-interpreter-against-java-and-r-fb2e1f03f5cf.json": "72e0fc7d797b06f3cff3364fc3c531d9b1c4ed57fedf97587df86d75904f00da",
    "verification/jobs/2026/12/25/20261225-194503-repeat-the-ten-java-cases-with-the-repla-860c14b9898a.json": "2103d3e5d036d9f316f93d167eb935ff0f44bcb8b74c6d341375cb5a064e04dd"
  },
  "id": "counters-that-move-together",
  "kind": "correction",
  "previous": "itl/changes/2026/12/counters-that-move-together-9ca54255307e2ee7.md",
  "schema": "itl-change/v1",
  "scope": "The interpreter now respects signed zero, NaN and boolean hashes, boxed narrowing and the query's equals method during list searches. It refuses array overloads with unsupported arguments and structural changes during a search. Native proofs identify answers from linear arithmetic. The ten independent Java cases and their controls repeated on the corrected checker.",
  "title": "Replay the Java observations and identify arithmetic answers"
}
```
