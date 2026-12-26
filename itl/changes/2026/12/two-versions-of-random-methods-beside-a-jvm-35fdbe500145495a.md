# Two versions of random methods are compared beside a JVM

What a pull request gets is a comparison of two versions. The random comparison now edits each method in one small way and asks the checker whether the two versions agree, while a JVM says whether they ever differ. The first pairs led to five counterexamples that did not repeat. Each rested on a value that a method of both versions never returns. The checker now tries such a pair again with every call as it is written. That also refutes four older pairs of test fixtures that had stayed open.

- [pairing.rs](../../../../lib/src/pairing.rs)
- [pairing.rs](../../../../lib/tests/pairing.rs)
- [random_arithmetic.py](../../../../lib/tools/random_arithmetic.py)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/pairing.rs": "b0cf49a3bbee6539430e99d5f8bfe73028eff1f3daad1e56b8d7eb4346717caf",
    "lib/tests/pairing.rs": "71072761d2080d91580dfc5def5804ebcd65d4c607c533f492fdd63c46f3fbc8",
    "lib/tools/random_arithmetic.py": "8511791c1700f76f7ac40d76732f624617d4c49be8a40c8e568e7ec5bb99ca0d"
  },
  "id": "two-versions-of-random-methods-beside-a-jvm",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "What a pull request gets is a comparison of two versions. The random comparison now edits each method in one small way and asks the checker whether the two versions agree, while a JVM says whether they ever differ. The first pairs led to five counterexamples that did not repeat. Each rested on a value that a method of both versions never returns. The checker now tries such a pair again with every call as it is written. That also refutes four older pairs of test fixtures that had stayed open.",
  "title": "Two versions of random methods are compared beside a JVM"
}
```
