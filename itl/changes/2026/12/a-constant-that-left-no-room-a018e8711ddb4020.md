# A sum with a constant near the end of the range could wrap unnoticed

The native checker divides a sum part by part where the sum cannot wrap. Whether it can was asked of its large words alone. In a + 2147483647 with a small a there are none, and the constant fills the range by itself, so a wrapped sum was taken for a whole one. The checker proved that Math.floorDiv(a + 2147483647, 15) is never -143163865, which it is for 15 values of a. This came with this brief's rules, which have not landed. One of 12,000 random methods beside a JVM showed it. None of the 139 registered rows reaches the step.

- [quotients.rs](../../../../lib/src/bmc/quotients.rs)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/quotients.rs": "8a4dd580b2c62df75b5f457615f3e8734f0806486049a7ce9617f71d373c96b0"
  },
  "id": "a-constant-that-left-no-room",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The native checker divides a sum part by part where the sum cannot wrap. Whether it can was asked of its large words alone. In a + 2147483647 with a small a there are none, and the constant fills the range by itself, so a wrapped sum was taken for a whole one. The checker proved that Math.floorDiv(a + 2147483647, 15) is never -143163865, which it is for 15 values of a. This came with this brief's rules, which have not landed. One of 12,000 random methods beside a JVM showed it. None of the 139 registered rows reaches the step.",
  "title": "A sum with a constant near the end of the range could wrap unnoticed"
}
```
