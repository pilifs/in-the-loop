# A floor division near the end of the range is not proved wrongly any more

Math.floorDiv and Math.floorMod of a sum with a negative constant could get a wrong value where the dividend is near the largest int or long, and the native checker then proved a false claim. It had shown that the sum does not wrap, but not the rest of it, whose constant it had made positive. The defect came with this brief's rules, which have not landed. No registered result rests on it. A comparison with a JVM on random methods found it. It is kept as lib/tools/random_arithmetic.py.

- [quotients.rs](../../../../lib/src/bmc/quotients.rs)
- [sums.rs](../../../../lib/src/bmc/sums.rs)
- [random_arithmetic.py](../../../../lib/tools/random_arithmetic.py)
- [test_random_arithmetic.py](../../../../lib/tools/test_random_arithmetic.py)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/quotients.rs": "045a0c6650a6237b51449c4f6244cb1c445f719185fc0c7fbe062869bf8a125a",
    "lib/src/bmc/sums.rs": "ed964969b3603caf7d5e245ae783de1d3a65aaab7acd8f96b46790e1bd2a9762",
    "lib/tools/random_arithmetic.py": "d9e0f3628c4fba4706b212fc572e2b481e6f786b85a13612108824de72332f18",
    "lib/tools/test_random_arithmetic.py": "1cf87284a0ad7fa4b2d9f871d0c2f4f7574e097bb888a57df1f12ba4ddcdd818"
  },
  "id": "floor-of-a-sum-near-the-end-of-the-range",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Math.floorDiv and Math.floorMod of a sum with a negative constant could get a wrong value where the dividend is near the largest int or long, and the native checker then proved a false claim. It had shown that the sum does not wrap, but not the rest of it, whose constant it had made positive. The defect came with this brief's rules, which have not landed. No registered result rests on it. A comparison with a JVM on random methods found it. It is kept as lib/tools/random_arithmetic.py.",
  "title": "A floor division near the end of the range is not proved wrongly any more"
}
```
