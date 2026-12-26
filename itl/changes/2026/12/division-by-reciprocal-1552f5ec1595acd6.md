# A multiplication and shift are taken for the division they stand for, inside their exact range

A product by a constant shifted right by a constant is replaced by the quotient only where the path proves the operand inside the range on which both agree. The range is computed exactly, one below the first input that breaks it. Outside it the shift stays as written, so a wrong constant, shift or guard is still refuted.

- [bits.rs](../../../../lib/src/bmc/bits.rs)
- [reciprocal.rs](../../../../lib/src/bmc/reciprocal.rs)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/bits.rs": "bc31aa20bebb13c5a2b371f23c58f87f2fc43e9d2417d218237627d7edf5a131",
    "lib/src/bmc/reciprocal.rs": "e6831241818441ad946f1e432d6be90307cf92255925ee7f93cd5a72e49147df"
  },
  "id": "division-by-reciprocal",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A product by a constant shifted right by a constant is replaced by the quotient only where the path proves the operand inside the range on which both agree. The range is computed exactly, one below the first input that breaks it. Outside it the shift stays as written, so a wrong constant, shift or guard is still refuted.",
  "title": "A multiplication and shift are taken for the division they stand for, inside their exact range"
}
```
