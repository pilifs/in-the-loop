# Words read and written through a heap ByteBuffer are decided

The native checker runs order, the word accessors and the short, char, int, long, float and double views of a heap ByteBuffer from the JDK image, on Temurin 21.0.13 and 25.0.5. ScopedMemoryAccess reads and writes the backing array at a place known to be inside it. A claim that needs the machine's byte order or the size of an array header stays open, and bulk copies of a view are refused. Avro's duration conversion is decided in both directions.

- [byte_views.rs](../../../../lib/src/bmc/byte_views.rs)
- [classpath.rs](../../../../lib/src/classpath.rs)
- [arithmetic.rs](../../../../lib/tests/arithmetic.rs)
- [Buffers.java](../../../../lib/tests/fixtures/arithmetic/Buffers.java)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/byte_views.rs": "1f36ff0ce946cfc525b427ed9d7bd1f176d59ef21f8a9da95d362321258831d9",
    "lib/src/classpath.rs": "9db8a1d7aa3d4f1bc38a461321347ca194df1b77da17e6da61998c231b5becb7",
    "lib/tests/arithmetic.rs": "96ffbd99043e3e6d55fc50652b8d27fbbe0e9b1cefc74db1aa9d1ce3847336f4",
    "lib/tests/fixtures/arithmetic/Buffers.java": "41224f13e97dd379a828dc1e77af2430ad5d4b13d3fed1cddc54f28e043346e4"
  },
  "id": "words-of-heap-buffers",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The native checker runs order, the word accessors and the short, char, int, long, float and double views of a heap ByteBuffer from the JDK image, on Temurin 21.0.13 and 25.0.5. ScopedMemoryAccess reads and writes the backing array at a place known to be inside it. A claim that needs the machine's byte order or the size of an array header stays open, and bulk copies of a view are refused. Avro's duration conversion is decided in both directions.",
  "title": "Words read and written through a heap ByteBuffer are decided"
}
```
