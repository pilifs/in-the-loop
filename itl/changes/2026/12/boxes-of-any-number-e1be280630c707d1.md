# A box of any long, short, byte or char splits no path

The rule for boxes of any int now serves Long, Short, Byte and Character, each with the cache of the JDK image. One object stands for the box, and only == or an equals that compares references can tell a kept box from a new one. The methods of a box read the value without a path for each candidate. Claims about any two boxed longs, or a map with two of them as keys, are proved in under half a second. The checker of the last commit left them open after 20 s. Twelve deliberate faults in the rule were each caught by a test.

- [runtime.rs](../../../../lib/src/bmc/runtime.rs)
- [classpath.rs](../../../../lib/src/classpath.rs)
- [arithmetic.rs](../../../../lib/tests/arithmetic.rs)
- [Boxed.java](../../../../lib/tests/fixtures/arithmetic/Boxed.java)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/runtime.rs": "a4d87a5cdd8aff7ffccbf969042f57dc56b2642cb9f6c713978365b013bdf4e7",
    "lib/src/classpath.rs": "db4dbf085aa5ea1ce754aebbba1f8f7a70d8d3f9fdcd04b91731c3346291a603",
    "lib/tests/arithmetic.rs": "7a13e70821114b905185f51fcbd3d1d446dc1688758dbc21c73f2744e85d1ce8",
    "lib/tests/fixtures/arithmetic/Boxed.java": "162b15e99fdbe1ac3a5bfc68561df8f9bec14a8da678c0c1b6320ac161b71141"
  },
  "id": "boxes-of-any-number",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The rule for boxes of any int now serves Long, Short, Byte and Character, each with the cache of the JDK image. One object stands for the box, and only == or an equals that compares references can tell a kept box from a new one. The methods of a box read the value without a path for each candidate. Claims about any two boxed longs, or a map with two of them as keys, are proved in under half a second. The checker of the last commit left them open after 20 s. Twelve deliberate faults in the rule were each caught by a test.",
  "title": "A box of any long, short, byte or char splits no path"
}
```
