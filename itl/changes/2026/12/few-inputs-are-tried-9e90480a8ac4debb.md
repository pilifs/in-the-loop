# A claim about few inputs is decided by trying them all

Where a guard leaves at most 4,096 inputs, the native checker evaluates its circuits at every one of them, 64 to a machine word, and does not ask the solver. Products and divisions cost no more than their size. The 1,024 pairs of fractions of Commons Lang #1865, open at 120 seconds before, take 2 to 5 seconds, and the 425 pairs of offset dates of ThreeTen-Extra #433 half a second. The guard has to compare each parameter with constants. What the JVM may choose stays open beside the inputs. A run that records a proof still asks the solver.

- [trials.rs](../../../../lib/src/bmc/bits/trials.rs)
- [mod.rs](../../../../lib/src/bmc/mod.rs)
- [arithmetic.rs](../../../../lib/tests/arithmetic.rs)
- [Few.java](../../../../lib/tests/fixtures/arithmetic/Few.java)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/bits/trials.rs": "0945cb2dde4fa3acfc14cdd502d1d87f8fe996a998e96ee15d347c6453b80af1",
    "lib/src/bmc/mod.rs": "5495e00b580b780714d2ab6ebc437e2e9b3702c63bf82efd907dfb9e5602b763",
    "lib/tests/arithmetic.rs": "c72d86436b45719007dbe92f3bff43c874eb7eaa633e2427124da7988848b924",
    "lib/tests/fixtures/arithmetic/Few.java": "e370bf7c238ce6710d00e9445c360998fe8531fa9c7e9a6ec7a2596bd0de167f"
  },
  "id": "few-inputs-are-tried",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Where a guard leaves at most 4,096 inputs, the native checker evaluates its circuits at every one of them, 64 to a machine word, and does not ask the solver. Products and divisions cost no more than their size. The 1,024 pairs of fractions of Commons Lang #1865, open at 120 seconds before, take 2 to 5 seconds, and the 425 pairs of offset dates of ThreeTen-Extra #433 half a second. The guard has to compare each parameter with constants. What the JVM may choose stays open beside the inputs. A run that records a proof still asks the solver.",
  "title": "A claim about few inputs is decided by trying them all"
}
```
