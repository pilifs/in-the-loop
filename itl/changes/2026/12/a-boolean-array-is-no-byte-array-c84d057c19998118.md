# A new boolean array was taken for one of bytes

The two kinds of array share their instructions for cells, and the decoder gave a new boolean array the class of a byte array. The native checker proved that cloning one, or growing it with System.arraycopy, throws, and the interpreter confirmed false alarms of that kind. The engine had this from 2026-11-04 until 4eb86b6eeee1. Random methods over arrays showed it. Proofs that clone, cast, test or copy such an array should be asked again.

- [bytecode.rs](../../../../lib/src/classfile/bytecode.rs)
- [Conformance.java](../../../../lib/tests/conformance/conformance/Conformance.java)
- [proof-01-arithmetic-results.md](../../../../llm-dlc/loops/proof-01-arithmetic-results.md)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/classfile/bytecode.rs": "86b259eecac30d9ee9b1bd7aebbba466c9f7a45d7c36285154a4087f665a2646",
    "lib/tests/conformance/conformance/Conformance.java": "7c49928580ed7106e178f3e270ff8addb336054b2124b1f128534ed4b22d9b18",
    "llm-dlc/loops/proof-01-arithmetic-results.md": "acc5654b8e4b8eee24fffa09bf93f8ea6000fe31ca12e509b8e1b88ad9af08e5"
  },
  "id": "a-boolean-array-is-no-byte-array",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The two kinds of array share their instructions for cells, and the decoder gave a new boolean array the class of a byte array. The native checker proved that cloning one, or growing it with System.arraycopy, throws, and the interpreter confirmed false alarms of that kind. The engine had this from 2026-11-04 until 4eb86b6eeee1. Random methods over arrays showed it. Proofs that clone, cast, test or copy such an array should be asked again.",
  "title": "A new boolean array was taken for one of bytes"
}
```
