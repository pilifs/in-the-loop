# A release build of the own checker can hold each of its steps to real arithmetic

With JVMCONTRACT_CHECK_STEPS=1 a release build of the own checker evaluates what each rule gives, what it notes of words and what the solver is told of an operation at the inputs that were tried, and stops at the first value that the JVM would not compute. Only a build with debug assertions did so before, and a job of the pipeline cannot make one. The statistics count the comparisons as step_checks. With the last mistake put back it stops in 256 of 790 random claims, where the answers alone show six. The registered rows of proof-01 cost the same with it.

- [trials.rs](../../../../lib/src/bmc/bits/trials.rs)
- [mod.rs](../../../../lib/src/bmc/mod.rs)
- [random_arithmetic.py](../../../../lib/tools/random_arithmetic.py)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/bits/trials.rs": "0867e211ff0dcc12024cebdc56e9719fcf57698123cb4082507bbd71c517c014",
    "lib/src/bmc/mod.rs": "76468c385e818b45c17a25e76579243a07985dfa32964545112f3a87addcd192",
    "lib/tools/random_arithmetic.py": "59b7387f5849c6aba338ca6bc8115e2635c2388155d21156a0a416566d200fbe"
  },
  "id": "a-release-build-checks-its-steps",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "With JVMCONTRACT_CHECK_STEPS=1 a release build of the own checker evaluates what each rule gives, what it notes of words and what the solver is told of an operation at the inputs that were tried, and stops at the first value that the JVM would not compute. Only a build with debug assertions did so before, and a job of the pipeline cannot make one. The statistics count the comparisons as step_checks. With the last mistake put back it stops in 256 of 790 random claims, where the answers alone show six. The registered rows of proof-01 cost the same with it.",
  "title": "A release build of the own checker can hold each of its steps to real arithmetic"
}
```
