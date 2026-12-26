# The checker knows how large the rest of a division is, and tries some inputs first

In the native checker a dividend less its quotient times the divisor has the range of the remainder, also within a longer sum, and settles an equality that is out of range. Where a guard leaves too many inputs to list, 1,024 drawn ones can answer a question with yes, and never with no. On 1,718 random claims this took 22% fewer conflicts and 14% less time, and decided one claim more. On 131 registered rows it saved 5% of the conflicts.

- [bounds.rs](../../../../lib/src/bmc/bits/bounds.rs)
- [trials.rs](../../../../lib/src/bmc/bits/trials.rs)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/bits/bounds.rs": "e15e948c511b494755b5326414badd417bd8037c7a460bc5de61492d6ac0f6d2",
    "lib/src/bmc/bits/trials.rs": "550fbb3eddb59ef3632fef4cc1be8829107760ee83e705494b5d60a2d54a5777"
  },
  "id": "what-a-division-leaves-is-small",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "In the native checker a dividend less its quotient times the divisor has the range of the remainder, also within a longer sum, and settles an equality that is out of range. Where a guard leaves too many inputs to list, 1,024 drawn ones can answer a question with yes, and never with no. On 1,718 random claims this took 22% fewer conflicts and 14% less time, and decided one claim more. On 131 registered rows it saved 5% of the conflicts.",
  "title": "The checker knows how large the rest of a division is, and tries some inputs first"
}
```
