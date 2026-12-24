# A common divisor with a known number is found without its loop

Where one of the two numbers in a loop of remainders is a constant and the path shows that the other is not negative, the native checker takes the result at once: the largest of the constant's divisors that divides the other number. So Fraction.divideBy of Commons Lang #1865 is proved for every int numerator over the least int in under a second, in a local probe. It was open after 120 s. Any other loop is unwound as before: with a number that may be negative, with two free numbers, or with more than 64 divisors.

- [README.md](../../../../lib/README.md)
- [divisors.rs](../../../../lib/src/bmc/divisors.rs)
- [quotients.rs](../../../../lib/src/bmc/quotients.rs)
- [arithmetic.rs](../../../../lib/tests/arithmetic.rs)
- [Fractions.java](../../../../lib/tests/fixtures/arithmetic/Fractions.java)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/README.md": "ee7a5a33da8069d4f196efabebfe924f2e3e70194c2f2d307e66437cb5e5b620",
    "lib/src/bmc/divisors.rs": "5aa77ef7189796473b2539bbea60a0a332b4ace49f6294732453930cefb655f6",
    "lib/src/bmc/quotients.rs": "67e643fd00bde554c100f63c8a2a0813c311d5b8798fa36eedf1ee6d445a1513",
    "lib/tests/arithmetic.rs": "fdae85011632e1281374f456f3c119d6c8683555788bbe8918130c91c3f76dfb",
    "lib/tests/fixtures/arithmetic/Fractions.java": "c6359009b7928d50167333e4a3edba9253ad3b63753838b5db601599f3b58033"
  },
  "id": "common-divisor-with-a-known-number",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Where one of the two numbers in a loop of remainders is a constant and the path shows that the other is not negative, the native checker takes the result at once: the largest of the constant's divisors that divides the other number. So Fraction.divideBy of Commons Lang #1865 is proved for every int numerator over the least int in under a second, in a local probe. It was open after 120 s. Any other loop is unwound as before: with a number that may be negative, with two free numbers, or with more than 64 divisors.",
  "title": "A common divisor with a known number is found without its loop"
}
```
