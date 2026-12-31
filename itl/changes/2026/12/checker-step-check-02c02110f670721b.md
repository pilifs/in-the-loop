# End a step check at the first condition that has no row

A debug build compares each arithmetic step with Java's arithmetic at listed inputs. A path condition that depends on anything else leaves nothing to compare, but every other condition was still read each time. After the merge of proof-03 with proof-01, one test in lib/tests/loops.rs took 115 seconds this way and 11.5 without step checks. It now takes 13 with them. Answers are the same. Release builds make these comparisons only where JVMCONTRACT_CHECK_STEPS is 1.

- [trials.rs](../../../../lib/src/bmc/bits/trials.rs)
- [loops.rs](../../../../lib/tests/loops.rs)

```json
{
  "evidence": {
    "lib/src/bmc/bits/trials.rs": "f16271d86423171b27e8029c9d2941dd57082e8d32012c07485df76e8f108873",
    "lib/tests/loops.rs": "80d1377a59554c078aeda39db18dc9fad8fba6fb6d2558461258a39996c31309"
  },
  "id": "checker-step-check",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A debug build compares each arithmetic step with Java's arithmetic at listed inputs. A path condition that depends on anything else leaves nothing to compare, but every other condition was still read each time. After the merge of proof-03 with proof-01, one test in lib/tests/loops.rs took 115 seconds this way and 11.5 without step checks. It now takes 13 with them. Answers are the same. Release builds make these comparisons only where JVMCONTRACT_CHECK_STEPS is 1.",
  "title": "End a step check at the first condition that has no row"
}
```
